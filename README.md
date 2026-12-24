# Compagnon-France-Student-IA Non officiel

Un petit compagnon Windows qui affiche **Clawd** (Claude, orange) et **Codex**
(OpenAI, bleu) sur le bureau. Il suit localement l'activité de la fenêtre
France Student IA et anime le personnage correspondant au modèle utilisé.
Les personnages peuvent rester cachés quand l'application est fermée.

> **Projet indépendant et non officiel.** Il n'est affilié ni à Anthropic, ni
> à OpenAI, ni aux développeurs de France Student IA. Claude, Claude Code,
> Codex et les autres noms de produits appartiennent à leurs propriétaires.
> Ce compagnon ne remplace, ne modifie et n'est distribué par aucune de ces
> applications.

## Installer en une commande

Sous Windows, ouvre **PowerShell** ou **Windows Terminal**, colle cette
commande puis appuie sur Entrée :

```powershell
irm https://raw.githubusercontent.com/leo51500/Compagnon-France-Student-IA-Non-Officiel/main/installer.ps1 | iex
```

Pas besoin de télécharger, d'extraire ou d'ouvrir un fichier d'installation :
la commande récupère le script public, qui télécharge la dernière version
stable et l'installe dans ton profil Windows. Elle ajoute **Compagnon IA** au
menu Démarrer et sur le bureau, puis configure le démarrage avec Windows.

**Prérequis :** Windows et Python 3 avec Tkinter. Si Python n'est pas installé,
installe-le depuis [python.org](https://www.python.org/downloads/) en incluant
Tcl/Tk et en cochant **Add Python to PATH**, puis relance la commande.
L'installation ne demande pas de droits administrateur.

Cette commande exécute le script PowerShell hébergé dans ce dépôt. Tu peux
[consulter son contenu](installer.ps1) avant de la lancer.

## Utilisation et mises à jour

Lance **Compagnon IA** depuis le menu Démarrer ou le raccourci du bureau, puis
ouvre France Student IA. Le compagnon lit l'état de la fenêtre localement via
l'accessibilité Windows ; il n'envoie pas le contenu des conversations à ce
dépôt. Une connexion Internet sert à vérifier les releases GitHub et à
télécharger les mises à jour.

À chaque démarrage, il installe automatiquement une release plus récente si
elle est disponible. La version publiée se trouve dans
[Releases](https://github.com/leo51500/Compagnon-France-Student-IA-Non-Officiel/releases).
Un simple push de code sur GitHub ne crée pas de release : pour distribuer une
mise à jour, il faut publier un nouveau tag `v*`. Les installations la
téléchargent ensuite au démarrage et l'appliquent après la fermeture du
compagnon.

Pour arrêter le compagnon : clic droit sur un personnage → **Fermer le
compagnon**. Pour le guide complet, les réglages et le dépannage, consulte
[LISEZMOI.md](LISEZMOI.md).
