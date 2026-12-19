# Samsung Settings (One UI 9.0) integration

## Pinned donor

- Package: `com.android.settings`, version name 17, version code 37
- Source: Galaxy S23 donor `system/priv-app/SecSettings/SecSettings.apk`
- Size: 118,071,352 bytes, pure Java (4 dex, no native libraries)
- SHA-256:
  `f114fab8da63ca3a97f880e64ff464475e1c38e350b184abcad7445876083a09`
- minSdk = targetSdk = compileSdk 37 (Android 17), same generation
  as the LineageOS 24 base. `sharedUserId=android.uid.system`,
  `coreApp=true`, Samsung platform signature.
- The APK itself is never committed. `scripts/prepare-settings.py`
  verifies the pin locally and produces the prepared APK.

## Audit numbers (measured)

- 735 activities, 39 services, 84 receivers, 32 providers,
  32 activity aliases; 246 requested permissions.
- External Samsung class references: only **123** (SystemUI had
  229). The APK defines most of its Samsung classes itself.
  18 referenced Knox classes are excluded by the debloat policy;
  11 Bluetooth cast / LE Broadcast classes exist in no donor jar
  and will fail with `NoClassDefFoundError` if those Bluetooth
  settings paths are touched. Samsung account is reached by
  intent, not by direct class reference.
- `org.apache.http.legacy` is a required uses-library; the base
  provides `/system/framework/org.apache.http.legacy.jar`
  (verified in the base system image).

## Integration into the prototype (2026-12-19)

Done for real, by `scripts/prepare-settings.py` plus
`scripts/pack-prototype.py --settings-dir`. Untested on hardware.

### Resource trimming

aapt2 optimize with the config filter keeping French and English
locales (`fr`, `fr-rCA`, `en`, `en-rGB`, `en-rUS`) plus every
non-locale configuration, tablet configs included (`sw600dp`,
`w600dp`, `land`, `night`), target densities mdpi/hdpi:
118,071,352 -> **60,672,584 bytes** before re-signing
(286 configurations in the donor). Other system languages fall
back to English inside Settings. The `-c` filter is mandatory:
without it aapt2 optimize inflates the APK instead.

### Framework subset, merged with SystemUI

The subset seed is the union of the SystemUI and Settings
external Samsung references (244 seed classes after Knox/account
exclusion), closure extracted from the donor framework with
baksmali/smali, same method as `docs/SYSTEMUI.md`:
**1,917 closure classes** (1,686 SystemUI + 231 Settings-only),
merged subset jar 1,533,811 bytes. It replaces the SystemUI-only
subset jar in the module, so one shared library serves both
components. Fake Knox / Samsung account shims are reused as-is.

### Manifest patch, re-signing, allowlist

- Binary manifest patched and verified with aapt2:
  `<uses-library>` entries for the subset/shim shared libraries,
  `android:enabled=false` on **70 debloat components**
  (50 activities, 7 services, 11 receivers, 2 providers):
  Knox/enterprise services and receivers, telephony/SIM/satellite,
  Bixby including its 2 providers, DeX, cover screen, SCPM,
  retail mode, payment, game controller, Samsung account receiver.
  Knox lock-screen bridge activities are deliberately kept
  enabled; disabling them in bulk can break PIN creation.
- Re-signed APK Signature Scheme v3, verified with apksigner:
  prepared APK **59,725,989 bytes**. Signing key, honestly: the
  base is a test-keys build, so joining `android.uid.system`
  requires the public AOSP testkey today, like SystemUI. The
  prepare script takes the platform key as an argument for the
  switch to the ROM release key. The testkey gives no
  authenticity guarantee.
- Priv-app permission allowlist: **231 of 246** requested
  permissions. Excluded: 4 Knox, 1 Samsung account, 2 wallet/pay,
  1 game mode, 7 telephony/SIM/satellite.

### Placement and plan B

The APK overlays the base Settings at its exact location,
`system_ext/priv-app/Settings/Settings.apk` (verified in the base
EROFS system image), so there is one `com.android.settings`
package, not two. The LineageOS Settings APK is only overlaid,
never modified: if Samsung Settings crash-loops, disabling the
module from recovery restores LineageOS Settings with Wi-Fi,
display and app settings. A minimal in-ROM fallback (T110
Settings plus essential panels) remains planned in `PLAN.md`
before any release claim, because a broken Settings otherwise
leaves the tablet without settings access.

### Still broken or unknown

- Excluded Knox classes and the 11 Bluetooth classes in no donor
  jar: `NoClassDefFoundError` if those paths run.
- Samsung-modified `android.*` hidden methods missing from the
  LineageOS framework: `NoSuchMethodError` expected somewhere
  across 735 activities, found screen by screen via logcat.
- Screens for absent hardware (SIM, satellite, S Pen, cover,
  fingerprint) may crash when opened; component-disable as found.
- RAM: 59.7 MB APK before oat, 30.5 MB dex. Settings is not
  resident like SystemUI, but opening it on 1 GB RAM is unmeasured.
- SELinux is permissive in the base; an enforcing build will need
  file contexts for the overlaid APK.

Nothing here promises it starts. No tablet, no test, no boot claim.
