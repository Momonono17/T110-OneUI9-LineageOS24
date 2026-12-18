# Sources et dépôts de base

## Base LineageOS 24 (SM-T110)

- Fil XDA — LineageOS 24.0 non officielle pour SM-T110/T111/T210/T211,
  build `goyawifi-lineageos24-beta3.zip` :
  https://xdaforums.com/t/rom-unofficial-shared-lineageos-24-0-for-the-samsung-galaxy-tab-3-lite-7-0-sm-t110-sm-t111-sm-t210-sm-t211.4811602/
- Noyau : https://github.com/samsung-goya/android_kernel_samsung_goyawifi
  (branche `ack-linux-4.19`)

## Équipe samsung-goya

- Vendor (blobs) : https://github.com/samsung-goya/android_vendor_samsung_goyawifi
  (branche `lineage-16.0`)
- Hardware Marvell : https://github.com/samsung-goya/android_hardware_marvell_pxa-common
  (branche `lineage-16.0`)
- TWRP : https://github.com/samsung-goya/twrp_device_samsung_goyawifi

## Bases plus anciennes (référence HALs)

- LineageOS 14.1 : https://github.com/jakaco/lineageos-14.1-goyawifi
- LineageOS 15.1 (port) : https://github.com/a3v9/lineageos-15.1-goyawifi-port

## Dépôts de Momonono17 déjà accessibles

- `T110-ONEUI-2.0-PORT` — tentative One UI précédente (LICENSE uniquement)
- `T110-Compiler` — vide pour le moment
- `ios-port-pxa986`, `Marvell-PXA968-Driver-Wifi-Windows` — travaux PXA986

## À récupérer en priorité

1. Le ZIP `src` du fil XDA LineageOS 24 (sources du build bêta).
2. Le device tree exact utilisé pour ce build, s'il est publié.
3. Le recovery recommandé (Lineage Recovery ou TWRP 3.7.0 f2fs).
