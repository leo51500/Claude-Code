"""Ou se cache le personnage : derriere la barre du compte, en bas a gauche de France Student IA.

Quand le menu du compte s'ouvre, il passe au-dessus pour ne rien couvrir.
La lecture se fait dans un fil a part, seulement quand il est cache, et presque
uniquement quand la souris ou le clavier vient de servir.
"""
import ctypes
import math
import os
import threading
import time
from ctypes import wintypes

MARGE = 12
LARGEUR = 90  # place gardee pour lui quand le menu lateral est replie


class Saisie(ctypes.Structure):
    _fields_ = [("taille", ctypes.c_uint), ("instant", ctypes.c_uint)]


def choisir(barre, menu, cadre):
    """Le coin bas droit du personnage, a partir des rectangles (gauche, haut, droite, bas)."""
    if menu:
        return menu[2] - 2 * MARGE, menu[1]
    if barre and barre[2] - barre[0] >= 150 and barre[0] >= cadre[0] - 5:
        return barre[2] - MARGE, barre[1]
    # Menu lateral replie : tout en bas de la fenetre, a cote de ses icones.
    gauche = max(cadre[0], barre[2]) if barre else cadre[0]
    return gauche + MARGE + LARGEUR, cadre[3]


def ressort(x, v, cible, force, dt):
    """Rejoint la cible en douceur, sans la depasser, et peut changer d'avis en route."""
    ecart = x - cible
    a, f = v + force * ecart, math.exp(-force * dt)
    return cible + (ecart + a * dt) * f, (v - force * a * dt) * f


class Abri:
    def __init__(self, trouver_fenetre):
        self.trouver_fenetre = trouver_fenetre
        self.relatif = None  # sa place depuis le coin bas gauche de l'application, ou None : absente ou couverte
        self.pret = False  # une premiere lecture a eu lieu
        self.calme = False  # ni souris ni clavier en ce moment
        self.coin = (0, 0)
        self.w = ctypes.WinDLL("user32")
        self.actif = threading.Event()
        self.fil = None
        self.uia = self.bouton = None

    def cadre(self):
        """L'interieur de la fenetre de l'application, ou None si elle est absente ou reduite."""
        hwnd = self.trouver_fenetre()
        if not hwnd or self.w.IsIconic(wintypes.HWND(hwnd)):
            return None
        r, p = wintypes.RECT(), wintypes.POINT(0, 0)
        self.w.GetClientRect(wintypes.HWND(hwnd), ctypes.byref(r))
        self.w.ClientToScreen(wintypes.HWND(hwnd), ctypes.byref(p))
        return p.x, p.y, p.x + r.right, p.y + r.bottom

    def origine(self):
        """Coin bas gauche de l'application en ce moment : il la suit sans retard quand on la deplace."""
        cadre = self.cadre()
        if cadre:
            self.coin = (cadre[0], cadre[3])
        return self.coin

    @property
    def place(self):
        relatif, cadre = self.relatif, self.cadre()
        return (cadre[0] + relatif[0], cadre[3] + relatif[1]) if relatif and cadre else None

    def activer(self, oui):
        self.pret = False
        if not oui:
            self.actif.clear()
            self.relatif = None
            return
        self.actif.set()
        if not self.fil:
            self.fil = threading.Thread(target=self.suivre, daemon=True)
            self.fil.start()

    # ------------------------------------------------------------ le fil a part
    def suivre(self):
        try:
            import uiautomation as auto
            self.garde = auto.UIAutomationInitializerInThread()  # a garder tant que le fil vit
            self.uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
        except Exception:
            self.uia = None  # sans ce module, il se met en bas de la fenetre
        u = self.u = ctypes.WinDLL("user32")
        u.WindowFromPoint.restype = u.GetAncestor.restype = wintypes.HWND
        u.WindowFromPoint.argtypes = [wintypes.POINT]
        u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        saisie, vu, active, lu = Saisie(ctypes.sizeof(Saisie), 0), 0, 0.0, 0.0
        while True:
            if not self.actif.is_set():
                self.actif.wait()
                lu = 0.0
            u.GetLastInputInfo(ctypes.byref(saisie))
            maintenant = time.monotonic()
            if saisie.instant != vu:
                vu, active = saisie.instant, maintenant
            self.calme = maintenant - active > 2
            pres = maintenant - active < 0.6 and self.souris_proche()  # le menu va peut-etre s'ouvrir
            if maintenant - lu >= (0.02 if pres else 0.12 if maintenant - active < 0.6 else 1.0):
                lu = maintenant
                try:
                    place = self.lire()
                except Exception:
                    self.bouton, place = None, self.relatif  # la page change : on relit juste apres
                if self.actif.is_set():
                    self.relatif, self.pret = place, True
            time.sleep(0.025 if pres else 0.1)

    def souris_proche(self):
        p, (gauche, bas) = wintypes.POINT(), self.coin
        self.u.GetCursorPos(ctypes.byref(p))
        return gauche <= p.x < gauche + 330 and bas - 420 < p.y <= bas

    def lire(self):
        hwnd, cadre = self.trouver_fenetre(), self.cadre()
        if not cadre:
            return None
        self.coin = (cadre[0], cadre[3])
        if not any(self.devant(hwnd, cadre[0] + x, cadre[3] - 30) for x in (30, 120, 200)):
            return None  # une autre fenetre couvre cet endroit
        barre = menu = None
        if self.uia:
            if self.bouton is None:
                self.bouton = self.chercher_barre(hwnd, cadre)
            if self.bouton is not None:
                barre = self.rectangle(self.bouton)
                if barre[2] <= barre[0] or not cadre[1] < barre[3] <= cadre[3] + 5:
                    self.bouton = barre = None
                elif self.bouton.GetCurrentPropertyValue(30070) == 1:  # menu ouvert
                    menu = self.chercher_menu(hwnd, barre)
                    if not menu:
                        return self.relatif  # il s'ouvre a peine
        x, y = choisir(barre, menu, cadre)
        return x - cadre[0], y - cadre[3]

    def devant(self, hwnd, x, y):
        """Vrai si l'application (ou le compagnon lui-meme) est bien visible a cet endroit."""
        trouve = self.u.GetAncestor(self.u.WindowFromPoint(wintypes.POINT(x, y)), 2)
        pid = wintypes.DWORD()
        self.u.GetWindowThreadProcessId(wintypes.HWND(trouve), ctypes.byref(pid))
        return trouve == hwnd or pid.value == os.getpid()

    @staticmethod
    def rectangle(element):
        r = element.CurrentBoundingRectangle
        return r.left, r.top, r.right, r.bottom

    def chercher_barre(self, hwnd, cadre):
        """Le bouton du compte : tout en bas a gauche, et il ouvre un menu."""
        u = self.uia
        condition = u.CreateAndCondition(u.CreatePropertyCondition(30003, 50000), u.CreatePropertyCondition(30028, True))
        trouves = u.ElementFromHandle(hwnd).FindAll(4, condition)
        for i in range(trouves.Length):
            bouton = trouves.GetElement(i)
            g, h, d, b = self.rectangle(bouton)
            if g < cadre[0] + 40 and d - g < 500 and 24 <= b - h <= 80 and cadre[3] - 40 < b <= cadre[3] + 5:
                return bouton
        return None

    def chercher_menu(self, hwnd, barre):
        u = self.uia
        trouves = u.ElementFromHandle(hwnd).FindAll(4, u.CreatePropertyCondition(30003, 50009))
        for i in range(trouves.Length):
            g, h, d, b = self.rectangle(trouves.GetElement(i))
            if d - g > 100 and h < barre[1] and g < barre[2] and d > barre[0]:
                return g, h, d, b
        return None
