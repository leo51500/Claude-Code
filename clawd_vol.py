"""Clawd attrape a la souris : porte, lache, puis retour chez lui.

Memes regles, memes nombres et memes dessins que dans l'application Claude :
parachute, sac a reaction (jetpack), combinaison ailee (wingsuit) ou petit saut,
selon l'endroit et la vitesse au moment ou on le lache.
Les distances sont dans l'unite de l'application : 16/11 par case du dessin.
"""
import math

CASE = 16 / 11
GRAVITE = 1500
POSE = {"parachute": 0.92, "wingsuit": 0.75, "jetpack": 0.75, "hop": 0.6}

ORANGE = "#d87656"
NOIR = "#000000"
GRIS = "#8b8b8b"
SOMBRE = "#5f5e5a"
ROUGE = "#c6613f"
CREME = "#ebdbbc"


def borner(v, mini, maxi):
    return min(max(v, mini), maxi)


def arrondi(v):
    return math.floor(v + 0.5)


def approche(vitesse, dt):
    return 1 - math.exp(-vitesse * dt)


def choisir_retour(at, maison, vitesse):
    hauteur = maison[1] - at[1]
    ecart = abs(maison[0] - at[0])
    if hauteur < 64:
        return "hop" if hauteur > -6 and ecart < 150 else "jetpack"
    if abs(vitesse[0]) > 650:
        return "wingsuit"
    return "jetpack" if ecart > 3.5 * hauteur else "parachute"


class Vol:
    """maison() donne ses pieds au repos ; bornes() : gauche, haut, droite, bas."""

    def __init__(self, maison, bornes):
        self.maison = maison
        self.bornes = bornes
        self.at = maison()
        self.phase = "carried"
        self.gear = None
        self.vitesse = (0.0, 0.0)
        self.temps = self.temps_phase = 0.0
        self.penche = self.vitesse_penche = 0.0
        self.poussee = self.progres = 0.0
        self.bouffees = []
        self.derniere_bouffee = 0.0
        self.debut, self.duree = 0.0, 1.0
        self.de = self.but = self.depart = self.arrivee = (0.0, 0.0)

    @property
    def rentre(self):
        return self.phase == "landed" and self.temps_phase > POSE[self.gear or "hop"]

    def entrer(self, phase):
        self.phase = phase
        self.temps_phase = 0.0

    def dedans(self, p):
        g, h, d, b = self.bornes()
        mx, my = self.maison()
        return (borner(p[0], min(g + 34, mx), max(d - 34, mx)), borner(p[1], min(h + 28, my - 36), max(b - 4, my)))

    def porter(self, at, vitesse):
        if self.phase != "carried":
            self.entrer("carried")
            self.gear = None
        self.at = self.dedans(at)
        self.vitesse = vitesse

    def lacher(self, vitesse):
        maison = self.maison()
        haut = self.bornes()[1] + 72
        monte = -math.sqrt(2 * GRAVITE * max(0, self.at[1] - haut))
        self.vitesse = (borner(vitesse[0], -1600, 1600), borner(vitesse[1], max(monte, -1100), 300))
        self.gear = choisir_retour(self.at, maison, self.vitesse)
        distance = math.hypot(maison[0] - self.at[0], maison[1] - self.at[1])
        if self.gear == "parachute":
            self.entrer("falling")
        elif self.gear == "jetpack":
            self.entrer("starting")
        elif self.gear == "hop":
            self.commencer_courbe(maison, borner(0.32 + distance / 600, 0.34, 0.6))
            self.entrer("flying")
        else:
            self.commencer_courbe(maison, borner(0.9 + distance / 520, 1.3, 2.8))
            self.viser()
            self.entrer("flying")

    def avancer(self, dt):
        """Avance de dt secondes, par petits pas de 1/120 s comme l'application."""
        dt = min(0.05, dt)
        n = math.ceil(dt * 120)
        for _ in range(n):
            self.pas(dt / n)

    def pas(self, dt):
        self.temps += dt
        self.temps_phase += dt
        maison = self.maison()
        if self.phase == "landed":
            k = approche(18, dt)
            self.at = (self.at[0] + (maison[0] - self.at[0]) * k, self.at[1] + (maison[1] - self.at[1]) * k)
        elif self.phase == "carried":
            k = math.exp(-12 * dt)
            self.vitesse = (self.vitesse[0] * k, self.vitesse[1] * k)
        elif self.gear == "parachute":
            self.voler_parachute(maison, dt)
        elif self.gear == "jetpack":
            self.voler_jetpack(maison, dt)
        else:
            self.suivre_courbe(maison, dt)
        self.balancer(maison, dt)
        self.souffler(dt)

    def bouger(self, dt):
        self.at = self.dedans((self.at[0] + self.vitesse[0] * dt, self.at[1] + self.vitesse[1] * dt))

    def atterrir(self, maison):
        self.vitesse = (0.0, 0.0)
        self.penche = self.vitesse_penche = 0.0
        self.entrer("landed")
        for sens in (-1, 1):
            for n in (1, 2):
                self.bouffee(maison[0] + sens * 9 * CASE, maison[1] - 2, sens * 55 * n, -14 * n, 0.3 + 0.08 * n)

    def voler_parachute(self, maison, dt):
        if self.phase != "falling":
            if self.phase == "starting" and self.temps_phase > 0.34:
                self.entrer("flying")
            self.suivre_courbe(maison, dt)
            return
        self.vitesse = (self.vitesse[0] * math.exp(-2.5 * dt), self.vitesse[1] + GRAVITE * dt)
        self.bouger(dt)
        reste = max(1, maison[1] - self.at[1])
        if (self.vitesse[1] > 0 and self.temps_phase > 0.2) or reste < 70:
            ecart = abs(maison[0] - self.at[0])
            self.commencer_courbe(maison, borner(max(reste / 120, ecart / 300), 1.2, 4))
            self.depart = (0.5 * self.vitesse[0] * self.duree, borner(self.vitesse[1] * self.duree, 0, 1.2 * reste))
            self.arrivee = (0.0, 0.8 * reste)
            self.entrer("starting")

    def voler_jetpack(self, maison, dt):
        if self.phase == "starting":
            self.poussee = 0.2
            k = math.exp(-9 * dt)
            self.vitesse = (self.vitesse[0] * k, self.vitesse[1] * k + 900 * dt)
            self.bouger(dt)
            if self.temps_phase > 0.25:
                self.entrer("flying")
            return
        pose = self.phase == "settling"
        cible = (maison[0], maison[1] + 3 if pose else maison[1] - 36)
        raideur, frein = (44, 11) if pose else (20, 7.2)
        fx = raideur * (cible[0] - self.at[0]) - frein * self.vitesse[0]
        fy = raideur * (cible[1] - self.at[1]) - frein * self.vitesse[1]
        limite = min(1, 2600 / max(math.hypot(fx, fy), 1))
        vx = self.vitesse[0] + fx * limite * dt
        vy = self.vitesse[1] + fy * limite * dt
        distance = math.hypot(cible[0] - self.at[0], cible[1] - self.at[1])
        k = min(1, (40 + 30 * math.sqrt(distance)) / max(math.hypot(vx, vy), 1e-9))
        self.vitesse = (vx * k, vy * k)
        allure = math.hypot(*self.vitesse)
        self.poussee = 0.35 if pose else borner(max(0.55 - fy * limite / 1400, allure / 800), 0.4, 1)
        self.bouger(dt)
        if abs(cible[0] - self.at[0]) >= 6:
            return
        if pose:
            if self.at[1] >= maison[1] - 1:
                self.atterrir(maison)
        elif abs(cible[1] - self.at[1]) < 10 and allure < 140:
            self.entrer("settling")

    def courbe(self, t):
        a, b = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        c, d = 3 * t ** 2 - 2 * t ** 3, t ** 3 - t ** 2
        return tuple(a * self.de[i] + b * self.depart[i] + c * self.but[i] + d * self.arrivee[i] for i in (0, 1))

    def commencer_courbe(self, maison, duree):
        self.de = self.at
        self.but = maison
        self.debut = self.temps
        self.duree = duree

    def viser(self):
        """Cherche une belle courbe de planeur qui reste dans l'ecran."""
        gauche, haut, droite, _ = self.bornes()
        bx, by = self.but
        dx, dy = self.de
        s = 1.0
        while s > 0.05:
            self.depart = (self.vitesse[0] * self.duree * s, borner(self.vitesse[1] * self.duree, -1400, by - dy) * s)
            ecart = bx - dx - self.depart[0] * 0.3
            sens = -1 if ecart < 0 else 1
            self.arrivee = (sens * 190 * self.duree * s, 0.9 * (by - dy) * s)
            points = [self.courbe(i / 25) for i in range(25)]
            if all(x > gauche + 34 and x < max(droite - 34, bx + 1) and y > min(haut + 72, dy - 1) and y <= by + 1 for x, y in points):
                return
            s *= 0.82

    def suivre_courbe(self, maison, dt):
        k = approche(8, dt)
        self.but = (self.but[0] + (maison[0] - self.but[0]) * k, self.but[1] + (maison[1] - self.but[1]) * k)
        n = self.progres = borner((self.temps - self.debut) / self.duree, 0, 1)
        avant = self.at
        if self.gear == "hop":
            self.at = (self.de[0] + (self.but[0] - self.de[0]) * n, self.de[1] + (self.but[1] - self.de[1]) * n * n - 52 * n * (1 - n))
        else:
            self.at = self.dedans(self.courbe(1 - (1 - n) ** 1.25 if self.gear == "wingsuit" else n))
        d = max(dt, 0.001)
        self.vitesse = ((self.at[0] - avant[0]) / d, (self.at[1] - avant[1]) / d)
        if n == 1:
            self.atterrir(maison)

    def balancer(self, maison, dt):
        if self.phase == "landed":
            return
        cible = borner(-self.vitesse[0] * 0.009, -4, 4)
        if self.gear == "parachute" and self.phase != "falling":
            k = borner((maison[1] - self.at[1]) / 90, 0, 1)
            cible = borner(-self.vitesse[0] * 0.006, -3, 3) + math.sin(self.temps * 3.4) * 2.4 * k
        self.vitesse_penche += ((cible - self.penche) * 130 - self.vitesse_penche * 9) * dt
        self.penche += self.vitesse_penche * dt

    def bouffee(self, x, y, vx, vy, vie):
        self.bouffees.append([x, y, vx, vy, 0.0, vie])

    def souffler(self, dt):
        if self.gear == "jetpack" and self.phase not in ("carried", "landed") and self.temps - self.derniere_bouffee > 1 / 36:
            self.derniere_bouffee = self.temps
            for sens in (-1, 1):
                self.bouffee(self.at[0] + sens * 11 * CASE, self.at[1] + 8, sens * 8, 70, 0.28)
        k = math.exp(-6 * dt)
        for b in self.bouffees:
            b[4] += dt
            b[2] *= k
            b[3] *= k
            b[0] += b[2] * dt
            b[1] += b[3] * dt
        self.bouffees = [b for b in self.bouffees if b[4] < b[5]]

    def dessin(self):
        """Rectangles (couleur, x, y, largeur, hauteur) en cases, pieds en (0, 0)."""
        liste = []

        def rect(couleur, x, y, w, h):
            if w > 0 and h > 0:
                liste.append((couleur, int(x), int(y), int(w), int(h)))

        for x, y, _, _, age, vie in self.bouffees:
            t = 3 - math.floor(age / vie * 3)
            rect(GRIS, arrondi((x - self.at[0]) / CASE - t / 2), arrondi((y - self.at[1]) / CASE - t / 2), t, t)
        if self.phase == "landed":
            dessiner_pose(rect, self)
        elif self.phase == "flying" and self.gear == "wingsuit":
            dessiner_planeur(rect, self)
        else:
            dessiner_air(rect, self)
        return liste


def image_no(temps):
    return math.floor(temps * 12)


def yeux(rect, style, x, y):
    for g in (x - 6, x + 4):
        if style == "open":
            rect(NOIR, g, y, 2, 2)
        elif style == "wide":
            rect(NOIR, g, y - 1, 2, 3)
        elif style == "shut":
            rect(NOIR, g, y + 1, 2, 1)
        else:
            rect(NOIR, g - 1, y + 1, 1, 1)
            rect(NOIR, g, y, 2, 1)
            rect(NOIR, g + 2, y + 1, 1, 1)


def corps(rect, bras, pattes):
    h = 6 if bras < -16 else 4
    rect(ORANGE, -8, -16, 16, 12)
    rect(ORANGE, -12, bras, 4, h)
    rect(ORANGE, 8, bras, 4, h)
    for x, longueur in zip((-8, -4, 2, 6), pattes):
        rect(ORANGE, x, -4, 2, longueur)


def dessiner_air(rect, vol):
    n = image_no(vol.temps)
    penche = arrondi(vol.penche)
    vx, vy = vol.vitesse

    def tordu(couleur, x, y, w, h):
        for i in range(h):
            k = borner(math.floor((y + i + 16) / 4) / 3, 0, 1)
            rect(couleur, x + arrondi(penche * k), y + i, w, 1)

    regard = borner(arrondi(vx / 350), -1, 1)
    tete = arrondi(penche / 8)
    if vol.phase == "carried":
        vite = abs(vx) + abs(vy) > 120
        agite = vite or n % 14 < 2
        r = n % 2
        corps(tordu, (-12, -19)[r] if vite else -12, ((5, 3, 5, 3), (3, 5, 3, 5))[r] if agite else (4, 5, 5, 4))
        yeux(rect, "wide" if vite else "open", tete + regard, -14)
    elif vol.gear == "jetpack":
        debut = vol.phase == "starting"
        reacteurs(tordu, vol.poussee, n % 2)
        corps(tordu, -12, (1, 1, 1, 1) if debut else (3, 3, 3, 3))
        yeux(rect, "wide" if debut else "open", tete + regard, -14)
    elif vol.gear == "parachute" and vol.phase != "falling":
        debut = vol.phase == "starting"
        i = image_no(vol.temps_phase)
        toile(rect, -penche, (0.25, 0.55, 1.08)[i] if debut and i < 3 else 1)
        corps(tordu, -20, (4, 3, 4, 3) if n % 8 < 4 else (3, 4, 3, 4))
        yeux(rect, "wide" if debut else "happy", tete, -14)
    else:
        corps(tordu, (-18, -20)[n % 2], (3, 4, 4, 3))
        yeux(rect, "wide", tete + regard, -14)


def dessiner_pose(rect, vol):
    r = image_no(vol.temps_phase)

    def voile():
        dome(rect, -7 * max(0, r - 3), (-34, -25, -22, -21, -17, -10, -3)[r], (18, 17, 14, 14, 15, 16, 17)[r], (9, 9, 8, 7, 6, 4, 3)[r])

    para = vol.gear == "parachute" and r < 7
    dessous = para and r < 4
    if para and not dessous:
        voile()
    if vol.gear == "jetpack" and r < 3:
        def glisse(couleur, x, y, w, h):
            rect(couleur, x - (1 if x > 0 else -1) * 3 * r, y + (4, 3, 0)[r], w, h)
        reacteurs(glisse, 0, 0)
    if r < 2:
        t = 3 - r
        if vol.gear == "wingsuit":
            ailes(lambda c, x, y, w, h: rect(c, x, y + t, w, h), (9, 4)[r], 0, 0)
        rect(ORANGE, -9, t - 15, 18, 13 - t)
        rect(ORANGE, -13, t - 11, 4, 4)
        rect(ORANGE, 9, t - 11, 4, 4)
        for x in (-9, -4, 2, 7):
            rect(ORANGE, x, -2, 2, 2)
        yeux(rect, "shut", 0, t - 13)
    else:
        t = r - (4 if vol.gear == "parachute" else 2)
        content = 0 <= t < 5
        saut = (2, 3, 2)[t] if 0 <= t < 3 else 0

        def haut(couleur, x, y, w, h):
            rect(couleur, x, y - saut, w, h)

        corps(haut, -20 if content else -12, (4, 4, 4, 4))
        if dessous:
            yeux(haut, "wide", 0, -12)
        else:
            yeux(haut, "happy" if content else "open", 0, -14)
        if vol.gear == "wingsuit" and content:
            lunettes(haut, -18)
    if dessous:
        voile()


def dome(rect, x, y, rayon, hauteur):
    for clair in (False, True):
        for o in range(hauteur):
            s = (hauteur - 1 - o) / hauteur
            c = arrondi(rayon * math.sqrt(1 - s ** 2))
            part = 2 * c / 5
            for r in ((1, 3) if clair else (0,)):
                i = arrondi(r * part)
                fin = arrondi((r + 1) * part) if clair else 2 * c
                rect(CREME if clair else ROUGE, x - c + i, y + o, fin - i, 1)


def toile(rect, x, ouverture):
    r = max(3, arrondi(18 * ouverture))
    for haut, bas in ((1 - r, -11), (-arrondi(r * 0.35), -9), (arrondi(r * 0.35), 8), (r - 2, 10)):
        for i in range(12):
            rect(GRIS, arrondi(x + haut + (bas - x - haut) * i / 11), -31 + i, 1, 1)
    h = arrondi(12 * min(1, 0.45 + ouverture * 0.6))
    dome(rect, x, -31 - h, r, h)


def reacteurs(rect, poussee, n):
    for r in (-13, 9):
        rect(ROUGE, r, -18, 4, 1)
        rect(GRIS, r, -17, 4, 11)
        rect(SOMBRE, r if r < 0 else r + 3, -17, 1, 11)
        rect(SOMBRE, r + 1, -6, 2, 1)
        if not poussee:
            continue
        i = arrondi(poussee * 8) + n
        rect("#f2b84b", r + 1, -5, 2, i)
        rect("#e8743b", r + 3 * (1 - n), -5, 1, math.ceil(i / 2))
        rect("#e8743b", r + 1 + n, i - 5, 1, 2)


def dessiner_planeur(rect, vol):
    fin = vol.progres > 0.84
    r = image_no(vol.temps) % 2
    incline = 0 if fin else borner(vol.vitesse[0] / 90, -6, 6)

    def aile(couleur, x, y, w, h):
        for c in range(x, x + w):
            k = max(0, abs(c + 0.5) - 8) / 15
            decale = arrondi(incline * k) * (1 if c + 0.5 > 0 else -1)
            rect(couleur, c, y + decale - (2 if fin else 0), 1, h)

    ailes(aile, min(15, 5 + 5 * image_no(vol.temps_phase)), 7 if fin else 4, r)
    for e in range(5):
        t = max(0, e - 1)
        aile(ROUGE, -7 - e // 2, e - 4, 7 - t + e // 2, 1)
        aile(ROUGE, t, e - 4, 7 - t + e // 2, 1)
    aile(ORANGE, -8, -16, 16, 12)
    aile("#be684d", -8, -5, 16, 1)
    aile(ORANGE, -10, -1, 3, 3)
    aile(ORANGE, 7, -1, 3, 3)
    aile(SOMBRE, -8, -14, 16, 1)
    regard = borner(arrondi(vol.vitesse[0] / 300), -1, 1)
    for x in (-7, 1):
        aile(SOMBRE, x, -15, 6, 4)
        aile("#dcdad2", x + 1, -14, 4, 2)
        aile(NOIR, x + 2 + regard, -14, 2, 2)


def lunettes(rect, y):
    rect(SOMBRE, -8, y + 1, 16, 1)
    for x in (-7, 1):
        rect(SOMBRE, x, y, 6, 3)
        rect("#dcdad2", x + 1, y + 1, 4, 1)


def ailes(rect, envergure, chute, n):
    for couleur in (ROUGE, CREME, ORANGE):
        for a in range(8, 8 + envergure):
            if couleur == CREME and (a + 3) % 7 > 2:
                continue
            t = (a - 8) / 15
            haut = arrondi(-15 - chute * t)
            bas = arrondi(-4 - 9 * math.sqrt(t)) - (1 if a % 5 == n else 0)
            for x in (a, -a - 1):
                rect(couleur, x, haut, 1, 2 if couleur == ORANGE else max(2, bas - haut))
