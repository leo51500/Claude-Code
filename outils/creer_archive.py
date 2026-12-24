"""Construit l'archive source distribuée avec chaque release GitHub."""
import argparse
import os
import zipfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FICHIERS = (
    "README.md",
    "VERSION",
    "LISEZMOI.md",
    "CHANGELOG.md",
    "installer.ps1",
    "lancer.bat",
    "lancer_connecteur.bat",
    "lancer_test.bat",
    "arreter.bat",
    "desactiver_demarrage_auto.bat",
    "abri.py",
    "bulles.py",
    "capture.py",
    "clawd_vol.py",
    "compagnon.pyw",
    "connecteur.exe",
    "connecteur.py",
    "lanceur.pyw",
    "menu.py",
    "mise_a_jour.py",
    "pilote.py",
    "quota_web.py",
    "voix.ps1",
    "voix.py",
    "outils/animations_mistral.py",
    "outils/arreter.py",
    "outils/autotest.py",
    "outils/demarrage_auto.py",
    "outils/generer_images.py",
    "outils/mise_a_jour.ps1",
    "outils/mistral_petit_chat.data",
    "outils/mistral_LICENSE.txt",
    "outils/test_connecteur.py",
)


def creer_archive(sortie):
    chemins = [os.path.join(RACINE, nom) for nom in FICHIERS]
    chemins.extend(
        os.path.join(dossier, nom)
        for dossier, _, noms in os.walk(os.path.join(RACINE, "images"))
        for nom in noms
        if nom.lower().endswith((".png", ".json"))
    )
    absents = [chemin for chemin in chemins if not os.path.isfile(chemin)]
    if absents:
        raise FileNotFoundError("Fichiers requis absents : %s" % ", ".join(absents))

    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as archive:
        for chemin in chemins:
            nom_archive = os.path.relpath(chemin, RACINE).replace(os.sep, "/")
            archive.write(chemin, nom_archive)


if __name__ == "__main__":
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--output", required=True, help="Chemin de l'archive .zip à créer")
    arguments = analyseur.parse_args()
    creer_archive(os.path.abspath(arguments.output))
