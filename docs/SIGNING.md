# Signature du ZIP et recovery

Question : la tablette tourne sous le recovery LineageOS, faudra-t-il
une fausse signature LineageOS pour ne pas être bloqué ?

Réponse : **non, et on ne fera pas de fausse signature officielle.**
On signera avec **nos propres clés**, et on fournira le recovery qui
va avec. C'est la méthode normale des builds non officielles.

## Comment ça marche

- Le recovery vérifie que le ZIP OTA est signé par une clé dont la
  partie publique est dans le recovery (`/res/keys`) et dans le système
  (`/system/etc/security/otacerts.zip`). Sinon, installation refusée.
- Un build non officiel est signé soit avec les clés de test publiques
  d'Android, soit avec les clés privées du mainteneur.
- La clé privée officielle LineageOS n'est pas publique : impossible
  (et pas souhaitable) de signer « comme l'officiel ».

## Notre méthode

1. Générer notre jeu de clés une seule fois (`releasekey`, `platform`,
   `shared`, `media`, plus les clés APEX en RSA4096 pour LOS ≥ 19.1),
   avec `development/tools/make_key`.
2. **Les clés privées ne vont jamais dans ce dépôt**, ni dans aucun
   dépôt. Elles restent hors ligne, avec sauvegarde chiffrée.
3. Signer le build : `sign_target_files_apks`, puis
   `ota_from_target_files -k ~/.android-certs/releasekey`.
4. Compiler le recovery LineageOS depuis le même arbre : il embarque
   automatiquement notre clé publique, donc il acceptera nos ZIP.
5. Publier ROM + recovery ensemble, avec les SHA-256. L'utilisateur
   flashe d'abord notre recovery (Odin/Heimdall), puis le ZIP.

## Alternatives et pièges

- **TWRP** peut installer un ZIP sans vérification de signature
  (option désactivable). Pratique pour les testeurs, mais on ne doit
  pas en dépendre pour la publication.
- Changer de clés en cours de route casse les mises à jour et l'accès
  aux données des applis système : on choisit nos clés dès le premier
  build public et on les garde.
- Passer d'un build signé par quelqu'un d'autre (ex. le LOS24 bêta
  actuel) au nôtre demandera un wipe, ou un build de migration de clés.
  À annoncer clairement dans les notes de version.
- `mediaserver` / `system_server` : on garde ceux de LineageOS 24,
  déjà compilés en 32 bits pour le Cortex-A9. Ceux de Samsung (S23/S24)
  sont en 64 bits et liés à leur framework : on ne les transplante pas,
  on ajoute des shims côté framework si une appli Samsung en a besoin.
