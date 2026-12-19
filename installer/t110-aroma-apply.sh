#!/sbin/sh
# Apply AROMA choices from /tmp/aroma/*.prop while /data is
# mounted by updater-script. Reads the Wi-Fi password from
# wifi.prop only; it is never echoed, logged or passed as an
# argument. Writes /data/adb/t110-wifi.conf mode 0600 for the
# first-boot provisioning in t110-bootlog.sh, which deletes it.
set -u

AROMA_TMP="${AROMA_TMP:-/tmp/aroma}"
INSTALL_WIPE_PROP="$AROMA_TMP/install-wipe.prop"
INSTALL_EXTRA_PROP="$AROMA_TMP/install-extra.prop"
WIFI_PROP="$AROMA_TMP/wifi.prop"
CONF=/data/adb/t110-wifi.conf

grep -q " /data " /proc/mounts || {
  echo "t110-aroma: /data is not mounted" >&2
  exit 1
}

prop() {
  # prop <file> <key>: value after the first '=', or empty.
  [ -f "$1" ] || return 0
  sed -n "s/^$2=//p" "$1" | head -n 1
}

WIPE="$(prop "$INSTALL_WIPE_PROP" wipe)"
WIFI="$(prop "$INSTALL_EXTRA_PROP" wifi)"
SSID="$(prop "$WIFI_PROP" ssid)"
PSK="$(prop "$WIFI_PROP" psk)"

if [ "$WIPE" = "wipe" ]; then
  # Factory-reset style wipe keeping internal storage. The ZIP
  # itself may live in /data/media, so media is never touched.
  for entry in /data/* /data/.[!.]*; do
    [ -e "$entry" ] || continue
    case "$entry" in
      /data/media) continue ;;
    esac
    rm -rf "$entry"
  done
  echo "t110-aroma: data wiped, internal storage kept"
fi

# A skipped Wi-Fi step must not leave a stale config behind.
rm -f "$CONF"
if [ "$WIFI" = "1" ] && [ -n "$SSID" ]; then
  mkdir -p /data/adb
  umask 077
  {
    printf 'SSID=%s\n' "$SSID"
    printf 'PSK=%s\n' "$PSK"
  } > "$CONF"
  chmod 0600 "$CONF"
  chown 0:0 "$CONF" 2>/dev/null || true
  echo "t110-aroma: Wi-Fi provisioning written for SSID: $SSID"
fi
unset PSK
exit 0
