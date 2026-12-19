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
