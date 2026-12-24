# Journal des versions

Les nouveautés de chaque version, de la plus récente à la plus ancienne.

## 0.1.9 - 2026-12-24

### Changé

- **Le quota est toujours à jour dans le menu** : il est relu en arrière-plan après
  chaque réponse, sans rien ouvrir dans l'application et sans prendre le clavier.
- **Une seule connexion** : clique sur « Connecte-toi pour voir ton quota ». Une
  fenêtre s'ouvre, puis se ferme toute seule. Il faut Microsoft Edge. La connexion
  reste sur ton PC ; « Déconnecter le quota », dans les réglages, l'efface.
- Sans connexion, le menu n'affiche ni cercle ni ancien chiffre.

## 0.1.8 - 2026-12-24

### Changé

- **Le quota se met à jour tout seul** après une réponse, dès que tu ne touches à
  rien pendant une minute (deux si l'application est devant toi), jamais en plein
  écran. La fenêtre que tu utilisais revient ensuite devant. Tu peux couper cette
  lecture dans les réglages, ou cliquer sur le cercle pour le relire tout de suite.

## 0.1.7 - 2026-12-24

### Ajouté

- **41 animations pour chaque chat de Mistral**, dans son menu : pelote, papillon,
  toilette, chasse à la souris, croissant, carton, peinture, dodo, salto… Il a aussi
  ses propres gestes pour réfléchir, travailler, appeler, saluer et marcher.
- Mistral s'endort quand tu t'absentes, s'étire à ton retour et ronronne quand la
  souris passe sur lui.
- **Ton quota en cercle, en haut du menu** : ce que tu as utilisé aujourd'hui. Un clic
  dessus le relit : la page « Usage » s'ouvre dans l'application, puis se referme.
- **Un micro dans la barre de message** : ce que tu dis s'écrit dedans.
- **Le bon micro tout seul** : si celui de Windows est muet, il en prend un qui capte
  du son. Tu peux aussi le choisir dans « Réglages », « Micro ».

### Changé

- **Envoi bien plus rapide** : l'application est lue d'un seul coup au lieu d'un
  élément à la fois, et la fenêtre « Ouvrir » reste invisible pour les images.
- **Des animations qui ont du sens** : pendant une réponse, elles suivent l'action
  en cours (lecture, commande, recherche sur le web, écriture). Au repos, elles
  sont calmes et suivent l'heure et la saison. Le double-clic ne joue plus que
  des animations joyeuses.
- **Une seule façon de le cacher** : « Cacher » (Ctrl+Alt+C) remplace « Ranger au
  bord » et « Cacher dans l'application ». Sa tête dépasse de derrière la barre de
  ton compte, en bas à gauche de France Student IA. Quand tu ouvres le menu du
  compte, il passe au-dessus pour ne rien couvrir.
- « Arrêter complètement » n'est plus dans le menu.
- **Les bulles ne cachent plus ses animations** : elles s'affichent sous lui, ou à
  côté s'il est trop bas dans l'écran.
- **La taille s'applique à tout** : les bulles et la barre de message rapetissent ou
  grandissent avec le personnage, en restant lisibles.
- **Bulles et barre de message plus petites**, surtout en hauteur. Pendant une
  réponse, le texte tient sur une ligne ; la suite apparaît sous la souris.
- **Tout bouge en douceur** : il glisse jusqu'à sa cachette et en revient, suit la
  fenêtre et le menu du compte, et se redresse sous la souris. Ses menus, ses
  interrupteurs et la barre de message apparaissent et disparaissent en fondu.
- Le vrai personnage remplace le petit carré de couleur en haut du menu.
- Claude est bien plus fluide quand on le déplace (dessin environ 30 fois plus rapide).

### Corrigé

- Codex ne reste plus immobile pendant une longue réponse.
- Un fichier copié dans l'Explorateur puis collé dans la barre est bien joint : son
  chemin n'est plus écrit à la place.
- La touche Entrée envoie le message même après un clic ailleurs dans la barre.

## 0.1.6 - 2026-12-24

### Ajouté

- **Cacher dans l'application** remplace « Fermer le compagnon » : un tout petit
  bout reste visible sur le bord droit de la fenêtre de France Student IA. Un
  clic dessus, Ctrl+Alt+C ou le raccourci « Compagnon IA » le remontre.
- Claude bouge de lui-même de temps en temps, au repos et pendant une réponse
  (si ses animations sont installées). Réglable : « Bouger de temps en temps ».
- **Mises à jour en un clic** : il vérifie au démarrage, toutes les 5 minutes et
  à l'ouverture du menu. S'il en trouve une, il la propose : « Mettre à jour »
  l'installe tout de suite et il revient tout seul ; « Plus tard » la reporte.
  Elle est aussi proposée en haut de son menu.
- L'état des mises à jour dans les réglages ; un clic vérifie tout de suite.
- Le numéro de version, en tout petit en haut du menu.

### Corrigé

- Ressorti pendant une réponse, le personnage reprend son travail au lieu de
  rester immobile.
- Une erreur imprévue ne peut plus figer les animations.

## 0.1.5 - 2026-12-24

### Ajouté

- **Mistral** : « Petit Chat », la mascotte de Mistral Vibe, apparaît avec les
  modèles Mistral. Une version plus dodue apparaît avec Mistral Large.
- **Ranger au bord** : le personnage se cache au bord de l'écran, avec un petit
  bout qui dépasse. Lâche-le contre le bord gauche ou droit, fais Ctrl+Alt+C,
  ou clic droit puis « Ranger au bord ». Un clic sur le petit bout le ressort.
- Rangé, il n'affiche plus de bulles et ne suit plus les réponses.
- Ce journal des versions.

### Modifié

- La surveillance de France Student IA est maintenant un programme en Rust
  (`connecteur.exe`). Elle utilise nettement moins de mémoire : environ 20 Mo
  au lieu de 56 Mo. L'usage du processeur reste proche de l'ancien.
- L'ancienne surveillance en Python prend le relais si ce programme manque ou
  ne démarre pas.
- Ctrl+Alt+C range et ressort le personnage, même sans l'option « Seulement à
  la demande ».

### À savoir

- L'affichage, les bulles, le menu, le mini-chat et la voix restent en Python :
  Python est toujours nécessaire.

## 0.1.4 - 2026-12-24

### Ajouté

- Pendant une mise à jour, le personnage travaille et une bulle annonce
  l'installation en cours.

## 0.1.3 - 2026-12-24

### Corrigé

- Les réglages de taille du personnage.
- Les animations de remplacement, quand un dessin manque.

## 0.1.2 - 2026-12-24

### Modifié

- Les menus du mini-chat prennent les couleurs du personnage.
- Les réglages sont vérifiés par des tests automatiques.

## 0.1.1 - 2026-12-24

### Ajouté

- Un README qui explique l'installation en une commande et précise que le
  projet est indépendant et non officiel.

## 0.1.0 - 2026-12-24

### Ajouté

- Première version publiée : Claude et Codex sur le bureau, bulles d'activité,
  mini-chat, chat vocal, menu du clic droit, installation et mises à jour
  automatiques.
