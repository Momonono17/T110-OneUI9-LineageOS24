# Build scripts

Scripts that make the ROM reproducible from this repository alone.
They fetch every proprietary or third-party file at build time, verify
it, and apply our patches locally. Nothing they download is committed
back to this repository.

Planned scripts:

- `fetch-base.sh` — download the LineageOS 24 `goyawifi` base package
  (see `docs/BASE.md` for provenance and the pinned SHA-256 once the
  download is verified) into a local `vendor-cache/` directory that is
  git-ignored.
- `fetch-donor.sh` — download the pinned donor files from the
  allowlist (`docs/DEBLOAT.md`), starting with the launcher:
  - One UI Home **18.0.02.7**, multi-arch (`arm64-v8a + armeabi-v7a`),
    minAPI 35, 38,215,280 bytes, SHA-256
    `a217f0d915002d558a40f858a1841a4feac0e3716b41419be5df04fc3302b6b3`.
    The script must verify the SHA-256 and the APK signature, and check
    that `lib/armeabi-v7a/` is present, before the file is used.
  - Any 32-bit Samsung library from the allowlist, extracted from the
    donor firmware AP archive locally. Knox libraries are excluded
    even though 32-bit builds exist (see `docs/S23-AUDIT.md`).
- `apply-patches.sh` — apply our modification work (component
  disabling, property changes, resource patches) to the locally
  extracted donor files. The patched Samsung apps are build outputs,
  never uploaded.
- `build.sh` — assemble the modified `system` image, integrate Magisk
  (mandatory root, manager without the remove-root option), sign with
  our own keys, and produce the flashable ZIP plus its SHA-256.

Rules:

- Pin every download by version and SHA-256; fail the build on any
  mismatch. Never fetch "latest".
- Private signing keys never enter this repository or the scripts.
- Scripts are written in US English, like the rest of the repository.

Implemented so far:

- `build-kernel.sh` — clone/reuse the 1Jesper1 `goyawifi-24.0`
  kernel, install the ARMv8 division emulation
  (`kernel/armv8-div-emulation.c`) behind
  `CONFIG_T110_ARMV8_EMULATION`, configure with the goyawifi
  defconfig found in the tree, build `zImage` into `out/`.
  Toolchain via `CROSS_COMPILE` or a pinned
  `TOOLCHAIN_URL` + `TOOLCHAIN_SHA256` download. Optional
  `boot.img` packing only with a real ramdisk and board
  parameters supplied. `--check` verifies prerequisites.
- `build-shims.sh` — compile the fake Knox / Samsung account
  shims in `shims/src/` into `out/t110-samsung-shims.jar`
  (plus a dex jar when `d8` is available). `--check` verifies
  prerequisites.

Both scripts fail loudly with a clear message when a prerequisite
is missing; neither fakes success.
