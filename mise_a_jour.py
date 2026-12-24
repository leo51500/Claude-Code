"""Recherche et installe les versions stables publiées sur GitHub."""
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

PROPRIETAIRE = "leo51500"
DEPOT = "Compagnon-France-Student-IA-Non-Officiel"
NOM_ARCHIVE = "CompagnonFranceStudentIA.zip"
VERSION = os.path.join(os.path.dirname(os.path.abspath(__file__)), "VERSION")
NOM_SCRIPT_MAJ = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "outils", "mise_a_jour.ps1"
)


def _version_tuple(texte):
    correspondance = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", texte.strip())
    if not correspondance:
        raise ValueError("Version invalide : %s" % texte)
    return tuple(int(partie) for partie in correspondance.groups())


def _demander_json(url):
    requete = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "CompagnonFranceStudentIA",
        },
    )
    with urllib.request.urlopen(requete, timeout=4) as reponse:
        return json.loads(reponse.read().decode("utf-8"))


def _chemin_dans(dossier, chemin):
    racine = os.path.abspath(dossier)
    cible = os.path.abspath(os.path.join(racine, chemin))
    return os.path.commonpath((racine, cible)) == racine


def version_plus_recente():
    """La version publiee si elle est plus recente que celle-ci (ex. "0.2.0"), sinon None."""
    with open(VERSION, "r", encoding="ascii") as fichier:
        locale = _version_tuple(fichier.read())
    release = _demander_json("https://api.github.com/repos/%s/%s/releases/latest" % (PROPRIETAIRE, DEPOT))
    distante = _version_tuple(release["tag_name"])
    return ".".join(map(str, distante)) if distante > locale else None


def verifier_mise_a_jour(racine):
    """Télécharge une release plus récente et la fait appliquer après fermeture."""
    if not os.path.isfile(os.path.join(racine, ".installed")):
        return False

    donnees_locales = os.path.join(
        os.environ.get("LOCALAPPDATA", tempfile.gettempdir()),
        "CompagnonFranceStudentIA",
    )
    os.makedirs(donnees_locales, exist_ok=True)
    journal = os.path.join(donnees_locales, "mises_a_jour.log")
    logging.basicConfig(
        filename=journal,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    temporaire = None
    marqueur_termine = None
    try:
        with open(VERSION, "r", encoding="ascii") as fichier:
            version_locale = _version_tuple(fichier.read())
        release = _demander_json(
            "https://api.github.com/repos/%s/%s/releases/latest"
            % (PROPRIETAIRE, DEPOT)
        )
        version_distante = _version_tuple(release["tag_name"])
        if version_distante <= version_locale:
            return False

        assets = [
            asset
            for asset in release.get("assets", [])
            if asset.get("name") == NOM_ARCHIVE
        ]
        if len(assets) != 1:
            raise ValueError("L'archive de la release est absente ou ambiguë.")

        temporaire = tempfile.mkdtemp(prefix="compagnon-maj-")
        archive = os.path.join(temporaire, NOM_ARCHIVE)
        requete = urllib.request.Request(
            assets[0]["browser_download_url"],
            headers={"User-Agent": "CompagnonFranceStudentIA"},
        )
        with urllib.request.urlopen(requete, timeout=20) as reponse:
            with open(archive, "wb") as fichier:
                fichier.write(reponse.read())

        staging = os.path.join(temporaire, "package")
        os.makedirs(staging)
        with zipfile.ZipFile(archive) as paquet:
            for membre in paquet.infolist():
                if not _chemin_dans(staging, membre.filename):
                    raise ValueError("Chemin non valide dans l'archive : %s" % membre.filename)
            paquet.extractall(staging)

        with open(os.path.join(staging, "VERSION"), "r", encoding="ascii") as fichier:
            if _version_tuple(fichier.read()) != version_distante:
                raise ValueError("La version de l'archive ne correspond pas à la release.")
        if not os.path.isfile(os.path.join(staging, "lanceur.pyw")):
            raise ValueError("Le lanceur est absent de l'archive.")
        if not os.path.isfile(NOM_SCRIPT_MAJ):
            raise FileNotFoundError(NOM_SCRIPT_MAJ)

        marqueur_pret = os.path.join(temporaire, "affichage_pret")
        marqueur_termine = os.path.join(temporaire, "installation_terminee")
        affichage = subprocess.Popen(
            [
                sys.executable,
                os.path.join(staging, "compagnon.pyw"),
                "--installation-maj",
                marqueur_pret,
                marqueur_termine,
            ],
            cwd=staging,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000,
        )
        subprocess.Popen(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-WindowStyle",
                "Hidden",
                "-File",
                NOM_SCRIPT_MAJ,
                "-InstallRoot",
                racine,
                "-StagingRoot",
                staging,
                "-TemporaryRoot",
                temporaire,
                "-StatusPid",
                str(affichage.pid),
                "-ReadyMarker",
                marqueur_pret,
                "-CompleteMarker",
                marqueur_termine,
                "-ParentPid",
                str(os.getpid()),
                "-PythonExe",
                sys.executable,
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000,
        )
        logging.info("Mise à jour vers %s téléchargée; redémarrage demandé.", release["tag_name"])
        return True
    except (
        KeyError,
        OSError,
        ValueError,
        urllib.error.URLError,
        json.JSONDecodeError,
        zipfile.BadZipFile,
    ) as erreur:
        if marqueur_termine and temporaire and os.path.isdir(temporaire):
            try:
                with open(marqueur_termine, "w", encoding="ascii"):
                    pass
            except OSError as erreur_marqueur:
                logging.warning("Fermeture de l'affichage de mise à jour impossible : %s", erreur_marqueur)
        logging.warning("Mise à jour automatique indisponible : %s", erreur)
        return False
