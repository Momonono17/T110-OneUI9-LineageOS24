# Politique d'allègement (debloat)

Décision de Monika (2026-12-18) : on enlève toutes les applis Samsung
inutiles, genre Game Launcher, pour libérer la RAM. Pas de services
Google, pas d'autres services imposés.

## Principe : liste blanche, pas liste noire

On ne part pas du système Samsung complet pour retirer des applis.
On part de LineageOS 24 et on n'ajoute **que** les applis retenues.
Tout le reste n'entre jamais dans la ROM : c'est plus propre, plus
léger, et ça évite les dépendances cachées.

Rappel technique : retirer une appli libère surtout du stockage.
La RAM est libérée quand on retire les **services en arrière-plan**
(Bixby, Galaxy Store, Samsung Account, Game Launcher/Booster,
SmartThings, etc.). Avec 1 Go de RAM, ce sont eux les vrais ennemis,
plus les applis qui se lancent au démarrage.

## À garder (si l'audit S23 les classe greffables)

- One UI Home (lanceur) — version **tablette** de préférence :
  donneur Galaxy Tab A11 Wi-Fi SM-X130 (EUX, `X130XXU5CZK3`,
  One UI 9.0, applis 64+32 bits), pour la grille paysage et la
  barre des tâches adaptées au format tablette
- SystemUI / panneau rapide (ou recréé, voie A)
- Paramètres
- Mes fichiers
- Galerie
- Clavier Samsung (sinon clavier AOSP/LineageOS léger)
- Horloge, Calculatrice, Calendrier, Notes (versions légères)

## À ne jamais inclure

- Game Launcher, Game Booster / Game Optimizing Service
- Bixby (tous les modules), Bixby Vision, Bixby Routines
- Galaxy Store, Samsung Account, Samsung Pass, Samsung Cloud
- SmartThings, Samsung Health, Samsung Members, Samsung Pay/Wallet
- AR Zone, Studio AR, filtres caméra Samsung, modes photo lourds
- Galaxy AI et tout module IA
- Téléphonie : Téléphone, Messages, Contacts opérateur, RIL Samsung
  (la tablette est Wi-Fi uniquement)
- Applis opérateur / CSC, applis sponsorisées, préinstallées tierces
- **Services Google : pas de GApps, pas de Play Store, pas de
  Play Services.** L'utilisateur qui les veut les installera lui-même
  à ses risques, ce n'est pas notre build par défaut.

## Règles pour chaque appli candidate

1. ABI 32 bits ou Java pur, vérifiée par l'audit, pas supposée.
2. Aucun service en arrière-plan permanent, ou service désactivable.
3. Taille raisonnable pour 8 Go de stockage et 1 Go de RAM.
4. Pas de dépendance Knox / compte Samsung / Galaxy Store.
5. Si une appli Samsung échoue à un critère, on prend l'équivalent
   LineageOS/AOSP léger et on le thème aux couleurs One UI 9.
