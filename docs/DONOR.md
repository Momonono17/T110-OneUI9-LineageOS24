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

## Et le S23 en `zygote64_32` ? (idée de Monika)

Le Galaxy S23 est bien en One UI 9.0 / Android 17 et annonce les ABI
`arm64-v8a, armeabi, armeabi-v7a` : il peut faire tourner des applis
32 bits. Mais `zygote64_32` veut dire : zygote **64 bits primaire**
(c'est lui qui lance `system_server`), zygote 32 bits **secondaire**
uniquement pour les applis 32 bits tierces.

Donc dans le firmware S23 :

- `/system/lib` contient les versions 32 bits des bibliothèques
  nécessaires aux applis 32 bits, **pas** un système 32 bits complet.
- `init`, `servicemanager`, `surfaceflinger`, `system_server` et leurs
  bibliothèques natives restent en 64 bits (`lib64`).
- Les applis Samsung système tournent dans le processus primaire :
  beaucoup sont `arm64-v8a` uniquement. Certaines existent en variante
  `arm64-v8a + armeabi-v7a` (ex. One UI Home 18.0.02.7), d'autres non.
  Ça se vérifie APK par APK, dossier `lib/` à l'appui.
- Même une appli Samsung 32 bits appelle les APIs du framework Samsung
  (`com.samsung.*`, permissions signature) absentes de LineageOS :
  il faudra des shims, appli par appli.
- Le code 32 bits du S23 est compilé pour ARMv8 (Cortex-A510 et +) :
  division matérielle, VFPv4, etc. Le Cortex-A9 aura besoin de
  l'émulation d'instructions déjà utilisée par les ports J4.

### Audit à faire avant de promettre quoi que ce soit

1. Extraire le firmware S23 (SM-S911B, One UI 9) **en local uniquement**
   — aucun fichier propriétaire Samsung ne va dans ce dépôt.
2. Inventorier chaque appli Samsung visée (lanceur, SystemUI, Réglages,
   Galerie, Fichiers...) : ABI présentes, taille, APIs Samsung utilisées.
3. Classer : utilisable en 32 bits / arm64 uniquement / dépendance Knox.
4. Tester les candidates une par une sur LineageOS 24 avec shims.

Si le lanceur et SystemUI sont arm64 uniquement dans le firmware S23,
le « One UI 9 complet » est définitivement impossible sur SM-T110, et
il ne restera que les voies A et B ci-dessous. Si certaines applis sont
multi-arch, on pourra en greffer quelques-unes sur la voie A.

## Décision à prendre

Voie A (moderne, recréée) ou voie B (vrai One UI, mais ancien) ?
Les deux ne se mélangent pas : on ne peut pas avoir le framework
One UI 9 du S24 **et** le Cortex-A9 du SM-T110 dans la même ROM.
