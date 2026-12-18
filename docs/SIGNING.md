# ZIP signing and recovery

Question: the tablet runs LineageOS Recovery — will we need a fake
LineageOS signature so it does not block us?

Answer: **no, and we will not fake an official signature.** We will sign
with **our own keys** and ship the matching recovery. That is the normal
method for unofficial builds.

## How it works

- Recovery checks that the OTA ZIP is signed by a key whose public part
  is in the recovery (`/res/keys`) and in the system
  (`/system/etc/security/otacerts.zip`). Otherwise installation is refused.
- An unofficial build is signed either with Android's public test keys
  or with the maintainer's private keys.
- The official LineageOS private key is not public: signing "as official"
  is impossible (and not desirable).

## Our method

1. Generate our key set once (`releasekey`, `platform`, `shared`,
   `media`, plus RSA4096 APEX keys for LOS ≥ 19.1) with
   `development/tools/make_key`.
2. **Private keys never go into this repository**, or any repository.
   They stay offline, with an encrypted backup.
3. Sign the build: `sign_target_files_apks`, then
   `ota_from_target_files -k ~/.android-certs/releasekey`.
4. Build LineageOS Recovery from the same tree: it automatically embeds
   our public key, so it will accept our ZIPs.
5. Publish ROM + recovery together, with SHA-256 sums. The user flashes
   our recovery first (Odin/Heimdall), then the ZIP.

## Alternatives and pitfalls

- **TWRP** can install a ZIP without signature verification (toggleable
  option). Handy for testers, but releases must not depend on it.
- Changing keys mid-way breaks updates and system app data access:
  pick our keys from the first public build and keep them.
- Moving from a build signed by someone else (e.g. the current LOS24
  beta) to ours will require a wipe, or a key-migration build. State
  this clearly in the release notes.
- `mediaserver` / `system_server`: we keep LineageOS 24's, already
  compiled in 32-bit for the Cortex-A9. Samsung's (S23/S24) are 64-bit
  and tied to their framework: we do not transplant them, we add
  framework-side shims if a Samsung app needs one.
