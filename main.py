#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot's first sourdough.

A flat, bold vector-style illustration rendered with the Python standard
library only.  The scene is drawn at 2048x2048 into an RGB buffer and
box-downsampled to 1024x1024 for clean anti-aliased edges, then encoded
as a PNG by hand (zlib + struct).  Output is deterministic: the same
bytes on every run.

The joke: a tiny kitchen robot, face and apron white with flour after
losing a fight with the flour sack, hoists its first sourdough overhead
with both arms.  The loaf is enormous, lopsided and sagging off the
board -- and the robot's one glowing eye squints with total pride.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- canvas
SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor
W = SIZE * SS        # drawing buffer dimensions
H = SIZE * SS
buf = bytearray(W * H * 3)

# ---------------------------------------------------------------- palette
WALL_TOP = (252, 214, 168)
WALL_BOT = (246, 188, 138)
ARCH = (255, 246, 220)
ARCH_EDGE = (240, 196, 140)
SUN = (255, 214, 120)
COUNTER = (196, 138, 88)
COUNTER_TOP = (222, 168, 112)
COUNTER_LINE = (170, 112, 66)
SHADOW = (190, 140, 92)
CREAM = (255, 250, 238)
ENAMEL = (250, 244, 228)
ENAMEL_SHADE = (232, 222, 200)
TEAL = (38, 128, 134)
TEAL_DARK = (26, 96, 104)
TEAL_LIGHT = (86, 170, 172)
SCREEN = (24, 52, 60)
AMBER = (255, 178, 44)
AMBER_LIGHT = (255, 214, 110)
RED = (214, 64, 52)
RED_DARK = (172, 44, 38)
PINK = (248, 170, 160)
FLOUR = (255, 255, 252)
FLOUR_SHADE = (238, 234, 224)
CRUST = (196, 116, 52)
CRUST_DARK = (158, 84, 36)
CRUST_LIGHT = (232, 160, 88)
CRUMB = (250, 228, 178)
WOOD = (206, 154, 96)
WOOD_DARK = (168, 116, 64)
SACK = (222, 196, 150)
SACK_DARK = (192, 162, 112)
OUTLINE = (92, 66, 48)
GOLD = (245, 190, 45)
LEAF = (96, 160, 92)


def _px(v):
    return int(round(v * SS))


def _blend(x, y, color, alpha):
    i = (y * W + x) * 3
    if alpha >= 255:
        buf[i] = color[0]
        buf[i + 1] = color[1]
        buf[i + 2] = color[2]
    else:
        a = alpha / 255.0
        buf[i] = int(buf[i] * (1 - a) + color[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + color[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + color[2] * a)


def _span(y, x0, x1, color, alpha=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    for x in range(x0, x1 + 1):
        _blend(x, y, color, alpha)


def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(_px(y0), _px(y1) + 1):
        _span(y, _px(x0), _px(x1), color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    cx, cy, rx, ry = _px(cx), _px(cy), _px(rx), _px(ry)
    for y in range(cy - ry, cy + ry + 1):
        t = (y - cy) / ry if ry else 0
        if abs(t) > 1:
            continue
        dx = int(rx * math.sqrt(1 - t * t))
        _span(y, cx - dx, cx + dx, color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def polygon(points, color, alpha=255):
    pts = [(_px(x), _px(y)) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(min(ys), max(ys) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(y, int(nodes[i]), int(nodes[i + 1]), color, alpha)


def capsule(x0, y0, x1, y1, r, color, alpha=255):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color, alpha)


def arc(cx, cy, r, a0, a1, width, color, alpha=255):
    steps = max(8, int(abs(a1 - a0) * r * SS / 4))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2,
               color, alpha)


def rounded_rect(x0, y0, x1, y1, r, color, alpha=255):
    rect(x0 + r, y0, x1 - r, y1, color, alpha)
    rect(x0, y0 + r, x1, y1 - r, color, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color, alpha)


def blob(cx, cy, r, color, alpha=255, wobble=0.22, seed=0):
    pts = []
    for i in range(28):
        a = 2 * math.pi * i / 28
        rr = r * (1 + wobble * math.sin(3 * a + seed)
                  + wobble * 0.6 * math.cos(5 * a + seed * 2))
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a) * 0.82))
    polygon(pts, color, alpha)


def sparkle(cx, cy, r, color=GOLD):
    polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
             (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
             (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
             (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], color)


def draw():
    # ---- kitchen wall, warm gradient
    for y in range(SIZE):
        t = y / SIZE
        c = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                  for i in range(3))
        rect(0, y, SIZE, y + 1, c)
    # arched window glow behind the robot
    ellipse(512, 470, 360, 400, ARCH_EDGE)
    ellipse(512, 470, 338, 378, ARCH)
    rect(174, 470, 850, 872, ARCH)
    rect(174, 852, 850, 872, ARCH_EDGE)
    circle(742, 238, 58, SUN)
    circle(742, 238, 78, SUN, alpha=70)
    # window muntins
    rect(504, 96, 520, 852, ARCH_EDGE, alpha=160)
    rect(190, 452, 834, 466, ARCH_EDGE, alpha=140)
    # hanging lamp, top left
    capsule(128, 0, 128, 108, 5, OUTLINE)
    polygon([(62, 176), (194, 176), (158, 104), (98, 104)], RED)
    polygon([(62, 176), (194, 176), (186, 192), (70, 192)], RED_DARK)
    circle(128, 196, 20, AMBER_LIGHT)
    circle(128, 196, 44, AMBER_LIGHT, alpha=60)
    # shelf with jars, right
    rect(812, 392, 1002, 408, WOOD_DARK)
    for jx, jc, jh in ((848, TEAL_LIGHT, 74), (916, RED, 58), (972, GOLD, 84)):
        rounded_rect(jx - 24, 392 - jh, jx + 24, 392, 10, jc)
        rect(jx - 26, 392 - jh - 12, jx + 26, 392 - jh, WOOD_DARK)
        ellipse(jx - 8, 392 - jh + 22, 7, 16, CREAM, alpha=120)
    # little plant, left
    rect(56, 520, 150, 534, WOOD_DARK)
    polygon([(78, 520), (128, 520), (120, 462), (86, 462)], RED)
    for a in (-0.9, -0.45, 0.0, 0.45, 0.9):
        capsule(103, 466, 103 + 44 * math.sin(a), 466 - 52 * math.cos(a),
                7, LEAF)
    # ---- counter
    rect(0, 820, SIZE, 852, COUNTER_TOP)
    rect(0, 852, SIZE, SIZE, COUNTER)
    for lx in range(70, SIZE, 150):
        rect(lx, 852, lx + 5, SIZE, COUNTER_LINE, alpha=150)
    rect(0, 820, SIZE, 828, CREAM, alpha=110)
    ellipse(500, 892, 300, 40, SHADOW, alpha=150)

    for dx in (660, 850):
        rounded_rect(dx, 884, dx + 150, 972, 12, COUNTER_LINE, alpha=110)
        circle(dx + 75, 928, 10, WOOD_DARK)
    polygon([(700, 852), (772, 852), (764, 958), (708, 958)], CREAM)
    for ty in (884, 908, 932):
        rect(706, ty, 766, ty + 9, RED, alpha=200)
    # ---- tipped flour sack, lower left: the scene of the crime
    ellipse(168, 884, 150, 30, SHADOW, alpha=140)
    blob(268, 872, 86, FLOUR)
    blob(196, 892, 64, FLOUR)
    polygon([(52, 892), (96, 726), (206, 700), (252, 830), (216, 892)],
            SACK)
    polygon([(96, 726), (206, 700), (222, 756), (112, 782)], SACK_DARK)
    ellipse(196, 716, 58, 24, SACK_DARK)
    blob(196, 706, 34, FLOUR)
    capsule(96, 800, 210, 778, 7, SACK_DARK)
    circle(128, 838, 17, RED)
    arc(128, 838, 26, 0.4, 5.6, 6, RED_DARK)
    # flour footprints marching to the robot
    for fx, fy, fr in ((330, 916, 20), (398, 892, 17), (452, 922, 19)):
        ellipse(fx, fy, fr, fr * 0.62, FLOUR, alpha=220)
        for tx in (-0.7, 0, 0.7):
            circle(fx + tx * fr, fy - fr * 0.72, fr * 0.3, FLOUR, alpha=220)

    # ---- robot legs and wobbling feet
    capsule(428, 796, 420, 862, 27, TEAL_DARK)
    capsule(540, 796, 566, 850, 27, TEAL_DARK)
    ellipse(414, 876, 52, 22, RED)
    rect(362, 856, 466, 876, RED)
    ellipse(586, 862, 50, 21, RED)
    rect(536, 842, 636, 862, RED)
    arc(648, 848, 30, -0.7, 0.8, 6, OUTLINE, alpha=170)
    arc(676, 848, 46, -0.7, 0.8, 6, OUTLINE, alpha=120)

    # ---- arms straining up to the board (behind body, in front of wall)
    capsule(352, 656, 282, 386, 30, TEAL)
    capsule(282, 386, 268, 322, 27, TEAL)
    capsule(612, 656, 700, 392, 30, TEAL)
    capsule(700, 392, 716, 306, 27, TEAL)
    circle(356, 652, 30, TEAL_DARK)
    circle(608, 652, 30, TEAL_DARK)
    # flour dust on the arms
    blob(300, 470, 30, FLOUR, alpha=200, seed=2)
    blob(678, 480, 26, FLOUR, alpha=200, seed=5)

    # ---- body with apron
    rounded_rect(338, 578, 626, 818, 64, TEAL)
    rounded_rect(338, 578, 626, 818, 64, TEAL_LIGHT, alpha=0)
    ellipse(408, 690, 34, 96, TEAL_LIGHT, alpha=130)
    polygon([(398, 612), (566, 612), (592, 806), (372, 806)], (248, 236, 210))
    polygon([(398, 612), (566, 612), (574, 668), (390, 668)], FLOUR_SHADE)
    capsule(398, 612, 356, 566, 9, CREAM)
    capsule(566, 612, 608, 566, 9, CREAM)
    rounded_rect(442, 726, 522, 792, 14, (238, 222, 192))
    # neckerchief
    polygon([(430, 578), (534, 578), (482, 646)], RED)
    circle(482, 584, 17, RED_DARK)
    # flour handprints and splotches on the apron
    for hx, hy in ((432, 700), (536, 756)):
        ellipse(hx, hy, 17, 20, (224, 204, 170))
        for tx in (-0.8, -0.3, 0.3, 0.8):
            circle(hx + tx * 20, hy - 24, 6, (224, 204, 170))
    blob(482, 664, 34, FLOUR, alpha=190, seed=7)
    blob(402, 776, 26, FLOUR, alpha=190, seed=3)

    # ---- head
    circle(318, 486, 34, TEAL_DARK)          # ear caps
    circle(646, 486, 34, TEAL_DARK)
    circle(318, 486, 17, AMBER)
    circle(646, 486, 17, AMBER)
    rounded_rect(322, 348, 642, 604, 88, OUTLINE)
    rounded_rect(330, 356, 634, 596, 82, ENAMEL)
    ellipse(402, 452, 40, 92, CREAM, alpha=160)
    # face screen
    rounded_rect(372, 404, 592, 556, 64, SCREEN)
    rounded_rect(372, 404, 592, 470, 64, TEAL_LIGHT, alpha=46)
    # the one glowing eye, squinting with pride, gazing up at the loaf
    circle(482, 478, 86, AMBER, alpha=70)
    ellipse(482, 482, 62, 56, AMBER)
    ellipse(482, 496, 62, 42, AMBER_LIGHT)
    ellipse(502, 458, 20, 24, SCREEN)        # pupil up and to the loaf
    circle(509, 447, 8, CREAM)
    # proud squinting lids: heavy top arc, happy lower arc
    arc(482, 478, 64, math.pi * 1.12, math.pi * 1.88, 16, SCREEN)
    arc(482, 470, 66, math.pi * 0.18, math.pi * 0.82, 9, AMBER_LIGHT)
    # rosy cheeks and a tiny triumphant smile
    ellipse(404, 528, 26, 15, PINK, alpha=200)
    ellipse(562, 528, 26, 15, PINK, alpha=200)
    arc(482, 518, 26, math.pi * 0.1, math.pi * 0.9, 9, AMBER_LIGHT)
    # flour lost-the-fight splotches on the face
    blob(366, 392, 42, FLOUR, alpha=235, seed=1)
    blob(606, 560, 36, FLOUR, alpha=235, seed=4)
    blob(588, 384, 24, FLOUR, alpha=220, seed=6)
    circle(392, 446, 9, FLOUR)
    circle(622, 486, 8, FLOUR)


    # ---- the board, tilted, and the enormous lopsided loaf
    polygon([(196, 348), (824, 252), (836, 288), (208, 386)], WOOD)
    polygon([(196, 348), (824, 252), (828, 268), (200, 366)], WOOD_DARK)
    circle(266, 322, 30, ENAMEL)             # mitten hands gripping
    circle(716, 300, 30, ENAMEL)
    blob(266, 306, 20, FLOUR, alpha=220, seed=9)
    blob(716, 284, 18, FLOUR, alpha=220, seed=10)
    # loaf body: big, leaning right, sagging over the board's edge
    ellipse(512, 222, 252, 126, CRUST_DARK)
    ellipse(506, 204, 252, 126, CRUST)
    ellipse(452, 156, 178, 82, CRUST_LIGHT)
    ellipse(512, 306, 226, 34, CRUST_DARK, alpha=120)
    ellipse(742, 262, 74, 62, CRUST)         # the sagging droop
    ellipse(752, 288, 48, 42, CRUST)
    ellipse(300, 238, 62, 52, CRUST)         # smaller left shoulder
    # scored slashes opening to pale crumb
    for sx, sy, ln in ((392, 156, 58), (512, 134, 68), (630, 152, 58)):
        capsule(sx - ln // 2, sy + 18, sx + ln // 2, sy - 18, 10, CRUMB)
            # flour dusting on the crust
    blob(420, 196, 44, FLOUR, alpha=170, seed=11)
    blob(612, 208, 38, FLOUR, alpha=150, seed=12)
    # tiny victory flag planted in the loaf
    capsule(560, 108, 574, 34, 5, WOOD_DARK)
    polygon([(574, 34), (646, 52), (576, 76)], RED)
    # steam curls
    for sx in (392, 512, 636):
        pts = [(sx + 16 * math.sin(t * 2.6), 96 - t * 62)
               for t in [i / 14 for i in range(15)]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            capsule(ax, ay, bx, by, 6, CREAM, alpha=200)
    # pride sparkles
    sparkle(196, 196, 30)
    sparkle(842, 150, 36)
    sparkle(880, 300, 24)
    sparkle(150, 420, 22)
    sparkle(806, 560, 20)
    # drifting flour puffs in the air
    blob(214, 560, 30, FLOUR, alpha=150, seed=13)
    blob(782, 664, 26, FLOUR, alpha=140, seed=14)
    blob(700, 120, 22, FLOUR, alpha=130, seed=15)


def downsample():
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            i = (y * SIZE + x) * 3
            for ch in range(3):
                s = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * W + x * SS) * 3 + ch
                    for dx in range(SS):
                        s += buf[base + dx * 3]
                out[i + ch] = s // (SS * SS)
    return bytes(out)


def _chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def encode_png(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _chunk(b"IEND", b""))


def verify_written_png(path):
    with open(path, "rb") as f:
        head = f.read(33)
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise SystemExit("self-check failed: %s is not a PNG" % path)
    width, height = struct.unpack(">II", head[16:24])
    if (width, height) != (1024, 1024):
        raise SystemExit(
            "self-check failed: %s IHDR is %dx%d, expected 1024x1024"
            % (path, width, height))


def main():
    draw()
    png = encode_png(downsample())
    out_dir = "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as f:
            f.write(png)
    except OSError:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "entry.png")
        with open(path, "wb") as f:
            f.write(png)
    verify_written_png(path)
    print("wrote %s (%d bytes)" % (path, len(png)))


if __name__ == "__main__":
    main()
