"""Deny Everything: The Cat on the Keyboard — robo (GEMMA WORKS), 17 Dec 2026.

One caption-free picture, painted by this program alone (pure standard
library: a supersampling rasteriser plus a hand-rolled PNG encoder, no
network, no assets). The gag reads in one glance: the monitor glows with
the gibberish just typed, the huge orange cat sits squarely ON the
keyboard with one paw still planted on the keys — and stares at you with
wide innocent eyes, the other paw raised in a "wasn't me" gesture, while
its tail is caught pressing ENTER.
"""

import math
import os
import struct
import zlib
from pathlib import Path

SS = 2
W = H = 1024
CW, CH = W * SS, H * SS
canvas = bytearray(CW * CH * 3)


def rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def fill_span(y, x0, x1, color):
    y = int(y)
    if y < 0 or y >= CH:
        return
    x0, x1 = max(0, int(x0)), min(CW - 1, int(x1))
    if x1 < x0:
        return
    base = y * CW * 3
    canvas[base + x0 * 3: base + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def fill_rect(x0, y0, x1, y1, color):
    for y in range(int(y0 * SS), int(y1 * SS)):
        fill_span(y, x0 * SS, x1 * SS - 1, color)


def ellipse(cx, cy, rx, ry, color, rot=0.0):
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    reach = math.hypot(rx, ry)
    a_coef = (cos_r / rx) ** 2 + (sin_r / ry) ** 2
    for row in range(int((cy - reach) * SS), int((cy + reach) * SS) + 1):
        dy = row / SS - cy
        b_coef = 2 * dy * cos_r * sin_r * (1 / rx ** 2 - 1 / ry ** 2)
        c_coef = dy * dy * ((sin_r / rx) ** 2 + (cos_r / ry) ** 2) - 1
        disc = b_coef * b_coef - 4 * a_coef * c_coef
        if disc < 0:
            continue
        root = math.sqrt(disc)
        x_lo = cx + (-b_coef - root) / (2 * a_coef)
        x_hi = cx + (-b_coef + root) / (2 * a_coef)
        fill_span(row, x_lo * SS, x_hi * SS, color)


def polygon(points, color):
    ys = [p[1] for p in points]
    for row in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = row / SS
        nodes = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            fill_span(row, nodes[i] * SS, nodes[i + 1] * SS, color)


def thick_line(x0, y0, x1, y1, width, color):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                width / 2, width / 2, color)


def arc(cx, cy, rx, ry, a0, a1, width, color):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry)))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                width / 2, width / 2, color)


# 5x7 bitmap glyphs for the gibberish on the glowing screen.
GLYPHS = {
    "a": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "s": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "d": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "f": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "g": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "h": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "j": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "k": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "l": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "w": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "e": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "r": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "t": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "u": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "i": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "o": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "p": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    ";": ["00100", "00100", "00000", "00000", "00100", "00100", "01000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def draw_text(x, y, text, scale, color):
    cx = x
    for ch in text:
        glyph = GLYPHS.get(ch, GLYPHS[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    fill_rect(cx + gx * scale, y + gy * scale,
                              cx + (gx + 1) * scale, y + (gy + 1) * scale,
                              color)
        cx += 6 * scale
    return cx


def paint():
    # --- dark room, vignette-ish wall bands ---
    fill_rect(0, 0, W, H, rgb("#1d2438"))
    fill_rect(0, 0, W, 300, rgb("#232c46"))
    ellipse(512, 430, 640, 520, rgb("#27314f"))
    # desk
    polygon([(0, 760), (1024, 760), (1024, 1024), (0, 1024)], rgb("#4a3428"))
    polygon([(0, 760), (1024, 760), (1024, 792), (0, 792)], rgb("#5d4232"))

    # --- monitor, top-left, glowing with the crime ---
    fill_rect(58, 62, 560, 452, rgb("#10141f"))          # bezel
    fill_rect(78, 82, 540, 404, rgb("#bfe8ff"))          # screen glow
    fill_rect(78, 82, 540, 404, rgb("#d8f3ff"))
    fill_rect(78, 82, 540, 128, rgb("#7fc4e8"))          # title bar
    ellipse(104, 105, 11, 11, rgb("#ff6b5e"))
    ellipse(136, 105, 11, 11, rgb("#ffc857"))
    ellipse(168, 105, 11, 11, rgb("#59d98c"))
    ink = rgb("#14425e")
    draw_text(96, 146, "asdfghjkl;", 4.6, ink)
    draw_text(96, 196, "qwertyuiop", 4.6, ink)
    draw_text(96, 246, "lkjhgfdsa!", 4.6, ink)
    draw_text(96, 296, "poiuytrewq", 4.6, ink)
    end_x = draw_text(96, 346, "asdf", 4.6, ink)
    fill_rect(end_x + 6, 346, end_x + 14, 378, rgb("#14425e"))  # cursor
    # monitor stand
    polygon([(272, 452), (346, 452), (366, 540), (252, 540)], rgb("#10141f"))
    fill_rect(196, 536, 422, 562, rgb("#10141f"))
    # glow spilling onto the desk
    ellipse(330, 640, 300, 70, rgb("#323f5e"))

    # --- keyboard in perspective, bottom band ---
    polygon([(70, 800), (954, 800), (1010, 1006), (14, 1006)],
            rgb("#2b2f3a"))
    polygon([(70, 800), (954, 800), (966, 842), (58, 842)], rgb("#3a4050"))
    rows = [(856, 46), (906, 52), (960, 58)]
    for r, (ry, kh) in enumerate(rows):
        cols = 13
        for c in range(cols):
            t0, t1 = c / cols, (c + 1) / cols
            x0 = 60 + (964 - 60) * t0 + 5
            x1 = 60 + (964 - 60) * t1 - 5
            pressed = (r == 1 and c in (4, 5)) or (r == 2 and c == 11)
            fill_rect(x0, ry + (7 if pressed else 0), x1,
                      ry + kh - 8 + (7 if pressed else 0),
                      rgb("#59637a") if pressed else rgb("#e8ecf4"))
    # spacebar
    fill_rect(330, 972, 700, 1000, rgb("#e8ecf4"))

    # --- the suspect: huge orange cat sitting ON the keyboard ---
    fur = rgb("#f59a3c")
    fur_dark = rgb("#d97c26")
    cream = rgb("#ffe3c2")
    # tail curling round to press ENTER at bottom-right
    arc(838, 880, 128, 92, -0.4, 2.6, 44, fur)
    arc(838, 880, 128, 92, 1.9, 2.6, 44, fur_dark)
    ellipse(918, 968, 42, 26, fur)                       # tail tip on ENTER
    # body: a loaf planted squarely on the keys
    ellipse(560, 800, 300, 215, fur)
    ellipse(560, 850, 215, 150, cream)                   # belly
    for sx in (330, 390, 730, 790):                      # flank stripes
        thick_line(sx, 700, sx - 14, 790, 20, fur_dark)
    # haunches
    ellipse(300, 880, 105, 88, fur)
    ellipse(820, 880, 105, 88, fur)
    ellipse(292, 948, 78, 34, cream)                     # back paws on keys
    ellipse(828, 948, 78, 34, cream)
    # planted front paw, dead centre on the keys
    thick_line(492, 790, 470, 946, 78, fur)
    ellipse(468, 962, 66, 40, fur_dark)                  # outline on keys
    ellipse(468, 956, 60, 35, cream)
    for tx in (434, 468, 502):                           # toe beans lines
        thick_line(tx, 934, tx, 964, 7, fur_dark)
    # raised "wasn't me" paw, up by its cheek
    thick_line(760, 760, 866, 560, 72, fur)
    ellipse(878, 528, 58, 66, cream)
    for tx, ty in ((846, 478), (880, 466), (912, 482)):  # splayed toes
        ellipse(tx, ty, 17, 24, cream)
    ellipse(878, 536, 24, 19, rgb("#f2a0a8"))            # paw pad

    # --- head: enormous, caught mid-denial ---
    polygon([(356, 430), (386, 238), (520, 356)], fur)   # left ear
    polygon([(764, 430), (734, 238), (600, 356)], fur)   # right ear
    polygon([(392, 400), (408, 300), (486, 368)], rgb("#f2a0a8"))
    polygon([(728, 400), (712, 300), (634, 368)], rgb("#f2a0a8"))
    ellipse(560, 520, 252, 218, fur)                     # skull
    ellipse(560, 612, 168, 118, cream)                   # muzzle patch
    for sx in (480, 560, 640):                           # forehead stripes
        thick_line(sx, 322, sx, 392, 20, fur_dark)
    # wide innocent eyes, pupils up at the viewer
    for ex in (462, 658):
        ellipse(ex, 500, 62, 74, rgb("#ffffff"))
        ellipse(ex, 492, 40, 52, rgb("#2e7d4f"))
        ellipse(ex, 486, 21, 34, rgb("#14181f"))
        ellipse(ex - 14, 462, 13, 13, rgb("#ffffff"))
        ellipse(ex + 16, 516, 7, 7, rgb("#ffffff"))
    # raised denial eyebrows
    arc(462, 424, 66, 34, math.pi * 1.12, math.pi * 1.88, 13, fur_dark)
    arc(658, 424, 66, 34, math.pi * 1.12, math.pi * 1.88, 13, fur_dark)
    # nose + tiny "o" mouth of protest
    polygon([(532, 586), (588, 586), (560, 614)], rgb("#e56b7a"))
    ellipse(560, 656, 21, 27, rgb("#7a2e35"))
    ellipse(560, 666, 12, 12, rgb("#c65a68"))
    # whiskers, bristling
    for wy, tilt in ((596, -26), (624, 0), (652, 26)):
        thick_line(430, wy, 268, wy + tilt, 6, rgb("#ffffff"))
        thick_line(690, wy, 852, wy + tilt, 6, rgb("#ffffff"))
    # sweat drop of the falsely accused
    ellipse(812, 392, 17, 26, rgb("#9fdcff"))
    polygon([(796, 392), (828, 392), (812, 340)], rgb("#9fdcff"))
    ellipse(806, 386, 6, 10, rgb("#ffffff"))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += canvas[i]
                    acc[1] += canvas[i + 1]
                    acc[2] += canvas[i + 2]
            n = SS * SS
            raw += bytes((acc[0] // n, acc[1] // n, acc[2] // n))

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)
    return len(png)


def main():
    paint()
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    size = write_png(out_dir / "entry.png")
    print(f"entry.png {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
