#!/usr/bin/env python3
"""Render Material Icons glyphs (Google, Apache License 2.0,
pinned commit, font verified by SHA-256) into
recovery/t110-icons.h. See recovery/README.md."""
import urllib.request, hashlib
url="https://raw.githubusercontent.com/google/material-design-icons/10ecc14790612ca8fd164e3f4ffe9c16fc50d5b7/font/MaterialIcons-Regular.ttf"
try: font=open('/tmp/MaterialIcons-Regular.ttf','rb').read()
except: font=urllib.request.urlopen(url).read(); open('/tmp/MaterialIcons-Regular.ttf','wb').write(font)
assert hashlib.sha256(font).hexdigest()=="ef149f08bdd2ff09a4e2c8573476b7b0f3fbb15b623954ade59899e7175bedda"
from PIL import Image, ImageDraw, ImageFont
icons=[("install",0xEB72),("wipe",0xE16C),("backup",0xE864),("restore",0xE8BA),("mount",0xE1DB),("settings",0xE8B8),("advanced",0xE869),("reboot",0xF053),("poweroff",0xE8AC)]
out=["/* Menu icon glyphs: Material Icons by Google, Apache License 2.0,",
" * pinned commit 10ecc14790612ca8fd164e3f4ffe9c16fc50d5b7,",
" * rendered to 48x48 alpha bitmaps by scripts/make-recovery-icons.py.",
" * No Samsung artwork, no generated image. */",
"#define ICON_W 48","#define ICON_H 48","#define ICON_COUNT 9",
"static const unsigned char icon_alpha[ICON_COUNT][ICON_W*ICON_H] = {"]
f=ImageFont.truetype('/tmp/MaterialIcons-Regular.ttf',44)
for name,cp in icons:
    im=Image.new('L',(48,48),0); d=ImageDraw.Draw(im)
    d.text((24,24),chr(cp),font=f,fill=255,anchor='mm')
    px=list(im.getdata()); assert sum(px)>1000,(name,sum(px))
    out.append("/* %s */ {"%name+",".join(str(v) for v in px)+"},")
out.append("};")
import os; open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','recovery','t110-icons.h'),'w').write("\n".join(out)+"\n")
print("icons ok")
