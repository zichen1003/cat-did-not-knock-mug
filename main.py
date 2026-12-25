#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

A chubby orange tabby sits bolt upright on a kitchen table beside a
freshly overturned red mug, paws folded like a saint under a crooked
halo, huge innocent eyes fixed on the viewer -- while one paw is
soaked in coffee and wet pawprints lead straight from the spill to
the cat. The denial is perfect; the evidence is not.

Pure standard library: a tiny supersampled rasterizer (ellipses,
polygons, capsules, arcs) writes a 1024x1024 PNG via zlib + struct.
"""
import math, os, struct, zlib

SS = 2                 # supersampling factor for anti-aliasing
W = H = 1024 * SS      # internal canvas; downsampled to 1024x1024
px = bytearray(W * H * 3)

# palette
INK = (74, 44, 32); WALL_TOP = (250, 226, 188); WALL_BOT = (243, 199, 151)
TILE = (238, 205, 165); TABLE = (176, 116, 72); TABLE_DK = (146, 90, 54)
TABLE_LT = (198, 140, 92); FUR = (245, 160, 76); FUR_DK = (222, 122, 48)
FUR_LT = (252, 190, 110); CREAM = (255, 240, 214); PINK = (248, 160, 160)
BLUSH = (250, 150, 130); RED = (205, 52, 48); RED_DK = (160, 34, 36)
RED_LT = (232, 96, 84); COFFEE = (92, 52, 30); COFFEE_DK = (64, 34, 20)
COFFEE_LT = (140, 92, 56); GOLD = (252, 196, 64); GOLD_LT = (255, 226, 130)
WHITE = (255, 252, 246); EYE = (46, 30, 24)

def _span(y, x0, x1, col, alpha=1.0):
    """Fill one horizontal run on internal row y (design coords)."""
    iy = int(round(y * SS))
    if iy < 0 or iy >= H:
        return
    a = max(0, int(round(x0 * SS)))
    b = min(W, int(round(x1 * SS)))
    if b <= a:
        return
    i = (iy * W + a) * 3
    if alpha >= 1.0:
        px[i:i + (b - a) * 3] = bytes(col) * (b - a)
    else:
        keep = 1.0 - alpha
        r, g, bl = col
        for j in range(i, i + (b - a) * 3, 3):
            px[j] = int(px[j] * keep + r * alpha)
            px[j + 1] = int(px[j + 1] * keep + g * alpha)
            px[j + 2] = int(px[j + 2] * keep + bl * alpha)

def rect(x0, y0, x1, y1, col, alpha=1.0):
    y = y0
    while y < y1:
        _span(y, x0, x1, col, alpha)
        y += 1.0 / SS

def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    y = cy - ry
    while y <= cy + ry:
        t = (y - cy) / ry
        dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
        _span(y, cx - dx, cx + dx, col, alpha)
        y += 1.0 / SS

def rellipse(cx, cy, rx, ry, deg, col, alpha=1.0):
    """Rotated ellipse, point-tested over its bounding box."""
    th = math.radians(deg)
    ct, st = math.cos(th), math.sin(th)
    ext = math.hypot(rx, ry)
    y = cy - ext
    while y <= cy + ext:
        x = cx - ext
        run = None
        while x <= cx + ext:
            dx, dy = x - cx, y - cy
            u = (dx * ct + dy * st) / rx
            v = (-dx * st + dy * ct) / ry
            inside = u * u + v * v <= 1.0
            if inside and run is None:
                run = x
            elif not inside and run is not None:
                _span(y, run, x, col, alpha)
                run = None
            x += 1.0 / SS
        if run is not None:
            _span(y, run, cx + ext, col, alpha)
        y += 1.0 / SS

def poly(points, col, alpha=1.0):
    """Scanline polygon fill."""
    ys = [p[1] for p in points]
    y = min(ys)
    n = len(points)
    while y <= max(ys):
        hits = []
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                hits.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        hits.sort()
        for i in range(0, len(hits) - 1, 2):
            _span(y, hits[i], hits[i + 1], col, alpha)
        y += 1.0 / SS

def blob(cx, cy, radii, col, alpha=1.0, squash=0.55):
    """Irregular puddle: polar radii, vertically squashed."""
    pts = []
    n = len(radii)
    for i, r in enumerate(radii):
        a = 2 * math.pi * i / n
        pts.append((cx + r * math.cos(a), cy + r * squash * math.sin(a)))
    poly(pts, col, alpha)

def line(x0, y0, x1, y1, width, col, alpha=1.0):
    """Thick line as a capsule (offset polygon + round caps)."""
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * width / 2, dx / ln * width / 2
    poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
          (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], col, alpha)
    ellipse(x0, y0, width / 2, width / 2, col, alpha)
    ellipse(x1, y1, width / 2, width / 2, col, alpha)

def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) / 6))
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, col, alpha)
        prev = p

def rrect(x0, y0, x1, y1, r, col, alpha=1.0):
    rect(x0 + r, y0, x1 - r, y1, col, alpha)
    rect(x0, y0 + r, x1, y1 - r, col, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, col, alpha)

def outlined_ellipse(cx, cy, rx, ry, fill, ow=7):
    ellipse(cx, cy, rx + ow, ry + ow, INK)
    ellipse(cx, cy, rx, ry, fill)

def pawprint(cx, cy, s, deg, alpha=0.85):
    """One wet coffee pawprint: pad plus four toes."""
    th = math.radians(deg)
    ct, st = math.cos(th), math.sin(th)

    def place(dx, dy, rx, ry):
        rellipse(cx + dx * ct - dy * st, cy + dx * st + dy * ct,
                 rx, ry, deg, COFFEE_DK, alpha)
    place(0, 6 * s, 17 * s, 13 * s)
    for dx, dy in ((-20, -8), (-7, -15), (7, -15), (20, -8)):
        place(dx * s, dy * s, 6.5 * s, 8.5 * s)

# ---- scene ---------------------------------------------------------
def background():
    for y in range(0, 700):
        t = y / 700
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        _span(y, 0, 1024, col)
        _span(y + 0.5, 0, 1024, col)
    # subtle kitchen tiles
    for x in range(0, 1025, 128):
        rect(x, 0, x + 3, 700, TILE)
    for y in range(0, 701, 128):
        rect(0, y, 1024, y + 3, TILE)
    # window with morning light, upper left
    rrect(66, 64, 322, 330, 18, INK)
    rrect(78, 76, 310, 318, 12, (196, 228, 238))
    ellipse(250, 140, 42, 42, (255, 224, 130))
    ellipse(150, 150, 58, 24, WHITE, 0.9)
    ellipse(196, 136, 44, 20, WHITE, 0.9)
    rect(188, 76, 200, 318, INK)
    rect(78, 190, 310, 202, INK)
    # light shaft slanting onto the table
    poly([(90, 330), (310, 330), (620, 760), (300, 760)],
         (255, 240, 200), 0.16)
    # hanging plant, upper right
    line(880, 0, 880, 96, 5, INK)
    poly([(828, 96), (932, 96), (912, 168), (848, 168)], (196, 96, 70))
    poly([(828, 96), (932, 96), (926, 120), (834, 120)], (170, 76, 56))
    for dx, dy, deg in ((-52, -6, -50), (-26, -34, -25), (0, -44, 0),
                        (28, -34, 25), (54, -4, 50), (-40, 26, -70),
                        (42, 28, 70)):
        rellipse(880 + dx, 96 + dy, 15, 38, deg, (96, 160, 96))
        rellipse(880 + dx, 96 + dy, 8, 30, deg, (124, 186, 112))
    # table: top surface and front edge
    poly([(0, 700), (1024, 700), (1024, 1024), (0, 1024)], TABLE)
    rect(0, 700, 1024, 716, TABLE_LT)
    for i, y in enumerate(range(780, 1024, 82)):
        rect(0, y, 1024, y + 4, TABLE_DK, 0.55)
    for x, y, ln in ((90, 748, 210), (640, 824, 260), (150, 906, 300),
                     (700, 958, 220), (420, 748, 150)):
        line(x, y, x + ln, y, 4, TABLE_DK, 0.35)

def spill_and_prints():
    # coffee puddle spreading from the mug toward the cat, kept low
    # and wide so it stays visible in front of both
    blob(772, 908, [176, 138, 108, 138, 188, 208, 184, 138, 116, 146],
         INK, squash=0.40)
    blob(772, 904, [168, 131, 101, 131, 180, 200, 176, 131, 109, 139],
         COFFEE, squash=0.40)
    blob(758, 892, [108, 84, 64, 84, 116, 126, 108, 80, 70, 90],
         COFFEE_LT, alpha=0.5, squash=0.38)
    ellipse(692, 880, 46, 10, WHITE, 0.28)      # glossy sheen
    ellipse(846, 926, 34, 7, WHITE, 0.22)
    for cx, cy, r in ((500, 936, 13), (926, 838, 11),
                      (950, 884, 8), (560, 966, 10), (884, 964, 12)):
        ellipse(cx, cy, r, r * 0.62, COFFEE)

def foreground_prints():
    # wet pawprints in the foreground: the trail of evidence runs
    # from the puddle, across the table, straight to the cat's paw
    pawprint(596, 936, 1.15, -55)
    pawprint(512, 966, 1.1, -72)
    pawprint(436, 940, 1.05, -50)

def mug():
    # overturned red mug on its side, mouth facing the spill (left)
    ellipse(798, 902, 150, 26, INK, 0.18)       # shadow
    # handle, looped up at the back end
    arc(916, 792, 52, 66, -95, 130, 26, INK)
    arc(916, 792, 52, 66, -95, 130, 15, RED)
    # body: tapered barrel lying sideways
    poly([(700, 726), (902, 748), (902, 872), (700, 896)], INK)
    poly([(708, 734), (894, 755), (894, 865), (708, 888)], RED)
    poly([(708, 734), (894, 755), (894, 792), (708, 778)], RED_LT)
    poly([(708, 852), (894, 836), (894, 865), (708, 888)], RED_DK)
    # base rim at the right end
    rellipse(894, 810, 20, 58, 4, INK)
    rellipse(894, 810, 13, 50, 4, RED_DK)
    # open mouth at the left end, dark coffee inside
    rellipse(706, 811, 34, 86, 4, INK)
    rellipse(706, 811, 27, 78, 4, WHITE)
    rellipse(704, 811, 21, 68, 4, COFFEE_DK)
    rellipse(698, 786, 8, 26, 10, COFFEE_LT, 0.8)
    # coffee dribbling from the mouth into the puddle
    poly([(690, 862), (716, 866), (724, 902), (686, 904)], COFFEE)
    ellipse(702, 910, 30, 9, COFFEE)
    # white paw emblem on the barrel
    ellipse(806, 822, 22, 17, WHITE)
    for dx, dy in ((-26, -18), (-9, -27), (9, -27), (26, -18)):
        ellipse(806 + dx, 822 + dy, 8, 11, WHITE)
    # steam curls: it was fresh, seconds ago
    for x, ph in ((742, 0), (806, 2.1)):
        prev = None
        for i in range(21):
            t = i / 20
            p = (x + 20 * math.sin(ph + t * 5.2), 706 - t * 118)
            if prev:
                line(prev[0], prev[1], p[0], p[1], 9 - 4 * t,
                     WHITE, 0.55 - 0.3 * t)
            prev = p
    # splash droplets still in the air
    for cx, cy, r in ((656, 742, 10), (626, 790, 8), (676, 700, 7),
                      (600, 742, 6)):
        ellipse(cx, cy, r, r * 1.25, COFFEE)
        ellipse(cx - r * 0.3, cy - r * 0.4, r * 0.32, r * 0.4, WHITE, 0.7)

def cat():
    cx = 408
    ellipse(cx + 6, 912, 238, 40, INK, 0.20)    # shadow
    # tail curling around the front, striped tip kept clear of the mug
    arc(cx + 132, 844, 128, 56, -18, 205, 52, INK)
    arc(cx + 132, 844, 128, 56, -18, 205, 38, FUR)
    for a in (150, 178, 205):
        t = math.radians(a)
        x, y = cx + 132 + 128 * math.cos(t), 844 + 56 * math.sin(t)
        line(x, y - 18, x + 6, y + 18, 13, FUR_DK)
    # haunches and pear-shaped body, sitting upright
    outlined_ellipse(cx - 158, 812, 86, 104, FUR)
    outlined_ellipse(cx + 158, 812, 86, 104, FUR)
    outlined_ellipse(cx, 668, 196, 238, FUR, ow=8)
    ellipse(cx - 108, 560, 74, 128, FUR_LT, 0.55)   # lit side
    outlined_ellipse(cx, 716, 118, 168, CREAM, ow=5)
    # body stripes peeking at the sides
    for sx, sy, deg in ((-178, 600, 24), (-188, 672, 12),
                        (178, 600, -24), (188, 672, -12)):
        line(cx + sx, sy, cx + sx * 0.82, sy + 34, 15, FUR_DK)
    # hind paws splayed at the base
    for dx in (-168, 168):
        outlined_ellipse(cx + dx, 896, 62, 34, CREAM, ow=6)
        for t in (-22, 0, 22):
            line(cx + dx + t, 878, cx + dx + t, 896, 5, INK, 0.55)
    # ears: tall triangles, pink inners
    for s in (-1, 1):
        poly([(cx + s * 196, 330), (cx + s * 168, 128),
              (cx + s * 52, 238)], INK)
        poly([(cx + s * 182, 318), (cx + s * 162, 152),
              (cx + s * 66, 242)], FUR)
        poly([(cx + s * 158, 292), (cx + s * 152, 190),
              (cx + s * 92, 244)], PINK)
    # big round head
    outlined_ellipse(cx, 392, 216, 192, FUR, ow=8)
    ellipse(cx - 118, 318, 84, 96, FUR_LT, 0.5)
    # forehead tabby stripes
    for dx, ln in ((-72, 52), (-24, 66), (24, 66), (72, 52)):
        line(cx + dx, 222, cx + dx * 0.9, 222 + ln, 15, FUR_DK)
    for s in (-1, 1):                            # cheek stripes
        line(cx + s * 196, 420, cx + s * 152, 436, 13, FUR_DK)
        line(cx + s * 192, 470, cx + s * 152, 472, 13, FUR_DK)
    # cream muzzle
    ellipse(cx, 500, 104, 72, CREAM)
    # huge innocent eyes, glancing up and away from the mug
    for s in (-1, 1):
        ex = cx + s * 88
        outlined_ellipse(ex, 404, 52, 66, WHITE, ow=6)
        ellipse(ex - 13, 384, 30, 42, EYE)       # pupils up-left
        ellipse(ex - 24, 364, 12, 16, WHITE)
        ellipse(ex + 2, 402, 6, 8, WHITE, 0.9)
        arc(ex, 318, 52, 30, 205, 335, 9, INK)   # raised brows
    # tiny pink nose and a small, very innocent "o" mouth
    poly([(cx - 17, 478), (cx + 17, 478), (cx, 498)], PINK)
    line(cx, 498, cx, 510, 5, INK)
    outlined_ellipse(cx, 528, 15, 18, (150, 70, 66), ow=5)
    ellipse(cx, 536, 9, 8, PINK)
    # blush and whiskers
    ellipse(cx - 152, 492, 34, 19, BLUSH, 0.65)
    ellipse(cx + 152, 492, 34, 19, BLUSH, 0.65)
    for s in (-1, 1):
        for dy, tilt in ((-16, -14), (2, 0), (20, 14)):
            line(cx + s * 96, 486 + dy, cx + s * 238, 486 + dy + tilt,
                 5, INK, 0.6)
    # front legs folded neatly together, saint-like
    for s in (-1, 1):
        lx = cx + s * 52
        rrect(lx - 44, 640, lx + 44, 884, 42, INK)
        rrect(lx - 37, 647, lx + 37, 877, 36, FUR)
        line(lx - 30, 712, lx + 30, 712, 12, FUR_DK)
        line(lx - 30, 756, lx + 30, 756, 12, FUR_DK)
    # folded paws, one crossed over the other
    outlined_ellipse(cx - 46, 872, 58, 36, CREAM, ow=6)
    outlined_ellipse(cx + 52, 884, 58, 36, CREAM, ow=6)
    for t in (-20, 2):
        line(cx - 46 + t, 850, cx - 46 + t, 868, 5, INK, 0.55)
        line(cx + 52 + t, 862, cx + 52 + t, 880, 5, INK, 0.55)
    # ...and the right paw is soaked in coffee. Caught.
    blob(cx + 70, 896, [42, 34, 26, 32, 40, 36, 28, 34], COFFEE_LT,
         alpha=0.95, squash=0.55)
    ellipse(cx + 58, 888, 16, 6, WHITE, 0.35)
    ellipse(cx + 88, 922, 9, 13, COFFEE)
    ellipse(cx + 52, 930, 6, 9, COFFEE)

def halo():
    # crooked halo, slipped sideways over one ear
    cx, cy, deg = 452, 118, -13
    rellipse(cx, cy, 128, 34, deg, GOLD_LT, 0.35)
    rellipse(cx, cy, 112, 27, deg, GOLD)
    rellipse(cx, cy, 112, 27, deg, INK, 0.0)
    # punch the middle back out with wall colour, then re-glow
    rellipse(cx, cy, 84, 15, deg, (248, 220, 180))
    rellipse(cx - 44, cy - 16, 40, 8, deg, GOLD_LT)
    for x, y, r in ((620, 84, 6), (646, 168, 5)):
        line(x - r * 2, y, x + r * 2, y, 5, GOLD)
        line(x, y - r * 2, x, y + r * 2, 5, GOLD)

def save_png(path):
    # box-downsample SSxSS -> 1024x1024
    out = bytearray(1024 * 1024 * 3)
    stride = W * 3
    for y in range(1024):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[o + 1] = (px[i0 + 1] + px[i0 + 4] +
                          px[i1 + 1] + px[i1 + 4]) >> 2
            out[o + 2] = (px[i0 + 2] + px[i0 + 5] +
                          px[i1 + 2] + px[i1 + 5]) >> 2
            o += 3
    raw = b"".join(b"\x00" + bytes(out[y * 3072:(y + 1) * 3072])
                   for y in range(1024))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

def main():
    background()
    spill_and_prints()
    mug()
    cat()
    foreground_prints()
    halo()
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        size = save_png(path)
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
        size = save_png(path)
    print(f"wrote {path}: {size} bytes, 1024x1024")

if __name__ == "__main__":
    main()
