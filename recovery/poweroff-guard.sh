#!/system/bin/sh
# PM822 power-off hook for goyawifi (SM-T110), installed as
# /system/bin/poweroff.sh in the recovery ramdisk.
#
# Power off does not clear the sticky PMIC recovery flag; only
# a reboot to the system with recovery_done does (see
# reboot-guard.sh). This hook only syncs before TWRP sets
# sys.powerctl shutdown, so the Power Off menu entry keeps its
# plain meaning. Prefer Reboot > System to leave recovery.
sync
exit 0
