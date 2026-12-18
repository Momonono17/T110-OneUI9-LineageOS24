# Galaxy S23 firmware audit (One UI 9.0)

Donor: Galaxy S23 `SM-S911B`, CSC `EUX`, firmware
`S911BXXSAGZK4/S911BOXMAGZK4/S911BXXSAGZK4/S911BXXSAGZK4`
(One UI 9.0, Android 17, SDK 37, security patch 2026-11-05).

Scope: **only the AP archive was streamed**, and only the `system`,
`system_ext`, and `product` logical partitions were extracted from it.
No BL, CP, CSC, or vendor was downloaded. No Samsung proprietary file
(APK, library, image) is stored in this repository; this document is a
text inventory only.

Status: `system` and `product` fully inventoried. `system_ext`
extraction stalled and was abandoned (see final conclusion); SystemUI
is not in `system` and is expected in `system_ext`, so it remains
unchecked.

## Headline result

`build.prop` confirms `ro.build.version.oneui=90000` and
`ro.system.product.cpu.abilist=arm64-v8a,armeabi-v7a,armeabi`, so the
device runs 32-bit third-party apps. **But Samsung's own apps in this
firmware ship `arm64-v8a` native libraries only.** The 32-bit zygote
does not come with 32-bit Samsung system apps. This confirms the
`docs/DONOR.md` analysis with direct evidence.

## Priority apps found in `system`

| App | Package | Version | APK size | Native ABIs in APK | Class |
| --- | --- | --- | ---: | --- | --- |
| One UI Home | `com.sec.android.app.launcher` | 18.0.07.53 | 62.5 MB | arm64-v8a only (1 lib) | B |
| Settings | `com.android.settings` | 17 | 118.1 MB | none (pure Java) | C |
| Gallery | `com.sec.android.gallery3d` | 15.9.01.10 | 59.9 MB | arm64-v8a only (4 libs) | B |
| My Files | `com.sec.android.app.myfiles` | 15.6.02.9 | 70.1 MB | arm64-v8a only (26 libs) | B |
| Badge Provider | `com.sec.android.provider.badge` | 2.1.00.19 | 66 KB | none (pure Java) | A |
| Samsung Keyboard | `com.samsung.android.honeyboard` | 5.9.40.75 | 134.9 MB | arm64-v8a only (46 libs) | B |
| Calendar | `com.samsung.android.calendar` | 12.8.00.67 | 54.7 MB | arm64-v8a only (3 libs) | B |
| Contacts (excluded, telephony) | `com.samsung.android.app.contacts` | 16.3.50.61 | 51.9 MB | arm64-v8a only | B, excluded |
| Phone (excluded) | `com.samsung.android.dialer` | 16.3.50.61 | 32.4 MB | arm64-v8a only | B, excluded |
| Messages (excluded) | `com.samsung.android.messaging` | 16.3.20.25 | 84.9 MB | arm64-v8a only | B, excluded |

Classes: A = 32-bit or pure Java, graftable in principle;
B = arm64 only; C = heavy Samsung framework/Knox/account dependency.

Notes:

- Settings has no native code, so architecture is not the blocker.
  The blocker is dependency weight: 118 MB, thousands of
  `com.samsung.*` / `com.sec.*` references in its dex, Knox and
  Samsung-account references. Class C under the debloat policy.
- Every priority Samsung app references Knox and Samsung account code
  in its dex (string scan), except Badge Provider. Under
  `docs/DEBLOAT.md`, that is an exclusion criterion on its own unless
  the dependency turns out to be optional at runtime.
- Sizes alone are a problem for 8 GB storage / 1 GB RAM: keyboard
  135 MB, Settings 118 MB, My Files 70 MB, launcher 62 MB.
- Precompiled code is `oat/arm64` only, as expected.

## DeX components in `system`

No standalone DeX Home / DeX launcher app was found in `system`
`app/` or `priv-app/`. The only DeX-adjacent package present is:

| Package | Path | Version | Size | ABIs |
| --- | --- | --- | ---: | --- |
| `com.samsung.android.mdx.kit` | `system/app/MdxKitService` | 4.6.11.16 | 2.6 MB | arm64-v8a only |

This supports the conclusion that DeX on One UI 9 is integrated into
SystemUI/framework rather than shipped as a portable standalone app.
`product`/`system_ext` still need the same check before this is final.

## 32-bit Samsung libraries in `/system/lib`

`/system/lib` holds 796 libraries vs 1302 in `/system/lib64`, and many
are Samsung's own, not just AOSP: camera (`*.camera.samsung.so`),
media (`*.media.samsung.so`, `libsecrecorder*.so`), Knox
(`libknox_filemanager.so`, `libknoxnative_shared.so`), `libsec_sem*.so`,
`libsecnativefeature.so`, `vendor.samsung.hardware.*` HAL interfaces,
and more. So reusable 32-bit Samsung native libraries do exist at the
system level, even though the apps above do not bundle 32-bit code.
Per-candidate library lists and ARMv8-instruction checks follow in the
full inventory section.

## What this means for the SM-T110

- Direct grafting of S23 Samsung apps onto the 32-bit SM-T110 is
  blocked by ABI for launcher, Gallery, My Files, keyboard, Calendar.
- The tablet launcher must come from a tablet donor (Tab A11 audit,
  separate section) or from a multi-arch variant, and even then the
  Knox/account dependency and size criteria apply.
- Settings is architecture-neutral but dependency-heavy; a themed
  LineageOS Settings is the realistic path unless shims prove cheap.
- Badge Provider is the only clean class A item so far, and it is
  useless without the launcher.

## Full `system` inventory statistics

365 APKs in `system/app` + `system/priv-app`: 205 pure Java,
153 arm64-only, 7 multi-arch with `armeabi-v7a`. Of 265
`com.samsung.*` / `com.sec.*` packages: 146 arm64-only, 115 pure Java,
4 with a 32-bit variant, and none of those 4 is on the whitelist
(they are billing, interpreter, Wi-Fi calling, and a scanner).
No whitelist app ships a 32-bit variant in this firmware.

`product` contains Google apps only (Chrome, Gmail, Maps, YouTube,
GmsCore, Play Store, etc.): no Samsung clock, calculator, notes, or
DeX package there, and everything in it is excluded by the debloat
policy anyway. Clock/Calculator/Notes/SystemUI were not in `system`
or `product`; `system_ext` check pending at time of writing.

## Background services and Knox/account dependency

Manifest-declared components for the priority apps (services /
receivers / boot-completed receivers):

| App | Services | Receivers | Boot receivers | Knox/account permissions |
| --- | ---: | ---: | ---: | --- |
| One UI Home | 15 | 33 | 1 (WorkManager) | yes |
| Settings | 39 | 84 | 20 | yes |
| Gallery | 30 | 17 | 1 (WorkManager) | yes (cloud sync) |
| My Files | 12 | 27 | 3 | yes (Knox bridge) |
| Samsung Keyboard | 9 | 13 | 0 | yes (cloud sync) |
| Calendar | 21 | 52 | 4 | yes (cloud sync) |
| Badge Provider | 0 | 2 | 0 | no |
| MDX Kit (DeX-adjacent) | 3 | 2 | 1 | no |
| Link to Windows (`com.samsung.android.mdx`) | 13 | 10 | 2 | no |

Assessment: the Knox/account references in launcher, Gallery, My
Files, keyboard, and Calendar look like feature-level integrations
(cloud backup/sync, Secure Folder file operations, account info),
declared as permissions rather than hard `uses-library` requirements.
No priority app declares a Knox `uses-library`; My Files and keyboard
do declare Samsung framework libraries (`com.samsung.android.spensdk.framework-v1`,
`SmpsManager`, `handwriting`). So Knox/account is probably optional at
startup for these apps, but this cannot be proven without running
them, and the ABI blocker makes the question moot for the S23 builds.
Settings is different: 39 services, 20 boot receivers, and deep
framework integration make it a background-heavy, framework-bound
component, not a graftable app. Under the debloat policy (no Knox, no
Samsung account, no permanent background services), every priority
Samsung app except Badge Provider fails at least one criterion even
before the ABI check.

## 32-bit native libraries: reusable, but ARMv8-compiled

`/system/lib` (186 MB, 796 libs) vs `/system/lib64` (1.7 GB, 1302
libs). Samsung 32-bit libraries exist in quantity (camera, media,
Knox, `libsec_*`, HAL interfaces), so "the libraries" are present in
32-bit form at system level. However, sampled Samsung 32-bit libs
(`libsecnativefeature.so`, `libsecrecorder.so`,
`libknoxnative_shared.so`, `libsamsungvad.so`) carry ELF attributes
`Tag_CPU_arch: v8`, `FP for ARMv8`, `NEON for ARMv8.1`: they are
compiled for ARMv8-class CPUs. The SM-T110 Cortex-A9 is ARMv7; any
ARMv8 instruction in a hot path (hardware division, VFPv4, newer NEON)
will fault without kernel instruction emulation. Reusing these libs
is therefore not plug-and-play even where the ABI matches.

## Tablet launcher donor (Tab A11) — status

The launcher must come from a tablet, not the S23. Donor identified:
Galaxy Tab A11 Wi-Fi `SM-X130`, CSC `EUX`, firmware
`X130XXU5CZK3/X130OXM5CZK3/X130XXU5CZK3/X130XXU5CZK3` (One UI 9.0 /
Android 17, verified against Samsung's update server). Its `super`
layout: `system` 5.06 GiB, `product` 2.25 GiB, `system_ext` 285 MiB,
`vendor` 924 MiB. A targeted `--path` extraction of the launcher APK
(`system/priv-app/TouchWizHome_2017/`, the path used on the S23) was
attempted; see the audit log for the outcome. If it did not complete,
the S23-vs-Tab-A11 launcher comparison (version, size, ABI, tablet
resources such as taskbar and landscape grid, dependencies) remains
to be done, ideally from the Tab A11 `system` partition only.

## Final conclusion

1. **The S23 does not provide 32-bit Samsung apps.** Despite
   `zygote64_32` and a 32-bit abilist, every whitelist Samsung app in
   the One UI 9.0 firmware is arm64-only or, for Settings, pure Java
   but framework-bound. Classes: 1 A (Badge Provider, trivial),
   6 B among the priority set (launcher, Gallery, My Files, keyboard,
   Calendar, plus telephony apps), 1 C (Settings).
2. **Debloat criteria fail independently of ABI.** Knox/Samsung-account
   integrations and background services are present in every priority
   app except Badge Provider. They look feature-level rather than
   startup-blocking, but they violate the whitelist policy as-is.
3. **32-bit Samsung libraries exist but are ARMv8-compiled.** Reuse on
   the Cortex-A9 would need instruction emulation and per-library
   testing; they are not a shortcut.
4. **No standalone DeX app exists in `system` or `product`.** Only
   `com.samsung.android.mdx.kit` and Link to Windows
   (`com.samsung.android.mdx`), both arm64-only. DeX is integrated
   into SystemUI/framework; porting "the DeX app" is not an option.
5. **Realistic path:** LineageOS 24 base, recreated One UI 9
   experience (launcher, quick panel, Settings theme) built light for
   1 GB RAM. For the launcher specifically, a genuine Samsung option
   exists online: One UI Home is published in a multi-arch variant
   (`arm64-v8a + armeabi-v7a`, e.g. 18.0.02.7), unlike the arm64-only
   build inside the S23 firmware. That variant, pinned and verified by
   signature/SHA-256 at build time, is the preferred launcher source,
   subject to tablet-layout and dependency checks.

Scope reminder: only the AP archive was streamed; only `system` and
`product` were fully extracted and inventoried. `system_ext`
extraction stalled (0-byte output while re-streaming the AP) and was
abandoned; SystemUI, Clock, Calculator, and Notes therefore remain
unchecked, most likely in `system_ext`. No BL/CP/CSC/vendor was ever
downloaded, and no Samsung file is in this repository.

Update: the Tab A11 targeted `--path` extraction timed out after
240 s (426 MiB downloaded, only 68 MiB of 7.65 GiB decoded): path
extraction streams the whole `super` image in order, so it is not a
shortcut. The Tab A11 launcher comparison remains to be done from a
full `system` partition extraction (5.06 GiB) when time allows.
