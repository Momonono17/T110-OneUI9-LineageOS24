# Galaxy Note 7 wallpapers

The ROM ships the Galaxy Note 7 stock wallpaper set as an integrated part of
the build (no separate theme package): four geometric designs and the four
S Pen designs. The blue/purple/yellow geometric design
(`note7-02-blue.jpg`) is the recommended default wallpaper.

## Copyright / repository rule

These images are Samsung proprietary artwork. They are **fetched at build
time only and must never be committed to this repository**, like every other
donor binary. This document pins the source URLs and SHA-256 hashes so a
build can fetch and verify them reproducibly; it does not redistribute them.

Source article (leaked set, July 2016, converted from the original PNGs to
JPEG by the publisher):
https://www.androidauthority.com/samsung-galaxy-note-7-wallpapers-download-705256/

Cross-checks: SammyGuru's gallery lists 6 official Galaxy Note7 wallpapers
(https://sammyguru.com/samsung-wallpapers/galaxy-note7/); the 9-file leaked
set below (5 geometric + 4 S Pen) is the widely mirrored 2016 dump. One
geometric variant (`Samsung_Galaxy_Note_7-default_wallpaper_silver.jpg`,
1920x1920, verified at the same source) is omitted to keep the pack small.

## Pinned assets

Originals are 1920x1920 JPEG. Prepared files are resized to 1280x1280
(Python PIL, Lanczos, JPEG quality 85): square, so the picker can crop for
both 1024x600 landscape and 600x1024 portrait on the SM-T110, and light
enough for 1 GB RAM / 8 GB storage (601192 bytes total for 8 files).
`default_wallpaper.jpg` is a byte-identical copy of `note7-02-blue.jpg`.

The original SHA-256 is the authoritative build-time pin (verify after
download, before resizing). The prepared SHA-256 is the reference for the
pack as prepared; re-encoding with a different PIL/libjpeg version may
change those bytes without changing the image.

| Prepared file | Design | Original file (source URL) | Original bytes | Original SHA-256 | Prepared bytes | Prepared SHA-256 |
|---|---|---|---:|---|---:|---|
| `note7-01-default.jpg` | Default (teal/silver geometric) | [Samsung_Galaxy_Note_7-default_wallpaper.jpg](https://androidauthority.com/wp-content/uploads/2016/07/Samsung_Galaxy_Note_7-default_wallpaper.jpg) | 129341 | `3699882fefbdcd8b832b97b4191c28dcb9859f048a6ae2ab9dec7487b411d0c6` | 44300 | `6c3c9c56f65dc449a7b391a7865e3fcb1a4adcb7ca82b4fea950fa57fa6748c9` |
| `note7-02-blue.jpg` | Default blue (blue/purple/yellow geometric, recommended ROM default) | [Samsung_Galaxy_Note_7-default_wallpaper_blue.jpg](https://www.androidauthority.com/wp-content/uploads/2016/07/Samsung_Galaxy_Note_7-default_wallpaper_blue.jpg) | 109272 | `ce5d2ee16733b68533942635111b7e8f77bdc5599d12dbccd4bf115524dfe635` | 41366 | `e35bf088ed70bc2a403f560935eee159ba85a18e4f684a1d590604024a583e4d` |
| `note7-03-gold.jpg` | Default gold | [Samsung_Galaxy_Note_7-default_wallpaper_gold.jpg](https://www.androidauthority.com/wp-content/uploads/2016/07/Samsung_Galaxy_Note_7-default_wallpaper_gold.jpg) | 81518 | `586b9cba0af2fb3ead905cb496b0d6afdb7c0eec27615659e5ab0976a9793d23` | 34490 | `6498fcc767e29fbb1a70a5fc43e81643a63ae081e59a4f33f8b782d05be7173e` |
| `note7-04-pink-gold.jpg` | Default pink gold | [Samsung_Galaxy_Note_7-default_wallpaper_pinkgold.jpg](https://androidauthority.com/wp-content/uploads/2016/07/Samsung_Galaxy_Note_7-default_wallpaper_pinkgold.jpg) | 82792 | `96f2e94ded6364510fa829405ec327b9f26139519dab8ef7f0ba7533ea1b829e` | 36164 | `8231cb9e515b7439150431188b23dbb9370a95b5611e373c8a3f4a5643c1db76` |
| `note7-05-spen-blue.jpg` | S Pen blue | [Samsung_Galaxy_Note_7-essential_built_in_wallpaper-blue.jpg](https://www.androidauthority.com/wp-content/uploads/2016/07/Samsung_Galaxy_Note_7-essential_built_in_wallpaper-blue.jpg) | 218810 | `7baea31c36c2fc8a134b331547a641df142644ec219ce06b41982e992c1840f0` | 104291 | `3e40b06213a9dd426f8d5207da6499a6c104c838e400a84cef5f8fb01c3ab156` |
| `note7-06-spen-gold.jpg` | S Pen gold | [Samsung_Galaxy_Note_7-essential_built_in_wallpaper-gold.jpg](https://www.androidauthority.com/wp-content/uploads/2016/07/Samsung_Galaxy_Note_7-essential_built_in_wallpaper-gold.jpg) | 243718 | `f8f52cb6fc1575c66fb2ccb52f17ba20814dcdfb32854555d627608f72efa311` | 121610 | `565dd01ff819f79fbb7899160e37008a43905321f1ad944ae9d087ce4939a5ea` |
| `note7-07-spen-purple.jpg` | S Pen purple | [Samsung_Galaxy_Note_7-essential_built_in_wallpaper-purple.jpg](https://www.androidauthority.com/wp-content/uploads/2016/07/Samsung_Galaxy_Note_7-essential_built_in_wallpaper-purple.jpg) | 220082 | `ea341940e23f2993b12ff0cccdff4f9aa936a7bd0eef6168ff536c5ba9600a4e` | 109048 | `81fa376c5b278ba1ab2ee99a04ba1d182238fc29ef25210ce22e42e7fddfc54e` |
| `note7-08-spen-silver.jpg` | S Pen silver | [Samsung_Galaxy_Note_7-essential_built_in_wallpaper-silver.jpg](https://www.androidauthority.com/wp-content/uploads/2016/07/Samsung_Galaxy_Note_7-essential_built_in_wallpaper-silver.jpg) | 215632 | `a4249e711fa03a4c150338ef5b9305809b9fe16fcbc12bc88d87216156a3c4c0` | 109923 | `4e224c32c0eb66842e6335793037aa892b896295e1cc7266e321747dc20bbb4d` |

Prepared dimensions for every file: 1280x1280.

## Integration (how they reach the picker)

Facts checked against the LineageOS 24 base image: the wallpaper UI is
`ThemePicker` (`system_ext/priv-app`), `Backgrounds` ships in
`product/app`, the launcher is `Launcher3QuickStep` in the base and One UI
Home in the module, and the base has no `/system/media/wallpaper`
directory. AOSP/LineageOS does **not** enumerate arbitrary files dropped in
`/system/media/wallpaper`, and Samsung's own wallpaper UI historically
enumerates its bundled resources and the Gallery, not that directory
either. So shipping the files there alone is not enough. Ship all three
pieces below, inside the existing module/installer (integrated, no theme):

1. **Default wallpaper** — module payload:
   `system/media/wallpaper/default_wallpaper.jpg` plus the eight
   `system/media/wallpaper/note7-*.jpg`, and in the module `system.prop`:

   ```properties
   ro.config.wallpaper=/system/media/wallpaper/default_wallpaper.jpg
   ```

   `WallpaperManager` reads `ro.config.wallpaper` for the built-in default
   (frameworks/base `WallpaperManager.PROP_WALLPAPER`), falling back to the
   `framework-res` `default_wallpaper` drawable. This only takes effect
   when no user wallpaper is set (first boot after a wipe, or after
   clearing the wallpaper); an existing `/data` wallpaper wins. Verify on
   device before relying on it; the fallback is replacing the
   `framework-res` drawable at rebuild time (an RRO may not be allowed to
   overlay that drawable, as it is not necessarily overlayable).

2. **Picker visibility (reliable path)** — seed a Gallery copy so every
   picker that browses photos (ThemePicker "my photos", One UI Home,
   Samsung Gallery/wallpaper UI if present) lists them: in the recovery
   installer, before first boot, copy the eight files to
   `/data/media/0/Pictures/Wallpapers/Note7/` (guarded: only if absent, and
   skip gracefully if `/data` is encrypted/unavailable), so MediaProvider
   indexes them on first boot. Equivalent alternative: a one-shot
   first-boot `service.sh` in the module copying from
   `/system/media/wallpaper/` to `/storage/emulated/0/Pictures/Wallpapers/Note7/`
   with a done-flag, followed by a media scan. Cost is a second ~0.6 MB
   copy in userdata; acceptable on 8 GB.

3. **Picker category (optional, cleaner, verify first)** — AOSP
   WallpaperPicker2/ThemePicker supports a partner-customization resource
   APK: a receiver for `com.android.launcher3.action.PARTNER_CUSTOMIZATION`
   and `res/xml/wallpapers.xml` describing collections whose drawables are
   the wallpaper files. Only **one** partner APK is discovered, and the
   base already ships `Backgrounds`, which is likely that provider.
   Check its manifest before adding anything: either extend/replace
   `Backgrounds` with a build that adds a "Galaxy Note 7" collection, or
   skip this piece and rely on (1) + (2). Do not ship a second partner APK
   blindly; which one wins is not deterministic from the ROM's side.

## Build-time fetch sketch

```sh
# For each row of the table above:
curl -fsSL -o "$original_filename" "$source_url"
echo "$original_sha256  $original_filename" | sha256sum -c -
python3 -c "from PIL import Image; Image.open('$original_filename').convert('RGB').resize((1280,1280), Image.LANCZOS).save('$prepared_file', 'JPEG', quality=85, optimize=True)"
```

Then place the prepared files as in step 1/2 above. Never add the fetched
or prepared images to git.
