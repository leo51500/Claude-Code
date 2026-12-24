# Journal des versions

Les nouveautés de chaque version, de la plus récente à la plus ancienne.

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
