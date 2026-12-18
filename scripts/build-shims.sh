#!/usr/bin/env bash
# Compile the fake Knox / Samsung account shims into a jar (and a
# dex jar when d8 is available).
#
# Environment variables:
#   OUT_DIR   Output directory. Default: <repo>/out
#   JAVAC     javac binary. Default: javac from PATH, then JAVA_HOME.
#   D8        d8 binary for dexing. Default: d8 from PATH, then
#             $ANDROID_SDK_ROOT/build-tools/*/d8 (newest).
#   ANDROID_JAR  Optional android.jar to compile against. The current
#             shims deliberately avoid Android APIs, so this is only
#             needed once a shim grows an Android-typed signature.
#
# Usage:
#   scripts/build-shims.sh           compile + jar (+ dex if d8 found)
#   scripts/build-shims.sh --check   verify prerequisites only
#
# No fake success: without javac this exits non-zero with a clear
# message. Without d8 the plain jar is still produced and the script
# says so; the dex step is skipped, not silently claimed.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR="$REPO_DIR/shims/src"
OUT_DIR="${OUT_DIR:-$REPO_DIR/out}"
CHECK_ONLY=0
[ "${1:-}" = "--check" ] && CHECK_ONLY=1

die() { echo "error: $*" >&2; exit 1; }
info() { echo "==> $*"; }

[ -d "$SRC_DIR" ] || die "shim sources missing: $SRC_DIR"

# --- find javac --------------------------------------------------------
JAVAC="${JAVAC:-}"
if [ -z "$JAVAC" ] && command -v javac >/dev/null 2>&1; then
    JAVAC="javac"
fi
if [ -z "$JAVAC" ] && [ -n "${JAVA_HOME:-}" ] && [ -x "$JAVA_HOME/bin/javac" ]; then
    JAVAC="$JAVA_HOME/bin/javac"
fi
[ -n "$JAVAC" ] || die "javac not found. Install a JDK (17+ recommended for Android 17 trees) or set JAVAC=/path/to/javac."

# --- find d8 (optional) ------------------------------------------------
D8="${D8:-}"
if [ -z "$D8" ] && command -v d8 >/dev/null 2>&1; then
    D8="d8"
fi
if [ -z "$D8" ] && [ -n "${ANDROID_SDK_ROOT:-}" ]; then
    D8="$(ls -d "$ANDROID_SDK_ROOT"/build-tools/*/d8 2>/dev/null | sort -V | tail -n1 || true)"
fi

if [ "$CHECK_ONLY" = "1" ]; then
    info "prerequisites OK"
    info "javac : $JAVAC ($("$JAVAC" -version 2>&1 | head -n1))"
    if [ -n "$D8" ]; then
        info "d8    : $D8"
    else
        info "d8    : not found (jar only, no dex)"
    fi
    info "sources: $SRC_DIR"
    exit 0
fi

# --- compile -----------------------------------------------------------
CLASSES_DIR="$OUT_DIR/shims/classes"
JAR_OUT="$OUT_DIR/t110-samsung-shims.jar"
mkdir -p "$CLASSES_DIR"

# Collect sources portably (no mapfile dependency on old bash).
SOURCES_FILE="$OUT_DIR/shims/sources.txt"
find "$SRC_DIR" -name '*.java' | sort > "$SOURCES_FILE"
[ -s "$SOURCES_FILE" ] || die "no .java sources under $SRC_DIR"
info "compiling $(wc -l < "$SOURCES_FILE") shim source files"

JAVAC_ARGS=(-d "$CLASSES_DIR" -source 17 -target 17 -encoding UTF-8)
if [ -n "${ANDROID_JAR:-}" ]; then
    [ -f "$ANDROID_JAR" ] || die "ANDROID_JAR set but missing: $ANDROID_JAR"
    JAVAC_ARGS+=(-classpath "$ANDROID_JAR" -bootclasspath "$ANDROID_JAR")
fi
# shellcheck disable=SC2046
"$JAVAC" "${JAVAC_ARGS[@]}" @"$SOURCES_FILE" \
    || die "javac failed; see errors above"

# --- jar ---------------------------------------------------------------
JAR_BIN="$(dirname "$(command -v "$JAVAC" || echo "$JAVAC")")/jar"
[ -x "$JAR_BIN" ] || JAR_BIN="jar"
command -v "$JAR_BIN" >/dev/null 2>&1 || [ -x "$JAR_BIN" ] \
    || die "jar tool not found next to javac or on PATH"
"$JAR_BIN" cf "$JAR_OUT" -C "$CLASSES_DIR" . \
    || die "jar packaging failed"
info "jar: $JAR_OUT ($(stat -c%s "$JAR_OUT") bytes)"

# --- dex (optional) ----------------------------------------------------
if [ -n "$D8" ]; then
    DEX_DIR="$OUT_DIR/shims/dex"
    mkdir -p "$DEX_DIR"
    "$D8" --release --output "$DEX_DIR" "$JAR_OUT" \
        || die "d8 dexing failed"
    [ -f "$DEX_DIR/classes.dex" ] || die "d8 finished but classes.dex missing"
    "$JAR_BIN" cf "$OUT_DIR/t110-samsung-shims-dex.jar" \
        -C "$DEX_DIR" classes.dex \
        || die "dex jar packaging failed"
    info "dex jar: $OUT_DIR/t110-samsung-shims-dex.jar"
else
    info "d8 not found: skipping dex step (plain jar only)."
    info "For a device-ready dex jar, install Android SDK build-tools or set D8=/path/to/d8."
fi

info "done. Shims answer 'not available' only; no service is started."
