#!/system/bin/sh
# Verbose boot log capture, OpenCore-style: no PC needed.
#
# Started by init (system/etc/init/t110-bootlog.rc) at
# post-fs-data. Writes a bounded logcat capture to shared
# storage so it can be sent from the tablet itself:
#   /sdcard/t110-boot-logcat.txt   (current boot, rotated)
#   /sdcard/t110-boot-logcat.1.txt (previous rotation)
# Rotation is capped by logcat itself (-r 4096 -n 2, so at most
# about 8 MiB total), cheap on 1 GiB RAM and 8 GiB storage.
#
# The capture stops cleanly 120 seconds after
# sys.boot_completed=1, or after 20 minutes at the latest, so
# a bootloop or a stuck SetupWizard still leaves a full file
# behind. A dmesg snapshot and key properties are appended at
# the end. Nothing here blocks boot: the service is a oneshot
# background capture, and every step is best effort.
#
# Untested on hardware until the next flash.

OUT=/data/media/0/t110-boot-logcat.txt
ADBFILE=/data/media/0/t110-adb-wifi.txt
KMSGFILE=/data/media/0/t110-last-kmsg.txt
DEADLINE=$(( $(date +%s) + 1200 ))

# ADB over Wi-Fi, fixed port 5555, enabled early so the tablet
# is reachable even if SystemUI/SetupWizard never come up.
# Open on the local network: test use only, disable in
# T110 Settings (persist.t110.adb_wifi=0). No password or key
# is shipped; adbd authentication follows the base build.
if [ "$(getprop persist.t110.adb_wifi)" != "0" ]; then
  setprop service.adb.tcp.port 5555
  stop adbd 2>/dev/null
  start adbd 2>/dev/null
fi

adb_address() {
  ip -4 addr show wlan0 2>/dev/null \
    | sed -n 's/.*inet \([0-9.]*\)\/.*/\1/p' | head -n 1
}

# Shared storage may not be ready at post-fs-data; wait for it
# without blocking anything else (this script is background).
while [ ! -d /data/media/0 ] && [ "$(date +%s)" -lt "$DEADLINE" ]; do
  sleep 2
done
mkdir -p /data/media/0 2>/dev/null

# Rotate the previous boot's log aside, keep exactly one.
[ -f "$OUT" ] && mv -f "$OUT" "$OUT.prev" 2>/dev/null

# Previous-boot kernel crash log, if the kernel kept one:
# /proc/last_kmsg on old kernels, pstore/ramoops on 4.19.
# This is the file that names the exact crash (for example
# "Attempted to kill init") after a bootloop into Download
# mode, readable from shared storage with no PC and no ADB.
# Bounded: last 2000 lines per source. Best effort only; on
# this kernel the sources may simply not exist.
{
  echo "=== T110 previous-boot kernel log ==="
  echo "date: $(date)"
  found=0
  for src in /proc/last_kmsg /sys/fs/pstore/console-ramoops \
             /sys/fs/pstore/dmesg-ramoops-0 \
             /sys/fs/pstore/dmesg-ramoops-1; do
    if [ -r "$src" ]; then
      echo "=== $src ==="
      tail -n 2000 "$src" 2>/dev/null
      found=1
    fi
  done
  [ "$found" = "0" ] && \
    echo "no last_kmsg or pstore source readable this boot"
} > "$KMSGFILE" 2>/dev/null
chmod 0664 "$KMSGFILE" 2>/dev/null
chown 1023:1023 "$KMSGFILE" 2>/dev/null

{
  echo "=== T110 verbose boot log ==="
  echo "date: $(date)"
  getprop ro.build.fingerprint
  getprop ro.build.version.oneui
  uname -a
  echo "previous-boot kernel log: /sdcard/t110-last-kmsg.txt"
  echo "=== dmesg at capture start ==="
  dmesg 2>/dev/null | tail -n 500
  echo "=== logcat (all buffers) ==="
} > "$OUT" 2>/dev/null

# Dump what logd already buffered, then stream. logcat handles
# rotation and the size cap itself.
logcat -b all -v threadtime -r 4096 -n 2 -f "$OUT" &
LOGPID=$!

# Publish the ADB Wi-Fi address as soon as Wi-Fi has an IP:
# in the log header file, in a small standalone file, in
# logcat itself, and on the kernel console if one is bound.
(
  while [ "$(date +%s)" -lt "$DEADLINE" ]; do
    IP=$(adb_address)
    if [ -n "$IP" ]; then
      echo "adb connect $IP:5555" > "$ADBFILE"
      chmod 0664 "$ADBFILE" 2>/dev/null
      chown 1023:1023 "$ADBFILE" 2>/dev/null
      echo "=== ADB Wi-Fi: adb connect $IP:5555 ===" >> "$OUT"
      log -t t110-bootlog "ADB Wi-Fi: adb connect $IP:5555"
      echo "T110 ADB Wi-Fi: adb connect $IP:5555" > /dev/tty0 2>/dev/null
      break
    fi
    sleep 5
  done
) &

# Wi-Fi provisioning from the installer (docs/INSTALLER.md):
# /data/adb/t110-wifi.conf, mode 0600, SSID= and PSK= lines.
# The password is used once, never logged, and the file is
# deleted whether connecting worked or not.
provision_wifi() {
  CONF=/data/adb/t110-wifi.conf
  [ -f "$CONF" ] || return 0
  SSID=$(sed -n 's/^SSID=//p' "$CONF" | head -n 1)
  PSK=$(sed -n 's/^PSK=//p' "$CONF" | head -n 1)
  rm -f "$CONF"
  [ -n "$SSID" ] || return 0
  echo "=== Wi-Fi provisioning for SSID: $SSID ===" >> "$OUT"
  cmd wifi set-wifi-enabled enabled >/dev/null 2>&1
  sleep 3
  if [ -n "$PSK" ]; then
    cmd wifi connect-network "$SSID" wpa2 "$PSK" >/dev/null 2>&1
  else
    cmd wifi connect-network "$SSID" open >/dev/null 2>&1
  fi
  unset PSK
}

# Stop 120 s after boot completes, or at the deadline.
while [ "$(date +%s)" -lt "$DEADLINE" ]; do
  if [ "$(getprop sys.boot_completed)" = "1" ]; then
    provision_wifi
    sleep 120
    break
  fi
  sleep 5
done

kill "$LOGPID" 2>/dev/null
sleep 1
{
  echo "=== capture end: $(date) ==="
  echo "sys.boot_completed=$(getprop sys.boot_completed)"
  echo "=== dmesg at capture end ==="
  dmesg 2>/dev/null | tail -n 500
} >> "$OUT" 2>/dev/null

# Make the file visible to apps without a reboot.
chmod 0664 "$OUT" 2>/dev/null
chown 1023:1023 "$OUT" 2>/dev/null
exit 0
