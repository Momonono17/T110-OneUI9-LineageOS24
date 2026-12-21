#!/usr/bin/env python3
"""Pack the PM822-fixed TWRP recovery ZIP for goyawifi (SM-T110).

Route chosen over recompiling TWRP: patch the ramdisk of the
pinned upstream samsung-goya TWRP 3.7.0 image (build 6). A full
twrp-11 manifest sync and build would produce a less tested
recovery than upstream on the only tablet available, while the
fix needed here is exactly what TWRP's own reboot hooks exist
for: TWFunc::tw_reboot runs /system/bin/reboot<target>.sh (and
poweroff.sh) through check_and_run_script before setting
sys.powerctl itself. The kernel, the TWRP binary, init and the
fstab stay byte-identical to upstream; only these ramdisk
entries change:

- Added reboot hooks (recovery/reboot-guard.sh installed as
  rebootsystem.sh, rebootrecovery.sh, rebootbootloader.sh,
  rebootdownload.sh, rebootedl.sh): every reboot leaving the
  recovery first requests sys.powerctl reboot,recovery_done,
  which writes 0x0c to PMIC register 0xef and clears the
  sticky 88PM822 recovery flag, then holds the caller while
  init shuts down. A programmatic reboot to recovery/download
  (OpenRecoveryScript, adb, theme action) is redirected to
  the system instead of setting the flag (0x06/0x1e).
- Added poweroff.sh (recovery/poweroff-guard.sh): sync only;
  power off keeps its plain meaning and, as before, does not
  clear the flag.
- twres/portrait.xml: the Recovery, Bootloader, Download,
  Fastboot and EDL entries are removed from both reboot
  pages. System stays first (the default), Power Off second.
  Backup, restore, ZIP install and image flashing are
  untouched.
- Galaxy Note 7 style menu: deep navy background, iris
  accent, and one rounded tile per option (Install, Wipe,
  Backup, Restore, Mount, Settings, Advanced, Reboot, plus
  System and Power Off on the reboot page), each with its
  own colored icon badge. The glyphs are Material Icons by
  Google, Apache License 2.0, fetched at pack time from a
  pinned commit of google/material-design-icons and verified
  by SHA-256; the tiles are drawn by this script. No Samsung
  asset and no generated image is used. Sources, license and
  credits: recovery/README.md. English only: every
  non-English language file is removed from the ramdisk, so
  the menu labels are Install, Wipe, Backup, Restore, Mount,
  Settings, Advanced, Reboot, System and Power Off, and no
  other language can be selected or restored from a saved
  setting.
- system/bin/reboot replaced by recovery/reboot-command.sh:
  plain reboot goes to the system with recovery_done,
  software reboot to recovery/download/bootloader/fastboot/
  edl is refused with an explanation.
- ramdisk-files.txt and ramdisk-files.sha256sum updated for
  the changed and added entries.

The upstream image is pinned by SHA-256 and fetched at pack
time; it is never committed. Private keys and produced ZIPs
stay outside this repository. Two whole-file signed variants
with byte-identical signed regions, as before: project key,
and public AOSP testkey (no authenticity guarantee).
"""
import argparse
import hashlib
import importlib.util
import io
import json
import lzma
import os
import re
import shutil
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

META = "META-INF/com/google/android/"
TWRP_TAG = "twrp-goyawifi-16"
TWRP_URL = ("https://github.com/samsung-goya/"
            "twrp_device_samsung_goyawifi/releases/download/"
            + TWRP_TAG + "/twrp-goyawifi.img")
TWRP_SHA256 = ("3b78111d9e3e598fdb60122952521156d1b5b495d4b533819"
               "8158282bc8aa926")
TWRP_SIZE = 15675392
RECOVERY_PARTITION_SIZE = 16 * 1024 * 1024
RECOVERY_DEVICE = "/dev/block/mmcblk0p9"
HOOKS = ["rebootsystem.sh", "rebootrecovery.sh",
         "rebootbootloader.sh", "rebootdownload.sh",
         "rebootedl.sh"]
REMOVED_PARAMS = {"recovery", "bootloader", "download",
                  "fastboot", "edl"}
# Material Icons (Google, Apache License 2.0), pinned commit
# and font hash; see recovery/README.md for credits.
ICON_FONT_URL = ("https://raw.githubusercontent.com/google/"
                 "material-design-icons/"
                 "10ecc14790612ca8fd164e3f4ffe9c16fc50d5b7/"
                 "font/MaterialIcons-Regular.ttf")
ICON_FONT_SHA256 = ("ef149f08bdd2ff09a4e2c8573476b7b0f3fbb15b623"
                    "954ade59899e7175bedda")
# option -> (Material Icons glyph name, codepoint, badge color)
ICONS = {
    "install": ("install_mobile", 0xEB72, "#2E7CF6"),
    "wipe": ("delete_sweep", 0xE16C, "#F65E5E"),
    "backup": ("backup", 0xE864, "#12B5A5"),
    "restore": ("settings_backup_restore", 0xE8BA, "#7B61FF"),
    "mount": ("storage", 0xE1DB, "#F59E0B"),
    "settings": ("settings", 0xE8B8, "#5B8DEF"),
    "advanced": ("build", 0xE869, "#6366F1"),
    "reboot": ("restart_alt", 0xF053, "#22C55E"),
    "system": ("restart_alt", 0xF053, "#22C55E"),
    "poweroff": ("power_settings_new", 0xE8AC, "#94A3B8"),
}
MAIN_BUTTONS = ["install", "wipe", "backup", "restore",
                "mount", "settings", "advanced", "reboot"]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_pack_prototype():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "pack-prototype.py")
    spec = importlib.util.spec_from_file_location("pack_prototype",
                                                  path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def repo_file(rel):
    root = os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))
    with open(os.path.join(root, rel), "rb") as fh:
        return fh.read()


def patch_theme(xml_bytes):
    xml = xml_bytes.decode()
    removed = []

    def drop(match):
        block = match.group(0)
        param = re.search(r"tw_action_param=(\w+)", block)
        if param and param.group(1) in REMOVED_PARAMS:
            removed.append(param.group(1))
            return ""
        return block

    xml = re.sub(r"<listitem.*?</listitem>", drop, xml,
                 flags=re.S)
    assert sorted(removed) == sorted(
        list(REMOVED_PARAMS) * 2), removed
    for param in REMOVED_PARAMS:
        assert f"tw_action_param={param}" not in xml, param
        assert f"tw_reboot_param={param}" not in xml, param
    # Note 7 style: one icon tile per main menu option. The
    # tile image replaces the plain button background; the
    # button text stays centered beside the icon badge.
    for option in MAIN_BUTTONS:
        key = "{@%s_btn=" % option
        assert key in xml, option
        # Insert the image element right before the text
        # element of this option's main menu button.
        pattern = re.compile(
            r'(<button style="main_button">\s*'
            r'<placement[^/]*/>\s*)'
            r'(<text>\{@' + option + r'_btn=)')
        xml, count = pattern.subn(
            r'\1<image resource="note7_' + option + r'"/>\n'
            r'\t\t\t\t\2', xml, count=1)
        assert count == 1, option
    # Reboot page: two icon tiles, System first (default) and
    # Power Off, with the exact actions the list items had.
    reboot_tiles = """<button style="main_button">
\t\t\t\t<condition var1="tw_reboot_system" var2="1"/>
\t\t\t\t<placement x="%indent%" y="%row2a_y%"/>
\t\t\t\t<image resource="note7_system"/>
\t\t\t\t<text>{@rb_system_btn=System}</text>
\t\t\t\t<actions>
\t\t\t\t\t<action function="set">tw_back=reboot</action>
\t\t\t\t\t<action function="page">reboot_system_routine</action>
\t\t\t\t</actions>
\t\t\t</button>

\t\t\t<button style="main_button">
\t\t\t\t<condition var1="tw_reboot_poweroff" var2="1"/>
\t\t\t\t<placement x="%center_x%" y="%row2a_y%"/>
\t\t\t\t<image resource="note7_poweroff"/>
\t\t\t\t<text>{@rb_poweroff_btn=Power Off}</text>
\t\t\t\t<actions>
\t\t\t\t\t<action function="set">tw_back=reboot</action>
\t\t\t\t\t<action function="set">tw_action=reboot</action>
\t\t\t\t\t<action function="set">tw_action_param=poweroff</action>
\t\t\t\t\t<action function="set">tw_reboot_param=poweroff</action>
\t\t\t\t\t<action function="set">tw_has_action2=0</action>
\t\t\t\t\t<action function="set">tw_text1={@no_os1=No OS Installed! Are you}</action>
\t\t\t\t\t<action function="set">tw_text2={@no_ospo=sure you wish to power off?}</action>
\t\t\t\t\t<action function="set">tw_action_text1={@turning_off=Turning Off...}</action>
\t\t\t\t\t<action function="set">tw_complete_text1={@turning_off=Turning Off...}</action>
\t\t\t\t\t<action function="set">tw_slider_text={@swipe_power_off=Swipe to Power Off}</action>
\t\t\t\t\t<action function="page">rebootcheck</action>
\t\t\t\t</actions>
\t\t\t</button>"""
    page = re.search(r'<page name="reboot">.*?</page>', xml,
                     re.S)
    assert page, "reboot page"
    block = page.group(0)
    block, count = re.subn(r"<listbox.*?</listbox>",
                           reboot_tiles, block, count=1,
                           flags=re.S)
    assert count == 1
    xml = xml[:page.start()] + block + xml[page.end():]
    ET.fromstring(xml)
    return xml.encode(), removed


def patch_ui(xml_bytes):
    xml = xml_bytes.decode()
    colors = {"background_color": "#0A1E42",
              "accent_color": "#7B61FF",
              "accent_color_semitransparent": "#7B61FF30",
              "highlight_color": "#FFFFFF30",
              "caps_highlight_color": "#16294F80",
              "fileselector_linecolor": "#33508F",
              "fileselector_highlight_color": "#33508F"}
    for name, value in colors.items():
        xml, count = re.subn(
            r'(<variable name="%s" value=")[^"]*(")' % name,
            r"\g<1>" + value + r"\g<2>", xml)
        assert count == 1, name
    resources = "".join(
        '\t\t<image name="note7_%s" filename="note7_%s"/>\n'
        % (option, option) for option in ICONS)
    assert "</resources>" in xml
    xml = xml.replace("</resources>", resources + "\t</resources>",
                      1)
    xml = xml.replace("<title>Backup Naowz</title>",
                      "<title>Note 7 style, goyawifi</title>")
    xml = xml.replace(
        "<description>Default basic theme</description>",
        "<description>Galaxy Note 7 style menu, Material "
        "Icons (Apache 2.0), PM822-safe reboot</description>")
    ET.fromstring(xml)
    return xml.encode()


def patch_splash(xml_bytes):
    xml = xml_bytes.decode()
    xml = xml.replace('value="#222222"', 'value="#0A1E42"')
    xml = xml.replace('value="#555555"', 'value="#16294F"')
    xml = xml.replace('value="#0090CA"', 'value="#7B61FF"')
    ET.fromstring(xml)
    return xml.encode()


ENGLISH_LABELS = {
    "install_btn": "Install", "wipe_btn": "Wipe",
    "backup_btn": "Backup", "restore_btn": "Restore",
    "mount_btn": "Mount", "settings_btn": "Settings",
    "advanced_btn": "Advanced", "reboot_btn": "Reboot",
    "rb_system_btn": "System", "rb_poweroff_btn": "Power Off",
}
# Visible-text sweep: no French UI string may survive in the
# theme, the language file, the guard scripts or the ZIP text.
FRENCH_MARKERS = ("Sauvergarder", "Sauvegarde", "Montage",
                  "Paramètres", "Avancé", "Redémarrer",
                  "Éteindre", "Formater", "Restaurer",
                  "Français", "fr.xml")


def check_english(en_bytes):
    xml = en_bytes.decode()
    for key, label in ENGLISH_LABELS.items():
        assert f'name="{key}">{label}<' in xml, (key, label)
    ET.fromstring(xml)
    return en_bytes


def french_sweep(named_texts):
    hits = []
    for name, data in named_texts.items():
        text = data.decode(errors="replace")
        for marker in FRENCH_MARKERS:
            if marker in text:
                hits.append(f"{name}: {marker}")
    assert not hits, hits
    return {"files_checked": sorted(named_texts),
            "markers": list(FRENCH_MARKERS), "hits": []}


def render_tile(font_bytes, codepoint, badge, size=(225, 117)):
    """Draw one Note 7 style tile: navy rounded card, colored
    circular badge, white Material Icons glyph. Drawn by code
    from the pinned Apache-2.0 icon font; no other artwork."""
    from PIL import Image, ImageDraw, ImageFont
    scale = 4
    w, h = size[0] * scale, size[1] * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    top, bottom = (22, 41, 79), (13, 30, 66)
    for y in range(h):
        ratio = y / max(h - 1, 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * ratio)
                      for i in range(3)) + (255,)
        draw.line([(0, y), (w, y)], fill=color)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, w - 1, h - 1], radius=18 * scale, fill=255)
    img.putalpha(mask)
    draw = ImageDraw.Draw(img)
    if badge is not None:
        cx, cy, r = 28 * scale, h // 2, 23 * scale
        draw.ellipse([cx - r, cy - r, cx + r, cy + r],
                     fill=badge)
        font = ImageFont.truetype(io.BytesIO(font_bytes),
                                  34 * scale)
        glyph = chr(codepoint)
        box = draw.textbbox((0, 0), glyph, font=font)
        draw.text((cx - (box[2] - box[0]) / 2 - box[0],
                   cy - (box[3] - box[1]) / 2 - box[1]),
                  glyph, font=font, fill="#FFFFFF")
    img = img.resize(size, Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


def patch_ramdisk(pp, ramdisk_xz, icon_font):
    raw = lzma.decompress(ramdisk_xz, format=lzma.FORMAT_XZ)
    entries = pp.cpio_entries(raw)
    assert entries[-1][0] == "TRAILER!!!"
    by_name = {e[0]: e for e in entries}
    for needed in ("system/bin/recovery", "system/bin/reboot",
                   "twres/portrait.xml",
                   "twres/languages/en.xml",
                   "system/etc/recovery.fstab"):
        assert needed in by_name, needed
    upstream = {e[0]: sha256(e[2]) for e in entries}

    guard = repo_file("recovery/reboot-guard.sh")
    assert b"reboot,recovery_done" in guard
    changed = {}
    # Theme: hide every software reboot target except System
    # (first, the default) and Power Off.
    theme, removed = patch_theme(by_name["twres/portrait.xml"][2])
    by_name["twres/portrait.xml"][2] = theme
    changed["twres/portrait.xml"] = "reboot entries removed: " \
        + ", ".join(sorted(set(removed))) \
        + " (both pages); Note 7 icon tiles on main and " \
          "reboot pages"
    # Note 7 style colors, icon resources, splash, English
    # labels, and the plain tile behind every other button.
    by_name["twres/ui.xml"][2] = patch_ui(
        by_name["twres/ui.xml"][2])
    changed["twres/ui.xml"] = "Note 7 colors and icon resources"
    by_name["twres/splash.xml"][2] = patch_splash(
        by_name["twres/splash.xml"][2])
    changed["twres/splash.xml"] = "Note 7 splash colors"
    check_english(by_name["twres/languages/en.xml"][2])
    # English only: drop every other language file. A saved
    # non-English setting then falls back to the English
    # strings built into the theme.
    removed_languages = sorted(
        name for name in by_name
        if name.startswith("twres/languages/")
        and name.endswith(".xml")
        and name != "twres/languages/en.xml")
    assert "twres/languages/fr.xml" in removed_languages
    entries[:] = [e for e in entries
                  if e[0] not in removed_languages]
    for name in removed_languages:
        del by_name[name]
    for plain, size in (("twres/images/main_button.png",
                         (225, 117)),
                        ("twres/images/"
                         "main_button_half_height.png",
                         (225, 78)),
                        ("twres/images/"
                         "main_button_half_height_"
                         "full_width.png",
                         (450, 78))):
        if plain in by_name:
            by_name[plain][2] = render_tile(
                icon_font, 0, None, size=size)
            changed[plain] = "plain Note 7 tile"
    # adb shell reboot command guard.
    by_name["system/bin/reboot"][2] = repo_file(
        "recovery/reboot-command.sh")
    changed["system/bin/reboot"] = "PM822-safe reboot command"
    # Reboot hooks, inserted before the trailer with the same
    # ownership and mode as the other system/bin executables.
    template = list(by_name["system/bin/recovery"][1])
    max_ino = max(e[1][0] for e in entries)
    added = {}
    hooks = {name: guard for name in HOOKS}
    hooks["poweroff.sh"] = repo_file("recovery/poweroff-guard.sh")
    for name, data in hooks.items():
        path = "system/bin/" + name
        assert path not in by_name, path
        max_ino += 1
        fields = list(template)
        fields[0] = max_ino
        fields[1] = 0o100755
        entries.insert(-1, [path, fields, data])
        by_name[path] = entries[-2]
        added[path] = "reboot hook" if name != "poweroff.sh" \
            else "power-off sync hook"
    # One icon tile per menu option, drawn from the pinned
    # Material Icons font (Apache 2.0).
    image_template = list(
        by_name["twres/images/main_button.png"][1])
    for option, (glyph, codepoint, badge) in ICONS.items():
        path = "twres/images/note7_%s.png" % option
        assert path not in by_name, path
        max_ino += 1
        fields = list(image_template)
        fields[0] = max_ino
        fields[1] = 0o100644
        data = render_tile(icon_font, codepoint, badge)
        entries.insert(-1, [path, fields, data])
        by_name[path] = entries[-2]
        added[path] = "Note 7 tile, Material Icons %s" % glyph
    # Keep the ramdisk inventories honest.
    listing = "\n".join(
        line for line in
        by_name["ramdisk-files.txt"][2].decode().splitlines()
        if line not in removed_languages) + "\n"
    for path in added:
        if path not in listing.splitlines():
            listing += path + "\n"
    by_name["ramdisk-files.txt"][2] = listing.encode()
    sums = []
    for line in by_name["ramdisk-files.sha256sum"][2] \
            .decode().splitlines():
        digest, _, path = line.partition("  ./")
        if path in changed or path in added \
                or path in removed_languages:
            continue
        if path in ("ramdisk-files.txt",
                    "ramdisk-files.sha256sum"):
            continue
        sums.append(line)
    for path in list(changed) + list(added) + \
            ["ramdisk-files.txt"]:
        sums.append(f"{sha256(by_name[path][2])}  ./{path}")
    by_name["ramdisk-files.sha256sum"][2] = \
        ("\n".join(sums) + "\n").encode()
    changed["ramdisk-files.txt"] = "inventory updated"
    changed["ramdisk-files.sha256sum"] = "inventory updated"

    # Proof: nothing else moved.
    for name, entry in by_name.items():
        if name in changed or name in added:
            continue
        assert sha256(entry[2]) == upstream[name], name
    for keep in ("system/bin/recovery", "system/bin/init",
                 "system/etc/recovery.fstab",
                 "init.recovery.pxa988.rc"):
        assert sha256(by_name[keep][2]) == upstream[keep], keep

    new_raw = pp.cpio_build(entries)
    # Same XZ container family as upstream (CRC32 check).
    new_xz = lzma.compress(new_raw, format=lzma.FORMAT_XZ,
                           check=lzma.CHECK_CRC32, preset=9)
    sweep = french_sweep({
        name: by_name[name][2] for name in (
            "twres/portrait.xml", "twres/ui.xml",
            "twres/splash.xml", "twres/languages/en.xml",
            "system/bin/reboot")})
    report = {"entries": len(entries) - 1,
              "changed": changed, "added": added,
              "removed_languages": removed_languages,
              "english_labels": ENGLISH_LABELS,
              "french_sweep": sweep,
              "ramdisk_cpio_bytes": len(new_raw),
              "ramdisk_xz_bytes": len(new_xz),
              "twrp_binary_sha256":
                  upstream["system/bin/recovery"]}
    return new_xz, report


def updater_script(build):
    return f"""ui_print("========================================");
ui_print("  TWRP recovery, PM822 fix - build {build}");
ui_print("  Galaxy Tab 3 Lite SM-T110 (goyawifi)");
ui_print("  Upstream samsung-goya TWRP 3.7.0,");
ui_print("  ramdisk patched: every reboot goes");
ui_print("  to the system with recovery_done,");
ui_print("  no software reboot to recovery or");
ui_print("  download. Note 7 style icon menu,");
ui_print("  English only.");
ui_print("  Untested on hardware.");
ui_print("========================================");
assert(getprop("ro.product.device") == "goyawifi" ||
       getprop("ro.build.product") == "goyawifi" ||
       abort("This package is for goyawifi (SM-T110) only."));
ui_print("[1/2] Writing recovery to RECOVERY partition...");
package_extract_file("recovery.img", "{RECOVERY_DEVICE}");
ui_print("[2/2] Done. Nothing else was touched:");
ui_print("  boot, system and data are unchanged.");
ui_print("");
ui_print("Now choose Reboot, then System, once.");
ui_print("Do not power off first: that reboot");
ui_print("clears the sticky PMIC flag. Afterwards");
ui_print("enter recovery with Volume Up + Home +");
ui_print("Power. The reboot menu then offers");
ui_print("System first and Power Off only.");
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-number", type=int, required=True)
    ap.add_argument("--twrp-img",
                    help="local twrp-goyawifi.img; downloaded "
                         "from the pinned release if omitted")
    ap.add_argument("--installer-zip", required=True,
                    help="a previous build ZIP to take the real "
                         "edify update-binary from")
    ap.add_argument("--icon-font",
                    help="local MaterialIcons-Regular.ttf; "
                         "downloaded from the pinned commit "
                         "if omitted")
    ap.add_argument("--key-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    pp = load_pack_prototype()
    os.makedirs(args.out_dir, exist_ok=True)

    if args.twrp_img:
        img = open(args.twrp_img, "rb").read()
    else:
        with urllib.request.urlopen(TWRP_URL) as resp:
            img = resp.read()
    assert len(img) == TWRP_SIZE, len(img)
    assert sha256(img) == TWRP_SHA256, sha256(img)
    kernel, ramdisk, cmdline, addrs, name = pp.parse_boot(img)
    assert name == b"goyawifi", name

    if args.icon_font:
        icon_font = open(args.icon_font, "rb").read()
    else:
        with urllib.request.urlopen(ICON_FONT_URL) as resp:
            icon_font = resp.read()
    assert sha256(icon_font) == ICON_FONT_SHA256, \
        sha256(icon_font)

    new_ramdisk, ramdisk_report = patch_ramdisk(
        pp, ramdisk, icon_font)
    new_img = pp.pack_boot(kernel, new_ramdisk, cmdline, addrs,
                           name=b"goyawifi")
    assert len(new_img) <= RECOVERY_PARTITION_SIZE, len(new_img)
    k2, r2, c2, a2, n2 = pp.parse_boot(new_img)
    assert k2 == kernel and c2 == cmdline and a2 == addrs
    assert n2 == b"goyawifi" and r2 == new_ramdisk

    src = zipfile.ZipFile(args.installer_zip)
    names = src.namelist()
    entry = META + "update-binary-installer"
    if entry not in names:
        entry = META + "update-binary"
    installer = src.read(entry)
    assert installer[:4] == b"\x7fELF"

    key, cert, cert_der = pp.ensure_key(args.key_dir)
    report = {"build": args.build_number,
              "upstream": {"version": "3.7.0", "tag": TWRP_TAG,
                           "source": TWRP_URL, "size": len(img),
                           "sha256": TWRP_SHA256},
              "recovery_img": {
                  "size": len(new_img),
                  "sha256": sha256(new_img),
                  "partition_size": RECOVERY_PARTITION_SIZE,
                  "spare_bytes":
                      RECOVERY_PARTITION_SIZE - len(new_img),
                  "name": "goyawifi",
                  "kernel_sha256": sha256(kernel),
                  "kernel_byte_identical_to_upstream": True,
                  "cmdline": cmdline.decode()},
              "ramdisk": ramdisk_report,
              "recovery_device": RECOVERY_DEVICE,
              "untested_on_hardware": True}

    rom_path = os.path.join(
        args.out_dir,
        f"t110-oneui9-build{args.build_number}-recovery.zip")
    exec_attr = (0o100755 & 0xFFFF) << 16
    with zipfile.ZipFile(rom_path, "w",
                         zipfile.ZIP_DEFLATED) as out:
        info = zipfile.ZipInfo(META + "update-binary")
        info.external_attr = exec_attr
        info.compress_type = zipfile.ZIP_STORED
        out.writestr(info, installer)
        out.writestr(META + "updater-script",
                     updater_script(args.build_number))
        info = zipfile.ZipInfo("recovery.img")
        info.compress_type = zipfile.ZIP_STORED
        out.writestr(info, new_img)
        out.writestr("META-INF/com/android/otacert", cert_der)

    check = zipfile.ZipFile(rom_path)
    assert check.testzip() is None
    assert check.read("recovery.img") == new_img
    assert check.read(META + "update-binary") == installer
    assert RECOVERY_DEVICE.encode() in check.read(
        META + "updater-script")

    los_path = os.path.join(
        args.out_dir,
        f"t110-oneui9-build{args.build_number}"
        "-recovery-losrecovery.zip")
    shutil.copyfile(rom_path, los_path)
    sig_len = pp.whole_file_sign(rom_path, key, cert)
    size, digest = pp.file_sha256(rom_path)
    report["zip"] = {"size": size, "sha256": digest,
                     "pkcs7_signature_bytes": sig_len,
                     "whole_file_signed": True,
                     "for_recovery": "project key (TWRP does not "
                                     "verify by default)"}
    tkey, tcert, _ = pp.fetch_testkey(args.key_dir)
    tsig_len = pp.whole_file_sign(los_path, tkey, tcert)
    tsize, tdigest = pp.file_sha256(los_path)
    report["zip_losrecovery"] = {
        "size": tsize, "sha256": tdigest,
        "pkcs7_signature_bytes": tsig_len,
        "whole_file_signed": True,
        "for_recovery": "base LineageOS Recovery (public AOSP "
                        "testkey, no authenticity guarantee)"}
    region = pp.signed_region_sha256(rom_path)
    assert region == pp.signed_region_sha256(los_path)
    report["signed_region_sha256"] = region
    with open(os.path.join(args.out_dir, "recovery-report.json"),
              "w") as fh:
        json.dump(report, fh, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
