#!/system/bin/sh
# PM822 reboot guard for goyawifi (SM-T110).
#
# Installed in the recovery ramdisk under every reboot hook name
# TWRP checks before rebooting (rebootsystem.sh,
# rebootrecovery.sh, rebootbootloader.sh, rebootdownload.sh,
# rebootedl.sh). TWRP runs the hook through
# TWFunc::check_and_run_script and only afterwards sets
# sys.powerctl itself, so this script starts the one safe
# reboot first and then holds the caller while init shuts down.
#
# On this tablet a software reboot to recovery writes 0x06 to
# PMIC register 0xef and S-BOOT latches a sticky recovery state
# that loops into recovery/Download. The explicit
# recovery_done command writes 0x0c and clears it. Every reboot
# leaving this recovery therefore goes to the system with
# recovery_done, whatever target was requested. Enter recovery
# again with the hardware keys (Volume Up + Home + Power).
sync
setprop sys.powerctl reboot,recovery_done
sleep 10
# If the first request was somehow dropped, ask once more.
# During a shutdown already in progress init ignores it.
setprop sys.powerctl reboot,recovery_done
sleep 20
exit 0
