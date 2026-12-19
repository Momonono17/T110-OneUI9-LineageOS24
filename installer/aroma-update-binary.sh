#!/system/bin/sh
# T110 AROMA launcher: fix the wizard orientation before
# the engine starts, then hand over to the official
# AROMA-Next engine shipped in this ZIP as
# update-binary-engine.
#
# Why: ANI has no aroma-config key for the initial
# rotation. Its compiled-in default is 0 degrees, the
# goyawifi panel's native 1024x600 landscape, which is
# sideways when the tablet is held in portrait. The
# engine does load a persisted .aroma-next.conf at
# startup, first match wins in this order:
#   /sdcard/.aroma-next.conf
#   /data/media/0/.aroma-next.conf
#   /data/adb/.aroma-next.conf
# Writing touch_rot=270 to the first candidate therefore
# starts the wizard upright in logical 600x1024 portrait
# (home button at the bottom), display and touch rotated
# together, with no button combo. Existing preferences
# are preserved except any stale touch_rot line.
#
# Recovery passes: $1 version, $2 output fd, $3 ZIP path
# (sideload and SD-card paths both arrive in $3).

ZIP="$3"
TMP_CONF="/tmp/.aroma-next.conf.t110"

mkdir -p /sdcard /tmp 2>/dev/null
: > "$TMP_CONF"
for src in /sdcard/.aroma-next.conf \
           /data/media/0/.aroma-next.conf \
           /data/adb/.aroma-next.conf; do
  if [ -f "$src" ]; then
    grep -v '^touch_rot=' "$src" > "$TMP_CONF" 2>/dev/null
    break
  fi
done
printf 'touch_rot=270\n' >> "$TMP_CONF"
cat "$TMP_CONF" > /sdcard/.aroma-next.conf 2>/dev/null || \
  cat "$TMP_CONF" > /data/media/0/.aroma-next.conf 2>/dev/null || \
  cat "$TMP_CONF" > /data/adb/.aroma-next.conf 2>/dev/null

if unzip -p "$ZIP" \
     META-INF/com/google/android/update-binary-engine \
     > /tmp/aroma-engine 2>/dev/null && \
   [ -s /tmp/aroma-engine ]; then
  chmod 755 /tmp/aroma-engine
  exec /tmp/aroma-engine "$@"
fi

# Engine extraction failed: fall back to the text
# installer so the flash can still proceed.
if unzip -p "$ZIP" \
     META-INF/com/google/android/update-binary-installer \
     > /tmp/aroma-installer 2>/dev/null && \
   [ -s /tmp/aroma-installer ]; then
  chmod 755 /tmp/aroma-installer
  exec /tmp/aroma-installer "$@"
fi

exit 1
