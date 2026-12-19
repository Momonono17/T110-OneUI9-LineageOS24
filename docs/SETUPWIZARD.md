# Samsung SetupWizard (integrated 2026-12-19, untested)

## Pinned donor candidate

- Package: `com.sec.android.app.SecSetupWizard`, version 9.0.36.1
- Source: Galaxy S23 donor
  `system/priv-app/SecSetupWizard_Global/SecSetupWizard_Global.apk`
- Size: 13,557,762 bytes
- SHA-256:
  `59ba94e255596332a584e1c2c65b79a428f5ffb99810f80a9ff828a0d8d397ff`
- minSdk 33, targetSdk 36, compileSdk 37.
  `sharedUserId=android.uid.system`.
- One native library, `lib/arm64-v8a/libDiagMonKey.so` (4,776
  bytes, diagnostics): arm64-only, would have to be stripped for
  the 32-bit target; the rest is Java.
- 66 activities, 2 services, 2 receivers, 2 providers.
- The APK itself is never committed.

## Audit results (measured)

- External Samsung class references: only **11**. Eight live in
  the donor `framework.jar` (`SemLocalePicker`, `SemRoleManager`,
  `SemCscFeature`, `SemCarrierFeature`, `SemFloatingFeature`,
  `EngineeringModeManager`, `SemLog`), two are Knox custom-device
  classes excluded by the debloat policy, and
  `SamsungNfcAdapter` lives in the optional
  `com.samsung.android.nfc.adapter` uses-library
  (`required=false`). The subset/shim method could cover this.
- The flow is wrapper-driven: `SecAccountSetupWrapper`,
  `GooglePAIWrapper`, `SecBixbySetupWrapper`, `SecPaySetupWrapper`,
  `SecBackupSetupWrapper`, `SecIntelligenceSetupWrapper`,
  operator/eSIM/KME wrappers, plus FOTA update activities.
  Dex strings show the account and Google wrappers handle
  `ActivityNotFound` and skip when those apps are absent
  ("ActivityNotFound SecAccountSetupWrapper",
  "ActivityNotFound GooglePAI launchNextStep, call finish",
  "[skip] launchSecAccountSetup"), so a Samsung account or Google
  services are probably not mandatory. That is string evidence,
  not a boot test.
- The step sequence is CSC-driven
  (`CscFeature_SetupWizard_ConfigStepSequenceType`), and the ROM
  ships no Samsung CSC configuration, so which steps run on this
  tablet is unknown.
- FRP and Knox Mobile Enrollment checks are present
  (`check_frp`, `secure_frp_mode`, KME service and activities,
  `persist.sys.knox.provisioning_in_progress`).
- It declares `HOME` and `DEVICE_INITIALIZATION_WIZARD` intent
  filters. The base already ships LineageSetupWizard at
  `system_ext/priv-app/LineageSetupWizard` (verified in the base
  system image) and the module adds One UI Home, so three HOME
  candidates would compete on first boot.

## Decision history: audited first, integrated on request

Originally not integrated, deliberately. The component
is first-boot critical: if it crash-loops, or wins the HOME
resolution and then stalls in a CSC-defined step whose target app
does not exist, the tablet never reaches a launcher and
`user_setup_complete` is never set. None of that can be checked
without a device or emulator, and the current prototype already
carries two untested resident-risk components (SystemUI,
Settings).

Conditions to integrate it cleanly, in order:

1. A device or emulator boot of the current prototype, so
   first-boot behavior is observable at all.
2. Disable or replace LineageSetupWizard in the module
   (Magisk `.replace`) so exactly one setup wizard competes for
   HOME, with the module-disable recovery path as plan B.
3. Strip `libDiagMonKey.so`, extend the framework subset with
   the 8 framework classes, re-sign with the platform key
   (testkey while the base is test-keys), ship the priv-app
   allowlist, component-disable KME/FOTA/carrier wrappers.
4. Verify on first boot, with no Samsung account and no Google
   services present, that every wrapper skips and the wizard
   sets `device_provisioned` / `user_setup_complete` and exits
   to One UI Home.

Until then the LineageOS SetupWizard stays, and this candidate
stays pinned and audited only. Nothing here promises it starts.

## Integration (2026-12-19)

Integrated into the rebuilt system image on request, with the
conditions above applied as far as they can be without a boot:
LineageSetupWizard removed from the image (exactly one HOME
wizard), arm64 lib stripped, framework subset extended with the
SetupWizard references, re-signed testkey, priv-app allowlist
shipped, 18 KME/FOTA/carrier/Bixby/Pay components disabled in the
manifest (scripts/prepare-setupwizard.py). The CSC step-sequence
risk is unchanged and unmeasured: first boot may stall in a step
whose target app does not exist. Rescue is reflashing the base
ROM from recovery. No boot is promised.
