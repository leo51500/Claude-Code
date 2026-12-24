#!/usr/bin/env python3
"""Verifications du connecteur avec des listes de noms fabriquees.

Usage :
    python outils/test_connecteur.py
"""
import os
import sys
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

import connecteur as C  # noqa: E402

erreurs = []


def verifier(condition, message):
    print(("OK    " if condition else "ECHEC ") + message)
    if not condition:
        erreurs.append(message)


FIN = ["Copier", "Sauvegarder", "Noter positivement", "Noter négativement"]
SAISIE = [
    "Choisir des fichiers: Aucun fichier n’a été sélectionné",
    "Activer les notifications de réponse du chat",
    "Activez les notifications quand l'assistant répond.",
    "Activer les notifications", "Masquer", "Envoyer un message...",
    "Options", "Caractères du message", "FR", "Démarrer la dictée",
    "Système", "Réduire", "Agrandir", "Fermer",
]


def composer(modele, extra=()):
    return ["France Student IA", "Fermer le menu latéral"] + FIN + list(extra) + [
        "Modèles: " + modele, "anthropic logo"] + SAISIE


# 1. Au repos avec Claude : aucun texte vivant, pas de travail en cours.
obs = C.analyser(composer("Claude Opus 5.6"))
verifier(obs["modele"] == "Claude Opus 5.6" and obs["fournisseur"] == "claude",
         "modele Claude reconnu")
verifier(not obs["en_cours"] and not obs["reflexion"] and not obs["erreur"],
         "repos Claude : rien en cours")

# 2. Au repos avec GPT : fournisseur openai.
obs = C.analyser(composer("GPT 6 Sol"))
verifier(obs["fournisseur"] == "openai", "modele GPT reconnu comme OpenAI")

verifier(C.fournisseur_de("Mistral Medium 3.5") == C.fournisseur_de("Devstral 2") == "mistral", "modeles Mistral reconnus")
verifier(C.fournisseur_de("Mistral Large 3") == "mistral_large", "Mistral Large reconnu")

# 3. Gemini : pas de personnage.
obs = C.analyser(composer("Gemini 3.1 Pro"))
verifier(obs["fournisseur"] is None, "Gemini ignore")

# 4. Reflexion : indicateur + bouton d'arret.
obs = C.analyser(composer("Claude Opus 5.6", ["Réflexion en cours…", "Arrêter la génération"]))
verifier(obs["en_cours"] and obs["reflexion"] and obs["arret"],
         "reflexion detectee")

# 5. Travail : du texte apparait apres le dernier message, avec bouton d'arret.
obs = C.analyser(composer("GPT 6 Sol", ["Voici la reponse en cours", "Arrêter"]))
verifier(obs["en_cours"] and not obs["reflexion"] and obs["arret"],
         "travail detecte (texte + bouton arret)")

# 6. Travail sans bouton d'arret : le texte vivant suffit.
obs = C.analyser(composer("Claude Opus 5.6", ["Voici la reponse en cours"]))
verifier(obs["en_cours"], "travail detecte par le texte vivant")

# 7. Chat vide (aucun message termine) : seul le bouton d'arret compte.
sans_ancre = ["Modèles: GPT 6 Sol", "Arrêter la génération", "Envoyer un message..."]
obs = C.analyser(sans_ancre)
verifier(obs["en_cours"] and obs["fournisseur"] == "openai",
         "chat vide : travail detecte par le bouton arret")

sans_ancre_repos = ["Modèles: GPT 6 Sol", "Envoyer un message..."]
verifier(not C.analyser(sans_ancre_repos)["en_cours"],
         "chat vide au repos : rien en cours")

# 8. Erreur : nouveau message d'erreur pendant le travail.
anciens = set(composer("Claude Opus 5.6", ["Voici la reponse en cours", "Arrêter"]))
noms_erreur = composer("Claude Opus 5.6",
                       ["Voici la reponse en cours", "Arrêter",
                        "Une erreur est survenue. Réessayez dans un instant."])
obs = C.analyser(noms_erreur, anciens)
verifier(obs["erreur"], "message d'erreur detecte")

# 9. Un texte normal qui ne parle pas d'erreur ne declenche rien.
anciens = set(composer("Claude Opus 5.6", ["Bonjour", "Arrêter"]))
noms_ok = composer("Claude Opus 5.6", ["Bonjour", "Voici la suite", "Arrêter"])
obs = C.analyser(noms_ok, anciens)
verifier(not obs["erreur"], "texte normal : pas d'erreur")

# 9 bis. Cas reels releves dans le journal du test (France Student IA).
# a) Chargement d'une conversation : reperes + bouton Envoyer -> pas de travail.
reels_chargement = composer("Claude Sonnet 5.6", [
    "Repères de la conversation", "Aller au message 1", "Aller au message 16", "Envoyer"])
obs = C.analyser(reels_chargement)
verifier(not obs["en_cours"], "reperes de conversation + Envoyer : pas de travail")

# b) Texte en cours de saisie : seul le bouton Envoyer apparait -> pas de travail.
obs = C.analyser(composer("Claude Sonnet 5.6", ["Envoyer"]))
verifier(not obs["en_cours"], "bouton Envoyer seul (saisie) : pas de travail")

# c) Vraie reflexion observee : « Reflexion en cours... » + bouton « Arrêter ».
reels_reflexion = composer("Claude Sonnet 5.6", [
    "hello", "Éditer", "Afficher les informations de Léo",
    "Afficher les informations du modèle Claude Sonnet 5.6",
    "Réflexion en cours...", "Arrêter"])
obs = C.analyser(reels_reflexion)
verifier(obs["en_cours"] and obs["reflexion"] and obs["arret"],
         "vraie reflexion : detectee")

# d) Vraie analyse observee : « Analyse de la demande » + bouton « Arrêter » -> travail.
reels_travail = composer("Claude Sonnet 5.6", [
    "hello", "Éditer", "Afficher les informations de Léo",
    "Afficher les informations du modèle Claude Sonnet 5.6",
    "Analyse de la demande", "Arrêter"])
obs = C.analyser(reels_travail)
verifier(obs["en_cours"] and obs["arret"], "vraie analyse : en cours")

# e) Fin de reponse : plus rien apres les boutons Copier / Noter -> termine.
obs = C.analyser(composer("Claude Sonnet 5.6"))
verifier(not obs["en_cours"], "fin de reponse : plus en cours")

# f) Cas de la capture : une ancienne reponse contient « Arrêter et dicter : … » (simple texte).
page = [C.nommer(n, 50000) for n in composer("Claude Opus 5.6")]
page.insert(2, C.nommer("Arrêter et dicter : les boutons existent", 50007))
page.insert(-10, C.nommer("Afficher les sections", 50000))
obs = C.analyser(page)
verifier(not obs["en_cours"], "texte « Arrêter… » et « Afficher les sections » : pas de travail")
page.insert(-10, C.nommer("Arrêter", 50000))
verifier(C.analyser(page)["arret"], "vrai bouton Arrêter : toujours detecte")
verifier(C.action_de(["Exécution de read_file", '{"path": "a"}']) == ("Lit un fichier", False), "action en clair")
verifier(C.action_de(["Commande : dir"]) == ("Commande : dir", True), "commande notee")

verifier(C.fichiers_en_cours(["Exécution de edit_file", '{"path": "outils/a.py", "old']) == ["a.py"], "fichier modifie repere")
verifier(C.quota_de(["Vos limites d'utilisation", "Budget chat quotidien (24 h)", "Réinitialisation dans 21 heures 56 minutes", "65 % utilisé"]) == (65, 1316), "quota lu sur la page Usage")
verifier(C.quota_de(["Budget chat quotidien (24 h)", "65 % utilisé"]) is None, "quota cité dans une discussion : ignoré")
verifier(C.fichiers_en_cours(["Exécution de read_file", '{"path": "a.py"}']) == [], "fichier seulement lu : pas compte")

# 10. Fonctions Windows de detection (tres legeres).
verifier(C.fenetre_valide(0) is False, "fenetre 0 invalide")
verifier(C.est_au_premier_plan(0) is False, "fenetre 0 pas au premier plan")
verifier(isinstance(C.activite_recente(), bool), "activite_recente repond")
debut = time.monotonic()
hwnd = C.trouver_hwnd()
duree = (time.monotonic() - debut) * 1000.0
print("      trouver_hwnd() = %r en %.1f ms" % (hwnd, duree))
verifier(hwnd is None or isinstance(hwnd, int), "trouver_hwnd repond sans erreur")
verifier(duree < 50.0, "trouver_hwnd tres rapide (%.2f ms)" % duree)

# 11. Scenario complet du connecteur, avec une fausse fenetre.
sequence = {"noms": []}
C.lire_noms = lambda hwnd: list(sequence["noms"])
C.DELAI_TEXTE_STABLE = 0.2  # accelere le test


class FauxConnecteur(C.Connecteur):
    def __init__(self):
        super().__init__()
        self.envoyes = []
        self.dire = lambda texte: None

    def envoyer(self, perso, etat):
        self.envoyes.append((perso, etat))
        return True


cx = FauxConnecteur()

# Application fermee ou rangee au depart : rien n'est envoye.
cx.gerer_absence()
verifier(cx.envoyes == [], "app fermee : aucun message")

# Application ouverte avec Claude au repos.
sequence["noms"] = composer("Claude Opus 5.6")
cx.tick(123)
verifier(cx.envoyes == [("openai", "cache"), ("mistral", "cache"), ("mistral_large", "cache"), ("claude", "attente")],
         "repos Claude : OpenAI cache, Claude en attente")

# Claude se met a reflechir.
cx.envoyes.clear()
sequence["noms"] = composer("Claude Opus 5.6", ["Réflexion en cours…", "Arrêter la génération"])
cx.tick(123)
verifier(cx.envoyes == [("claude", "reflexion")],
         "reflexion de Claude envoyee")

# La reponse s'ecrit (plus d'indicateur de reflexion apres 0,6 s).
cx.envoyes.clear()
time.sleep(0.7)
sequence["noms"] = composer("Claude Opus 5.6", ["Voici la reponse", "Arrêter la génération"])
cx.tick(123)
verifier(cx.envoyes == [("claude", "travail")], "travail de Claude envoye")

# La reponse est finie.
cx.envoyes.clear()
sequence["noms"] = composer("Claude Opus 5.6")
cx.tick(123)
verifier(cx.envoyes == [], "courte pause entre deux etapes : pas encore termine")
time.sleep(0.3)
cx.tick(123)
verifier(cx.envoyes == [("claude", "termine")], "fin de reponse : termine envoye")
cx.envoyes.clear()
sequence["noms"] = composer("Claude Opus 5.6", ["Commande : python essai.py"])
for _ in range(3):
    cx.tick(123)
verifier(cx.envoyes == [] and cx.actif is None, "commande interrompue restee affichee : rien ne se relance")
C.lire_statut = lambda hwnd: ["Commande : python essai.py"]
cx.tick(123)
verifier(cx.actif == "claude", "commande vraiment en cours : detectee")
bulles = []
cx.annoncer = lambda niveau, *a: bulles.append((cx.chat[0], niveau))
C.lire_chat = lambda hwnd: ("/chat/nouveau", "Titre")
cx.tick(123)
verifier(bulles[0] == ("", "retire") and cx.actif == "claude", "nouvelle discussion : pas de bulle orpheline")
C.lire_chat = lambda hwnd: ("/chat/autre", "Autre")
C.lire_statut = lambda hwnd: []
sequence["noms"] = composer("Claude Opus 5.6")
cx.tick(123)
verifier(("/chat/nouveau", "retire") in bulles and ("/chat/nouveau", "review") not in bulles, "changement de discussion : pas de faux termine")
del cx.annoncer
C.lire_chat = lambda hwnd: None
cx.envoyes.clear()
cx.tick(123)
verifier(cx.envoyes == [], "au repos ensuite : aucun message en double")

# L'utilisateur passe a GPT au repos.
sequence["noms"] = composer("GPT 6 Sol")
cx.tick(123)
verifier(cx.envoyes == [("claude", "cache"), ("openai", "attente")],
         "changement de modele : OpenAI affiche, Claude cache")

# GPT travaille puis renvoie une erreur.
cx.envoyes.clear()
sequence["noms"] = composer("GPT 6 Sol", ["Réflexion en cours…", "Arrêter la génération"])
cx.tick(123)
verifier(cx.envoyes == [("openai", "reflexion")],
         "reflexion d'OpenAI envoyee")
cx.envoyes.clear()
time.sleep(0.7)
sequence["noms"] = composer("GPT 6 Sol", ["Voici la reponse en cours", "Arrêter la génération"])
cx.tick(123)
verifier(cx.envoyes == [("openai", "travail")], "travail d'OpenAI envoye")
cx.envoyes.clear()
sequence["noms"] = composer("GPT 6 Sol", ["Une erreur est survenue. Réessayez dans un instant."])
cx.tick(123)  # l'erreur s'affiche : le texte est encore considere comme en cours
cx.envoyes.clear()
time.sleep(0.3)
cx.tick(123)  # le texte ne change plus : la generation est finie -> erreur
verifier(cx.envoyes == [("openai", "erreur")], "erreur d'OpenAI envoyee")

# L'application est rangee / fermee : le personnage est cache.
cx.envoyes.clear()
cx.gerer_absence()
verifier(cx.envoyes == [("openai", "cache")], "app fermee : personnage cache")

# Une lecture vide (fenetre en chargement) ne change rien.
cx.envoyes.clear()
sequence["noms"] = []
cx.tick(123)
verifier(cx.envoyes == [] and cx.actif is None, "lecture vide : aucun changement")

if erreurs:
    print("\n%d verification(s) en echec." % len(erreurs))
    sys.exit(1)
print("\nTout est OK.")
