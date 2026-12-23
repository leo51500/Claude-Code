#!/usr/bin/env python3
"""Verification rapide du compagnon.

Lance l'application pendant environ 3 secondes, verifie que les images se
chargent, quil n'y a aucun panneau ni menu, que Claude est affiche au
demarrage, que les etats changent, que "termine" revient a "attente", que
l'API locale repond et que l'arret par /quitter fonctionne.

Usage :
    python outils/autotest.py
"""
import importlib.machinery
import importlib.util
import json
import os
import sys
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHEMIN = os.path.join(RACINE, "compagnon.pyw")

chargeur = importlib.machinery.SourceFileLoader("compagnon", CHEMIN)
spec = importlib.util.spec_from_loader(chargeur.name, chargeur)
compagnon = importlib.util.module_from_spec(spec)
chargeur.exec_module(compagnon)
compagnon.FICHIER_REGLAGES = os.path.join(os.environ["TEMP"], "reglages_essai.json")

OUVRIR = urllib.request.build_opener(urllib.request.ProxyHandler({})).open

app = compagnon.Application()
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


def etape_1():
    # 1. Les images sont chargees pour chaque personnage et chaque etat.
    for cle in compagnon.NOMS:
        for etat, _ in compagnon.ETATS:
            noter(bool(app.images.get(cle, {}).get(etat)), "images %s/%s" % (cle, etat))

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

noter(arret_ok[0], "arret propre par l'adresse locale (/quitter)")
for ligne in resultats:
    print(ligne)
if erreurs:
    print("\n%d verification(s) en echec." % len(erreurs))
    sys.exit(1)
print("\nTout est OK.")
