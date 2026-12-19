#!/sbin/sh
# Build 10: automatic normal reboot to system after a
# successful install, so nobody has to hunt for
# "Reboot system now" in recovery.
#
# Why a normal reboot matters here: this tablet's PMIC
# keeps a sticky recovery flag. Rebooting to recovery
# from software sets PM822_REBOOT_RECOVERY and S-BOOT
# can then loop recovery/Download. A normal reboot (no
# reboot command argument) makes the kernel reboot
# notifier write PM822_BOOT_BY_RECOVERY_DONE and clears
# the flag. Powering off does not clear it.
#
# This script runs at the very end of updater-script,
# after system, boot and /data are written and /data is
# unmounted. It only runs on the success path: every
# earlier failure aborts the Edify script before here.
# It drops a success marker (the ELF launcher reboots
# itself if the wizard exits first) and forks a delayed
# reboot so the tablet restarts even if nobody touches
# the done screen. 15 seconds is enough to read it.
# There is no cancel: the review screen before flashing
# is the last cancel point, by design, because a missed
# manual reboot is exactly what loops this tablet into
# Download mode.

echo ok > /tmp/t110-install-ok
sync

(
    sleep 15
    sync
    reboot 2>/dev/null
    /system/bin/reboot 2>/dev/null
    /sbin/reboot 2>/dev/null
    setprop sys.powerctl reboot 2>/dev/null
    sleep 5
    setprop sys.powerctl reboot 2>/dev/null
) > /tmp/t110-auto-reboot.log 2>&1 &

echo $! > /tmp/t110-auto-reboot.pid
exit 0
