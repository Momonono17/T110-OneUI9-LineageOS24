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
  apps), for the landscape grid and taskbar suited to a tablet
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
