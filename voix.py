"""Chat vocal : ecoute, envoie dans France Student IA, puis lit la reponse a voix haute.

Le micro n'est ouvert que pendant le chat vocal, et jamais pendant que la voix parle.
"""
import os
import re
import subprocess
import threading
import time

DOSSIER = os.path.dirname(os.path.abspath(__file__))
DELAI_ANNULER = 2.0    # secondes pour annuler avant l'envoi
SANS_NOUVELLES = 60.0  # reponse introuvable : on se remet a ecouter
PHRASES_FIN = {"arrête le chat vocal", "arrêter le chat vocal", "fin du chat vocal"}


class Voix:
    def __init__(self, app):
        self.app = app
        self.programme = None
        self.etat = None     # demarre, ecoute, annulable, attend, parle
        self.micro = self.son = True
        self.phrase = ""
        self.limite = 0.0
        self.options = []

    @property
    def active(self):
        return self.programme is not None

    def demarrer(self):
        if self.active:
            return
        self.micro = self.son = True
        commande = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(DOSSIER, "voix.ps1")]
        try:
            self.programme = subprocess.Popen(commande + self.options, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, creationflags=0x08000000)
        except OSError:
            self.app.bulles.informer("Chat vocal impossible", "Windows n'a pas pu le lancer.", 12)
            return
        threading.Thread(target=self.lire, args=(self.programme,), daemon=True).start()
        self.passer("demarre", "Démarrage…")

    def lire(self, programme):
        for ligne in programme.stdout:
            self.app.file_evenements.put([{"voix": ligne.decode("utf-8", "replace").strip(), "de": programme}])
        self.app.file_evenements.put([{"voix": "arret|", "de": programme}])

    def ordre(self, ligne):
        try:
            self.programme.stdin.write((" ".join(ligne.split()) + "\n").encode("utf-8"))
            self.programme.stdin.flush()
        except (OSError, AttributeError, ValueError):
            pass

    def arreter(self):
        programme, self.programme, self.etat = self.programme, None, None
        if programme:
            programme.kill()
        self.app.bulles.liste.pop("voix", None)

    def passer(self, etat, texte):
        self.etat = etat
        self.montrer(texte)

    def montrer(self, texte):
        self.texte = texte
        if self.etat == "annulable":
            boutons = [("Annuler", "voix_annuler")]
        elif self.etat == "parle":
            boutons = [("Passer", "voix_passer")]
        else:
            boutons = [("Couper le micro" if self.micro else "Rouvrir le micro", "voix_micro")]
        boutons += [("Son" if self.son else "Son coupé", "voix_son"), ("Arrêter", "voix_arreter")]
        self.app.bulles.recevoir({"id": "voix", "niveau": "voix", "titre": "Chat vocal", "texte": texte, "boutons": boutons})

    def ecouter(self):
        if self.micro:
            self.ordre("ecoute")
            self.passer("ecoute", "Je t'écoute…")
        else:
            self.ordre("coupe")
            self.passer("ecoute", "Micro coupé")

    def dire(self, texte):
        texte = re.sub(r"https?://\S+", "un lien", texte).strip()
        if self.son and texte:
            self.ordre("parle|" + texte)
            self.passer("parle", texte)
        else:
            self.ecouter()

    def recevoir(self, ligne, programme):
        """Une ligne envoyee par voix.ps1."""
        if programme is not self.programme or not self.programme:
            return
        genre, _, reste = ligne.partition("|")
        if genre == "pret":
            self.ecouter()
        elif genre == "hypothese" and self.etat == "ecoute" and self.micro:
            self.montrer("« %s… »" % reste)
        elif genre == "entendu" and self.etat == "ecoute" and self.micro:
            confiance, _, texte = reste.partition("|")
            if texte.lower().strip(" .") in PHRASES_FIN:
                self.arreter()
            elif float(confiance) < (0.35 if len(texte.split()) > 2 else 0.6):
                self.montrer("Je n'ai pas bien compris, répète ?")
            else:
                self.ordre("coupe")
                self.phrase = texte
                self.limite = time.monotonic() + DELAI_ANNULER
                self.passer("annulable", "« %s »" % texte)
        elif genre == "fini" and self.etat == "parle":
            self.ecouter()
        elif genre in ("erreur", "arret"):
            self.arreter()
            self.app.bulles.informer("Chat vocal arrêté", reste or "La reconnaissance vocale s'est arrêtée.", 15)

    def nouvelle(self, bulle):
        """Une nouvelle de la discussion : on attend la fin de la reponse."""
        if self.etat != "attend":
            return
        niveau = bulle.get("niveau")
        self.limite = time.monotonic() + SANS_NOUVELLES
        if niveau == "review":
            self.dire(str(bulle.get("complet") or bulle.get("texte") or ""))
        elif niveau == "failed":
            self.dire("Désolé, la réponse a échoué.")
        elif niveau == "waiting":
            self.montrer("L'IA attend ton autorisation.")

    def echec_envoi(self, raison):
        if self.etat == "attend":
            self.ecouter()
            self.montrer("Pas envoyé : " + raison)

    def actualiser(self, maintenant):
        if not self.active:
            return
        if self.app.mascotte() is None:
            self.arreter()  # plus de personnage a l'ecran : jamais de micro ouvert en cachette
        elif self.etat == "annulable" and maintenant > self.limite:
            self.limite = maintenant + SANS_NOUVELLES
            self.passer("attend", "Réponse en cours…")
            self.app.piloter("envoyer", self.phrase)
        elif self.etat == "attend" and maintenant > self.limite:
            self.ecouter()
            self.montrer("Je n'ai pas vu la réponse. Je t'écoute…")

    def action(self, nom):
        if nom == "voix_arreter":
            self.arreter()
        elif nom == "voix_annuler" or nom == "voix_passer":
            self.ordre("coupe")
            self.ecouter()
        elif nom == "voix_micro":
            self.micro = not self.micro
            if self.etat == "ecoute":
                self.ecouter()
            else:
                self.montrer(self.texte)
        elif nom == "voix_son":
            self.son = not self.son
            if self.etat == "parle" and not self.son:
                self.ordre("coupe")
                self.ecouter()
            else:
                self.montrer(self.texte)
