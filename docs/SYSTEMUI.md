# Samsung SystemUI candidate audit

## Pinned candidate

- Package: `com.android.systemui`, version name 16, version code 36
- Source: APKMirror Samsung System UI 16 variant, 31 October 2025
- Size: 53,806,183 bytes
- SHA-256: `e7cdb3588c7565739c3982de3ba79260b140ee637c592d0b73c3b17c743ac2b8`
- The APK itself is never committed. The build fetches the pinned file
  locally and verifies the hash before use.

## Audit results

- **Noarch confirmed.** The APK contains no `lib/` directory and no `.so`
  file anywhere. Four dex files, about 38 MB of bytecode, plus
  `resources.arsc` at 6.8 MB. There is no native ABI problem on the
  32-bit Cortex-A9.
- minSdk 36, targetSdk 36, compileSdk 36 (Android 16). The base is
  LineageOS 24 / Android 17, so the candidate is one Android generation
  behind the base.
- `sharedUserId=android.uid.systemui` and `coreApp=true`. The signing
  certificate is Samsung's (`android.os@samsung.com`, SHA-256
  `34df0e7a9f1cf1892e45c056b4973cd81ccf148a4050d11aea4ac5a65f900a42`).
  Joining `android.uid.systemui` on this ROM requires re-signing with
  the ROM platform key, the same condition as Samsung Settings.
- Declared components: 66 activities, 41 services, 21 receivers,
  15 providers. Services include Doze/AOD, edge lighting, cover
  launcher, wallet contextual locations and screenshot helpers, several
  of which conflict with the debloat policy and must be disabled by
  component or dropped.
- 349 requested permissions, 127 of them Samsung-specific, including
  Knox security and audit-log permissions and the Samsung account
  manager permission. A priv-app permission allowlist is required.
- Only two `uses-library` entries, both optional AndroidX window
  libraries. The real dependency surface is in the dex: about 2,844
  distinct `com/samsung/...` class references and 425 `com/sec/...`
  references, with roughly 1,842 `knox` string occurrences and
  SemFloatingFeature references. This is a framework-bound component,
  not a standalone app.

## Verdict

Not integrable as-is. The architecture question is settled in its
favor: pure Java, no native code, correct package name to replace the
LineageOS SystemUI in priv-app through the prototype module. The
blocking work is framework compatibility, in the libraries-first
order already chosen:

1. Land the Samsung framework jars the dex actually references, plus
   the fake Knox and Samsung account shims answering "not available".
2. Re-sign with the ROM platform key and ship the priv-app permission
   allowlist, or `android.uid.systemui` is refused and the package
   will not install as a system component.
3. Disable debloat-conflicting services by component (AOD, edge
   lighting, cover, wallet, screenshot helpers) before first boot.
4. Expect hidden-API breakage from Android 16 to 17 in status bar,
   keyguard and quick settings paths; each breakage is a shim or a
   patched call site, found by logcat on a real device or emulator.
5. Size is acceptable for 8 GB storage at 51 MB before oat, but RAM
   cost on 1 GB is unmeasured; SystemUI is always resident, so this is
   the single riskiest component for memory.

Until a real SM-T110 or a working emulator boots it, this candidate is
pinned and audited only. Nothing here promises it starts.

## Integration into the prototype (2026-12-19)

Done for real, by `scripts/prepare-systemui.py` plus
`scripts/pack-prototype.py --systemui-dir`. Untested on hardware.

### Measured dependency surface

- The APK defines most of its Samsung classes itself. External
  `com/samsung` + `com/sec` type references: **229**.
- 214 of them live in the donor `framework.jar` (54,713,428 bytes,
  SHA-256
  `cb059f15fe69db469804f1b872351999722869d8eacddcd8167656339db4fd02`),
  3 in `sprengine.jar` (130,861 bytes, SHA-256
  `8f63ebf75d366fd3e5e184a51b6b0910bee32ee3392f967bca7a7330a87fc57e`),
  1 in `semextendedformat.jar` (98,060 bytes, SHA-256
  `a7a7f8479047966d041cff982ba89c6a6cab4ecbbabd61fa8669bf58157536b2`),
  and 15 are in no donor jar (Samsung Bluetooth cast, desktop
  SystemUI binder, Knox ZT service): those paths will fail if
  touched.
- The whole donor `framework.jar` is never shipped. The prepare
  script extracts the referenced classes plus their closure inside
  the donor framework (baksmali/smali), excluding Knox and Samsung
  account classes per the debloat policy: seed 193 classes,
  closure **1,686 classes**, subset jar 1,409,798 bytes. R8 was
  tried first and did not shrink the dex input, hence smali
  extraction.
- Fake Knox / Samsung account shims are compiled and dexed
  (`scripts/build-shims.sh`, 5 source files, dex jar 1,883 bytes).
  Their surface is minimal; they do not cover the excluded Knox
  framework classes SystemUI references.

### How it reaches SystemUI

The boot classpath is read before Magisk magic-mount runs, so the
jars are declared as **shared libraries**
(`system/etc/permissions/t110-samsung-libraries.xml`) and the
patched manifest gains `<uses-library>` entries for
`t110.samsung.framework` (subset), `t110.samsung.sprengine`,
`t110.samsung.semextendedformat` and `t110.samsung.shims`
(all `required=false`, so a missing library cannot block install).
The APK overlays the base SystemUI at its exact location,
`system_ext/priv-app/SystemUI/SystemUI.apk`, so there is one
`com.android.systemui` package, not two. The priv-app permission
allowlist (342 of 349 requested permissions; Knox, Samsung
account, wallet/payment and Bixby permissions excluded) ships in
`system_ext/etc/permissions/`.

### Manifest patch and re-signing

- Binary manifest patched in place and verified with `aapt2`:
  4 `<uses-library>` entries added, `android:enabled=false` set on
  23 debloat components (wallet, edge lighting, cover and cover
  launcher, Doze/AOD, screenshot app clips, low-light clock), so
  they never start, before first boot.
- Per-entry ZIP compression preserved (dex and `resources.arsc`
  stay stored for mmap), zipaligned, re-signed APK Signature
  Scheme v3 and verified with `apksigner`. Prepared APK:
  52,753,747 bytes.
- Signing key, honestly: the current base is a test-keys build, so
  its platform certificate is the public AOSP testkey
  (SHA-256 `a40da80a…bf5dc`), and joining `android.uid.systemui`
  requires that certificate today. The prepared APK is therefore
  signed with the testkey, like every platform app in the base.
  When the base moves to the ROM release key, SystemUI must be
  re-signed with it; the prepare script takes the platform key as
  an argument for exactly that switch. The testkey gives no
  authenticity guarantee.

### Still broken or unknown

- Excluded Knox/account framework classes and the 15 classes in no
  donor jar: `NoClassDefFoundError` if those code paths run.
- Samsung-modified `android.*` hidden methods the subset or
  SystemUI call do not exist in the LineageOS framework:
  `NoSuchMethodError` is expected somewhere in status bar,
  keyguard or quick settings; each one is a shim or a patched
  call site, found by logcat on a real device.
- Android 16 SystemUI on the Android 17 base: hidden-API breakage
  unmeasured.
- RAM: SystemUI is always resident, the APK is 52.8 MB before oat,
  plus a 4.3 MB subset dex. On 1 GB this is the single riskiest
  component for memory and bootloop. If it crash-loops, the module
  can be disabled from recovery and the LineageOS SystemUI returns,
  because the base APK is only overlaid, never modified.
- SELinux is permissive in the base; a enforcing build will need
  file contexts for the overlaid APK and jars.

Nothing here promises it starts. No tablet, no test, no boot claim.
