# Compagnon-France-Student-IA Non officiel

![Compagnon IA : Claude, Codex, Mistral et Mistral Large](docs/apercu.png)

Un petit compagnon Windows qui affiche **Claude** (orange), **Codex** (OpenAI,
bleu) et le chat de **Mistral** sur le bureau. Il suit localement l'activité de la fenêtre
France Student IA et anime le personnage correspondant au modèle utilisé.
Les personnages peuvent rester cachés quand l'application est fermée.

> **Projet indépendant et non officiel.** Il n'est affilié ni à Anthropic, ni
> à OpenAI, ni aux développeurs de France Student IA. Claude, Claude Code,
> Codex et les autres noms de produits appartiennent à leurs propriétaires.
> Ce compagnon ne remplace, ne modifie et n'est distribué par aucune de ces
> applications.

Les points et les mouvements du chat de Mistral viennent de
[Mistral Vibe](https://github.com/mistralai/mistral-vibe) (licence Apache 2.0,
copie dans `outils/mistral_LICENSE.txt`). Modifications : mise en couleurs,
agrandissement, et animations ajoutées. Seul le tour d'animation au repos est
d'origine : les autres (pelote, ordinateur, sieste…) sont dessinées pour ce projet,
dans `outils/animations_mistral.py`. Plusieurs idées de scènes viennent de
[Mistral T3](https://github.com/heylyfe/mistral-t3), de heylyfe (licence MIT) ;
ses dessins ne sont pas repris. Projet non affilié à Mistral AI.

## Les personnages

| Claude (Clawd) | Codex (OpenAI) | Mistral | Mistral Large |
| --- | --- | --- | --- |
| ![Claude](docs/claude.gif) | ![Codex](docs/openai.gif) | ![Mistral](docs/mistral.gif) | ![Mistral Large](docs/mistral_large.gif) |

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

Les nouveautés de chaque version sont dans le
[journal des versions](CHANGELOG.md).

## Utilisation et mises à jour

Lance **Compagnon IA** depuis le menu Démarrer ou le raccourci du bureau, puis
ouvre France Student IA. Le compagnon lit l'état de la fenêtre localement via
l'accessibilité Windows ; il n'envoie pas le contenu des conversations à ce
dépôt. Une connexion Internet sert à vérifier les releases GitHub et à
télécharger les mises à jour.

Au démarrage, il installe automatiquement une release plus récente. Ensuite, il
vérifie toutes les 5 minutes et la propose avec un bouton **Mettre à jour**. La version publiée se trouve dans
[Releases](https://github.com/leo51500/Compagnon-France-Student-IA-Non-Officiel/releases).
Un simple push de code sur GitHub ne crée pas de release : pour distribuer une
mise à jour, il faut publier un nouveau tag `v*`. Les installations la
téléchargent ensuite au démarrage et l'appliquent après la fermeture du
compagnon.

Pour voir ton quota : clic droit → **Connecte-toi pour voir ton quota**. C'est
facultatif. Tu te connectes toi-même dans une fenêtre Microsoft Edge réservée au
compagnon ; il lit ensuite la page « Usage » de ton compte en arrière-plan. Il
n'enregistre pas ton mot de passe, et la connexion reste sur ton PC. **Réglages →
Déconnecter le quota** l'efface.

Pour cacher le compagnon : clic droit → **Cacher** (ou **Ctrl+Alt+C**). Sa tête
dépasse de la barre de ton compte, en bas à gauche de France Student IA : clique dessus pour le remontrer. Pour le guide complet, les réglages et le dépannage, consulte
[LISEZMOI.md](LISEZMOI.md).
