#!/usr/bin/env python3
"""Copie les vrais dessins de Codex et de Clawd depuis les applis installees.

Usage : python outils/importer_officiel.py [taille] [dossier]
(1 = taille normale, 2 = deux fois plus grand, 0 = la petite taille des applications)

Lit (sans rien modifier) les applications officielles Codex et Claude de ce PC
et ecrit les images dans images_officielles/. Pour un usage personnel : ces
dessins appartiennent a OpenAI et a Anthropic. Necessite Pillow.
Supprimer images_officielles/ fait revenir aux dessins du dossier images/.
"""
import io
import json
import math
import os
import re
import struct
import subprocess
import sys
import zlib

from PIL import Image, ImageChops

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = sys.argv[2] if len(sys.argv) > 2 else os.path.join(RACINE, "images_officielles")
LARGEUR, HAUTEUR = 192, 208
ECHELLE = 5
PIEDS = (116, 200)
LARGEUR_CLAWD = 232
TAILLE = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
CASE = 5 * TAILLE or 16 / 11  # pixels par case de Clawd
CODEX = (round(192 * TAILLE), round(208 * TAILLE)) if TAILLE else (112, 121)


def dossier_appli(nom):
    code = "(Get-AppxPackage -Name '%s' | Select-Object -First 1).InstallLocation" % nom
    r = subprocess.run(["powershell", "-NoProfile", "-Command", code], capture_output=True, text=True, errors="replace")
    if not r.stdout.strip():
        sys.exit("Application introuvable : " + nom)
    return r.stdout.strip()


def lire_asar(chemin, motif):
    """Contenu du plus gros fichier de l'archive dont le nom correspond."""
    def parcourir(noeud, prefixe=""):
        for nom, v in noeud.get("files", {}).items():
            if "files" in v:
                yield from parcourir(v, prefixe + nom + "/")
            elif "offset" in v and re.search(motif, prefixe + nom):
                yield v["size"], int(v["offset"])

    with open(chemin, "rb") as f:
        entete = struct.unpack("<4I", f.read(16))
        trouves = list(parcourir(json.loads(f.read(entete[3]).decode("utf-8"))))
        if not trouves:
            sys.exit("Dessins introuvables dans " + chemin)
        taille, debut = max(trouves)
        f.seek(8 + entete[1] + debut)
        return f.read(taille)


class Personnage:
    """Enregistre chaque dessin une seule fois, et l'ordre de lecture en JSON."""

    def __init__(self, cle):
        self.dossier = os.path.join(SORTIE, cle)
        self.connus = {}
        self.clawd = cle == "claude"
        self.pieds = PIEDS
        os.makedirs(self.dossier, exist_ok=True)
        for nom in os.listdir(self.dossier):
            if nom.endswith((".png", ".json", ".bgra")):
                os.remove(os.path.join(self.dossier, nom))

    def image(self, im):
        im = self.redimensionner(im)
        """Format attendu par Windows : bleu, vert, rouge deja melanges a l'opacite."""
        r, v, b, a = im.split()
        r, v, b = (ImageChops.multiply(c, a) for c in (r, v, b))
        donnees = Image.merge("RGBA", (b, v, r, a)).tobytes()
        if donnees not in self.connus:
            nom = self.connus[donnees] = "%03d.bgra" % (len(self.connus) + 1)
            with open(os.path.join(self.dossier, nom), "wb") as f:
                f.write(struct.pack("<HH", *im.size) + zlib.compress(donnees, 9))
        return self.connus[donnees]

    def redimensionner(self, im):
        if not self.clawd:
            return im.resize(CODEX, Image.Resampling.NEAREST)
        k = CASE / ECHELLE
        demi, haut, bas = (math.ceil(v * k) for v in (self.pieds[0], self.pieds[1], im.height - self.pieds[1]))
        grand = Image.new("RGBA", (im.width + 40, im.height + 40), (0, 0, 0, 0))
        grand.paste(im, (20, 20))
        x, y = self.pieds[0] + 20, self.pieds[1] + 20
        return grand.resize((2 * demi, haut + bas), Image.Resampling.BOX, box=(x - demi / k, y - haut / k, x + demi / k, y + bas / k))

    def animation(self, etat, etapes, reprise=None, pieds=PIEDS):
        self.pieds = pieds
        """etapes : liste de (image, ms) ; reprise : numero ou la boucle recommence."""
        noms = []
        durees = []
        debut = None
        for i, (im, ms) in enumerate(etapes):
            nom = self.image(im)
            if i == reprise:
                debut = len(noms)
            if noms and noms[-1] == nom and i != reprise:
                durees[-1] += ms
            else:
                noms.append(nom)
                durees.append(ms)
        with open(os.path.join(self.dossier, etat + ".json"), "w", encoding="utf-8") as f:
            json.dump({"images": noms, "ms": durees, "reprise": debut, "sol": math.ceil((etapes[0][0].height - pieds[1]) * CASE / ECHELLE) if self.clawd else 0}, f)
        print("  %-14s %3d etapes, %5.1f s" % (etat, len(noms), sum(durees) / 1000))


def importer_codex(nom="codex"):
    chemin = os.path.join(dossier_appli("OpenAI.Codex"), "app", "resources", "webview.asar")
    planche = Image.open(io.BytesIO(lire_asar(chemin, r"/%s-spritesheet.*\.webp$" % nom))).convert("RGBA")
    if planche.size != (1536, 2288):
        sys.exit("Planche Codex inattendue : %r" % (planche.size,))

    def case(ligne, colonne):
        x, y = colonne * LARGEUR, ligne * HAUTEUR
        return planche.crop((x, y, x + LARGEUR, y + HAUTEUR))

    def rangee(ligne, nombre, ms, dernier):
        return [(case(ligne, i), dernier if i == nombre - 1 else ms) for i in range(nombre)]

    # Durees et regles lues dans l'application : chaque etat est joue trois fois,
    # puis Codex revient a son repos, six fois plus lent.
    repos = [(case(0, i), 6 * ms) for i, ms in enumerate((280, 110, 110, 140, 140, 320))]
    print(nom)
    p = Personnage("openai" if nom == "codex" else "openai_" + nom)
    p.animation("attente", repos, 0)
    for etat, ligne, nombre, ms, dernier in (
            ("travail", 7, 6, 120, 220), ("pret", 8, 6, 150, 280), ("besoin", 6, 6, 150, 260),
            ("erreur", 5, 8, 140, 240), ("saut", 4, 5, 140, 280),
            ("marche_droite", 1, 8, 120, 220), ("marche_gauche", 2, 8, 120, 220)):
        trois = rangee(ligne, nombre, ms, dernier) * 3
        p.animation(etat, trois + repos, len(trois))
    p.animation("reflexion", rangee(7, 6, 120, 220) * 3 + repos, 18)
    p.animation("termine", rangee(8, 6, 150, 280) * 3 + repos, 18)
    p.animation("salut", rangee(3, 4, 140, 280) * 3)


def lire_lotties(chemin):
    """Les animations du Clawd qui vit dans l'application Claude."""
    def parcourir(noeud):
        for nom, v in noeud.get("files", {}).items():
            if "files" in v:
                yield from parcourir(v)
            elif "offset" in v and nom.endswith(".json") and 1000 < v["size"] < 1000000:
                yield int(v["offset"]), v["size"]

    resultat = {}
    with open(chemin, "rb") as f:
        entete = struct.unpack("<4I", f.read(16))
        for debut, taille in list(parcourir(json.loads(f.read(entete[3]).decode("utf-8")))):
            f.seek(8 + entete[1] + debut)
            texte = f.read(taille)
            if b'"nm":"Clawd-' in texte[:300]:
                animation = json.loads(texte.decode("utf-8"))
                resultat[animation["nm"]] = animation
    return resultat


def dessiner_lottie(animation, decalage=0, miroir=False):
    """Toutes les images d'une animation, avec le meme decoupage que l'appli."""
    groupes = []
    for groupe in reversed([g for couche in animation["layers"] for g in couche["shapes"]]):
        fond = next((e for e in groupe["it"] if e["ty"] == "fl"), None)
        if fond:
            couleur = tuple(int(x * 255 + 1e-6) for x in fond["c"]["k"][:3]) + (255,)
            groupes.append((couleur, fond["o"]["k"], [(e["p"]["k"], e["s"]["k"]) for e in groupe["it"] if e["ty"] == "rc"]))

    def visible(opacite, instant):
        if not isinstance(opacite, list):
            return opacite > 0
        passees = [cle["s"][0] for cle in opacite if cle["t"] <= instant]
        return bool(passees) and passees[-1] > 0

    resultat = []
    for instant in range(animation["op"]):
        im = Image.new("RGBA", (LARGEUR_CLAWD, HAUTEUR), (0, 0, 0, 0))
        for couleur, opacite, rectangles in groupes:
            if not visible(opacite, instant):
                continue
            for (cx, cy), (w, h) in rectangles:
                x = animation["w"] - cx if miroir else cx + decalage
                bords = [PIEDS[0] + (x - w / 2 - 1414) / 10, PIEDS[1] + (cy - h / 2 - animation["h"]) / 10]
                bords += [PIEDS[0] + (x + w / 2 - 1414) / 10, min(PIEDS[1], PIEDS[1] + (cy + h / 2 - animation["h"]) / 10)]
                g, t, r, b = [math.floor(v + 0.5) for v in bords]
                if r > g and b > t:
                    im.paste(couleur, (g, t, r, b))
        resultat.append(im)
    return resultat


def importer_clawd():
    chemin = os.path.join(dossier_appli("Claude"), "app", "resources", "app.asar")
    code = lire_asar(chemin, r"clawdQuestEngine.*\.js$").decode("utf-8")

    def dessins(nom, entier=False):
        """entier : feuille assez grande pour tout le decor ; renvoie aussi vitesse et pieds."""
        m = re.search(r'[{,]"?' + nom + r'"?:\{cat:"\w+",w:(\d+),h:(\d+),fps:(?P<fps>\d+),palette:\[([^\]]*)\],base:"([^"]*)",deltas:(?:(\[[^\]]*\])|"([^"]*)"\.split\("([^"]*)"\)),a0:\[([\d,]+)\]', code)
        if not m:
            sys.exit("Animation de Clawd introuvable : " + nom)
        w, h = int(m[1]), int(m[2])
        palette = [tuple(int(x[i:i + 2], 16) for i in (1, 3, 5)) + (255,) for x in re.findall(r"#[0-9a-fA-F]{6}", m[4])]
        deltas = json.loads(m[6]) if m[6] else m[7].split(m[8])
        a0 = [int(x) for x in m[9].split(",")]
        pixels = list(m[5])
        feuille, pieds = (LARGEUR_CLAWD, HAUTEUR), PIEDS
        if entier:
            centre, sol = (2 * a0[0] + a0[2]) * ECHELLE // 2, (a0[1] + a0[3]) * ECHELLE
            demi = max(centre, w * ECHELLE - centre) + 5
            feuille, pieds = (2 * demi, sol + 5 + max(8, h * ECHELLE - sol)), (demi, sol + 5)
        resultat = []
        for delta in [""] + deltas:
            for morceau in delta.split(",") if delta else []:
                pixels[int(morceau[:-1], 36)] = morceau[-1]
            petit = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            petit.putdata([(0, 0, 0, 0) if x == "." else palette[int(x, 36)] for x in pixels])
            grand = petit.resize((w * ECHELLE, h * ECHELLE), Image.Resampling.NEAREST)
            im = Image.new("RGBA", feuille, (0, 0, 0, 0))
            im.paste(grand, (pieds[0] - (2 * a0[0] + a0[2]) * ECHELLE // 2, pieds[1] - (a0[1] + a0[3]) * ECHELLE))
            resultat.append(im)
        return (resultat, round(1000 / int(m["fps"])), pieds) if entier else resultat

    def extrait(nom, debut, fin, fps):
        return [(im, round(1000 / fps)) for im in dessins(nom)[debut:fin + 1]]

    # Images de debut, de fin et vitesses lues dans l'application.
    print("Claude (Clawd)")
    p = Personnage("claude")
    lotties = lire_lotties(os.path.join(dossier_appli("Claude"), "app", "resources", "ion-dist.asar"))
    for nom in ("Clawd-Laptop", "Clawd-Snooze", "Clawd-Stretching"):
        if nom not in lotties:
            sys.exit("Animation de Clawd introuvable : " + nom)
    ordinateur = [(im, 83) for im in dessiner_lottie(lotties["Clawd-Laptop"], miroir=True)]

    # Le Clawd de l'application : immobile au repos, il dort apres une minute.
    p.animation("attente", [(ordinateur[-1][0], 60000)], 0)
    p.animation("ordinateur", ordinateur)
    p.animation("sieste", [(im, 83) for im in dessiner_lottie(lotties["Clawd-Snooze"], 78)], 10)
    p.animation("etirement", [(im, 83) for im in dessiner_lottie(lotties["Clawd-Stretching"], 68)])
    p.animation("reflexion", extrait("Thinking", 2, 36, 12), 0)
    p.animation("travail", ordinateur[2:34], 15)
    p.animation("termine", [(im, 62) for im, _ in ordinateur[34:]] + extrait("JumpingHappy", 3, 20, 14))
    p.animation("erreur", extrait("Disappointed", 2, 42, 12))
    images, ms, pieds = dessins("Waving", True)
    p.animation("besoin", [(im, ms) for im in images], 0, pieds)

    # Toutes les animations du mini-jeu, pour le menu.
    for nom in sorted(set(re.findall(r'"?(\w+)"?:\{cat:"\w+",w:', code))):
        images, ms, pieds = dessins(nom, True)
        p.animation("jeu_" + nom, [(im, ms) for im in images], None, pieds)


if __name__ == "__main__":
    for pet in ("codex", "dewey", "fireball", "hoots", "rocky", "seedy", "stacky", "bsod", "null-signal"):
        importer_codex(pet)
    importer_clawd()
    with open(os.path.join(SORTIE, "taille.json"), "w", encoding="utf-8") as f:
        json.dump({"case": CASE, "sol": math.ceil((HAUTEUR - PIEDS[1]) * CASE / ECHELLE)}, f)
    print("Images ecrites dans", SORTIE)
