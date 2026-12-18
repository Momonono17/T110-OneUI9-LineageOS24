# Debloat policy

Monika's decision (2026-12-18): remove every useless Samsung app, like
Game Launcher, to free RAM. No Google services, no other imposed services.

## Principle: allowlist, not blocklist

We do not start from the full Samsung system and remove apps. We start
from LineageOS 24 and add **only** the apps we keep. Everything else
never enters the ROM: cleaner, lighter, and no hidden dependencies.

Technical reminder: removing an app mostly frees storage. RAM is freed
by removing **background services** (Bixby, Galaxy Store, Samsung
Account, Game Launcher/Booster, SmartThings, etc.). With 1 GB of RAM,
those are the real enemy, plus apps that start at boot.

## Keep (if the donor audit classifies them as graftable)

- One UI Home (launcher) — **tablet** version preferred: donor Galaxy
  Tab A11 Wi-Fi SM-X130 (EUX, `X130XXU5CZK3`, One UI 9.0, 64+32-bit
  apps), for the landscape grid and taskbar suited to a tablet.
  The launcher is also easy to find online in a multi-arch variant:
  One UI Home **18.0.02.7** (`arm64-v8a + armeabi-v7a`, minAPI 35,
  38,215,280 bytes) was downloaded and verified on 2026-12-18: it
  really contains `lib/armeabi-v7a/` native libraries, unlike the
  arm64-only build in the S23 firmware. Pinned SHA-256:
  `a217f0d915002d558a40f858a1841a4feac0e3716b41419be5df04fc3302b6b3`.
  The build script fetches this pinned version, verifies signature and
  SHA-256, and checks the tablet layout resources before using it.
  The APK itself is never committed to this repository.
- SystemUI / quick panel (or recreated, path A)
- Settings
- My Files
- Gallery
- Samsung Keyboard (otherwise a light AOSP/LineageOS keyboard)
- Clock, Calculator, Calendar, Notes (lightweight versions)

## Never include

- Game Launcher, Game Booster / Game Optimizing Service
- Bixby (all modules), Bixby Vision, Bixby Routines
- Galaxy Store, Samsung Account, Samsung Pass, Samsung Cloud
- SmartThings, Samsung Health, Samsung Members, Samsung Pay/Wallet
- AR Zone, AR Studio, Samsung camera filters, heavy photo modes
- Galaxy AI and every AI module
- Telephony: Phone, Messages, carrier contacts, Samsung RIL
  (the tablet is Wi-Fi only)
- Carrier / CSC apps, sponsored apps, third-party preloads
- **Google services: no GApps, no Play Store, no Play Services.**
  Users who want them install them themselves at their own risk;
  they are not part of our default build.

## Rules for every candidate app

1. 32-bit ABI or pure Java, verified by the audit, not assumed.
2. No permanent background service, or a disableable one.
3. Reasonable size for 8 GB storage and 1 GB RAM.
4. No Knox / Samsung account / Galaxy Store dependency.
5. If a Samsung app fails a criterion, take the light LineageOS/AOSP
   equivalent and theme it with One UI 9 colors.

## Stripping Knox, Samsung account, and background junk

Monika's rule: Knox, Samsung account, and anything useless or running
in the background gets removed. Applied at every level:

- No Knox packages, libraries, or services in the ROM. The audit found
  Knox libraries in the donor `/system/lib` (`libknox*.so`): they stay
  out, even though they exist in 32-bit form.
- No Samsung account, no Galaxy Store, no sign-in prompts anywhere.
- No permanent background services: every kept app's services and
  boot receivers are inventoried, and useless ones are disabled at
  build time (component disabling) or the app is dropped.
- Grafted Samsung apps that merely *reference* Knox/account code get
  a **fake Knox shim**: stub APIs that answer "not available" instead
  of the real services, when the audit shows the dependency is
  optional at runtime. If an app refuses to start without
  Knox/account, it is dropped and replaced by the themed LineageOS
  equivalent. We do not ship Knox to save an app.
- Samsung Pay / Wallet and every payment or attestation app are
  excluded outright. The SM-T110 has no usable Knox e-fuse trust chain
  for them anyway (and a tripped 0x1 warranty bit would block them on
  newer devices): no fake attestation, no payment app, period.
