# Compagnon de bureau — guide simple

Ce petit programme affiche un personnage sur ton bureau Windows :

- **Claude** : Clawd, la mascotte orange de Claude Code.
- **Codex** (OpenAI) : le petit nuage bleu avec `>_` sur le visage.
  Dans les adresses et les dossiers, son nom reste `openai`.

> **Projet indépendant et non officiel.** Il n'est affilié ni à Anthropic, ni
> à OpenAI, ni aux développeurs de France Student IA. Il ne remplace, ne
> modifie et n'est distribué par aucune de ces applications.

- **Mistral** : « Petit Chat », le chat de Mistral Vibe. Une version plus dodue
  apparaît avec Mistral Large.

Les réglages sont dans le menu du **clic droit** sur le personnage. Il est posé sur un fond transparent, reste au-dessus des autres
fenêtres et ne bloque pas les clics autour de lui.

---

## Installation et mises à jour

L'installation nécessite **Windows**, une connexion Internet et **Python 3
avec Tkinter**. La première version stable est publiée sur GitHub. Ouvre
PowerShell ou Windows Terminal, colle cette commande et appuie sur Entrée :

```powershell
irm https://raw.githubusercontent.com/leo51500/Compagnon-France-Student-IA-Non-Officiel/main/installer.ps1 | iex
```

Pas besoin de télécharger, d'extraire ni d'ouvrir manuellement un fichier :
la commande récupère et exécute le script public [installer.ps1](installer.ps1).
Celui-ci télécharge la dernière release, installe la dépendance nécessaire,
ajoute un raccourci au menu Démarrer et sur le bureau, et configure le
démarrage avec Windows. Aucun droit administrateur n'est nécessaire.

Cette commande exécute un script téléchargé depuis le dépôt. Tu peux consulter
son contenu avant de la lancer. Si Python n'est pas installé, installe Python 3
depuis <https://www.python.org/downloads/> en incluant Tcl/Tk et en cochant
« Add Python to PATH », puis relance la commande.

Au démarrage puis toutes les 5 minutes, le programme vérifie les releases
stables du dépôt GitHub (ou tout de suite : **Réglages → Mises à jour**).
Si une version plus récente est publiée, il la télécharge, l'installe et
l'affiche avec le personnage au travail et le message « Installation de la mise
à jour en cours ». Trouvée pendant qu'il tourne, elle est proposée dans une
bulle : clique sur **Mettre à jour** et il se relance tout seul. Une connexion Internet
est nécessaire pour cette vérification ; en cas d'indisponibilité, la version
déjà installée démarre.

### Publier une mise à jour

Modifie `VERSION` (par exemple `0.1.1`), ajoute une partie `## 0.1.1 - date`
en haut de `CHANGELOG.md` (elle devient le texte de la release), enregistre et pousse les changements,
puis pousse le tag correspondant :

```powershell
git tag v0.1.1
git push origin v0.1.1
```

GitHub Actions crée alors une release avec l'archive installable. La mise à
jour sera téléchargée au prochain démarrage des installations et appliquée à
la fermeture du compagnon. Un push ordinaire sur `main`, sans nouveau tag, ne
publie pas de release et ne met donc pas les installations à jour.
L'archive publique n'inclut pas `images_officielles/`, les réglages personnels
ni les fichiers temporaires du poste de développement.

---

## 1. Lancer le compagnon

1. Après installation, ouvre **Compagnon IA** depuis le menu Démarrer ou le
   raccourci du bureau.
2. Pour lancer depuis une copie du code source, double-clique sur **`lancer.bat`**.
3. Ouvre **France Student IA** : le personnage du modèle choisi apparaît en
   bas de l'écran. Il reste caché tant que l'application est fermée.

Pour le cacher : clic droit → **Cacher**. Sa tête dépasse de la barre de ton
compte, en bas à gauche de France Student IA.
Pour le remontrer :
clique dessus, fais **Ctrl+Alt+C**, ou ouvre **Compagnon IA** dans le menu
Démarrer.

Pour l'arrêter jusqu'au prochain démarrage : double-clique sur **`arreter.bat`**.

Rien ne s'ouvre ? Python n'est peut-être pas installé, ou la case
« Add Python to PATH » n'a pas été cochée lors de l'installation.
Réinstalle Python depuis <https://www.python.org/downloads/> en cochant cette case.

> Le programme a besoin de Python avec Tkinter (inclus par défaut avec Python
> sur Windows). Aucune autre bibliothèque n'est nécessaire pour le compagnon.

---

## 2. Déplacer le personnage

- Garde le clic gauche appuyé sur le personnage et fais-le glisser où tu veux.
- La position est enregistrée dans `position.json` et retrouvée au prochain
  lancement.
- Windows garde ses notifications au-dessus de tous les programmes. Quand
  l'une d'elles arrive sur le personnage, il se décale, puis revient.
- Il reste devant les fenêtres, mais derrière la barre des tâches.

---

### Le cacher, et le remontrer

- **Cacher** : lâche-le contre le bord gauche ou droit de l'écran, fais
  **Ctrl+Alt+C**, ou clic droit puis **Cacher**. Sa tête dépasse de la
  barre de ton compte ; si tu ouvres son menu, il passe au-dessus.
- **Montrer** : clique sur le petit bout, ou refais **Ctrl+Alt+C**.
- Caché, il n'affiche plus de bulles et ne lit plus les discussions. Il reste
  rangé au prochain démarrage.

---

## 3. Voir les animations (test facultatif)

Le compagnon écoute une adresse locale. Elle sert au connecteur, et elle
permet aussi de tester les animations sans menu. Sur ce PC, le port est
**8768** (le compagnon prend le premier port libre à partir de 8765).

Ouvre cette adresse dans ton navigateur :

```
http://127.0.0.1:8768/etat?personnage=claude&etat=travail
```

- `personnage` : `claude`, `openai` ou `lesdeux`.
- `etat` : `attente`, `reflexion`, `travail`, `termine`, `erreur`
  (ou en anglais : `idle`, `thinking`, `working`, `done`, `error`),
  et `cache` pour cacher le personnage.
- `http://127.0.0.1:8768/` affiche l'état actuel.
- « Terminé » et « Erreur » reviennent tout seuls à l'attente.

Les animations :

- **Claude (Clawd)** : au repos et pendant une réponse, il fait une petite
  animation de temps en temps (réglage **Bouger de temps en temps**). Il sort son ordinateur quand il
  apparaît ou quand tu cliques dessus, s'endort après une minute sans clic ni
  clavier, et s'étire quand tu reviens. Pendant une réponse, il réfléchit, tape
  sur son ordinateur, puis saute de joie ou est déçu en cas d'erreur.
- **Déplacer Clawd** : attrapé à la souris, il se débat, puis se pose d'un petit
  saut là où tu le lâches et y reste. Pour qu'il rentre plutôt chez lui en
  parachute ou en jetpack : clic droit, puis **Rentrer à sa place**.
- **Codex** : joue l'animation de l'état trois fois, puis revient à son repos.
  Il court quand tu le déplaces, reste où tu le poses, saute quand la souris
  passe sur lui, et salue la première fois qu'il apparaît.
- **Double-clic sur Clawd** : il joue une animation au hasard.

Les bulles, comme dans Codex :

- Une bulle montre la discussion en cours : « Réfléchit… », « A besoin de toi »,
  « Prêt » ou « Bloqué ». Clique dessus pour ouvrir la discussion.
- Passe la souris dessus pour voir les dernières actions (commandes, fichiers),
  et pour **Répondre**, **Arrêter**, mettre en **Sourdine** ou fermer la bulle.
- Si la réponse finit par une question, **Dire oui** envoie « Oui ».
- Sourdine : plus de bulle pour cette discussion. Pour la réactiver : clic droit,
  puis **Discussions en sourdine**.
- Un petit compteur apparaît s'il y a plusieurs bulles ; clique dessus pour
  toutes les voir.
- Clic simple sur Codex, ou « Écrire un message… » dans le menu : une petite
  barre pour écrire dans la discussion ouverte. Ton brouillon est remis après.
- Le **+** de cette barre joint des fichiers, une capture de l'écran ou une image
  copiée (Ctrl+V marche aussi).
- Tire la barre par sa poignée jusqu'au bord gauche ou droit de l'écran : elle s'y
  range en onglet. Clic pour la ressortir, clic droit pour la fermer.
- Garde **Alt** en lâchant un personnage : il va dans le coin le plus proche.

Le **chat vocal** (clic droit → **Chat vocal**) :

- Parle après « Je t'écoute… ». Ta phrase s'affiche 2 secondes : clique sur
  **Annuler** si elle est fausse, sinon elle part dans la discussion ouverte.
- La réponse est lue à voix haute, puis il t'écoute de nouveau.
- Boutons : couper le micro, couper le son, passer la lecture, arrêter. Tu peux
  aussi dire « arrête le chat vocal ».
- Il utilise le micro par défaut de Windows et une voix française de Windows.
  Le son de ta voix reste sur le PC : seul le texte est envoyé à la discussion.
- Le micro est fermé pendant la lecture, et quand le personnage disparaît.

**Écrire** : un clic sur Clawd ou Codex ouvre la barre de message, ou
**Ctrl+Alt+M** depuis n'importe où.

Le **clic droit** ouvre le menu, aux couleurs de Claude ou de Codex : écrire,
chat vocal, dicter, nouvelle discussion, personnage, animations, réglages
(taille, bulles, affichage à la demande, retour à sa place, sourdine) et
fermeture. Un clic ailleurs le ferme.

---

## 4. Changer les images

Les vrais dessins sont dans **`images_officielles/`**. Ils sont copiés depuis
les applications Codex et Claude installées sur ce PC, et passent avant ceux du
dossier `images/`. Ils appartiennent à OpenAI et à Anthropic : garde-les pour
ton usage personnel, ne les publie pas avec le projet.

- Les recopier (après une mise à jour, par exemple) :
  `python outils/importer_officiel.py` (il faut Pillow).
- Changer la taille : clic droit sur le personnage, puis **Taille**. Les bulles et la
  barre de message suivent. Les images
  sont redimensionnées à l'affichage, sans dépendre de Pillow ou d'une autre
  application installée.
- Revenir aux dessins du dossier `images/` : renomme `images_officielles/`,
  puis relance le compagnon.

Les dessins de remplacement sont dans le dossier **`images/`** :

```
images/
  claude/
    attente/    01.png 02.png ...
    reflexion/
    travail/
    termine/
    erreur/
  openai/
    attente/
    ...
```

Règles simples :

- Place tes images dans le bon dossier (personnage / état).
- Formate-les en **PNG avec un fond transparent** (ou GIF).
- Les images sont lues dans l'ordre alphabétique des noms de fichiers :
  `01.png`, `02.png`, `03.png`… Chaque image est une étape de l'animation.
- Taille conseillée : **160 × 160 pixels maximum** (les images fournies font
  160 × 160). Chaque image est centrée dans la case du personnage.
- Le temps entre deux images est réglé dans `compagnon.pyw`, section
  `DUREES` (une durée en millisecondes pour chaque image, dans l'ordre).
- Après un changement d'image, ferme et relance le compagnon.

Pour revenir aux images d'origine, lance dans le dossier du projet :

```
python outils/generer_images.py
```

---

## 5. Connexion à l'application France Student IA

La connexion se fait avec **`connecteur.exe`** (en Rust, sources dans `moteur/`),
ou `connecteur.py` s'il manque, sans extension de navigateur.
L'application France Student IA installée sur le PC (`francestudent-gpt.exe`)
est une fenêtre Tauri : Windows laisse lire son contenu avec
l'« accessibilité ». Le connecteur regarde donc simplement la fenêtre :

- le modèle choisi (bouton « Modèles : … ») : Claude → personnage orange,
  GPT/OpenAI → personnage bleu (Codex) ;
- quand l'IA répond : **Réflexion** au début, puis **Au travail** ;
- quand la réponse est finie : **Terminé** (ou **Erreur** si un message
  d'erreur apparaît) ;
- au repos : le personnage du modèle choisi reste affiché en **En attente** ;
- quand l'application est fermée (ou rangée dans la barre près de l'horloge) :
  le personnage est caché.

Rien n'est envoyé sur Internet et l'application n'est pas modifiée.

### Consommation très légère

Le connecteur ne lit le contenu de la fenêtre que quand c'est utile :

- application fermée ou rangée dans la barre (fenêtre invisible) : Windows
  suffit pour le savoir, avec une vérification très légère toutes les 2 s
  et **aucune lecture du contenu** ; le personnage est caché ;
- application derrière une autre fenêtre : elle est lue aussi (toutes les
  1,5 s quand tu te sers du PC, 3 s sinon), pour ne rien manquer ;
- application au premier plan : toutes les 0,8 s juste après un clic ou une
  frappe, 3 s sinon ;
- pendant qu'une IA répond : toutes les secondes ;
- compagnon rangé au bord : aucune lecture des réponses.

Mesure faite sur ce PC : la vérification « l'app est-elle ouverte ? » prend
environ 1,5 milliseconde, et une lecture complète du contenu environ 35 ms
de processeur pour le connecteur (soit moins de 1 % d'un cœur en usage
courant). Si le compagnon n'est pas encore lancé, le connecteur réessaie
tranquillement toutes les 3 s : lance les deux programmes dans n'importe
quel ordre.

### Utilisation

Le compagnon et le connecteur démarrent ensemble avec Windows, sans fenêtre.
Ouvre simplement **France Student IA** : le personnage apparaît tout seul.

- Relancer à la main : **`lancer.bat`** (lance les deux).
- Tout arrêter jusqu'au prochain démarrage : **`arreter.bat`**.
- Ne plus démarrer avec Windows : **`desactiver_demarrage_auto.bat`**.
- Réactiver : `python outils/demarrage_auto.py activer`.
- Si tu déplaces le dossier du projet, relance cette dernière commande.

`lancer_connecteur.bat` ne sert plus qu'au dépannage : arrête d'abord tout
avec `arreter.bat`.

Tu peux ouvrir et fermer l'application autant de fois que tu veux : le
connecteur la retrouve tout seul quand sa fenêtre est visible, et cache le
personnage quand elle est fermée (ou rangée dans la barre près de l'horloge).
Le personnage apparaît dès que l'application est au premier plan.

Exemple de ce que la fenêtre du connecteur affiche :

```
[14:02:10] Connecteur France Student IA demarre.
[14:02:12] Application France Student IA detectee.
[14:02:15] Claude (orange) en attente (Claude Opus 5.6)
[14:02:31] Claude (orange) travaille : reflexion (Claude Opus 5.6)
[14:02:33] Claude (orange) : au travail
[14:02:47] Claude (orange) : termine
```

Si un état ne s'affiche pas comme prévu, lance dans le dossier du projet
`python connecteur.py --observer` : il affiche chaque changement de la
fenêtre. Copie-moi les lignes utiles et j'ajusterai la détection.
(Le connecteur doit être relancé seulement si tu modifies `connecteur.py`.
Quand l'application est en arrière-plan, `--observer` n'affiche rien de
nouveau : c'est normal, il ne lit rien.)

### L'adresse locale du compagnon (pour aller plus loin)

Le compagnon écoute sur la première adresse libre à partir de 8765
(sur ce PC : `http://127.0.0.1:8768`).

- `http://127.0.0.1:8768/etat?personnage=claude&etat=travail`
  → Claude (orange) se met à taper sur son clavier.
- `personnage` : `claude`, `openai` ou `lesdeux`.
- `etat` : `attente`, `reflexion`, `travail`, `termine`, `erreur` ou `cache`.
- Voir l'état actuel : `http://127.0.0.1:8768/`
- Envoyer un message (POST JSON) : `{"claude": "travail", "openai": "erreur"}`
- Arrêter le compagnon : `http://127.0.0.1:8768/quitter` (c'est ce que fait
  `arreter.bat`).

---

## 6. Fichiers du projet

| Fichier | Rôle |
| --- | --- |
| `installer.ps1` | Installe la dernière release publiée sur GitHub dans le profil Windows. |
| `mise_a_jour.py` | Vérifie et télécharge les nouvelles releases au démarrage. |
| `outils/mise_a_jour.ps1` | Applique une mise à jour après la fermeture du programme. |
| `outils/creer_archive.py` | Construit l'archive distribuée avec une release. |
| `.github/workflows/publier.yml` | Crée une release quand un tag `v*` est poussé. |
| `CHANGELOG.md` | Les nouveautés de chaque version. |
| `VERSION` | Version actuelle, à faire correspondre au prochain tag de release. |
| `lancer.bat` | Double-clique pour lancer le compagnon et le connecteur ensemble. |
| `arreter.bat` | Double-clique pour tout arrêter. |
| `desactiver_demarrage_auto.bat` | Empêche le lancement automatique avec Windows. |
| `lanceur.pyw` | Lance et surveille le compagnon et le connecteur, sans fenêtre. |
| `outils/demarrage_auto.py` | Active ou désactive le lancement avec Windows. |
| `lancer_connecteur.bat` | Dépannage : lance le connecteur seul, avec ses messages. |
| `lancer_test.bat` | Lance le connecteur en mode diagnostic et note tout dans `journal_test.txt`. |
| `compagnon.pyw` | Le programme : personnage transparent, animations, déplacement, adresse locale. |
| `moteur/` | Les sources Rust de `connecteur.exe`. Compiler : `cargo build --release`. |
| `connecteur.py` | Version de secours, aussi utilisée par `pilote.py`. Lit la fenêtre France Student IA et envoie les états au compagnon. |
| `outils/arreter.py` | Envoie l'ordre d'arrêt au compagnon (utilisé par `arreter.bat`). |
| `outils/generer_images.py` | Recrée les images d'origine des personnages. |
| `outils/autotest.py` | Vérification rapide du compagnon (images, états, API locale, arrêt). |
| `outils/test_connecteur.py` | Vérification du connecteur avec des fenêtres simulées. |
| `images/` | Les images des personnages, modifiables. |
| `clawd_vol.py` | Les règles et les dessins de Clawd quand il est attrapé et rentre chez lui. |
| `bulles.py` | Les bulles, le compteur et la barre pour écrire. |
| `pilote.py` | Appuie sur les boutons de France Student IA quand tu cliques dans une bulle ou le menu. |
| `capture.py` | Les captures d'écran et images copiées à joindre. |
| `menu.py` | Le menu du clic droit, aux couleurs de Claude ou de Codex. |
| `voix.py` | Le chat vocal : écoute, envoi, lecture de la réponse. |
| `voix.ps1` | Le micro et la voix de Windows, ouverts seulement pendant le chat vocal. |
| `reglages.json` | Créé automatiquement : tes choix du menu. |
| `position.json` | Créé automatiquement : dernière position du personnage. |

Note : le connecteur lit la fenêtre par des signes (texte « Réflexion… »,
bouton « Arrêter », boutons « Copier / Noter »). Si France Student IA change
son interface, il faudra peut-être ajuster `connecteur.py`.
