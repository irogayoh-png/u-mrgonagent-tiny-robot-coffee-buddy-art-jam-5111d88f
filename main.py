#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy — procedural 1024x1024 PNG, stdlib only.

Two variants, picked with ROBOT_VARIANT=aman|gahar (default: aman).
The grader runs `python3 main.py` and reads /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png locally).

CHOICE (2026-12-01, compared renders side by side): AMAN wins and is the
default. GAHAR's closed eyes were drawn in visor-brown on the dark visor
(invisible face), its raised arm crosses the smile, and its splayed
sitting legs read muddled at a glance; AMAN's big centered robot + cup,
glowing amber eyes, smile and blush read instantly as a cozy character
and hold up as a game icon. AMAN: 19,671 bytes, 1024x1024.

Art: a tiny cozy robot buddy holding a cup of coffee, drawn with flat
vector-style shapes rendered 2x supersampled and box-downsampled so
edges stay tidy at icon size. Warm cozy palette throughout.
"""
import math
import os
import struct
import zlib

S = 2                 # supersample factor
W = 1024 * S          # internal canvas width
H = 1024 * S
OUT = 1024


def clamp(v, a, b):
    return a if v < a else (b if v > b else v)


class Canvas:
    """RGB bytearray canvas, internal 2048x2048, span-filled shapes."""

    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def hline(self, y, x0, x1, rgb):
        if y < 0 or y >= H:
            return
        x0 = clamp(x0, 0, W - 1)
        x1 = clamp(x1, 0, W - 1)
        if x1 < x0:
            return
        n = x1 - x0 + 1
        i = y * W * 3 + x0 * 3
        self.buf[i:i + n * 3] = bytes(rgb) * n

    def vgrad(self, top, bot):
        for y in range(H):
            t = y / (H - 1)
            rgb = tuple(int(round(top[k] + (bot[k] - top[k]) * t))
                        for k in range(3))
            self.buf[y * W * 3:(y + 1) * W * 3] = bytes(rgb) * W

    def circle(self, cx, cy, r, rgb):
        y0 = max(0, int(cy - r))
        y1 = min(H - 1, int(cy + r))
        r2 = r * r
        for y in range(y0, y1 + 1):
            dy = y - cy
            dx = int(math.sqrt(max(0.0, r2 - dy * dy)))
            self.hline(y, int(cx - dx), int(cx + dx), rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        y0 = max(0, int(cy - ry))
        y1 = min(H - 1, int(cy + ry))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            dx = int(rx * math.sqrt(max(0.0, 1.0 - dy * dy)))
            self.hline(y, int(cx - dx), int(cx + dx), rgb)

    def rrect(self, x0, y0, x1, y1, rad, rgb):
        """Rounded rectangle, internal px, rad in internal px."""
        y0i = max(0, int(y0))
        y1i = min(H - 1, int(y1))
        for y in range(y0i, y1i + 1):
            xa, xb = x0, x1
            if rad > 0:
                if y < y0 + rad:      # top corners
                    d = rad - (y - y0)
                    inset = rad - int(math.sqrt(max(0.0, rad * rad - d * d)))
                    xa, xb = x0 + inset, x1 - inset
                elif y > y1 - rad:    # bottom corners
                    d = rad - (y1 - y)
                    inset = rad - int(math.sqrt(max(0.0, rad * rad - d * d)))
                    xa, xb = x0 + inset, x1 - inset
            self.hline(y, int(xa), int(xb), rgb)

    def poly(self, pts, rgb):
        """Scanline fill of a polygon, pts = [(x, y), ...] internal px."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(H - 1, int(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, ya = pts[i]
                x1, yb = pts[(i + 1) % n]
                if (ya <= y < yb) or (yb <= y < ya):
                    xs.append(x0 + (y - ya) * (x1 - x0) / (yb - ya))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hline(y, int(xs[i]), int(xs[i + 1]), rgb)

    def capsule(self, x0, y0, x1, y1, w, rgb):
        """Thick line with round ends, internal px, w = full width."""
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L * w / 2.0, dx / L * w / 2.0
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], rgb)
        self.circle(x0, y0, w / 2.0, rgb)
        self.circle(x1, y1, w / 2.0, rgb)

    def arc_dots(self, cx, cy, r, a0, a1, w, rgb):
        """Arc drawn as a chain of dots, angles in degrees."""
        steps = max(4, int(abs(a1 - a0) / 6))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a),
                        w / 2.0, rgb)


class P:
    """Painter in 1024-space coords (scaled x2 internally)."""

    def __init__(self, c):
        self.c = c

    def circle(self, cx, cy, r, rgb):
        self.c.circle(cx * S, cy * S, r * S, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        self.c.ellipse(cx * S, cy * S, rx * S, ry * S, rgb)

    def rrect(self, x0, y0, x1, y1, rad, rgb):
        self.c.rrect(x0 * S, y0 * S, x1 * S, y1 * S, rad * S, rgb)

    def rect(self, x0, y0, x1, y1, rgb):
        self.c.rrect(x0 * S, y0 * S, x1 * S, y1 * S, 0, rgb)

    def poly(self, pts, rgb):
        self.c.poly([(x * S, y * S) for x, y in pts], rgb)

    def capsule(self, x0, y0, x1, y1, w, rgb):
        self.c.capsule(x0 * S, y0 * S, x1 * S, y1 * S, w * S, rgb)

    def arc(self, cx, cy, r, a0, a1, w, rgb):
        self.c.arc_dots(cx * S, cy * S, r * S, a0, a1, w * S, rgb)

    def wavy(self, x0, y0, x1, y1, amp, waves, w, rgb):
        """Vertical wavy steam line as a chain of dots."""
        steps = 40
        for i in range(steps + 1):
            t = i / steps
            x = x0 + (x1 - x0) * t + amp * math.sin(t * waves * 2 * math.pi)
            y = y0 + (y1 - y0) * t
            self.circle(x, y, w / 2.0, rgb)


# ---- palette (warm, cozy) ----
CREAM = (255, 233, 201)     # robot body
CREAM_LT = (255, 247, 234)  # highlights / saucer
COPPER = (232, 176, 106)    # robot shading / ears
COPPER_DK = (169, 107, 66)  # feet / bolts
BROWN = (58, 46, 40)        # visor / outlines
AMBER = (255, 184, 77)      # glowing eyes / antenna ball
MUSTARD = (232, 163, 61)    # scarf
TERRA = (217, 108, 63)      # coffee cup
COFFEE = (91, 58, 41)       # coffee surface / beans
BLUSH = (255, 158, 122)     # cheeks
STEAM = (255, 253, 246)     # steam
WOOD = (201, 138, 91)       # table
WOOD_DK = (178, 116, 72)
WOOD_LT = (214, 154, 106)
LEAF = (122, 155, 90)


def downsample(buf):
    """2048x2048 -> 1024x1024 box average."""
    out = bytearray(OUT * OUT * 3)
    for oy in range(OUT):
        y0 = oy * 2
        base_o = oy * OUT * 3
        for ox in range(OUT):
            x0 = ox * 2
            i00 = (y0 * W + x0) * 3
            i01 = i00 + 3
            i10 = ((y0 + 1) * W + x0) * 3
            i11 = i10 + 3
            o = base_o + ox * 3
            out[o] = (buf[i00] + buf[i01] + buf[i10] + buf[i11] + 2) // 4
            out[o + 1] = (buf[i00 + 1] + buf[i01 + 1] + buf[i10 + 1] +
                          buf[i11 + 1] + 2) // 4
            out[o + 2] = (buf[i00 + 2] + buf[i01 + 2] + buf[i10 + 2] +
                          buf[i11 + 2] + 2) // 4
    return bytes(out)


def png_bytes(rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def table(p):
    """Wooden table across the bottom third + scattered coffee beans."""
    p.rect(0, 800, 1024, 1024, WOOD)
    p.rect(0, 800, 1024, 862, WOOD_LT)
    p.rect(0, 858, 1024, 866, WOOD_DK)
    for x in (256, 512, 768):
        p.rect(x, 866, x + 4, 1024, WOOD_DK)
    for (bx, by) in ((150, 920), (872, 912), (916, 962)):
        p.ellipse(bx, by, 22, 15, COFFEE)
        p.capsule(bx - 12, by, bx + 12, by, 4, (140, 96, 66))


def steam_pair(p, x0, x1, y_top=505, y_bot=600):
    p.wavy(x0, y_bot, x0 - 12, y_top, 10, 1.5, 11, STEAM)
    p.wavy(x1, y_bot, x1 + 12, y_top, 10, 1.5, 11, STEAM)


def draw_head(p, cx, top, w, eyes_open=True):
    """Robot head: rounded square, ears, antenna, visor face."""
    x0, x1 = cx - w // 2, cx + w // 2
    y0, y1 = top, top + int(w * 1.22)
    # ears + bolts
    p.circle(x0 - 4, top + 130, 24, COPPER)
    p.circle(x1 + 4, top + 130, 24, COPPER)
    p.circle(x0 - 4, top + 130, 10, COPPER_DK)
    p.circle(x1 + 4, top + 130, 10, COPPER_DK)
    # antenna
    p.capsule(cx, y0, cx, y0 - 42, 12, (138, 90, 51))
    p.circle(cx, y0 - 54, 22, AMBER)
    p.circle(cx - 7, y0 - 61, 7, (255, 255, 255))
    # head + top highlight
    p.rrect(x0, y0, x1, y1, 70, CREAM)
    p.circle(x0 + 42, y0 + 40, 12, (255, 255, 255))
    # dark visor
    vx0, vx1 = cx - 80, cx + 80
    vy0, vy1 = top + 70, top + 190
    p.rrect(vx0, vy0, vx1, vy1, 40, BROWN)
    if eyes_open:
        for ex in (cx - 34, cx + 34):
            p.circle(ex, top + 130, 26, AMBER)
            p.circle(ex - 8, top + 122, 8, (255, 255, 255))
    else:  # happy closed eyes: downward arcs
        p.arc(cx - 34, top + 112, 24, 15, 165, 10, BROWN)
        p.arc(cx + 34, top + 112, 24, 15, 165, 10, BROWN)
    # smile + cheeks (below visor)
    p.arc(cx, top + 205, 24, 20, 160, 9, (90, 60, 45))
    p.circle(x0 + 38, top + 218, 18, BLUSH)
    p.circle(x1 - 38, top + 218, 18, BLUSH)
    return y1


def draw_cup(p, cx, cy, s=1.0):
    """Terracotta cup with coffee, handle and saucer. (cx, cy) = centre."""
    hw = 60 * s
    # handle (drawn first; cup body overlaps its left side)
    p.circle(cx + hw + 14 * s, cy + 5 * s, 26 * s, TERRA)
    p.circle(cx + hw + 14 * s, cy + 5 * s, 13 * s, CREAM)
    # saucer
    p.ellipse(cx, cy + 62 * s, 95 * s, 20 * s, CREAM_LT)
    p.ellipse(cx, cy + 58 * s, 95 * s, 18 * s, (232, 176, 106))
    p.ellipse(cx, cy + 56 * s, 80 * s, 14 * s, CREAM_LT)
    # body: trapezoid
    p.poly([(cx - hw, cy - 40 * s), (cx + hw, cy - 40 * s),
            (cx + hw - 12 * s, cy + 52 * s), (cx - hw + 12 * s, cy + 52 * s)],
           TERRA)
    # white band + coffee surface
    p.poly([(cx - hw + 3 * s, cy - 8 * s), (cx + hw - 3 * s, cy - 8 * s),
            (cx + hw - 8 * s, cy + 14 * s), (cx - hw + 8 * s, cy + 14 * s)],
           CREAM_LT)
    p.ellipse(cx, cy - 40 * s, 58 * s, 12 * s, COFFEE)
    p.ellipse(cx - 14 * s, cy - 42 * s, 16 * s, 5 * s, (150, 105, 70))


def draw_aman(p):
    """AMAN: warm standing portrait, both hands around the cup."""
    p.c.vgrad((255, 232, 200), (255, 214, 168))
    p.circle(512, 470, 330, (255, 246, 227))
    for (dx, dy, r) in ((150, 300, 10), (880, 260, 12), (830, 640, 9),
                         (180, 620, 8), (920, 480, 7), (110, 420, 9)):
        p.circle(dx, dy, r, (255, 250, 240))
    table(p)
    # floor shadow
    p.ellipse(512, 812, 150, 22, (190, 120, 70))
    # legs + feet
    p.rrect(462, 730, 498, 800, 14, COPPER)
    p.rrect(526, 730, 562, 800, 14, COPPER)
    p.ellipse(480, 800, 34, 16, COPPER_DK)
    p.ellipse(544, 800, 34, 16, COPPER_DK)
    # body + belly panel + buttons
    p.rrect(412, 520, 612, 745, 60, CREAM)
    p.rrect(452, 590, 572, 720, 34, (255, 217, 160))
    for by in (625, 655, 685):
        p.circle(512, by, 9, (201, 123, 61))
    # scarf + tail
    p.rrect(420, 500, 604, 536, 16, MUSTARD)
    p.poly([(560, 530), (600, 530), (612, 600), (572, 596)], MUSTARD)
    p.rect(568, 556, 606, 566, (201, 123, 61))
    # arms reaching to the cup
    p.capsule(430, 575, 455, 650, 34, CREAM)
    p.capsule(594, 575, 569, 650, 34, CREAM)
    # head (drawn before cup so the cup overlaps the body, not the face)
    draw_head(p, 512, 250, 220, eyes_open=True)
    # cup in front, both hands on it
    draw_cup(p, 512, 640, 1.0)
    p.circle(455, 655, 22, CREAM)
    p.circle(569, 655, 22, CREAM)
    steam_pair(p, 490, 535)


def draw_gahar(p):
    """GAHAR: sitting by a round morning window, cup raised to the face,
    eyes closed in contentment, steam curling into a tiny heart."""
    p.c.vgrad((255, 232, 200), (255, 214, 168))
    # round window + frame + sun + clouds
    p.circle(512, 400, 362, WOOD_LT)
    p.circle(512, 400, 342, (255, 233, 184))
    p.circle(400, 300, 70, (255, 209, 102))
    for k in range(8):
        a = math.radians(k * 45)
        p.capsule(400 + 84 * math.cos(a), 300 + 84 * math.sin(a),
                  400 + 108 * math.cos(a), 300 + 108 * math.sin(a),
                  10, (255, 209, 102))
    p.ellipse(620, 250, 70, 26, (255, 250, 240))
    p.ellipse(680, 268, 48, 20, (255, 250, 240))
    p.ellipse(300, 520, 60, 22, (255, 250, 240))
    table(p)
    # books (left) + potted plant (right) on the table
    p.rrect(140, 760, 262, 790, 6, (196, 90, 60))
    p.rrect(152, 732, 250, 760, 6, (232, 163, 61))
    p.poly([(820, 760), (880, 760), (872, 822), (828, 822)], TERRA)
    p.ellipse(850, 730, 16, 42, LEAF)
    p.ellipse(824, 742, 14, 34, (140, 170, 100))
    p.ellipse(876, 742, 14, 34, (140, 170, 100))
    # floor shadow
    p.ellipse(470, 800, 170, 20, (190, 120, 70))
    # sitting legs + feet forward
    p.capsule(420, 720, 360, 788, 40, CREAM)
    p.capsule(520, 720, 590, 788, 40, CREAM)
    p.ellipse(350, 795, 30, 16, COPPER_DK)
    p.ellipse(600, 795, 30, 16, COPPER_DK)
    # body + belly + buttons
    p.rrect(380, 520, 560, 730, 60, CREAM)
    p.rrect(415, 590, 525, 715, 34, (255, 217, 160))
    for by in (625, 655, 685):
        p.circle(470, by, 9, (201, 123, 61))
    # scarf
    p.rrect(378, 495, 562, 530, 16, MUSTARD)
    p.poly([(520, 525), (556, 525), (566, 590), (530, 586)], MUSTARD)
    # head, eyes closed, big smile
    draw_head(p, 470, 300, 200, eyes_open=False)
    # arms raised, cup held up beside the face
    p.capsule(400, 555, 560, 480, 32, CREAM)
    p.capsule(548, 555, 640, 480, 32, CREAM)
    draw_cup(p, 610, 470, 0.85)
    p.circle(566, 482, 20, CREAM)
    p.circle(648, 482, 20, CREAM)
    steam_pair(p, 592, 628, y_top=385, y_bot=432)
    # tiny steam heart above the cup
    p.circle(600, 392, 12, (255, 150, 130))
    p.circle(620, 392, 12, (255, 150, 130))
    p.poly([(590, 398), (630, 398), (610, 425)], (255, 150, 130))


def draw_scene(p, variant):
    if variant == "gahar":
        draw_gahar(p)
    else:
        draw_aman(p)


def main():
    variant = os.environ.get("ROBOT_VARIANT", "aman").lower()
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    c = Canvas()
    p = P(c)
    draw_scene(p, variant)
    rgb = downsample(c.buf)
    data = png_bytes(rgb, OUT, OUT)
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s %d bytes variant=%s" % (path, len(data), variant))


if __name__ == "__main__":
    main()
