"""Le menu du clic droit, dessine aux couleurs de Claude (Clawd) ou de Codex."""
import ctypes
import os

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


class Menu:
 def __init__(self, app, fabrique):
  self.app, self.fabrique = app, fabrique
  self.fenetre = None
  self.ouvert = False
  self.cle, self.page = "claude", "accueil"
  self.zones = []
  self.survol = None
  self.enfonce = False

 def ouvrir(self, cle, x, y):
  if not self.fenetre:
   self.fenetre = self.fabrique(self.app.root)
   self.fenetre.top.bind("<ButtonRelease-1>", self.clic)
  self.cle, self.page, self.point = cle, "accueil", (x, y)
  self.ouvert, self.survol, self.enfonce = True, None, True
  self.dessiner()

 def fermer(self):
  self.ouvert = False
  if self.fenetre:
   self.fenetre.cacher()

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
     ("action", "Montrer" if app.loge else "Ressortir", "Ctrl+Alt+C", faire(lambda: app.ranger(False))),
     ("action", "Arrêter complètement", "", faire(lambda: app.file_evenements.put([{"quitter": True}])))]
   liste = [("titre", nom, "Codex" if cle == "openai" else "", None)] + nouveau + [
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
    ("action", "Ranger au bord", "Ctrl+Alt+C", faire(app.ranger)),
    ("action", "Cacher dans l'application", "", faire(app.loger))]
   return liste
  if self.page == "personnages":
   return [("retour", "Personnage", "", aller("accueil"))] + [("coche" if r["codex"] == n else "action", t, "", faire(lambda n=n: app.choisir_codex(n))) for n, t in app.personnages()]
  if self.page == "animations":
   return [("retour", "Animations", "", aller("accueil"))] + [("case", t, "", faire(lambda n=n: app.commencer_geste(cle, n))) for n, t in app.jeux(cle)]
  if self.page == "tailles":
   return [("retour", "Taille", "", aller("reglages"))] + [("coche" if r["taille"] == v else "action", t, "", faire(lambda v=v: app.changer_taille(v))) for v, t in app.tailles()]
  if self.page == "sourdine":
   return [("retour", "Discussions en sourdine", "", aller("reglages"))] + [("action", m["titre"], "Réactiver", regler("sourdine", [a for a in r["sourdine"] if a["id"] != m["id"]])) for m in r["sourdine"]]
  liste = [("retour", "Réglages", "", aller("accueil")),
   ("page", "Taille", dict(app.tailles()).get(r["taille"], "").split(" (")[0], aller("tailles")),
   ("interrupteur", "Afficher les bulles", r["bulles"], regler("bulles", not r["bulles"])),
   ("interrupteur", "Seulement à la demande (Ctrl+Alt+C)", r["demande"], lambda: (self.fermer(), app.regler_demande(not r["demande"])))]
  if cle == "claude":
   liste.append(("interrupteur", "Rentrer à sa place après", r["retour"], regler("retour", not r["retour"])))
   liste.append(("interrupteur", "Bouger de temps en temps", r["vivant"], regler("vivant", not r["vivant"])))
  liste.append(("action", "Mises à jour", app.etat_maj(), lambda: (app.verifier_maj(True), self.dessiner())))
  if r["sourdine"]:
   liste.append(("page", "Discussions en sourdine", str(len(r["sourdine"])), aller("sourdine")))
  return liste

 def changer(self, page):
  self.page, self.survol = page, None
  self.dessiner()

 def dessiner(self):
  c = theme(self.cle)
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
  d = Dessin(large + 2 * MARGE, y + 8 + MARGE)
  haut = y + 8 - MARGE
  for i in range(14, 0, -2):
   d.rond(MARGE - i, MARGE - i + 4, large + 2 * i, haut + 2 * i, 16 + i, 0x08000000)
  d.rond(MARGE + 0.5, MARGE + 0.5, large - 1, haut - 1, 16, c["fond"], c["bord"])
  self.zones = []
  for i, genre, texte, detail, action, x, y, w, h in plans:
   if genre == "sep":
    d.traits([(x + 8, y + 5), (x + w - 8, y + 5)], c["bord"], 1)
    continue
   if genre == "titre":
    d.rond(x + 8, y + 12, 12, 12, 6 if self.cle == "openai" else 2, c["accent"])
    d.texte(texte, x + 28, y + 8, w - 100, 20, c["encre"], 14, True)
    d.texte(detail, x + w - 100, y + 10, 48, 18, c["doux"], 11)
    d.texte(self.app.version, x + w - 52, y + 10, 50, 18, c["doux"], 11)
    d.traits([(x + 8, y + 37), (x + w - 8, y + 37)], c["bord"], 1)
    continue
   if self.survol == i:
    d.rond(x, y + 1, w, h - 2, 9, c["survol"])
   self.zones.append((i, x, y, w, h, action))
   milieu = y + h / 2
   if genre == "case":
    d.texte(texte, x + 6, milieu - 9, w - 8, 18, c["encre"], 12)
    continue
   if genre == "retour":
    d.traits([(x + 15, milieu - 5), (x + 10, milieu), (x + 15, milieu + 5)], c["accent"], 1.8)
    d.texte(texte, x + 28, milieu - 9, w - 34, 19, c["encre"], 13, True)
    continue
   d.texte(texte, x + 12, milieu - 9, w - (130 if detail and genre != "interrupteur" else 56), 19, c["encre"], 13)
   if genre == "interrupteur":
    d.rond(x + w - 40, milieu - 8, 30, 16, 8, c["accent"] if detail else c["bord"])
    d.rond(x + w - (24 if detail else 38), milieu - 6, 12, 12, 6, 0xFFFFFFFF)
   elif genre == "coche":
    d.traits([(x + w - 22, milieu), (x + w - 18, milieu + 4), (x + w - 11, milieu - 4)], c["accent"], 2)
   elif genre == "page":
    d.traits([(x + w - 15, milieu - 4), (x + w - 11, milieu), (x + w - 15, milieu + 4)], c["doux"], 1.6)
   if detail and genre in ("action", "page"):
    fin = x + w - (22 if genre == "page" else 10)
    l = min(110, d.largeur_texte(detail, 11) + 4)
    d.texte(detail, fin - l, milieu - 8, l, 17, c["doux"], 11)
  self.image = d.finir()
  self.placer()

 def placer(self):
  x, y = self.point
  g, haut, dr, bas = self.app.zone_travail(x, y)
  w, h = self.image.largeur, self.image.hauteur
  px = x - MARGE if x - MARGE + w <= dr else x - w + MARGE
  py = y - h + MARGE if y - h + MARGE >= haut else y - MARGE
  self.fenetre.afficher(self.image, min(max(px, g), dr - w), min(max(py, haut), bas - h))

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
  if survol != self.survol:
   self.survol = survol
   self.dessiner()

 def clic(self, e):
  for _, x, y, w, h, action in self.zones:
   if x <= e.x < x + w and y <= e.y < y + h:
    action()
    return
