#!/usr/bin/env python3
"""Arrete le compagnon de bureau (il n'a pas de menu : c'est ce fichier qui l'arrete).

Usage :
    python outils/arreter.py
    ou double-clic sur arreter.bat
"""
import json
import urllib.request

OUVRIR = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


def main():
    for port in range(8765, 8785):
        try:
            with OUVRIR("http://127.0.0.1:%d/quitter" % port, timeout=0.4) as reponse:
                donnees = json.loads(reponse.read().decode("utf-8"))
            if donnees.get("ok"):
                print("Compagnon arrete.")
                return 0
        except Exception:
            continue
    print("Le compagnon n'etait pas lance.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
