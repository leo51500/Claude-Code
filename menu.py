"""Le menu du clic droit, dessine aux couleurs de Claude (Clawd) ou de Codex."""
import ctypes
import os
import time

import voix
from bulles import Dessin, theme_clair

LARGEUR = 270
LARGE = 390    # page des animations, en colonnes
MARGE = 18
LIGNE = 32
THEMES = {
 ("claude", False): dict(fond=0xFF262624, bord=0xFF45443F, encre=0xFFFAF9F5, doux=0xFFA6A49C, survol=0xFF3A3935, accent=0xFFD97757),
 ("claude", True): dict(fond=0xFFFAF9F5, bord=0xFFDDD9CC, encre=0xFF141413, doux=0xFF73726C, survol=0xFFEEEBE0, accent=0xFFC6613F),
 ("openai", False): dict(fond=0xFF181818, bord=0xFF363636, encre=0xFFFFFFFF, doux=0xFF9B9B9B, survol=0xFF2C2C2C, accent=0xFF339CFF),
 ("openai", True): dict(fond=0xFFFFFFFF, bord=0xFFE2E2E2, encre=0xFF0D0D0D, doux=0xFF6B6B6B, survol=0xFFF1F1F1, accent=0xFF0285FF),
 ("mistral", False): dict(fond=0xFF1E1E1E, bord=0xFF3D3A36, encre=0xFFFFFFFF, doux=0xFFA39E96, survol=0xFF33302C, accent=0xFFFF8205),
 ("mistral", True): dict(fond=0xFFFFFAEB, bord=0xFFE9E2CB, encre=0xFF1E1E1E, doux=0xFF756F63, survol=0xFFFFF0C3, accent=0xFFFA500F),
}


def theme(cle):
 return THEMES[cle.split("_")[0], theme_clair()]


def voile(couleur, part):
 return round((couleur >> 24) * part) << 24 | couleur & 0xFFFFFF


class Menu:
 def __init__(self, app, fabrique):
  self.app, self.fabrique = app, fabrique
  self.fenetre = None
  self.ouvert = False
  self.cle, self.page = "claude", "accueil"
  self.zones = []
  self.survol = None
  self.enfonce = False
  self.numero = 0  # apparition ou disparition en cours
  self.montee = 0  # il arrive en montant un peu
  self.passage = None  # changement de page : (debut, sens, largeur et hauteur de depart)
  self.taille = None
  self.barre = None  # la ligne eclairee, qui glisse vers celle de la souris : [y, hauteur, opacite]
  self.leviers = {}  # position de chaque interrupteur, de 0 a 1
  self.dernier = 0.0

 @property
 def bouge(self):
  return bool(self.ouvert and (self.passage or self.en_retard()))

 def ouvrir(self, cle, x, y):
  if not self.fenetre:
   self.fenetre = self.fabrique(self.app.root)
   self.fenetre.top.bind("<ButtonRelease-1>", self.clic)
  self.cle, self.page, self.point = cle, "accueil", (x, y)
  self.ouvert, self.survol, self.enfonce = True, None, True
  self.passage = self.barre = None
  self.leviers = {}
  if self.app.anime:
   self.fenetre.cacher()
   self.fenetre.opacite, self.montee = 0, 10
  self.dessiner()
  self.fondre(255, 0, 0.16)
  self.app.actualiser_quota()

 def fondre(self, vers, montee, duree):
  """Il apparait en montant un peu, et disparait de meme."""
  self.numero += 1
  numero, f, de, haut = self.numero, self.fenetre, self.fenetre.opacite, self.montee

  def pas(t):
   if numero != self.numero:
    return
   self.montee = haut + (montee - haut) * t
   f.opacite = round(de + (vers - de) * t)
   if self.ouvert:
    self.placer()
   f.voiler(f.opacite)

  self.app.adoucir(duree, pas, lambda: f.cacher() if numero == self.numero and not vers else None)

 def fermer(self):
  if self.ouvert:
   self.ouvert = False
   self.fondre(0, 0, 0.12)

 def lignes(self):
  """Le contenu de la page : (genre, texte, detail, action)."""
  app, cle, r = self.app, self.cle, self.app.reglages
  aller = lambda page: lambda: self.changer(page)
  faire = lambda fonction: lambda: (self.fermer(), fonction())
  regler = lambda nom, valeur: lambda: (app.regler(nom, valeur), self.dessiner())
  nom = {"claude": "Claude", "openai": app.nom_codex(), "mistral": "Mistral"}.get(cle, "Mistral Large")
  if self.page == "accueil":
   vocal = app.voix.active
   nouveau = [("action", "Mettre à jour", app.maj["trouvee"], faire(app.installer_maj))] if app.maj["trouvee"] else []
   if app.range:
    return [("titre", nom, "", None)] + nouveau + [
     ("action", "Montrer", "Ctrl+Alt+C", faire(lambda: app.ranger(False)))]
   connexion = [] if r["quota_connecte"] else [("action", "Connecte-toi pour voir ton quota", "", faire(app.connecter_quota))]
   liste = [("titre", nom, "Codex" if cle == "openai" else "", None)] + nouveau + connexion + [
    ("action", "Écrire un message", "Ctrl+Alt+M", faire(app.mini.ouvrir)),
    ("action", "Arrêter le chat vocal" if vocal else "Chat vocal", "", faire(app.voix.arreter if vocal else app.voix.demarrer)),
    ("action", "Dicter un message", "", faire(lambda: app.piloter("dictee"))),
    ("action", "Nouvelle discussion", "", faire(lambda: (app.ouvrir_application(), app.piloter("nouveau")))),
    ("action", "Ouvrir France Student IA", "", faire(app.ouvrir_application)),
    ("sep", "", "", None)]
   if cle == "openai":
    liste.append(("page", "Personnage", nom, aller("personnages")))
   if app.animations(cle):
    liste.append(("page", "Animations", "", aller("animations")))
   liste += [("page", "Réglages", "", aller("reglages")), ("sep", "", "", None),
    ("action", "Cacher", "Ctrl+Alt+C", faire(app.ranger))]
   return liste
  if self.page == "personnages":
   return [("retour", "Personnage", "", aller("accueil"))] + [("coche" if r["codex"] == n else "action", t, "", faire(lambda n=n: app.choisir_codex(n))) for n, t in app.personnages()]
  if self.page == "animations":
   return [("retour", "Animations", "", aller("accueil"))] + [("case", t, "", faire(lambda n=n: app.commencer_geste(cle, n))) for n, t in app.jeux(cle)]
  if self.page == "tailles":
   return [("retour", "Taille", "", aller("reglages"))] + [("coche" if r["taille"] == v else "action", t, "", faire(lambda v=v: app.changer_taille(v))) for v, t in app.tailles()]
  if self.page == "micro":
   return [("retour", "Micro", "", aller("reglages")), ("action" if r["micro"] else "coche", "Automatique", "", regler("micro", ""))] + [("coche" if r["micro"] == m else "action", voix.nom_court(m), "", regler("micro", m)) for m in voix.micros()]
  if self.page == "sourdine":
   return [("retour", "Discussions en sourdine", "", aller("reglages"))] + [("action", m["titre"], "Réactiver", regler("sourdine", [a for a in r["sourdine"] if a["id"] != m["id"]])) for m in r["sourdine"]]
  liste = [("retour", "Réglages", "", aller("accueil")),
   ("page", "Taille", dict(app.tailles()).get(r["taille"], "").split(" (")[0], aller("tailles")),
   ("interrupteur", "Afficher les bulles", r["bulles"], regler("bulles", not r["bulles"])),
   ("interrupteur", "Seulement à la demande (Ctrl+Alt+C)", r["demande"], lambda: (self.fermer(), app.regler_demande(not r["demande"])))]
  if cle == "claude":
   liste.append(("interrupteur", "Rentrer à sa place après", r["retour"], regler("retour", not r["retour"])))
  if cle != "openai":
   liste.append(("interrupteur", "Bouger de temps en temps", r["vivant"], regler("vivant", not r["vivant"])))
  if r["quota_connecte"]:
   liste.append(("action", "Déconnecter le quota", "", faire(app.deconnecter_quota)))
  liste.append(("page", "Micro", voix.nom_court(r["micro"]) if r["micro"] else "Automatique", aller("micro")))
  liste.append(("action", "Mises à jour", app.etat_maj(), lambda: (app.verifier_maj(True), self.dessiner())))
  if r["sourdine"]:
   liste.append(("page", "Discussions en sourdine", str(len(r["sourdine"])), aller("sourdine")))
  return liste

 def changer(self, page):
  profondeur = {"accueil": 0, "tailles": 2, "sourdine": 2, "micro": 2}
  sens = 1 if profondeur.get(page, 1) > profondeur.get(self.page, 1) else -1
  self.page, self.survol, self.barre = page, None, None
  self.leviers = {}
  self.passage = (time.monotonic(), sens, self.taille) if self.app.anime and self.taille else None
  self.dessiner()

 def en_retard(self):
  """Vrai si la ligne eclairee ou un interrupteur n'est pas encore arrive."""
  zone = next((z for z in self.zones if z[0] == self.survol), None)
  but = [zone[2], zone[4], 1.0] if zone else [self.barre[0], self.barre[1], 0.0] if self.barre else None
  if but and (not self.barre or max(abs(a - b) for a, b in zip(self.barre, but)) > 0.02):
   return True
  return any(position != but for position, but in self.leviers.values())

 def rattraper(self):
  """Un petit pas vers la ligne survolee, et vers la position des interrupteurs."""
  maintenant = time.monotonic()
  part = 1 - 0.5 ** (min(0.04, maintenant - self.dernier) / 0.028) if self.app.anime else 1.0
  self.dernier = maintenant
  zone = next((z for z in self.zones if z[0] == self.survol), None)
  if zone and (not self.barre or self.barre[2] < 0.05):
   self.barre = [zone[2], zone[4], 0.0]
  if self.barre:
   but = [zone[2], zone[4], 1.0] if zone else [self.barre[0], self.barre[1], 0.0]
   self.barre = [b if abs(a - b) < 0.02 else a + (b - a) * part for a, b in zip(self.barre, but)]
  for nom, (position, but) in self.leviers.items():
   self.leviers[nom] = (but if abs(position - but) < 0.03 else position + (but - position) * part, but)

 def dessiner(self):
  c = theme(self.cle)
  t = 1.0
  if self.passage:
   t = min(1.0, (time.monotonic() - self.passage[0]) / 0.2)
   t = 1 - (1 - t) ** 3
  large = LARGE if self.page == "animations" else LARGEUR
  plans, y, colonne = [], MARGE + 8, 0
  for i, (genre, texte, detail, action) in enumerate(self.lignes()):
   if genre == "case":
    w = (large - 16) // 3
    plans.append((i, genre, texte, detail, action, MARGE + 8 + colonne * w, y, w, 28))
    colonne = (colonne + 1) % 3
    y += 0 if colonne else 28
    continue
   h = {"sep": 11, "titre": 44}.get(genre, LIGNE)
   plans.append((i, genre, texte, detail, action, MARGE + 6, y, large - 12, h))
   y += h
  y += 28 if colonne else 0
  haut = y + 8 - MARGE
  cote = 0
  self.taille = (large, haut)
  if self.passage:
   _, sens, avant = self.passage
   cote = round(sens * 26 * (1 - t))
   large, haut = (round(a + (b - a) * t) for a, b in zip(avant, self.taille))
   self.taille = (large, haut)
   if t >= 1:
    self.passage = None
  encre, doux, accent = (voile(c[nom], t) for nom in ("encre", "doux", "accent"))
  d = Dessin(large + 2 * MARGE, haut + 2 * MARGE)
  for i in range(14, 0, -2):
   d.rond(MARGE - i, MARGE - i + 4, large + 2 * i, haut + 2 * i, 16 + i, 0x08000000)
  d.rond(MARGE + 0.5, MARGE + 0.5, large - 1, haut - 1, 16, c["fond"], c["bord"])
  self.zones = []
  if self.barre and self.barre[2] and not self.passage:
   zone = next((p for p in plans if p[0] == self.survol), None)
   x, w = (zone[5], zone[7]) if zone else getattr(self, "colonne", (MARGE + 6, large - 12))
   self.colonne = (x, w)
   d.rond(x, self.barre[0] + 1, w, self.barre[1] - 2, 9, voile(c["survol"], self.barre[2]))
  for i, genre, texte, detail, action, x, y, w, h in plans:
   x += cote
   if y + h > MARGE + haut:
    continue  # le menu grandit encore
   if genre == "sep":
    d.traits([(x + 8, y + 5), (x + w - 8, y + 5)], c["bord"], 1)
    continue
   if genre == "titre":
    d.poser_image(self.app.icone(self.cle), x + 5, y + 7, 24, 22)
    d.texte(texte, x + 34, y + 8, w - 106, 20, encre, 14, True)
    part, quota, quand = self.app.quota()
    vise = self.survol == i
    if quota:
     d.arc(x + w - 32, y + 8, 21, 0, 360, voile(c["bord"], t), 3.5)
     if part:
      d.arc(x + w - 32, y + 8, 21, -90, 360 * part, accent, 3.5)
    l = d.largeur_texte(quota, 12, True) + 4 if quota else -30
    if quota:
     d.texte(quota, x + w - 38 - l, y + 9, l, 18, encre if part is not None else doux, 12, True)
    texte_droit = quand if quand and vise else self.app.version
    l2 = d.largeur_texte(texte_droit, 10) + 4
    d.texte(texte_droit, x + w - 42 - l - l2, y + 11, l2, 16, doux, 10)
    d.traits([(x + 8, y + 37), (x + w - 8, y + 37)], c["bord"], 1)
    self.zones.append((i, x, y, w, 36, self.app.lire_quota))
    continue
   self.zones.append((i, x, y, w, h, action))
   milieu = y + h / 2
   if genre == "case":
    d.texte(texte, x + 6, milieu - 9, w - 8, 18, encre, 12)
    continue
   if genre == "retour":
    d.traits([(x + 15, milieu - 5), (x + 10, milieu), (x + 15, milieu + 5)], accent, 1.8)
    d.texte(texte, x + 28, milieu - 9, w - 34, 19, encre, 13, True)
    continue
   d.texte(texte, x + 12, milieu - 9, w - (130 if detail and genre != "interrupteur" else 56), 19, encre, 13)
   if genre == "interrupteur":
    part = self.leviers.setdefault(texte, (float(detail), float(detail)))[0]
    self.leviers[texte] = (part, float(detail))
    d.rond(x + w - 40, milieu - 8, 30, 16, 8, voile(c["bord"], t))
    d.rond(x + w - 40, milieu - 8, 30, 16, 8, voile(c["accent"], t * part))
    d.rond(x + w - 38 + 14 * part, milieu - 6, 12, 12, 6, voile(0xFFFFFFFF, t))
   elif genre == "coche":
    d.traits([(x + w - 22, milieu), (x + w - 18, milieu + 4), (x + w - 11, milieu - 4)], accent, 2)
   elif genre == "page":
    d.traits([(x + w - 15, milieu - 4), (x + w - 11, milieu), (x + w - 15, milieu + 4)], doux, 1.6)
   if detail and genre in ("action", "page"):
    fin = x + w - (22 if genre == "page" else 10)
    l = min(110, d.largeur_texte(detail, 11) + 4)
    d.texte(detail, fin - l, milieu - 8, l, 17, doux, 11)
  self.image = d.finir()
  self.placer()

 def placer(self):
  x, y = self.point
  g, haut, dr, bas = self.app.zone_travail(x, y)
  w, h = self.image.largeur, self.image.hauteur
  px = x - MARGE if x - MARGE + w <= dr else x - w + MARGE
  py = y - h + MARGE if y - h + MARGE >= haut else y - MARGE
  self.fenetre.afficher(self.image, min(max(px, g), dr - w), min(max(py, haut), bas - h) + round(self.montee))

 def actualiser(self):
  if not self.ouvert:
   return
  f = self.fenetre
  x, y = self.app.root.winfo_pointerxy()
  dedans = f.x + MARGE <= x < f.x + f.l - MARGE and f.y + MARGE <= y < f.y + f.h - MARGE
  appui = bool((ctypes.windll.user32.GetAsyncKeyState(1) | ctypes.windll.user32.GetAsyncKeyState(2)) & 0x8000)
  if self.app.mascotte() is None and not self.app.range or appui and not self.enfonce and not dedans:
   self.fermer()  # clic ailleurs
   return
  self.enfonce = appui
  survol = next((i for i, zx, zy, w, h, _ in self.zones if zx <= x - f.x < zx + w and zy <= y - f.y < zy + h), None)
  if self.passage:
   self.dessiner()
   return
  self.survol = survol
  if self.en_retard():
   self.rattraper()
   self.dessiner()

 def clic(self, e):
  if not self.ouvert:
   return  # il est en train de disparaitre
  for _, x, y, w, h, action in self.zones:
   if x <= e.x < x + w and y <= e.y < y + h:
    action()
    return
