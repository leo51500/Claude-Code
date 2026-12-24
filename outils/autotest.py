#!/usr/bin/env python3
"""Tests d'integration du compagnon.

Verifie les images, les etats, l'API locale, les reglages persistants, les
menus personnalises et l'arret par /quitter.

Usage :
    python outils/autotest.py
"""
import importlib.machinery
import importlib.util
import json
import os
import queue
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHEMIN = os.path.join(RACINE, "compagnon.pyw")

chargeur = importlib.machinery.SourceFileLoader("compagnon", CHEMIN)
spec = importlib.util.spec_from_loader(chargeur.name, chargeur)
compagnon = importlib.util.module_from_spec(spec)
chargeur.exec_module(compagnon)
DOSSIER_ESSAI = tempfile.mkdtemp(prefix="compagnon-autotest-")
compagnon.FICHIER_REGLAGES = os.path.join(DOSSIER_ESSAI, "reglages.json")
compagnon.FICHIER_POSITION = os.path.join(DOSSIER_ESSAI, "position.json")

OUVRIR = urllib.request.build_opener(urllib.request.ProxyHandler({})).open

app = compagnon.Application()
# La cachette est simulee : les tests ne dependent pas de la vraie application.
app.abri.activer(False)
app.abri = SimpleNamespace(place=(500, 400), activer=lambda oui: None, pret=True, calme=False, origine=lambda: (0, 0))
app.anime = False  # les mouvements ont leur propre test
resultats = []
erreurs = []
arret_ok = [False]


class Souris:
    def __init__(self, x, y, instant, num=1):
        self.x_root, self.y_root, self.time, self.num = x, y, instant, num


def noter(condition, message):
    resultats.append(("OK   " if condition else "ECHEC") + " " + message)
    if not condition:
        erreurs.append(message)


def tester_reglages():
    reglages_initiaux = dict(app.reglages)
    personnages_initiaux = {
        cle: (perso["visible"], perso["etat"])
        for cle, perso in app.persos.items()
    }
    page_initiale, cle_initiale = app.menu.page, app.menu.cle
    dessiner_menu = app.menu.dessiner
    recharger = app.recharger
    changer_taille = app.changer_taille
    poser_ici = app.poser_ici
    liste_bulles = app.bulles.liste
    fenetre_bulle, pastille = app.bulles.fenetre, app.bulles.pastille
    etat_bulles = (
        app.bulles.sort, app.bulles.cle, app.bulles.cle_pastille,
        getattr(app.bulles, "image_pastille", None),
        app.bulles.placer_cartes, app.bulles.fondre,
    )
    masque_initial = app.masque
    fichier_evenements = app.file_evenements
    dossier_officiel = compagnon.DOSSIER_OFFICIEL

    def ligne_menu(page, cle, texte):
        app.menu.page, app.menu.cle = page, cle
        return next((ligne for ligne in app.menu.lignes() if ligne[1] == texte), None)

    try:
        app.menu.dessiner = lambda: None
        app.recharger = lambda: None

        app.menu.page, app.menu.cle = "reglages", "claude"
        reglages_claude = [ligne[1] for ligne in app.menu.lignes()]
        noter(
            all(nom in reglages_claude for nom in (
                "Taille", "Afficher les bulles",
                "Seulement à la demande (Ctrl+Alt+C)",
                "Rentrer à sa place après",
            )),
            "tous les réglages de Claude sont accessibles",
        )
        app.menu.cle = "openai"
        reglages_codex = [ligne[1] for ligne in app.menu.lignes()]
        noter(
            all(nom in reglages_codex for nom in (
                "Taille", "Afficher les bulles",
                "Seulement à la demande (Ctrl+Alt+C)",
            )) and "Rentrer à sa place après" not in reglages_codex,
            "réglages Codex affichés sans option réservée à Claude",
        )

        tailles = app.tailles()
        selection_tailles = []
        app.changer_taille = lambda taille: selection_tailles.append(taille)
        for _, libelle in tailles:
            ligne = ligne_menu("tailles", "claude", libelle)
            noter(ligne is not None, "option de taille visible : " + libelle)
            if ligne:
                ligne[3]()
        noter(
            selection_tailles == [taille for taille, _ in tailles],
            "chaque option de taille déclenche la bonne valeur",
        )
        app.changer_taille = changer_taille

        app.cacher("openai")
        personnages = app.personnages()
        for nom, libelle in personnages:
            ligne = ligne_menu("personnages", "openai", libelle)
            noter(ligne is not None, "personnage disponible : " + libelle)
            if ligne:
                ligne[3]()
            noter(
                app.reglages["codex"] == nom,
                "sélection et sauvegarde du personnage " + libelle,
            )

        app.regler("bulles", True)
        ligne = ligne_menu("reglages", "claude", "Afficher les bulles")
        if ligne:
            ligne[3]()
        noter(not app.reglages["bulles"], "le menu désactive les bulles")
        ligne = ligne_menu("reglages", "claude", "Afficher les bulles")
        if ligne:
            ligne[3]()
        noter(app.reglages["bulles"], "le menu réactive les bulles")

        app.regler_demande(False)
        app.masquer(False)
        app.changer_etat("claude", "attente")
        ligne = ligne_menu(
            "reglages", "claude",
            "Seulement à la demande (Ctrl+Alt+C)",
        )
        if ligne:
            ligne[3]()
        noter(
            app.reglages["demande"] and app.masque
            and not app.fenetres["claude"].visible,
            "le mode à la demande range les personnages",
        )
        app.appliquer_evenements([{"raccourci": 1}])
        noter(
            not app.masque and app.fenetres["claude"].visible,
            "Ctrl+Alt+C réaffiche les personnages",
        )
        app.appliquer_evenements([{"raccourci": 1}])
        noter(app.masque, "Ctrl+Alt+C range à nouveau les personnages")
        ligne = ligne_menu(
            "reglages", "claude",
            "Seulement à la demande (Ctrl+Alt+C)",
        )
        if ligne:
            ligne[3]()
        noter(not app.reglages["demande"] and not app.masque,
              "désactiver le mode à la demande réaffiche le compagnon")
        app.changer_etat("claude", "attente")
        app.appliquer_evenements([{"raccourci": 1}])
        f = app.fenetres["claude"]
        noter(app.range and f.visible and 8 <= f.l < 100 and (f.x + f.l, f.y + f.h) == (500, 400),
            "Ctrl+Alt+C le cache derrière la barre du compte, un bout dépasse (%d x %d px)" % (f.l, f.h))
        app.abri.place = (520, 200)
        app.replacer()
        noter((f.x + f.l, f.y + f.h) == (520, 200), "menu du compte ouvert : il passe au-dessus")
        app.abri.place = None
        app.replacer()
        noter(not f.visible, "application couverte ou réduite : il disparaît avec elle")
        app.abri.place = (500, 400)
        app.replacer()
        cadre, barre, menu = (0, 0, 1000, 800), (8, 744, 248, 784), (8, 535, 296, 736)
        choisir = compagnon.abri.choisir
        noter(choisir(barre, None, cadre) == (236, 744) and choisir(barre, menu, cadre)[1] == 535
            and choisir((8, 744, 40, 784), None, cadre)[1] == choisir(None, None, cadre)[1] == 800, "cachette : barre, menu ouvert, menu latéral replié")
        noter(app.mascotte() is None and app.reglages["range"], "rangé : ni bulle ni mini-chat, choix retenu")
        noter([ligne[1] for ligne in (setattr(app.menu, "page", "accueil"), app.menu.lignes())[1]][1] == "Montrer",
            "caché : le menu propose de le montrer")
        app.debut_glisser("claude", Souris(f.x, f.y, 0))
        app.fin_glisser(Souris(f.x, f.y, 50))
        noter(not app.range and not app.reglages["range"] and f.l > 100, "un clic sur le petit bout le ressort")
        app.changer_etat("claude", "travail")
        app.ranger()
        app.ranger(False)
        noter(app.persos["claude"]["etat"] == "travail", "rangé puis ressorti pendant une réponse : il continue à travailler")
        app.menu.page, app.menu.cle = "accueil", "claude"
        cacher = [ligne for ligne in app.menu.lignes() if "acher" in ligne[1] or "anger" in ligne[1]]
        noter([ligne[1] for ligne in cacher] == ["Cacher"], "une seule façon de le cacher dans le menu")
        cacher[0][3]()
        f = app.fenetres["claude"]
        noter(app.range and f.visible, "Cacher : un petit bout dépasse")
        app.appliquer_evenements([{"montrer": True}])
        noter(not app.range and f.visible, "le raccourci Compagnon IA le remontre")

        def suivre(action):
            """Joue un mouvement et rend le plus grand saut (px), le nombre d'images et la fin."""
            action()
            points = [(f.x + f.l / 2, f.y + f.h)]
            for _ in range(600):
                encore = app.avancer_cachette("claude", 1 / 60)
                points.append((f.x + f.l / 2, f.y + f.h))
                if not encore:
                    break
            total = max(1, abs(points[-1][0] - points[0][0]) + abs(points[-1][1] - points[0][1]))
            saut = max(abs(c - a) + abs(d - b) for (a, b), (c, d) in zip(points, points[1:]))
            return saut / total, len(points)

        regarde, app.regarde = app.regarde, lambda cle: False
        app.anime = True
        app.ranger()
        saut, images = suivre(lambda: None)
        noter(saut < 0.15 and 20 < images < 200 and (f.x + f.l, f.y + f.h) == (500, 400), "il glisse jusqu'à sa cachette (%d images)" % images)
        saut, images = suivre(lambda: setattr(app.abri, "place", (536, 191)))
        noter(saut < 0.2 and images > 15 and f.y + f.h == 191, "menu du compte : il monte en glissant (%d images)" % images)
        app.abri.origine = lambda: (300, 0)
        app.abri.place = (836, 191)
        app.avancer_cachette("claude", 0.0)
        noter(f.x + f.l == 836, "fenêtre déplacée : il la suit sans retard")
        app.abri.origine, app.abri.place = lambda: (0, 0), (500, 400)
        app.ranger(False)
        saut, images = suivre(lambda: None)
        noter(saut < 0.15 and images > 20 and not app.trajets and f.l > 100, "il revient en glissant (%d images)" % images)
        app.regarde, app.anime = regarde, False
        perso = app.persos["claude"]
        for cle in ("claude", "mistral", "mistral_large"):
            app.changer_etat(cle, "travail")
            perso = app.persos[cle]
            for action, attendus in (("Lecture de notes.txt", ("jeu_Reading", "jeu_LookingAroundEyesOnly")), ("Commande : dir", ("jeu_Terminal", "jeu_Desktop")),
                    ("Recherche sur le web", ("jeu_Browsing", "jeu_LookingAround"))):
                perso["geste"] = None
                app.bulles.liste["essai"] = {"niveau": "running", "texte": action, "depuis": 0.0}
                app.spontane(cle, perso, compagnon.time.monotonic())
                noter(not app.animations(cle) or (perso["geste"] or {}).get("nom") in attendus, "%s : l'animation correspond à « %s »" % (cle, action))
            app.bulles.liste.pop("essai")
            if cle != "claude":
                app.changer_etat(cle, "reflexion")
                noter(perso["etat"] == "reflexion" and not perso["geste"], "%s réfléchit, sans finir son jeu" % cle)
                noter(len(app.animations(cle)) >= 40, "%s : %d animations dans le menu" % (cle, len(app.animations(cle))))
                perdues = [nom for nom, planche in app.images[cle].items() if not len(planche) or any(not os.path.isfile(c) for c in planche.chemins)]
                noter(not perdues, "%s : toutes les images sont là %s" % (cle, perdues or ""))
                noter(all(nom[4:] in compagnon.JEUX for nom in app.animations(cle)), "%s : tous les noms sont en français" % cle)
                app.cacher(cle)
        app.changer_etat("mistral", "attente")
        perso, survole, app.survole = app.persos["mistral"], app.survole, lambda cle: True
        perso["geste"], app.caresse = None, False
        app.caresser("mistral", perso)
        noter((perso["geste"] or {}).get("nom") == "jeu_Purring", "Mistral ronronne sous la souris")
        app.finir_geste("mistral")
        app.caresser("mistral", perso)
        noter(perso["geste"] is None, "une seule fois par passage")
        app.survole = survole
        avant = app.mascotte()
        app.commencer_geste("mistral", "jeu_Terminal")
        noter(app.mascotte() == avant, "les bulles ne bougent pas pendant ses animations")
        app.cacher("mistral")
        app.avancer_normal, app.avancer = app.avancer, lambda: 1 / 0
        app.ticks()
        app.avancer = app.avancer_normal
        journal = os.path.join(RACINE, "erreurs.log")
        noter(os.path.isfile(journal), "une erreur imprévue ne fige pas le personnage")
        if os.path.isfile(journal):
            os.remove(journal)
        app.menu.page = "reglages"
        noter(any(ligne[1] == "Mises à jour" and ligne[2] for ligne in app.menu.lignes()), "l'état des mises à jour est dans les réglages")
        def boutons_maj():
            app.bulles.cle = None
            app.bulles.actualiser(compagnon.time.monotonic())
            return {z[4]: z for z in app.bulles.zones if z[5]["id"] == "maj"}

        installations, installer = [], app.installer_maj
        app.installer_maj = lambda: installations.append(True)
        app.changer_etat("claude", "travail")
        app.recevoir_maj("9.9.9")
        zones = boutons_maj()
        noter("maj_oui" in zones and "maj_non" in zones and not installations, "mise à jour trouvée : il la propose, sans l'installer")
        app.menu.page = "accueil"
        noter(app.menu.lignes()[1][1:3] == ("Mettre à jour", "9.9.9"), "la mise à jour est aussi proposée dans le menu")
        x, y, l, h = zones["maj_non"][:4]
        app.bulles.clic(SimpleNamespace(x=x + l // 2, y=y + h // 2))
        app.recevoir_maj("9.9.9")
        noter("maj" not in app.bulles.liste and not installations, "Plus tard : il n'insiste pas")
        app.maj["rappel"] = 0
        app.recevoir_maj("9.9.9")
        x, y, l, h = boutons_maj()["maj_oui"][:4]
        app.bulles.clic(SimpleNamespace(x=x + l // 2, y=y + h // 2))
        noter(installations == [True], "un clic sur Mettre à jour l'installe tout de suite")
        app.installer_maj = installer
        app.recevoir_maj("")
        noter(app.maj["texte"] == "À jour" and not app.maj["trouvee"] and "maj" not in app.bulles.liste, "aucune mise à jour : À jour")
        app.changer_etat("claude", "attente")
        place = app.place
        g, haut, d, bas = app.zone_travail(app.fenetres["claude"].x, app.fenetres["claude"].y)

        def carte():
            app.bulles.actualiser(compagnon.time.monotonic())
            f, m = app.bulles.fenetre, __import__("bulles")
            return f.x + m.MARGE, f.y + m.MARGE, m.LARGEUR, f.h - 2 * m.MARGE

        def separes(a, b):
            return a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1]

        def poser(px, py):
            x, y, _, _ = app.corps("claude")
            app.place = (app.place[0] + round(px - x), app.place[1] + round(py - y))
            app.replacer()

        app.bulles.liste.clear()
        app.bulles.recevoir({"id": "/chat/essai", "niveau": "running", "titre": "Essai", "texte": "Travaille"})
        for nom, px, py, cote in (("au milieu", (g + d) // 2, (haut + bas) // 2, "dessous"), ("en bas", (g + d) // 2, bas - 100, "cote"),
                ("en bas à droite", d - 140, bas - 100, "cote"), ("en bas à gauche", g + 20, bas - 100, "cote"), ("en haut", (g + d) // 2, haut + 20, "dessous")):
            poser(px, py)
            c = carte()
            noter(app.bulles.cote == cote and separes(c, app.mascotte()) and c[0] >= g and c[0] + c[2] <= d and c[1] + c[3] <= bas,
                "%s : la bulle est %s et ne le cache pas" % (nom, "dessous" if cote == "dessous" else "à côté"))
            app.mini.ouvrir()
            app.root.update_idletasks()
            t = app.mini.top
            barre = (t.winfo_x(), t.winfo_y(), t.winfo_width(), t.winfo_height())
            noter(separes(carte(), barre) and separes(barre, app.mascotte()) and separes(carte(), app.mascotte()), "%s : barre de message, bulle et personnage ne se chevauchent pas" % nom)
            app.mini.fermer()
        module, mesures = __import__("bulles"), []
        for taille, libelle in tailles:
            app.regler("taille", taille)
            recharger()
            for ou, px, py in (("milieu", (g + d) // 2, (haut + bas) // 2), ("bas", (g + d) // 2, bas - 160)):
                poser(px, py)
                app.bulles.actualiser(compagnon.time.monotonic())
                f, e = app.bulles.fenetre, module.ECHELLE
                marge = round(module.MARGE * e)
                bulle = (f.x + marge, f.y + marge, f.l - 2 * marge, f.h - 2 * marge)
                app.mini.ouvrir()
                app.root.update_idletasks()
                t = app.mini.top
                barre = (t.winfo_x(), t.winfo_y(), t.winfo_width(), t.winfo_height())
                noter(abs(bulle[2] - barre[2]) <= 1 and app.mini.barre.winfo_reqheight() <= barre[3] + 1 and separes(bulle, app.mascotte()) and separes(barre, app.mascotte()),
                    "%s, %s : bulle %d x %d px, barre %d x %d px (contenu %d)" % (libelle, ou, bulle[2], bulle[3], barre[2], barre[3], app.mini.barre.winfo_reqheight()))
                app.mini.fermer()
            mesures.append(bulle[2])
            ouvertes, ouvrir = [], app.ouvrir_application
            app.ouvrir_application = lambda chat=None: ouvertes.append(chat)
            app.bulles.clic(SimpleNamespace(x=f.l - marge - 4 - round(16 * e), y=f.h // 2))
            app.ouvrir_application = ouvrir
            noter(ouvertes == ["/chat/essai"], "%s : la bulle se clique au bon endroit" % libelle)
        noter(mesures == sorted(set(mesures)), "la bulle et la barre suivent la taille du personnage : %s px" % mesures)
        app.regler("taille", 1)
        recharger()
        app.bulles.recevoir({"id": "/chat/essai2", "niveau": "running", "titre": "Essai 2", "texte": "Travaille"})
        carte()
        p = app.bulles.pastille
        noter(p.visible and separes((p.x, p.y, p.l, p.h), app.mascotte()), "le compteur n'est plus sur sa tête")
        app.bulles.liste.clear()
        app.place = place
        app.replacer()
        app.bulles.actualiser(compagnon.time.monotonic())
        for cle in ("openai", "mistral", "mistral_large", "claude"):
            app.cacher("claude")
            app.changer_etat(cle, "attente")
            f = app.fenetres[cle]
            x, y, l, h = app.corps(cle)
            x, y = int(x + l / 2), int(y + h / 2)
            g, _, d, _ = app.zone_travail(x, y)
            app.debut_glisser(cle, Souris(x, y, 0))
            app.glisser(Souris(d - 1, y, 20))
            app.fin_glisser(Souris(d - 1, y, 400))
            noter(app.range and f.x + f.l == 500 and f.y + f.h == 400 and f.l < 100, "lâché contre le bord : %s se cache (%d x %d px)" % (cle, f.l, f.h))
            app.ranger(False)
            x, _, l, _ = app.corps(cle)
            noter(not app.range and app.vol is None and x >= g and x + l <= d, "%s ressort entier dans l'écran" % cle)
            app.cacher(cle)
            app.place = place
        app.changer_etat("claude", "attente")

        app.regler("retour", False)
        ligne = ligne_menu("reglages", "claude", "Rentrer à sa place après")
        if ligne:
            ligne[3]()
        noter(app.reglages["retour"], "le menu active le retour après déplacement")

        class VolTest:
            def __init__(self):
                self.lachers = []

            def lacher(self, vitesse):
                self.lachers.append(vitesse)

        evenement = SimpleNamespace(state=0, time=50)
        vol = VolTest()
        app.vol = vol
        app.glisse = {"cle": "claude", "points": [(0, 0, 0), (40, 10, 20)]}
        app.fin_glisser(evenement)
        noter(len(vol.lachers) == 1, "le retour automatique lance le vol vers sa place")

        poses = []
        app.poser_ici = lambda: poses.append(True)
        app.vol = vol
        app.regler("retour", False)
        app.glisse = {"cle": "claude", "points": [(0, 0, 0), (40, 10, 20)]}
        app.fin_glisser(evenement)
        noter(poses == [True], "sans retour automatique, Clawd reste où on le lâche")
        app.poser_ici = poser_ici
        app.vol = None

        discussion = {"id": "/chat/test-reglages", "titre": "Discussion test"}
        app.regler("sourdine", [discussion])
        app.bulles.recevoir({
            "id": discussion["id"], "niveau": "running",
            "titre": discussion["titre"], "texte": "Test",
        })
        noter(
            discussion["id"] not in app.bulles.liste,
            "une discussion en sourdine ne crée pas de bulle",
        )
        ligne = ligne_menu("reglages", "claude", "Discussions en sourdine")
        noter(ligne is not None, "la liste des discussions en sourdine est accessible")
        ligne = ligne_menu("sourdine", "claude", discussion["titre"])
        if ligne:
            ligne[3]()
        noter(not app.reglages["sourdine"], "le menu réactive une discussion")
        app.bulles.recevoir({
            "id": discussion["id"], "niveau": "running",
            "titre": discussion["titre"], "texte": "Test",
        })
        noter(
            discussion["id"] in app.bulles.liste,
            "une discussion réactivée peut afficher une bulle",
        )

        app.regler("salues", [])
        app.saluer("claude")
        app.saluer("claude")
        noter(
            app.reglages["salues"].count("clawd") == 1,
            "le salut de Clawd est mémorisé sans doublon",
        )

        app.saluer("mistral")
        noter("mistral" in app.reglages["salues"], "Mistral salue")
        app.menu.page, app.menu.cle = "accueil", "mistral_large"
        noter(app.menu.lignes()[0][1] == "Mistral Large" and __import__("menu").theme("mistral_large"), "menu de Mistral Large")

        class FenetreTest:
            def __init__(self, visible):
                self.visible = visible
                self.opacite = 255

            def afficher(self, *_):
                self.visible = True

            def cacher(self):
                self.visible = False

        maintenant = compagnon.time.monotonic()
        app.bulles.liste = {
            "discussion-test": {
                "id": "discussion-test", "niveau": "running",
                "fin": maintenant + 30,
            }
        }
        app.bulles.fenetre = FenetreTest(True)
        app.bulles.pastille = FenetreTest(False)
        app.bulles.cle_pastille = (1, "running")
        app.bulles.image_pastille = object()
        app.bulles.sort = False
        fondu, cartes = [], []
        app.bulles.fondre = lambda opacite: fondu.append(opacite)
        app.bulles.placer_cartes = lambda *args: cartes.append(args)
        app.regler("bulles", False)
        app.bulles.actualiser(maintenant)
        noter(
            fondu == [0] and app.bulles.pastille.visible,
            "bulles désactivées : cartes masquées, compteur conservé",
        )
        app.regler("bulles", True)
        app.bulles.actualiser(maintenant + 0.1)
        noter(
            fondu[-1:] == [255] and cartes and not app.bulles.pastille.visible,
            "bulles réactivées : cartes affichées et compteur masqué",
        )

        with tempfile.TemporaryDirectory(dir=DOSSIER_ESSAI) as dossier:
            compagnon.DOSSIER_OFFICIEL = os.path.join(dossier, "images_officielles")
            app.recharger = recharger
            app.regler("taille", 1)
            app.recharger()
            largeur_claude = app.images["claude"]["attente"][0].largeur
            largeur_codex = app.images["openai"]["attente"][0].largeur
            for taille, _ in tailles:
                app.changer_taille(taille)
                facteur_claude = compagnon.facteur_taille("claude", taille)
                facteur_codex = compagnon.facteur_taille("openai", taille)
                dimensions = (
                    app.images["claude"]["attente"][0].largeur,
                    app.images["openai"]["attente"][0].largeur,
                )
                attendues = (
                    round(largeur_claude * facteur_claude),
                    round(largeur_codex * facteur_codex),
                )
                dossier_cree = os.path.exists(compagnon.DOSSIER_OFFICIEL)
                redimensionnement_ok = (
                    app.reglages["taille"] == taille
                    and dimensions == attendues
                    and not dossier_cree
                )
                message = "redimensionnement sans images officielles, taille %s" % taille
                if not redimensionnement_ok:
                    message += " (%r au lieu de %r, dossier créé: %s)" % (
                        dimensions, attendues, dossier_cree
                    )
                noter(redimensionnement_ok, message)

        with open(compagnon.FICHIER_REGLAGES, "r", encoding="utf-8") as fichier:
            enregistres = json.load(fichier)
        noter(
            all(enregistres.get(cle) == app.reglages.get(cle)
                for cle in compagnon.REGLAGES_DEPART),
            "tous les réglages sont enregistrés sur disque",
        )
    finally:
        app.menu.dessiner = dessiner_menu
        app.recharger = recharger
        app.changer_taille = changer_taille
        app.poser_ici = poser_ici
        app.file_evenements = fichier_evenements
        compagnon.DOSSIER_OFFICIEL = dossier_officiel
        app.bulles.liste = liste_bulles
        app.bulles.fenetre, app.bulles.pastille = fenetre_bulle, pastille
        (
            app.bulles.sort, app.bulles.cle, app.bulles.cle_pastille,
            image_pastille, app.bulles.placer_cartes, app.bulles.fondre,
        ) = etat_bulles
        if image_pastille is None:
            if hasattr(app.bulles, "image_pastille"):
                del app.bulles.image_pastille
        else:
            app.bulles.image_pastille = image_pastille
        for cle, valeur in reglages_initiaux.items():
            app.regler(cle, valeur)
        app.masquer(False)
        for cle, (visible, etat) in personnages_initiaux.items():
            if visible:
                app.changer_etat(cle, etat)
            else:
                app.cacher(cle)
        if masque_initial:
            app.masquer(True)
        app.menu.page, app.menu.cle = page_initiale, cle_initiale


def etape_1():
    # 1. Les images sont chargees pour chaque personnage et chaque etat.
    for cle in compagnon.NOMS:
        for etat, _ in compagnon.ETATS:
            noter(bool(app.images.get(cle, {}).get(etat)), "images %s/%s" % (cle, etat))
    for cle, etats in (
        ("claude", compagnon.ETATS_CLAWD),
        ("openai", compagnon.ETATS_CODEX),
        ("mistral", compagnon.ETATS_CODEX),
        ("mistral_large", compagnon.ETATS_CODEX),
    ):
        for etat in etats:
            planche = app.images.get(cle, {}).get(etat)
            noter(bool(planche and len(planche)), "animation %s/%s disponible" % (cle, etat))

    # 2. Les fenetres existent et gardent leur vraie transparence.
    noter(all(f.u.GetWindowLongW(f.hwnd, -20) & 0x80000 for f in app.fenetres.values()), "fenetres transparentes")

    # 3. Aucun panneau, aucun menu : seul le personnage existe.
    noter(not hasattr(app, "panneau") and not hasattr(app, "menu_clic_droit"),
                        "aucun panneau et aucun menu")
    noter(app.persos["claude"]["visible"] and app.persos["claude"]["etat"] == "attente",
                        "Claude affiche au demarrage, en attente")
    noter(not app.persos["openai"]["visible"], "OpenAI cache au demarrage")

    # 4. Les evenements d'animation changent bien l'etat.
    app.tester("attente")
    noter(app.persos["claude"]["visible"], "tester() affiche Claude")

    # 5. L'API locale recoit un evenement GET et un evenement POST.
    noter(app.serveur_actif and app.port_actif is not None,
                        "serveur local actif sur le port %s" % (app.port_actif,))
    base = "http://127.0.0.1:%d" % app.port_actif
    try:
        with OUVRIR(base + "/etat?personnage=claude&etat=travail", timeout=2) as r:
            d = json.loads(r.read().decode("utf-8"))
        noter(bool(d.get("ok")), "API GET /etat : " + json.dumps(d.get("recu"), ensure_ascii=False))
        req = urllib.request.Request(
            base + "/etat",
            data=json.dumps({"openai": "erreur"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with OUVRIR(req, timeout=2) as r:
            d = json.loads(r.read().decode("utf-8"))
        noter(bool(d.get("ok")), "API POST /etat : " + json.dumps(d.get("recu"), ensure_ascii=False))
    except Exception as e:
        noter(False, "API locale injoignable : %r" % (e,))

    app.root.after(900, etape_2)


def etape_2():
    # Les deux personnages ont change d'etat en meme temps.
    noter(app.persos["claude"]["etat"] == "travail" and app.persos["claude"]["visible"],
                        "Claude = travail apres l'API")
    noter(app.persos["openai"]["etat"] == "erreur" and app.persos["openai"]["visible"],
                        "OpenAI = erreur apres l'API")
    # Un evenement "cache" masque le personnage.
    app.appliquer_evenements([{"personnage": "openai", "etat": "cache"}])
    noter(not app.persos["openai"]["visible"], "evenement cache masque OpenAI")
    # "termine" doit revenir tout seul a "attente".
    app.changer_etat("openai", "termine")
    app.root.after(1100, etape_3)


def etape_3():
    codex = app.persos["openai"]
    # "attente" est aussi correct : la souris peut etre posee sur le personnage.
    noter(codex["etat"] in ("pret", "attente"), "Codex passe a pret apres termine")
    app.changer_etat("openai", "reflexion")
    noter(codex["etat"] == "travail", "Codex garde l'animation de travail en reflexion")

    # Gestes : salut a l'apparition, marche, puis fin du deplacement.
    app.cacher("openai")
    app.changer_etat("openai", "attente")
    noter((codex["geste"] or {}).get("nom") == "salut", "Codex salue quand il apparait")
    app.commencer_geste("openai", "marche_gauche")
    noter(app.fenetres["openai"].image is app.images["openai"]["marche_gauche"][0],
            "Codex marche quand on le deplace")
    app.finir_geste("openai")
    app.changer_etat("openai", "besoin")
    noter(codex["etat"] == "besoin", "Codex peut dire qu'il a besoin de toi")

    # Clawd attrape puis lache : il se pose la ou on le lache.
    app.changer_etat("claude", "attente")
    f = app.fenetres["claude"]
    avant = (f.x, f.y)
    app.debut_glisser("claude", Souris(500, 500, 0))
    app.glisser(Souris(300, 250, 20))
    noter(app.vol is not None and app.vol.phase == "carried", "Clawd se laisse porter")
    app.fin_glisser(Souris(300, 250, 400))
    noter(app.vol.gear == "hop", "Clawd se pose d'un petit saut")
    for _ in range(2000):
        if app.vol is None:
            break
        app.avancer_vol(app.dernier_pas + 1 / 60)
    noter(app.vol is None and abs(f.x - avant[0] + 200) <= 1 and abs(f.y - avant[1] + 250) <= 1, "Clawd reste la ou on le pose")
    app.place = (app.place[0] + 200, app.place[1] + 250)

    # "termine" revient bien a "attente" pour Claude.
    noter(app.persos["claude"]["etat"] != "termine", "Claude n'est pas bloque sur termine")

    etat_claude = app.persos["claude"]["etat"]
    info_initiale = app.bulles.liste.get("info")
    masque_initial = app.masque
    try:
        compagnon.afficher_installation_mise_a_jour(app)
        app.bulles.actualiser(time.monotonic())
        info = app.bulles.liste.get("info", {})
        noter(
            info.get("texte") == "Installation de la mise à jour en cours",
            "message d'installation de la mise à jour affiché",
        )
        noter(
            app.persos["claude"]["visible"] and app.persos["claude"]["etat"] == "travail",
            "animation de travail pendant l'installation de la mise à jour",
        )
    finally:
        if info_initiale is None:
            app.bulles.liste.pop("info", None)
        else:
            app.bulles.liste["info"] = info_initiale
        app.masque = masque_initial
        app.changer_etat("claude", etat_claude)
        app.bulles.actualiser(time.monotonic())

    try:
        tester_reglages()
    except Exception as e:
        noter(False, "exception pendant les tests des réglages : %r" % (e,))

    # Les deux menus du mini-chat utilisent le style du compagnon.
    app.fenetres["claude"].top.event_generate(
        "<ButtonRelease-3>", x=2, y=2
    )
    noter(
        app.menu.ouvert and app.menu.fenetre and app.menu.fenetre.visible,
        "un clic droit ouvre le menu principal",
    )
    if app.menu.ouvert:
        app.menu.changer("reglages")
        noter(
            any(ligne[1] == "Taille" for ligne in app.menu.lignes()),
            "le menu ouvert donne accès à la taille",
        )
    app.menu.fermer()

    app.mini.ouvrir()
    if app.mini.top:
        x, y = app.root.winfo_pointerxy()
        app.mini.menu_historique([("discussion-test", "Discussion de test")], (x, y))
        app.root.update_idletasks()
        noter(
            app.mini.menu_contextuel is not None
            and app.mini.menu_contextuel.winfo_class() == "Toplevel",
            "menu des discussions au thème du compagnon qui reste ouvert",
        )
        app.mini.fermer_menu()
        app.mini.menu_plus(Souris(x, y, 0))
        noter(
            app.mini.menu_contextuel is not None
            and app.mini.menu_contextuel.winfo_class() == "Toplevel",
            "menu d'actions personnalise",
        )
        app.mini.fermer_menu()
        envois, piloter = [], app.piloter
        app.piloter = lambda *a: envois.append(a)
        app.mini.dicter("bonjour")
        app.mini.dicter("bonjour toi", True)
        app.mini.dicter("ça va", True)
        noter(app.mini.texte.get() == "bonjour toi ça va" and not envois, "la dictée écrit dans la barre sans envoyer")
        app.mini.top.focus_force()
        app.mini.top.event_generate("<Return>")
        noter(len(envois) == 1 and envois[0][1] == "bonjour toi ça va" and app.mini.top is None, "Entrée envoie, où que soit le curseur dans la barre")
        app.mini.ouvrir()
        app.mini.joindre([CHEMIN])
        app.mini.saisie.focus_force()
        app.mini.saisie.event_generate("<Return>")
        noter(len(envois) == 2 and list(envois[1][3]) == [CHEMIN], "Entrée envoie une pièce jointe seule, une seule fois")
        capture = __import__("capture")
        copies = capture.fichiers_copies
        capture.fichiers_copies = lambda: [CHEMIN]
        app.mini.ouvrir()
        app.mini.saisie.focus_force()
        app.mini.top.update()
        app.mini.saisie.event_generate("<<Paste>>")
        noter(app.mini.fichiers == [CHEMIN] and app.mini.vide, "un fichier copié puis collé est joint, son chemin n'est pas écrit")
        app.mini.fermer()
        capture.fichiers_copies = copies
        app.piloter = piloter
        app.reglages["quota_connecte"] = False
        app.appliquer_evenements([{"quota": {"utilise": 65, "minutes": 1316}}])
        noter(app.quota() == (None, "", ""), "quota : pas connecté, ni cercle ni chiffre")
        app.reglages["quota_connecte"] = True
        noter(app.quota()[:2] == (0.65, "65 %"), "quota affiché : %s, %s" % app.quota()[1:])
        demandes, demander = [], app.demander
        app.demander = lambda options, retour, *reste: demandes.append(options)
        titres = lambda: [ligne[1] for ligne in app.menu.lignes()]
        app.menu.page, app.menu.cle, app.reglages["quota_connecte"] = "accueil", "claude", False
        app.actualiser_quota()
        noter("Connecte-toi pour voir ton quota" in titres() and not demandes, "quota : pas connecté, le menu propose de se connecter et ne lit rien")
        app.connecter_quota()
        app.quota_recu({"utilise": 65, "minutes": 1316})
        noter(demandes == [["connecter"]] and app.reglages["quota_connecte"] and "Connecte-toi pour voir ton quota" not in titres(), "quota : connecté, la ligne disparaît")
        app.quota_lu = -60.0
        app.actualiser_quota()
        app.actualiser_quota()
        noter(demandes[1:] == [["lire"]] and app.quota()[1] == "65 %" and "mise" not in app.quota()[2], "quota : le clic droit le relit une fois, l'ancien chiffre reste affiché")
        app.quota_recu({"connexion": True})
        app.quota_recu({"erreur": "essai", "connecte": True})
        noter(app.reglages["quota_connecte"], "quota : une lecture ratée ne fait pas perdre la connexion")
        app.quota_recu({"connexion": True})
        noter("Connecte-toi pour voir ton quota" in titres(), "quota : connexion expirée, le menu propose de se reconnecter")
        app.quota_recu({"utilise": 65, "minutes": 1316})
        demandes.clear()
        app.quota_a_lire = None
        app.appliquer_evenements([{"bulle": {"id": "/chat/q", "niveau": "review", "titre": "Essai", "texte": "Fini"}}])
        app.surveiller_quota(time.monotonic())
        trop_tot = list(demandes)
        app.surveiller_quota(time.monotonic() + 3)
        app.surveiller_quota(time.monotonic() + 4)
        noter(not trop_tot and demandes == [["lire"]], "quota : relu une fois en arrière-plan après une réponse")
        app.quota_recu({"utilise": 65, "minutes": 1316})
        app.demander = demander

        for cle in compagnon.NOMS:
            d = __import__("bulles").Dessin(24, 22)
            d.poser_image(app.icone(cle), 0, 0, 24, 22)
            noter(sum(a > 200 for a in d.finir().pixels()[3::4]) > 60, "menu : la vraie icône de " + cle)
        app.quota_recu({"utilise": 65, "minutes": 1316})
        app.reglages["quota"]["fin"] = time.time() - 1
        noter(app.quota()[0] is None, "quota périmé : on ne montre plus l'ancien chiffre")
        app.mini.fermer()
    else:
        noter(False, "mini-chat disponible pour tester ses menus")

    # Arret propre par l'adresse locale (c'est ce que fait arreter.bat).
    try:
        with OUVRIR("http://127.0.0.1:%d/quitter" % app.port_actif, timeout=2) as r:
            d = json.loads(r.read().decode("utf-8"))
        arret_ok[0] = bool(d.get("ok"))
    except Exception:
        arret_ok[0] = False
    # Secours : si /quitter n'a pas ferme le compagnon, on ferme ici.
    app.root.after(1500, secours)


def secours():
    try:
        app.root.destroy()
    except Exception:
        pass


app.root.after(300, etape_1)
app.root.mainloop()
shutil.rmtree(DOSSIER_ESSAI, ignore_errors=True)

noter(arret_ok[0], "arret propre par l'adresse locale (/quitter)")
for ligne in resultats:
    print(ligne)
if erreurs:
    print("\n%d verification(s) en echec." % len(erreurs))
    sys.exit(1)
print("\nTout est OK.")
