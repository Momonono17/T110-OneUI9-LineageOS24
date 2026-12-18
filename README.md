# T110 One UI 9 — LineageOS 24

Expérience inspirée de One UI 9, construite sur LineageOS 24, pour la
**Samsung Galaxy Tab 3 Lite 7.0 Wi-Fi (SM-T110, `goyawifi`)**.

> **Important — ce que ce projet est, et n'est pas**
>
> One UI est le framework propriétaire de Samsung : ses applications et
> bibliothèques sont fermées et compilées pour des appareils 64 bits récents.
> Elles ne peuvent pas être portées telles quelles sur le SM-T110
> (Marvell PXA986, Cortex-A9 32 bits, 1 Go de RAM).
>
> Ce projet recrée donc l'**expérience** One UI 9 — lanceur, panneau rapide,
> icônes, couleurs, sons, applications système allégées — par-dessus la base
> LineageOS 24 déjà fonctionnelle sur `goyawifi`, en restant assez léger
> pour 1 Go de RAM. Aucun fichier propriétaire Samsung n'est inclus.

## Appareil cible

| | |
|---|---|
| Modèle | Samsung Galaxy Tab 3 Lite 7.0 Wi-Fi, SM-T110 |
| Nom de code | `goyawifi` |
| SoC | Marvell PXA986, double Cortex-A9 @ 1,2 GHz, ARMv7 32 bits |
| RAM / stockage | 1 Go / 8 Go |
| GPU | Vivante GC1000 |
| Base | LineageOS 24.0 (Android 17), noyau Linux 4.19 (port samsung-goya) |

Ne flashez **jamais** ceci sur un SM-T113, SM-T116 ou Galaxy Tab 3 7.0
(T210/T211) : matériel différent, risque de brick.

## État

- [x] Base LineageOS 24 `goyawifi` identifiée (build non officielle, bêta)
- [ ] Sources complètes de la base récupérées et build reproductible
- [ ] Overlay One UI : couleurs, icônes, panneau rapide
- [ ] Lanceur et applications système allégées
- [ ] Premier ZIP flashable testé sur SM-T110
- [ ] Correctifs : VP9, split-screen, eBPF (bugs connus de la base)

## Crédits

- Jespert — LineageOS 24.0 pour `goyawifi`
- run4r.ses / équipe samsung-goya — port du noyau Linux 4.19
- jakaco — LineageOS 14.1 `goyawifi` (HALs, installateur)
- Projet LineageOS

Voir `docs/PLAN.md` pour la feuille de route et `docs/SOURCES.md` pour
les dépôts utilisés.
