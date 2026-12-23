"""Appuie sur les boutons de France Student IA a la place de l'utilisateur.

Lance par le compagnon, uniquement quand on clique dans une bulle ou le menu :
    python pilote.py envoyer [fichier...]   (le message arrive par l'entree standard)
    python pilote.py fenetre   (ouvre puis referme la fenetre des pieces jointes : essai)
    python pilote.py essai     (ecrit, verifie, remet le brouillon : n'envoie rien)
    python pilote.py arreter | autoriser | refuser | nouveau | dictee
    python pilote.py chat /chat/...   (ouvre cette discussion)
Affiche "ok", ou la raison de l'echec.
"""
import ctypes
import json
import os
import re
import sys
import time
from ctypes import wintypes

import connecteur
from connecteur import auto

ZONE = "Envoyer un message..."


def bouton(racine, noms=None, motif=None, attente=1.0):
    def convient(controle, _):
        nom = (controle.Name or "").strip()
        return bool(motif.match(nom)) if motif else nom in noms

    trouve = racine.ButtonControl(searchDepth=40, Compare=convient)
    return trouve if trouve.Exists(attente, 0.1) else None


def appuyer(controle, absent):
    if controle is None:
        return absent
    controle.GetInvokePattern().Invoke()
    return "ok"


def insister(essai, fois=4):
    """La page peut changer pendant qu'on la lit : on recommence un peu plus tard."""
    for reste in range(fois - 1, -1, -1):
        try:
            return essai()
        except Exception:
            if not reste:
                raise
            time.sleep(0.4)


def fenetre_fichiers(proprietaire, attente):
    """La fenetre « Ouvrir » de Windows appartenant a l'application."""
    u = ctypes.WinDLL("user32")
    u.GetWindow.restype = u.GetAncestor.restype = wintypes.HWND
    u.GetWindow.argtypes = u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    fin = time.monotonic() + attente
    while time.monotonic() < fin:
        trouve = []

        def voir(hwnd, _):
            if connecteur.classe_fenetre(hwnd) == "#32770" and u.IsWindowVisible(wintypes.HWND(hwnd)):
                maitre = u.GetWindow(hwnd, 4)
                if maitre and u.GetAncestor(maitre, 2) == proprietaire:
                    trouve.append(hwnd)
            return True

        u.EnumWindows(connecteur.PROC_ENUMWINDOWS(voir), 0)
        if trouve:
            return trouve[0]
        time.sleep(0.1)
    return None


def joindre(racine, fichiers):
    """Ajoute des fichiers au message, par la fenetre « Ouvrir » de l'application. Sans fichier : la referme."""
    for chemin in fichiers:
        if not os.path.isfile(chemin):
            return "Fichier introuvable : " + os.path.basename(chemin)
    hwnd = connecteur.trouver_hwnd()
    avant = len(connecteur.lire_noms(hwnd))
    choisir = insister(lambda: bouton(racine, motif=re.compile("Choisir des fichiers")))
    if choisir is None:
        return "Je ne trouve pas le bouton des pièces jointes."
    choisir.GetInvokePattern().Invoke()
    boite = fenetre_fichiers(hwnd, 6)
    if not boite:
        return "La fenêtre des pièces jointes ne s'est pas ouverte."
    u = ctypes.WinDLL("user32")
    u.FindWindowExW.restype = wintypes.HWND
    u.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p]
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    saisie = None
    for _ in range(30):
        saisie = boite
        for classe in ("ComboBoxEx32", "ComboBox", "Edit"):
            saisie = saisie and u.FindWindowExW(saisie, None, classe, None)
        if saisie:
            break
        time.sleep(0.1)
    if not saisie or not fichiers:
        u.PostMessageW(boite, 0x0111, 2, 0)  # Annuler
        return "ok" if saisie else "Je ne reconnais pas la fenêtre des pièces jointes."
    texte = ctypes.create_unicode_buffer(" ".join('"%s"' % os.path.abspath(chemin) for chemin in fichiers))
    u.SendMessageW(saisie, 0x000C, 0, ctypes.cast(texte, ctypes.c_void_p))
    u.PostMessageW(boite, 0x0111, 1, 0)  # Ouvrir
    for _ in range(50):
        time.sleep(0.1)
        if not u.IsWindow(wintypes.HWND(boite)):
            break
    else:
        u.PostMessageW(boite, 0x0111, 2, 0)
        return "Windows n'a pas accepté ces fichiers."
    for _ in range(30):
        if len(connecteur.lire_noms(hwnd)) > avant:
            return "ok"
        time.sleep(0.2)
    return "La pièce jointe n'apparaît pas dans France Student IA : rien n'a été envoyé."


def envoyer(racine, texte, pour_de_vrai=True, fichiers=()):
    def zone():
        trouvee = racine.EditControl(searchDepth=40, Name=ZONE)
        return trouvee.GetValuePattern() if trouvee.Exists(1.5, 0.1) else None

    def ecrire(contenu):
        insister(lambda: zone().SetValue(contenu))

    if insister(zone) is None:
        return "Je ne trouve pas la zone de message. Ouvre une discussion."
    if insister(lambda: bouton(racine, motif=connecteur.MOTIF_ARRET, attente=0.2)):
        return "Une réponse est déjà en cours."
    brouillon = insister(lambda: zone().Value)
    if fichiers:
        resultat = joindre(racine, fichiers)
        if resultat != "ok":
            return resultat
    ecrire(texte)
    pret = False
    for _ in range(60 if fichiers else 1):  # un gros fichier met du temps a partir
        envoi = insister(lambda: bouton(racine, noms={"Envoyer"}, attente=2.0))
        pret = bool(envoi) and insister(lambda: envoi.IsEnabled)
        if pret:
            break
        time.sleep(0.5)
    if not pret or not pour_de_vrai:
        ecrire(brouillon)
        return "ok" if pret else "Le bouton Envoyer n'est pas disponible."
    try:
        envoi.GetInvokePattern().Invoke()  # une seule fois : jamais de message en double
    except Exception:
        pass
    for _ in range(30):
        time.sleep(0.1)
        if texte and insister(lambda: zone().Value) != texte:
            break
        if not texte and not bouton(racine, noms={"Envoyer"}, attente=0.1):
            break
    else:
        ecrire(brouillon)
        return "Le message n'est pas parti."
    if brouillon:
        ecrire(brouillon)
    return "ok"


def ouvrir_chat(racine, chemin):
    if connecteur.lire_chat(connecteur.trouver_hwnd())[0] == chemin:
        return "ok"
    lien = racine.HyperlinkControl(searchDepth=40, Compare=lambda c, p: c.GetValuePattern().Value.endswith(chemin))
    return appuyer(lien if lien.Exists(1, 0.1) else None, "Cette discussion n'est plus dans la liste.")


def lire_reponse(racine, chemin):
    """Ouvre la discussion dans l'application et rend sa derniere reponse."""
    resultat = insister(lambda: ouvrir_chat(racine, chemin))
    if resultat != "ok":
        return json.dumps({"texte": resultat})
    hwnd = connecteur.trouver_hwnd()
    texte = ""
    for _ in range(20):
        time.sleep(0.3)
        if (connecteur.lire_chat(hwnd) or ("",))[0] == chemin:
            texte = connecteur.dernier_message(connecteur.lire_noms(hwnd), 2500)
            if texte:
                break
    return json.dumps({"texte": texte or "Pas encore de réponse lisible dans cette discussion."})


def executer(action, option):
    hwnd = connecteur.trouver_hwnd()
    if not hwnd:
        return "France Student IA n'est pas ouverte."
    racine = auto.ControlFromHandle(hwnd)
    if action in ("envoyer", "essai"):
        texte = sys.stdin.buffer.read().decode("utf-8").strip()
        fichiers = sys.argv[2:]
        return envoyer(racine, texte, action == "envoyer", fichiers) if texte or fichiers else "Message vide."
    if action == "fenetre":
        return joindre(racine, [])
    if action == "liste":
        return json.dumps(connecteur.liste_chats(hwnd)[:12])
    if action == "lire":
        return lire_reponse(racine, option)
    if action == "chat":
        return insister(lambda: ouvrir_chat(racine, option))
    if action == "arreter":
        return appuyer(bouton(racine, motif=connecteur.MOTIF_ARRET), "Je ne trouve pas le bouton d'arrêt.")
    noms, absent = {
        "autoriser": (connecteur.BOUTONS_OUI, "Je ne trouve pas le bouton pour autoriser."),
        "refuser": (connecteur.BOUTONS_NON, "Je ne trouve pas le bouton pour refuser."),
        "nouveau": ({"Nouvelle discussion"}, "Je ne trouve pas « Nouvelle discussion »."),
        "dictee": ({"Démarrer la dictée"}, "La dictée n'est pas disponible (zone de message déjà remplie ?)."),
    }[action]
    return appuyer(bouton(racine, noms=noms), absent)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(executer(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""))
    except Exception as erreur:
        print("Action impossible (%s)." % type(erreur).__name__)
    connecteur.reveiller()
