"""Appuie sur les boutons de France Student IA a la place de l'utilisateur.

Lance par le compagnon, uniquement quand on clique dans une bulle ou le menu :
    python pilote.py envoyer [fichier...]   (le message arrive par l'entree standard)
    python pilote.py fenetre   (ouvre puis referme la fenetre des pieces jointes : essai)
    python pilote.py essai     (ecrit, verifie, remet le brouillon : n'envoie rien)
    python pilote.py arreter | autoriser | refuser | nouveau | dictee
    python pilote.py quota     (lit la page « Usage » et la referme)
    python pilote.py chat /chat/...   (ouvre cette discussion)
Avec --chat=/chat/... en plus : agit dans cette discussion.
Affiche "ok", ou la raison de l'echec.
"""
import ctypes
import json
import os
import re
import sys
import time
from ctypes import wintypes

import abri
import connecteur
from connecteur import auto

ZONE = "Envoyer un message..."
DEPART, ETAPES = time.monotonic(), []


def noter(etape):
    """Duree des etapes du dernier envoi (aucun texte n'est garde), pour savoir ce qui est lent."""
    ETAPES.append("%.2f %s" % (time.monotonic() - DEPART, etape))


def chercher(racine, genre, convient, attente=1.0):
    """Le premier element de ce genre qui convient. Tout est lu d'un coup : bien plus rapide qu'un par un."""
    uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
    demande = uia.CreateCacheRequest()
    for propriete in (30005, 30045):  # nom, valeur
        demande.AddProperty(propriete)
    page, condition = uia.ElementFromHandle(racine.NativeWindowHandle), uia.CreatePropertyCondition(30003, genre)
    fin = time.monotonic() + attente
    while True:
        trouves = page.FindAllBuildCache(4, condition, demande)
        for i in range(trouves.Length):
            element = trouves.GetElement(i)
            if convient((element.CachedName or "").strip(), element):
                return auto.Control.CreateControlFromElement(element)
        if time.monotonic() >= fin:
            return None
        time.sleep(0.05)


def bouton(racine, noms=None, motif=None, attente=1.0):
    return chercher(racine, 50000, lambda nom, _: bool(motif.match(nom)) if motif else nom in noms, attente)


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
            if connecteur.classe_fenetre(hwnd) == "#32770":
                maitre = u.GetWindow(hwnd, 4)
                if maitre and u.GetAncestor(maitre, 2) == proprietaire:
                    trouve.append(hwnd)
            return True

        u.EnumWindows(connecteur.PROC_ENUMWINDOWS(voir), 0)
        if trouve:
            return trouve[0]
        time.sleep(0.01)
    return None


def voiler(hwnd, opacite):
    """Rend la fenetre « Ouvrir » invisible pendant qu'on la remplit, ou la remontre."""
    u = ctypes.WinDLL("user32")
    u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
    u.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.DWORD, wintypes.BYTE, wintypes.DWORD]
    u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x80000)
    u.SetLayeredWindowAttributes(hwnd, 0, opacite, 2)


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
    voiler(boite, 0)
    try:
        resultat = remplir(boite, fichiers)
    finally:
        if connecteur.user32.IsWindow(boite):
            voiler(boite, 255)  # jamais de fenetre invisible oubliee
    if resultat != "ok" or not fichiers:
        return resultat
    fin = time.monotonic() + 8
    while time.monotonic() < fin:
        if len(connecteur.lire_noms(hwnd)) > avant:
            return "ok"
        time.sleep(0.05)
    return "La pièce jointe n'apparaît pas dans France Student IA : rien n'a été envoyé."


def remplir(boite, fichiers):
    """Donne les fichiers a la fenetre « Ouvrir » et la valide. Sans fichier : l'annule."""
    u = ctypes.WinDLL("user32")
    u.FindWindowExW.restype = wintypes.HWND
    u.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p]
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    saisie = None
    for _ in range(150):
        saisie = boite
        for classe in ("ComboBoxEx32", "ComboBox", "Edit"):
            saisie = saisie and u.FindWindowExW(saisie, None, classe, None)
        if saisie and u.IsWindowVisible(wintypes.HWND(boite)):
            break
        time.sleep(0.02)
    if not saisie or not fichiers:
        u.PostMessageW(boite, 0x0111, 2, 0)  # Annuler
        return "ok" if saisie else "Je ne reconnais pas la fenêtre des pièces jointes."
    texte = ctypes.create_unicode_buffer(" ".join('"%s"' % os.path.abspath(chemin) for chemin in fichiers))
    u.SendMessageW(saisie, 0x000C, 0, ctypes.cast(texte, ctypes.c_void_p))
    u.PostMessageW(boite, 0x0111, 1, 0)  # Ouvrir
    for _ in range(250):
        time.sleep(0.02)
        if not u.IsWindow(wintypes.HWND(boite)):
            break
    else:
        u.PostMessageW(boite, 0x0111, 2, 0)
        return "Windows n'a pas accepté ces fichiers."
    return "ok"


def envoyer(racine, texte, pour_de_vrai=True, fichiers=()):
    def zone():
        trouvee = chercher(racine, 50004, lambda nom, _: nom == ZONE, 1.5)
        return trouvee.GetValuePattern() if trouvee else None

    def ecrire(contenu):
        insister(lambda: zone().SetValue(contenu))

    if insister(zone) is None:
        return "Je ne trouve pas la zone de message. Ouvre une discussion."
    if insister(lambda: bouton(racine, motif=connecteur.MOTIF_ARRET, attente=0)):
        return "Une réponse est déjà en cours."
    brouillon = insister(lambda: zone().Value)
    noter("application prête")
    if fichiers:
        resultat = joindre(racine, fichiers)
        if resultat != "ok":
            return resultat
        noter("fichiers joints")
    ecrire(texte)
    pret = False
    for _ in range(240 if fichiers else 1):  # un gros fichier met du temps a partir
        envoi = insister(lambda: bouton(racine, noms={"Envoyer"}, attente=2.0))
        pret = bool(envoi) and insister(lambda: envoi.IsEnabled)
        if pret:
            break
        time.sleep(0.12)
    noter("bouton Envoyer prêt")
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
        if not texte and not bouton(racine, noms={"Envoyer"}, attente=0):
            break
    else:
        ecrire(brouillon)
        return "Le message n'est pas parti."
    noter("message parti")
    if brouillon:
        ecrire(brouillon)
    return "ok"


def ouvrir_chat(racine, chemin):
    if connecteur.lire_chat(connecteur.trouver_hwnd())[0] == chemin:
        return "ok"
    lien = chercher(racine, 50005, lambda _, e: (e.GetCachedPropertyValue(30045) or "").split("?")[0].endswith(chemin))
    return appuyer(lien, "Cette discussion n'est plus dans la liste.")


def rejoindre(racine, chemin):
    """Ouvre la discussion si besoin, et attend qu'elle soit affichee."""
    hwnd = connecteur.trouver_hwnd()
    if (connecteur.lire_chat(hwnd) or ("",))[0] == chemin:
        return "ok"
    resultat = insister(lambda: ouvrir_chat(racine, chemin))
    if resultat != "ok":
        return resultat
    for _ in range(60):
        time.sleep(0.05)
        if (connecteur.lire_chat(hwnd) or ("",))[0] == chemin:
            time.sleep(0.3)  # la page finit de changer
            return "ok"
    return "La discussion ne s'est pas ouverte."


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


def remettre_devant(fenetre):
    """Rend le premier plan a la fenetre qui l'avait avant la lecture."""
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u.GetForegroundWindow.restype = wintypes.HWND
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.c_void_p]
    u.SetForegroundWindow.argtypes = [wintypes.HWND]
    actuelle = u.GetForegroundWindow()
    if not fenetre or fenetre == actuelle or not connecteur.fenetre_valide(fenetre):
        return
    ici, autre = k.GetCurrentThreadId(), u.GetWindowThreadProcessId(actuelle, None)
    lie = autre and u.AttachThreadInput(ici, autre, 1)
    u.SetForegroundWindow(fenetre)
    if lie:
        u.AttachThreadInput(ici, autre, 0)


def lire_quota(racine, seul=False):
    """Ouvre la page « Usage », lit le quota et referme."""
    uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
    hwnd = racine.NativeWindowHandle

    def dialogue():
        trouves = uia.ElementFromHandle(hwnd).FindAll(4, uia.CreatePropertyCondition(30003, 50032))
        return auto.Control.CreateControlFromElement(trouves.GetElement(0)) if trouves.Length else None

    def attendre(essai, duree=3.0):
        fin = time.monotonic() + duree
        while time.monotonic() < fin:
            resultat = insister(essai)
            if resultat:
                return resultat
            time.sleep(0.05)
        return None

    devant = connecteur.user32.GetForegroundWindow()
    deja = dialogue() is not None  # l'utilisateur est dans ses reglages : on ne les referme pas
    try:
        quota = connecteur.quota_de(connecteur.lire_noms(hwnd))
        if not quota:
            if seul and deja:
                return {"erreur": "Les réglages sont ouverts."}  # on ne change pas la page qu'il regarde
            if not deja:
                lieu = abri.Abri(lambda: hwnd)
                lieu.uia = uia
                barre = lieu.chercher_barre(hwnd, lieu.cadre())
                if barre is None:
                    return {"erreur": "Ouvre le menu latéral de l'application, puis réessaie."}
                auto.Control.CreateControlFromElement(barre).GetExpandCollapsePattern().Expand()
                reglages = attendre(lambda: chercher(racine, 50011, lambda nom, _: nom == "Paramètres", 0))
                if not reglages:
                    return {"erreur": "Je ne trouve pas « Paramètres » dans le menu du compte."}
                reglages.GetInvokePattern().Invoke()
            page = attendre(lambda: dialogue() and chercher(racine, 50000, lambda nom, _: re.match(r"Usage\b", nom), 0))
            if not page:
                return {"erreur": "Je ne trouve pas la page « Usage »."}
            page.GetInvokePattern().Invoke()
            quota = attendre(lambda: connecteur.quota_de(connecteur.lire_noms(hwnd)), 6.0)
        return {"utilise": quota[0], "minutes": quota[1]} if quota else {"erreur": "Le quota n'apparaît pas sur la page « Usage »."}
    finally:
        ouvert = None if deja else dialogue()
        if ouvert:
            fermer = ouvert.ButtonControl(searchDepth=12, Name="Fermer")  # celui des reglages, pas celui de la fenetre
            if fermer.Exists(1, 0.05):
                fermer.GetInvokePattern().Invoke()
                time.sleep(0.25)
        remettre_devant(devant)


def executer(action, option):
    hwnd = connecteur.trouver_hwnd()
    if not hwnd:
        return "France Student IA n'est pas ouverte."
    racine = auto.ControlFromHandle(hwnd)
    for option_chat in [a for a in sys.argv if a.startswith("--chat=")]:  # agir dans cette discussion
        sys.argv.remove(option_chat)
        resultat = rejoindre(racine, option_chat[7:])
        if resultat != "ok":
            return resultat
    if action in ("envoyer", "essai"):
        texte = sys.stdin.buffer.read().decode("utf-8").strip()
        fichiers = sys.argv[2:]
        return envoyer(racine, texte, action == "envoyer", fichiers) if texte or fichiers else "Message vide."
    if action == "fenetre":
        return joindre(racine, [])
    if action == "quota":
        return json.dumps(lire_quota(racine, option == "seul"))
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
    if ETAPES:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dernier_envoi.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(ETAPES))
        except OSError:
            pass
