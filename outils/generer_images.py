#!/usr/bin/env python3
"""Genere les images (PNG transparents) des deux personnages.

- claude : Clawd, la mascotte de Claude Code (bloc orange, 2 yeux, 4 pattes).
- openai : Codex, le petit nuage bleu avec ">_" sur le visage.

Usage :
    python outils/generer_images.py
    python outils/generer_images.py --apercu chemin/apercu.png
    python outils/generer_images.py --texte claude attente 1

Etats : attente, reflexion, travail, termine, erreur.
Aucune bibliotheque externe n'est necessaire.
La duree de chaque image est reglee dans compagnon.pyw (DUREES).
Pour retrouver les anciens dessins : python outils/generer_images_ancien.py
"""
import hashlib
import json
import math
import os
import struct
import sys
import zlib

import animations_mistral

ICI = os.path.dirname(os.path.abspath(__file__))
DOSSIER_IMAGES = os.path.join(os.path.dirname(ICI), "images")

COTE = 80      # taille du dessin en pixels "logiques"
ECHELLE = 2    # images finales de 160x160
SOL = 77  # derniere ligne occupee par les pieds


def c(hexa):
    h = hexa.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)


VIDE = (0, 0, 0, 0)
BLANC = c("#ffffff")
NOIR = c("#000000")

# Clawd : orange d'origine, rgb(215, 119, 87)
ORANGE = c("#d77757")

# Codex : degrade de bleus, du haut vers le bas
BLEUS = [c("#a9b8ff"), c("#8c9eff"), c("#6f82ff"), c("#5567fb"), c("#4250ee")]
BLEU_BORD = c("#1f2a8c")
BLEU_MEMBRE = c("#5567fb")

# Ordinateur portable
PC_BORD = c("#3b3f4a")
PC = c("#aeb4c0")
PC_CLAIR = c("#d5d9e1")


class Toile:
    """Petit tableau de pixels RGBA."""

    def __init__(self, w=COTE, h=COTE):
        self.w = w
        self.h = h
        self.p = [[VIDE] * w for _ in range(h)]

    def point(self, x, y, coul):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.p[y][x] = coul

    def rect(self, x0, y0, x1, y1, coul):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.point(x, y, coul)

    def trait(self, x0, y0, x1, y1, epaisseur, coul):
        """Trait epais en pixels carres."""
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            x = round(x0 + (x1 - x0) * i / n)
            y = round(y0 + (y1 - y0) * i / n)
            self.rect(x, y, x + epaisseur - 1, y + epaisseur - 1, coul)

    def coller(self, autre, dx, dy):
        for y in range(autre.h):
            for x in range(autre.w):
                if autre.p[y][x] != VIDE:
                    self.point(x + dx, y + dy, autre.p[y][x])


def ecrire_png(chemin, toile, echelle=ECHELLE):
    """Ecrit un PNG RGBA sans bibliotheque externe."""
    w, h = toile.w * echelle, toile.h * echelle
    lignes = []
    for rangee in toile.p:
        ligne = bytearray([0])
        for pixel in rangee:
            ligne.extend(bytes(pixel) * echelle)
        lignes.extend([bytes(ligne)] * echelle)

    def bloc(tag, donnees):
        controle = zlib.crc32(tag + donnees) & 0xffffffff
        return struct.pack(">I", len(donnees)) + tag + donnees + struct.pack(">I", controle)

    contenu = b"\x89PNG\r\n\x1a\n"
    contenu += bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    contenu += bloc(b"IDAT", zlib.compress(b"".join(lignes), 9))
    contenu += bloc(b"IEND", b"")
    os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
    with open(chemin, "wb") as f:
        f.write(contenu)


# ---------------------------------------------------------------------------
# Accessoires
# ---------------------------------------------------------------------------

def portable(t):
    """Ordinateur portable vu de dos, pose devant le personnage."""
    t.rect(24, 57, 55, 74, PC_BORD)
    t.rect(25, 58, 54, 73, PC)
    t.rect(25, 58, 54, 59, PC_CLAIR)
    t.rect(38, 64, 41, 67, PC_CLAIR)
    t.rect(20, 75, 59, SOL, PC_BORD)
    t.rect(21, 75, 58, 75, PC_CLAIR)


def etoile(t, cx, cy, etape):
    """Le symbole qui tourne pendant la reflexion : du point a l'asterisque."""
    branches, rayon = ((0, 0), (4, 5), (8, 6), (6, 8), (6, 10), (8, 11))[etape]
    t.rect(cx - 1, cy - 1, cx + 1, cy + 1, ORANGE)
    for i in range(branches):
        angle = -math.pi / 2 + 2 * math.pi * i / branches
        bout_x = round(cx - 1 + math.cos(angle) * rayon)
        bout_y = round(cy - 1 + math.sin(angle) * rayon)
        t.trait(cx - 1, cy - 1, bout_x, bout_y, 3, ORANGE)


def lettre_z(t, x, y, cote):
    t.rect(x, y, x + cote, y + 1, ORANGE)
    t.trait(x + cote - 1, y, x, y + cote - 1, 2, ORANGE)
    t.rect(x, y + cote - 1, x + cote, y + cote, ORANGE)


# ---------------------------------------------------------------------------
# Clawd. Grille d'origine de 16 x 10 carres, 1 carre = 4 pixels :
# corps 12 x 8, yeux 1 x 2, bras 2 x 2, quatre pattes 1 x 2.
# ---------------------------------------------------------------------------

def oeil_clawd(t, x, y, style, sens):
    if style == "normal":
        t.rect(x, y, x + 3, y + 7, NOIR)
    elif style == "haut":
        t.rect(x, y - 3, x + 3, y + 4, NOIR)
    elif style == "bas":
        t.rect(x, y + 3, x + 3, y + 8, NOIR)
    elif style == "demi":
        t.rect(x, y + 4, x + 3, y + 7, NOIR)
    elif style == "ferme":
        t.rect(x - 1, y + 5, x + 4, y + 6, NOIR)
    elif style == "content":
        t.trait(x - 2, y + 5, x + 1, y + 2, 2, NOIR)
        t.trait(x + 1, y + 2, x + 4, y + 5, 2, NOIR)
    elif style == "serre":
        pointe = x + 1 + 3 * sens
        fond = x + 1 - 2 * sens
        t.trait(fond, y, pointe, y + 3, 2, NOIR)
        t.trait(pointe, y + 3, fond, y + 6, 2, NOIR)


def clawd(dx=0, dy=0, tasse=0, oeil="normal", regard=0, bras=(0, 0),
                        pattes=(0, 0, 0, 0), etape=None, zzz=(), pc=False):
    corps = Toile()
    haut = 38 + dy + tasse
    bas = 69 + dy

    corps.rect(16, haut, 63, bas, ORANGE)
    corps.rect(8, haut + 16 + bras[0], 15, haut + 23 + bras[0], ORANGE)
    corps.rect(64, haut + 16 + bras[1], 71, haut + 23 + bras[1], ORANGE)
    for x, leve in zip((20, 28, 48, 56), pattes):
        corps.rect(x, bas + 1, x + 3, bas + 8 - leve, ORANGE)

    oeil_clawd(corps, 24 + regard, haut + 8, oeil, 1)
    oeil_clawd(corps, 52 + regard, haut + 8, oeil, -1)

    t = Toile()
    t.coller(corps, dx, 0)
    if pc:
        portable(t)
        # Les mains passent devant l'ordinateur.
        t.rect(16, 67 + bras[0], 23, 73 + bras[0], ORANGE)
        t.rect(56, 67 + bras[1], 63, 73 + bras[1], ORANGE)
    if etape is not None:
        etoile(t, 40, 20, etape)
    for x, y, cote in zzz:
        lettre_z(t, x, y, cote)
    return t


def planche_claude():
    p = {}
    saut = dict(oeil="content", bras=(-12, -12))
    dodo = [
        clawd(oeil="ferme", tasse=4, zzz=[(58, 30, 5)]),
        clawd(oeil="ferme", tasse=4, zzz=[(60, 24, 6), (56, 33, 4)]),
        clawd(oeil="ferme", tasse=4, zzz=[(64, 15, 8), (59, 27, 5)]),
    ]

    # Respire, cligne, regarde autour de lui, puis s'assoupit.
    p["attente"] = [
        clawd(),
        clawd(tasse=2),
        clawd(),
        clawd(oeil="ferme"),
        clawd(),
        clawd(regard=-4),
        clawd(regard=4),
        clawd(),
        clawd(oeil="ferme"),
        clawd(),
        clawd(oeil="demi", tasse=2),
    ] + dodo + dodo + [clawd(oeil="demi")]

    # Le symbole grandit puis retrecit au-dessus de sa tete.
    p["reflexion"] = [
        clawd(oeil="haut", etape=e, tasse=1 if e >= 3 else 0)
        for e in (0, 1, 2, 3, 4, 5, 4, 3, 2, 1)
    ]

    # Tape sur son ordinateur portable.
    p["travail"] = [
        clawd(oeil="bas", pc=True, bras=(0, -4)),
        clawd(oeil="bas", pc=True, bras=(-4, 0), tasse=1),
        clawd(oeil="bas", pc=True, bras=(0, -3), regard=2),
        clawd(oeil="bas", pc=True, bras=(-3, 0), tasse=1, regard=2),
        clawd(oeil="bas", pc=True, bras=(0, -4), regard=-2),
        clawd(oeil="bas", pc=True, bras=(-4, 0), tasse=1, regard=-2),
    ]

    # S'accroupit, saute les bras en l'air, puis rebondit.
    p["termine"] = [
        clawd(oeil="content", tasse=7),
        clawd(dy=-11, **saut),
        clawd(dy=-20, pattes=(3, 0, 0, 3), **saut),
        clawd(dy=-11, **saut),
        clawd(oeil="content", tasse=7),
        clawd(dy=-6, **saut),
        clawd(oeil="content", bras=(-8, -8)),
    ]

    # Secoue la tete, puis s'affaisse.
    p["erreur"] = [
        clawd(dx=-3, oeil="serre"),
        clawd(dx=3, oeil="serre"),
        clawd(dx=-3, oeil="serre"),
        clawd(dx=3, oeil="serre"),
        clawd(oeil="serre", tasse=5, bras=(4, 4)),
        clawd(oeil="demi", tasse=10, bras=(6, 6)),
        clawd(oeil="ferme", tasse=10, bras=(6, 6)),
    ]
    return p


# ---------------------------------------------------------------------------
# Codex : nuage bleu, visage ">_", petits bras et petites jambes
# ---------------------------------------------------------------------------

LOBES = [(0, 0, 18), (-15, -6, 11), (-6, -13, 12), (8, -12, 12),
                (17, -3, 11), (13, 10, 11), (0, 13, 11), (-14, 9, 11)]


def dans_nuage(x, y, marge):
    for lx, ly, r in LOBES:
        if (x - lx) ** 2 + (y - ly) ** 2 <= (r + marge) ** 2 + 1:
            return True
    return False


def codex(dx=0, dy=0, tasse=0, penche=0, visage="normal", curseur=True,
                        regard=(0, 0), bras=(0, 0), jambes=(0, 0), pc=False):
    t = Toile()
    cx = 40 + dx
    cy = 40 + dy + tasse
    ry = 1 - tasse / 48.0

    # Jambes
    for base, leve in ((29, jambes[0]), (45, jambes[1])):
        x = base + dx
        bas = SOL + dy - leve
        t.rect(x, 60 + dy, x + 6, bas, BLEU_BORD)
        t.rect(x + 1, 60 + dy, x + 5, bas - 1, BLEU_MEMBRE)

    # Bras
    for base, d in ((6, bras[0]), (66, bras[1])):
        x = base + dx
        y = cy + 3 + d
        t.rect(x + 1, y, x + 6, y + 9, BLEU_BORD)
        t.rect(x, y + 1, x + 7, y + 8, BLEU_BORD)
        t.rect(x + 1, y + 1, x + 6, y + 8, BLEU_MEMBRE)

    # Nuage : contour, puis degrade
    for y in range(COTE):
        v = (y - cy) / ry
        glisse = -penche * v / 24.0
        bande = max(0, min(len(BLEUS) - 1, int((v + 25) / 50 * len(BLEUS))))
        for x in range(COTE):
            u = (x - cx - glisse) / 1.08
            if dans_nuage(u, v, 0):
                t.point(x, y, BLEUS[bande])
            elif dans_nuage(u, v, 2):
                t.point(x, y, BLEU_BORD)

    # Visage
    x = cx - 13 + regard[0]
    y = cy - 8 + regard[1]
    if visage == "normal":
        t.trait(x, y, x + 6, y + 6, 4, BLANC)
        t.trait(x + 6, y + 6, x, y + 12, 4, BLANC)
    elif visage == "ferme":
        t.rect(x, y + 7, x + 9, y + 10, BLANC)
    elif visage == "croix":
        t.trait(x, y + 2, x + 8, y + 10, 3, BLANC)
        t.trait(x + 8, y + 2, x, y + 10, 3, BLANC)
    if curseur:
        t.rect(x + 14, y + 12, x + 25, y + 15, BLANC)

    if pc:
        portable(t)
        for x, d in ((16, bras[0]), (56, bras[1])):
            t.rect(x, 66 + d, x + 7, 74 + d, BLEU_BORD)
            t.rect(x + 1, 67 + d, x + 6, 73 + d, BLEU_MEMBRE)
    return t


def planche_openai():
    p = {}
    bas = (0, 1)

    # "idle" : 6 images, respiration et clignement.
    p["attente"] = [
        codex(),
        codex(tasse=1),
        codex(tasse=2, visage="ferme"),
        codex(tasse=2),
        codex(tasse=1),
        codex(),
    ]

    # "review" : 6 images, se penche et examine.
    p["reflexion"] = [
        codex(penche=3, regard=(2, -2), bras=(0, -4)),
        codex(penche=5, regard=(4, -3), bras=(0, -7)),
        codex(penche=5, regard=(4, -3), bras=(0, -8), curseur=False),
        codex(penche=3, regard=(1, -3), bras=(0, -7)),
        codex(penche=0, regard=(-3, -2), bras=(0, -5)),
        codex(penche=0, regard=(-1, -2), bras=(0, -4), curseur=False),
    ]

    # "running" : 6 images, tache en cours.
    p["travail"] = [
        codex(pc=True, regard=bas, bras=(0, -4)),
        codex(pc=True, regard=bas, bras=(-4, 0), tasse=1),
        codex(pc=True, regard=bas, bras=(0, -3), curseur=False),
        codex(pc=True, regard=bas, bras=(-3, 0), tasse=1, curseur=False),
        codex(pc=True, regard=bas, bras=(0, -4)),
        codex(pc=True, regard=bas, bras=(-4, 0), tasse=1),
    ]

    # "review" sert quand la reponse est prete ; "running" couvre tout le travail.
    p["pret"] = p["reflexion"]
    p["reflexion"] = p["travail"]

    # "running-right" et "running-left" : 8 images, marche.
    pas = [(0, 5), (0, 3), (0, 0), (3, 0), (5, 0), (3, 0), (0, 0), (0, 3)]
    for nom, sens in (("marche_droite", 1), ("marche_gauche", -1)):
        p[nom] = [
            codex(penche=4 * sens, regard=(5 * sens, 0), jambes=(g, d),
    bras=(g - d, d - g), tasse=1 if g == d else 0)
            for g, d in pas
        ]

    # "waving" : 4 images, salut de la main.
    p["salut"] = [
        codex(bras=(0, -12)),
        codex(bras=(0, -20), penche=2),
        codex(bras=(0, -15), penche=1),
        codex(bras=(0, -20), penche=2),
    ]

    # Regard : 16 directions, depuis le haut, dans le sens des aiguilles.
    p["regard"] = []
    for i in range(16):
        angle = 2 * math.pi * i / 16
        vers = (round(5 * math.sin(angle)), round(-4 * math.cos(angle)))
        p["regard"].append(codex(regard=vers, penche=round(3 * math.sin(angle))))

    # "jumping" : 5 images.
    p["termine"] = [
        codex(tasse=6, bras=(3, 3)),
        codex(dy=-7, bras=(-10, -10)),
        codex(dy=-13, bras=(-14, -14), jambes=(4, 4)),
        codex(dy=-6, bras=(-10, -10)),
        codex(tasse=5, bras=(2, 2)),
    ]

    # "failed" : 8 images, vacille puis s'affaisse.
    p["erreur"] = [
        codex(visage="croix", dx=-2),
        codex(visage="croix", dx=2),
        codex(visage="croix", dx=-2, tasse=2),
        codex(visage="croix", dx=1, tasse=4, bras=(2, 2)),
        codex(visage="croix", tasse=7, penche=-3, bras=(4, 4)),
        codex(visage="croix", tasse=9, penche=-4, bras=(5, 5), curseur=False),
        codex(visage="croix", tasse=9, penche=-4, bras=(5, 5)),
        codex(visage="croix", tasse=7, penche=-3, bras=(4, 4), curseur=False),
    ]
    return p


# ---------------------------------------------------------------------------
# Mistral : « Petit Chat », la mascotte de Mistral Vibe, et sa version dodue
# affichee pour Mistral Large. Points et mouvements d'origine (licence Apache
# 2.0, voir README.md) ; le remplissage en couleurs est un ajout.
# ---------------------------------------------------------------------------

CHAT_BORD = c("#1e1e1e")
CHAT_COULEURS = [c("#ffd800"), c("#ffaf00"), c("#ff8205"), c("#fa500f"), c("#e10500")]


def lire_chats():
    """Les poses successives de chaque chat : {nom: [ensemble de points, ...]}."""
    chats, points, ligne_y = {}, set(), 0

    def lot(texte):
        return {tuple(int(v) for v in paire.split(",")) for paire in texte.split()}

    with open(os.path.join(ICI, "mistral_petit_chat.data"), "r", encoding="ascii") as f:
        for ligne in f.read().splitlines():
            if ligne.startswith("#"):
                poses = chats[ligne[1:].strip()] = []
                points, ligne_y = set(), 0
            elif "|" in ligne:
                if not poses:
                    poses.append(points)
                enleve, ajoute = ligne.split("|")
                points = (points - lot(enleve)) | lot(ajoute.split("#")[0])
                poses.append(points)
            else:
                points |= {(int(x), ligne_y) for x in ligne.split()}
                ligne_y += 1
    return chats


def chat(points, large, dx=0, dy=0, miroir=False):
    if miroir:
        points = {(large - 1 - x, y) for x, y in points}
    # Tout ce que l'exterieur n'atteint pas est l'interieur du chat.
    dehors, pile = set(), [(-1, -1)]
    while pile:
        x, y = pile.pop()
        if (x, y) in dehors or (x, y) in points or not (-1 <= x <= large and -1 <= y <= 12):
            continue
        dehors.add((x, y))
        pile += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    t = Toile()
    gauche, haut = (COTE - 3 * large) // 2 + dx, SOL - 32 + dy
    for y in range(12):
        for x in range(large):
            if (x, y) in points:
                coul = CHAT_BORD
            elif (x, y) not in dehors:
                coul = CHAT_COULEURS[max(0, min(4, (y - 1) // 2))]
            else:
                continue
            t.rect(gauche + 3 * x, haut + 3 * y, gauche + 3 * x + 2, haut + 3 * y + 2, coul)
    return t


def planche_mistral(nom="LeChat", large=22):
    poses = lire_chats()[nom]
    debout, cligne, baisse, dort = poses[0], poses[1], poses[13], poses[14]
    p = {}
    p["attente"] = [chat(points, large) for points in poses]  # un tour d'animation, puis un long repos

    saute = [(0, debout), (-6, cligne), (-10, cligne), (-6, cligne), (0, debout)]
    p["termine"] = [chat(points, large, dy=dy) for dy, points in saute]
    p["pret"] = p["termine"] + [chat(debout, large)]
    p["erreur"] = [chat(baisse, large, dx=d) for d in (-2, 2, -2, 2)] + [chat(dort, large)]
    return p


def enregistrer_scenes(perso, nom, large):
    """Les animations ajoutees : images/<perso>/<etat>.json, et chaque dessin une seule fois dans scenes/."""
    dossier = os.path.join(DOSSIER_IMAGES, perso)
    os.makedirs(os.path.join(dossier, "scenes"), exist_ok=True)
    for ou, fin in ((dossier, ".json"), (os.path.join(dossier, "scenes"), ".png")):
        for ancien in os.listdir(ou):
            if ancien.endswith(fin):
                os.remove(os.path.join(ou, ancien))
    scenes = animations_mistral.Scenes(lire_chats()[nom], large).tout()
    milieu = large // 2
    for etat, (images, reprise) in scenes.items():
        cases = [case for d, _ in images for case in d.cases]
        haut, bas = min(y for _, y in cases), max(10, max(y for _, y in cases))
        cote = max(milieu - min(x for x, _ in cases), max(x for x, _ in cases) + 1 - milieu)
        noms = []
        for d, _ in images:
            t = Toile(6 * cote, 3 * (bas + 1 - haut))
            for (x, y), coul in d.cases.items():
                gx, gy = 3 * (x - milieu + cote), 3 * (y - haut)
                t.rect(gx, gy, gx + 2, gy + 2, c(coul))
            cle = hashlib.sha1(repr((t.w, t.h, t.p)).encode()).hexdigest()[:10]
            noms.append("scenes/%s.png" % cle)
            if not os.path.exists(os.path.join(dossier, noms[-1])):
                ecrire_png(os.path.join(dossier, noms[-1]), t)
        with open(os.path.join(dossier, etat + ".json"), "w", encoding="ascii", newline="\n") as f:
            json.dump({"images": noms, "ms": [ms for _, ms in images], "reprise": reprise, "sol": 4 + 6 * (bas - 10)}, f)
    print("  %s : %d animations, %d dessins" % (perso, len(scenes), len(os.listdir(os.path.join(dossier, "scenes")))))


# ---------------------------------------------------------------------------
# Enregistrement
# ---------------------------------------------------------------------------

ORDRE_ETATS = ("attente", "reflexion", "travail", "termine", "erreur")


def enregistrer(planche, perso):
    for etat, frames in planche.items():
        dossier = os.path.join(DOSSIER_IMAGES, perso, etat)
        if os.path.isdir(dossier):
            for nom in os.listdir(dossier):
                if nom.lower().endswith(".png"):
                    os.remove(os.path.join(dossier, nom))
        for i, toile in enumerate(frames, 1):
            ecrire_png(os.path.join(dossier, "%02d.png" % i), toile)
        print("  %-6s / %-9s : %d images" % (perso, etat, len(frames)))


def apercu(chemin, planches):
    """Planche de controle : une ligne par personnage et par etat."""
    largeur = max(len(f) for pl in planches.values() for f in pl.values())
    grande = Toile(largeur * COTE, COTE * len(planches) * len(ORDRE_ETATS))
    grande.rect(0, 0, grande.w - 1, grande.h - 1, c("#d0d0d0"))
    rang = 0
    for planche in planches.values():
        for etat in ORDRE_ETATS:
            for i, toile in enumerate(planche.get(etat, [])):
                grande.coller(toile, i * COTE, rang * COTE)
            rang += 1
    ecrire_png(chemin, grande, echelle=1)


def en_texte(toile):
    """Dessin en caracteres, pour un controle rapide dans le terminal."""
    signes = {VIDE: ".", NOIR: "@", BLANC: "W", ORANGE: "o", BLEU_BORD: "B",
                            PC: "p", PC_CLAIR: "p", PC_BORD: "P"}
    for y in range(0, toile.h, 2):
        print("".join(signes.get(pixel, "b") for pixel in toile.p[y]))


def main():
    planches = {
        "claude": planche_claude(), "openai": planche_openai(),
        "mistral": planche_mistral(), "mistral_large": planche_mistral("LeChonk", 26),
    }
    if "--seulement" in sys.argv:
        debut = sys.argv[sys.argv.index("--seulement") + 1]
        planches = {cle: p for cle, p in planches.items() if cle.startswith(debut)}
    if "--texte" in sys.argv:
        i = sys.argv.index("--texte")
        perso, etat, numero = sys.argv[i + 1:i + 4]
        en_texte(planches[perso][etat][int(numero) - 1])
        return
    print("Images generees dans", DOSSIER_IMAGES)
    for perso, planche in planches.items():
        enregistrer(planche, perso)
        if perso in ("mistral", "mistral_large"):
            enregistrer_scenes(perso, *(("LeChat", 22) if perso == "mistral" else ("LeChonk", 26)))
    if "--apercu" in sys.argv:
        chemin = sys.argv[sys.argv.index("--apercu") + 1]
        apercu(chemin, planches)
        print("Apercu ecrit :", chemin)


if __name__ == "__main__":
    main()
