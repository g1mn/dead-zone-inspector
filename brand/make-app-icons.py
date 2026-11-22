"""App icons from the brand mark (brand/mark-512.png, kit 2026-11-20, mark-1b). Needs Pillow.
  python3 brand/make-app-icons.py
Writes app/public/icons/: icon-192.png and icon-512.png (mark on the app background #0f1417, 8% margin),
icon-maskable-512.png (mark inside the 80% safe zone, full background), favicon-32.png and apple-touch-icon-180.png
(copies of the kit favicons). Replaces the triangle icons that app/scripts/make-icons.mjs drew on 11-12.
"""
import os
import shutil
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "app", "public", "icons")
BG = (15, 20, 23, 255)
mark = Image.open(os.path.join(HERE, "mark-512.png")).convert("RGBA")


def icon(size, inner):
    c = Image.new("RGBA", (size, size), BG)
    m = mark.resize((inner, inner), Image.LANCZOS)
    c.alpha_composite(m, ((size - inner) // 2, (size - inner) // 2))
    return c.convert("RGB")


icon(192, round(192 * 0.84)).save(os.path.join(OUT, "icon-192.png"), optimize=True)
icon(512, round(512 * 0.84)).save(os.path.join(OUT, "icon-512.png"), optimize=True)
icon(512, round(512 * 0.62)).save(os.path.join(OUT, "icon-maskable-512.png"), optimize=True)
shutil.copyfile(os.path.join(HERE, "favicon-32.png"), os.path.join(OUT, "favicon-32.png"))
shutil.copyfile(os.path.join(HERE, "favicon-180.png"), os.path.join(OUT, "apple-touch-icon-180.png"))
print("icons written to", os.path.normpath(OUT))
