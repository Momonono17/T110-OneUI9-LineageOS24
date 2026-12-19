#!/bin/sh
# Build T110 Settings (t110-settings/) into a signed APK.
#
# Toolchain is passed in, nothing is downloaded here:
#   JDK_HOME     JDK 17 home (javac)
#   BUILD_TOOLS  Android build-tools dir (aapt2, d8, zipalign, apksigner)
#   ANDROID_JAR  platform android.jar to compile against
#   TESTKEY_DIR  dir holding testkey.pk8 + testkey.x509.pem
#                (the base is test-keys, like SystemUI/Settings)
#   OUT_DIR      output directory (default: out/)
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
SRC="$ROOT/t110-settings"
OUT_DIR=${OUT_DIR:-"$ROOT/out"}
: "${JDK_HOME:?set JDK_HOME}"
: "${BUILD_TOOLS:?set BUILD_TOOLS}"
: "${ANDROID_JAR:?set ANDROID_JAR}"
: "${TESTKEY_DIR:?set TESTKEY_DIR}"

export PATH="$JDK_HOME/bin:$PATH" # d8/apksigner wrappers call java
mkdir -p "$OUT_DIR/work/classes" "$OUT_DIR/work/dex"

# Resources/manifest only: the UI is programmatic, no res/ tree.
"$BUILD_TOOLS/aapt2" link \
    -I "$ANDROID_JAR" \
    --manifest "$SRC/AndroidManifest.xml" \
    --min-sdk-version 31 --target-sdk-version 35 \
    -o "$OUT_DIR/work/base.apk"

"$JDK_HOME/bin/javac" -encoding UTF-8 -source 8 -target 8 \
    -cp "$ANDROID_JAR" \
    -d "$OUT_DIR/work/classes" \
    "$SRC/src/org/t110/settings/MainActivity.java"

"$BUILD_TOOLS/d8" --min-api 31 --lib "$ANDROID_JAR" \
    --output "$OUT_DIR/work/dex" \
    "$OUT_DIR/work/classes/org/t110/settings/"*.class

cp "$OUT_DIR/work/base.apk" "$OUT_DIR/work/unsigned.apk"
cd "$OUT_DIR/work/dex"
zip -q -X ../unsigned.apk classes.dex
cd "$ROOT"

"$BUILD_TOOLS/zipalign" -f 4 \
    "$OUT_DIR/work/unsigned.apk" "$OUT_DIR/work/aligned.apk"
"$BUILD_TOOLS/apksigner" sign \
    --key "$TESTKEY_DIR/testkey.pk8" \
    --cert "$TESTKEY_DIR/testkey.x509.pem" \
    --out "$OUT_DIR/T110Settings.apk" \
    "$OUT_DIR/work/aligned.apk"
"$BUILD_TOOLS/apksigner" verify "$OUT_DIR/T110Settings.apk"

ls -l "$OUT_DIR/T110Settings.apk"
sha256sum "$OUT_DIR/T110Settings.apk"
