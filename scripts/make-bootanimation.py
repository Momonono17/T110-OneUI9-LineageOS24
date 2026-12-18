#!/usr/bin/env python3
"""Generate a Samsung-style portrait boot animation from scratch.

The donor firmware ships Samsung's proprietary QMG format
(system/media/bootsamsung.qmg), which the LineageOS bootanimation
binary cannot read. Instead of shipping Samsung assets, this script
recreates the classic look with code only: white SAMSUNG wordmark,
letter-spaced, centered on black, fading in, then a gentle pulse
loop. No Samsung file is used or committed; frames are generated
locally at pack time.

Target: SM-T110 panel, portrait 600x1024. Output is a standard
Android bootanimation.zip (stored entries, desc.txt + PNG frames):
part0 plays once (fade-in), part1 loops until boot completes.
"""
import argparse
import io
import zipfile

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, FPS = 600, 1024, 30
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
]
TEXT = "SAMSUNG"
TRACKING = 14  # extra letter spacing, px


def load_font(size):
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def frame(alpha):
    img = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    size = 64
    font = load_font(size)
    widths = [draw.textlength(ch, font=font) for ch in TEXT]
    total = sum(widths) + TRACKING * (len(TEXT) - 1)
    while total > WIDTH - 80 and size > 20:
        size -= 4
        font = load_font(size)
        widths = [draw.textlength(ch, font=font) for ch in TEXT]
        total = sum(widths) + TRACKING * (len(TEXT) - 1)
    bbox = draw.textbbox((0, 0), TEXT, font=font)
    x = (WIDTH - total) / 2
    y = (HEIGHT - (bbox[3] - bbox[1])) / 2 - bbox[1]
    color = (alpha, alpha, alpha)
    for ch, w in zip(TEXT, widths):
        draw.text((x, y), ch, font=font, fill=color)
        x += w + TRACKING
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="bootanimation.zip path")
    args = ap.parse_args()

    fade = [round(255 * i / 29) for i in range(30)]          # 1 s fade-in
    pulse = [round(255 - 55 * abs(15 - i) / 15) for i in range(30)]
    desc = f"{WIDTH} {HEIGHT} {FPS}\np 1 0 part0\np 0 0 part1\n"
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_STORED) as z:
        z.writestr("desc.txt", desc)
        for i, a in enumerate(fade):
            z.writestr(f"part0/{i:03d}.png", frame(a))
        for i, a in enumerate(pulse):
            z.writestr(f"part1/{i:03d}.png", frame(a))
    print(f"wrote {args.out}: {WIDTH}x{HEIGHT} portrait, {FPS} fps, "
          f"{len(fade)} fade frames + {len(pulse)} loop frames")


if __name__ == "__main__":
    main()
