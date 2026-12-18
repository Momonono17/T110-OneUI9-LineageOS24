# Sources and base repositories

## LineageOS 24 base (SM-T110)

- XDA thread — unofficial LineageOS 24.0 for SM-T110/T111/T210/T211,
  build `goyawifi-lineageos24-beta3.zip`:
  https://xdaforums.com/t/rom-unofficial-shared-lineageos-24-0-for-the-samsung-galaxy-tab-3-lite-7-0-sm-t110-sm-t111-sm-t210-sm-t211.4811602/
- Kernel: https://github.com/samsung-goya/android_kernel_samsung_goyawifi
  (branch `ack-linux-4.19`)

## samsung-goya team

- Vendor (blobs): https://github.com/samsung-goya/android_vendor_samsung_goyawifi
  (branch `lineage-16.0`)
- Marvell hardware: https://github.com/samsung-goya/android_hardware_marvell_pxa-common
  (branch `lineage-16.0`)
- TWRP: https://github.com/samsung-goya/twrp_device_samsung_goyawifi
- QEMU emulator: https://github.com/samsung-goya/qemu-goyawifi

## Older bases (HAL reference)

- LineageOS 14.1: https://github.com/jakaco/lineageos-14.1-goyawifi
- LineageOS 15.1 (port): https://github.com/a3v9/lineageos-15.1-goyawifi-port

## Donor firmware (audit only, never redistributed)

- Galaxy S23 SM-S911B (EUX), One UI 9.0: `S911BXXSAGZK4`
- Galaxy Tab A11 Wi-Fi SM-X130 (EUX), One UI 9.0: `X130XXU5CZK3`
  (tablet launcher donor; 64-bit + 32-bit apps)

## Momonono17 repositories already accessible

- `T110-ONEUI-2.0-PORT` — previous One UI attempt (LICENSE only)
- `T110-Compiler` — empty for now
- `ios-port-pxa986`, `Marvell-PXA968-Driver-Wifi-Windows` — PXA986 work

## To recover first

1. The `src` ZIP from the LineageOS 24 XDA thread (beta build sources).
2. The exact device tree used for that build, if published.
3. The recommended recovery (Lineage Recovery or TWRP 3.7.0 with f2fs).
