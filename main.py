#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy — draws one square PNG (1024x1024) of the cutest
tiny robot buddy holding a cup of coffee. Pure Python standard library only:
no pip installs, no downloaded assets, everything is drawn by code.

Run:  python3 main.py
Writes: $MAKEFUN_OUTPUT_DIR/entry.png (falls back to ./entry.png)
"""
import math
import os
import struct
import zlib

W = H = 1024


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(rgb)

    def blend(self, x, y, rgb, a):
        if 0 <= x < self.w and 0 <= y < self.h and a > 0.0:
            i = (y * self.w + x) * 3
            if a >= 1.0:
                self.px[i:i + 3] = bytes(rgb)
            else:
                for k in range(3):
                    self.px[i + k] = int(self.px[i + k] * (1.0 - a) + rgb[k] * a + 0.5)

    def hspan(self, y, x0f, x1f, rgb, a=1.0):
        """Fill a horizontal span [x0f, x1f] on row y, with soft edges."""
        if y < 0 or y >= self.h or x1f < 0 or x0f >= self.w:
            return
        lo = max(0.0, x0f)
        hi = min(float(self.w - 1), x1f)
        x_lo = int(math.ceil(lo))
        x_hi = int(math.floor(hi))
        # left edge pixel
        if x_lo > 0 and lo < x_lo:
            self.blend(x_lo - 1, y, rgb, a * (x_lo - lo))
        for x in range(max(0, x_lo), min(self.w, x_hi + 1)):
            self.blend(x, y, rgb, a)
        if x_hi + 1 < self.w and hi > x_hi:
            self.blend(x_hi + 1, y, rgb, a * (hi - x_hi))

    def fill_row(self, y, rgb):
        i = y * self.w * 3
        self.px[i:i + self.w * 3] = bytes(rgb) * self.w

    def disc(self, cx, cy, r, rgb, a=1.0):
        y0 = max(0, int(cy - r - 1))
        y1 = min(self.h - 1, int(cy + r + 1))
        for y in range(y0, y1 + 1):
            dy = (y + 0.5) - cy
            if abs(dy) > r:
                continue
            dx = math.sqrt(max(0.0, r * r - dy * dy))
            self.hspan(y, cx - dx, cx + dx, rgb, a)

    def ellipse(self, cx, cy, rx, ry, rgb, a=1.0):
        y0 = max(0, int(cy - ry - 1))
        y1 = min(self.h - 1, int(cy + ry + 1))
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) > 1.0:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            self.hspan(y, cx - dx, cx + dx, rgb, a)

    def rrect(self, x, y, w, h, r, rgb, a=1.0):
        # rows: top corner band, middle, bottom corner band
        for yy in range(max(0, int(y)), min(self.h, int(y + h) + 1)):
            cy = yy + 0.5
            if cy < y + r:  # top corners
                dy = (y + r) - cy
                dx = math.sqrt(max(0.0, r * r - dy * dy))
                self.hspan(yy, x + r - dx, x + w - r + dx, rgb, a)
            elif cy > y + h - r:  # bottom corners
                dy = cy - (y + h - r)
                dx = math.sqrt(max(0.0, r * r - dy * dy))
                self.hspan(yy, x + r - dx, x + w - r + dx, rgb, a)
            else:
                self.hspan(yy, x, x + w, rgb, a)

    def poly(self, pts, rgb, a=1.0):
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(self.h - 1, int(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            cy = y + 0.5
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= cy < y2p) or (y2p <= cy < y1p):
                    xs.append(x1 + (cy - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                self.hspan(y, xs[j], xs[j + 1], rgb, a)

    def thick_line(self, x0, y0, x1, y1, width, rgb, a=1.0):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.0, width / 4.0)))
        for i in range(steps + 1):
            t = i / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2.0, rgb, a)

    def arc(self, cx, cy, r, a0, a1, width, rgb, a=1.0):
        steps = max(8, int(abs(a1 - a0) * r / max(1.0, width / 3.0)))
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            self.disc(cx + r * math.cos(t), cy + r * math.sin(t), width / 2.0, rgb, a)

    def heart(self, cx, cy, s, rgb, a=1.0):
        # two lobes + triangle
        self.disc(cx - 0.45 * s, cy - 0.25 * s, 0.55 * s, rgb, a)
        self.disc(cx + 0.45 * s, cy - 0.25 * s, 0.55 * s, rgb, a)
        self.poly([(cx - 0.98 * s, cy - 0.05 * s), (cx + 0.98 * s, cy - 0.05 * s),
                   (cx, cy + 1.0 * s)], rgb, a)

    def sparkle(self, cx, cy, s, rgb, a=1.0):
        self.poly([(cx, cy - s), (cx + 0.28 * s, cy - 0.28 * s), (cx + s, cy),
                   (cx + 0.28 * s, cy + 0.28 * s), (cx, cy + s),
                   (cx - 0.28 * s, cy + 0.28 * s), (cx - s, cy),
                   (cx - 0.28 * s, cy - 0.28 * s)], rgb, a)


def lerp(c1, c2, t):
    return tuple(int(c1[k] + (c2[k] - c1[k]) * t + 0.5) for k in range(3))


# ---------------------------------------------------------------- palette
CREAM_TOP = (255, 233, 201)
CREAM_BOT = (255, 214, 163)
GLOW = (255, 244, 214)
TEAL = (79, 179, 169)
TEAL_DARK = (52, 138, 131)
TEAL_LIGHT = (140, 216, 205)
CORAL = (224, 110, 82)
CORAL_DARK = (198, 84, 58)
CREAM = (255, 248, 235)
BROWN = (91, 58, 41)
COFFEE = (111, 66, 38)
PINK = (255, 158, 168)
YELLOW = (255, 196, 66)
WHITE = (255, 255, 255)
SHADOW = (146, 90, 52)


# ---------------------------------------------------------------- drawing
def draw(cv):
    # -- warm gradient background
    for y in range(H):
        cv.fill_row(y, lerp(CREAM_TOP, CREAM_BOT, y / (H - 1)))

    # -- soft sun glow behind the robot
    for i in range(46, 0, -1):
        cv.disc(512, 520, 470 * i / 46.0, GLOW, 0.05)

    # -- polka dots + sparkles in the background
    dots = [(120, 150, 14), (880, 130, 12), (150, 700, 10), (905, 760, 13),
            (250, 90, 9), (760, 90, 10), (90, 430, 9), (940, 430, 10),
            (210, 900, 11), (830, 905, 10)]
    for (x, y, r) in dots:
        cv.disc(x, y, r, WHITE, 0.45)
    for (x, y, s) in [(180, 300, 16), (850, 300, 14), (120, 830, 13),
                      (900, 600, 15), (300, 160, 12)]:
        cv.sparkle(x, y, s, YELLOW, 0.85)

    # -- ground shadow
    cv.ellipse(512, 892, 235, 34, SHADOW, 0.20)

    # -- waving left arm (behind body)
    cv.thick_line(408, 600, 322, 486, 34, TEAL_DARK)
    cv.disc(316, 472, 26, CREAM)          # mitten hand

    # -- legs and feet
    cv.rrect(448, 792, 48, 62, 18, TEAL_DARK)
    cv.rrect(528, 792, 48, 62, 18, TEAL_DARK)
    cv.ellipse(472, 862, 48, 24, CORAL)
    cv.ellipse(552, 862, 48, 24, CORAL)

    # -- body
    cv.rrect(392, 540, 240, 268, 58, TEAL)
    cv.ellipse(512, 560, 118, 26, TEAL_LIGHT, 0.55)   # top sheen
    # belly panel
    cv.rrect(436, 612, 152, 168, 38, CREAM)
    cv.heart(512, 668, 26, CORAL)          # heart emblem
    cv.disc(470, 742, 7, TEAL_DARK)         # buttons
    cv.disc(554, 742, 7, TEAL_DARK)

    # -- head (big dome) + face panel
    cv.disc(512, 392, 152, TEAL)
    cv.ellipse(512, 404, 126, 106, (196, 232, 224))       # lighter face
    # headphone ears
    cv.disc(362, 392, 36, CORAL)
    cv.disc(662, 392, 36, CORAL)
    cv.disc(362, 392, 20, CORAL_DARK)
    cv.disc(662, 392, 20, CORAL_DARK)

    # -- antenna with glowing ball
    cv.thick_line(512, 244, 512, 178, 12, TEAL_DARK)
    cv.disc(512, 164, 26, YELLOW, 0.35)
    cv.disc(512, 164, 18, YELLOW)
    cv.disc(506, 158, 6, WHITE)

    # -- eyes: big, bright, happy
    for ex in (448, 576):
        cv.ellipse(ex, 386, 36, 44, WHITE)
        cv.disc(ex, 396, 19, BROWN)
        cv.disc(ex - 6, 378, 8, WHITE)
        cv.disc(ex + 8, 404, 4, WHITE)
    # eyebrows (happy arcs)
    cv.arc(448, 348, 30, math.pi * 1.15, math.pi * 1.85, 9, BROWN)
    cv.arc(576, 348, 30, math.pi * 1.15, math.pi * 1.85, 9, BROWN)
    # eyelashes
    for ex in (448, 576):
        cv.thick_line(ex - 26, 348, ex - 34, 334, 6, BROWN)
        cv.thick_line(ex + 26, 348, ex + 34, 334, 6, BROWN)

    # -- blush cheeks
    cv.disc(404, 452, 24, PINK, 0.6)
    cv.disc(620, 452, 24, PINK, 0.6)

    # -- open happy smile with tongue
    cv.ellipse(512, 456, 36, 24, BROWN)
    cv.ellipse(512, 446, 36, 17, (196, 232, 224))  # face colour caps the top
    cv.ellipse(512, 466, 15, 8, PINK)

    # -- right arm reaching to the coffee cup
    cv.thick_line(620, 606, 690, 664, 34, TEAL_DARK)

    # -- coffee cup (the treasure): terracotta cup, saucer, latte heart, steam
    cv.ellipse(742, 742, 86, 18, CREAM)    # saucer
    cv.ellipse(742, 738, 86, 18, WHITE)
    cv.poly([(688, 626), (796, 626), (782, 736), (702, 736)], CORAL)  # cup
    cv.rrect(688, 620, 108, 22, 10, CORAL_DARK)                        # rim band
    cv.ellipse(742, 626, 54, 13, COFFEE)                              # coffee top
    cv.heart(742, 626, 11, (255, 232, 196))                           # latte heart
    cv.poly([(700, 664), (784, 664), (780, 700), (704, 700)], CREAM, 0.35)  # cup shine
    cv.heart(742, 700, 13, CREAM)                                     # heart on the cup
    # handle
    cv.arc(800, 682, 30, math.pi * -0.45, math.pi * 0.45, 13, CORAL_DARK)
    # mitten hand gripping the cup's near side, drawn in front so the
    # cup clearly belongs to the robot's hand
    cv.disc(696, 678, 24, CREAM)

    # -- steam curls (two wavy ribbons)
    for sx, phase in ((716, 0.0), (766, 1.4)):
        pts = []
        for i in range(25):
            t = i / 24.0
            pts.append((sx + 12 * math.sin(t * 5.0 + phase), 606 - t * 92))
        for i in range(len(pts) - 1):
            cv.thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                          9, WHITE, 0.75 * (1.0 - i / 24.0 * 0.6))

    # -- floating hearts + sparkles around the buddy
    cv.heart(300, 330, 16, CORAL, 0.9)
    cv.heart(736, 300, 13, PINK, 0.9)
    cv.heart(860, 500, 11, CORAL, 0.8)
    cv.sparkle(250, 560, 14, YELLOW, 0.9)
    cv.sparkle(790, 830, 13, YELLOW, 0.9)
    cv.sparkle(660, 150, 12, WHITE, 0.9)

    # -- coffee beans resting on the ground
    for bx in (330, 700):
        cv.ellipse(bx, 884, 16, 11, COFFEE)
        cv.arc(bx, 884, 8, math.pi * 0.3, math.pi * 1.3, 3, (60, 35, 20))


# ---------------------------------------------------------------- png out
def write_png(path, cv):
    raw = b"".join(
        b"\x00" + bytes(cv.px[y * W * 3:(y + 1) * W * 3]) for y in range(H)
    )

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", ".")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    cv = Canvas(W, H)
    draw(cv)
    n = write_png(path, cv)
    print(f"Wrote {path}: {W}x{H} PNG, {n} bytes")


if __name__ == "__main__":
    main()
