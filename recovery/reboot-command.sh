#!/system/bin/sh
# PM822-safe replacement for /system/bin/reboot in recovery.
#
# A software reboot to recovery/download/bootloader sets the
# sticky PMIC flag on goyawifi and can trap the tablet in a
# recovery/Download loop, so those targets are refused here.
# A plain reboot goes to the system with the explicit
# recovery_done command, which clears the flag. Enter recovery
# with the hardware keys (Volume Up + Home + Power).
case "$1" in
    ""|system|recovery_done)
        sync
        setprop sys.powerctl reboot,recovery_done
        ;;
    -p|--poweroff|poweroff)
        echo "reboot: power off does not clear the PMIC recovery flag;"
        echo "reboot: prefer a plain reboot to the system."
        sync
        setprop sys.powerctl shutdown,
        ;;
    recovery|download|bootloader|fastboot|edl)
        echo "reboot: software reboot to $1 is disabled on goyawifi"
        echo "reboot: it sets the sticky PMIC recovery flag."
        echo "reboot: use the hardware keys for recovery, or run a"
        echo "reboot: plain reboot to go to the system."
        exit 1
        ;;
    *)
        echo "usage: reboot [system|poweroff]" >&2
        exit 1
        ;;
esac
exit 0
