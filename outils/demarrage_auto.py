#!/usr/bin/env python3
"""Active ou desactive le demarrage du compagnon avec Windows.

Usage :
    python outils/demarrage_auto.py activer
    python outils/demarrage_auto.py desactiver

Seule la session de l'utilisateur actuel est concernee.
"""
import os
import sys
import winreg

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLE = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOM = "CompagnonFranceStudentIA"


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action not in ("activer", "desactiver"):
        print(__doc__)
        return 1
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE) as cle:
        if action == "activer":
            pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            if not os.path.exists(pythonw):
                print("pythonw.exe introuvable :", pythonw)
                return 1
            commande = '"%s" "%s"' % (pythonw, os.path.join(RACINE, "lanceur.pyw"))
            winreg.SetValueEx(cle, NOM, 0, winreg.REG_SZ, commande)
            print("Demarrage automatique active :", commande)
        else:
            try:
                winreg.DeleteValue(cle, NOM)
            except FileNotFoundError:
                pass
            print("Demarrage automatique desactive.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
