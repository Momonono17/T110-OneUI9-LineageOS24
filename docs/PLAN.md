# Plan du projet

## Principe

Ne pas repartir de zéro : partir de la LineageOS 24 `goyawifi` qui boote
déjà (Wi-Fi, Bluetooth, audio, caméras, GPS, MTP), et ajouter une couche
One UI 9 légère par-dessus. L'alternative « Samsung Experience du Note 7 »
reste possible comme thème secondaire, mais la base reste LineageOS 24.

Contrainte principale : **1 Go de RAM**. Chaque ajout doit être mesuré.
Pas de services Samsung, pas de Knox, pas d'applications 64 bits.

## Phases

### Phase 0 — Base reproductible
- Récupérer les sources exactes du build LineageOS 24 `goyawifi`
  (device tree, vendor, manifest) — le fil XDA ne publie que le noyau.
- Compiler un build vanilla et le flasher sur le SM-T110 de test.
- Noter les bugs de base : VP9 écran noir, split-screen, eBPF
  (usage data, pare-feu, économiseur de données).

### Phase 1 — Identité One UI (overlays RRO)
- Palette, coins arrondis, typographie, icônes système.
- Panneau rapide et notifications style One UI.
- Écran de verrouillage, Always On Display simplifié (optionnel, RAM).
- Sons système et fond d'écran par défaut libres de droits.

### Phase 2 — Applications
- Lanceur léger style One UI (grille, tiroir, dossiers).
- Applications système allégées : fichiers, galerie, horloge, calculatrice.
- Retirer de LineageOS ce qui fait doublon pour gagner de la RAM.

### Phase 3 — Optimisation SM-T110
- Profil mémoire « low RAM », zRAM, limites de processus en arrière-plan.
- Animations réduites pour le GC1000.
- Vérifier Wi-Fi, Bluetooth A2DP, caméra, vidéo 720p après chaque build.

### Phase 4 — Publication
- ZIP flashable avec vérification d'appareil (`goyawifi` uniquement).
- Notes de version, SHA-256, instructions TWRP / Lineage Recovery.
- Sauvegarde System + Boot + Data obligatoire avant flash.

## Contrainte de test

Monika n'a pas la tablette sous la main et n'a pas d'adaptateur OTG :
aucun test sur appareil réel pour le moment. Conséquences :

- Tout build est « non testé » tant qu'un testeur ou la tablette ne
  valide pas le boot. Ne jamais annoncer une ROM comme fonctionnelle.
- L'émulateur `samsung-goya/qemu-goyawifi` (machine QEMU `-M goyawifi`)
  boote CM11, CM12.1, LineageOS 14.1 et TWRP, en rendu logiciel.
  Il ne boote pas encore LineageOS 24 : utile pour le noyau et les
  vieilles bases, pas pour valider la voie A.
- Priorité aux vérifications statiques : ABI des APK, dépendances,
  tailles de partitions, avant tout flash.

## Risques connus

- Sources LineageOS 24 `goyawifi` incomplètes publiquement : sans le
  device tree exact, on devra reconstruire depuis le ZIP `src` du fil XDA
  et les dépôts samsung-goya (branche lineage-16.0) — gros travail.
- Android 17 sur Cortex-A9 : performances limitées, pas de GApps lourdes.
- Aucune application Samsung propriétaire ne tournera (64 bits, Knox).
