# Build numbering

Deliveries are numbered builds: build 1, build 2, build 3,
and so on. The build number is in the file name
(`t110-oneui9-build<N>-aroma.zip`, plus the
`-aroma-losrecovery.zip` variant signed with the public
AOSP testkey for the base LineageOS Recovery). This file
records what each build contained, its date and its
SHA-256, so a build number always identifies one exact
package. Hashes below are for the project-key variant
unless stated otherwise.

| Build | Date | Contents | SHA-256 |
| --- | --- | --- | --- |
| 1 | 2026-12-19 | First AROMA variant: Note 7 style wizard, French/English, Wi-Fi SSID/password input, verbose boot log, base kernel. Real-hardware test: wizard rendered in landscape, touch axes rotated, scrolling unusable. | `fbf3d7de37614ea7f1ee4b6886af780723f5f99a28274cd7ab427ff2db191855` |
| 2 | 2026-12-19 | Choices split one group per screen (no scrolling), data wipe default. Orientation still manual (Volume+ + Volume- combo). | `1133291846bb067a6fff2da6dc0b1265cb8da6493195f896b388a79519b1eb71` |
| 3 | 2026-12-19 | Portrait orientation fixed by default via a shell-script launcher writing `touch_rot=270`. Real-hardware test: signature OK, then status 1, no wizard; the recovery ramdisk has no working `unzip` (symlink to missing `ziptool`). Verbose boot cmdline also dropped after a Download-mode boot loop; base boot image restored byte-identical. | `1154ea8558712b8c93688843a7d873b7ef2819d2bd4c0f005e28ebe9e53e596b` |
| 4 | 2026-12-19 | Static ELF launcher replacing the shell script, base boot image byte-identical. Real-hardware test: no wizard, no message, status 1 then a recovery-level status 3. Cause proven by disassembly: the launcher C `_start` never loaded argc/argv, so it exited 1 silently. | `745b8ba686f0dd07627c2822cbed32859c2841f8efa516dfee8866b03a533f11` |
| 5 | 2026-12-19 | Launcher `_start` rewritten in naked assembly loading argc/argv from the initial stack; every stage reported on the recovery output fd, stderr and `/tmp/aroma-launcher.log`; engine runs as a waited child and its exit status is reported; environment preserved. Base boot image byte-identical. Awaiting first real-hardware launch. | `5bf01317bf5b613af8b0765dde17a2c525f8ca806bd248590eecc717395b0ff4` |
| 6 | 2026-12-19 | TWRP recovery switch: flashable ZIP writing the unmodified samsung-goya TWRP 3.7.0 image (release `twrp-goyawifi-16`, SHA-256 `3b78111d...aa926`, 15,675,392 bytes, fits the 16 MiB RECOVERY partition) to `mmcblk0p9` from the current recovery, nothing else touched, no auto-reboot (sticky PMIC recovery flag). Two signature variants as usual. See `docs/RECOVERY.md`. Awaiting first real-hardware launch. | `bcc66acda0efc711954236e4c39d827b197604eada7c421c7694de939dd59049` |
| 7 | 2026-12-19 | ROM Download-loop and touch audit build. AROMA ZIP ships no `recovery.img` and writes no RECOVERY, PARAM, /misc or BCB: SYSTEM, base boot image byte-identical to KERNEL, and /data only; installed recovery (TWRP from build 6, or LineageOS Recovery) is kept. ROM builds must not flash a recovery image again. Sticky PMIC flag documented: software reboot to recovery can loop recovery/Download, recovery entry is hardware keys only. Touch kept at `touch_rot=270` (device primary orientation 270; 90 would be upside-down portrait), with the honest uncertainty that stock ANI scales the portrait 600x1024 Zinitix sensor to the landscape 1024x600 framebuffer before rotating, transposing axes, and exposes no persisted swap/flip or working calibration; volume keys remain reliable navigation. Awaiting real-hardware test. | `8fceba0bf284c1654abf798415c7f0f3c21766016954b6d3287cc80c7bd34a5d` |
| 8 | 2026-12-19 | AROMA orientation inverted on real hardware at `touch_rot=270` (everything upside down), so build 8 flips the launcher and wizard text to `touch_rot=90`, display and touch rotated together. Same payload as build 7 otherwise: no `recovery.img`, no RECOVERY/PARAM//misc/BCB write, base boot image byte-identical. PMIC flag attacked from the kernel source (`drivers/mfd/88pm800.c`): reboot cmd `recovery` writes `PM822_REBOOT_RECOVERY` (0x06) to register 0xef; a normal reboot (no cmd, or `recovery_done`) writes `PM822_BOOT_BY_RECOVERY_DONE` (0x0c) in the reboot notifier and clears the sticky flag; power off writes 0xa0 and does not clear it. Exact procedure, now also on the wizard done screen: after install choose **Reboot system now** in recovery once (normal reboot), do not power off first, never software reboot to recovery/download anywhere. T110 Settings source no longer offers software reboot to recovery/download (shipped APK in the current system image still has the old buttons until the next system rebuild; do not use them). Awaiting real-hardware test. | `ec91f23fc049e67fc2ab82a99db2575f40a8621322f7045c5ac3cb12928595ac` |
| 9 | 2026-12-19 | Boot-image audit build. `boot.img` proven byte-identical to the base beta3 boot image (same SHA-256 `7e912d57...045b2`, header, kernel, appended DTB, Magisk ramdisk, cmdline, size, padding; no SEANDROID trailer in either), written with the exact Edify call the base OTA uses to the same KERNEL partition, so the Download loop is not a boot.img difference. Two unproven points closed: the updater now reads back the KERNEL partition after writing and aborts on SHA-256 mismatch (`install/bin/t110-verify-boot.sh`, E3006), and the launcher deletes every `.aroma-next.conf` candidate, writes a fresh `touch_rot=90` config to all of them, verifies by reading back and reports the count on the recovery screen (first-candidate-only writing let a stale persisted config win: `/sdcard` is a plain ramdisk directory in the base recovery, so that write can be hidden by a later mount). No `recovery.img`, no RECOVERY/PARAM//misc/BCB write. Awaiting real-hardware test. | `658fed90b736f914bad1a38f4723d10ca7944f25ace86ee8165d27a312b482e7` |

| 10 | 2026-12-19 | Automatic normal reboot to system after a successful install, so nobody has to find **Reboot system now** in the recovery menu (missing that manual step left the sticky PMIC flag set and looped the tablet into Download). The updater ends, on the success path only, with `install/bin/t110-auto-reboot.sh`: it writes `/tmp/t110-install-ok`, syncs, and forks a 15-second delayed normal reboot (reboot with no argument, so the kernel notifier writes `PM822_BOOT_BY_RECOVERY_DONE` and clears the flag). The ELF launcher also checks the marker when the wizard exits and issues the `RB_AUTOBOOT` reboot syscall itself, so closing the done screen early reboots immediately instead of returning to the recovery menu. Wizard done screen (fr/en) announces the 15-second automatic reboot; no cancel button after flashing, the review screen is the last cancel point, deliberately. Otherwise build 9: no `recovery.img`, no RECOVERY/PARAM//misc/BCB write, base boot image byte-identical, forced `touch_rot=90` config. Awaiting real-hardware test. | `48f9452ce4e6154a6ba509dedef55be0d4b85972a70c40e7dc99d8c59c3501b7` |

Build 5 variants:

- `t110-oneui9-build5-aroma.zip` — project key, for the
  re-keyed recovery. 989,954,618 bytes, SHA-256
  `5bf01317bf5b613af8b0765dde17a2c525f8ca806bd248590eecc717395b0ff4`.
- `t110-oneui9-build5-aroma-losrecovery.zip` — public AOSP
  testkey, for the base LineageOS Recovery (no authenticity
  guarantee). 989,955,009 bytes, SHA-256
  `89abcc62e6fd9c1f13c182a6473fcf457d2a66c3882f026a1855752434a8b4a8`.
- Signed regions byte-identical between variants:
  `e6d05b718f886d32f711cabd440f49b3138ac6605e694ca28e86d38a3cd26b75`.
- `boot.img` in both: base boot image byte-identical,
  SHA-256
  `7e912d574e346d349e0d5ab163547fd57234624218ca108ac200334b829045b2`.

Build 6 variants (TWRP recovery ZIP, about 17 MB):

- `t110-oneui9-build6-twrp.zip` — project key, for the
  re-keyed recovery. 17,522,274 bytes, SHA-256
  `bcc66acda0efc711954236e4c39d827b197604eada7c421c7694de939dd59049`.
- `t110-oneui9-build6-twrp-losrecovery.zip` — public AOSP
  testkey, for the base LineageOS Recovery (no authenticity
  guarantee). 17,522,665 bytes, SHA-256
  `da7caae94f8c87e15d0cc63b5d10927499dfffe8e3645f7caf7630f8ccc10fd0`.
- Signed regions byte-identical between variants:
  `6db4564b209baf9698a123b845c11b63ca1ef107ce1744c3b065e8d440a94f45`.
- `recovery.img` inside both: unmodified upstream TWRP,
  SHA-256
  `3b78111d9e3e598fdb60122952521156d1b5b495d4b5338198158282bc8aa926`.

Build 7 variants:

- `t110-oneui9-build7-aroma.zip` — project key, for the
  re-keyed recovery. 977,470,155 bytes, SHA-256
  `8fceba0bf284c1654abf798415c7f0f3c21766016954b6d3287cc80c7bd34a5d`.
- `t110-oneui9-build7-aroma-losrecovery.zip` — public AOSP
  testkey, for the base LineageOS Recovery (no authenticity
  guarantee). 977,470,546 bytes, SHA-256
  `521a471c35eaf1f4fd98cca2325eb903c75b055b8cbee46a9283c2a1a0c6657d`.
- Signed regions byte-identical between variants:
  `eb6c264ff12f831ce4311f1f2de15a5f1560d92713ad24fbeb655d7900b7102f`.
- No `recovery.img` entry in either variant; the updater
  script contains no RECOVERY, PARAM, /misc or BCB write.
- `boot.img` in both: base boot image byte-identical,
  SHA-256
  `7e912d574e346d349e0d5ab163547fd57234624218ca108ac200334b829045b2`.

Build 8 variants:

- `t110-oneui9-build8-aroma.zip` — project key, for the
  re-keyed recovery. 977,470,341 bytes, SHA-256
  `ec91f23fc049e67fc2ab82a99db2575f40a8621322f7045c5ac3cb12928595ac`.
- `t110-oneui9-build8-aroma-losrecovery.zip` — public AOSP
  testkey, for the base LineageOS Recovery (no authenticity
  guarantee). 977,470,732 bytes, SHA-256
  `338fc9530342120138ac593cd426bd41573f3d0f38b44f069b55aad9eb7100a1`.
- Signed regions byte-identical between variants:
  `d42f9bd6770e003567753173620a57312fb3ea2a191b20d86ec19eb78b2e4ea8`.
- No `recovery.img` entry in either variant; the updater
  script contains no RECOVERY, PARAM, /misc or BCB write.
- Launcher and wizard write/state `touch_rot=90` (verified
  in both ZIPs); no `touch_rot=270` remains in the launcher.
- `boot.img` in both: base boot image byte-identical,
  SHA-256
  `7e912d574e346d349e0d5ab163547fd57234624218ca108ac200334b829045b2`.

Build 9 variants:

- `t110-oneui9-build9-aroma.zip` — project key, for the
  re-keyed recovery. 977,472,306 bytes, SHA-256
  `658fed90b736f914bad1a38f4723d10ca7944f25ace86ee8165d27a312b482e7`.
- `t110-oneui9-build9-aroma-losrecovery.zip` — public AOSP
  testkey, for the base LineageOS Recovery (no authenticity
  guarantee). 977,472,697 bytes, SHA-256
  `e73b95786b771fc731ef79d98b1c5d0719886bf4243c0233accfe54800afda81`.
- Signed regions byte-identical between variants:
  `752f64657a70ee98be06703c10967e59dd760e68c3ecc1b54716076d97607662`.
- No `recovery.img` entry in either variant; the updater
  script contains no RECOVERY, PARAM, /misc or BCB write.
- `boot.img` in both: base boot image byte-identical,
  SHA-256
  `7e912d574e346d349e0d5ab163547fd57234624218ca108ac200334b829045b2`,
  read back from the KERNEL partition and SHA-256
  verified during install (abort E3006 on mismatch).
- Launcher deletes every `.aroma-next.conf` candidate
  and forces `touch_rot=90` in all of them, reporting
  the verified count on the recovery screen.

Build 10 variants:

- `t110-oneui9-build10-aroma.zip` — project key, for the
  re-keyed recovery. 977,474,743 bytes, SHA-256
  `48f9452ce4e6154a6ba509dedef55be0d4b85972a70c40e7dc99d8c59c3501b7`.
- `t110-oneui9-build10-aroma-losrecovery.zip` — public
  AOSP testkey, for the base LineageOS Recovery (no
  authenticity guarantee). 977,475,134 bytes, SHA-256
  `5f0696f173d50f17c3819327c0a93df2418f08615a8479a1cb7c2e2290bd1b17`.
- Signed regions byte-identical between variants:
  `98e521b16502eb1064bdf89b1291c21d85fbc4c08dcce1c5c1842a2748fceca8`.
- No `recovery.img` entry in either variant; the updater
  script contains no RECOVERY, PARAM, /misc or BCB write.
- `boot.img` in both: base boot image byte-identical,
  SHA-256
  `7e912d574e346d349e0d5ab163547fd57234624218ca108ac200334b829045b2`.
- Auto-reboot: 15 seconds after a successful install the
  tablet reboots normally to the system by itself
  (`install/bin/t110-auto-reboot.sh` plus the launcher
  success-marker `RB_AUTOBOOT` syscall); no manual
  **Reboot system now** step, no cancel after flashing.

Build 11 variants (2026-12-20, home-made graphical
installer, untested on hardware):

Real-hardware report on build 10: wizard still inverted,
tablet still looping into Download mode. The config flips
(270, then 90, then forced into every persisted config
location) changed nothing, so build 11 changes method
instead of flipping again: the AROMA-Next engine is gone.
Reading its sources showed why the flips could not win:
the persisted rotation is loaded after the background
canvases are allocated at the unrotated size, and raw
portrait touch is scaled to the landscape framebuffer
before the rotation transform, transposing the axes on
this panel. Build 11 ships a small graphical installer
written for goyawifi only (`installer/t110-wizard.c`,
static ARM ELF, no libc): logical portrait 600x1024
canvas blitted rotated into the 1024x600 framebuffer by
its own code, first screen is an orientation check
(Volume+ flips 180 degrees, Power confirms, touch mapping
follows the same flip, no persisted config anywhere),
touch scaled from the sensor ABS ranges, Volume/Power/
Home always work, fr/en choices, Wi-Fi SSID/password
keyboard (masked, never logged), install progress from
the real update-binary pipe. Download loop: if the
wizard was inverted, the install may never have been
confirmed, so the build 10 auto-reboot never fired and
the sticky PMIC flag stayed set. Build 11 keeps the
15-second automatic normal reboot after a successful
install and adds the same countdown after cancelling
before flashing (Volume- stays in recovery), so no exit
path except an install failure leaves the flag set;
failure keeps the error on screen with instructions.

- `t110-oneui9-build11-aroma.zip` — project key.
  976,133,001 bytes, SHA-256
  `7de3bda5ad3ff49546cfab5b49132c595cfc685b058db8d9aa3c1c0dfbd79f9f`.
- `t110-oneui9-build11-aroma-losrecovery.zip` — public
  AOSP testkey. 976,133,392 bytes, SHA-256
  `277c865636e80f266ca338f613470925f82060faa63d908dd7c4a56b041002f9`.
- Signed regions byte-identical:
  `4bf34d7194965e228a931bfa6471f9a74863ae7fa205ee374250c9e600a59975`.
- Installer proof of change: `update-binary` is now the
  home-made wizard, 29,324 bytes, SHA-256
  `4678c247cb983b0f04ebf750392ff954bd8a4221764b720ef0530ea8a926d273`,
  replacing the AROMA-Next engine
  (`b380f163...b56`, 1,175,416 bytes), which is not in
  the ZIP at all, nor are aroma-config or theme files.
- No `recovery.img`; `boot.img` base byte-identical
  `7e912d57...045b2` in both, readback-verified at
  install as before. System payload unchanged from
  build 10.

Build 12 variants (2026-12-20, architecture audit fix,
untested on hardware):

Full audit in docs/ARCHITECTURE-AUDIT.md. Build 11 tree
compared file by file against the base system image: 7,072
entries unchanged, 28 added, 8 removed, 4 changed. Kernel,
ramdisk, init, linker, zygote (app_process32), surfaceflinger
and servicemanager are base byte-identical ELF32 ARM; no
lib64, linker64 or app_process64 exists. The only AArch64
bytes in the added payload were inert multi-arch APK entries
never loaded on this tablet: One UI Home (3 arm64-v8a
libraries) and the Magisk manager (arm64-v8a, x86, x86_64).
Build 12 strips every non-armeabi-v7a native library from
those two APKs (scripts/strip-apk-abis.py, re-signed testkey,
apksigner-verified; One UI Home certificate changes from
Samsung to testkey), rebuild-system.py now refuses any
non-ARMv7 native payload, and the boot log captures the
previous-boot kernel log (/proc/last_kmsg, pstore/ramoops)
to /sdcard/t110-last-kmsg.txt. Exactly three files differ
from the build 11 system tree: the two stripped APKs and
system/bin/t110-bootlog.sh. Installer wizard and boot image
unchanged byte-identical.

- `t110-oneui9-build12-aroma.zip` — project key.
  970,264,486 bytes, SHA-256
  `020ce4a10cb2b07906d2ede90b96487f9d378c45983f6a89c01bffd6e13d6c25`.
- `t110-oneui9-build12-aroma-losrecovery.zip` — public AOSP
  testkey. 970,264,877 bytes, SHA-256
  `55beb40b832bf5b1d106baf632113985d0f01c5f8f553d4641e2e2752e23ace5`.
- Signed regions byte-identical:
  `c3cf8be98e2f802ae9e110ef2df86c1e4df280bf9bb8922117fec372f2310500`.
- No `recovery.img`; `boot.img` base byte-identical
  `7e912d57...045b2`; system payload
  `system.new.dat.br` SHA-256
  `43513518505f89e283de24702e862014b64348c49afa227e7d9d55032eac4fba`.

Build 13 variants (2026-12-20, Volume- system reboot,
untested on hardware):

Volume- now immediately issues the normal `RB_AUTOBOOT`
reboot to system on safe installer screens where no
partition write is in progress: orientation check, wipe
confirmation, review, countdown (cancelled or done), and
failure. It never requests recovery or download mode, so
the kernel reboot notifier clears the sticky PMIC flag.
French/English help is shown on those screens
(`Vol bas: reboot systeme` / `Vol-: reboot to system`).
Other choice screens and the Wi-Fi keyboard keep Volume-
as downward navigation; Volume+, Power, Home and touch
are unchanged. This replaces the countdown screen's old
Volume- stay-in-recovery action. Entry-by-entry comparison
against build 12 proves only
`META-INF/com/google/android/update-binary` changed:
29,324 bytes, SHA-256
`4678c247cb983b0f04ebf750392ff954bd8a4221764b720ef0530ea8a926d273`,
to 29,932 bytes, SHA-256
`62a9118d975ff8b010d1e9697e01633c3003933ede34e8f96454f32a85a940f2`.
System payload, updater script and boot image are
byte-identical to build 12.

- `t110-oneui9-build13-aroma.zip` — project key.
  970,265,094 bytes, SHA-256
  `93c4f7f8a1ca9e60ddb34b8de12ca7f49c1e0a722d28d38ae3dc360d89e53a98`.
- `t110-oneui9-build13-aroma-losrecovery.zip` — public
  AOSP testkey. 970,265,485 bytes, SHA-256
  `3f0cea7d195310f018f61c363bc78b664d79c381d9dd6712c85df327644f0a78`.
- Signed regions byte-identical:
  `61e7f98981cd97057cb30a3903b77ca63d13d6711585034ad18f59cf12c344f3`.
- No `recovery.img`; no RECOVERY, PARAM, /misc or BCB
  write in the updater script; `boot.img` base
  byte-identical `7e912d57...045b2`; system payload
  `system.new.dat.br` SHA-256
  `43513518505f89e283de24702e862014b64348c49afa227e7d9d55032eac4fba`.

Build 14 variants (2026-12-20, explicit PMIC
recovery-done reboot, untested on hardware):

Audit of build 6 TWRP against the base LineageOS
Recovery and base boot image: the parameter is not a
TWRP-only setting. All three kernels are Linux
4.19.325, enable `CONFIG_MFD_88PM800=y`, contain the
88PM822 reboot notifier strings, and carry a DTB with
`marvell,88pm822`. In `drivers/mfd/88pm800.c`,
`pm822_reboot_notifier` defaults to
`PM822_BOOT_BY_RECOVERY_DONE` (0x0c), maps reboot cmd
`recovery` to `PM822_REBOOT_RECOVERY` (0x06), maps
`recovery_done` to 0x0c, and maps
`download`/`bootloader` to 0x1e in PMIC register 0xef.
Power off writes 0xa0 and does not clear the sticky
state. Neither ramdisk has a PMIC-specific init or
property override; the cmdlines differ in console,
quiet/loglevel, framebuffer cursor, verified-boot
state and build variant, not in a PMIC parameter.

Build 14 therefore makes the installer's existing
system reboot explicit and single-path. The wizard
issues `LINUX_REBOOT_CMD_RESTART2` (0xa1b2c3d4) with
`recovery_done`, reports the errno if that syscall
returns, then falls back to `RB_AUTOBOOT`.
`t110-auto-reboot.sh` now only writes the success
marker; its former forked delayed shell reboot is
removed so no second, ambiguous reboot command races
the wizard countdown. Entry-by-entry comparison
against build 13 proves exactly two ZIP entries
changed: `update-binary` (29,932 to 29,976 bytes,
SHA-256 `62a9118d...40f2` to `7dc28dab...052f`) and
`install/bin/t110-auto-reboot.sh` (1,470 to 1,041
bytes). System payload, updater script and boot image
are byte-identical to build 13. This does not clear a
flag by itself while sitting in recovery: the clear
happens only when that reboot actually runs. Exiting
by power off, force keys, or a kernel panic/emergency
restart can leave or re-present the sticky state, and
a later software reboot to recovery sets it again.

- `t110-oneui9-build14-aroma.zip` — project key.
  970,264,709 bytes, SHA-256
  `099f422df99eb6943627a5ff23529fed611c8fbbe6c71185be832e179cf0d425`.
- `t110-oneui9-build14-aroma-losrecovery.zip` — public
  AOSP testkey. 970,265,100 bytes, SHA-256
  `30c05570c819945b4aac6341da48661610521288234ccec514a4d137bbb5bed0`.
- Signed regions byte-identical:
  `8a97668813f869bcc10658b8699347e5e17623eb90d71b304049a33f9f9fa185`.
- No `recovery.img`; no RECOVERY, PARAM, /misc or BCB
  write in the updater script; `boot.img` base
  byte-identical `7e912d57...045b2`; system payload
  `system.new.dat.br` SHA-256
  `43513518505f89e283de24702e862014b64348c49afa227e7d9d55032eac4fba`.

Build 15 variants (2026-12-20, TWRP framebuffer fix,
untested on hardware):

Real-hardware test of build 13 installed from TWRP
(build 6 recovery): TWRP console showed the wizard
starting, then stopped after the "Framebuffer" log line
with the TWRP screen still visible, battery 8 percent,
CPU 80 C. Probable cause: TWRP owns the display and
double-buffers it; the wizard drew into framebuffer
page 0 while TWRP displayed another page (yoffset), then
waited forever for input on an invisible screen, with no
further log. Build 15 logs every framebuffer step with
geometry, virtual height, displayed yoffset and errno
values, opens the device non-blocking, unblanks the
panel, pans the display back to page 0, draws every
frame into every virtual page, and reports the first
frame drawn and the input device count. It never waits
silently: a failed framebuffer step, no input device,
or 30 seconds without an answer on the orientation
screen falls back to the text installer with the
recommended defaults announced on screen (full install,
wipe data keeping internal storage, Wi-Fi skipped),
then the same explicit `recovery_done` reboot to system
as build 14, Volume- system reboot included. Entry-by-
entry comparison against build 14 proves only
`META-INF/com/google/android/update-binary` changed:
29,976 bytes, SHA-256 `7dc28dab...052f`, to 32,332
bytes, SHA-256
`c37deb30a2c780a369ce61caad09894c523c5cffec71887aeb9be437a0119c5b`.
System payload, updater script and boot image are
byte-identical to build 14.

- `t110-oneui9-build15-aroma.zip` — project key.
  970,267,065 bytes, SHA-256
  `a40d1c0ebddd7356c1a71828a956caf673094ad4984695487c79315d360fd7c0`.
- `t110-oneui9-build15-aroma-losrecovery.zip` — public
  AOSP testkey. 970,267,456 bytes, SHA-256
  `5aed25c4d6d98fe52e312d0aca9014a67f00ff879bc3fef361d82fa7ca8ee0fa`.
- Signed regions byte-identical:
  `ce533cfccc5532fdb2a24ba5585b0fbd4369f563d4d492783ed6e8e438db76d2`.
- No `recovery.img`; no RECOVERY, PARAM, /misc or BCB
  write in the updater script; `boot.img` base
  byte-identical `7e912d57...045b2`.

Build 16 variants (2026-12-20, orientation-transition
fix, untested on hardware):

Real-hardware test of build 15 installed from TWRP:
stopped right after the "Orientation confirmed (base)"
log line, never reaching a usable language screen.
Probable cause: reporting that line on the recovery
output fd makes TWRP repaint its console over the
language screen the wizard had just drawn, and TWRP
also receives the same keys (Power toggles its screen
blank), so the wizard waited invisibly. Build 16 grabs
every input device exclusively (EVIOCGRAB, released by
the kernel when the process exits), drains pending
input at screen transitions, redraws the current
screen every 400 ms while waiting (choice, keyboard,
orientation and failure screens) so a recovery repaint
can never cover it for long, logs a heartbeat to
/tmp/t110-wizard.log while a screen waits, and counts
unrecognized input events toward wait timeouts so a
timeout always fires. The orientation screen keeps its
30-second text-installer fallback. Entry-by-entry
comparison against build 15 proves only
`META-INF/com/google/android/update-binary` changed:
32,332 bytes, SHA-256 `c37deb30...9c5b`, to 33,224
bytes, SHA-256
`4aef45b7420dbac051f2997ebe41be8b603c94046f3f72f35bd395d34c917b3b`.
System payload, updater script and boot image are
byte-identical to build 15.

- `t110-oneui9-build16-aroma.zip` — project key.
  970,267,957 bytes, SHA-256
  `f01a3be87fed910fa84a814136f0a6dcb3e8c0fd84d7d188b59c78a8082df19d`.
- `t110-oneui9-build16-aroma-losrecovery.zip` — public
  AOSP testkey. 970,268,348 bytes, SHA-256
  `25e4d47f1ebcee149cd8fd738514ccff022b2d23dbdbcd27545aed6fc33ca499`.
- Signed regions byte-identical:
  `4856f2d8364c89cf8ae588fc8e30aa27d9ff6e139ae32ea23ebba801fcfa7a7c`.
- No `recovery.img`; no RECOVERY, PARAM, /misc or BCB
  write in the updater script; `boot.img` base
  byte-identical `7e912d57...045b2`.

Build 17 variants (2026-12-21, PM822-fixed recovery,
Note 7 style menu, recovery only, untested on hardware,
superseded by build 18 before delivery, not delivered):

Project recovery built by patching the ramdisk of the
pinned upstream samsung-goya TWRP 3.7.0 image (build 6)
instead of recompiling TWRP: kernel, TWRP binary, init and
fstab byte-identical to upstream, image 15,720,448 bytes,
SHA-256
`75621de8054f324ca106c2c90ecb44d9330408e7e164574b0a42627faafb2cf7`,
name `goyawifi`, 1,056,768 bytes spare in the 16 MiB
RECOVERY partition. Every reboot leaving the recovery goes
to the system with the explicit `recovery_done` command
through TWRP's own reboot hooks, clearing the sticky
88PM822 flag; no software reboot to recovery or download
is exposed in the menu, in OpenRecoveryScript/adb paths or
in `/system/bin/reboot`. Galaxy Note 7 style menu: deep
navy, iris accent, one rounded icon tile per option
(Install, Wipe, Backup, Restore, Mount, Settings, Advanced,
Reboot, plus System and Power Off), glyphs from Material
Icons by Google, Apache License 2.0, pinned commit and
SHA-256, tiles drawn by `scripts/pack-recovery.py`. No
Samsung asset, no generated image; sources and credits in
`recovery/README.md`. Backup, restore, ZIP install, image
flashing, portrait theme kept. See
`docs/RECOVERY.md`.

- `t110-oneui9-build17-recovery.zip` — project key.
  17,567,400 bytes, SHA-256
  `027fdd7d9c19d7870d8ac188e7f5a673276e316569a34efcb5bf8d90f237c1e0`.
- `t110-oneui9-build17-recovery-losrecovery.zip` — public
  AOSP testkey. 17,567,791 bytes, SHA-256
  `9c3aa1bf579dedb1f89903b7763a1446af43488f33dd13a125b7be203121dda7`.
- Signed regions byte-identical:
  `173648772fe34e64eebf699dcaa9c43d29e662117cb3d7bad807ecfb842867d1`.
- Recovery only: the ZIP writes only the RECOVERY
  partition (`mmcblk0p9`); boot, system and data unchanged.

Build 18 variants (2026-12-21, English-only recovery,
recovery only, untested on hardware):

Same PM822-fixed Note 7 style recovery as build 17, in
English only: every non-English language file (18 files,
including the French one) is removed from the ramdisk, so
the menu reads Install, Wipe, Backup, Restore, Mount,
Settings, Advanced, Reboot, System and Power Off, no other
language can be selected, and a saved non-English setting
falls back to the English theme strings. Ramdisk diff
against build 17 proves only the 18 language files were
removed and the two ramdisk inventories updated; kernel
and TWRP binary byte-identical to upstream, image
15,597,568 bytes, SHA-256
`5417d2449f7f77fd641afac99e724b5e48d7abbe3f0095de3ecd442d0eddb568`,
name `goyawifi`, 1,179,648 bytes spare in the 16 MiB
RECOVERY partition. The pack script sweeps the theme, the
English language file, the reboot command and the updater
script for French UI strings and fails on any hit; the
build 18 sweep found none. Build 17 was superseded before
delivery and must not be delivered.

- `t110-oneui9-build18-recovery.zip` — project key.
  17,444,527 bytes, SHA-256
  `2362bd29feaddf84da488d938e9740f80e092b3eee473be7c9bcee970daacd34`.
- `t110-oneui9-build18-recovery-losrecovery.zip` — public
  AOSP testkey. 17,444,918 bytes, SHA-256
  `f59be642812f51d3e4b4148ae45060a59f1c220cbe6e725279facd06150ab63b`.
- Signed regions byte-identical:
  `c88f6020211bd7323befe2e3b26e7bd7a2a5238c15f56c794934895bd0fddf7d`.
- Recovery only: the ZIP writes only the RECOVERY
  partition (`mmcblk0p9`); boot, system and data unchanged.

Build 19 variants (2026-12-21, home-made recovery,
recovery only, untested on hardware):

Build 18 is superseded: the recovery is no longer based
on a third-party recovery. Build 19 is project code
(`recovery/t110-recovery.c`, static ARM32, 54,532 bytes)
running as `/system/bin/recovery` in the base ramdisk,
with its own Note 7 style splash and icon menu, English
only, and no third-party recovery binary or branding
anywhere in the image or ZIP (pack sweep, zero hits;
base splash artwork removed). Install from SD/internal
storage with signer certificate pinning and SHA-256
confirmation, wipe cache/data/format, backup/restore of
KERNEL/RECOVERY/SYSTEM/EFS/CACHE images on SD, mount,
settings, advanced log/ADB, and Reboot with System and
Power Off only, System sent as `recovery_done` to clear
the PM822 flag. Image 12,107,776 bytes, SHA-256
`c8da599f3a676fb395dfc61f5caf672e2de7be02bc3094ca14cc0aec76266321`,
name `goyawifi`, kernel byte-identical to the pinned
base recovery image, 475,136 bytes spare in the 12 MiB
RECOVERY partition. See `docs/RECOVERY.md`.

- `t110-oneui9-build19-recovery.zip` — project key.
  13,954,448 bytes, SHA-256
  `d1c432b2f6ced825c71b52bc75e9fedc09428dbbdb354599aaa6468432e95dd1`.
- `t110-oneui9-build19-recovery-losrecovery.zip` — public
  AOSP testkey. 13,954,839 bytes, SHA-256
  `0e92ae609cca9aa4b7c161c1ed5de94b674c35befd029621de0fd28ad5a3a4db`.
- Signed regions byte-identical:
  `c0779275a1fa951d8b5e0c7f7f5d71f3a669c7a67bd90edd93f42fc5ad19770c`.
- Recovery only: the ZIP writes only the RECOVERY
  partition; boot, system and data unchanged.
