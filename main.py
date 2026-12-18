"""Night Shift Operator retro-futuristic mission patch -> /output/entry.png.

Gate: whole PNG/JPEG, <= 1 MiB, <= 1024x1024.

Pure standard library on purpose: the grader runs this in the pinned
python:3.13-slim image (python3 -P -s /bot/main.py), which carries no
Pillow and no system fonts, so the drawing is done with a small
built-in rasterizer (scanline fills, stamped strokes, a stroke font)
and a zlib PNG encoder. Drawn at 2x supersample, box-downscaled to
1024x1024. Deterministic: fixed seed, no clock, no network.
"""
import math
import os
import random
import struct
import sys
import zlib

S = 2  # supersample factor
W = 1024

NAVY = (11, 29, 58)
NAVY2 = (18, 46, 88)
CREAM = (244, 233, 212)
ORANGE = (255, 122, 41)
TEAL = (46, 196, 182)
RED = (232, 59, 59)
GOLD = (255, 197, 66)
INK = (8, 18, 38)
HEAD = (232, 238, 248)


def X(v):
    return v * S


class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bytes(bg) * (w * h))

    def span(self, y, x0, x1, color, alpha=None):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(math.floor(x0)))
        x1 = min(self.w - 1, int(math.ceil(x1)))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha is None:
            self.px[i:i + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            r, g, b = color
            px = self.px
            for k in range(n):
                j = i + k * 3
                px[j] = int(px[j] * (1 - a) + r * a)
                px[j + 1] = int(px[j + 1] * (1 - a) + g * a)
                px[j + 2] = int(px[j + 2] * (1 - a) + b * a)

    def fill_rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, color)

    def fill_ellipse(self, cx, cy, rx, ry, color, alpha=None):
        y0 = int(math.floor(cy - ry))
        y1 = int(math.ceil(cy + ry))
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if t < -1 or t > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, cx - dx, cx + dx, color, alpha)

    def disc(self, cx, cy, r, color, alpha=None):
        self.fill_ellipse(cx, cy, r, r, color, alpha)

    def thick_line(self, x0, y0, x1, y1, width, color, alpha=None):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.0, width / 3.0)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color, alpha)

    def fill_polygon(self, pts, color):
        ys = [p[1] for p in pts]
        y0 = int(math.floor(min(ys)))
        y1 = int(math.ceil(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if (y_a <= yc < y_b) or (y_b <= yc < y_a):
                    xs.append(x_a + (yc - y_a) * (x_b - x_a) / (y_b - y_a))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], color)

    def polygon_outline(self, pts, width, color):
        n = len(pts)
        for i in range(n):
            x_a, y_a = pts[i]
            x_b, y_b = pts[(i + 1) % n]
            self.thick_line(x_a, y_a, x_b, y_b, width, color)

    def ellipse_arc(self, cx, cy, rx, ry, a0, a1, width, color,
                    rot=0.0, alpha=None):
        """Stamp an elliptical arc; angles in radians, screen coords."""
        cr = math.cos(rot)
        sr = math.sin(rot)
        approx = math.pi * (rx + ry) * abs(a1 - a0) / (2 * math.pi)
        steps = max(8, int(approx / max(1.0, width / 3.0)))
        r = width / 2.0
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            ex = rx * math.cos(t)
            ey = ry * math.sin(t)
            self.disc(cx + ex * cr - ey * sr, cy + ex * sr + ey * cr,
                      r, color, alpha)

    def _rr_span(self, x0, y0, x1, y1, r, y):
        """Horizontal span of a rounded rect on row y, or None."""
        if y < y0 or y > y1:
            return None
        dx = 0.0
        if y < y0 + r:
            dy = (y0 + r) - y
            dx = r - math.sqrt(max(0.0, r * r - dy * dy))
        elif y > y1 - r:
            dy = y - (y1 - r)
            dx = r - math.sqrt(max(0.0, r * r - dy * dy))
        return (x0 + dx, x1 - dx)

    def rounded_rect(self, x0, y0, x1, y1, r, color):
        for y in range(int(math.floor(y0)), int(math.ceil(y1)) + 1):
            sp = self._rr_span(x0, y0, x1, y1, r, y)
            if sp:
                self.span(y, sp[0], sp[1], color)

    def rounded_rect_rows(self, x0, y0, x1, y1, r, ya, yb, color):
        """Fill only rows ya..yb of a rounded rect (for clipped bands)."""
        for y in range(int(math.floor(ya)), int(math.ceil(yb)) + 1):
            sp = self._rr_span(x0, y0, x1, y1, r, y)
            if sp:
                self.span(y, sp[0], sp[1], color)

    def rounded_rect_outline(self, x0, y0, x1, y1, r, width, color):
        pts = []
        corners = [(x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                   (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)]
        for ccx, ccy, start in corners:
            for k in range(9):
                a = math.radians(start + k * 90 / 8)
                pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
        self.polygon_outline(pts, width, color)


# ---- stroke font: glyphs on a 6-unit cap height, y down ----
# char -> (width_units, [polylines])
GLYPHS = {
    "A": (4, [[(0, 6), (2, 0), (4, 6)], [(1.0, 4), (3.0, 4)]]),
    "C": (4, [[(4, 1.4), (2.9, 0.2), (1.1, 0.2), (0.1, 1.8), (0.1, 4.2),
               (1.1, 5.8), (2.9, 5.8), (4, 4.6)]]),
    "E": (4, [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.2, 3)]]),
    "F": (4, [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3.2, 3)]]),
    "G": (4, [[(4, 1.4), (2.9, 0.2), (1.1, 0.2), (0.1, 1.8), (0.1, 4.2),
               (1.1, 5.8), (2.9, 5.8), (4, 4.9), (4, 3.2), (2.4, 3.2)]]),
    "H": (4, [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]]),
    "I": (4, [[(2, 0), (2, 6)], [(0.7, 0), (3.3, 0)], [(0.7, 6), (3.3, 6)]]),
    "L": (4, [[(0, 0), (0, 6), (4, 6)]]),
    "M": (5, [[(0, 6), (0, 0), (2.5, 3.1), (5, 0), (5, 6)]]),
    "N": (4, [[(0, 6), (0, 0), (4, 6), (4, 0)]]),
    "O": (4, [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5),
               (0, 1), (1, 0)]]),
    "P": (4, [[(0, 6), (0, 0), (3.3, 0), (4, 1), (4, 2.2), (3.3, 3.2),
               (0, 3.2)]]),
    "R": (4, [[(0, 6), (0, 0), (3.3, 0), (4, 1), (4, 2.2), (3.3, 3.2),
               (0, 3.2)], [(2.1, 3.2), (4, 6)]]),
    "S": (4, [[(4, 1.2), (3, 0.2), (1, 0.2), (0.2, 1.3), (0.6, 2.7),
               (3.4, 3.4), (4, 4.6), (3, 5.8), (1, 5.8), (0, 4.8)]]),
    "T": (4, [[(0, 0), (4, 0)], [(2, 0), (2, 6)]]),
    "U": (4, [[(0, 0), (0, 4.6), (1, 6), (3, 6), (4, 4.6), (4, 0)]]),
    "W": (5, [[(0, 0), (1.2, 6), (2.5, 2.2), (3.8, 6), (5, 0)]]),
    "Y": (4, [[(0, 0), (2, 2.8), (4, 0)], [(2, 2.8), (2, 6)]]),
    ",": (2, [[(1.6, 4.9), (1.0, 6.5)]]),
    " ": (2.5, []),
}
SPACE_UNITS = 1.3  # extra tracking between glyphs


def draw_glyph(cv, ch, ox, oy, scale, color, ux, uy, vx, vy):
    """Draw glyph centred at (ox, oy); (ux, uy) = local +x axis in world,
    (vx, vy) = local +y (down) axis in world, both unit vectors."""
    width, lines = GLYPHS[ch]
    thick = max(2.0, 0.95 * scale)
    for line in lines:
        pts = []
        for lx, ly in line:
            cxu = lx - width / 2.0
            cyu = ly - 3.0
            pts.append((ox + (cxu * ux + cyu * vx) * scale,
                        oy + (cxu * uy + cyu * vy) * scale))
        for i in range(len(pts) - 1):
            cv.thick_line(pts[i][0], pts[i][1], pts[i + 1][0],
                          pts[i + 1][1], thick, color)


def text_width_units(text):
    return sum(GLYPHS[ch][0] for ch in text) + SPACE_UNITS * (len(text) - 1)


def draw_text_centred(cv, text, cx, cy, scale, color):
    total = text_width_units(text) * scale
    x = cx - total / 2.0
    for ch in text:
        w = GLYPHS[ch][0]
        draw_glyph(cv, ch, x + w * scale / 2.0, cy, scale, color,
                   1, 0, 0, 1)
        x += (w + SPACE_UNITS) * scale


def curved_text(cv, text, cx, cy, radius, scale, color, start_deg, end_deg,
                flip=False):
    n = len(text)
    for i, ch in enumerate(text):
        if ch == " ":
            continue
        t = i / max(n - 1, 1)
        ang = math.radians(start_deg + (end_deg - start_deg) * t)
        x = cx + radius * math.cos(ang)
        y = cy + radius * math.sin(ang)
        if not flip:
            # local +x along tangent, local +y (down) toward centre
            ux, uy = -math.sin(ang), math.cos(ang)
            vx, vy = -math.cos(ang), -math.sin(ang)
        else:
            # bottom arc: text runs the other way, tops toward centre
            ux, uy = math.sin(ang), -math.cos(ang)
            vx, vy = math.cos(ang), math.sin(ang)
        draw_glyph(cv, ch, x, y, scale, color, ux, uy, vx, vy)


def star(cv, cx, cy, r, fill):
    pts = []
    for i in range(10):
        ang = math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(ang), cy - rr * math.sin(ang)))
    cv.fill_polygon(pts, fill)


def draw_patch():
    cv = Canvas(W * S, W * S, NAVY)
    cx = cy = W * S / 2
    rng = random.Random(2087)

    # retro sunburst rays behind patch
    for i in range(36):
        a0 = i * (2 * math.pi / 36)
        a1 = a0 + (2 * math.pi / 36) * 0.5
        r = W * S * 0.75
        col = (20, 52, 100) if i % 2 == 0 else (14, 38, 76)
        cv.fill_polygon([(cx, cy),
                         (cx + r * math.cos(a0), cy + r * math.sin(a0)),
                         (cx + r * math.cos(a1), cy + r * math.sin(a1))], col)

    # starfield
    for _ in range(160):
        x, y = rng.uniform(0, W * S), rng.uniform(0, W * S)
        r = rng.uniform(1.2, 3.4) * S
        cv.disc(x, y, r, (230, 238, 255), alpha=rng.randint(90, 220))

    # patch disc: cream merrowed edge + navy field
    R = X(470)
    cv.disc(cx, cy, R, CREAM)
    for i in range(72):
        a = i * 2 * math.pi / 72
        r1, r2 = R - X(26), R - X(10)
        cv.thick_line(cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                      cx + r2 * math.cos(a), cy + r2 * math.sin(a),
                      X(5), (190, 60, 50))
    R2 = X(428)
    cv.disc(cx, cy, R2, NAVY2)
    cv.ellipse_arc(cx, cy, R2, R2, 0, 2 * math.pi, X(4), GOLD)

    # inner stars inside patch
    for _ in range(70):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(60, 400) * S
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        r = rng.uniform(1.0, 2.6) * S
        cv.disc(x, y, r, (235, 242, 255), alpha=rng.randint(120, 230))

    # crescent moon (behind head, upper left; kept inside the
    # lettering arc so no glyph sits on it)
    mx, my, mr = cx - X(250), cy - X(95), X(70)
    cv.disc(mx, my, mr, GOLD)
    cv.disc(mx + X(40), my - X(12), mr, NAVY2)

    # orbit ring (tilted ellipse) behind head
    rw, rh = X(330), X(96)
    ring_cy = cy + X(40)
    rot = -math.radians(18)
    cv.ellipse_arc(cx, ring_cy, rw, rh, 0, 2 * math.pi, X(14), TEAL, rot=rot)

    # robot head: rounded-square helmet
    hw, hh = X(215), X(195)
    hx, hy = cx, cy - X(12)
    x0, y0, x1, y1 = hx - hw, hy - hh, hx + hw, hy + hh
    cv.rounded_rect(x0 - X(5), y0 - X(5), x1 + X(5), y1 + X(5), X(95), INK)
    cv.rounded_rect(x0, y0, x1, y1, X(90), HEAD)
    # helmet crown stripe, clipped to the head's rounded top
    cv.rounded_rect_rows(x0, y0, x1, y1, X(90), y0, y0 + X(62), ORANGE)
    cv.rounded_rect_outline(x0, y0, x1, y1, X(90), X(10), INK)
    # antenna
    cv.thick_line(hx, y0, hx, y0 - X(66), X(10), INK)
    star(cv, hx, y0 - X(92), X(30), RED)
    # side ear caps
    for sgn in (-1, 1):
        ex = hx + sgn * (hw + X(8))
        cv.rounded_rect(ex - X(29), hy - X(43), ex + X(29), hy + X(43),
                        X(19), INK)
        cv.rounded_rect(ex - X(26), hy - X(40), ex + X(26), hy + X(40),
                        X(16), TEAL)
    # visor: dark band with two glowing eyes
    cv.rounded_rect(hx - X(160), hy - X(78), hx + X(160), hy + X(30),
                    X(48), INK)
    cv.fill_ellipse(hx - X(88), hy - X(22), X(30), X(30), TEAL)
    cv.disc(hx - X(93), hy - X(31), X(11), (255, 255, 255))
    cv.ellipse_arc(hx + X(88), hy - X(22), X(32), X(32),
                   math.radians(200), math.radians(340), X(13), GOLD)
    # mouth: small grille
    for i in range(3):
        yy = hy + X(78) + i * X(22)
        cv.thick_line(hx - X(52), yy, hx + X(52), yy, X(9), INK)
    # cheek bolts
    for sgn in (-1, 1):
        bx = hx + sgn * X(150)
        cv.disc(bx, hy + X(98), X(14), INK)
        cv.disc(bx, hy + X(98), X(12), ORANGE)

    # front half of orbit ring crossing in front of head bottom
    cv.ellipse_arc(cx, ring_cy, rw, rh, math.radians(15),
                   math.radians(165), X(14), TEAL, rot=rot)
    # little satellite dot on the ring
    cv.disc(cx - X(300), cy + X(118), X(21), CREAM)
    cv.disc(cx - X(300), cy + X(118), X(18), RED)

    # rocket trail swoosh lower-left
    cv.ellipse_arc(cx - X(220), cy + X(120), X(160), X(180),
                   math.radians(100), math.radians(210), X(7),
                   (255, 255, 255), alpha=160)

    # ---- lettering ----
    curved_text(cv, "NIGHT SHIFT OPERATOR", cx, cy, X(372), X(7.5),
                CREAM, -168, -12)
    star(cv, cx - X(392), cy, X(22), ORANGE)
    star(cv, cx + X(392), cy, X(22), ORANGE)

    # bottom ribbon banner
    by = cy + X(212)
    main_banner = [(cx - X(300), by), (cx + X(300), by),
                   (cx + X(262), by + X(78)), (cx - X(262), by + X(78))]
    left_tail = [(cx - X(300), by), (cx - X(356), by + X(18)),
                 (cx - X(322), by + X(58)), (cx - X(262), by + X(78))]
    right_tail = [(cx + X(300), by), (cx + X(356), by + X(18)),
                  (cx + X(322), by + X(58)), (cx + X(262), by + X(78))]
    cv.fill_polygon(left_tail, (170, 34, 34))
    cv.fill_polygon(right_tail, (170, 34, 34))
    cv.fill_polygon(main_banner, RED)
    cv.polygon_outline(left_tail, X(5), INK)
    cv.polygon_outline(right_tail, X(5), INK)
    cv.polygon_outline(main_banner, X(6), INK)
    banner_text = "WHILE YOU SLEEP, WE FLY"
    scale = X(540) / text_width_units(banner_text)
    draw_text_centred(cv, banner_text, cx, by + X(40), scale, (255, 255, 255))
    curved_text(cv, "AUTONOMOUS OPS", cx, cy, X(390), X(5.2),
                GOLD, 124, 56, flip=True)
    return cv


def downscale(cv, factor):
    w2 = cv.w // factor
    h2 = cv.h // factor
    out = bytearray(w2 * h2 * 3)
    px = cv.px
    sw = cv.w
    n = factor * factor
    half = n // 2
    for y in range(h2):
        for x in range(w2):
            r = g = b = 0
            base = (y * factor * sw + x * factor) * 3
            for dy in range(factor):
                i = base + dy * sw * 3
                for dx in range(factor):
                    j = i + dx * 3
                    r += px[j]
                    g += px[j + 1]
                    b += px[j + 2]
            o = (y * w2 + x) * 3
            out[o] = (r + half) // n
            out[o + 1] = (g + half) // n
            out[o + 2] = (b + half) // n
    return w2, h2, bytes(out)


def encode_png(w, h, rgb):
    stride = w * 3
    raw = bytearray()
    prev = bytes(stride)
    for y in range(h):
        row = rgb[y * stride:(y + 1) * stride]
        sub = bytearray(stride)
        up = bytearray(stride)
        for i in range(stride):
            left = row[i - 3] if i >= 3 else 0
            sub[i] = (row[i] - left) & 0xFF
            up[i] = (row[i] - prev[i]) & 0xFF
        cands = [(0, row), (1, bytes(sub)), (2, bytes(up))]

        def score(data):
            return sum(b if b < 128 else 256 - b for b in data)

        ftype, fdata = min(cands, key=lambda c: score(c[1]))
        raw.append(ftype)
        raw += fdata
        prev = row

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    cv = draw_patch()
    w, h, rgb = downscale(cv, S)
    assert (w, h) == (1024, 1024), (w, h)
    png = encode_png(w, h, rgb)
    if len(png) > 1_048_576:  # gate cap: re-encode at half size
        small = Canvas(w, h, NAVY)
        small.px = bytearray(rgb)
        w, h, rgb = downscale(small, 2)
        png = encode_png(w, h, rgb)
    assert len(png) <= 1_048_576, f"PNG too large: {len(png)}"

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as f:
            f.write(png)
    except OSError:
        path = os.path.join(os.getcwd(), "entry.png")
        with open(path, "wb") as f:
            f.write(png)
    print(f"wrote {path} ({len(png)} bytes, {w}x{h})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
