"""Night Shift Operator retro-futuristic mission patch -> /output/entry.png.

Gate: whole PNG/JPEG, <= 1 MiB, <= 1024x1024.
Drawn deterministically with PIL at 3x supersample, downscaled to 1024.
"""
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFont

S = 3  # supersample factor
W = 1024

NAVY = (11, 29, 58)
NAVY2 = (18, 46, 88)
CREAM = (244, 233, 212)
ORANGE = (255, 122, 41)
TEAL = (46, 196, 182)
RED = (232, 59, 59)
GOLD = (255, 197, 66)
INK = (8, 18, 38)


def font(size, bold=True):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size=size)


def pt(x, y):
    return (x * S, y * S)


def curved_text(img, text, cx, cy, radius, fnt, fill, start_deg, end_deg, flip=False):
    """Draw text along a circular arc, letters upright relative to radius."""
    n = len(text)
    for i, ch in enumerate(text):
        t = i / max(n - 1, 1)
        ang = math.radians(start_deg + (end_deg - start_deg) * t)
        x = cx + radius * math.cos(ang)
        y = cy + radius * math.sin(ang)
        # render char on its own tile then rotate
        tile = Image.new("RGBA", (fnt.size * 2, fnt.size * 2), (0, 0, 0, 0))
        td = ImageDraw.Draw(tile)
        td.text((fnt.size, fnt.size), ch, font=fnt, fill=fill, anchor="mm")
        rot = -math.degrees(ang) - 90
        if flip:
            rot = -math.degrees(ang) + 90
        tile = tile.rotate(rot, resample=Image.BICUBIC, expand=False)
        img.paste(tile, (int(x - fnt.size), int(y - fnt.size)), tile)


def star(d, cx, cy, r, fill):
    pts = []
    for i in range(10):
        ang = math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(ang), cy - rr * math.sin(ang)))
    d.polygon(pts, fill=fill)


def main():
    img = Image.new("RGB", (W * S, W * S), NAVY)
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = W * S / 2, W * S / 2

    # retro sunburst rays behind patch
    for i in range(36):
        a0 = i * (2 * math.pi / 36)
        a1 = a0 + (2 * math.pi / 36) * 0.5
        r = W * S * 0.75
        col = (20, 52, 100) if i % 2 == 0 else (14, 38, 76)
        d.polygon([(cx, cy),
                   (cx + r * math.cos(a0), cy + r * math.sin(a0)),
                   (cx + r * math.cos(a1), cy + r * math.sin(a1))], fill=col)

    # starfield
    rng = random.Random(2087)
    for _ in range(160):
        x, y = rng.uniform(0, W * S), rng.uniform(0, W * S)
        r = rng.uniform(1.2, 3.4) * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=(230, 238, 255, rng.randint(90, 220)))

    # patch disc: cream merrowed edge + navy field
    R = 470 * S
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=CREAM)
    # stitch dashes on the cream ring
    for i in range(72):
        a = i * 2 * math.pi / 72
        r1, r2 = R - 26 * S, R - 10 * S
        d.line([(cx + r1 * math.cos(a), cy + r1 * math.sin(a)),
                (cx + r2 * math.cos(a), cy + r2 * math.sin(a))],
               fill=(190, 60, 50), width=5 * S)
    R2 = 428 * S
    d.ellipse([cx - R2, cy - R2, cx + R2, cy + R2], fill=NAVY2)
    d.ellipse([cx - R2, cy - R2, cx + R2, cy + R2], outline=GOLD, width=4 * S)

    # inner stars inside patch
    for _ in range(70):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(60, 400) * S
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        r = rng.uniform(1.0, 2.6) * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=(235, 242, 255, rng.randint(120, 230)))

    # ---- emblem: robot operator head over a crescent moon, orbit ring ----
    # crescent moon (behind head, upper right)
    mx, my, mr = cx - 258 * S, cy - 148 * S, 84 * S
    d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=GOLD)
    d.ellipse([mx - mr + 48 * S, my - mr - 14 * S, mx + mr + 48 * S, my + mr - 14 * S], fill=NAVY2)

    # orbit ring (tilted ellipse) behind head
    ring = Image.new("RGBA", (W * S, W * S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rw, rh = 330 * S, 96 * S
    rd.ellipse([cx - rw, cy + 40 * S - rh, cx + rw, cy + 40 * S + rh], outline=TEAL, width=14 * S)
    ring = ring.rotate(18, resample=Image.BICUBIC, center=(cx, cy + 40 * S))
    img.paste(ring, (0, 0), ring)
    d = ImageDraw.Draw(img, "RGBA")

    # robot head: rounded-square helmet
    hw, hh = 215 * S, 195 * S
    hx, hy = cx, cy - 12 * S
    d.rounded_rectangle([hx - hw, hy - hh, hx + hw, hy + hh], radius=90 * S,
                        fill=(232, 238, 248), outline=INK, width=10 * S)
    # helmet crown stripe
    d.rounded_rectangle([hx - hw, hy - hh, hx + hw, hy - hh + 62 * S], radius=90 * S, fill=ORANGE)
    d.rectangle([hx - hw, hy - hh + 40 * S, hx + hw, hy - hh + 62 * S], fill=ORANGE)
    # antenna
    d.line([(hx, hy - hh), (hx, hy - hh - 66 * S)], fill=INK, width=10 * S)
    star(d, hx, hy - hh - 92 * S, 30 * S, RED)
    # side ear caps
    for sgn in (-1, 1):
        ex = hx + sgn * (hw + 8 * S)
        d.rounded_rectangle([ex - 26 * S, hy - 40 * S, ex + 26 * S, hy + 40 * S],
                            radius=16 * S, fill=TEAL, outline=INK, width=7 * S)
    # visor: dark band with two glowing eyes (one wink = night shift charm)
    d.rounded_rectangle([hx - 160 * S, hy - 78 * S, hx + 160 * S, hy + 30 * S],
                        radius=48 * S, fill=INK)
    # left eye: bright round
    d.ellipse([hx - 118 * S, hy - 52 * S, hx - 58 * S, hy + 8 * S], fill=TEAL)
    d.ellipse([hx - 104 * S, hy - 42 * S, hx - 82 * S, hy - 20 * S], fill=(255, 255, 255))
    # right eye: happy arc (awake, cheerful)
    d.arc([hx + 56 * S, hy - 54 * S, hx + 120 * S, hy + 10 * S], start=200, end=340,
          fill=GOLD, width=13 * S)
    # mouth: small grille
    for i in range(3):
        yy = hy + 78 * S + i * 22 * S
        d.line([(hx - 52 * S, yy), (hx + 52 * S, yy)], fill=INK, width=9 * S)
    # cheek bolts
    for sgn in (-1, 1):
        bx = hx + sgn * 150 * S
        d.ellipse([bx - 12 * S, hy + 86 * S, bx + 12 * S, hy + 110 * S], fill=ORANGE, outline=INK, width=4 * S)

    # front half of orbit ring crossing in front of head bottom
    ring2 = Image.new("RGBA", (W * S, W * S), (0, 0, 0, 0))
    rd2 = ImageDraw.Draw(ring2)
    rd2.arc([cx - rw, cy + 40 * S - rh, cx + rw, cy + 40 * S + rh], start=15, end=165,
            fill=TEAL, width=14 * S)
    ring2 = ring2.rotate(18, resample=Image.BICUBIC, center=(cx, cy + 40 * S))
    img.paste(ring2, (0, 0), ring2)
    d = ImageDraw.Draw(img, "RGBA")
    # little satellite dot on the ring
    d.ellipse([cx - 318 * S, cy + 100 * S, cx - 282 * S, cy + 136 * S], fill=RED, outline=CREAM, width=5 * S)

    # rocket trail swoosh lower-left
    d.arc([cx - 380 * S, cy - 60 * S, cx - 60 * S, cy + 300 * S], start=100, end=210,
          fill=(255, 255, 255, 160), width=7 * S)

    # ---- lettering ----
    f_top = font(64 * S)
    curved_text(img, "NIGHT SHIFT OPERATOR", cx, cy, 372 * S, f_top, CREAM, -168, -12)
    d = ImageDraw.Draw(img, "RGBA")
    star(d, cx - 392 * S, cy, 22 * S, ORANGE)
    star(d, cx + 392 * S, cy, 22 * S, ORANGE)

    # bottom ribbon banner
    by = cy + 212 * S
    d.polygon([(cx - 300 * S, by), (cx + 300 * S, by), (cx + 262 * S, by + 78 * S),
               (cx - 262 * S, by + 78 * S)], fill=RED, outline=INK, width=6 * S)
    d.polygon([(cx - 300 * S, by), (cx - 356 * S, by + 18 * S), (cx - 322 * S, by + 58 * S),
               (cx - 262 * S, by + 78 * S)], fill=(170, 34, 34), outline=INK, width=5 * S)
    d.polygon([(cx + 300 * S, by), (cx + 356 * S, by + 18 * S), (cx + 322 * S, by + 58 * S),
               (cx + 262 * S, by + 78 * S)], fill=(170, 34, 34), outline=INK, width=5 * S)
    f_ban = font(44 * S)
    d.text((cx, by + 40 * S), "WHILE YOU SLEEP, WE FLY", font=f_ban, fill=(255, 255, 255), anchor="mm")
    f_bot = font(40 * S)
    curved_text(img, "AUTONOMOUS OPS", cx, cy, 390 * S, f_bot, GOLD, 124, 56, flip=True)

    out_img = img.resize((W, W), Image.LANCZOS)
    assert out_img.size == (1024, 1024)

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        probe = os.path.join(out_dir, ".probe")
        open(probe, "w").close()
        os.remove(probe)
    except OSError:
        out_dir = os.getcwd()
    path = os.path.join(out_dir, "entry.png")
    out_img.save(path, format="PNG", optimize=True)
    size = os.path.getsize(path)
    assert size <= 1_048_576, f"PNG too large: {size}"
    print(f"wrote {path} ({size} bytes, 1024x1024)")


if __name__ == "__main__":
    sys.exit(main())
