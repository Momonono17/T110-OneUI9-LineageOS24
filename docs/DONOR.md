# Firmware donneur : pourquoi pas le S24, et quelle alternative

Idée de départ : télécharger le firmware du Galaxy S24 (One UI 9,
Android 17), retirer la téléphonie (messages, données mobiles, appels),
puis transplanter bibliothèques, applications et lanceur sur la base
LineageOS 24 du SM-T110 pour obtenir un One UI complet.

## Le blocage : l'architecture

- Galaxy S24 : ABI **`arm64-v8a` uniquement**. Ses bibliothèques natives
  (`.so`) et une grande partie de ses applications système sont du code
  64 bits.
- SM-T110 : Marvell PXA986, Cortex-A9 **32 bits** (`armeabi-v7a`), 1 Go RAM.
- Un processeur 32 bits ne peut pas exécuter du code 64 bits. Aucune
  émulation d'instructions ne corrige ça : ce n'est pas une instruction
  manquante, c'est la largeur des registres.
- Même les APK sans code natif dépendent du framework Samsung
  (`framework.jar`, `services.jar` modifiés, APIs `com.samsung.*`,
  permissions signature, Knox). Les poser sur LineageOS 24 donne des
  plantages, pas un One UI complet.
- Le firmware S24 pèse plusieurs Go et contient du code propriétaire
  Samsung : il ne sera pas redistribué dans ce dépôt.

Conclusion : **le transplant S24 → SM-T110 ne peut pas booter.**
Ce n'est pas un problème d'effort, c'est un problème d'architecture.

## Ce qui marche : un donneur One UI 32 bits

Les ports One UI réussis sur du vieux matériel 32 bits utilisent un
donneur 32 bits. Exemple : les ports One UI 2.0 pour Galaxy S3 / S5 /
S3 Neo prennent le système du **Galaxy J4 (SM-J400F)**, un des rares
appareils One UI avec un userspace ARMv7 32 bits, et le posent sur le
noyau + HALs LineageOS de l'appareil cible, avec émulation des
instructions ARMv8 absentes du Cortex-A9 (division matérielle, VFPv4).

Pour le SM-T110, deux voies réalistes :

### Voie A — LineageOS 24 + expérience One UI 9 recréée (plan actuel)
- Base Android 17 qui boote déjà sur `goyawifi`.
- Lanceur, panneau rapide, icônes, couleurs, applis allégées recréés
  en code libre, légers pour 1 Go de RAM.
- Pas le vrai framework Samsung, mais l'aspect et les gestes One UI 9.

### Voie B — Vrai One UI complet, mais version 2.0 (donneur J4)
- Système One UI 2.0 (Android 10) du Galaxy J4 transplanté sur le noyau
  et les HALs du SM-T110, téléphonie retirée (tablette Wi-Fi).
- Thème poussé vers l'aspect One UI 9 autant que possible.
- On perd Android 17 / LineageOS 24 : le système donneur est Android 10,
  il ne se greffe pas sur le framework d'Android 17.
- Travail comparable aux ports S3/S5 : émulation d'instructions,
  shims RIL/caméra/audio, SELinux permissif au début.

## Décision à prendre

Voie A (moderne, recréée) ou voie B (vrai One UI, mais ancien) ?
Les deux ne se mélangent pas : on ne peut pas avoir le framework
One UI 9 du S24 **et** le Cortex-A9 du SM-T110 dans la même ROM.
