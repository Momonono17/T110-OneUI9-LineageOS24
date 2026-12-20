#!/sbin/sh
# Success marker for the graphical installer.
#
# Why the reboot command matters here: this tablet's
# PMIC keeps a sticky recovery flag. Rebooting to
# recovery from software sets PM822_REBOOT_RECOVERY
# (0x06) and S-BOOT can then loop recovery/Download.
# The 4.19 kernel reboot notifier clears it only when
# it writes PM822_BOOT_BY_RECOVERY_DONE (0x0c), for a
# normal reboot or the explicit "recovery_done"
# command. Powering off writes 0xa0 and does not clear
# it.
#
# Build 14 leaves the reboot itself to the wizard,
# which issues LINUX_REBOOT_CMD_RESTART2 with
# "recovery_done" after its 15-second countdown (or
# immediately on Power/Volume-/touch). This script no
# longer forks a second delayed shell reboot: two
# racing reboot paths made it impossible to prove
# which command reached the kernel notifier. It only
# records that the updater-script reached the success
# path, after system, boot and /data were written.
# Every earlier failure aborts Edify before here.

echo ok > /tmp/t110-install-ok
sync
exit 0
