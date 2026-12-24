#!/usr/bin/env python3
"""Lance le compagnon et le connecteur ensemble, sans aucune fenetre.

Le personnage reste cache tant que France Student IA n'est pas ouverte.
Quand le compagnon s'arrete (arreter.bat), le connecteur s'arrete aussi.
La surveillance est faite par connecteur.exe (en Rust, tres leger) ; s'il manque
ou ne demarre pas, connecteur.py prend le relais dans ce programme-ci.
"""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
OUVRIR = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
SANS_FENETRE = 0x08000000
DEJA_LANCE = 183


def verifier_mise_a_jour():
    sys.path.insert(0, ICI)
    import mise_a_jour

    os.environ.pop("COMPAGNON_PERSO", None)
    os.environ["COMPAGNON_DONNEES"] = ICI
    return mise_a_jour.verifier_mise_a_jour(ICI)


def lancer(fichier, *options):
    return subprocess.Popen(
        [sys.executable, os.path.join(ICI, fichier)] + list(options),
        cwd=ICI,
        creationflags=SANS_FENETRE,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def fermer_anciens_compagnons():
    """Evite d'avoir deux personnages si un compagnon tourne deja."""
    for port in range(8765, 8785):
        base = "http://127.0.0.1:%d/" % port
        try:
            with OUVRIR(base, timeout=0.4) as reponse:
                donnees = json.loads(reponse.read().decode("utf-8"))
            if isinstance(donnees, dict) and "etats" in donnees:
                OUVRIR(base + "quitter", timeout=2).close()
                time.sleep(1)
        except Exception:
            continue


def lancer_moteur():
    """Lance connecteur.exe, qui lance le compagnon. Faux si ca n'a pas marche."""
    moteur = os.path.join(ICI, "connecteur.exe")
    if not os.path.isfile(moteur):
        return False
    try:
        programme = subprocess.Popen([moteur, "--lancer", sys.executable, os.path.join(ICI, "compagnon.pyw")],
            cwd=ICI, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return programme.wait(4) == 0
    except subprocess.TimeoutExpired:
        return True  # il tourne
    except OSError:
        return False


def montrer_ancien():
    """Deja lance : le raccourci « Compagnon IA » le fait simplement reapparaitre."""
    for port in range(8765, 8785):
        base = "http://127.0.0.1:%d/" % port
        try:
            with OUVRIR(base, timeout=0.4) as reponse:
                donnees = json.loads(reponse.read().decode("utf-8"))
            if isinstance(donnees, dict) and "etats" in donnees:
                OUVRIR(base + "montrer", timeout=2).close()
                return
        except Exception:
            continue


def main():
    # Un seul lanceur a la fois. "verrou" doit rester en vie jusqu'a la fin.
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    verrou = kernel32.CreateMutexW(None, False, "CompagnonFranceStudentIA")
    if not verrou or ctypes.get_last_error() == DEJA_LANCE:
        montrer_ancien()
        return

    if verifier_mise_a_jour():
        return

    fermer_anciens_compagnons()
    if lancer_moteur():
        return
    compagnon = lancer("compagnon.pyw", "--cache")

    def attendre_la_fin():
        compagnon.wait()
        os._exit(0)

    threading.Thread(target=attendre_la_fin, daemon=True).start()
    sys.path.insert(0, ICI)
    import connecteur

    connecteur.Connecteur().demarrer()

if __name__ == "__main__":
    main()
