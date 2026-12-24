#!/usr/bin/env python3
"""Compagnon de bureau : de petits personnages qui reagissent a l'IA.

- Claude (orange), Codex (bleu, nom interne "openai") et le chat de Mistral.
- Bulles d'activite et mini-chat (bulles.py), clic droit pour le menu.
- Fenetre transparente aux bords lisses, toujours devant les autres fenetres.
- Clawd attrape a la souris se debat, puis se pose la ou on le lache (clawd_vol.py).
- La position est retenue (fichier position.json).
- Les clics autour du personnage ne sont pas bloques.
- Adresse locale pour recevoir les evenements de l'IA (connecteur.py) :
          http://127.0.0.1:8765/etat?personnage=claude&etat=travail
  (le premier port libre a partir de 8765 est utilise.)
- Arret : double-clic sur arreter.bat, ou adresse locale /quitter.
"""
import ctypes
import json
import math
import os
import queue
import random
import re
import struct
import subprocess
import sys
import threading
import time
import tkinter as tk
import traceback
import zlib
from ctypes import wintypes
from array import array
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from operator import itemgetter
from urllib.parse import parse_qs, urlparse

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)
import abri
import bulles
import clawd_vol
import menu
import voix

DOSSIER_IMAGES = os.path.join(DOSSIER, "images")
# Vrais dessins, copies par outils/importer_officiel.py (prioritaires).
# Pendant une mise a jour, la nouvelle version garde les dessins, la place et les reglages installes.
DONNEES = os.environ.get("COMPAGNON_DONNEES") or DOSSIER
DOSSIER_OFFICIEL = os.path.join(DONNEES, "images_officielles")
FICHIER_POSITION = os.path.join(DONNEES, "position.json")
FICHIER_REGLAGES = os.path.join(DONNEES, "reglages.json")
ENTRE_VERIFICATIONS = 300  # secondes entre deux recherches de mise a jour
PLUS_TARD = 4 * 3600  # secondes avant de reproposer une mise a jour refusee
REGLAGES_DEPART = {"codex": "codex", "taille": 1, "demande": False, "bulles": True, "salues": [], "sourdine": [], "retour": False, "range": False, "vivant": True, "version_vue": "", "quota": None, "quota_auto": True, "micro": ""}
CODEX = {"codex": "Codex", "dewey": "Dewey", "fireball": "Fireball", "hoots": "Hoots", "rocky": "Rocky",
    "seedy": "Seedy", "stacky": "Stacky", "bsod": "BSOD", "null-signal": "Null Signal"}
TAILLES = ((0, "Comme dans les applications (très petite)"), (0.6, "Petite"), (1, "Normale"), (1.5, "Grande"))
PORT_DEPART = 8765
NB_PORTS = 20
TAILLE_CASE = SOL = UNITE = 0
try:
    with open(os.path.join(DOSSIER, "VERSION"), "r", encoding="ascii") as _f:
        VERSION = _f.read().strip()
except (OSError, ValueError):
    VERSION = ""
# Petites animations jouees d'elles-memes : toujours en rapport avec l'action en cours, l'heure ou la saison.
# Celles qu'un personnage n'a pas sont ignorees.
ACTIVITES = (  # (mots de l'action affichee, animations)
    (r"web|internet|\bsite\b|\burl\b", ("jeu_Browsing", "jeu_LookingAround")),
    (r"commande|terminal", ("jeu_Terminal", "jeu_Desktop")),
    (r"[ée]cri|modifi|cr[ée]ation", ("jeu_Laptop",)),
    (r"lecture|\blit\b|cherche|recherche|liste|regarde|exploration", ("jeu_Reading", "jeu_LookingAroundEyesOnly")),
    (r"r[ée]fl[ée]|pens[ée]e|raisonne", ("jeu_Thinking",)),
)
CALMES = ("jeu_LookingAround", "jeu_LookingAroundEyesOnly", "jeu_Swaying", "jeu_Grooming", "jeu_Yarn", "jeu_Butterfly")
MOMENTS = (  # (mois, heures, animations)
    (range(1, 13), range(6, 11), ("jeu_Stretching", "jeu_Croissant")),
    (range(1, 13), range(12, 14), ("jeu_Fish",)),
    (range(1, 13), (21, 22, 23, 0, 1, 2, 3, 4, 5), ("jeu_Meditating", "jeu_Kneading")),
    ((11, 12, 1, 2), range(24), ("jeu_Cocoa",)),
    ((12,), range(24), ("jeu_Santa",)),
    ((6, 7, 8), range(9, 20), ("jeu_Shades", "jeu_Hot")),
)
JOIES = ("jeu_Waving", "jeu_Jumping", "jeu_JumpingHappy", "jeu_DancingHappy", "jeu_Excited", "jeu_Flipping", "jeu_Yarn", "jeu_Chase")  # double-clic
ATTENTE_SPONTANE = {"attente": (20, 45), "travail": (8, 16)}  # secondes entre deux
ENVOI = "Envoi en cours…"
CHATS = ("mistral", "mistral_large")  # Mistral, et la version dodue pour Mistral Large
PETIT = {"claude": 0.6, "openai": 0.4}  # cache : sa taille a l'ecran (0.5 pour les chats)...
PART_VISIBLE = {"claude": 0.5, "openai": 0.5}  # ... et la part qui depasse, en partant du haut (0.65 pour les chats)
BORD = 3  # pixels : lache contre le bord de l'ecran, il s'y range


def facteur_taille(cle, taille):
    if taille == 0:
        return 16 / 55 if cle == "claude" else 112 / 192
    return float(taille)


def lire_taille(taille=1):
    """Pixels par case du dessin de Clawd, sous ses pieds, et par unite de clawd_vol."""
    global TAILLE_CASE, SOL, UNITE
    try:
        with open(os.path.join(DOSSIER_OFFICIEL, "taille.json"), "r", encoding="utf-8") as f:
            donnees = json.load(f)
        case, sol = float(donnees["case"]), float(donnees["sol"])
        if case <= 0 or sol < 0:
            raise ValueError("Taille d'images invalide.")
    except (OSError, ValueError, KeyError, TypeError):
        case, sol = 5, 8

    source_claude = case / 5
    source_codex = 112 / 192 if abs(case - 16 / 11) < 1e-6 else case / 5
    cibles = {
        "claude": facteur_taille("claude", taille),
        "openai": facteur_taille("openai", taille),
    }
    chats = {cle: facteur_taille(cle, taille) for cle in CHATS}
    cibles.update(chats)
    facteurs = {
        "claude": cibles["claude"] / source_claude,
        "openai": cibles["openai"] / source_codex,
        **chats,
    }
    TAILLE_CASE = case * facteurs["claude"]
    SOL = math.ceil(sol * facteurs["claude"])
    UNITE = TAILLE_CASE / clawd_vol.CASE
    return {"cibles": cibles, "facteurs": facteurs}


lire_taille()

NOMS = {"claude": "Claude (orange)", "openai": "Codex (bleu)", "mistral": "Mistral", "mistral_large": "Mistral Large"}

ETATS = [
    ("attente", "En attente"),
    ("reflexion", "Réflexion"),
    ("travail", "Au travail"),
    ("termine", "Terminé"),
    ("erreur", "Erreur"),
]

# duree d'une image (ms), boucle ou non, nombre de tours si ce n'est pas une boucle.
# Les etats "termine" et "erreur" reviennent tout seuls a "attente".
REGLAGES = {
    "attente": {"ms": 230, "boucle": True},
    "reflexion": {"ms": 320, "boucle": True},
    "travail": {"ms": 120, "boucle": True},
    "termine": {"ms": 120, "boucle": False, "tours": 1},
    "erreur": {"ms": 340, "boucle": False, "tours": 2},
    "pret": {"ms": 150, "boucle": False, "tours": 10},
    "besoin": {"ms": 150, "boucle": True},
}

# Animations propres a Codex : reponse prete, a besoin de toi, course, salut, saut.
ETATS_CODEX = ("pret", "besoin", "marche_droite", "marche_gauche", "salut", "saut")

# Animations propres a Clawd : clic, sommeil, reveil.
ETATS_CLAWD = ("ordinateur", "sieste", "etirement")
ETATS_FALLBACK = {
    ("claude", "ordinateur"): "travail",
    ("claude", "sieste"): "attente",
    ("claude", "etirement"): "attente",
    ("openai", "besoin"): "salut",
    ("openai", "saut"): "termine",
}
SOMMEIL_APRES = 60    # secondes sans clavier ni souris
IMMOBILE_APRES = 120  # secondes de sommeil avant de ne plus bouger

# Codex garde la meme animation du debut a la fin, puis passe a "pret".
EQUIVALENTS_CODEX = {"reflexion": "travail", "termine": "pret"}

# Duree de chaque image (ms), dans l'ordre 01.png, 02.png...
# S'il manque une valeur, la duree "ms" de REGLAGES est utilisee.
DUREES = {
    "claude": {
        "attente": [900, 400, 900, 120, 600, 700, 700, 500, 120, 900, 500,
                    700, 700, 700, 700, 700, 700, 300],
        "reflexion": [120] * 10,
        "travail": [110] * 6,
        "termine": [90, 80, 110, 80, 90, 90, 200],
        "erreur": [80, 80, 80, 80, 400, 500, 400],
    },
    # Memes durees que les animations idle, review, running, jumping et
    # failed des animaux de Codex.
    "openai": {
        "attente": [280, 110, 110, 140, 140, 320],
        "pret": [150] * 5 + [280],
        "marche_droite": [120] * 7 + [220],
        "marche_gauche": [120] * 7 + [220],
        "salut": [140] * 3 + [280],
        "reflexion": [150] * 5 + [280],
        "travail": [120] * 5 + [220],
        "termine": [140] * 4 + [280],
        "erreur": [140] * 7 + [240],
    },
}


# Rythme de Mistral Vibe : 160 ms par image, un tour, puis un long repos.
DUREES["mistral"] = DUREES["mistral_large"] = {
    "attente": [160] * 26 + [45000],
    "termine": [100] * 4 + [250],
    "pret": [100] * 5 + [1200],
    "erreur": [80] * 4 + [1200],
}


def duree_image(cle, etat, index):
    """Duree d'affichage d'une image, en secondes."""
    durees = DUREES.get(cle, {}).get(etat, [])
    ms = durees[index] if index < len(durees) else REGLAGES.get(etat, {"ms": 150})["ms"]
    return ms / 1000.0


ALIAS_ETATS = {
    "idle": "attente",
    "thinking": "reflexion",
    "working": "travail",
    "done": "termine",
    "error": "erreur",
    "waiting": "besoin",
}

# Noms francais des animations du mini-jeu.
JEUX = {"BreakDancing": "Breakdance", "Climbing": "Escalade", "Cocoa": "Chocolat chaud", "Confetti": "Confettis",
    "CrabWalking": "Marche en crabe", "DancingHappy": "Danse", "Desktop": "Ordinateur de bureau", "Disappointed": "Déçu",
    "Dizzy": "Étourdi", "Excited": "Excité", "Facepalm": "Main sur le front", "Flipping": "Salto", "Frozen": "Gelé",
    "HoldUp": "Brandit", "Hot": "Il fait chaud", "Hula": "Hula", "IceSkating": "Patinage", "Jumping": "Saut",
    "JumpingHappy": "Saut de joie", "Laptop": "Ordinateur portable", "Lightbulb": "Une idée !", "LookingAround": "Regarde autour",
    "LookingAroundEyesOnly": "Regarde des yeux", "Meditating": "Méditation", "Pointing": "Montre du doigt", "Running": "Course",
    "Santa": "Père Noël", "Shades": "Lunettes de soleil", "Shivering": "Frissonne", "Sleigh": "Traîneau", "Spark": "Étincelle",
    "Stretching": "Étirement", "Swaying": "Se balance", "Thinking": "Réfléchit", "Turning": "Se retourne", "Walking": "Marche",
    "Waving": "Fait coucou",
    "ArchedBack": "Dos rond", "Box": "Dans un carton", "Browsing": "Sur le web", "Butterfly": "Papillon", "Chase": "Chasse la souris",
    "Croissant": "Croissant", "Delegating": "Petits chats", "Fish": "Poisson", "Grooming": "Toilette", "Kneading": "Pétrit son coussin",
    "Listening": "Écoute", "Painting": "Peinture", "Planning": "Liste de tâches", "Purring": "Ronronne", "Pushing": "Pousse la tasse",
    "Reading": "Lecture", "Sleeping": "Dodo", "Surprised": "Surpris", "Terminal": "Terminal", "Tie": "Cravate", "Yarn": "Pelote"}

# Etats speciaux : cacher un personnage.
ETATS_CACHER = ("cache", "caché", "hide", "hidden", "absent", "aucun", "none")


def lire_png(chemin):
    """Lit un PNG simple (8 bits, avec ou sans transparence), sans module a installer."""
    with open(chemin, "rb") as f:
        brut = f.read()
    pos, morceaux = 8, b""
    while pos < len(brut):
        taille, nom = struct.unpack(">I4s", brut[pos:pos + 8])
        if nom == b"IHDR":
            largeur, hauteur, bits, genre, _, _, entrelace = struct.unpack(">IIBBBBB", brut[pos + 8:pos + 21])
        elif nom == b"IDAT":
            morceaux += brut[pos + 8:pos + 8 + taille]
        pos += taille + 12
    if bits != 8 or genre not in (2, 6) or entrelace:
        raise ValueError("PNG non pris en charge : " + chemin)
    n = 4 if genre == 6 else 3
    brut = zlib.decompress(morceaux)
    pas = largeur * n
    avant = bytearray(pas)
    sortie = bytearray()
    for y in range(hauteur):
        debut = y * (pas + 1)
        filtre = brut[debut]
        ligne = bytearray(brut[debut + 1:debut + 1 + pas])
        for i in range(pas) if filtre else ():
            a = ligne[i - n] if i >= n else 0
            b = avant[i]
            c = avant[i - n] if i >= n else 0
            if filtre == 1:
                v = a
            elif filtre == 2:
                v = b
            elif filtre == 3:
                v = (a + b) // 2
            else:
                p = a + b - c
                v = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
            ligne[i] = (ligne[i] + v) & 255
        avant = ligne
        for i in range(0, pas, n):
            t = ligne[i + 3] if n == 4 else 255
            sortie += bytes((ligne[i + 2] * t // 255, ligne[i + 1] * t // 255, ligne[i] * t // 255, t))
    return Image(largeur, hauteur, zlib.compress(bytes(sortie)))


class Image:
    """Une image prete pour Windows, gardee compressee en memoire."""

    def __init__(self, largeur, hauteur, donnees):
        self.largeur = largeur
        self.hauteur = hauteur
        self.donnees = donnees

    def pixels(self):
        return zlib.decompress(self.donnees)


def redimensionner_image(image, facteur):
    return Silhouette(image, tout=True).dessiner(facteur, 1.0, True)


class ImageBrute:
    """Une image d'un instant, gardee telle quelle."""

    def __init__(self, largeur, hauteur, donnees):
        self.largeur, self.hauteur, self.donnees = largeur, hauteur, donnees

    def pixels(self):
        return self.donnees


class Silhouette:
    """Un dessin sans ses bords vides, qu'on peut rapetisser et couper tres vite."""

    def __init__(self, image, tout=False):
        l, points = image.largeur, array("I", image.pixels())
        rangs = [points[y * l:(y + 1) * l] for y in range(image.hauteur)]
        pleins = [y for y, rang in enumerate(rangs) if any(rang)]
        colonnes = [x for x in range(l) if any(rangs[y][x] for y in pleins)]
        if tout or not pleins:
            self.g, self.d, self.h, self.b = 0, l, 0, image.hauteur
        else:
            self.g, self.d, self.h, self.b = colonnes[0], colonnes[-1] + 1, pleins[0], pleins[-1] + 1
        self.rangs = [rang[self.g:self.d] for rang in rangs[self.h:self.b]]
        self.fait = (None, None)

    def dessiner(self, taille, part, garder=False):
        """Le haut du dessin (part de 0 a 1), a la taille voulue."""
        l, h = self.d - self.g, max(1, round((self.b - self.h) * part))
        largeur, hauteur = max(1, round(l * taille)), max(1, round(h * taille))
        if self.fait[0] == (largeur, hauteur, h):
            return self.fait[1]
        xs = [x * l // largeur for x in range(largeur)]
        prendre = itemgetter(*xs) if largeur > 1 else lambda rang: (rang[0],)
        lignes, vu = [], None
        for y in range(hauteur):
            source = y * h // hauteur
            if source != vu:
                vu, ligne = source, array("I", prendre(self.rangs[source])).tobytes()
            lignes.append(ligne)
        donnees = b"".join(lignes)
        if garder:
            return Image(largeur, hauteur, zlib.compress(donnees))
        self.fait = ((largeur, hauteur, h), ImageBrute(largeur, hauteur, donnees))
        return self.fait[1]


def lire_image(chemin):
    if chemin.endswith(".png"):
        return lire_png(chemin)
    with open(chemin, "rb") as f:
        return Image(*struct.unpack("<HH", f.read(4)), f.read())


class Planche:
    """Une animation. Les images sont chargees a la demande, puis liberees."""

    def __init__(self, chemins, durees, reprise=None, officielle=False, sol=None, facteur=1.0):
        self.sol = SOL if sol is None else sol
        self.chemins = chemins
        self.durees = durees
        self.reprise = reprise  # etape ou la boucle recommence (None : pas de boucle)
        self.officielle = officielle
        self.facteur = facteur
        self.cache = {}

    def __len__(self):
        return len(self.chemins)

    def __getitem__(self, index):
        chemin = self.chemins[index]
        if chemin not in self.cache:
            image = lire_image(chemin)
            if self.facteur != 1.0:
                image = redimensionner_image(image, self.facteur)
            image.sol = self.sol
            self.cache[chemin] = image
        return self.cache[chemin]

    def duree(self, index):
        return self.durees[index] / 1000.0

    def vider(self):
        self.cache.clear()


class Fenetre:
    """Une fenetre sans cadre, avec une vraie transparence pour chaque pixel."""

    class Entete(ctypes.Structure):
        _fields_ = [("taille", wintypes.DWORD), ("l", wintypes.LONG), ("h", wintypes.LONG),
            ("plans", wintypes.WORD), ("bits", wintypes.WORD), ("reste", wintypes.DWORD * 6)]

    class Melange(ctypes.Structure):
        _fields_ = [("op", ctypes.c_ubyte), ("drapeaux", ctypes.c_ubyte), ("opacite", ctypes.c_ubyte), ("format", ctypes.c_ubyte)]

    def __init__(self, parent):
        H, C, P = wintypes.HWND, ctypes.c_int, ctypes.c_void_p
        self.u = u = ctypes.WinDLL("user32")
        self.g = g = ctypes.WinDLL("gdi32")
        u.GetAncestor.restype = H
        u.GetAncestor.argtypes = [H, wintypes.UINT]
        u.GetWindowLongW.argtypes = [H, C]
        u.SetWindowLongW.argtypes = [H, C, wintypes.LONG]
        u.ShowWindow.argtypes = [H, C]
        u.SetWindowPos.argtypes = [H, H, C, C, C, C, wintypes.UINT]
        u.UpdateLayeredWindow.argtypes = [H, P, P, P, P, P, wintypes.DWORD, P, wintypes.DWORD]
        g.CreateCompatibleDC.restype = g.CreateDIBSection.restype = g.SelectObject.restype = P
        g.CreateCompatibleDC.argtypes = g.DeleteDC.argtypes = g.DeleteObject.argtypes = [P]
        g.CreateDIBSection.argtypes = [P, P, wintypes.UINT, P, P, wintypes.DWORD]
        g.SelectObject.argtypes = [P, P]
        self.top = tk.Toplevel(parent)
        self.top.overrideredirect(True)
        self.top.geometry("1x1+0+0")
        self.top.attributes("-topmost", True)
        self.top.update()
        self.hwnd = u.GetAncestor(self.top.winfo_id(), 2)
        u.ShowWindow(self.hwnd, 0)
        self.calque()
        self.image = None
        self.visible = False
        self.opacite = 255
        self.x = self.y = 0
        self.l = self.h = 1

    def calque(self):
        style = self.u.GetWindowLongW(self.hwnd, -20)
        self.u.SetWindowLongW(self.hwnd, -20, style & ~0x80000)
        self.u.SetWindowLongW(self.hwnd, -20, style | 0x80000)

    def afficher(self, image, x, y):
        if image is not self.image:
            if not self.peindre(image, x, y):
                self.calque()
                self.peindre(image, x, y)
            self.image = image
            self.l, self.h = image.largeur, image.hauteur
        elif (x, y) != (self.x, self.y):
            self.u.SetWindowPos(self.hwnd, None, x, y, 0, 0, 0x0215)
        self.x, self.y = x, y
        if not self.visible:
            self.visible = True
            self.u.ShowWindow(self.hwnd, 8)

    def peindre(self, image, x, y):
        u, g = self.u, self.g
        pixels = image.pixels()
        entete = self.Entete(40, image.largeur, -image.hauteur, 1, 32)
        memoire = ctypes.c_void_p()
        dc = g.CreateCompatibleDC(None)
        bitmap = g.CreateDIBSection(dc, ctypes.byref(entete), 0, ctypes.byref(memoire), None, 0)
        ctypes.memmove(memoire, pixels, len(pixels))
        ancien = g.SelectObject(dc, bitmap)
        ok = u.UpdateLayeredWindow(self.hwnd, None, ctypes.byref(wintypes.POINT(x, y)),
            ctypes.byref(wintypes.SIZE(image.largeur, image.hauteur)), dc,
            ctypes.byref(wintypes.POINT(0, 0)), 0, ctypes.byref(self.Melange(0, 0, self.opacite, 1)), 2)
        g.SelectObject(dc, ancien)
        g.DeleteObject(bitmap)
        g.DeleteDC(dc)
        return ok

    def voiler(self, opacite):
        self.opacite = opacite
        if self.image:
            self.peindre(self.image, self.x, self.y)

    def cacher(self):
        if self.visible:
            self.visible = False
            self.u.ShowWindow(self.hwnd, 0)
        self.image = None


class ImageVol:
    """Le dessin de Clawd en vol, transforme en pixels."""

    couleurs = {}

    def __init__(self, rectangles):
        self.rectangles = rectangles
        self.x0 = min(r[1] for r in rectangles)
        self.y0 = min(r[2] for r in rectangles)
        self.x1 = max(r[1] + r[3] for r in rectangles)
        self.y1 = max(r[2] + r[4] for r in rectangles)
        self.gauche = math.floor(self.x0 * TAILLE_CASE)
        self.haut = math.floor(self.y0 * TAILLE_CASE)
        self.largeur = math.ceil(self.x1 * TAILLE_CASE) - self.gauche
        self.hauteur = math.ceil(self.y1 * TAILLE_CASE) - self.haut

    @staticmethod
    def parts(debut, nombre, premiere, derniere):
        """Pour chaque pixel : les cases qu'il recouvre, et quelle part de lui."""
        resultat = []
        for i in range(debut, debut + nombre):
            cases = range(math.floor(i / TAILLE_CASE), math.ceil((i + 1) / TAILLE_CASE))
            liste = [(c - premiere, min(i + 1, (c + 1) * TAILLE_CASE) - max(i, c * TAILLE_CASE)) for c in cases if premiere <= c < derniere]
            resultat.append([(c, part) for c, part in liste if part > 1e-6])
        return resultat

    def pixels(self):
        grille = [[None] * (self.x1 - self.x0) for _ in range(self.y1 - self.y0)]
        for couleur, x, y, w, h in self.rectangles:
            c = self.couleurs.get(couleur)
            if c is None:
                c = self.couleurs[couleur] = tuple(bytes.fromhex(couleur[1:])[::-1]) + (255,)
            for ligne in grille[y - self.y0:y - self.y0 + h]:
                ligne[x - self.x0:x - self.x0 + w] = [c] * w
        colonnes = self.parts(self.gauche, self.largeur, self.x0, self.x1)
        grille = [tuple(rang) for rang in grille]
        faites, lignes = {}, []
        for rangs in self.parts(self.haut, self.hauteur, self.y0, self.y1):
            cle = tuple((grille[j], q) for j, q in rangs)
            if cle not in faites:  # beaucoup de lignes sont identiques : une seule est calculee
                ligne = []
                for cases in colonnes:
                    touches = [(rang[i], q * p) for rang, q in cle for i, p in cases if rang[i]]
                    if not touches:
                        ligne.append(b"\0\0\0\0")
                    elif len(touches) == 1 and touches[0][1] > 0.999:
                        ligne.append(bytes(touches[0][0]))
                    else:
                        ligne.append(bytes(min(255, int(sum(c[k] * p for c, p in touches) + 0.5)) for k in range(4)))
                faites[cle] = b"".join(ligne)
            lignes.append(faites[cle])
        return b"".join(lignes)


class GestionnaireHTTP(BaseHTTPRequestHandler):
    """Petit serveur local qui recoit les evenements de l'IA."""

    app = None

    def log_message(self, *args):
        pass

    def _envoyer(self, code, donnees):
        corps = json.dumps(donnees, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        if self.command != "OPTIONS":
            self.wfile.write(corps)

    def do_OPTIONS(self):
        self._envoyer(204, {})

    def do_GET(self):
        morceaux = urlparse(self.path)
        params = parse_qs(morceaux.query)
        if morceaux.path == "/montrer":
            self.app.file_evenements.put([{"montrer": True}])
            return self._envoyer(200, {"ok": True})
        if morceaux.path == "/quitter":
            self.app.file_evenements.put([{"quitter": True}])
            return self._envoyer(200, {"ok": True, "message": "arret"})
        if morceaux.path not in ("/", "/etat", "/state"):
            return self._envoyer(404, {"ok": False, "erreur": "chemin inconnu"})
        if "etat" in params or "state" in params:
            evt = {
                "personnage": (params.get("personnage") or ["lesdeux"])[0],
                "etat": (params.get("etat") or params.get("state"))[0],
            }
            self.app.file_evenements.put([evt])
            return self._envoyer(200, {"ok": True, "recu": evt})
        self._envoyer(200, {
            "ok": True,
            "etats": self.app.etats_actuels(),
            "exemple": "GET /etat?personnage=claude&etat=travail",
        })

    def do_POST(self):
        chemin = urlparse(self.path).path
        if chemin == "/quitter":
            self.app.file_evenements.put([{"quitter": True}])
            return self._envoyer(200, {"ok": True, "message": "arret"})
        if chemin not in ("/", "/etat", "/state", "/bulle"):
            return self._envoyer(404, {"ok": False, "erreur": "chemin inconnu"})
        longueur = int(self.headers.get("Content-Length") or 0)
        try:
            donnees = json.loads(self.rfile.read(longueur).decode("utf-8")) if longueur else {}
        except Exception:
            return self._envoyer(400, {"ok": False, "erreur": "JSON invalide"})
        if not isinstance(donnees, dict):
            return self._envoyer(400, {"ok": False, "erreur": "objet JSON attendu"})
        evenements = []
        if isinstance(donnees.get("bulle"), dict):
            evenements.append({"bulle": donnees["bulle"]})
        if isinstance(donnees.get("quota"), dict):
            evenements.append({"quota": donnees["quota"]})
        if "etat" in donnees or "state" in donnees:
            evenements.append({
                "personnage": donnees.get("personnage", "lesdeux"),
                "etat": donnees.get("etat", donnees.get("state")),
            })
        for cle in NOMS:
            if cle in donnees:
                evenements.append({"personnage": cle, "etat": donnees[cle]})
        if not evenements:
            return self._envoyer(400, {
                "ok": False,
                "erreur": "envoyez par exemple {\"personnage\": \"claude\", \"etat\": \"travail\"}",
            })
        self.app.file_evenements.put(evenements)
        self._envoyer(200, {"ok": True, "recu": evenements})


class Serveur(ThreadingHTTPServer):
    allow_reuse_address = False  # sinon Windows laisse deux compagnons prendre le meme port


class Application:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.file_evenements = queue.Queue()
        self.images = {}
        self.largeur_case = self.hauteur_case = 1
        self.serveur = None
        self.serveur_actif = False
        self.port_actif = None
        self.place = (0, 0)     # coin de la place habituelle
        self.ecart = 0          # deplacement vertical pour eviter une notification
        self.glisse = None      # personnage tenu a la souris
        self.vol = None  # Clawd porte ou sur le chemin du retour
        self.dernier_pas = 0.0
        self.vu = (0, (0, 0))  # derniere activite du clavier et de la souris
        self.derniere_action = time.monotonic()
        self.fermer = False
        self.masque = False  # affichage a la demande : range pour l'instant
        self.reglages = dict(REGLAGES_DEPART)
        try:
            with open(FICHIER_REGLAGES, "r", encoding="utf-8") as f:
                self.reglages.update(json.load(f))
        except (OSError, ValueError):
            pass
        self.range = bool(self.reglages["range"])  # au bord de l'ecran : un petit bout depasse
        self.reglages.pop("loge", None)  # ancien reglage : il n'y a plus qu'une facon de le cacher
        self.appli = None
        self.abri = abri.Abri(self.fenetre_application)
        self.version = "v" + VERSION if VERSION else ""
        self.prochain_spontane = 0.0
        self.activite = self.dernier_geste = None  # ce que fait l'IA, et la derniere animation spontanee
        self.caresse = False  # la souris est sur le chat
        self.maj = {"texte": "", "trouvee": None, "occupe": False, "manuel": False, "prochaine": time.monotonic() + 60, "rappel": 0.0}
        self.rangees = {}
        self.anime = True  # faux pendant les tests : tout arrive tout de suite
        self.trajets = {}  # personnages caches, ou en chemin entre leur place et la cachette
        self.retard = [0.0, 0.0, 0.0, 0.0]  # ecart (x, y) a rattraper en douceur, et sa vitesse
        self.dernier_avance = self.coucou = time.monotonic()
        self.rapides = set()  # ce qui bouge en ce moment
        k = self.noyau = ctypes.WinDLL("kernel32")
        k.CreateEventW.restype = wintypes.HANDLE
        k.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
        k.SetEvent.argtypes = k.ResetEvent.argtypes = [wintypes.HANDLE]
        self.signal_range = k.CreateEventW(None, True, False, "CompagnonFranceStudentRange")
        self.signal_relire = k.CreateEventW(None, False, False, "CompagnonFranceStudentRelire")
        self.prevenir_connecteur()
        self.bulles = bulles.Bulles(self, Fenetre)
        self.mini = bulles.MiniChat(self)
        self.voix = voix.Voix(self)
        self.dictee = voix.Dictee(self)
        self.icones = {}
        self.quota_change = True  # une reponse a pu le faire bouger
        self.prochain_quota = time.monotonic() + 20
        self.quota_en_lecture = False
        self.menu = menu.Menu(self, Fenetre)

        self.charger_images()
        self.construire_fenetres()
        self.demarrer_serveur()
        threading.Thread(target=self.ecouter_raccourci, daemon=True).start()
        # Au demarrage, seul le personnage Claude est affiche, en attente.
        self.changer_etat("claude", "attente")
        self.reveil = self.root.after(30, self.ticks)

    # ------------------------------------------------------------------ images
    def charger_images(self):
        echelles = lire_taille(self.reglages.get("taille", 1))
        bulles.regler_echelle(self.reglages.get("taille", 1), self.root)
        self.largeur_case = self.hauteur_case = 1
        self.rangees = {}
        for cle in NOMS:
            self.images[cle] = {}
            for etat in [nom for nom, _ in ETATS] + list(ETATS_CODEX + ETATS_CLAWD) + self.animations(cle):
                planche = self.lire_planche(cle, etat, echelles)
                if planche:
                    self.images[cle][etat] = planche
            self.largeur_case = max(self.largeur_case, self.images[cle]["attente"][0].largeur)
            self.hauteur_case = max(self.hauteur_case, self.images[cle]["attente"][0].hauteur)

    def dossier_officiel(self, cle):
        if cle == "openai" and self.reglages["codex"] != "codex":
            return os.path.join(DOSSIER_OFFICIEL, "openai_" + self.reglages["codex"])
        return os.path.join(DOSSIER_OFFICIEL, cle)

    def animations(self, cle):
        """Animations du mini-jeu, a jouer depuis le menu."""
        dossier = os.path.join(DOSSIER_IMAGES, cle) if cle in CHATS else self.dossier_officiel(cle)
        noms = sorted(os.listdir(dossier)) if os.path.isdir(dossier) else []
        return [nom[:-5] for nom in noms if nom.startswith("jeu_") and nom.endswith(".json")]

    def lire_planche(self, cle, etat, echelles):
        dossier = os.path.join(DOSSIER_IMAGES, cle) if cle in CHATS else self.dossier_officiel(cle)
        try:
            with open(os.path.join(dossier, etat + ".json"), "r", encoding="utf-8") as f:
                donnees = json.load(f)
            chemins = [os.path.join(dossier, nom) for nom in donnees["images"]]
            if chemins and all(os.path.exists(chemin) for chemin in set(chemins)):
                facteur = echelles["facteurs"][cle]
                sol = donnees.get("sol")
                if sol is not None:
                    sol = math.ceil(sol * facteur)
                return Planche(
                    chemins, donnees["ms"], donnees["reprise"], True, sol, facteur
                )
        except (OSError, ValueError, KeyError):
            pass
        source_etat = ETATS_FALLBACK.get((cle, etat), etat)
        dossier = os.path.join(DOSSIER_IMAGES, cle, source_etat)
        noms = sorted(os.listdir(dossier)) if os.path.isdir(dossier) else []
        chemins = [os.path.join(dossier, nom) for nom in noms if nom.lower().endswith(".png")]
        facteur = echelles["cibles"][cle]
        return Planche(
            chemins,
            [duree_image(cle, source_etat, i) * 1000 for i in range(len(chemins))],
            sol=math.ceil(8 * facteur),
            facteur=facteur,
        )

    # ---------------------------------------------------------------- fenetres
    def construire_fenetres(self):
        self.fenetres = {}
        self.persos = {}
        for cle in NOMS:
            fenetre = self.fenetres[cle] = Fenetre(self.root)
            fenetre.top.bind("<ButtonPress-1>", lambda e, c=cle: self.debut_glisser(c, e))
            fenetre.top.bind("<B1-Motion>", self.glisser)
            fenetre.top.bind("<ButtonRelease-1>", self.fin_glisser)
            fenetre.top.bind("<Double-Button-1>", lambda e, c=cle: self.surprise(c))
            fenetre.top.bind("<ButtonRelease-3>", lambda e, c=cle: self.ouvrir_menu(c, e))
            self.persos[cle] = {"etat": "attente", "visible": False, "index": 0, "tours": 1, "suivant": 0.0,
                "geste": None, "sommeil": None, "image": None}
        self.placer()

    def ecran(self):
        """Gauche, haut, droite, bas de l'ensemble des ecrans."""
        g, h, l, b = (ctypes.windll.user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))
        return g, h, g + l, h + b

    def placer(self):
        gauche, haut, droite, bas = self.ecran()
        largeur = self.largeur_case * 2
        try:
            with open(FICHIER_POSITION, "r", encoding="utf-8") as f:
                donnees = json.load(f)
            x, y = int(donnees["x"]), int(donnees["y"])
        except (OSError, ValueError, KeyError, TypeError):
            # Par defaut : en bas de l'ecran principal.
            x = self.root.winfo_screenwidth() - largeur - 30
            y = self.root.winfo_screenheight() - self.hauteur_case - 90
        x = max(gauche + 40 - largeur, min(x, droite - 40))
        self.place = (x, max(haut, min(y, bas - 100)))

    def rang(self, cle):
        """Claude a gauche, les autres a droite (un seul est affiche a la fois)."""
        return 0 if cle == "claude" else 1

    def coin(self, cle, image):
        """Coin haut gauche de l'image d'un personnage a sa place."""
        x = self.place[0] + self.rang(cle) * self.largeur_case
        repos = self.images[cle]["attente"][0]
        bas = self.place[1] + self.ecart + (self.hauteur_case - repos.hauteur) // 2 + repos.hauteur - repos.sol
        return x + (self.largeur_case - image.largeur) // 2, bas + image.sol - image.hauteur

    def montrer(self, cle, image):
        self.persos[cle]["image"] = image
        if self.range or cle in self.trajets:
            if not self.masque and not self.anime:
                self.avancer_cachette(cle, 0.0)
        elif not self.masque and (cle != "claude" or self.vol is None):
            x, y = self.coin(cle, image)
            self.fenetres[cle].afficher(image, x + round(self.retard[0]), y + round(self.retard[1]))

    def fenetre_application(self):
        """La fenetre de France Student IA, ou None."""
        u = ctypes.WinDLL("user32")
        trouve = []
        if self.appli and u.IsWindow(wintypes.HWND(self.appli)) and u.IsWindowVisible(wintypes.HWND(self.appli)):
            return self.appli

        def voir(hwnd, _):
            classe, titre = ctypes.create_unicode_buffer(100), ctypes.create_unicode_buffer(200)
            u.GetClassNameW(wintypes.HWND(hwnd), classe, 100)
            if classe.value == "Tauri Window" and u.IsWindowVisible(wintypes.HWND(hwnd)):
                u.GetWindowTextW(wintypes.HWND(hwnd), titre, 200)
                if "francestudent" in titre.value.lower().replace(" ", ""):
                    trouve.append(hwnd)
            return True

        u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(voir), 0)
        self.appli = trouve[0] if trouve else None
        return self.appli

    # ------------------------------------------- mouvements en douceur
    def minuterie(self, nom, oui):
        """Horloge precise de Windows, seulement pendant qu'une chose bouge."""
        avant = bool(self.rapides)
        (self.rapides.add if oui else self.rapides.discard)(nom)
        if avant != bool(self.rapides):
            w = ctypes.windll.winmm
            (w.timeEndPeriod if avant else w.timeBeginPeriod)(1)

    def adoucir(self, duree, pas, fin=None):
        """Appelle pas(0 a 1) jusqu'a la fin, en ralentissant a l'arrivee."""
        debut, nom = time.monotonic(), object()

        def suite():
            t = min(1.0, (time.monotonic() - debut) / duree) if self.anime else 1.0
            self.minuterie(nom, t < 1)
            pas(1 - (1 - t) ** 3)
            if t < 1:
                self.root.after(7, suite)
            elif fin:
                fin()

        suite()

    def retarder(self, dx, dy):
        """Sa place vient de changer d'un coup : il la rejoint en glissant."""
        if self.anime:
            self.retard[0] += dx
            self.retard[1] += dy

    def avancer_retard(self, dt):
        r = self.retard
        if not any(r):
            return False
        for i in (0, 1):
            r[i], r[i + 2] = abri.ressort(r[i], r[i + 2], 0.0, 14, dt)
        if max(abs(r[0]), abs(r[1])) < 0.5:
            self.retard = [0.0] * 4
        self.replacer()
        return any(self.retard)

    def silhouette(self, cle):
        if cle not in self.rangees:
            self.rangees[cle] = Silhouette(self.images[cle]["attente"][0])
        return self.rangees[cle]

    def ancre(self, cle):
        """Le milieu de ses pieds quand il est chez lui."""
        s, (x, y) = self.silhouette(cle), self.coin(cle, self.images[cle]["attente"][0])
        return x + (s.g + s.d) / 2, y + s.b

    def partir(self, cle, chez_lui=True):
        x, y = self.ancre(cle) if chez_lui else self.abri.place
        petit = PETIT.get(cle, 0.5) / facteur_taille(cle, self.reglages["taille"])
        self.trajets[cle] = {"x": x, "y": y, "taille": 1.0 if chez_lui else petit, "part": 1.0 if chez_lui else 0.0,
            "vx": 0.0, "vy": 0.0, "vtaille": 0.0, "vpart": 0.0, "coin": self.abri.origine()}

    def avancer_cachette(self, cle, dt):
        """Un pas vers la cachette, ou vers chez lui. Vrai tant qu'il bouge."""
        s, f, m = self.silhouette(cle), self.fenetres[cle], self.trajets.get(cle)
        petit = PETIT.get(cle, 0.5) / facteur_taille(cle, self.reglages["taille"])
        if self.range:
            if not self.abri.pret:
                return False  # la cachette n'est pas encore reperee : il attend sans bouger
            place = self.abri.place
            if not m:
                if not place:
                    f.cacher()
                    return False
                self.partir(cle, False)
                m = self.trajets[cle]
            coin = self.abri.origine()
            m["x"] += coin[0] - m["coin"][0]  # la fenetre bouge : il reste colle a elle
            m["y"] += coin[1] - m["coin"][1]
            m["coin"] = coin
            if place:
                x, y = place[0] - round((s.d - s.g) * petit) / 2, place[1]
                if m["part"] < 0.03:  # il etait cache : il sort de terre au bon endroit
                    m.update(x=x, y=y, vx=0.0, vy=0.0, taille=petit, vtaille=0.0)
                part = PART_VISIBLE.get(cle, 0.65)
                if self.anime and math.hypot(m["x"] - x, m["y"] - y) > 40:
                    part = 1.0  # en chemin, on le voit en entier
                elif self.regarde(cle):
                    part = min(1.0, part + 0.3)
            else:
                x, y, part = m["x"], m["y"], 0.0  # application couverte : il s'enfonce
            but = {"x": x, "y": y, "taille": petit, "part": part}
        elif m:
            x, y = self.ancre(cle)
            but = {"x": x, "y": y, "taille": 1.0, "part": 1.0}
        else:
            return False
        for nom, force in (("x", 13), ("y", 13), ("taille", 13), ("part", 30 if not but["part"] else 14)):
            if self.anime:
                m[nom], m["v" + nom] = abri.ressort(m[nom], m["v" + nom], but[nom], force, dt)
            else:
                m[nom] = but[nom]
        arrive = max(abs(m["x"] - but["x"]), abs(m["y"] - but["y"])) < 0.5 and max(abs(m["taille"] - but["taille"]), abs(m["part"] - but["part"])) < 0.004
        if arrive:
            m.update(but, vx=0.0, vy=0.0, vtaille=0.0, vpart=0.0)
            if not self.range:
                del self.trajets[cle]
                self.montrer(cle, self.persos[cle]["image"] or self.images[cle]["attente"][0])
                return False
        if m["part"] < 0.03:
            f.cacher()
        else:
            image = s.dessiner(m["taille"], min(1.0, m["part"]))
            f.afficher(image, round(m["x"] - image.largeur / 2), round(m["y"]) - image.hauteur)
        return not arrive

    def regarde(self, cle):
        """Cache, il se redresse sous la souris, et jette un oeil de temps en temps."""
        if not self.anime:
            return False
        maintenant = time.monotonic()
        if maintenant > self.coucou + 1.2:
            self.coucou = maintenant + random.uniform(20, 50)
        return self.survole(cle) or (self.reglages["vivant"] and maintenant >= self.coucou)

    def prevenir_connecteur(self):
        """Range : le connecteur ne lit plus rien. Ressorti : il relit tout de suite."""
        self.abri.activer(self.range)
        if self.range:
            self.noyau.SetEvent(self.signal_range)
        else:
            self.noyau.ResetEvent(self.signal_range)
            self.noyau.SetEvent(self.signal_relire)

    def ranger(self, oui=True):
        """Cache le personnage derriere la barre du compte (un petit bout depasse), ou le ressort."""
        if self.range == oui:
            return
        self.mini.fermer()
        self.menu.fermer()
        self.voix.arreter()
        self.vol = self.glisse = None
        self.range = oui
        self.retard = [0.0] * 4
        for cle, perso in self.persos.items():
            if perso["visible"] and not self.masque and cle not in self.trajets and (oui and self.fenetres[cle].visible):
                self.partir(cle)
        self.regler("range", oui)
        self.prevenir_connecteur()
        for cle, perso in self.persos.items():
            if perso["visible"]:
                perso["sommeil"] = None  # son etat est garde : la reponse en cours continue peut-etre
                self.finir_geste(cle)
                if not oui and perso["etat"] == "attente":
                    self.commencer_geste(cle, "etirement" if cle == "claude" else "salut")
        self.derniere_action = time.monotonic()
        self.root.after_cancel(self.reveil)
        self.reveil = self.root.after(15, self.ticks)

    def contre_le_bord(self, e):
        """Vrai si la souris touche le bord gauche ou droit de l'ecran."""
        g, _, d, _ = self.zone_travail(e.x_root, e.y_root)
        return e.x_root <= g + BORD or e.x_root >= d - 1 - BORD

    def ranger_ici(self, cle, e):
        """Lache contre le bord de l'ecran : il va se cacher, et ressortira juste a cote."""
        if cle == "claude":
            self.poser_ici()
            self.vol = None
        g, _, d, _ = self.zone_travail(e.x_root, e.y_root)
        x, _, l, _ = self.corps(cle)
        self.partir(cle)  # il part de l'endroit ou on le lache
        self.place = (self.place[0] + round(max(g + 16, min(x, d - 16 - l)) - x), self.place[1])
        self.enregistrer_position()
        self.ranger()

    def replacer(self):
        for cle, perso in self.persos.items():
            if perso["visible"] and (perso["image"] or self.range):
                self.montrer(cle, perso["image"])

    def enregistrer_position(self):
        try:
            with open(FICHIER_POSITION, "w", encoding="utf-8") as f:
                json.dump({"x": self.place[0], "y": self.place[1]}, f)
        except OSError:
            pass

    # ---------------------------------------------------------------- souris
    def debut_glisser(self, cle, e):
        if self.range:
            self.glisse = {"cle": cle, "range": True}
            return
        if self.trajets.pop(cle, None):  # attrape en chemin : il est deja arrive
            self.montrer(cle, self.persos[cle]["image"])
        self.retard = [0.0] * 4
        self.glisse = {"cle": cle, "x": e.x_root, "y": e.y_root, "bouge": False,
            "place": (self.place[0], self.place[1] + self.ecart), "points": [(e.time, e.x_root, e.y_root)],
            "repere": (e.x_root, e.y_root)}
        if cle == "claude":
            if self.vol:  # rattrape en plein vol
                self.vol.porter(self.vol.at, (0.0, 0.0))
            self.glisse["at"] = self.vol.at if self.vol else self.maison()

    def glisser(self, e):
        g = self.glisse
        if not g or "range" in g:
            return
        dx, dy = e.x_root - g["x"], e.y_root - g["y"]
        porte = g["cle"] == "claude"
        if not g["bouge"] and not (porte and self.vol) and math.hypot(dx, dy) < 4:
            return
        g["bouge"] = True
        if porte:
            if not self.vol:
                self.persos["claude"]["geste"] = self.persos["claude"]["sommeil"] = None
                self.vol = clawd_vol.Vol(self.maison, self.bornes)
                self.dernier_pas = time.monotonic()
                self.root.after_cancel(self.reveil)
                self.reveil = self.root.after(1, self.ticks)
            g["points"].append((e.time, e.x_root, e.y_root))
            self.vol.porter((g["at"][0] + dx / UNITE, g["at"][1] + dy / UNITE), self.vitesse_souris(e.time))
            return
        self.ecart = 0
        self.place = (g["place"][0] + dx, g["place"][1] + dy)
        self.replacer()
        mx, my = e.x_root - g["repere"][0], e.y_root - g["repere"][1]
        if max(abs(mx), abs(my)) >= 4:
            g["repere"] = (e.x_root, e.y_root)
        if abs(mx) >= 4:
            self.commencer_geste(g["cle"], "marche_droite" if mx > 0 else "marche_gauche")

    def vitesse_souris(self, instant):
        """Vitesse sur les 90 dernieres millisecondes, comme dans l'application."""
        points = self.glisse["points"] = [p for p in self.glisse["points"] if instant - p[0] < 90]
        if len(points) < 2:
            return 0.0, 0.0
        (t0, x0, y0), (t1, x1, y1) = points[0], points[-1]
        duree = max(16, t1 - t0) / 1000 * UNITE
        return (x1 - x0) / duree, (y1 - y0) / duree

    def fin_glisser(self, e):
        g = self.glisse
        if not g:
            return
        if "range" in g:  # un clic sur le petit bout le ressort
            self.glisse = None
            self.ranger(False)
            return
        aimant = getattr(e, "state", 0) & 0x20000  # touche Alt : dans le coin le plus proche, comme Codex
        if g["cle"] == "claude":
            clawd = self.persos["claude"]
            if self.vol and not aimant and g.get("bouge") and self.contre_le_bord(e):
                self.ranger_ici("claude", e)
            elif self.vol and aimant:
                self.aimanter("claude", e)
            elif self.vol and self.reglages["retour"]:
                self.vol.lacher(self.vitesse_souris(e.time))
            elif self.vol:
                self.poser_ici()
            else:  # simple clic : il sort son ordinateur et on peut lui ecrire
                if clawd["etat"] == "attente" and not clawd["geste"]:
                    self.commencer_geste("claude", "ordinateur")
                self.mini.ouvrir()
        elif g["bouge"]:
            if aimant:
                self.aimanter(g["cle"], e)
            elif self.contre_le_bord(e):
                return self.ranger_ici(g["cle"], e)
            self.enregistrer_position()
            self.finir_geste(g["cle"])
        else:
            if g["cle"] in CHATS and self.persos[g["cle"]]["etat"] == "attente":
                self.commencer_geste(g["cle"], "ordinateur")
            self.mini.ouvrir()
        self.glisse = None

    def corps(self, cle):
        """Rectangle du corps d'un personnage a sa place."""
        if cle == "claude":  # ses pieds, au milieu de son corps
            x, y = (v * UNITE for v in self.maison())
            return x - 12 * TAILLE_CASE, y - 17 * TAILLE_CASE, 24 * TAILLE_CASE, 17 * TAILLE_CASE
        image = self.images[cle]["attente"][0]
        return self.sans_bords(cle, *self.coin(cle, image), image.largeur, image.hauteur)

    def sans_bords(self, cle, x, y, l, h):
        if cle in CHATS:  # le chat est couche : le haut de l'image est vide
            return x + l // 12, y + h * 9 // 16, l * 5 // 6, h * 7 // 16
        return x + l // 8, y + h // 7, l * 3 // 4, h * 5 // 6

    def aimanter(self, cle, e):
        """Change sa place pour le coin de l'ecran le plus proche de la souris."""
        g, h, d, b = self.zone_travail(e.x_root, e.y_root)
        a_gauche, en_haut = e.x_root < (g + d) / 2, e.y_root < (h + b) / 2
        rect = self.corps(cle)
        x = g + 16 if a_gauche else d - 16 - rect[2]
        y = h + 16 if en_haut else b - 16 - rect[3]
        avant = self.place
        self.place = (self.place[0] + round(x - rect[0]), self.place[1] + round(y - rect[1]))
        if cle != "claude":
            self.retarder(avant[0] - self.place[0], avant[1] - self.place[1])
        if cle == "claude":
            self.enregistrer_position()
            self.vol.lacher((0.0, 0.0))
        else:
            self.replacer()

    def survole(self, cle):
        """Vrai si la souris est sur le personnage (hors deplacement)."""
        f = self.fenetres[cle]
        x, y = self.root.winfo_pointerxy()
        if cle in CHATS and not self.range:  # sans ce qui l'entoure (bulle, ecran, flocons...)
            g, h, l, b = self.corps(cle)
            return not self.glisse and g <= x < g + l and h <= y < h + b
        return not self.glisse and f.x <= x < f.x + f.l and f.y <= y < f.y + f.h

    # --------------------------------------------------------- Clawd en vol
    def maison(self):
        """Les pieds de Clawd quand il est chez lui, dans l'unite de clawd_vol."""
        image = self.images["claude"]["attente"][0]
        x, y = self.coin("claude", image)
        return (x + image.largeur // 2) / UNITE, (y + image.hauteur - SOL) / UNITE

    def poser_ici(self):
        """Il atterrit la ou on le lache : c'est sa nouvelle place."""
        x, y = self.maison()
        self.place = (self.place[0] + round((self.vol.at[0] - x) * UNITE), self.place[1] + self.ecart + round((self.vol.at[1] - y) * UNITE))
        self.ecart = 0
        self.enregistrer_position()
        self.vol.lacher((0.0, 0.0))

    def bornes(self):
        return tuple(v / UNITE for v in self.ecran())

    def dessiner_vol(self):
        if self.vol and not self.masque:
            image = ImageVol(self.vol.dessin())
            x = round(self.vol.at[0] * UNITE) + image.gauche
            y = round(self.vol.at[1] * UNITE) + image.haut
            vue = self.fenetres["claude"].image
            if isinstance(vue, ImageVol) and vue.rectangles == image.rectangles:
                image = vue  # meme dessin : on deplace seulement la fenetre
            self.fenetres["claude"].afficher(image, x, y)

    def avancer_vol(self, maintenant):
        self.vol.avancer(maintenant - self.dernier_pas)
        self.dernier_pas = maintenant
        self.derniere_action = maintenant
        if self.vol.rentre:
            self.vol = None
            self.montrer("claude", self.persos["claude"]["image"])
        else:
            self.dessiner_vol()

    # ---------------------------------------------- bulles, menu et reglages
    def mascotte(self):
        """Rectangle du personnage affiche, sans ses bords vides, ou None."""
        if self.range:
            return None  # range : ni bulle ni mini-chat
        for cle in ("openai",) + CHATS + ("claude",):
            f = self.fenetres[cle]
            if cle in self.trajets and self.persos[cle]["visible"] and not self.masque:
                return tuple(int(v) for v in self.corps(cle))  # il revient : les bulles l'attendent a sa place
            if self.persos[cle]["visible"] and f.visible:
                if cle == "claude":
                    h = round(17 * TAILLE_CASE)
                    if isinstance(f.image, ImageVol):
                        return f.x, f.y, f.l, f.h
                    return f.x + f.l // 2 - round(12 * TAILLE_CASE), f.y + f.h - f.image.sol - h, round(24 * TAILLE_CASE), h
                if cle in CHATS:  # ses images n'ont pas toutes la meme taille
                    return tuple(int(v) for v in self.corps(cle))
                return self.sans_bords(cle, f.x, f.y, f.l, f.h)
        return None

    def zone_travail(self, x, y, entiere=False):
        """Gauche, haut, droite, bas de l'ecran ou se trouve ce point, sans la barre des taches."""
        class Info(ctypes.Structure):
            _fields_ = [("taille", wintypes.DWORD), ("ecran", wintypes.RECT), ("travail", wintypes.RECT), ("drapeaux", wintypes.DWORD)]

        u = ctypes.WinDLL("user32")
        u.MonitorFromPoint.restype = wintypes.HMONITOR
        u.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        u.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.c_void_p]
        info = Info(ctypes.sizeof(Info))
        u.GetMonitorInfoW(u.MonitorFromPoint(wintypes.POINT(x, y), 2), ctypes.byref(info))
        r = info.ecran if entiere else info.travail
        return r.left, r.top, r.right, r.bottom

    def regler(self, nom, valeur):
        self.reglages[nom] = valeur
        try:
            with open(FICHIER_REGLAGES, "w", encoding="utf-8") as f:
                json.dump(self.reglages, f)
        except OSError:
            pass

    def recevoir_quota(self, d):
        """Le quota lu sur la page « Usage » de l'application."""
        try:
            utilise, minutes = float(d["utilise"]), float(d.get("minutes") or 0)
        except (KeyError, TypeError, ValueError):
            return
        vu = time.time()
        self.regler("quota", {"reste": round(min(100, max(0, 100 - utilise))), "vu": vu, "fin": vu + minutes * 60 if minutes else 0})
        if self.menu.ouvert:
            self.menu.dessiner()

    def icone(self, cle):
        """Le personnage lui-meme, sans ses bords vides, pour le haut du menu."""
        chemin = self.images[cle]["attente"].chemins[0]
        if self.icones.get(cle, ("",))[0] != chemin:
            self.icones[cle] = (chemin, Silhouette(lire_image(chemin)).dessiner(1, 1.0))
        return self.icones[cle][1]

    def quota(self):
        """Pour le cercle en haut du menu : (part utilisee ou None, texte, quand il a ete lu)."""
        q, maintenant = self.reglages.get("quota"), time.time()
        if self.quota_en_lecture:
            return None, "…", "lecture"
        if not isinstance(q, dict) or not {"reste", "vu", "fin"} <= set(q) or q["fin"] and maintenant >= q["fin"] or maintenant - q["vu"] > 86400:
            return None, "Quota ?", "clique"
        jour = time.localtime(q["vu"])[:3] == time.localtime(maintenant)[:3]
        return (100 - q["reste"]) / 100, "%d %%" % (100 - q["reste"]), time.strftime("à %H:%M" if jour else "hier %H:%M", time.localtime(q["vu"]))

    def lire_quota(self, seul=False):
        """Un clic sur le cercle : la page « Usage » s'ouvre dans l'application, est lue, puis refermee."""
        if self.quota_en_lecture:
            return
        self.quota_en_lecture = not seul  # tout seul : l'ancien chiffre reste affiche en attendant
        self.quota_change = False
        self.prochain_quota = time.monotonic() + 90
        if not seul:
            self.menu.dessiner()

        def recu(d):
            self.quota_en_lecture = False
            if d and "utilise" in d:
                self.recevoir_quota(d)
            elif seul:  # pas de message : il reessaiera plus tard
                self.quota_change = True
                self.prochain_quota = time.monotonic() + 600
            else:
                self.bulles.informer("Quota illisible", (d or {}).get("erreur") or "La page « Usage » n'a pas répondu.", 12)
                if self.menu.ouvert:
                    self.menu.dessiner()

        self.demander(["quota", "seul"] if seul else ["quota"], recu)

    def surveiller_quota(self, maintenant):
        """Relit le quota tout seul apres une reponse, pendant une pause : la lecture prend le clavier trois secondes."""
        if maintenant < self.prochain_quota:
            return
        self.prochain_quota = maintenant + 2
        if not self.reglages["quota_auto"] or self.masque or self.range or self.vol or self.mini.top or self.voix.active or self.quota_en_lecture:
            return
        if not self.quota_change and self.quota()[0] is not None:
            return
        if not any(p["visible"] and p["etat"] in ("attente", "pret") for p in self.persos.values()):
            return  # une reponse est en cours, ou l'application est fermee
        if self.application_libre():
            self.lire_quota(True)

    def application_libre(self):
        """Vrai si l'utilisateur ne touche a rien : 1 minute, ou 2 s'il a l'application sous les yeux. Jamais en plein ecran."""
        class Info(ctypes.Structure):
            _fields_ = [("taille", ctypes.c_uint), ("instant", ctypes.c_uint)]

        u, k, info = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), Info(8, 0)
        u.GetForegroundWindow.restype = wintypes.HWND
        u.IsIconic.argtypes = [wintypes.HWND]
        k.GetTickCount.restype = wintypes.DWORD
        u.GetLastInputInfo(ctypes.byref(info))
        appli, devant = self.fenetre_application(), u.GetForegroundWindow()
        if not appli or u.IsIconic(appli):
            return False
        if (k.GetTickCount() - info.instant) & 0xFFFFFFFF < (120000 if devant == appli else 60000):
            return False
        if not devant or devant == appli:
            return devant == appli
        r, classe = wintypes.RECT(), ctypes.create_unicode_buffer(60)
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
        u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        u.GetWindowRect(devant, ctypes.byref(r))
        u.GetClassNameW(devant, classe, 60)
        g, h, d, b = self.zone_travail((r.left + r.right) // 2, (r.top + r.bottom) // 2, True)
        return classe.value in ("Progman", "WorkerW") or not (r.left <= g and r.top <= h and r.right >= d and r.bottom >= b)  # jeu, film

    def ouvrir_application(self, chat=None):
        """Met France Student IA au premier plan, sur la bonne discussion."""
        u = ctypes.WinDLL("user32")
        u.IsIconic.argtypes = u.SetForegroundWindow.argtypes = [wintypes.HWND]
        u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        hwnd = self.fenetre_application()
        if hwnd:
            if u.IsIconic(hwnd):
                u.ShowWindow(hwnd, 9)
            u.SetForegroundWindow(hwnd)
            if chat and chat.startswith("/chat/"):
                self.piloter("chat", chat=chat)

    def demander(self, options, retour):
        """Lit quelque chose dans l'application sans bloquer ; retour recoit la reponse (ou None)."""
        def travailler():
            try:
                r = subprocess.run([sys.executable, os.path.join(DOSSIER, "pilote.py"), *options], capture_output=True, cwd=DOSSIER, creationflags=0x08000000, timeout=30)
                donnees = json.loads(r.stdout.decode("utf-8"))
            except (OSError, ValueError, subprocess.SubprocessError):
                donnees = None
            self.file_evenements.put([{"reponse": donnees, "retour": retour}])

        threading.Thread(target=travailler, daemon=True).start()

    def piloter(self, action, texte="", chat=None, fichiers=()):
        """Demande a pilote.py d'agir dans l'application, sans bloquer l'animation."""
        if action == "dictee":
            self.ouvrir_application()
        if action == "envoyer" and not self.voix.active:  # on voit tout de suite que c'est parti
            self.bulles.informer(ENVOI, texte or "Pièce jointe", 240 if fichiers else 30)

        def lancer(*options, entree=""):
            r = subprocess.run([sys.executable, os.path.join(DOSSIER, "pilote.py"), *options], input=entree.encode("utf-8"),
                capture_output=True, cwd=DOSSIER, creationflags=0x08000000, timeout=240 if fichiers else 30)
            return r.stdout.decode("utf-8", "replace").strip() or "Action impossible."

        def travailler():
            try:
                ici = chat and chat.startswith("/chat/")
                if action == "chat":
                    resultat = lancer("chat", chat) if ici else "ok"
                else:
                    resultat = lancer(action, *fichiers, *(["--chat=" + chat] if ici else []), entree=texte)
            except (OSError, subprocess.SubprocessError):
                resultat = "Action impossible."
            self.file_evenements.put([{"fait": resultat, "texte": texte, "action": action, "fichiers": list(fichiers), "chat": chat}])

        threading.Thread(target=travailler, daemon=True).start()

    def changer_taille(self, taille):
        """Applique la taille choisie aux images chargees depuis leur source."""
        if self.reglages["taille"] == taille:
            return
        self.regler("taille", taille)
        self.recharger()

    def recharger(self):
        """Nouvelles images (autre taille ou autre personnage), sans changer l'etat."""
        ancien = [v * UNITE for v in self.maison()]  # en pixels : l'unite va changer
        self.vol = self.glisse = None
        self.charger_images()
        x, y = (v * UNITE for v in self.maison())
        self.place = (self.place[0] + round(ancien[0] - x), self.place[1] + round(ancien[1] - y))
        for cle, perso in self.persos.items():
            if not self.images[cle].get(perso["etat"]):
                perso["etat"] = "attente"
            if perso["visible"]:
                self.finir_geste(cle)

    def choisir_codex(self, nom):
        self.regler("codex", nom)
        self.recharger()
        if self.persos["openai"]["visible"]:
            self.commencer_geste("openai", "salut")
            self.saluer("openai")

    def saluer(self, cle):
        """Le premier bonjour de chaque personnage."""
        if self.range:
            return
        nom = {"claude": "clawd", "openai": self.reglages["codex"]}.get(cle, cle)
        if nom not in self.reglages["salues"]:
            self.regler("salues", self.reglages["salues"] + [nom])
            self.bulles.informer("Salut, moi c'est %s" % ("Claude" if cle == "claude" else CODEX.get(nom) or NOMS[cle]), "Je suis là pour t'aider à suivre tes discussions.")

    def surprise(self, cle):
        self.mini.fermer()  # le double-clic joue une animation, sans la barre
        jeux = [nom for nom in JOIES if self.images[cle].get(nom)]
        if jeux and self.persos[cle]["etat"] in ("attente", "travail") and not self.vol:
            self.commencer_geste(cle, random.choice(jeux))

    def regler_demande(self, demande):
        self.regler("demande", demande)
        self.masquer(demande)

    def masquer(self, masque):
        self.masque = masque
        if masque:
            self.mini.fermer()
            self.menu.fermer()
            for f in list(self.fenetres.values()) + self.bulles.fenetres():
                f.cacher()
        else:
            self.replacer()

    def ecouter_raccourci(self):
        """Ctrl+Alt+C montre ou range le personnage. Attend sans rien consommer."""
        u = ctypes.WinDLL("user32")
        # Ctrl+Alt+C : montrer ou ranger ; Ctrl+Alt+M : ecrire un message.
        if not any([u.RegisterHotKey(None, 1, 0x4003, 0x43), u.RegisterHotKey(None, 2, 0x4003, 0x4D)]):
            return
        message = wintypes.MSG()
        while u.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == 0x0312:
                self.file_evenements.put([{"raccourci": message.wParam}])

    def ouvrir_menu(self, cle, e):
        self.mini.fermer()
        self.menu.ouvrir(cle, e.x_root, e.y_root)
        if time.monotonic() > self.maj["prochaine"] - ENTRE_VERIFICATIONS + 60 and not self.maj["trouvee"]:
            self.verifier_maj()  # ouvrir le menu verifie aussi, au plus une fois par minute
        self.root.after_cancel(self.reveil)
        self.reveil = self.root.after(30, self.ticks)

    def nom_codex(self):
        return CODEX[self.reglages["codex"]]

    def personnages(self):
        return [(nom, titre) for nom, titre in CODEX.items() if nom == "codex" or os.path.isdir(os.path.join(DOSSIER_OFFICIEL, "openai_" + nom))]

    def jeux(self, cle):
        return [(nom, JEUX.get(nom[4:], nom[4:])) for nom in self.animations(cle)]

    def tailles(self):
        return TAILLES

    # ---------------------------------------------------------------- gestes
    def commencer_geste(self, cle, nom):
        """Joue une animation par-dessus l'etat en cours, sans le changer."""
        perso = self.persos[cle]
        if not perso["visible"] or not self.images[cle].get(nom):
            return
        if perso["geste"] and perso["geste"]["nom"] == nom:
            return
        planche = self.images[cle][nom]
        perso["geste"] = {"nom": nom, "index": 0, "suivant": time.monotonic() + planche.duree(0)}
        self.montrer(cle, planche[0])

    def finir_geste(self, cle):
        """Reprend l'animation de l'etat au debut, comme les applications."""
        perso = self.persos[cle]
        if perso["geste"] and perso["geste"]["nom"] != perso["etat"]:
            self.images[cle][perso["geste"]["nom"]].vider()
        perso["geste"] = None
        perso["index"] = 0
        planche = self.images[cle][perso["etat"]]
        perso["suivant"] = time.monotonic() + planche.duree(0)
        self.montrer(cle, planche[0])

    def inactivite(self, maintenant):
        """Secondes depuis le dernier clic ou la derniere touche (bouger la souris ne compte pas)."""
        class Info(ctypes.Structure):
            _fields_ = [("taille", ctypes.c_uint), ("instant", ctypes.c_uint)]

        u = ctypes.windll.user32
        info = Info(ctypes.sizeof(Info), 0)
        u.GetLastInputInfo(ctypes.byref(info))
        vu = (info.instant, self.root.winfo_pointerxy())
        clic = any([u.GetAsyncKeyState(bouton) & 0x8001 for bouton in (1, 2, 4)])
        if clic or (vu[0] != self.vu[0] and vu[1] == self.vu[1]):
            self.derniere_action = maintenant
        self.vu = vu
        return maintenant - self.derniere_action

    def sommeil(self, cle, perso, maintenant):
        """Regles du Clawd de l'application Claude : endormi, reveille. Le chat de Mistral fait pareil."""
        inactif = self.inactivite(maintenant)
        if perso["etat"] != "attente" or not self.images[cle].get("sieste"):
            self.derniere_action = maintenant
            return
        geste = perso["geste"]
        if perso["sommeil"]:
            if inactif < 1:
                perso["sommeil"] = None
                self.commencer_geste(cle, "etirement")
            elif geste and maintenant - perso["sommeil"] > IMMOBILE_APRES and geste["index"] == len(self.images[cle]["sieste"]) - 1:
                geste["suivant"] = maintenant + 3600
        elif inactif >= SOMMEIL_APRES and not geste:
            perso["sommeil"] = maintenant
            self.commencer_geste(cle, "sieste")

    def caresser(self, cle, perso):
        """Il ronronne une fois quand la souris passe sur lui ; s'il attendait d'etre vu, c'est fait."""
        dessus = self.survole(cle)
        if dessus and not self.caresse and not perso["sommeil"]:
            if perso["etat"] == "pret":
                perso["etat"] = "attente"
            if perso["etat"] == "attente" and not perso["geste"]:
                self.commencer_geste(cle, "jeu_Purring")
        self.caresse = dessus

    def vie_de_codex(self, cle, perso):
        """Il saute quand la souris passe sur lui."""
        geste = perso["geste"]
        if self.survole(cle):
            if not geste or geste["nom"] == "salut":
                self.commencer_geste(cle, "saut")
        elif geste and geste["nom"] == "saut":
            if perso["etat"] == "pret":
                perso["etat"] = "attente"  # la souris est passee dessus : c'est vu
            self.finir_geste(cle)

    # ------------------------------------------------------------ mises a jour
    def etat_maj(self):
        """Ce qui est ecrit dans les reglages."""
        if not os.path.isfile(os.path.join(DOSSIER, ".installed")):
            return "Copie de travail"
        return self.maj["texte"] or "Vérifier"

    def verifier_maj(self, manuel=False):
        """Demande a GitHub s'il existe une version plus recente, sans bloquer l'animation."""
        if self.maj["occupe"] or not os.path.isfile(os.path.join(DOSSIER, ".installed")):
            return
        self.maj.update(occupe=True, manuel=manuel, texte="Vérification…", prochaine=time.monotonic() + ENTRE_VERIFICATIONS)

        def travailler():
            try:
                import mise_a_jour
                resultat = mise_a_jour.version_plus_recente() or ""
            except Exception:
                resultat = None
            self.file_evenements.put([{"maj": resultat}])

        threading.Thread(target=travailler, daemon=True).start()

    def recevoir_maj(self, version):
        """version : plus recente, "" si tout est a jour, None si la verification a echoue."""
        maj = self.maj
        maj["occupe"] = False
        if version is not None:
            maj["trouvee"] = version or None
        maj["texte"] = maj["trouvee"] + " disponible" if maj["trouvee"] else "Impossible" if version is None else "À jour"
        if maj["trouvee"]:
            if maj["manuel"] or time.monotonic() >= maj["rappel"]:
                self.proposer_maj()
        else:
            self.bulles.liste.pop("maj", None)
            if maj["manuel"]:
                self.bulles.informer("Mise à jour", "Vérification impossible : es-tu connecté à Internet ?" if version is None else "Tu as déjà la dernière version (%s)." % VERSION)
        if self.menu.ouvert:
            self.menu.dessiner()

    def proposer_maj(self):
        """La bulle avec ses boutons. S'il est cache, elle apparait quand il ressort."""
        self.bulles.recevoir({"id": "maj", "niveau": "maj", "titre": "Mise à jour %s disponible" % self.maj["trouvee"],
            "texte": "Je l'installe maintenant ?", "boutons": [("Mettre à jour", "maj_oui"), ("Plus tard", "maj_non")]})

    def repondre_maj(self, action):
        if action == "maj_oui":
            self.installer_maj()
        elif action in ("maj_non", "fermer"):
            self.bulles.liste.pop("maj", None)
            self.maj["rappel"] = time.monotonic() + PLUS_TARD

    def surveiller_maj(self, maintenant):
        if maintenant >= self.maj["prochaine"]:
            self.verifier_maj()
    def installer_maj(self):
        """Telecharge et installe la nouvelle version ; le compagnon revient ensuite tout seul."""
        version = self.maj["trouvee"]
        if not version or self.maj["occupe"]:
            return
        self.bulles.liste.pop("maj", None)
        self.maj.update(occupe=True, texte="Installation…")
        visible = next((cle for cle in NOMS if self.persos[cle]["visible"]), None)
        if visible and not self.range:
            self.changer_etat(visible, "travail")
            self.bulles.informer("Mise à jour " + version, "Téléchargement en cours…", 120)
        os.environ["COMPAGNON_DONNEES"] = DOSSIER
        os.environ["COMPAGNON_PERSO"] = visible or ""

        def travailler():
            try:
                import mise_a_jour
                reussi = mise_a_jour.verifier_mise_a_jour(DOSSIER)
            except Exception:
                reussi = False
            self.file_evenements.put([{"maj_lancee": reussi, "perso": visible}])

        threading.Thread(target=travailler, daemon=True).start()

    def echec_maj(self, cle):
        """On reessaiera a la prochaine verification."""
        self.maj.update(occupe=False, trouvee=None, texte="Échec, nouvel essai plus tard")
        if cle and self.persos[cle]["visible"]:
            self.changer_etat(cle, "attente")
        if not self.range:
            self.bulles.informer("Mise à jour", "Ça n'a pas marché. Je réessaierai plus tard.")

    def annoncer_version(self):
        """Une fois apres une mise a jour : il dit qu'elle est installee."""
        if VERSION and self.reglages["version_vue"] != VERSION:
            if self.reglages["version_vue"] and not self.range:
                self.bulles.informer("Mise à jour installée", "Tu as maintenant la version %s." % VERSION, 12)
            self.regler("version_vue", VERSION)

    def action_en_cours(self):
        """Les animations qui vont avec ce que l'IA fait en ce moment (vide : rien de precis)."""
        encours = [b for b in self.bulles.liste.values() if b["niveau"] == "running"]
        if encours:
            texte = max(encours, key=lambda b: b["depuis"])["texte"][:80].lower()
            for mots, noms in ACTIVITES:
                if re.search(mots, texte):
                    return noms
        return ()

    def au_repos(self):
        """Les animations calmes, avec celles de l'heure et de la saison."""
        t = time.localtime()
        return CALMES + sum((noms for mois, heures, noms in MOMENTS if t.tm_mon in mois and t.tm_hour in heures), ())

    def spontane(self, cle, perso, maintenant):
        """De temps en temps, une petite animation en rapport avec ce qui se passe."""
        etat = perso["etat"]
        if perso["geste"] or perso["sommeil"] or etat not in ATTENTE_SPONTANE or not self.reglages["vivant"]:
            self.prochain_spontane = 0.0
            return
        noms = self.action_en_cours() if etat == "travail" else self.au_repos()
        if etat == "travail" and noms != self.activite:
            self.activite = noms
            self.prochain_spontane = maintenant if noms else 0.0  # nouvelle action : on la montre tout de suite
        if not self.prochain_spontane:
            self.prochain_spontane = maintenant + random.uniform(*ATTENTE_SPONTANE[etat])
        elif maintenant >= self.prochain_spontane:
            self.prochain_spontane = 0.0
            if cle == "openai":
                if etat == "travail":
                    self.finir_geste(cle)  # ses dessins s'arretent apres trois tours : il s'y remet
                return
            noms = [nom for nom in noms if self.images[cle].get(nom)]
            noms = [nom for nom in noms if nom != self.dernier_geste or len(noms) == 1]
            if noms:
                self.dernier_geste = random.choice(noms)
                self.commencer_geste(cle, self.dernier_geste)

    def animer(self, cle, perso, maintenant):
        if cle == "openai":
            self.vie_de_codex(cle, perso)
        else:
            self.sommeil(cle, perso, maintenant)
            if cle in CHATS:
                self.caresser(cle, perso)
        self.spontane(cle, perso, maintenant)
        geste = perso["geste"]
        courant = geste or perso
        if maintenant < courant["suivant"]:
            return
        etat = geste["nom"] if geste else perso["etat"]
        planche = self.images[cle][etat]
        courant["index"] += 1
        if courant["index"] >= len(planche):
            if geste and maintenant >= geste.get("fin", maintenant + 1):
                return self.finir_geste(cle)
            if planche.reprise is not None:
                courant["index"] = planche.reprise
            elif geste:
                return self.finir_geste(cle)
            elif REGLAGES[etat]["boucle"]:
                perso["index"] = 0
            else:
                perso["tours"] -= 1
                if perso["tours"] <= 0:
                    perso["etat"] = "attente"
                return self.finir_geste(cle)
        courant["suivant"] = maintenant + planche.duree(courant["index"])
        self.montrer(cle, planche[courant["index"]])

    # ------------------------------------------------------------------- etats
    def cacher(self, cle):
        self.persos[cle]["visible"] = False
        self.persos[cle]["geste"] = None
        if cle == "claude":
            self.vol = None
        if self.glisse and self.glisse["cle"] == cle:
            self.glisse = None
        self.trajets.pop(cle, None)
        self.fenetres[cle].cacher()
        for planche in self.images[cle].values():
            planche.vider()

    def changer_etat(self, cle, etat):
        if cle not in self.persos or etat not in REGLAGES:
            return False
        perso = self.persos[cle]
        apparait = not perso["visible"]
        if cle == "claude":
            perso["geste"] = perso["sommeil"] = None
            self.derniere_action = time.monotonic()
        else:
            if cle == "openai" or etat == "termine":
                etat = EQUIVALENTS_CODEX.get(etat, etat)
            if etat == "travail" and perso["etat"] == "travail" and not apparait:
                return True  # deja au travail : on ne coupe pas l'animation
            if cle in CHATS and etat != perso["etat"]:
                perso["geste"] = perso["sommeil"] = None  # un jeu ne continue pas pendant le travail
                self.derniere_action = time.monotonic()
        if not self.images[cle].get(etat):
            etat = "attente"
        planche = self.images[cle][etat]
        perso["etat"] = etat
        perso["index"] = 0
        perso["tours"] = 1 if planche.officielle else REGLAGES[etat].get("tours", 1)
        perso["suivant"] = time.monotonic() + planche.duree(0)
        perso["visible"] = True
        if not perso["geste"]:
            self.montrer(cle, planche[0])
        for nom, autre in self.images[cle].items():
            if nom != etat:
                autre.vider()  # une seule animation en memoire a la fois
        if cle == "claude" and apparait and etat == "attente":
            self.commencer_geste(cle, "ordinateur")
        if apparait:
            self.saluer(cle)
            if "COMPAGNON_PERSO" not in os.environ:
                self.annoncer_version()
        if cle != "claude" and apparait and etat == "attente" and not getattr(self, "deja_salue", False):
            self.deja_salue = True
            self.commencer_geste(cle, "salut")
        return True

    def tester(self, etat):
        """Applique une animation aux personnages affiches (surtout pour les tests)."""
        visibles = [cle for cle in NOMS if self.persos[cle]["visible"]]
        for cle in visibles or ["claude"]:
            self.changer_etat(cle, etat)

    def appliquer_evenements(self, evenements):
        for evt in evenements:
            if not isinstance(evt, dict):
                continue
            if evt.get("quitter"):
                self.fermer = True
                self.quitter()
                return
            if "maj" in evt:
                self.recevoir_maj(evt["maj"])
                continue
            if "maj_lancee" in evt:
                if evt["maj_lancee"]:
                    self.fermer = True
                    self.quitter()
                    return
                self.echec_maj(evt["perso"])
                continue
            if evt.get("montrer"):
                self.masquer(False)
                self.ranger(False)
                continue
            if evt.get("bulle"):
                self.bulles.recevoir(evt["bulle"])
                if evt["bulle"].get("niveau") in ("review", "failed"):
                    self.quota_change = True
                self.voix.nouvelle(evt["bulle"])
                continue
            if "voix" in evt:
                (self.dictee if evt["de"] is self.dictee.programme else self.voix).recevoir(evt["voix"], evt["de"])
                continue
            if evt.get("raccourci") == 2:
                self.ranger(False)
                if self.masque:
                    self.masquer(False)
                self.mini.ouvrir()
                continue
            if evt.get("raccourci"):
                if self.range:
                    self.masquer(False)
                    self.ranger(False)
                elif self.reglages["demande"]:
                    self.masquer(not self.masque)
                elif any(perso["visible"] for perso in self.persos.values()):
                    self.ranger()
                continue
            if "retour" in evt:
                evt["retour"](evt["reponse"])
                continue
            if "quota" in evt:
                self.recevoir_quota(evt["quota"])
                continue
            if "fait" in evt:
                if self.bulles.liste.get("info", {}).get("titre") == ENVOI:
                    self.bulles.liste.pop("info")
                if self.voix.active and evt["action"] == "envoyer":
                    if evt["fait"] != "ok":
                        self.voix.echec_envoi(evt["fait"])
                elif evt["fait"] != "ok":
                    self.bulles.informer("Ça n'a pas marché", evt["fait"], 12)
                    if evt["texte"] or evt["fichiers"]:  # le message n'est pas perdu : il revient dans la barre
                        self.mini.ouvrir(evt.get("chat"))
                        if self.mini.top:
                            if evt["texte"]:
                                self.mini.effacer_invite()
                                self.mini.texte.set(evt["texte"])
                            if evt["fichiers"]:
                                self.mini.joindre(evt["fichiers"])
                continue
            personnage = str(evt.get("personnage", "lesdeux")).strip().lower()
            etat = str(evt.get("etat", "attente")).strip().lower()
            etat = ALIAS_ETATS.get(etat, etat)
            if etat not in REGLAGES and etat not in ETATS_CACHER:
                continue
            if personnage in ("lesdeux", "both") and etat not in ETATS_CACHER:
                cibles = ["claude", "openai"]
            elif personnage in ("lesdeux", "tous", "both", "all", "*"):
                cibles = list(NOMS)
            elif personnage in self.persos:
                cibles = [personnage]
            else:
                continue
            if etat in ETATS_CACHER:
                for cle in cibles:
                    self.cacher(cle)
                continue
            for cle in cibles:
                self.changer_etat(cle, etat)

    def etats_actuels(self):
        return {
            cle: {"affiche": self.persos[cle]["visible"], "etat": self.persos[cle]["etat"]}
            for cle in NOMS
        }

    def zones_notifications(self):
        """Rectangles des notifications Windows affichees en ce moment."""
        user32 = ctypes.windll.user32
        user32.FindWindowExW.restype = wintypes.HWND
        user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
        zones = []
        hwnd = None
        for _ in range(200):
            hwnd = user32.FindWindowExW(None, hwnd, "Windows.UI.Core.CoreWindow", None)
            if not hwnd:
                break
            poignee = wintypes.HWND(hwnd)
            titre = ctypes.create_unicode_buffer(200)
            user32.GetWindowTextW(poignee, titre, 200)
            if "notification" not in titre.value.lower() or not user32.IsWindowVisible(poignee):
                continue
            masquee = wintypes.DWORD()
            ctypes.windll.dwmapi.DwmGetWindowAttribute(poignee, 14, ctypes.byref(masquee), 4)
            r = wintypes.RECT()
            if not masquee.value and user32.GetWindowRect(poignee, ctypes.byref(r)):
                zones.append((r.left, r.top, r.right, r.bottom))
        return zones

    def eviter_notifications(self):
        """Windows garde ses notifications au-dessus de tout : on s'ecarte."""
        if self.glisse or self.vol or self.range:
            return
        x, y = self.place
        visibles = [self.rang(cle) for cle in NOMS if self.persos[cle]["visible"]]
        gauche = x + min(visibles) * self.largeur_case
        droite = x + (max(visibles) + 1) * self.largeur_case
        nouveau = y
        for g, h, d, b in self.zones_notifications():
            if g < droite and d > gauche and h < nouveau + self.hauteur_case and b > nouveau:
                au_dessus = h - self.hauteur_case - 10
                nouveau = au_dessus if au_dessus >= 0 or h < 0 else b + 10
        if nouveau - y != self.ecart:
            self.retarder(0, y + self.ecart - nouveau)
            self.ecart = nouveau - y
            self.replacer()

    def rester_devant(self, fenetre):
        """Garde le personnage devant les fenetres, mais derriere la barre des taches.

        L'ordre n'est modifie que s'il est mauvais : sinon, simple verification.
        """
        u = ctypes.windll.user32
        if not getattr(self, "appels_prets", False):
            self.appels_prets = True
            H = wintypes.HWND
            u.GetWindow.restype = u.FindWindowExW.restype = H
            u.GetWindow.argtypes = [H, wintypes.UINT]
            u.FindWindowExW.argtypes = [H, H, wintypes.LPCWSTR, wintypes.LPCWSTR]
            u.SetWindowPos.argtypes = [H, H] + [ctypes.c_int] * 4 + [wintypes.UINT]
            u.GetWindowRect.argtypes = [H, ctypes.c_void_p]
            u.GetClassNameW.argtypes = [H, wintypes.LPWSTR, ctypes.c_int]
            u.GetWindowLongW.argtypes = [H, ctypes.c_int]
            u.IsWindowVisible.argtypes = [H]

        moi = fenetre.hwnd
        gauche, haut = fenetre.x, fenetre.y
        droite, bas = gauche + fenetre.l, haut + fenetre.h

        def recouvre(hwnd):
            r = wintypes.RECT()
            if not u.IsWindowVisible(hwnd) or not u.GetWindowRect(hwnd, ctypes.byref(r)):
                return False
            return r.left < droite and r.right > gauche and r.top < bas and r.bottom > haut

        # Barres des taches qui touchent le personnage. En plein ecran, Windows leur
        # retire le style "toujours visible" (8) : on ne les remonte alors pas.
        barres = []
        for classe in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            hwnd = u.FindWindowExW(None, None, classe, None)
            while hwnd:
                if u.GetWindowLongW(hwnd, -20) & 8 and recouvre(hwnd):
                    barres.append(hwnd)
                hwnd = u.FindWindowExW(None, hwnd, classe, None)

        # Fenetres placees devant le personnage en ce moment.
        devant = set()
        nous = [f.hwnd for f in list(self.fenetres.values()) + self.bulles.fenetres() + [self.menu.fenetre] if f]
        if self.mini.top:
            nous.append(ctypes.windll.user32.GetParent(self.mini.top.winfo_id()))
        gene = not u.GetWindowLongW(moi, -20) & 8
        hwnd = u.GetWindow(moi, 3)
        for _ in range(500):
            if not hwnd:
                break
            devant.add(hwnd)
            if hwnd not in barres and hwnd not in nous and recouvre(hwnd):
                nom = ctypes.create_unicode_buffer(100)
                u.GetClassNameW(hwnd, nom, 100)
                masquee = wintypes.DWORD()
                ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(masquee), 4)
                if nom.value != "Windows.UI.Core.CoreWindow" and not masquee.value:
                    gene = True
            hwnd = u.GetWindow(hwnd, 3)

        if gene or not devant.issuperset(barres):
            # -1 = toujours devant ; 0x0213 = sans bouger, redimensionner ni activer.
            u.SetWindowPos(moi, -1, 0, 0, 0, 0, 0x0213)
            for barre in barres:
                u.SetWindowPos(barre, -1, 0, 0, 0, 0, 0x4213)

    def ticks(self):
        """Une erreur imprevue ne doit jamais figer le personnage : on la note et on continue."""
        try:
            self.avancer()
        except Exception:
            if self.fermer:
                return
            try:
                with open(os.path.join(DOSSIER, "erreurs.log"), "w", encoding="utf-8") as f:
                    traceback.print_exc(file=f)
            except OSError:
                pass
            self.root.after_cancel(self.reveil)
            self.reveil = self.root.after(300, self.ticks)

    def avancer(self):
        maintenant = time.monotonic()
        if maintenant >= getattr(self, "prochain_devant", 0.0):
            self.prochain_devant = maintenant + (2 if self.range else 0.5)
            visibles = [cle for cle in NOMS if self.persos[cle]["visible"]]
            for cle in visibles:
                self.rester_devant(self.fenetres[cle])
            for f in self.bulles.fenetres():
                self.rester_devant(f)
            if self.menu.ouvert:
                self.rester_devant(self.menu.fenetre)
            if visibles:
                self.eviter_notifications()

        try:
            while True:
                self.appliquer_evenements(self.file_evenements.get_nowait())
                if self.fermer:
                    return
        except queue.Empty:
            pass

        dt = min(0.04, maintenant - self.dernier_avance)
        self.dernier_avance = maintenant
        if self.vol:
            self.avancer_vol(maintenant)
        bouge = self.avancer_retard(dt)
        for cle, perso in self.persos.items():
            if not perso["visible"] or (cle == "claude" and self.vol):
                continue
            if self.range or cle in self.trajets:
                if not self.masque:
                    bouge = self.avancer_cachette(cle, dt) or bouge
            else:
                self.animer(cle, perso, maintenant)
        if self.reglages["demande"] and not self.range and not self.masque and not self.mini.top and not self.menu.ouvert and ctypes.windll.user32.GetAsyncKeyState(1) & 0x8000:
            x, y = self.root.winfo_pointerxy()
            if not any(f.x <= x < f.x + f.l and f.y <= y < f.y + f.h for f in list(self.fenetres.values()) + self.bulles.fenetres()):
                self.masquer(True)  # clic ailleurs : il se range
        self.menu.actualiser()
        self.voix.actualiser(maintenant)
        self.bulles.actualiser(maintenant)
        self.surveiller_maj(maintenant)
        self.surveiller_quota(maintenant)

        # Reveil suivant : au prochain changement d'image, sinon dans 250 ms
        # (500 ms quand aucun personnage n'est affiche, tres vite pendant un vol).
        rapide = bool(self.vol or bouge or self.menu.bouge)
        self.minuterie("dessin", rapide)
        if rapide or self.menu.ouvert:
            self.reveil = self.root.after(7 if rapide else 15, self.ticks)
            return
        if self.range:  # immobile : on surveille seulement la barre du compte et son menu
            self.reveil = self.root.after(200 if self.abri.calme else 40, self.ticks)
            return
        echeance = maintenant + 0.5
        for perso in self.persos.values():
            if perso["visible"]:
                echeance = min(echeance, maintenant + 0.25, (perso["geste"] or perso)["suivant"])
        self.reveil = self.root.after(max(15, int((echeance - time.monotonic()) * 1000) + 1), self.ticks)

    # ------------------------------------------------------------------ reseau
    def demarrer_serveur(self):
        GestionnaireHTTP.app = self
        for port in range(PORT_DEPART, PORT_DEPART + NB_PORTS):
            try:
                serveur = Serveur(("127.0.0.1", port), GestionnaireHTTP)
            except OSError:
                continue
            serveur.daemon_threads = True
            threading.Thread(target=serveur.serve_forever, daemon=True).start()
            self.serveur = serveur
            self.serveur_actif = True
            self.port_actif = port
            return
        self.serveur_actif = False

    def quitter(self):
        self.voix.arreter()
        self.enregistrer_position()
        if self.serveur is not None:
            try:
                self.serveur.shutdown()
                self.serveur.server_close()
            except Exception:
                pass
        try:
            self.root.destroy()
        except Exception:
            pass


def main():
    app = Application()
    app.masque = app.reglages["demande"]
    if "--installation-maj" in sys.argv:
        index = sys.argv.index("--installation-maj")
        if len(sys.argv) != index + 3:
            raise ValueError("Les marqueurs de mise à jour sont absents.")
        marqueur_pret, marqueur_termine = sys.argv[index + 1:index + 3]
        afficher_installation_mise_a_jour(app)
        app.bulles.actualiser(time.monotonic())
        app.root.update()
        with open(marqueur_pret, "w", encoding="ascii"):
            pass

        def attendre_fin():
            if os.path.isfile(marqueur_termine):
                app.quitter()
            else:
                app.root.after(200, attendre_fin)

        app.root.after(200, attendre_fin)
    elif "--cache" in sys.argv:  # lance par lanceur.pyw : cache jusqu'a l'ouverture de l'app
        app.cacher("claude")
        app.bulles.oublier()
    app.root.mainloop()


def afficher_installation_mise_a_jour(app):
    cle = os.environ.get("COMPAGNON_PERSO", "claude")
    if app.range or cle not in NOMS:  # il etait cache : la mise a jour reste discrete
        app.cacher("claude")
        return
    app.masque = False
    if cle != "claude":
        app.cacher("claude")
    app.changer_etat(cle, "travail")
    app.bulles.informer(
        "Mise à jour",
        "Installation de la mise à jour en cours",
        3600,
    )


if __name__ == "__main__":
    main()
