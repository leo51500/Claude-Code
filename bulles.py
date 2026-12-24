"""Bulles d'activite, compteur et mini-chat, sur le modele de Codex."""
import ctypes
import os
import re
import time
import tkinter as tk
import winreg
from ctypes import byref, c_float, c_int, c_uint, c_void_p
from tkinter import filedialog

# Couleurs et durees de l'application Codex, en plus compact.
LARGEUR = 240
BARRE = 30     # hauteur de la barre de message
APERCU = 150   # hauteur de la reponse affichee au-dessus
RAYON = 32
MARGE = 20     # place pour l'ombre autour des bulles
FONDU = 0.18   # secondes
ONGLET = (22, 64)  # mini-chat range au bord de l'ecran
PRIORITES = {"voix": -1, "waiting": 0, "maj": 0.5, "failed": 1, "review": 2, "running": 3, "info": 4}
LIBELLES = {"voix": "", "maj": "", "waiting": "A besoin de toi", "failed": "Bloqué", "review": "Prêt", "running": "Réfléchit…", "info": ""}
COULEURS = {"voix": 0xFF6E9BFA, "maj": 0xFF6E9BFA, "waiting": 0xFFE5A50A, "failed": 0xFFE5484D, "review": 0xFF30A46C, "running": 0xFF8E8E8E, "info": 0xFF6E9BFA}
BOUTONS = {
    "voix": [],
    "maj": [],
    "waiting": [("Autoriser", "autoriser"), ("Refuser", "refuser")],
    "failed": [("Répondre", "repondre")],
    "review": [("Répondre", "repondre")],
    "running": [("Arrêter", "arreter")],
    "info": [],
}


ECHELLES = {0: 0.85, 0.6: 0.9, 1: 1.0, 1.5: 1.2}  # taille du personnage : celle des bulles et de la barre (toujours lisibles)
ECHELLE = POINT = 1.0


def regler_echelle(taille, racine):
    global ECHELLE, POINT
    ECHELLE, POINT = ECHELLES.get(taille, 1.0), racine.winfo_fpixels("1p")


def px(valeur):
    """Une mesure de l'application, a la taille choisie."""
    return round(valeur * ECHELLE)


def police(nom, points, *style):
    return (nom, -max(8, round(points * POINT * ECHELLE)), *style)


def theme_clair():
    try:
        chemin = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, chemin) as cle:
            return bool(winreg.QueryValueEx(cle, "AppsUseLightTheme")[0])
    except OSError:
        return False


def choix_proposes(texte):
    """« 1. … 2. … Lequel ? » : les numeros auxquels on peut repondre d'un clic."""
    texte = texte.rstrip(" *»")
    if not texte.endswith("?"):
        return 0
    suite = 0
    for numero in re.findall(r"(?:^|\s)([1-9])[.)] ", texte):
        if int(numero) == suite + 1 or numero == "1":
            suite = int(numero)
    return suite if 2 <= suite <= 5 else 0


def duree_lisible(secondes):
    return "%d s" % secondes if secondes < 60 else "%d min %02d" % divmod(secondes, 60)


class Dessin:
    """Petite feuille de dessin aux bords lisses (GDI+, fourni avec Windows)."""

    g = None
    polices = {}

    def __init__(self, largeur, hauteur, echelle=1.0):
        if Dessin.g is None:
            Dessin.g = ctypes.WinDLL("gdiplus")
            jeton = c_void_p()
            entree = (ctypes.c_ulonglong * 3)(1, 0, 0)
            self.g.GdiplusStartup(byref(jeton), entree, None)
        largeur, hauteur = round(largeur * echelle), round(hauteur * echelle)
        self.largeur, self.hauteur = largeur, hauteur
        self.memoire = (ctypes.c_ubyte * (largeur * hauteur * 4))()
        self.image, self.toile = c_void_p(), c_void_p()
        self.g.GdipCreateBitmapFromScan0(largeur, hauteur, largeur * 4, 0xE200B, self.memoire, byref(self.image))
        self.g.GdipGetImageGraphicsContext(self.image, byref(self.toile))
        self.g.GdipSetSmoothingMode(self.toile, 4)
        self.g.GdipSetTextRenderingHint(self.toile, 4)
        if echelle != 1:  # on dessine avec les mesures d'origine, Windows agrandit ou reduit
            self.g.GdipScaleWorldTransform(self.toile, c_float(echelle), c_float(echelle), 0)

    def brosse(self, couleur):
        b = c_void_p()
        self.g.GdipCreateSolidFill(c_uint(couleur), byref(b))
        return b

    def plume(self, couleur, epaisseur):
        p = c_void_p()
        self.g.GdipCreatePen1(c_uint(couleur), c_float(epaisseur), 2, byref(p))
        self.g.GdipSetPenStartCap(p, 2)
        self.g.GdipSetPenEndCap(p, 2)
        return p

    def rond(self, x, y, l, h, r, couleur, contour=None):
        r = min(r, l / 2, h / 2)
        chemin = c_void_p()
        self.g.GdipCreatePath(0, byref(chemin))
        for cx, cy, angle in ((x, y, 180), (x + l - 2 * r, y, 270), (x + l - 2 * r, y + h - 2 * r, 0), (x, y + h - 2 * r, 90)):
            self.g.GdipAddPathArc(chemin, c_float(cx), c_float(cy), c_float(2 * r), c_float(2 * r), c_float(angle), c_float(90))
        self.g.GdipClosePathFigure(chemin)
        b = self.brosse(couleur)
        self.g.GdipFillPath(self.toile, b, chemin)
        self.g.GdipDeleteBrush(b)
        if contour is not None:
            p = self.plume(contour, 1)
            self.g.GdipDrawPath(self.toile, p, chemin)
            self.g.GdipDeletePen(p)
        self.g.GdipDeletePath(chemin)

    def arc(self, x, y, d, debut, angle, couleur, epaisseur=2):
        p = self.plume(couleur, epaisseur)
        self.g.GdipDrawArc(self.toile, p, c_float(x), c_float(y), c_float(d), c_float(d), c_float(debut), c_float(angle))
        self.g.GdipDeletePen(p)

    def traits(self, points, couleur, epaisseur=1.7):
        p = self.plume(couleur, epaisseur)
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            self.g.GdipDrawLine(self.toile, p, c_float(x0), c_float(y0), c_float(x1), c_float(y1))
        self.g.GdipDeletePen(p)

    def poser_image(self, image, x, y, l, h):
        """Pose une image dans ce cadre, sans la deformer, au milieu."""
        k = min(l / image.largeur, h / image.hauteur)
        points, source = ctypes.create_string_buffer(image.pixels(), image.largeur * image.hauteur * 4), c_void_p()
        self.g.GdipCreateBitmapFromScan0(image.largeur, image.hauteur, image.largeur * 4, 0xE200B, points, byref(source))
        self.g.GdipSetInterpolationMode(self.toile, 7)
        self.g.GdipDrawImageRect(self.toile, source, c_float(x + (l - image.largeur * k) / 2), c_float(y + (h - image.hauteur * k) / 2), c_float(image.largeur * k), c_float(image.hauteur * k))
        self.g.GdipDisposeImage(source)

    def police(self, taille, gras):
        if (taille, gras) not in self.polices:
            famille, police = c_void_p(), c_void_p()
            self.g.GdipCreateFontFamilyFromName(ctypes.c_wchar_p("Segoe UI"), None, byref(famille))
            self.g.GdipCreateFont(famille, c_float(taille), 1 if gras else 0, 2, byref(police))
            self.polices[taille, gras] = police
        return self.polices[taille, gras]

    def format(self, une_ligne, centre):
        f = c_void_p()
        self.g.GdipCreateStringFormat(0x3000 if une_ligne else 0x2000, 0, byref(f))
        self.g.GdipSetStringFormatTrimming(f, 3)
        if centre:
            self.g.GdipSetStringFormatAlign(f, 1)
            self.g.GdipSetStringFormatLineAlign(f, 1)
        return f

    def texte(self, texte, x, y, l, h, couleur, taille=13, gras=False, une_ligne=True, centre=False):
        f, b = self.format(une_ligne, centre), self.brosse(couleur)
        zone = (c_float * 4)(x, y, l, h)
        self.g.GdipDrawString(self.toile, ctypes.c_wchar_p(texte), c_int(-1), self.police(taille, gras), zone, f, b)
        self.g.GdipDeleteBrush(b)
        self.g.GdipDeleteStringFormat(f)

    def largeur_texte(self, texte, taille=13, gras=False):
        f, zone, boite = self.format(True, False), (c_float * 4)(0, 0, 2000, 100), (c_float * 4)()
        self.g.GdipMeasureString(self.toile, ctypes.c_wchar_p(texte), c_int(-1), self.police(taille, gras), zone, f, boite, None, None)
        self.g.GdipDeleteStringFormat(f)
        return boite[2]

    def finir(self):
        self.g.GdipDeleteGraphics(self.toile)
        self.g.GdipDisposeImage(self.image)
        self.donnees = bytes(self.memoire)
        self.memoire = None
        return self

    def pixels(self):
        return self.donnees


def a_cote(mascotte, zone):
    """Bord gauche d'une bulle posee a cote du personnage, en laissant de la place a ses animations, ou None."""
    x, _, l, _ = mascotte
    ecart = max(16, l // 2)
    if x + l + ecart + px(LARGEUR) + 8 <= zone[2]:
        return x + l + ecart
    if x - ecart - px(LARGEUR) - 8 >= zone[0]:
        return x - ecart - px(LARGEUR)
    return None


class Bulles:
    def __init__(self, app, fabrique):
        self.app = app
        self.fabrique = fabrique
        self.fenetre = self.pastille = None
        self.liste = {}
        self.cartes = []
        self.zones = []
        self.depliees = False
        self.cle = self.cle_pastille = None
        self.cote = None      # ou est la bulle : "dessous", "cote" ou "dessus"
        self.coin = None      # son coin, avant glissement
        self.decalage, self.glissement = (0, 0), 0  # elle glisse quand elle change de cote
        self.fondu = 0      # numero du fondu en cours : un nouveau remplace l'ancien
        self.sort = False   # la bulle est en train de disparaitre

    def fenetres(self):
        return [f for f in (self.fenetre, self.pastille) if f and f.visible]

    def recevoir(self, d):
        """Une nouvelle du connecteur ; niveau "vu" : la discussion a ete lue."""
        ident = str(d.get("id") or "discussion")
        if any(ident == m["id"] for m in self.app.reglages["sourdine"]):
            self.liste.pop(ident, None)
            return
        if d.get("niveau") == "vu":
            if self.liste.get(ident, {}).get("niveau") in ("review", "failed"):
                del self.liste[ident]
            return
        if d.get("niveau") == "retire":
            self.liste.pop(ident, None)
            return
        if d.get("niveau") in PRIORITES:
            duree = {"failed": 3600, "review": 7 * 86400}.get(d["niveau"], d.get("duree", 86400))
            ancien = self.liste.get(ident, {})
            complet = str(d.get("complet") or d.get("texte") or "")[:2500]
            suite = ancien.get("niveau") in ("running", "waiting")
            depuis = time.monotonic() - d["ecoule"] if "ecoule" in d else ancien["depuis"] if suite else time.monotonic()
            self.liste[ident] = {"id": ident, "niveau": d["niveau"], "titre": str(d.get("titre") or ancien.get("titre") or "Discussion")[:120],
                "texte": " ".join(str(d.get("texte") or LIBELLES[d["niveau"]]).split())[:300], "fin": time.monotonic() + duree,
                "boutons": d.get("boutons"), "actions": [str(a)[:120] for a in d.get("actions") or []][-4:],
                "question": d["niveau"] == "review" and complet.rstrip(" *»").endswith("?"), "complet": complet, "depuis": depuis,
                "fichiers": [str(f)[:60] for f in d.get("fichiers") or []], "choix": choix_proposes(complet) if d["niveau"] == "review" else 0}
            self.app.mini.nouvelle(self.liste[ident])

    def informer(self, titre, texte, duree=8):
        self.recevoir({"id": "info", "niveau": "info", "titre": titre, "texte": texte, "duree": duree})

    def sourdine(self, n):
        """Plus aucune bulle pour cette discussion, jusqu'a ce qu'on la reactive dans le menu."""
        if n["id"].startswith("/chat/"):
            self.app.regler("sourdine", self.app.reglages["sourdine"] + [{"id": n["id"], "titre": n["titre"][:50]}])
        self.liste.pop(n["id"], None)

    def fondre(self, vers):
        """Apparition ou disparition en douceur, comme dans Codex."""
        self.fondu += 1
        numero, f, de, debut = self.fondu, self.fenetre, self.fenetre.opacite, time.monotonic()

        def pas():
            if numero != self.fondu or not f.visible:
                return
            t = min(1, (time.monotonic() - debut) / FONDU)
            f.voiler(round(de + (vers - de) * (1 - (1 - t) ** 2)))
            if t < 1:
                self.app.root.after(15, pas)
            elif not vers:
                f.cacher()

        pas()

    def oublier(self):
        self.liste.clear()
        self.actualiser(time.monotonic())

    def actualiser(self, maintenant):
        for ident in [i for i, n in self.liste.items() if maintenant > n["fin"]]:
            del self.liste[ident]
        mascotte = self.app.mascotte()
        tri = sorted(self.liste.values(), key=lambda n: (PRIORITES[n["niveau"]], -n["fin"]))
        montrer = mascotte and tri and (self.app.reglages["bulles"] or tri[0]["niveau"] in ("info", "voix", "maj"))
        if len(tri) < 2:
            self.depliees = False
        if not mascotte and self.app.mini.cote:
            self.app.mini.fermer()
        if montrer:
            if not self.fenetre:
                self.fenetre = self.fabrique(self.app.root)
                self.fenetre.top.bind("<ButtonRelease-1>", self.clic)
            nouvelle = not self.fenetre.visible or self.sort
            if not self.fenetre.visible:
                self.fenetre.opacite = 0
            self.derriere = 0 if self.depliees else min(2, len(tri) - 1)
            self.placer_cartes(tri[:4] if self.depliees else tri[:1], mascotte, maintenant)
            if nouvelle:
                self.sort = False
                self.fondre(255)
        elif self.fenetre and self.fenetre.visible:
            self.cle = None
            if not self.sort:
                self.sort = True
                self.fondre(0)
        nombre = len([n for n in tri if n["niveau"] not in ("info", "voix", "maj")])
        if mascotte and nombre and (nombre > 1 or not self.app.reglages["bulles"]):
            if not self.pastille:
                self.pastille = self.fabrique(self.app.root)
                self.pastille.top.bind("<ButtonRelease-1>", self.clic_pastille)
            niveau = next(n["niveau"] for n in tri if n["niveau"] not in ("info", "voix", "maj"))
            if self.cle_pastille != (nombre, niveau, ECHELLE):
                self.cle_pastille = (nombre, niveau, ECHELLE)
                d = Dessin(24, 24, ECHELLE)
                d.rond(0.5, 0.5, 23, 23, 12, COULEURS[niveau], 0x40FFFFFF)
                d.texte(str(nombre), 0, 0, 24, 24, 0xFFFFFFFF, 12, True, True, True)
                self.image_pastille = d.finir()
            x, y, l, h = mascotte
            if montrer and self.coin:  # au bout de la bulle, jamais sur le personnage
                self.pastille.afficher(self.image_pastille, self.coin[0] + px(MARGE + LARGEUR - 34), self.coin[1] + px(MARGE - 26))
            else:
                self.pastille.afficher(self.image_pastille, x + l + 4, y + h - px(24))
        elif self.pastille:
            self.pastille.cacher()

    def placer_cartes(self, cartes, mascotte, maintenant):
        f = self.fenetre
        souris = self.app.root.winfo_pointerxy()
        survol = None
        if f.visible:
            for ident, x, y, l, h in self.cartes:
                if x <= (souris[0] - f.x) / ECHELLE < x + l and y <= (souris[1] - f.y) / ECHELLE < y + h:
                    survol = ident
        roue = int(maintenant * 4) % 8 if any(n["niveau"] == "running" for n in cartes) else 0
        clair = theme_clair() if self.cle is None else self.cle[0]
        secondes = int(maintenant) if any(n["niveau"] in ("running", "waiting") for n in cartes) else 0
        cle = (clair, survol, roue, secondes, str([n["fichiers"] for n in cartes]), self.derriere, tuple((n["id"], n["niveau"], n["titre"], n["texte"], str(n["boutons"]), str(n["actions"])) for n in cartes), ECHELLE)
        if cle != self.cle:
            self.cle = cle
            self.image = self.dessiner(cartes, survol, roue, clair)
        x, y, l, h = mascotte
        zone = g, haut, d, bas = self.app.zone_travail(x + l // 2, y + h // 2)
        marge, large = px(MARGE), px(LARGEUR)
        bx = min(max(x + l // 2 - large // 2 - marge, g - marge + 8), d - large - marge - 8)
        hauteur = self.image.hauteur - 2 * marge
        lateral = a_cote(mascotte, zone)
        if y + h + 12 + max(hauteur, px(130)) <= bas:  # 130 : elle peut s'agrandir sous la souris sans changer de cote
            cote, py = "dessous", y + h + 12 - marge
        elif lateral is not None:  # trop bas dans l'ecran : juste a cote de lui
            cote, bx, py = "cote", lateral - marge, max(haut + 8, min(y + h, bas - 8) - hauteur) - marge
        else:
            cote, py = "dessus", y - hauteur - 6 - marge
        mini = self.app.mini
        if mini.top and not mini.cote:  # la barre de message est ouverte : la bulle lui laisse sa place
            t = mini.top
            mx, my, ml, mh = t.winfo_x(), t.winfo_y(), t.winfo_width(), t.winfo_height()
            if mx < bx + marge + large and mx + ml > bx + marge and my < py + marge + hauteur + 8 and my + mh + 8 > py + marge:
                dessous = my + mh + 8
                py = (dessous if cote == "dessous" and dessous + hauteur <= bas else my - 8 - hauteur) - marge
        if f.visible and self.cote and cote != self.cote:
            self.glisser(f.x - bx, f.y - py)
        self.cote, self.coin = cote, (bx, py)
        f.afficher(self.image, bx + self.decalage[0], py + self.decalage[1])

    def glisser(self, dx, dy):
        """Elle change de cote en douceur au lieu de sauter."""
        self.glissement += 1
        numero, f = self.glissement, self.fenetre

        def pas(t):
            if numero == self.glissement:
                self.decalage = (round(dx * (1 - t)), round(dy * (1 - t)))
                if f.visible and f.image and self.coin:
                    f.afficher(f.image, self.coin[0] + self.decalage[0], self.coin[1] + self.decalage[1])

        self.coin = None
        self.app.adoucir(0.25, pas)

    def dessiner(self, cartes, survol, roue, clair):
        fond, bord = (0xE6FFFFFF, 0x24000000) if clair else (0xE6202020, 0x1FFFFFFF)
        encre, doux = (0xFF0D0D0D, 0xFF5D5D5D) if clair else (0xFFFFFFFF, 0xFFAFAFAF)
        mesure = Dessin(1, 1)
        plans = []
        y = MARGE
        for n in cartes:
            niveau, vu = n["niveau"], survol == n["id"]
            # Une seule ligne pendant une reponse ; la suite apparait sous la souris.
            deux = (vu or niveau not in ("running", "review")) and mesure.largeur_texte(n["texte"], 11) > LARGEUR - 46
            boutons = list(n["boutons"] or BOUTONS[niveau]) if n["boutons"] or vu or niveau == "waiting" or n["question"] else []
            if n["choix"]:
                boutons[:0] = [(str(i), "choix%d" % i) for i in range(1, n["choix"] + 1)]
            elif n["question"]:
                plan = re.search(r"\bplan\b", n["complet"], re.IGNORECASE)
                boutons.insert(0, ("Valider le plan", "plan") if plan else ("Dire oui", "oui"))
            if niveau == "waiting":
                boutons.append(("Relire", "lire"))
            elif niveau == "review" and boutons:
                boutons.append(("Lire", "lire"))
            if vu and n["id"].startswith("/chat/"):
                boutons.append(("Sourdine", "sourdine"))
            rangees, large = [], 0
            for nom, action in boutons:
                l = max(30, int(mesure.largeur_texte(nom, 11, True)) + 14)
                if not rangees or large + l > LARGEUR - 42:
                    rangees.append([])
                    large = 0
                rangees[-1].append((nom, action, l, large))
                large += l + 5
            details = list(n["actions"]) if vu or niveau == "waiting" else []
            if n["fichiers"] and (vu or niveau == "review"):
                k = len(n["fichiers"])
                details.append("%d fichier%s modifié%s : %s" % (k, "s" * (k > 1), "s" * (k > 1), ", ".join(n["fichiers"])))
            h = 6 + 16 + (30 if deux else 15) + 6 + 15 * len(details) + (3 + 25 * len(rangees) if rangees else 0)
            plans.append((n, y, h, deux, rangees, details))
            y += h + 6
        mesure.finir()
        d = Dessin(LARGEUR + 2 * MARGE, y - 6 + 6 * self.derriere + MARGE, ECHELLE)
        self.zones, self.cartes = [], []
        for n, y, h, deux, rangees, details in plans:
            x = MARGE
            rayon = min(RAYON, h / 2, 20)
            for i in range(self.derriere, 0, -1):  # les autres bulles, empilees derriere
                d.rond(x + 12 * i, y + 6 * i, LARGEUR - 24 * i, h, rayon, fond, bord)
            for i in range(16, 0, -2):  # ombre : 0 3px 16px
                d.rond(x - i, y - i + 3, LARGEUR + 2 * i, h + 2 * i, rayon + i, 0x04000000 if clair else 0x07000000)
            d.rond(x + 0.5, y + 0.5, LARGEUR - 1, h - 1, rayon, fond, bord)
            self.icone(d, n["niveau"], x + 11, y + 8, roue)
            temps = duree_lisible(int(time.monotonic() - n["depuis"])) if n["niveau"] in ("running", "waiting") else ""
            large = int(d.largeur_texte(temps, 10)) + 6 if temps else 0
            d.texte(n["titre"], x + 30, y + 6, LARGEUR - 44 - large, 17, encre, 12, True)
            if temps:
                d.texte(temps, x + LARGEUR - 14 - large, y + 7, large + 4, 15, doux, 10)
            d.texte(n["texte"], x + 30, y + 21, LARGEUR - 44, 32 if deux else 17, doux, 11, False, not deux)
            for i, detail in enumerate(details):
                d.texte("›  " + detail, x + 30, y + 23 + (30 if deux else 15) + 15 * i, LARGEUR - 44, 16, doux, 10)
            for r, rangee in enumerate(rangees):
                by = y + h - 28 - 25 * (len(rangees) - 1 - r)
                for nom, action, l, decalage in rangee:
                    bx = x + 30 + decalage
                    principal = action in ("autoriser", "oui", "plan", "maj_oui") or action == "repondre" and not n["question"]
                    d.rond(bx, by, l, 22, 11, encre if principal else (0x18000000 if clair else 0x24FFFFFF))
                    d.texte(nom, bx, by, l, 22, (0xFFFFFFFF if clair else 0xFF0D0D0D) if principal else encre, 11, True, True, True)
                    self.zones.append((bx, by, l, 22, action, n))
            if survol == n["id"]:
                d.rond(x - 5, y - 5, 20, 20, 10, 0xFFFFFFFF if clair else 0xFF3A3A3A, bord)
                d.traits([(x + 1.5, y + 1.5), (x + 8.5, y + 8.5)], encre)
                d.traits([(x + 8.5, y + 1.5), (x + 1.5, y + 8.5)], encre)
                self.zones.append((x - 5, y - 5, 20, 20, "fermer", n))
            self.zones.append((x, y, LARGEUR, h, "ouvrir", n))
            self.cartes.append((n["id"], x - 5, y - 5, LARGEUR + 5, h + 5))
        return d.finir()

    def icone(self, d, niveau, x, y, roue):
        c = COULEURS[niveau]
        if niveau == "running":
            d.arc(x + 1, y + 1, 12, 0, 360, 0x408E8E8E)
            d.arc(x + 1, y + 1, 12, roue * 45, 100, c)
            return
        d.rond(x, y, 14, 14, 7, c)
        if niveau == "review":
            d.traits([(x + 4, y + 7.3), (x + 6.2, y + 9.5), (x + 10, y + 5)], 0xFFFFFFFF, 1.6)
        elif niveau == "voix":
            d.rond(x + 5.5, y + 2.5, 3, 5.5, 1.5, 0xFFFFFFFF)
            d.arc(x + 3.8, y + 2.8, 6.4, 20, 140, 0xFFFFFFFF, 1)
            d.traits([(x + 7, y + 9.2), (x + 7, y + 11.2)], 0xFFFFFFFF, 1)
        else:
            d.texte({"info": "i", "maj": "↑"}.get(niveau, "!"), x - 1, y, 16, 14, 0xFFFFFFFF, 10, True, True, True)

    def clic(self, e):
        for x, y, l, h, action, n in self.zones:
            if x <= e.x / ECHELLE < x + l and y <= e.y / ECHELLE < y + h:
                if n["niveau"] == "voix":
                    if action != "ouvrir":
                        self.app.voix.action("voix_arreter" if action == "fermer" else action)
                elif n["niveau"] == "maj":
                    self.app.repondre_maj(action)
                elif action == "fermer" or n["niveau"] == "info":
                    self.liste.pop(n["id"], None)
                elif action == "ouvrir":
                    self.app.ouvrir_application(n["id"])
                    if n["niveau"] in ("review", "failed"):
                        self.liste.pop(n["id"], None)
                elif action == "lire":
                    self.app.mini.ouvrir(n["id"], "Répondre à « %s »" % n["titre"][:28])
                    self.app.mini.montrer_apercu(n["titre"], n["complet"])
                elif action == "plan" or action.startswith("choix"):
                    self.app.piloter("envoyer", "Oui, applique ce plan." if action == "plan" else action[5:], n["id"])
                    self.liste.pop(n["id"], None)
                elif action == "sourdine":
                    self.sourdine(n)
                elif action == "oui":
                    self.app.piloter("envoyer", "Oui", n["id"])
                    self.liste.pop(n["id"], None)
                elif action == "repondre":
                    self.app.mini.ouvrir(n["id"], "Répondre à « %s »" % n["titre"][:28])
                else:
                    self.app.piloter(action, chat=n["id"])
                self.actualiser(time.monotonic())
                return

    def clic_pastille(self, _):
        if not self.app.reglages["bulles"]:
            self.app.regler("bulles", True)
        else:
            self.depliees = not self.depliees
        self.actualiser(time.monotonic())


class MiniChat:
    """Une petite barre pour ecrire dans France Student IA depuis le personnage.

    On la deplace par sa poignee ; lachee au bord de l'ecran, elle s'y range en onglet.
    """

    def __init__(self, app):
        self.app = app
        self.top = None
        self.chat = None
        self.cote = None      # "gauche" ou "droite" : rangee au bord de l'ecran
        self.fichiers = []
        self.apercu = None    # la reponse affichee au-dessus de la barre
        self.au_dessus = False
        self.occupe = False   # un menu ou une fenetre de choix est ouvert
        self.menu_contextuel = None

    def ouvrir(self, chat=None, invite="Envoyer un message…"):
        mascotte = self.app.mascotte()
        if not mascotte:
            return
        if self.cote and not chat:
            self.deplier()
            return
        self.fermer()
        self.chat = chat
        import menu
        c = menu.theme(next((cle for cle in ("openai", "mistral", "mistral_large") if self.app.persos[cle]["visible"]), "claude"))
        self.fond, self.bord, self.encre, self.doux, self.survol, self.accent = (
            "#%06x" % (c[n] & 0xFFFFFF)
            for n in ("fond", "bord", "encre", "doux", "survol", "accent")
        )
        fond, doux = self.fond, self.doux
        t = self.top = tk.Toplevel(self.app.root, bg=fond)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        x, y, l, h = mascotte
        g, haut, d, bas = self.app.zone_travail(x + l // 2, y + h // 2)
        self.x = min(max(x + l // 2 - px(LARGEUR) // 2, g + 16), d - px(LARGEUR) - 16)
        self.au_dessus = y + h + px(BARRE) + 8 >= bas
        self.y = y - px(BARRE) - 8 if self.au_dessus else y + h + 8
        lateral = a_cote(mascotte, (g, haut, d, bas))
        if self.au_dessus and lateral is not None:  # pas de place dessous : a cote, sans cacher sa tete
            self.x, self.y = lateral, min(y + h, bas - 8) - px(BARRE)
        self.barre = tk.Frame(t, bg=fond)
        self.barre.pack(fill="both", expand=True)
        self.jointes = tk.Label(self.barre, bg=fond, fg=doux, font=police("Segoe UI", 8), anchor="w", cursor="hand2")
        self.jointes.bind("<Button-1>", lambda e: self.joindre([], True))
        ligne = tk.Frame(self.barre, bg=fond)
        ligne.pack(side="bottom", fill="x")
        poignee = tk.Label(ligne, text="⠿", bg=fond, fg=doux, pady=0, font=police("Segoe UI Symbol", 8), cursor="fleur")
        poignee.pack(side="left", padx=(px(8), px(0)))
        poignee.bind("<ButtonPress-1>", self.prendre)
        poignee.bind("<B1-Motion>", self.bouger)
        poignee.bind("<ButtonRelease-1>", self.lacher)
        plus = tk.Label(ligne, text="+", bg=fond, fg=doux, pady=0, font=police("Segoe UI", 12), cursor="hand2")
        plus.pack(side="left", padx=(px(2), px(2)))
        plus.bind("<Button-1>", self.menu_plus)
        self.envoi = tk.Label(ligne, text="➤", bg=fond, fg=self.accent, pady=0, font=police("Segoe UI Symbol", 10), cursor="hand2")
        self.envoi.pack(side="right", padx=(px(2), px(9)))
        self.envoi.bind("<Button-1>", self.envoyer)
        self.micro = tk.Label(ligne, text="\ue720", bg=fond, fg=doux, pady=0, font=police("Segoe MDL2 Assets", 9), cursor="hand2")
        self.micro.pack(side="right", padx=px(2))
        self.micro.bind("<Button-1>", self.clic_micro)
        self.base = self.affiche = ""  # texte garde, et texte ecrit par la dictee
        recentes = tk.Label(ligne, text="↺", bg=fond, fg=doux, pady=0, font=police("Segoe UI Symbol", 10), cursor="hand2")
        recentes.pack(side="right", padx=px(2))
        recentes.bind("<Button-1>", self.historique)
        self.texte = tk.StringVar(t)
        self.vide = True
        self.saisie = tk.Entry(ligne, textvariable=self.texte, bg=fond, fg=doux, insertbackground=self.encre, relief="flat", bd=0, font=police("Segoe UI", 9))
        self.saisie.pack(side="left", fill="both", expand=True, pady=px(3), ipady=px(1))
        self.texte.set(invite)
        self.saisie.icursor(0)
        self.saisie.bind("<Key>", self.touche)
        self.saisie.bind("<<Paste>>", self.coller)
        self.saisie.bind("<Button-1>", lambda e: self.effacer_invite())
        self.saisie.bind("<Return>", self.envoyer)
        self.saisie.bind("<Escape>", lambda e: self.fermer())
        self.onglet = tk.Label(t, bg=fond, fg=self.encre, font=police("Segoe UI", 14), cursor="hand2")
        self.onglet.bind("<Button-1>", lambda e: self.deplier())
        self.onglet.bind("<Button-3>", lambda e: self.fermer())
        t.bind("<Return>", self.envoyer)  # Entree marche ou que soit le curseur dans la barre
        t.bind("<ButtonRelease-1>", lambda e: t.after_idle(self.reprendre, t))
        t.bind("<FocusOut>", lambda e: t.after(150, self.verifier))
        self.placer()
        self.apparaitre(t)
        self.focus()
        if chat is None:  # une reponse pas encore lue : on la montre et on y repond
            prete = next((n for n in self.app.bulles.liste.values() if n["niveau"] == "review"), None)
            if prete:
                self.chat = prete["id"]
                self.montrer_apercu(prete["titre"], prete["complet"])

    def apparaitre(self, fenetre, duree=0.16):
        def pas(t):
            if fenetre.winfo_exists():
                fenetre.attributes("-alpha", t)

        if self.app.anime:
            fenetre.attributes("-alpha", 0.0)
            self.app.adoucir(duree, pas)

    def disparaitre(self, fenetre):
        def pas(t):
            if fenetre.winfo_exists():
                fenetre.attributes("-alpha", 1 - t)

        self.app.adoucir(0.12, pas, lambda: fenetre.winfo_exists() and fenetre.destroy())

    def montrer_apercu(self, titre, texte):
        if not self.top or self.cote:
            return
        if self.apercu:
            self.apercu.destroy()
        fond = self.fond
        self.apercu = cadre = tk.Frame(self.barre, bg=fond)
        cadre.pack(side="top", fill="both", expand=True)
        tete = tk.Frame(cadre, bg=fond)
        tete.pack(fill="x", padx=px(11), pady=(px(6), px(2)))
        croix = tk.Label(tete, text="×", bg=fond, fg=self.doux, font=police("Segoe UI", 12), cursor="hand2")
        croix.pack(side="right")
        croix.bind("<Button-1>", lambda e: self.cacher_apercu())
        tk.Label(tete, text=titre[:30], bg=fond, fg=self.encre, font=police("Segoe UI", 9, "bold"), anchor="w").pack(side="left", fill="x")
        zone = self.zone_texte = tk.Text(cadre, height=1, wrap="word", bg=fond, fg=self.encre, relief="flat", bd=0, padx=px(11), font=police("Segoe UI", 8.5), cursor="arrow")
        zone.insert("1.0", re.sub(r" (?=(•|[1-9][.)]) )", "\n", texte))
        zone.configure(state="disabled")
        zone.pack(fill="both", expand=True)
        self.placer()

    def cacher_apercu(self):
        if self.apercu:
            self.apercu.destroy()
            self.apercu = None
            self.placer()

    def nouvelle(self, bulle):
        """La discussion affichee a du neuf : l'apercu suit."""
        if self.top and self.apercu and bulle["id"] == self.chat and bulle["niveau"] in ("running", "review"):
            self.montrer_apercu(bulle["titre"], bulle["complet"] or "Réflexion…")

    def historique(self, e):
        point = (e.x_root, e.y_root)
        self.app.demander(["liste"], lambda chats: self.menu_historique(chats, point))

    def menu_historique(self, chats, point):
        if not self.top:
            return
        if not chats:
            self.app.bulles.informer("Discussions récentes", "Aucune trouvée : ouvre le menu latéral de l'application.")
            return
        actions = [
            (titre[:45], lambda c=chemin, t=titre: self.choisir(c, t))
            for chemin, titre in chats
        ]
        self.menu_personnalise("Discussions récentes", actions, point)

    def menu_personnalise(self, titre, actions, point):
        if not self.top:
            return
        self.fermer_menu()
        popup = tk.Toplevel(self.app.root, bg=self.fond)
        popup.overrideredirect(True)
        popup.attributes("-topmost", True)
        popup.transient(self.top)
        self.menu_contextuel = popup
        self.occupe = True

        cadre = tk.Frame(popup, bg=self.bord, padx=px(1), pady=px(1))
        cadre.pack(fill="both", expand=True)
        contenu = tk.Frame(cadre, bg=self.fond)
        contenu.pack(fill="both", expand=True)
        tk.Label(
            contenu, text=titre, bg=self.fond, fg=self.doux,
            font=police("Segoe UI", 9, "bold"), anchor="w",
        ).pack(fill="x", padx=px(12), pady=(px(9), px(5)))
        tk.Frame(contenu, bg=self.bord, height=1).pack(fill="x", padx=px(8))

        largeur_texte = max((len(texte) for texte, _ in actions), default=24)
        largeur = px(max(180, min(290, largeur_texte * 6 + 32)))

        def executer(action):
            self.fermer_menu()
            action()
            if self.top:
                self.focus()

        for texte, action in actions:
            bouton = tk.Button(
                contenu, text=texte, anchor="w", width=max(24, min(48, largeur_texte + 3)),
                bg=self.fond, fg=self.encre, activebackground=self.survol,
                activeforeground=self.encre, relief="flat", bd=0,
                highlightthickness=0, padx=px(8), pady=px(3), font=police("Segoe UI", 9),
                command=lambda a=action: executer(a),
            )
            bouton.pack(fill="x", padx=px(5), pady=px(1))
            bouton.bind("<Enter>", lambda e, b=bouton: b.configure(bg=self.survol))
            bouton.bind("<Leave>", lambda e, b=bouton: b.configure(bg=self.fond))

        def echapper(_):
            self.fermer_menu(restaurer_focus=True)
            return "break"

        popup.bind("<Escape>", echapper)
        popup.bind(
            "<FocusOut>",
            lambda e: popup.after_idle(lambda: self.verifier_menu(popup)),
        )
        popup.update_idletasks()
        x, y = point
        gauche, haut, droite, bas = self.app.zone_travail(x, y)
        largeur = min(largeur, droite - gauche - 16)
        hauteur = min(popup.winfo_reqheight(), bas - haut - 16)
        x = min(max(x, gauche + 8), droite - largeur - 8)
        y = min(max(y, haut + 8), bas - hauteur - 8)
        popup.geometry("%dx%d+%d+%d" % (largeur, hauteur, x, y))
        self.apparaitre(popup, 0.12)
        popup.focus_force()

    def verifier_menu(self, popup):
        if self.menu_contextuel is not popup or not popup.winfo_exists():
            return
        focus = popup.focus_displayof()
        if focus is None or not str(focus).startswith(str(popup)):
            self.fermer_menu()

    def fermer_menu(self, restaurer_focus=False):
        popup = self.menu_contextuel
        self.menu_contextuel = None
        self.occupe = False
        if popup and popup.winfo_exists():
            self.disparaitre(popup)
        if restaurer_focus and self.top:
            self.focus()

    def choisir(self, chat, titre):
        self.chat = chat
        if self.vide:
            self.texte.set("Répondre à « %s »" % titre[:28])
            self.saisie.icursor(0)
        self.montrer_apercu(titre, "Lecture…")

        def recu(donnees):
            if self.top and self.chat == chat and self.apercu:
                self.montrer_apercu(titre, (donnees or {}).get("texte") or "Lecture impossible.")

        self.app.demander(["lire", chat], recu)

    def focus(self):
        self.top.focus_force()
        self.saisie.focus_set()
        if self.app.anime:
            self.top.after(60, self.prendre_clavier, self.top)

    def reprendre(self, fenetre):
        """Apres un clic dans la barre, le clavier revient a la zone de texte."""
        if self.top is fenetre and not self.occupe and not self.cote:
            self.saisie.focus_set()

    def prendre_clavier(self, fenetre):
        """Windows refuse parfois de donner le clavier a la barre : on insiste une fois."""
        if self.top is not fenetre or self.occupe or self.cote:
            return
        u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
        u.GetForegroundWindow.restype = u.GetParent.restype = c_void_p
        u.GetParent.argtypes = u.SetForegroundWindow.argtypes = [c_void_p]
        u.GetWindowThreadProcessId.argtypes = [c_void_p, c_void_p]
        barre, devant = u.GetParent(fenetre.winfo_id()), u.GetForegroundWindow()
        if not devant or devant == barre:
            return
        ici, autre = k.GetCurrentThreadId(), u.GetWindowThreadProcessId(devant, None)
        lie = ici != autre and u.AttachThreadInput(ici, autre, 1)
        u.SetForegroundWindow(barre)
        if lie:
            u.AttachThreadInput(ici, autre, 0)
        fenetre.focus_force()
        self.saisie.focus_set()

    def clic_micro(self, _=None):
        if self.app.dictee.active:
            self.app.dictee.arreter()
        else:
            self.app.dictee.demarrer()

    def montrer_micro(self, etat):
        """En couleur quand il ecoute ; l'invite dit ou il en est."""
        if not self.top:
            return
        self.micro.configure(fg=self.accent if etat else self.doux)
        if self.vide:
            self.texte.set({"demarre": "Le micro démarre…", "ecoute": "Parle… (%s)" % getattr(self.app.dictee, "nom", "micro")}.get(etat, "Envoyer un message…"))

    def dicter(self, texte, fini=False):
        """Ecrit ce qui vient d'etre entendu, a la suite de ce qui est deja ecrit."""
        if not self.top or self.vide and not texte:
            return
        self.effacer_invite()
        if self.texte.get() != self.affiche:
            self.base = self.texte.get().strip()  # il a corrige a la main
        self.affiche = (self.base + " " + texte).strip()
        self.texte.set(self.affiche)
        self.saisie.icursor("end")
        self.saisie.xview_moveto(1)
        if fini:
            self.base = self.affiche

    def placer(self):
        """Taille, position et coins arrondis (rayon 20, comme dans Codex ; 12 pour l'onglet)."""
        l, h = (px(v) for v in (ONGLET if self.cote else (LARGEUR, BARRE + (18 if self.fichiers else 0) + (APERCU if self.apercu else 0))))
        y = self.y
        if not self.cote:
            _, haut, _, bas = self.app.zone_travail(self.x + 20, self.y)
            y = max(haut + 8, min(y - (h - px(BARRE) if self.au_dessus else 0), bas - h - 8))
        self.top.geometry("%dx%d+%d+%d" % (l, h, self.x, y))
        self.top.update_idletasks()
        u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
        u.GetParent.restype = g.CreateRoundRectRgn.restype = c_void_p
        u.GetParent.argtypes = [c_void_p]
        u.SetWindowRgn.argtypes = [c_void_p, c_void_p, c_int]
        rond = px(20 if self.cote else BARRE)
        gauche, droite = (-rond if self.cote == "gauche" else 0), (l + rond if self.cote == "droite" else l)
        u.SetWindowRgn(u.GetParent(self.top.winfo_id()), g.CreateRoundRectRgn(gauche, 0, droite + 1, h + 1, rond, rond), 1)

    def prendre(self, e):
        self.y, self.au_dessus = self.top.winfo_y(), False
        self.prise = (e.x_root - self.x, e.y_root - self.y)

    def bouger(self, e):
        self.x, self.y = e.x_root - self.prise[0], e.y_root - self.prise[1]
        self.top.geometry("+%d+%d" % (self.x, self.y))

    def lacher(self, e):
        g, haut, d, bas = self.app.zone_travail(e.x_root, e.y_root)
        self.y = min(max(self.y, haut + 16), bas - px(ONGLET[1]) - 16)
        if self.x < g + 8 or self.x + px(LARGEUR) > d - 8:
            self.ranger("gauche" if self.x < g + 8 else "droite", g, d)
        else:
            self.placer()

    def ranger(self, cote, g, d):
        self.app.dictee.arreter()
        self.cacher_apercu()
        self.cote = cote
        self.bords = (g, d)
        self.x = g if cote == "gauche" else d - px(ONGLET[0])
        self.barre.pack_forget()
        self.onglet.configure(text="›" if cote == "gauche" else "‹")
        self.onglet.pack(fill="both", expand=True)
        self.placer()
        self.apparaitre(self.top)

    def deplier(self):
        g, d = self.bords
        self.x = g + 16 if self.cote == "gauche" else d - px(LARGEUR) - 16
        self.cote = None
        self.onglet.pack_forget()
        self.barre.pack(fill="both", expand=True)
        self.placer()
        self.apparaitre(self.top)
        self.focus()

    def menu_plus(self, e):
        actions = [
            ("Joindre des fichiers…", self.choisir_fichiers),
            ("Capturer l'écran", self.capturer),
            ("Joindre ce qui est copié", lambda: self.coller(None, True)),
            ("Nouvelle discussion", lambda: (self.fermer(), self.app.piloter("nouveau"))),
        ]
        self.menu_personnalise("Actions", actions, (e.x_root, e.y_root))

    def choisir_fichiers(self):
        self.occupe = True
        choix = filedialog.askopenfilenames(parent=self.top, title="Joindre des fichiers")
        self.occupe = False
        if self.top:
            self.joindre(choix)

    def capturer(self):
        """Photo de l'ecran ou se trouve la barre, sans la barre."""
        import capture
        zone = self.app.zone_travail(self.x + 20, self.y + 20, True)
        self.occupe = True
        self.top.withdraw()
        self.top.update()
        time.sleep(0.2)
        chemin = capture.capturer(*zone)
        self.top.deiconify()
        self.occupe = False
        self.joindre([chemin] if chemin else [])

    def coller(self, _=None, prevenir=False):
        import capture
        chemins = capture.fichiers_copies()
        if not chemins:
            image = capture.image_copiee()
            chemins = [image] if image else []
        if chemins:
            self.joindre(chemins)
            return "break"
        if prevenir:
            self.app.bulles.informer("Rien à joindre", "Copie une image ou un fichier, puis réessaie.")
        else:
            self.effacer_invite()

    def joindre(self, chemins, vider=False):
        self.fichiers = [] if vider else list(dict.fromkeys(self.fichiers + list(chemins)))[:10]
        if self.fichiers:
            noms = ", ".join(os.path.basename(c) for c in self.fichiers)
            self.jointes.configure(text="×  " + (noms if len(noms) < 48 else noms[:47] + "…"))
            self.jointes.pack(side="top", fill="x", padx=px(16))
            self.envoi.configure(fg=self.accent)
        else:
            self.jointes.pack_forget()
        self.placer()
        self.focus()

    def effacer_invite(self):
        if self.vide:
            self.vide = False
            self.texte.set("")
            self.saisie.configure(fg=self.encre)
            self.envoi.configure(fg=self.accent)

    def touche(self, e):
        if e.char and e.char.isprintable():
            self.effacer_invite()

    def verifier(self):
        if self.top and not self.occupe and not self.cote and not self.app.dictee.active and not self.fichiers and not self.apercu and self.top.focus_displayof() is None and (self.vide or not self.texte.get().strip()):
            self.fermer()

    def envoyer(self, _=None):
        texte = "" if self.vide else self.texte.get().strip()
        if texte or self.fichiers:
            chat, fichiers = self.chat, self.fichiers
            self.fermer()
            self.app.piloter("envoyer", texte, chat, fichiers)
        return "break"

    def fermer(self):
        if self.app.dictee.active:
            self.app.dictee.arreter()  # jamais de micro ouvert sans la barre
        self.cote = None
        self.fichiers = []
        self.apercu = None
        self.fermer_menu()
        if self.top:
            ancienne, self.top = self.top, None
            self.disparaitre(ancienne)
