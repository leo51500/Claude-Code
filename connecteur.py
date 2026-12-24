#!/usr/bin/env python3
"""Connecteur France Student IA -> Compagnon de bureau (lecture legere).

En temps normal, c'est connecteur.exe (dossier moteur, en Rust) qui surveille.
Ce fichier sert a pilote.py, aux essais, et de secours si connecteur.exe manque.

Il lit la fenetre de l'application France Student IA installee sur le PC
(fenetre "FranceStudent IA", programme francestudent-gpt.exe) avec
l'accessibilite de Windows. Aucune extension, aucune modification de
l'application, aucune connexion Internet.

Pour consommer le moins possible :
- application fermee ou rangee dans la barre : Windows suffit pour le savoir
  (quelques appels tres legers, aucune lecture du contenu) ;
- application ouverte : lecture rapprochee pendant une reponse, plus rare au
  repos, y compris quand elle est derriere une autre fenetre.

Ce qu'il envoie au compagnon :
- modele choisi : Claude -> personnage orange, OpenAI/GPT -> personnage bleu (Codex) ;
- "reflexion" au debut, puis "travail" pendant la reponse ;
- "termine" a la fin (ou "erreur" si un message d'erreur apparait) ;
- "attente" au repos ; "cache" quand l'application n'est pas ouverte.

Usage :
    python connecteur.py             surveillance (Ctrl+C ou fermer pour arreter)
    python connecteur.py --observer  affiche ce que le connecteur lit
    python connecteur.py --journal   copie aussi tout dans journal_test.txt
    python connecteur.py --une-fois  un seul releve puis quitter
"""
import ctypes
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from ctypes import wintypes

try:
    import uiautomation as auto
except ImportError:
    print("Le module uiautomation manque. Lancez : python -m pip install uiautomation")
    sys.exit(1)

ICI = os.path.dirname(os.path.abspath(__file__))
JOURNAL = os.path.join(ICI, "journal_test.txt")

PORT_DEPART = 8765
NB_PORTS = 20

# Rythme de lecture du contenu de la fenetre (secondes).
INTERVALLE_TRAVAIL = 0.7      # une IA repond : on suit la fin de pres
INTERVALLE_ACTIF = 0.8        # app au premier plan, tu viens de cliquer/taper
INTERVALLE_FOND = 1.5  # app derriere une autre fenetre, tu te sers du PC
INTERVALLE_INACTIF = 3.0      # app au premier plan mais aucune activite
PAS_SURVEILLANCE = 0.5        # petits reveils legers (Win32 seulement)
PAUSE_APP_FERMEE = 2.0        # app fermee ou rangee : simple verification
PAUSE_AVANT_REESSAI = 3.0     # compagnon absent : on reessaie calmement

# Plus de bouton d'arret ni d'etat affiche pendant ce delai (secondes) : la
# reponse est finie. Entre deux etapes, ils disparaissent un court instant.
DELAI_TEXTE_STABLE = 2.0
SANS_CHANGEMENT = 900.0  # secondes : au-dela, on ne pretend plus que ca travaille

NOMS_PERSOS = {"claude": "Claude (orange)", "openai": "Codex (bleu)", "mistral": "Mistral", "mistral_large": "Mistral Large"}

# Noms des controles qui terminent un message de l'assistant dans l'application.
BOUTONS_FIN = {"Copier", "Sauvegarder", "Noter positivement", "Noter négativement"}

# Boutons qui demandent une permission (les deux doivent etre affiches).
BOUTONS_OUI = {"Autoriser", "Toujours autoriser", "Autoriser une fois", "Approuver", "Accepter", "Allow", "Approve"}
BOUTONS_NON = {"Refuser", "Rejeter", "Interdire", "Deny", "Reject"}
LOGOS = re.compile(r"^(anthropic|openai|google|gemini|mistral|meta|deepseek|xai|perplexity|cohere|qwen|alibaba|moonshot[a-z]*|zai|z-ai|minimax) ", re.IGNORECASE)

# Noms toujours presents en bas de la fenetre (zone de saisie, boutons de fenetre).
NOMS_STATIQUES = {
    "Réduire", "Agrandir", "Restaurer", "Fermer", "Système", "FR", "🇫🇷",
    "Masquer", "Options", "Envoyer un message...", "Caractères du message",
    "Démarrer la dictée", "Activer les notifications",
    "Activer les notifications de réponse du chat",
    "Activez les notifications quand l'assistant répond.",
    "Fermer le menu latéral",
    # Zone de saisie et navigation de conversation (vus dans le journal du test reel).
    "Envoyer", "Éditer", "Repères de la conversation",
    "Modifier le message", "Régénérer",
}
DEBUTS_STATIQUES = (
    "Choisir des fichiers", "Modèles:", "Modèle:", "Models:", "Model:",
    "Aller au message", "Afficher les informations", "Afficher les sections", "Masquer les sections",
)

MOTIF_MODELE = re.compile(r"^(?:Mod[èe]les?|Models?)\s*:\s*(.+)$")
MOTIF_MODELE_INFO = re.compile(r"^Afficher les informations du mod[èe]le\s+(.+)$")
MOTIF_ARRET = re.compile(r"^(arr[êe]ter|arreter|stop|interrompre)\b(?!.*(dict[ée]e|lecture|enregistrement|partage))", re.IGNORECASE)
MOTIF_REFLEXION = re.compile(
    r"(r[ée]flexion|reflexion|r[ée]fl[ée]chit|reflechit|thinking|raisonnement)",
    re.IGNORECASE,
)
MOTIF_ERREUR = re.compile(
    r"^erreur|^une erreur|^error|^[ée]chec|^echec|^failed|"
    r"erreur (lors|lors de|est survenue|interne|serveur|r[ée]seau|inattendue)|"
    r"rencontre une erreur|pas acc[èe]s|limite de d[ée]bit|trop de requ[êe]tes|"
    r"r[ée]essay|indisponible|surcharg|satur[ée]|quota|d[ée]lai d[ée]pass[ée]|"
    r"timeout|connexion (perdue|interrompue|[ée]chou[ée]e)|service indisponible",
    re.IGNORECASE,
)

# On ignore le proxy systeme : le compagnon est sur 127.0.0.1.
OUVRIR = urllib.request.build_opener(urllib.request.ProxyHandler({})).open

# ---------------------------------------------------------------------------
# Windows : savoir si l'application est ouverte, au premier plan, active
# ---------------------------------------------------------------------------

CLASSE_FENETRE = "Tauri Window"
GA_ROOT = 2

user32 = ctypes.windll.user32
user32.FindWindowW.restype = wintypes.HWND
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.IsWindow.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetAncestor.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
kernel32 = ctypes.windll.kernel32
kernel32.GetTickCount.restype = wintypes.DWORD
PROC_ENUMWINDOWS = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.restype = wintypes.BOOL
user32.EnumWindows.argtypes = [PROC_ENUMWINDOWS, wintypes.LPARAM]


class _DERNIER_INPUT(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def titre_fenetre(hwnd):
    longueur = user32.GetWindowTextLengthW(hwnd)
    if longueur <= 0:
        return ""
    tampon = ctypes.create_unicode_buffer(longueur + 1)
    user32.GetWindowTextW(hwnd, tampon, longueur + 1)
    return tampon.value


def classe_fenetre(hwnd):
    tampon = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, tampon, 256)
    return tampon.value


def fenetre_valide(hwnd):
    """Vrai si la fenetre existe encore et qu'elle est visible (pas rangee)."""
    try:
        return bool(hwnd) and bool(user32.IsWindow(hwnd)) and bool(user32.IsWindowVisible(hwnd))
    except Exception:
        return False


def trouver_hwnd():
    """Cherche la fenetre visible de l'application France Student IA.

    C'est un simple parcours de la liste des fenetres Windows : tres leger,
    aucune lecture du contenu de l'application.
    """
    trouve = {"hwnd": None}

    def rappel(hwnd, lparam):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            if classe_fenetre(hwnd) != CLASSE_FENETRE:
                return True
            if "francestudent" in titre_fenetre(hwnd).lower().replace(" ", ""):
                trouve["hwnd"] = hwnd
                return False
        except Exception:
            return True
        return True

    user32.EnumWindows(PROC_ENUMWINDOWS(rappel), 0)
    return trouve["hwnd"]


def est_au_premier_plan(hwnd):
    try:
        premier = user32.GetForegroundWindow()
        if not premier:
            return False
        if premier == hwnd:
            return True
        return user32.GetAncestor(premier, GA_ROOT) == hwnd
    except Exception:
        return False


def activite_recente(secondes=2.0):
    """Vrai si la souris ou le clavier a servi recemment."""
    try:
        info = _DERNIER_INPUT()
        info.cbSize = ctypes.sizeof(info)
        if not user32.GetLastInputInfo(ctypes.byref(info)):
            return True
        ecoule = (kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF
        return ecoule < secondes * 1000
    except Exception:
        return True


# ---------------------------------------------------------------------------
# Analyse (fonctions pures, testables sans l'application)
# ---------------------------------------------------------------------------

def fournisseur_de(modele):
    m = (modele or "").lower()
    if not m:
        return None
    if "claude" in m or "anthropic" in m or "fable" in m:
        return "claude"
    if "gpt" in m or "openai" in m or "chatgpt" in m or re.match(r"^o\d", m):
        return "openai"
    if "mistral large" in m or "mistral-large" in m:
        return "mistral_large"
    if re.search("mistral|codestral|devstral|pixtral|voxtral|mixtral|magistral", m):
        return "mistral"
    return None


OUTILS = {"run_command": "Lance une commande", "read_file": "Lit un fichier", "write_file": "Écrit un fichier", "edit_file": "Modifie un fichier",
    "search_files": "Cherche dans les fichiers", "list_directory": "Regarde un dossier", "web_search": "Cherche sur le web"}


def action_de(statuts):
    """Ce que l'IA fait en ce moment, et vrai si c'est une vraie action (pas de la reflexion)."""
    textes = [texte for texte in statuts if texte and texte[0] not in "{["]
    if not textes:
        return "", False
    outil = re.match(r"Exécution de (\w+)$", textes[-1])
    if outil:
        return OUTILS.get(outil[1], textes[-1]), False  # le detail arrive juste apres
    return textes[-1], bool(re.match(r"(Commande|Lecture|[ÉE]criture|Modification|Cr[ée]ation|Recherche|Liste|Exploration) ?(:|de |du |dans |sur )", textes[-1]))


class Nom(str):
    """Un texte de la page, avec son genre : bouton (50000), texte simple, etc."""
    genre = None


def nommer(texte, genre):
    nom = Nom((texte or "").strip())
    nom.genre = genre
    return nom


def cliquable(nom):
    """Faux pour un simple texte : une phrase qui commence par « Arrêter » n'est pas un bouton."""
    return getattr(nom, "genre", None) in (None, 50000)


def est_statique(nom):
    if nom in NOMS_STATIQUES:
        return True
    if nom.startswith(DEBUTS_STATIQUES):
        return True
    if nom.lower().endswith(" logo"):
        return True
    return False


def analyser(noms, anciens=None):
    """Analyse la liste des noms de controles de la fenetre (ordre de l'ecran).

    Retourne un dictionnaire :
      modele      : nom du modele choisi (ex. "Claude Opus 5.6")
      fournisseur : "claude", "openai" ou None
      en_cours    : True si l'IA est en train de repondre
      reflexion   : True si un indicateur de reflexion est affiche
      arret       : True si un bouton d'arret est present
      erreur      : True si un message d'erreur vient d'apparaitre
      vivants     : textes affiches apres le dernier message termine
    """
    modele = ""
    for nom in noms:
        m = MOTIF_MODELE.match(nom) or MOTIF_MODELE_INFO.match(nom)
        if m:
            modele = m.group(1).strip()
    fournisseur = fournisseur_de(modele)

    arret = any(cliquable(nom) and MOTIF_ARRET.match(nom) for nom in noms)

    ancre = -1
    for i, nom in enumerate(noms):
        if nom in BOUTONS_FIN and cliquable(nom):
            ancre = i
    if ancre >= 0:
        vivants = [nom for nom in noms[ancre + 1:] if not est_statique(nom)]
    else:
        vivants = []

    en_cours = arret or bool(vivants)

    reflexion = any(
        len(nom) < 90 and MOTIF_REFLEXION.search(nom)
        for nom in vivants
    )

    nouveaux = []
    if anciens is not None:
        nouveaux = [nom for nom in noms if nom not in anciens]
    candidats = list(vivants) + nouveaux
    erreur = any(len(nom) < 240 and MOTIF_ERREUR.search(nom) for nom in candidats)

    return {
        "modele": modele,
        "fournisseur": fournisseur,
        "en_cours": en_cours,
        "reflexion": reflexion,
        "arret": arret,
        "erreur": erreur,
        "vivants": vivants,
    }


# ---------------------------------------------------------------------------
# Lecture du contenu de la fenetre (seulement quand c'est utile)
# ---------------------------------------------------------------------------

def lire_noms(hwnd):
    """Noms des controles de la fenetre, dans l'ordre, lus en un seul appel groupe."""
    try:
        uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
        demande = uia.CreateCacheRequest()
        demande.AddProperty(30005)     # le nom
        demande.AddProperty(30003)     # le genre : bouton, texte...
        demande.TreeFilter = uia.RawViewCondition
        demande.AutomationElementMode = 0     # seulement les noms, pas les controles
        trouves = uia.ElementFromHandle(hwnd).FindAllBuildCache(5, uia.RawViewCondition, demande)
        elements = (trouves.GetElement(i) for i in range(trouves.Length))
        return [nom for nom in (nommer(e.CachedName, e.CachedControlType) for e in elements) if nom]
    except Exception:
        return lire_noms_un_par_un(hwnd)


def lire_chat(hwnd):
    """Adresse et titre de la discussion ouverte."""
    try:
        uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
        demande = uia.CreateCacheRequest()
        for propriete in (30003, 30005, 30045):  # genre, nom, valeur
            demande.AddProperty(propriete)
        genres = uia.CreateOrCondition(uia.CreatePropertyCondition(30003, 50030), uia.CreatePropertyCondition(30003, 50005))
        trouves = uia.ElementFromHandle(hwnd).FindAllBuildCache(4, genres, demande)
        elements = [trouves.GetElement(i) for i in range(trouves.Length)]
        adresse = next(e.GetCachedPropertyValue(30045) for e in elements if e.CachedControlType == 50030)
        titre = next((e.CachedName for e in elements if e.CachedControlType == 50005 and e.GetCachedPropertyValue(30045) == adresse), "")
        if "/chat/" not in adresse:
            return "", ""
        return "/chat/" + adresse.split("/chat/")[1].split("?")[0], LOGOS.sub("", titre.strip())
    except Exception:
        return None


def liste_chats(hwnd):
    """Les discussions du menu lateral : (adresse, titre)."""
    uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
    demande = uia.CreateCacheRequest()
    for propriete in (30005, 30045):
        demande.AddProperty(propriete)
    liens = uia.ElementFromHandle(hwnd).FindAllBuildCache(4, uia.CreatePropertyCondition(30003, 50005), demande)
    chats = {}
    for i in range(liens.Length):
        lien = liens.GetElement(i)
        adresse = lien.GetCachedPropertyValue(30045) or ""
        if "/chat/" in adresse:
            chemin = "/chat/" + adresse.split("/chat/")[1].split("?")[0]
            chats.setdefault(chemin, LOGOS.sub("", (lien.CachedName or "").strip()) or "Discussion")
    return list(chats.items())


def fichiers_en_cours(statuts):
    """Les fichiers que l'IA ecrit en ce moment."""
    trouves = []
    if any(re.match(r"Exécution de (write_file|edit_file)$", texte) for texte in statuts):
        trouves = [m[1] for m in (re.search(r'"path"\s*:\s*"([^"]+)"', texte) for texte in statuts) if m]
    for texte in statuts:
        m = re.match(r"(?:[ÉE]criture|Modification|Cr[ée]ation)(?: de| du fichier| dans)?\s*:?\s+(\S+)", texte)
        if m:
            trouves.append(m[1])
    return [chemin.replace("\\", "/").rstrip("…").split("/")[-1] for chemin in trouves]


def lire_statut(hwnd):
    """Textes de la zone d'etat, presente seulement quand une action est en cours."""
    try:
        uia = auto.uiautomation._AutomationClient.instance().IUIAutomation
        demande = uia.CreateCacheRequest()
        demande.AddProperty(30005)
        zones = uia.ElementFromHandle(hwnd).FindAll(4, uia.CreatePropertyCondition(30003, 50017))
        textes = []
        for i in range(zones.Length):
            trouves = zones.GetElement(i).FindAllBuildCache(4, uia.CreatePropertyCondition(30003, 50020), demande)
            textes += [trouves.GetElement(k).CachedName.strip() for k in range(trouves.Length)]
        return textes
    except Exception:
        return []


def quota_de(noms):
    """La page « Usage » affichee : (pourcentage utilise, minutes avant la remise a zero), ou None."""
    if not any(re.match(r"Vos limites d.utilisation$", nom) for nom in noms):
        return None
    debut = next((i for i, nom in enumerate(noms) if nom.startswith("Budget chat quotidien") and len(nom) < 45), None)
    if debut is None:
        return None
    texte = " ".join(noms[debut:debut + 14])
    part = re.search(r"(\d+)(?:[.,]\d+)?\s*%\s*utilis", texte)
    if not part:
        return None
    delai = re.search(r"Réinitialisation dans\s+(?:(\d+)\s*j\w*)?\s*(?:(\d+)\s*h\w*)?\s*(?:et\s*)?(?:(\d+)\s*min)?", texte)
    j, h, m = (int(v or 0) for v in delai.groups()) if delai else (0, 0, 0)
    return int(part[1]), j * 1440 + h * 60 + m


def dernier_message(noms, longueur=300):
    """Debut de la derniere reponse terminee."""
    fins = [i for i, nom in enumerate(noms) if nom in BOUTONS_FIN and cliquable(nom)]
    if not fins:
        return ""
    fin = fins[-1]
    while fin > 0 and noms[fin - 1] in BOUTONS_FIN:
        fin -= 1
    debut = max([i for i in range(fin) if MOTIF_MODELE_INFO.match(noms[i])] or [fin - 1])
    textes = []
    for nom in noms[debut + 1:fin]:
        if not est_statique(nom) and nom not in textes and not re.match(r"\d+ actions? sur ton ordinateur$", nom):
            textes.append(nom)
    return " ".join(textes)[:longueur]


# Signal envoye par pilote.py : une action vient d'avoir lieu, il faut relire.
kernel32.CreateEventW.restype = wintypes.HANDLE
kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.SetEvent.argtypes = [wintypes.HANDLE]
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
RANGE = kernel32.CreateEventW(None, True, False, "CompagnonFranceStudentRange")  # compagnon range au bord
SIGNAL = kernel32.CreateEventW(None, False, False, "CompagnonFranceStudentRelire")


def reveiller():
    kernel32.SetEvent(SIGNAL)


def lire_noms_un_par_un(hwnd):
    """Methode de secours, plus lente, si la lecture groupee echoue."""
    try:
        racine = auto.ControlFromHandle(hwnd)
    except Exception:
        return []
    if racine is None:
        return []
    noms = []
    pile = [racine]
    noeuds = 0
    while pile and noeuds < 4000:
        controle = pile.pop()
        noeuds += 1
        try:
            nom = nommer(controle.Name, controle.ControlType)
            if nom:
                noms.append(nom)
            enfants = controle.GetChildren()
        except Exception:
            continue
        pile.extend(reversed(enfants))
    return noms


# ---------------------------------------------------------------------------
# Envoi au compagnon
# ---------------------------------------------------------------------------

def trouver_port():
    for port in range(PORT_DEPART, PORT_DEPART + NB_PORTS):
        try:
            with OUVRIR("http://127.0.0.1:%d/" % port, timeout=0.4) as reponse:
                donnees = json.loads(reponse.read().decode("utf-8"))
            if isinstance(donnees, dict) and "etats" in donnees:
                return port
        except Exception:
            continue
    return None


class Connecteur:
    def __init__(self, observer=False, une_fois=False):
        self.observer = observer
        self.une_fois = une_fois
        self.port = None
        self.hwnd = None
        self.au_plan = False
        self.app_absente = False
        self.anciens = None
        self.actif = None           # personnage qui travaille en ce moment
        self.phase = None           # "reflexion" ou "travail"
        self.debut = 0.0
        self.erreur_vue = False
        self.dernier_repos = None   # personnage affiche au repos
        self.dernier_resume = ""
        self.dernier_texte = None
        self.texte_depuis = 0.0
        self.dernier_releve = 0.0
        self.suivre = 0.0    # jusqu'a quand relire meme en arriere-plan
        self.noms = []
        self.chat = ("", "")
        self.quota = None
        self.demande = False
        self.fin_depuis = None  # depuis quand plus rien n'indique une reponse en cours
        self.annonce = ("", "")
        self.annonce_le = 0.0
        self.actions = []    # commandes et fichiers vus pendant cette reponse
        self.fichiers = []   # fichiers modifies pendant cette reponse
        self.a_voir = set()         # discussions finies, pas encore lues
        self.desire = {}            # etat voulu par personnage
        self.envoye = {}            # dernier etat bien recu par le compagnon
        self.prochain_essai = 0.0
        self.journal = JOURNAL if "--journal" in sys.argv else None

    # -------------------------------------------------------------- messages
    def ecrire(self, texte):
        print(texte, flush=True)
        if self.journal is not None:
            try:
                with open(self.journal, "a", encoding="utf-8") as f:
                    f.write(texte + "\n")
            except OSError:
                pass

    def dire(self, texte):
        self.ecrire(time.strftime("[%H:%M:%S] ") + texte)

    def afficher_observation(self, obs):
        resume = "modele=%r fournisseur=%r en_cours=%s reflexion=%s arret=%s erreur=%s vivants=%r" % (
            obs["modele"], obs["fournisseur"], obs["en_cours"], obs["reflexion"],
            obs["arret"], obs["erreur"], obs["vivants"])
        if resume != self.dernier_resume:
            self.ecrire("   " + resume)
            self.dernier_resume = resume

    def envoyer(self, perso, etat):
        if self.port is None:
            self.port = trouver_port()
        if self.port is None:
            return False
        adresse = "http://127.0.0.1:%d/etat?%s" % (
            self.port,
            urllib.parse.urlencode({"personnage": perso, "etat": etat}),
        )
        try:
            with OUVRIR(adresse, timeout=1.5) as reponse:
                reponse.read()
            return True
        except Exception:
            self.port = None
            return False

    def ordonner(self, perso, etat):
        """Donne un ordre au compagnon ; il sera renvoye tant qu'il n'aboutit pas."""
        self.desire[perso] = etat
        self.verifier_envoi()

    def montrer(self, perso, etat):
        """Montre ce personnage et cache celui qui etait la."""
        for autre in NOMS_PERSOS:
            if autre != perso and self.desire.get(autre) != "cache":
                self.ordonner(autre, "cache")
        self.ordonner(perso, etat)

    def ranger(self, hwnd):
        """Compagnon range au bord : on ne suit plus rien, on cherche juste qui montrer."""
        if self.actif is not None:
            self.annoncer("retire")
            self.dernier_repos = self.actif
            self.oublier()
            self.ordonner(self.dernier_repos, "attente")
        self.anciens = None
        if self.dernier_repos is None:
            perso = analyser(lire_noms(hwnd))["fournisseur"]
            if perso:
                self.montrer(perso, "attente")
                self.dernier_repos = perso

    def annoncer(self, niveau, texte="", complet=""):
        """Met a jour la bulle du compagnon (sans insister s'il est absent)."""
        if self.port is None:
            return
        donnees = {"bulle": {"id": self.chat[0], "titre": self.chat[1], "niveau": niveau, "texte": texte, "complet": complet, "actions": self.actions[-4:], "fichiers": self.fichiers, "ecoule": int(time.monotonic() - self.debut)}}
        if niveau in ("running", "waiting"):
            donnees["bulle"]["duree"] = 45  # sans nouvelles, la bulle disparait toute seule
        self.annonce = (niveau, texte, complet)
        self.annonce_le = time.monotonic()
        self.poster(donnees)

    def poster(self, donnees):
        requete = urllib.request.Request("http://127.0.0.1:%d/bulle" % self.port, json.dumps(donnees).encode("utf-8"), {"Content-Type": "application/json"})
        try:
            with OUVRIR(requete, timeout=1.5) as reponse:
                reponse.read()
        except Exception:
            pass

    def dormir(self, secondes):
        if kernel32.WaitForSingleObject(SIGNAL, int(secondes * 1000)) == 0:
            self.suivre = time.monotonic() + 20
            self.dernier_releve = 0.0
            return True
        return False

    def verifier_envoi(self):
        """Renvoie les ordres en attente (compagnon pas encore lance, par exemple)."""
        for perso, etat in list(self.desire.items()):
            if self.envoye.get(perso) == etat:
                continue
            maintenant = time.monotonic()
            if maintenant < self.prochain_essai:
                return
            if self.envoyer(perso, etat):
                self.envoye[perso] = etat
            else:
                self.prochain_essai = maintenant + PAUSE_AVANT_REESSAI
                return

    # --------------------------------------------------------- fenetre / app
    def hwnd_courant(self):
        """Renvoie la fenetre visible de l'app, ou None si elle est fermee/rangee."""
        if self.hwnd and fenetre_valide(self.hwnd):
            return self.hwnd
        self.hwnd = trouver_hwnd()
        return self.hwnd

    def gerer_absence(self):
        """L'application n'est pas ouverte (ou rangee) : on cache tout."""
        if self.actif is not None:
            self.annoncer("retire")
            self.ordonner(self.actif, "cache")
            self.actif = None
            self.phase = None
            self.erreur_vue = False
            self.dernier_texte = None
        if self.dernier_repos is not None:
            self.ordonner(self.dernier_repos, "cache")
            self.dernier_repos = None
        self.hwnd = None
        self.au_plan = False
        if not self.app_absente:
            self.dire("Application France Student IA non ouverte : j'attends qu'elle s'ouvre.")
            self.app_absente = True

    # --------------------------------------------------------------- logique
    def conclure(self, obs):
        """La generation vient de finir : termine ou erreur."""
        if obs["vivants"] and (obs["erreur"] or self.erreur_vue):
            self.ordonner(self.actif, "erreur")
            self.dire("%s : erreur" % NOMS_PERSOS[self.actif])
            self.annoncer("failed", next((nom for nom in reversed(self.noms) if len(nom) < 240 and MOTIF_ERREUR.search(nom)), ""))
        else:
            self.ordonner(self.actif, "termine")
            self.dire("%s : termine" % NOMS_PERSOS[self.actif])
            self.annoncer("review", dernier_message(self.noms), dernier_message(self.noms, 2500))
        self.a_voir.add(self.chat[0])
        self.demande = False
        self.dernier_repos = self.actif
        self.actif = None
        self.phase = None
        self.erreur_vue = False
        self.dernier_texte = self.fin_depuis = None

    def oublier(self):
        """On ne peut plus suivre cette reponse : ni terminee, ni en erreur."""
        self.actif = self.phase = self.dernier_texte = self.fin_depuis = None
        self.erreur_vue = self.demande = False

    def tick(self, hwnd):
        """Lit la fenetre une fois et met a jour le compagnon."""
        noms = lire_noms(hwnd)
        if not noms:
            # Fenetre en cours de chargement ou lecture ratee : on ne change rien.
            return
        obs = analyser(noms, self.anciens)
        self.anciens = set(noms)
        self.noms = noms
        quota = quota_de(noms)
        if quota and quota != self.quota and self.port:
            self.quota = quota
            self.poster({"quota": {"utilise": quota[0], "minutes": quota[1]}})
        if self.observer:
            self.afficher_observation(obs)

        maintenant = time.monotonic()
        fournisseur = obs["fournisseur"]

        if self.actif is not None:
            chat = lire_chat(hwnd)
            if chat and chat[0] != self.chat[0]:
                self.annoncer("retire")
                if self.chat[0]:
                    self.oublier()  # l'utilisateur regarde une autre discussion
            if chat:
                self.chat = chat

        boutons = {nom for nom in noms if cliquable(nom)}
        demande = not BOUTONS_OUI.isdisjoint(boutons) and not BOUTONS_NON.isdisjoint(boutons)
        statuts = [texte for texte in lire_statut(hwnd) if texte in set(obs["vivants"])]
        en_cours = obs["arret"] or demande or bool(statuts)
        action, vraie = action_de(statuts)
        if en_cours and self.actif is not None and maintenant - self.texte_depuis > SANS_CHANGEMENT and self.dernier_texte is not None:
            en_cours = False
        if en_cours:
            self.fin_depuis = None
            if self.actif is None:
                if fournisseur is None:
                    # Modele sans personnage (Gemini, Mistral...) : on ne montre personne.
                    if self.dernier_repos is not None:
                        self.ordonner(self.dernier_repos, "cache")
                        self.dernier_repos = None
                    return
                self.actif = fournisseur
                self.phase = "reflexion"
                self.debut = maintenant
                self.actions = []
                self.fichiers = []
                self.erreur_vue = bool(obs["erreur"])
                self.montrer(fournisseur, "reflexion")
                self.dernier_repos = None
                self.dernier_texte = None
                self.dire("%s travaille : reflexion (%s)" % (NOMS_PERSOS[fournisseur], obs["modele"]))
                self.chat = lire_chat(hwnd) or ("", "")
                self.annoncer("running")
            else:
                if obs["erreur"]:
                    self.erreur_vue = True
                if demande != self.demande:
                    self.demande = demande
                    self.phase = "travail"
                    self.ordonner(self.actif, "besoin" if demande else "travail")
                    if demande:
                        self.annoncer("waiting", " ".join(obs["vivants"])[-200:], "\n".join(n for n in obs["vivants"] if n not in BOUTONS_OUI | BOUTONS_NON and not MOTIF_ARRET.match(n))[-1500:])
                if self.phase == "reflexion":
                    if (not obs["reflexion"] and maintenant - self.debut > 0.6) or maintenant - self.debut > 2.0:
                        self.phase = "travail"
                        self.ordonner(self.actif, "travail")
                        self.dire("%s : au travail" % NOMS_PERSOS[self.actif])
                self.fichiers += [nom for nom in fichiers_en_cours(statuts) if nom not in self.fichiers]
                if vraie and action not in self.actions[-1:]:
                    self.actions.append(action)
                texte = tuple(obs["vivants"])
                if texte != self.dernier_texte:
                    self.dernier_texte = texte
                    self.texte_depuis = maintenant
                    if not demande:
                        self.annoncer("running", (action or next((nom for nom in reversed(texte) if len(nom) > 3 and not MOTIF_ARRET.match(nom)), ""))[:200])
                elif maintenant - self.annonce_le > 15:
                    self.annoncer(*self.annonce)  # toujours en cours : la bulle reste
        else:
            if self.actif is not None:
                if self.fin_depuis is None:
                    self.fin_depuis = maintenant
                if obs["erreur"]:
                    self.erreur_vue = True
                if maintenant - self.fin_depuis >= DELAI_TEXTE_STABLE:
                    self.conclure(obs)
                return

            if self.a_voir and self.au_plan:
                self.chat = lire_chat(hwnd) or self.chat
                if self.chat[0] in self.a_voir:
                    self.a_voir.discard(self.chat[0])
                    self.annoncer("vu")
            cible = fournisseur
            if cible is None:
                if self.dernier_repos is not None:
                    self.ordonner(self.dernier_repos, "cache")
                    self.dernier_repos = None
                return
            if self.dernier_repos != cible:
                self.montrer(cible, "attente")
                self.dernier_repos = cible
                self.dire("%s en attente (%s)" % (NOMS_PERSOS[cible], obs["modele"] or "?"))

    # ---------------------------------------------------------------- boucle
    def demarrer(self):
        auto.SetGlobalSearchTimeout(0.5)
        if self.journal is not None:
            try:
                with open(self.journal, "w", encoding="utf-8") as f:
                    f.write("")
            except OSError:
                self.journal = None
        self.dire("Connecteur France Student IA demarre (lecture legere).")
        if not self.une_fois:
            self.dire("Laissez cette fenetre ouverte. Ctrl+C ou fermer la fenetre pour arreter.")
        prochain_releve = 0.0
        self.suivre = time.monotonic() + 10  # au depart, on lit meme si l'app est derriere
        while True:
            try:
                self.verifier_envoi()
                maintenant = time.monotonic()
                hwnd = self.hwnd_courant()
                if hwnd is None:
                    self.gerer_absence()
                    if self.une_fois:
                        return
                    time.sleep(PAUSE_APP_FERMEE)
                    continue

                if self.app_absente:
                    self.dire("Application France Student IA detectee.")
                    self.app_absente = False
                    prochain_releve = 0.0
                    self.suivre = time.monotonic() + 10

                if not self.une_fois and kernel32.WaitForSingleObject(RANGE, 0) == 0:
                    self.ranger(hwnd)
                    prochain_releve = 0.0
                    self.dormir(2 if self.dernier_repos else 10)
                    continue

                au_plan = est_au_premier_plan(hwnd)
                if au_plan != self.au_plan:
                    self.au_plan = au_plan
                    prochain_releve = 0.0  # on vient de revenir dans l'app : lecture immediate

                if self.actif is not None:
                    intervalle = INTERVALLE_TRAVAIL
                elif activite_recente() or maintenant < self.suivre:
                    # Lu aussi en arriere-plan : une reponse lancee puis quittee est suivie.
                    intervalle = INTERVALLE_ACTIF if au_plan or maintenant < self.suivre else INTERVALLE_FOND
                    prochain_releve = min(prochain_releve, self.dernier_releve + intervalle)
                else:
                    intervalle = INTERVALLE_INACTIF

                if self.une_fois:
                    self.tick(hwnd)
                    return

                if maintenant >= prochain_releve:
                    self.tick(hwnd)
                    self.dernier_releve = time.monotonic()
                    rythme = INTERVALLE_TRAVAIL if self.actif is not None else intervalle
                    prochain_releve = self.dernier_releve + rythme

                reste = min(max(prochain_releve - time.monotonic(), 0.02), PAS_SURVEILLANCE)
                if self.dormir(reste):
                    prochain_releve = 0.0
            except KeyboardInterrupt:
                self.dire("Arret du connecteur.")
                return
            except Exception as erreur:
                self.dire("Petit souci de lecture, on continue : %r" % (erreur,))
                if self.une_fois:
                    return
                time.sleep(0.5)


def main():
    observer = "--observer" in sys.argv
    une_fois = "--une-fois" in sys.argv
    connecteur = Connecteur(observer=observer, une_fois=une_fois)
    connecteur.demarrer()


if __name__ == "__main__":
    main()
