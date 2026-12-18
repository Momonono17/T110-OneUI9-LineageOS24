# Fonctionnalités demandées

Décisions de Monika (2026-12-18) : Bixby exclu comme le reste du
bloat (voir `DEBLOAT.md`), **root Magisk par défaut**, et des options
de personnalisation dans l'esprit d'UN1CA et des ports HyperOS.

## Root Magisk par défaut

- Le build principal est pré-rooté : boot image patchée Magisk dans
  le ZIP, application Magisk incluse, Zygisk activable.
- Conséquences à assumer et documenter dans les notes de version :
  - certaines applis (banque, DRM) détecteront le root ;
  - pas de services Google dans la ROM, donc pas de Play Integrity
    à contourner par défaut ;
  - chaque mise à jour OTA doit re-patcher le boot, sinon perte du root.
- Publier aussi une variante non rootée du même build pour les
  utilisateurs qui n'en veulent pas. Même code, boot non patché.
- Ne jamais embarquer de modules Magisk tiers par défaut : l'utilisateur
  installe les siens.

## Menu d'options personnalisées (« T110 Settings »)

Inspiré des toggles UN1CA Settings, adapté à LineageOS 24 et à 1 Go
de RAM. Une appli système légère, pas de service permanent.

Candidats réalistes sur notre base :

- Vitesse réseau dans la barre d'état
- Flou (blur) du panneau rapide : activable, **désactivé par défaut**
  pour la RAM et le GPU Vivante
- Vitesse des animations du lanceur / système
- Captures d'écran dans les applis « sécurisées » (toggle)
- Détection de capture d'écran par les applis (toggle)
- Autoriser le downgrade d'applis (toggle)
- Autoriser l'installation d'applis à vieux targetSdk (toggle)
- Masquer les options développeur aux applis (toggle)
- Polices personnalisées
- Menu power étendu : redémarrer en recovery / download
- Double tap pour éteindre l'écran, gestes de la barre d'état
- Thème One UI 9 clair/sombre, icônes, sons, fond d'écran S23

À exclure, incompatible avec le matériel ou la politique debloat :

- Galaxy AI, Bixby, DeX, AOD plein écran, blur natif permanent
- Play Integrity Fix / spoof d'attestation (pas de Google par défaut)
- Dual Messenger Samsung (remplaçable par les profils/clones LOS)
- Tout ce qui exige un compte Samsung ou un service en arrière-plan

## Ordre de réalisation

1. Base LineageOS 24 bootable et signée avec nos clés.
2. Debloat + thème One UI 9.
3. Magisk préinstallé (variante rootée + non rootée).
4. T110 Settings, un toggle à la fois, testé statiquement puis par
   un testeur sur appareil.
