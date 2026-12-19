# T110 Settings

Lightweight custom options menu in the spirit of UN1CA, and the
minimal fallback panel if the transplanted Samsung Settings refuses
to start. One Java activity, programmatic One UI style cards,
French and English, no background service, no external dependency.

Every switch does something real through `Settings.System/Secure/
Global`, a public manager API, or the mandatory Magisk root
(adblock hosts toggle, extended power menu). Options that need a
SystemUI/framework patch (network speed, double-tap screen off,
quick panel blur, secure-app screenshots, app downgrade) are listed
in the app as unavailable instead of getting a fake switch.

Build with `scripts/build-t110-settings.sh` (JDK 17, Android
build-tools, platform `android.jar`, AOSP testkey like the rest of
the test-keys base). Ships in the prototype module as
`system/priv-app/T110Settings/T110Settings.apk` with a priv-app
permission allowlist for `WRITE_SECURE_SETTINGS`. Untested on
hardware like everything else here.
