# Shims

Compatibility layers we write ourselves so allowlisted Samsung apps can
run on the LineageOS 24 base without Knox, a Samsung account, or any
background service.

Planned contents:

- **Fake Knox shim**: stub implementations of the Knox APIs that kept
  apps merely reference, answering "not available" instead of the real
  services. No Knox package, library, or attestation is shipped.
- **Samsung account shim**: same idea for account/sign-in APIs; kept
  apps must work fully signed out, with no sign-in prompts.
- **Framework compatibility shims**: small `com.samsung.*` API stubs
  added per app, only where the donor audit shows the dependency is
  optional at runtime. If an app refuses to start without the real
  Samsung framework, it is dropped and replaced by the themed
  LineageOS equivalent (see `docs/DEBLOAT.md`).
- **Component disabling lists**: services and boot receivers of kept
  apps that are disabled at build time to protect RAM.

Rules:

- Every shim is original source code, published here like everything
  else we write.
- No Samsung binary (APK, `.so`, dex) is committed. Patch scripts that
  modify donor apps live in `scripts/`; the patched result is produced
  locally at build time and never uploaded.
- Shims must not fake attestation, payment, or Play Integrity. Samsung
  Pay/Wallet and similar apps are excluded outright.
