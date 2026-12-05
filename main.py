#!/usr/bin/env python3
"""THE DAILY WORLD - Friday 4 December 2026 - picture-led broadsheet (V3).

One image that sums up the world's news of Friday 4 December 2026.
Structure: a medium Kyiv hero plus ten small drawn scenes spread across
the page, a UTC timeline strip, three regional columns, an IN NUMBERS
strip, a label legend and a DATE CHECK box.  Python standard library
only; the page is rendered at 2x and box-downscaled (supersampling).
Deterministic: all randomness comes from one seeded LCG.
"""

import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
W, H = 1000, 1024           # final image size
CW, CH = W * SS, H * SS     # canvas size
buf = bytearray(CW * CH * 3)

# ---------------------------------------------------------------- LCG
_state = [987654321]


def reset_seed(s):
    _state[0] = s & 0x7FFFFFFF


def rnd():
    _state[0] = (_state[0] * 1103515245 + 12345) & 0x7FFFFFFF
    return _state[0] / 0x7FFFFFFF


def rrange(a, b):
    return a + (b - a) * rnd()


# ---------------------------------------------------------------- colours
PAPER = (246, 241, 227)
PAPER2 = (238, 231, 210)
INK = (24, 20, 14)
SOFT = (92, 84, 68)
RULE = (60, 52, 40)
RED = (163, 31, 31)
WHITE = (255, 255, 255)
CHIP = {
    "CONFIRMED": (38, 110, 44),
    "CLAIM": (178, 28, 28),
    "REPORTED": (168, 116, 10),
    "PENDING": (106, 27, 154),
    "FORECAST": (21, 84, 168),
}

clip = [0, 0, CW, CH]


def set_clip(x, y, w, h):
    clip[0] = int(x * SS); clip[1] = int(y * SS)
    clip[2] = int((x + w) * SS); clip[3] = int((y + h) * SS)


def no_clip():
    clip[0] = 0; clip[1] = 0; clip[2] = CW; clip[3] = CH


def put(sx, sy, col, a=1.0):
    if sx < clip[0] or sx >= clip[2] or sy < clip[1] or sy >= clip[3]:
        return
    i = (sy * CW + sx) * 3
    if a >= 1.0:
        buf[i] = col[0]; buf[i + 1] = col[1]; buf[i + 2] = col[2]
    else:
        b = 1.0 - a
        buf[i] = int(buf[i] * b + col[0] * a)
        buf[i + 1] = int(buf[i + 1] * b + col[1] * a)
        buf[i + 2] = int(buf[i + 2] * b + col[2] * a)


def rect(x, y, w, h, col, a=1.0):
    x0 = max(int(x * SS), clip[0]); x1 = min(int((x + w) * SS), clip[2])
    y0 = max(int(y * SS), clip[1]); y1 = min(int((y + h) * SS), clip[3])
    if x1 <= x0 or y1 <= y0:
        return
    if a >= 1.0:
        row = bytes(col) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * CW + x0) * 3
            buf[i:i + len(row)] = row
    else:
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                put(xx, yy, col, a)


ART = []  # artwork rectangles (final-image coords) for the texture pass


def art(x, y, w, h):
    ART.append((int(x), int(y), int(w), int(h)))


def _bnoise(bx, by):
    """Deterministic per-final-pixel noise in [-0.5, 0.5): constant over
    each 2x2 supersample block, so it survives the box downscale."""
    v = (bx * 374761393 + by * 668265263) & 0xFFFFFFFF
    v = ((v ^ (v >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((v >> 8) & 0xFFFF) / 65535.0 - 0.5


def grad(x, y, w, h, c1, c2, dith=0):
    """Vertical gradient, optional deterministic dither (artwork only)."""
    x0 = max(int(x * SS), clip[0]); x1 = min(int((x + w) * SS), clip[2])
    y0 = max(int(y * SS), clip[1]); y1 = min(int((y + h) * SS), clip[3])
    if x1 <= x0 or y1 <= y0:
        return
    span = max(1, int(h * SS) - 1)
    for yy in range(y0, y1):
        t = (yy - int(y * SS)) / span
        base = (int(c1[0] + (c2[0] - c1[0]) * t),
                int(c1[1] + (c2[1] - c1[1]) * t),
                int(c1[2] + (c2[2] - c1[2]) * t))
        i = (yy * CW + x0) * 3
        if dith:
            for xx in range(x0, x1):
                n = int(_bnoise(xx // SS, yy // SS) * 2 * dith)
                buf[i] = max(0, min(255, base[0] + n))
                buf[i + 1] = max(0, min(255, base[1] + n))
                buf[i + 2] = max(0, min(255, base[2] + n))
                i += 3
        else:
            row = bytes(base) * (x1 - x0)
            buf[i:i + len(row)] = row


def poly(pts, col, a=1.0):
    P = [(px * SS, py * SS) for px, py in pts]
    ys = [p[1] for p in P]
    y0 = max(int(min(ys)), clip[1]); y1 = min(int(max(ys)) + 1, clip[3])
    n = len(P)
    for yy in range(y0, y1):
        yc = yy + 0.5
        xs = []
        for i in range(n):
            xa, ya = P[i]
            xb, yb = P[(i + 1) % n]
            if (ya <= yc < yb) or (yb <= yc < ya):
                xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            xa = max(int(xs[k]), clip[0]); xb = min(int(xs[k + 1]) + 1, clip[2])
            if xb <= xa:
                continue
            if a >= 1.0:
                i = (yy * CW + xa) * 3
                row = bytes(col) * (xb - xa)
                buf[i:i + len(row)] = row
            else:
                for xx in range(xa, xb):
                    put(xx, yy, col, a)


def ellipse(cx, cy, rx, ry, col, a=1.0):
    pts = []
    for i in range(28):
        t = 2 * math.pi * i / 28
        pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    poly(pts, col, a)


def line(x1, y1, x2, y2, w, col, a=1.0):
    dx, dy = x2 - x1, y2 - y1
    ln = math.hypot(dx, dy) or 1e-6
    nx, ny = -dy / ln * w / 2, dx / ln * w / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, a)
    ellipse(x1, y1, w / 2, w / 2, col, a)
    ellipse(x2, y2, w / 2, w / 2, col, a)


def pline(pts, w, col, a=1.0, close=False):
    q = list(pts) + ([pts[0]] if close else [])
    for i in range(len(q) - 1):
        line(q[i][0], q[i][1], q[i + 1][0], q[i + 1][1], w, col, a)


def frame(x, y, w, h, col, t=1.2):
    rect(x, y, w, t, col); rect(x, y + h - t, w, t, col)
    rect(x, y, t, h, col); rect(x + w - t, y, t, h, col)


# ---------------------------------------------------------------- stroke font
# Glyphs live in a box 8 wide, cap height 10, baseline y=10 (y grows down).
GL = {
    'A': (8, [[(0, 10), (4, 0), (8, 10)], [(1.7, 6.4), (6.3, 6.4)]]),
    'B': (7, [[(0, 0), (0, 10)], [(0, 0), (4.2, 0), (5.6, 1.2), (5.6, 3.4), (4.2, 4.8), (0, 4.8)],
              [(0, 4.8), (4.8, 4.8), (6.2, 6.2), (6.2, 8.6), (4.8, 10), (0, 10)]]),
    'C': (7.6, [[(7.4, 2.2), (5.4, 0.4), (3, 0), (1, 1.4), (0.2, 4), (0.2, 6), (1, 8.6), (3, 10), (5.4, 9.6), (7.4, 7.8)]]),
    'D': (7.4, [[(0, 0), (0, 10)], [(0, 0), (4.4, 0), (6.4, 2), (7, 5), (6.4, 8), (4.4, 10), (0, 10)]]),
    'E': (7, [[(7, 0), (0, 0), (0, 10), (7, 10)], [(0, 5), (5.4, 5)]]),
    'F': (6.8, [[(7, 0), (0, 0), (0, 10)], [(0, 5), (5.2, 5)]]),
    'G': (7.6, [[(7.4, 2.2), (5.4, 0.4), (3, 0), (1, 1.4), (0.2, 4), (0.2, 6), (1, 8.6), (3, 10), (5.4, 9.6), (7.4, 8.4), (7.4, 5.6), (4.6, 5.6)]]),
    'H': (7, [[(0, 0), (0, 10)], [(7, 0), (7, 10)], [(0, 5), (7, 5)]]),
    'I': (2.6, [[(1.3, 0), (1.3, 10)], [(0.1, 0), (2.5, 0)], [(0.1, 10), (2.5, 10)]]),
    'J': (6.8, [[(6.4, 0), (6.4, 7.4), (5, 9.4), (3, 10), (1.2, 9.2), (0.4, 7.6)]]),
    'K': (7, [[(0, 0), (0, 10)], [(6.8, 0), (0.7, 5.3)], [(1.9, 4.1), (7, 10)]]),
    'L': (6.6, [[(0, 0), (0, 10), (6.6, 10)]]),
    'M': (8, [[(0, 10), (0, 0), (4, 6.4), (8, 0), (8, 10)]]),
    'N': (7, [[(0, 10), (0, 0), (7, 10), (7, 0)]]),
    'O': (8, [[(4, 0), (6.8, 1), (7.8, 3.4), (7.8, 6.6), (6.8, 9), (4, 10), (1.2, 9), (0.2, 6.6), (0.2, 3.4), (1.2, 1), (4, 0)]]),
    'P': (6.6, [[(0, 10), (0, 0), (4.6, 0), (6, 1.4), (6, 3.6), (4.6, 5), (0, 5)]]),
    'Q': (8, [[(4, 0), (6.8, 1), (7.8, 3.4), (7.8, 6.6), (6.8, 9), (4, 10), (1.2, 9), (0.2, 6.6), (0.2, 3.4), (1.2, 1), (4, 0)], [(5, 7.4), (8, 10.6)]]),
    'R': (6.8, [[(0, 10), (0, 0), (4.6, 0), (6, 1.4), (6, 3.6), (4.6, 5), (0, 5)], [(3.4, 5), (7, 10)]]),
    'S': (7.2, [[(7, 1.8), (5, 0.2), (2.6, 0), (0.8, 1.6), (1, 3.4), (3, 4.6), (5.4, 5.6), (6.8, 7), (6.2, 9), (4, 10), (1.4, 9.6), (0.2, 8.2)]]),
    'T': (8, [[(0, 0), (8, 0)], [(4, 0), (4, 10)]]),
    'U': (7, [[(0, 0), (0, 6.8), (1, 9), (3.4, 10), (5.4, 9), (7, 6.8), (7, 0)]]),
    'V': (7.6, [[(0, 0), (3.8, 10), (7.6, 0)]]),
    'W': (8, [[(0, 0), (2, 10), (4, 3), (6, 10), (8, 0)]]),
    'X': (7, [[(0, 0), (7, 10)], [(7, 0), (0, 10)]]),
    'Y': (7, [[(0, 0), (3.5, 4.6), (7, 0)], [(3.5, 4.6), (3.5, 10)]]),
    'Z': (7, [[(0, 0), (7, 0), (0, 10), (7, 10)]]),
    '0': (6.8, [[(3.4, 0), (5.6, 1), (6.4, 3.4), (6.4, 6.6), (5.6, 9), (3.4, 10), (1.2, 9), (0.4, 6.6), (0.4, 3.4), (1.2, 1), (3.4, 0)]]),
    '1': (6.6, [[(1.6, 2), (4.2, 0.2), (4.2, 10)], [(2.2, 10), (6.2, 10)]]),
    '2': (6.8, [[(0.6, 2), (2, 0.4), (4.6, 0), (6.2, 1.6), (6, 3.4), (0.4, 10), (6.6, 10)]]),
    '3': (6.8, [[(0.6, 1.8), (2.6, 0), (5, 0.4), (6.2, 2.2), (5, 4.4), (2.8, 5.2)], [(2.8, 5.2), (5.2, 5.6), (6.4, 7.4), (5.4, 9.4), (2.8, 10), (0.6, 8.6)]]),
    '4': (7, [[(4.6, 10), (4.6, 0), (0.4, 7.2), (7, 7.2)]]),
    '5': (6.6, [[(6.4, 0), (1, 0), (0.8, 4.2), (3, 3.6), (5.4, 4.4), (6.2, 6.6), (5, 9.2), (2.4, 10), (0.4, 8.4)]]),
    '6': (6.6, [[(5.6, 1.2), (3.4, 0.2), (1.4, 2), (0.6, 5), (0.8, 8), (2.6, 9.8), (4.8, 9.6), (6.2, 7.8), (5.8, 5.6), (3.8, 4.6), (1.8, 5.2), (0.8, 7)]]),
    '7': (6.8, [[(0.4, 0), (6.8, 0), (3.4, 10)]]),
    '8': (6.8, [[(3.4, 0), (5.2, 0.8), (5.2, 2.8), (3.4, 4.4), (1.6, 2.8), (1.6, 0.8), (3.4, 0)],
                 [(3.4, 4.4), (5.8, 5.6), (5.8, 8.4), (3.4, 10), (1, 8.4), (1, 5.6), (3.4, 4.4)]]),
    '9': (6.6, [[(1.2, 8.6), (3.4, 9.8), (5.4, 8), (6.2, 5), (6, 2), (4.4, 0.2), (2.2, 0.4), (0.8, 2.2), (1.2, 4.4), (3.2, 5.4), (5.2, 4.8), (6.2, 3)]]),
    '.': (2.2, [[(1.1, 9.5), (1.12, 9.5)]]),
    ',': (2.2, [[(1.7, 9.2), (1.2, 11.2)]]),
    ':': (2.2, [[(1.1, 3.4), (1.12, 3.4)], [(1.1, 9.5), (1.12, 9.5)]]),
    ';': (2.2, [[(1.1, 3.4), (1.12, 3.4)], [(1.7, 9.2), (1.2, 11.2)]]),
    "'": (2.2, [[(1.4, 0.4), (1, 2.4)]]),
    '-': (5, [[(0.5, 5), (4.5, 5)]]),
    '\u2013': (6.5, [[(0.4, 5), (6, 5)]]),
    '\u2014': (9.5, [[(0.4, 5), (9.1, 5)]]),
    '/': (5.4, [[(0.8, 10), (5, 0)]]),
    '(': (5, [[(4.6, 0.6), (2.6, 2.4), (1.8, 5), (2.6, 7.6), (4.6, 9.4)]]),
    ')': (5, [[(0.4, 0.6), (2.4, 2.4), (3.2, 5), (2.4, 7.6), (0.4, 9.4)]]),
    '%': (7.4, [[(0.6, 10), (6.8, 0)],
                 [(3.1, 1.9), (2.7, 2.9), (1.7, 3.3), (0.7, 2.9), (0.3, 1.9), (0.7, 0.9), (1.7, 0.5), (2.7, 0.9), (3.1, 1.9)],
                 [(7.1, 8.1), (6.7, 9.1), (5.7, 9.5), (4.7, 9.1), (4.3, 8.1), (4.7, 7.1), (5.7, 6.7), (6.7, 7.1), (7.1, 8.1)]]),
    '+': (6.8, [[(3.4, 2.4), (3.4, 7.6)], [(0.9, 5), (5.9, 5)]]),
    '!': (2.2, [[(1.1, 0), (1.1, 6.8)], [(1.1, 9.5), (1.12, 9.5)]]),
    '?': (6.4, [[(0.6, 2), (2, 0.2), (4.8, 0), (6, 1.8), (5, 4), (3.2, 5.4), (3.2, 7)], [(3.2, 9.5), (3.22, 9.5)]]),
    '$': (7.2, [[(3.6, -0.8), (3.6, 10.8)], [(7, 1.8), (5, 0.2), (2.6, 0), (0.8, 1.6), (1, 3.4), (3, 4.6), (5.4, 5.6), (6.8, 7), (6.2, 9), (4, 10), (1.4, 9.6), (0.2, 8.2)]]),
    '\u00b0': (4.6, [[(3.9, 2), (3.4, 3.1), (2.3, 3.6), (1.2, 3.1), (0.7, 2), (1.2, 0.9), (2.3, 0.4), (3.4, 0.9), (3.9, 2)]]),
    '\u00b7': (2.2, [[(1.1, 5), (1.12, 5)]]),
    '&': (7.6, [[(5.6, 0.6), (3.4, 0.2), (1.6, 1.8), (2.2, 3.6), (5.8, 8.6), (6.8, 9.8)],
                 [(2.2, 3.6), (0.6, 5.6), (0.8, 8.2), (2.8, 9.8), (5, 9.4)]]),
    '"': (4, [[(1, 0.4), (0.6, 2.4)], [(3.2, 0.4), (2.8, 2.4)]]),
    ' ': (4.4, []),
}
MAPC = {'\u2212': '-', '\u2019': "'", '\u2018': "'", '\u201c': '"', '\u201d': '"'}


def _glyph(ch):
    if ch in MAPC:
        ch = MAPC[ch]
    if 'a' <= ch <= 'z':
        return GL[ch.upper()], 0.74
    return GL.get(ch, GL[' ']), 1.0


def twidth(s, size, weight=1.0, sp=1.0):
    sc = size / 10.0
    tot = 0.0
    for ch in s:
        g, f = _glyph(ch)
        tot += (g[0] + 1.7) * f
    return tot * sc * sp


def text(x, y, s, size, col, weight=1.0, align='l', sp=1.0, a=1.0):
    """Draw stroke text; y is the baseline. Returns the drawn width."""
    w = twidth(s, size, weight, sp)
    if align == 'c':
        x -= w / 2
    elif align == 'r':
        x -= w
    sc = size / 10.0
    sw = max(0.65, size * 0.115 * weight)
    cx = x
    for ch in s:
        g, f = _glyph(ch)
        adv = (g[0] + 1.7) * f * sc * sp
        if g[1]:
            for stroke in g[1]:
                pts = [(cx + px * f * sc, y - (10 - py) * f * sc) for px, py in stroke]
                pline(pts, sw, col, a)
        cx += adv
    return w


def wrap(s, size, maxw, weight=1.0, sp=1.0):
    lines, cur = [], ''
    for wd in s.split():
        t = (cur + ' ' + wd).strip()
        if twidth(t, size, weight, sp) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- serif masthead
def _ibeam(x, w=13):
    return [(x, 7), (x + 3, 0), (x + w - 1, 0), (x + w, 7),
            (x + w, 57), (x + w - 1, 64), (x + 3, 64), (x, 57)]


def _ell(cx, cy, rx, ry, n=26):
    return [(cx + rx * math.cos(2 * math.pi * i / n),
             cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


SERIF = {
    'T': (46, [[(0, 0), (46, 0), (46, 11), (28, 11), (28, 55), (34, 55),
                (34, 64), (12, 64), (12, 55), (18, 55), (18, 11), (0, 11)]]),
    'H': (46, [_ibeam(0), _ibeam(33), [(13, 27), (33, 27), (33, 37), (13, 37)]]),
    'E': (44, [_ibeam(0), [(13, 0), (44, 0), (44, 11), (13, 11)],
               [(13, 27), (38, 27), (38, 37), (13, 37)],
               [(13, 53), (44, 53), (44, 64), (13, 64)]]),
    'D': (46, [[(0, 0), (24, 0), (36, 4), (44, 16), (44, 48), (36, 60), (24, 64), (0, 64)],
               [(13, 11), (23, 11), (30, 16), (33, 24), (33, 40), (30, 48), (23, 53), (13, 53)]]),
    'A': (46, [[(0, 64), (19, 0), (27, 0), (46, 64), (35, 64), (23, 22), (11, 64)],
               [(13.5, 40), (32.5, 40), (32.5, 48), (13.5, 48)]]),
    'I': (28, [[(0, 0), (28, 0), (28, 10), (0, 10)],
               [(9, 10), (19, 10), (19, 54), (9, 54)],
               [(0, 54), (28, 54), (28, 64), (0, 64)]]),
    'L': (42, [_ibeam(0), [(13, 53), (42, 53), (42, 64), (13, 64)]]),
    'Y': (45, [[(0, 0), (11, 0), (23, 25), (34, 0), (45, 0), (28, 36),
                (28, 64), (17, 64), (17, 36)]]),
    'W': (46, [[(0, 0), (10, 0), (16, 45), (23, 13), (30, 45), (36, 0),
                (46, 0), (33, 64), (24, 64), (23, 34), (22, 64), (13, 64)]]),
    'O': (46, [_ell(23, 32, 22, 31), _ell(23, 32, 12.5, 20.5)]),
    'R': (44, [_ibeam(0),
               [(13, 0), (29, 0), (39, 4), (43, 15), (39, 26), (29, 30), (13, 30)],
               [(21, 8), (28, 8), (33, 11), (33, 19), (28, 22), (21, 22)],
               [(22, 30), (33, 30), (46, 64), (34, 64), (23, 38)]]),
    ' ': (22, []),
}


def masthead(cx, ytop, s, height, col):
    sc = height / 64.0
    track = 6.0
    tot = sum(SERIF[c][0] for c in s) + track * (len(s) - 1)
    x = cx - tot * sc / 2
    for c in s:
        w, polys = SERIF[c]
        for p in polys:
            poly([(x + px * sc, ytop + py * sc) for px, py in p], col)
        x += (w + track) * sc
    return tot * sc


# ---------------------------------------------------------------- scenes
def scene_kyiv(x, y, w, h):
    reset_seed(4101)
    set_clip(x, y, w, h)
    art(x, y, w, h - 16)
    grad(x, y, w, h * 0.78, (38, 36, 84), (216, 116, 62), dith=16)
    for _ in range(90):  # stars
        sx, sy = x + rnd() * w, y + rnd() * h * 0.4
        put(int(sx * SS), int(sy * SS), (235, 235, 250), 0.8)
    for i in range(5):  # dusk cloud bands
        cy = y + h * (0.10 + 0.075 * i)
        ellipse(x + w * (0.16 + 0.17 * i), cy, w * rrange(0.16, 0.26), h * 0.028,
                (30, 26, 62), 0.35)
    ellipse(x + w * 0.68, y + h * 0.74, w * 0.30, h * 0.30, (255, 176, 92), 0.35)
    ellipse(x + w * 0.68, y + h * 0.74, w * 0.17, h * 0.17, (255, 196, 110), 0.5)
    ellipse(x + w * 0.68, y + h * 0.74, w * 0.085, h * 0.085, (255, 222, 150))
    base = y + h * 0.78
    for layer, col, hh, seed in ((0, (74, 62, 110), 0.30, 11), (1, (48, 40, 84), 0.42, 23), (2, (22, 18, 34), 0.55, 37)):
        reset_seed(seed)
        bx = x - 6
        while bx < x + w:
            bw = rrange(16, 42)
            bh = h * hh * rrange(0.45, 1.0)
            rect(bx, base - bh, bw, bh, col)
            if layer >= 1:  # lit windows, drawn as small blocks so they survive downscale
                for _ in range(int(bw * bh / 150)):
                    wx = bx + 2 + rnd() * (bw - 5)
                    wy = base - bh + 3 + rnd() * (bh - 7)
                    rect(wx, wy, 1.25, 1.7, (255, 205, 110), 0.95)
            if layer == 2 and rnd() < 0.3:  # antenna + beacon
                ax = bx + bw / 2
                line(ax, base - bh, ax, base - bh - 9, 1.1, col)
                ellipse(ax, base - bh - 10.5, 1.5, 1.5, (255, 90, 80))
            bx += bw + rrange(1, 5)
    # gold domes, centre-left
    for dx, ds in ((0.30, 1.0), (0.375, 0.66)):
        cx = x + w * dx
        ellipse(cx, base - h * 0.40 * ds, 15 * ds, 17 * ds, (212, 160, 44))
        ellipse(cx - 4 * ds, base - h * 0.40 * ds - 3 * ds, 5 * ds, 9 * ds, (240, 198, 92))
        line(cx, base - h * 0.40 * ds - 16 * ds, cx, base - h * 0.40 * ds - 30 * ds, 2.2, (212, 160, 44))
        line(cx - 3.4 * ds, base - h * 0.40 * ds - 26 * ds, cx + 3.4 * ds, base - h * 0.40 * ds - 26 * ds, 1.8, (212, 160, 44))
        rect(cx - 12 * ds, base - h * 0.40 * ds + 8 * ds, 24 * ds, h * 0.40 * ds, (22, 18, 34))
    # smoke plume from a burning block, right side: many dark puffs
    reset_seed(77)
    for i in range(44):
        t = i / 44
        cx = x + w * 0.80 + t * w * 0.09 + math.sin(t * 5) * 4 + rrange(-2, 2)
        cy = base - h * 0.24 - t * h * 0.55
        r = 6 + t * 17
        ellipse(cx, cy, r, r * 0.70, (104, 98, 108), 0.40)
    # fire: stacked flame tongues, not a flat disc
    fx = x + w * 0.80
    ellipse(fx, base - h * 0.115, 15, 6.5, (255, 110, 26), 0.55)
    for k, (dx, fh, fw) in enumerate(((-7, 0.10, 4.6), (0, 0.145, 5.6), (7, 0.09, 4.2))):
        ellipse(fx + dx, base - h * (0.115 + fh * 0.4), fw, h * fh * 0.55,
                (255, 140 + 30 * k, 40), 0.85)
    ellipse(fx, base - h * 0.13, 4.6, 3.2, (255, 230, 150))
    # river band with reflection streaks
    grad(x, base, w, h * 0.22, (44, 52, 96), (22, 26, 52), dith=14)
    reset_seed(99)
    for _ in range(46):
        sx = x + rnd() * w
        sy = base + 3 + rnd() * (h * 0.22 - 7)
        ln = rrange(5, 20)
        line(sx, sy, sx + ln, sy, 1.1, (214, 150, 84), 0.5)
    # caption strip inside the scene
    rect(x, y + h - 15, w, 15, (16, 13, 24), 0.82)
    text(x + 7, y + h - 4.5, "KYIV AT DUSK - SMOKE OVER THE CAPITAL AFTER A NIGHT OF STRIKES",
         8.5, (245, 240, 228), weight=1.2)
    no_clip()
    frame(x, y, w, h, INK, 1.4)


def scene_hormuz(x, y, w, h):
    reset_seed(4202)
    set_clip(x, y, w, h)
    art(x, y, w, h)
    grad(x, y, w, h, (52, 110, 140), (24, 62, 96), dith=15)
    land = (206, 178, 128)
    land2 = (188, 158, 106)
    poly([(x, y), (x + w * 0.52, y), (x + w * 0.46, y + h * 0.20),
          (x + w * 0.30, y + h * 0.26), (x + w * 0.10, y + h * 0.18), (x, y + h * 0.30)], land)
    poly([(x, y + h), (x, y + h * 0.74), (x + w * 0.16, y + h * 0.80),
          (x + w * 0.30, y + h), ], land2)
    poly([(x + w, y + h * 0.42), (x + w * 0.86, y + h * 0.52), (x + w * 0.92, y + h),
          (x + w, y + h)], land)
    text(x + 8, y + 12, "IRAN", 8, (120, 96, 52), weight=1.5)
    text(x + 8, y + h - 6, "ARABIA", 8, (110, 88, 44), weight=1.5)
    text(x + w - 8, y + h - 6, "OMAN", 8, (110, 88, 44), weight=1.5, align='r')
    # dashed tanker route
    px, py = x + w * 0.06, y + h * 0.52
    for i in range(16):
        t0, t1 = i / 16, (i + 0.55) / 16
        line(x + w * (0.06 + 0.86 * t0), y + h * (0.52 - 0.10 * math.sin(t0 * 3.4)),
             x + w * (0.06 + 0.86 * t1), y + h * (0.52 - 0.10 * math.sin(t1 * 3.4)),
             1.3, (250, 246, 230), 0.85)
    # tanker
    tx, ty = x + w * 0.56, y + h * 0.44
    poly([(tx, ty), (tx + 52, ty), (tx + 46, ty + 8), (tx + 6, ty + 8)], (30, 30, 36))
    rect(tx + 6, ty - 6, 30, 6, (196, 60, 44))
    rect(tx + 40, ty - 9, 8, 9, (238, 236, 228))
    rect(tx + 42, ty - 13, 4, 4, (178, 40, 34))
    # sea mine with spikes
    mx, my = x + w * 0.78, y + h * 0.66
    for k in range(8):
        t = 2 * math.pi * k / 8
        line(mx, my, mx + 10 * math.cos(t), my + 10 * math.sin(t), 1.6, (18, 18, 22))
    ellipse(mx, my, 6.5, 6.5, (18, 18, 22))
    ellipse(mx - 2, my - 2, 2, 2, (120, 120, 130))
    # sunk drone marker
    dx, dy = x + w * 0.30, y + h * 0.62
    pline([(dx - 6, dy - 4), (dx + 6, dy + 4)], 2, (255, 120, 90))
    pline([(dx - 6, dy + 4), (dx + 6, dy - 4)], 2, (255, 120, 90))
    text(dx + 9, dy + 3, "DRONE DOWN", 7.5, (255, 214, 190), weight=1.3)
    no_clip()
    frame(x, y, w, h, INK, 1.2)


def scene_markets(x, y, w, h):
    reset_seed(4303)
    set_clip(x, y, w, h)
    art(x, y, w, h)
    grad(x, y, w, h, (17, 21, 39), (30, 38, 60), dith=13)
    for gx in range(1, 6):
        line(x + w * gx / 6, y + 4, x + w * gx / 6, y + h - 4, 0.7, (70, 82, 110), 0.7)
    for gy in range(1, 4):
        line(x + 4, y + h * gy / 4, x + w - 4, y + h * gy / 4, 0.7, (70, 82, 110), 0.7)
    def plunge(x0, y0, x1, y1, col, seed):
        reset_seed(seed)
        pts = []
        for i in range(13):
            t = i / 12
            pts.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + rrange(-3.5, 3.5)))
        pline(pts, 2.2, col)
        ex, ey = pts[-1]
        poly([(ex, ey), (ex - 8, ey - 4.5), (ex - 3, ey + 5)], col)
    plunge(x + 10, y + h * 0.16, x + w - 14, y + h * 0.86, (255, 84, 74), 5)
    plunge(x + 10, y + h * 0.30, x + w - 30, y + h * 0.68, (255, 170, 52), 9)
    text(x + 9, y + 13, "KOSPI -5.01%", 9, (255, 120, 108), weight=1.5)
    text(x + 9, y + 25, "BTC -12%", 9, (255, 190, 92), weight=1.5)
    text(x + w - 9, y + h - 6, "GOLD -2.4%", 8.5, (240, 226, 170), weight=1.4, align='r')
    no_clip()
    frame(x, y, w, h, INK, 1.2)


def scene_italy(x, y, w, h):
    reset_seed(4404)
    set_clip(x, y, w, h)
    art(x, y, w, h)
    grad(x, y, w, h * 0.7, (168, 196, 220), (226, 232, 236), dith=13)
    rect(x, y + h * 0.7, w, h * 0.3, (120, 116, 108))          # platform
    line(x, y + h * 0.7, x + w, y + h * 0.7, 1.6, (70, 66, 60))
    # halted train, front three-quarter
    tx, ty, tw, th = x + w * 0.10, y + h * 0.16, w * 0.42, h * 0.56
    poly([(tx, ty + 8), (tx + 6, ty), (tx + tw - 6, ty), (tx + tw, ty + 8),
          (tx + tw, ty + th), (tx, ty + th)], (196, 200, 206))
    poly([(tx + 7, ty + 9), (tx + tw - 7, ty + 9), (tx + tw - 10, ty + th * 0.44),
          (tx + 10, ty + th * 0.44)], (52, 74, 96))
    rect(tx, ty + th * 0.52, tw, th * 0.16, (178, 36, 36))
    ellipse(tx + tw * 0.24, ty + th * 0.84, 5, 3.6, (255, 236, 170))
    ellipse(tx + tw * 0.76, ty + th * 0.84, 5, 3.6, (255, 236, 170))
    rect(tx + tw * 0.40, ty + th * 0.80, tw * 0.20, th * 0.10, (40, 42, 48))
    # departure board
    bx, by, bw, bh = x + w * 0.58, y + h * 0.12, w * 0.30, h * 0.46
    rect(bx, by, bw, bh, (26, 28, 34))
    text(bx + bw / 2, by + 15, "SCIOPERO", 10.5, (255, 176, 66), weight=1.6, align='c')
    text(bx + bw / 2, by + 28, "ALL TRAINS", 7.5, (240, 240, 240), weight=1.2, align='c')
    text(bx + bw / 2, by + 39, "CANCELLED", 7.5, (255, 110, 96), weight=1.3, align='c')
    line(bx + bw / 2, by + bh, bx + bw / 2, y + h * 0.86, 2.4, (60, 58, 54))
    # plane with ban sign, top right
    px, py = x + w * 0.945, y + h * 0.15
    poly([(px - 16, py), (px + 14, py - 3), (px + 18, py + 1), (px + 14, py + 3),
          (px - 12, py + 2)], (90, 98, 110))
    poly([(px + 10, py - 3), (px + 16, py - 10), (px + 19, py - 10), (px + 17, py - 2)], (90, 98, 110))
    pline([(px, py - 11), (px + 9, py - 11), (px + 13, py), (px + 9, py + 11), (px, py + 11),
           (px - 9, py), (px, py - 11)], 1.6, RED)
    line(px - 7, py + 8, px + 16, py - 14, 1.8, RED)
    no_clip()
    frame(x, y, w, h, INK, 1.2)


def scene_poland(x, y, w, h):
    reset_seed(4505)
    set_clip(x, y, w, h)
    art(x, y, w, h)
    grad(x, y, w, h * 0.76, (16, 20, 48), (52, 60, 104), dith=14)
    for _ in range(40):
        put(int((x + rnd() * w) * SS), int((y + rnd() * h * 0.5) * SS), (230, 230, 245), 0.8)
    rect(x, y + h * 0.76, w, h * 0.24, (34, 52, 30))
    # missile streaking down
    mx, my = x + w * 0.66, y + h * 0.14
    poly([(mx, my), (mx + 26, my - 9), (mx + 30, my - 4), (mx + 6, my + 7)], (226, 228, 234))
    for i in range(9):
        t = i / 9
        ellipse(mx + 30 + t * 44, my - 4 + t * 15, 5 - t * 2.6, 3.4 - t * 1.6,
                (255, 150 + int(t * 60), 60), 0.75 - t * 0.5)
    ex, ey = x + w * 0.86, y + h * 0.74
    star = []
    for i in range(16):
        t = 2 * math.pi * i / 16
        r = 13 if i % 2 == 0 else 5
        star.append((ex + r * math.cos(t), ey + r * math.sin(t) * 0.8))
    poly(star, (255, 176, 60))
    ellipse(ex, ey, 5, 4, (255, 240, 190))
    # Polish flag on a pole
    fx, fy = x + w * 0.10, y + h * 0.30
    line(fx, fy, fx, fy + h * 0.46, 2, (200, 200, 205))
    rect(fx + 1, fy, 25, 7.5, (240, 240, 240))
    rect(fx + 1, fy + 7.5, 25, 7.5, (196, 30, 44))
    no_clip()
    frame(x, y, w, h, INK, 1.2)


def scene_sydney(x, y, w, h):
    reset_seed(4606)
    set_clip(x, y, w, h)
    art(x, y, w, h)
    grad(x, y, w, h * 0.72, (120, 178, 224), (214, 234, 244), dith=13)
    sx, sy = x + w * 0.80, y + h * 0.30
    for k in range(12):
        t = 2 * math.pi * k / 12
        line(sx + 15 * math.cos(t), sy + 15 * math.sin(t),
             sx + 21 * math.cos(t), sy + 21 * math.sin(t), 2.2, (255, 176, 40))
    ellipse(sx, sy, 13, 13, (255, 196, 52))
    ellipse(sx, sy, 9, 9, (255, 222, 110))
    for i in range(3):  # heat shimmer
        pts = [(x + w * (0.08 + 0.16 * j / 8) + 3 * math.sin(j * 1.4 + i * 2),
                y + h * (0.16 + 0.13 * i)) for j in range(9)]
        pline(pts, 1.6, (255, 130, 60), 0.75)
    # opera house shells
    ox, oy = x + w * 0.10, y + h * 0.70
    for k, (sw_, sh_) in enumerate(((30, 24), (22, 17), (14, 11))):
        poly([(ox + k * 17, oy), (ox + k * 17 + sw_ * 0.4, oy - sh_),
              (ox + k * 17 + sw_, oy)], (244, 246, 248))
    rect(ox - 4, oy, 74, 4, (210, 214, 218))
    # sea and sand
    grad(x, y + h * 0.72, w, h * 0.13, (64, 140, 178), (44, 110, 150), dith=13)
    rect(x, y + h * 0.85, w, h * 0.15, (236, 208, 150))
    ux, uy = x + w * 0.60, y + h * 0.86  # beach umbrella
    poly([(ux - 13, uy), (ux, uy - 10), (ux + 13, uy)], (214, 60, 60))
    line(ux, uy - 9, ux + 2, uy + 7, 1.6, (90, 70, 50))
    # thermometer
    tx = x + w * 0.93
    line(tx, y + h * 0.16, tx, y + h * 0.62, 3.4, (240, 240, 240))
    line(tx, y + h * 0.30, tx, y + h * 0.62, 3.4, (216, 44, 36))
    ellipse(tx, y + h * 0.68, 6, 6, (216, 44, 36))
    text(tx - 4, y + h * 0.14, "42\u00b0", 11, (178, 30, 24), weight=1.7, align='r')
    no_clip()
    frame(x, y, w, h, INK, 1.2)


def scene_gavel(x, y, w, h):
    reset_seed(4707)
    set_clip(x, y, w, h)
    art(x, y, w, h)
    grad(x, y, w, h, (122, 84, 48), (84, 56, 30), dith=14)
    for i in range(3):  # courthouse columns behind
        cx = x + w * (0.16 + 0.20 * i)
        rect(cx, y + h * 0.10, w * 0.075, h * 0.62, (226, 216, 196), 0.5)
    poly([(x + w * 0.06, y + h * 0.10), (x + w * 0.62, y + h * 0.10),
          (x + w * 0.34, y + h * 0.015)], (226, 216, 196), 0.5)
    # gavel, diagonal
    gx, gy = x + w * 0.60, y + h * 0.30
    line(gx, gy, gx + w * 0.30, gy + h * 0.52, 4.6, (66, 40, 20))
    hx, hy = gx - 2, gy - 2
    poly([(hx - 13, hy - 8), (hx + 13, hy - 13), (hx + 16, hy - 2), (hx - 10, hy + 4)], (96, 60, 30))
    poly([(hx - 13, hy - 8), (hx + 13, hy - 13), (hx + 14, hy - 8), (hx - 11, hy - 3)], (140, 98, 54))
    ellipse(x + w * 0.66, y + h * 0.86, w * 0.17, h * 0.075, (70, 44, 22))
    ellipse(x + w * 0.66, y + h * 0.83, w * 0.15, h * 0.05, (110, 74, 40))
    text(x + 6, y + h - 5, "HK COURT", 7.5, (250, 240, 220), weight=1.3)
    no_clip()
    frame(x, y, w, h, INK, 1.2)


def scene_racecar(x, y, w, h):
    reset_seed(4808)
    set_clip(x, y, w, h)
    art(x, y, w, h)
    grad(x, y, w, h * 0.62, (150, 190, 222), (220, 232, 238), dith=13)
    for i in range(4):  # grandstand
        rect(x + w * (0.06 + 0.05 * i), y + h * 0.30 - i * 3, w * 0.30, 3, (150, 156, 164))
    rect(x, y + h * 0.62, w, h * 0.38, (88, 88, 94))           # track
    for i in range(7):  # kerb
        rect(x + i * w / 7, y + h * 0.62, w / 14, 4, (206, 44, 44) if i % 2 == 0 else (240, 240, 240))
    cy = y + h * 0.60
    line(x + w * 0.06, cy - 16, x + w * 0.20, cy - 16, 1.6, (200, 200, 205), 0.8)
    line(x + w * 0.02, cy - 8, x + w * 0.16, cy - 8, 1.6, (200, 200, 205), 0.8)
    body = [(x + w * 0.16, cy), (x + w * 0.24, cy - 9), (x + w * 0.46, cy - 12),
            (x + w * 0.58, cy - 20), (x + w * 0.70, cy - 19), (x + w * 0.78, cy - 10),
            (x + w * 0.92, cy - 6), (x + w * 0.94, cy), (x + w * 0.86, cy + 2),
            (x + w * 0.24, cy + 2)]
    poly(body, (206, 32, 38))
    poly([(x + w * 0.55, cy - 19), (x + w * 0.64, cy - 24), (x + w * 0.71, cy - 19)], (30, 30, 36))  # halo/airbox
    poly([(x + w * 0.13, cy - 14), (x + w * 0.20, cy - 14), (x + w * 0.20, cy + 1),
          (x + w * 0.15, cy + 1)], (24, 24, 30))                # rear wing
    rect(x + w * 0.13, cy - 15, w * 0.075, 2.6, (24, 24, 30))
    rect(x + w * 0.90, cy - 7, w * 0.07, 2.6, (24, 24, 30))    # front wing
    for wx in (0.27, 0.82):
        ellipse(x + w * wx, cy + 1, 10.5, 10.5, (16, 16, 18))
        ellipse(x + w * wx, cy + 1, 4.6, 4.6, (168, 172, 180))
    text(x + w - 8, y + 13, "ABU DHABI GP", 8.5, (40, 60, 84), weight=1.5, align='r')
    no_clip()
    frame(x, y, w, h, INK, 1.2)


def scene_ebike(x, y, w, h):
    reset_seed(4909)
    set_clip(x, y, w, h)
    art(x, y, w, h)
    grad(x, y, w, h * 0.78, (176, 206, 228), (228, 236, 238), dith=13)
    reset_seed(4910)
    bx = x + 2  # mini skyline
    while bx < x + w - 4:
        bw = rrange(9, 20)
        bh = h * rrange(0.18, 0.42)
        rect(bx, y + h * 0.78 - bh, bw, bh, (140, 156, 172))
        bx += bw + 2
    rect(x, y + h * 0.78, w, h * 0.22, (96, 96, 102))
    line(x, y + h * 0.885, x + w, y + h * 0.885, 1.4, (240, 220, 120))
    gy = y + h * 0.80
    w1, w2 = x + w * 0.30, x + w * 0.66
    for wx in (w1, w2):
        pline([(wx + 8.5 * math.cos(2 * math.pi * i / 18), gy - 8.5 + 8.5 * math.sin(2 * math.pi * i / 18)) for i in range(19)], 1.7, (22, 22, 26))
    line(w1, gy - 8.5, x + w * 0.44, gy - 26, 2, (22, 22, 26))
    line(x + w * 0.44, gy - 26, w2, gy - 8.5, 2, (22, 22, 26))
    line(x + w * 0.44, gy - 26, x + w * 0.60, gy - 27, 2, (22, 22, 26))
    line(w2, gy - 8.5, x + w * 0.615, gy - 30, 2, (22, 22, 26))
    line(x + w * 0.40, gy - 30, x + w * 0.47, gy - 30, 2.2, (22, 22, 26))  # saddle
    poly([(x + w * 0.47, gy - 21), (x + w * 0.545, gy - 21), (x + w * 0.51, gy - 13),
          (x + w * 0.50, gy - 21 + 8)], (255, 196, 40))  # battery bolt block
    poly([(x + w * 0.515, gy - 20.5), (x + w * 0.475, gy - 14), (x + w * 0.505, gy - 14),
          (x + w * 0.49, gy - 10.5), (x + w * 0.545, gy - 16.5), (x + w * 0.515, gy - 16.5)], (120, 84, 10))
    # rider
    hx, hy = x + w * 0.52, gy - 47
    ellipse(hx, hy, 4.6, 4.6, (30, 30, 34))
    line(hx, hy + 4, x + w * 0.47, gy - 29, 2.6, (30, 30, 34))
    line(x + w * 0.47, gy - 29, x + w * 0.44, gy - 27, 2.4, (30, 30, 34))
    line(x + w * 0.47, gy - 29, x + w * 0.56, gy - 15, 2.4, (30, 30, 34))
    line(hx + 1, hy + 5, x + w * 0.615, gy - 29, 2.2, (30, 30, 34))
    # 25 mph sign
    sx, sy = x + w * 0.86, y + h * 0.30
    ellipse(sx, sy, 13, 13, (244, 244, 244))
    pline([(sx + 13 * math.cos(2 * math.pi * i / 24), sy + 13 * math.sin(2 * math.pi * i / 24)) for i in range(25)], 2.2, RED)
    text(sx, sy + 3.5, "25", 10, INK, weight=1.7, align='c')
    no_clip()
    frame(x, y, w, h, INK, 1.2)


def scene_wallst(x, y, w, h):
    reset_seed(5010)
    set_clip(x, y, w, h)
    art(x, y, w, h)
    grad(x, y, w, h, (14, 18, 44), (34, 44, 84), dith=14)
    for _ in range(46):
        put(int((x + rnd() * w) * SS), int((y + rnd() * h * 0.55) * SS), (235, 235, 250), 0.85)
    ellipse(x + w * 0.84, y + h * 0.20, 9, 9, (238, 238, 220))   # moon
    ellipse(x + w * 0.875, y + h * 0.175, 7.6, 7.6, (24, 30, 62))
    bx, by, bw = x + w * 0.07, y + h * 0.30, w * 0.52              # exchange facade
    poly([(bx, by), (bx + bw, by), (bx + bw / 2, by - h * 0.13)], (196, 200, 208))
    rect(bx, by, bw, 4, (196, 200, 208))
    for i in range(4):
        cx = bx + bw * (0.10 + 0.24 * i)
        rect(cx, by + 6, bw * 0.11, h * 0.40, (206, 210, 218))
    rect(bx - 3, by + 6 + h * 0.40, bw + 6, 4, (196, 200, 208))
    rect(bx - 5, by + 12 + h * 0.40, bw + 10, 3, (150, 154, 164))
    # clock tower right
    cx, cy = x + w * 0.80, y + h * 0.52
    rect(cx - 15, cy - h * 0.30, 30, h * 0.30 + 8, (52, 58, 84))
    ellipse(cx, cy - h * 0.16, 11.5, 11.5, (240, 240, 230))
    line(cx, cy - h * 0.16, cx, cy - h * 0.16 - 7.5, 1.7, (30, 30, 40))
    line(cx, cy - h * 0.16, cx + 5.5, cy - h * 0.16 + 2.5, 1.7, (30, 30, 40))
    text(cx, cy + 14, "24H", 10.5, (255, 205, 96), weight=1.7, align='c')
    no_clip()
    frame(x, y, w, h, INK, 1.2)


def scene_g20(x, y, w, h):
    reset_seed(5111)
    set_clip(x, y, w, h)
    art(x, y, w, h)
    grad(x, y, w, h * 0.8, (148, 184, 220), (224, 234, 240), dith=13)
    rect(x, y + h * 0.8, w, h * 0.2, (104, 108, 104))
    flags = [
        ((200, 52, 52), (240, 240, 240), (52, 70, 150)),   # US-ish stripes + canton
        ((240, 240, 240), (52, 84, 168), (206, 44, 44)),   # Russia bands
        ((52, 84, 168), (52, 84, 168), (52, 84, 168)),      # EU blue
        ((206, 44, 44), (206, 44, 44), (206, 44, 44)),     # China red
    ]
    for i, bands in enumerate(flags):
        fx = x + w * (0.10 + 0.235 * i)
        fy = y + h * 0.14
        line(fx, fy, fx, y + h * 0.82, 2, (70, 66, 60))
        fw, fh = w * 0.185, h * 0.30
        for j, bc in enumerate(bands):
            rect(fx + 1.5, fy + fh * j / 3, fw, fh / 3 + 0.6, bc)
        if i == 0:
            rect(fx + 1.5, fy, fw * 0.44, fh * 0.52, (52, 70, 150))
            for d in range(6):
                put(int((fx + 5 + (d % 3) * 6) * SS), int((fy + 4 + (d // 3) * 6) * SS), (255, 255, 255))
        if i == 2:
            for d in range(8):
                t = 2 * math.pi * d / 8
                put(int((fx + fw / 2 + 5.5 * math.cos(t)) * SS), int((fy + fh / 2 + 5.5 * math.sin(t)) * SS), (255, 205, 60))
        if i == 3:
            ellipse(fx + 8, fy + 6, 2.6, 2.6, (255, 205, 60))
    for i in range(3):  # podium silhouettes
        px = x + w * (0.22 + 0.24 * i)
        rect(px, y + h * 0.80, w * 0.13, h * 0.13, (44, 44, 50))
    text(x + 7, y + 13, "FLORIDA SUMMIT", 8.5, (44, 66, 96), weight=1.5)
    no_clip()
    frame(x, y, w, h, INK, 1.2)


# ---------------------------------------------------------------- layout helpers
def chip(x, ytop, label):
    w = twidth(label, 7, 1.6) + 9
    rect(x, ytop, w, 11, CHIP[label])
    text(x + w / 2, ytop + 8.2, label, 7, WHITE, weight=1.6, align='c')
    return w


def section_head(x, ybase, s, w):
    rect(x, ybase - 9, 9, 9, RED)
    text(x + 14, ybase, s, 11.5, INK, weight=1.7, sp=1.06)
    line(x, ybase + 5, x + w, ybase + 5, 1.1, RULE)


def brief(x, y, w, head, body, label=None, hsize=9.5, bsize=8.0):
    """Headline + wrapped body; returns y after the brief."""
    hl = wrap(head, hsize, w - 4, weight=1.55)
    cy = y
    for i, ln in enumerate(hl):
        text(x, cy + hsize, ln, hsize, INK, weight=1.55)
        if i == 0 and label:
            hw = twidth(ln, hsize, 1.55)
            if hw + 8 + twidth(label, 7, 1.6) + 9 <= w:
                chip(x + hw + 8, cy + 1.5, label)
                label = None
        cy += hsize + 1.6
    if label:
        chip(x, cy + 0.5, label)
        cy += 13
    for ln in wrap(body, bsize, w - 2):
        text(x, cy + bsize, ln, bsize, (40, 36, 28))
        cy += bsize + 2.1
    return cy


def scene_brief(x, y, w, scene, sh, caption, head, body, label):
    scene(x, y, w, sh)
    cy = y + sh + 3
    text(x, cy + 8, caption, 8, SOFT, weight=1.25, sp=1.04)
    cy += 13
    return brief(x, cy, w, head, body, label)


def float_brief(x, y, w, scene, sw, sh, head, body, label):
    scene(x, y, sw, sh)
    tx = x + sw + 8
    tw = w - sw - 8
    hl = wrap(head, 9.5, tw - 2, weight=1.55)
    cy = y
    for ln in hl:
        text(tx, cy + 9.5, ln, 9.5, INK, weight=1.55)
        cy += 11.1
    if label:
        chip(tx, cy + 0.5, label)
        cy += 13
    for ln in wrap(body, 8.0, tw - 2):
        text(tx, cy + 8.0, ln, 8.0, (40, 36, 28))
        cy += 10.1
    return max(y + sh, cy) + 5


# ---------------------------------------------------------------- the page
def build():
    rect(0, 0, W, H, PAPER)
    MX = 22            # side margin
    CW_ = W - 2 * MX   # content width

    # masthead
    rect(MX, 6, CW_, 2.6, INK)
    rect(MX, 11.5, CW_, 1.1, INK)
    masthead(W / 2, 14, "THE DAILY WORLD", 60, INK)
    rect(MX, 79, CW_, 1.1, INK)
    rect(MX, 82.5, CW_, 2.6, INK)
    text(MX, 97, "FRIDAY 4 DECEMBER 2026", 10.5, INK, weight=1.6, sp=1.1)
    text(W / 2, 97, "THE DAY'S WORLD NEWS IN ONE IMAGE", 10.5, SOFT, weight=1.3, sp=1.1, align='c')
    text(W - MX, 97, "38 STORIES - SIX CONTINENTS", 10.5, INK, weight=1.6, sp=1.1, align='r')
    line(MX, 103, W - MX, 103, 0.9, RULE)

    # ---- hero + lead
    HX, HY, HW, HH = MX, 110, 462, 172
    scene_kyiv(HX, HY, HW, HH)
    LX = 498
    LW = W - MX - LX
    text(LX, 126, "THE LEAD - UKRAINE", 10, RED, weight=1.7, sp=1.25)
    text(LX, 174, "KYIV MOURNS", 47, INK, weight=2.3)
    sy = 196
    for ln in wrap("A second night of Russian strikes on the capital leaves 14 dead "
                   "in Kyiv; the UN counts 33 killed and 217 hurt across three "
                   "cities in three days.", 11.5, LW):
        text(LX, sy, ln, 11.5, (40, 36, 28))
        sy += 15
    facts = [("14", "KILLED IN KYIV", "2-3 DECEMBER"),
             ("33", "KILLED IN 3 DAYS", "UN COUNT"),
             ("217", "HURT", "UN HRMMU")]
    fw = (LW - 16) / 3
    for i, (num, l1, l2) in enumerate(facts):
        fx = LX + i * (fw + 8)
        rect(fx, 234, fw, 48, PAPER2)
        frame(fx, 234, fw, 48, RULE, 1)
        text(fx + fw / 2, 260, num, 23, RED if i == 0 else INK, weight=1.7, align='c')
        text(fx + fw / 2, 272, l1, 7.5, INK, weight=1.4, align='c')
        text(fx + fw / 2, 280, l2, 7, SOFT, weight=1.2, align='c')

    # ---- top stories
    TY = 292
    section_head(MX, TY + 12, "TOP STORIES", CW_)
    tops = [
        ("MORE STRIKES AT DUSK",
         "Ballistic missiles hit central Kyiv as the day ended: 2 killed, 8 hurt.", "CONFIRMED"),
        ("UN COUNTS THE COST",
         "33 killed, 217 hurt in Kyiv, Kharkiv and Zaporizhzhia in three days.", "CONFIRMED"),
        ("FRANCE: UN MEETING",
         "Paris calls an emergency Security Council session over the strikes.", "CONFIRMED"),
    ]
    colw = (CW_ - 28) / 3
    for i, (hd, bd, lb) in enumerate(tops):
        brief(MX + i * (colw + 14), TY + 20, colw, hd, bd, lb, hsize=11, bsize=8.5)

    # ---- panels: Hormuz + Markets
    PY = 380
    PH = 96
    pw1 = 468
    rect(MX, PY, pw1, PH, PAPER2)
    frame(MX, PY, pw1, PH, RULE, 1.1)
    text(MX + 10, PY + 15, "STRAIT OF HORMUZ - WAR AT THE CHOKEPOINT", 10.5, INK, weight=1.6)
    scene_hormuz(MX + 10, PY + 21, 170, 66)
    hx = MX + 190
    hy = brief(hx, PY + 23, pw1 - 200, "SECOND SEA DRONE DOWN",
               "US destroys another Iranian mine-laying drone this week.",
               "CONFIRMED", hsize=9, bsize=8)
    brief(hx, hy + 2, pw1 - 200, "TANKERS HIT MINES - IRGC",
          "Three tankers mined near the strait since Thursday night.",
          "CLAIM", hsize=9, bsize=8)
    pw2 = CW_ - pw1 - 16
    px = MX + pw1 + 16
    rect(px, PY, pw2, PH, PAPER2)
    frame(px, PY, pw2, PH, RULE, 1.1)
    text(px + 10, PY + 15, "MARKETS - ASIA LEADS A GLOBAL SELLOFF", 10.5, INK, weight=1.6)
    scene_markets(px + 10, PY + 21, 170, 66)
    mx2 = px + 190
    my = brief(mx2, PY + 23, pw2 - 200, "SEOUL LEADS THE PLUNGE",
               "KOSPI -5.01%, KOSDAQ -5.92%; BTC -12%.",
               "CONFIRMED", hsize=9, bsize=8)
    my = brief(mx2, my + 2, pw2 - 200, "INDIA HIKES 50BP",
               "Repo rate rises to 6.00%.", "CONFIRMED", hsize=9, bsize=8)
    brief(mx2, my + 2, pw2 - 200, "US JOBS FALL 6,000",
          "Payrolls shrink; jobless dips to 4.0%.", "CONFIRMED", hsize=9, bsize=8)

    # ---- UTC timeline
    LY = 484
    rect(MX, LY, CW_, 42, PAPER2)
    frame(MX, LY, CW_, 42, RULE, 1)
    text(MX + 9, LY + 18, "THE DAY", 8.5, INK, weight=1.7)
    text(MX + 9, LY + 30, "IN UTC", 8.5, INK, weight=1.7)
    ax0, ax1, ay = MX + 74, W - MX - 8, LY + 22
    line(ax0, ay, ax1, ay, 1.2, RULE)
    for hh in range(0, 25, 2):
        txp = ax0 + (ax1 - ax0) * hh / 24
        line(txp, ay - 2.5, txp, ay + 2.5, 1, RULE)
    events = [
        (1.0, "KYIV STRIKES", 1), (3.0, "SYDNEY 42\u00b0", -1), (5.0, "RBI +50BP", 1),
        (5.7, "HORMUZ DRONE", -1), (7.0, "KOSPI -5%", 1), (8.0, "ITALY STRIKE", -1),
        (11.0, "EU DUTIES", 1), (13.5, "US JOBS -6K", -1), (16.0, "MISSILES IN POLAND", 1),
        (19.0, "SAROV BLAST", -1), (22.0, "NYC E-BIKE BAN", 1), (23.5, "WALL ST 24H", -1),
    ]
    for hh, lab, side in events:
        txp = ax0 + (ax1 - ax0) * hh / 24
        ellipse(txp, ay, 3.1, 3.1, RED)
        if side > 0:
            line(txp, ay - 3, txp, ay - 7, 0.9, RULE)
            text(txp, ay - 10, lab, 7.5, INK, weight=1.35, align='c')
        else:
            line(txp, ay + 3, txp, ay + 7, 0.9, RULE)
            text(txp, ay + 15, lab, 7.5, INK, weight=1.35, align='c')
    text(ax0, LY + 9, "00", 7, SOFT, weight=1.2)
    text(ax1, LY + 9, "24", 7, SOFT, weight=1.2, align='r')

    # ---- regional columns
    CY = 534
    colw2 = (CW_ - 28) / 3
    xs = [MX, MX + colw2 + 14, MX + 2 * (colw2 + 14)]
    section_head(xs[0], CY + 12, "EUROPE & AFRICA", colw2)
    section_head(xs[1], CY + 12, "ASIA-PACIFIC", colw2)
    section_head(xs[2], CY + 12, "AMERICAS & MARKETS", colw2)
    TOP = CY + 24

    # EUROPE & AFRICA
    y = scene_brief(xs[0], TOP, colw2, scene_italy, 56,
                    "GENERAL STRIKE HALTS TRAINS AND PLANES",
                    "ITALY GRINDS TO A HALT",
                    "Strike halts planes, trains, motorways.", "CONFIRMED")
    y = brief(xs[0], y + 3, colw2, "LAGARDE TO LEAD THE WEF",
              "Outgoing ECB chief to chair the WEF.", "CONFIRMED")
    y = brief(xs[0], y + 3, colw2, "EU HITS CHINA WITH DUTIES",
              "Tariffs on Chinese tyres, thermal paper.", "CONFIRMED")
    y = brief(xs[0], y + 3, colw2, "'A NEW LOW', SAY UK AND FRANCE",
              "Moscow claims a leaked call; both deny it.", "CLAIM")
    y = brief(xs[0], y + 3, colw2, "PENSION SITES BACK UP",
              "Pension sites return after cyber-attack.", "CONFIRMED")
    y = float_brief(xs[0], y + 3, colw2, scene_poland, 70, 48,
                    "MISSILES FALL ON POLAND",
                    "Two cruise missiles, a jet drone fell.", "CONFIRMED")
    y = brief(xs[0], y + 3, colw2, "BLAST AT NUCLEAR CENTRE",
              "Five killed at the Sarov nuclear centre.", "REPORTED")
    y = brief(xs[0], y + 3, colw2, "WARRANT FOR EX-PRESIDENT",
              "Court seeks Rajoelina over laundering.", "CONFIRMED")
    y = brief(xs[0], y + 3, colw2, "MOZAMBIQUE DEBT TALKS",
              "Paris Club debt-relief talks advance.", "CONFIRMED")
    y = brief(xs[0], y + 3, colw2, "CELINE DION BACK IN BRITAIN",
              "First UK concerts in eight years.", "CONFIRMED")

    # ASIA-PACIFIC
    y = scene_brief(xs[1], TOP, colw2, scene_sydney, 52,
                    "FIRST HEATWAVE OF SUMMER; FIRE BANS IN NSW",
                    "SYDNEY SWELTERS AT 42\u00b0",
                    "Summer's first big heatwave peaks.", "CONFIRMED")
    y = brief(xs[1], y + 3, colw2, "KIM BACK FROM CHINA",
              "Ends his first state visit to Beijing.", "CONFIRMED")
    y = brief(xs[1], y + 3, colw2, "SPICEJET GROUNDED",
              "India orders the airline to ground flights.", "REPORTED")
    y = brief(xs[1], y + 3, colw2, "WOOLWORTHS HACKED",
              "14m customer records breached; cards safe.", "CONFIRMED")
    y = brief(xs[1], y + 3, colw2, "MONASH IVF DATA BREACH",
              "Patients' health data exposed in China.", "CONFIRMED")
    y = brief(xs[1], y + 3, colw2, "PAPUA RIOTS: 62 DEAD",
              "Police say 62 killed, most civilians.", "CONFIRMED")
    y = scene_brief(xs[1], y + 3, colw2, scene_racecar, 42,
                    "FIRST PRACTICE, ABU DHABI GRAND PRIX",
                    "VERSTAPPEN TOPS PRACTICE",
                    "Fastest in first practice at Abu Dhabi.", "CONFIRMED")
    y = float_brief(xs[1], y + 3, colw2, scene_gavel, 74, 46,
                    "ABBY CHOI VERDICT",
                    "Ex-husband and in-laws guilty of murder.", "CONFIRMED")
    y = brief(xs[1], y + 3, colw2, "STARLINK CLEARED IN INDIA",
              "Musk's firm says it met India's norms.", "REPORTED")

    # AMERICAS & MARKETS
    y = scene_brief(xs[2], TOP, colw2, scene_g20, 52,
                    "PUTIN TO SKIP THE FLORIDA SUMMIT",
                    "FLAGS OVER THE G20",
                    "Trump: Putin out, Lavrov goes instead.", "CONFIRMED")
    y = brief(xs[2], y + 3, colw2, "GONZALEZ RETURNS HOME",
              "Ends 27 months of exile in Spain.", "CONFIRMED")
    y = brief(xs[2], y + 3, colw2, "BOLTON JAILED 6 MONTHS",
              "Jailed over mishandled classified papers.", "CONFIRMED")
    y = brief(xs[2], y + 3, colw2, "TRUMP PARDONS BILLIE HOLIDAY",
              "Pardoned 80 years after drug conviction.", "CONFIRMED")
    y = brief(xs[2], y + 3, colw2, "FORT HOOD EXECUTION SET",
              "Top court won't stop Hasan execution.", "PENDING")
    y = scene_brief(xs[2], y + 3, colw2, scene_wallst, 46,
                    "US MARKETS MOVE TO 24-HOUR TRADING",
                    "WALL ST TO TRADE ALL NIGHT",
                    "Markets to launch round-the-clock trading.", "CONFIRMED")
    y = float_brief(xs[2], y + 3, colw2, scene_ebike, 74, 46,
                    "NY BANS FAST E-BIKES",
                    "Council bans e-bikes over 25 mph.", "CONFIRMED")
    y = brief(xs[2], y + 3, colw2, "FED HIKE EXPECTED",
              "Markets price a rise at the Dec 9 meeting.", "FORECAST")
    y = brief(xs[2], y + 3, colw2, "NVIDIA SHARES TUMBLE",
              "Trump defends Huang after Senate grilling.", "CONFIRMED")

    # ---- footer: IN NUMBERS
    FY = 934
    line(MX, FY, W - MX, FY, 1.1, RULE)
    text(MX, FY + 12, "IN NUMBERS", 9.5, INK, weight=1.7, sp=1.1)
    text(W - MX, FY + 12, "THE DAY IN SIX FIGURES", 8, SOFT, weight=1.3, sp=1.1, align='r')
    nums = [("14", "KILLED IN KYIV, 2-3 DEC"), ("33", "KILLED IN 3 DAYS - UN"),
            ("-6,000", "US JOBS IN NOVEMBER"), ("-5.01%", "KOSPI FALL"),
            ("14M", "WOOLWORTHS RECORDS"), ("42\u00b0C", "SYDNEY HEAT")]
    nw = (CW_ - 5 * 10) / 6
    for i, (num, lab) in enumerate(nums):
        nx = MX + i * (nw + 10)
        if i:
            line(nx - 5, FY + 6, nx - 5, FY + 32, 0.8, RULE)
        text(nx + nw / 2, FY + 29, num, 17, RED if i in (0, 3) else INK, weight=1.6, align='c')
        text(nx + nw / 2, FY + 39, lab, 6.8, SOFT, weight=1.25, align='c')

    # ---- footer: DATE CHECK + legend chips
    BY = 978
    line(MX, BY, W - MX, BY, 0.9, RULE)
    text(MX, BY + 13, "DATE CHECK", 8.5, RED, weight=1.7)
    text(MX, BY + 24, "ALL STORIES", 6.8, SOFT, weight=1.2)
    text(MX, BY + 34, "4 DEC 2026", 6.8, SOFT, weight=1.2)
    dc = ["Buffett died 2 Dec - not 4 Dec news",
          "Huang grilled 3 Dec; only 4 Dec fallout shown",
          "Gonzalez landed 3 Dec eve; reported 4 Dec",
          "Kim trip was 1-3 Dec; wrap-up reported 4 Dec",
          "Sarov blast Thu evening; first reported 4 Dec",
          "WSJ OpenAI report 2 Dec; KOSPI fall was 4 Dec"]
    for i, s in enumerate(dc):
        gx = MX + 88 + (i // 3) * 384
        gy = BY + 13 + (i % 3) * 11
        text(gx, gy, s, 7.5, (52, 47, 38), weight=1.05)
    # legend: one chip per label the page uses, stacked at the right
    lx = 812
    w1 = chip(lx, BY + 3, "CONFIRMED")
    chip(lx + w1 + 6, BY + 3, "CLAIM")
    w2 = chip(lx, BY + 17, "REPORTED")
    chip(lx + w2 + 6, BY + 17, "PENDING")
    chip(lx, BY + 31, "FORECAST")
    text(MX, 1021.5,
         "SOURCES: REUTERS - AP - BBC - BLS - RBI - CENTCOM - KYIV CITY ADMIN - UN HRMMU",
         6.8, SOFT, weight=1.15)


def save(path):
    out = bytearray(W * H * 3)
    for yy in range(H):
        r0 = (yy * 2) * CW * 3
        r1 = r0 + CW * 3
        orow = yy * W * 3
        for xx in range(W):
            i0 = r0 + xx * 6
            i1 = r1 + xx * 6
            o = orow + xx * 3
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) // 4
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) // 4
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) // 4
    # fine luminance texture inside the artwork only (never on the paper):
    # per-pixel hash noise at final resolution, like grain in a photograph
    for (ax, ay, aw, ah) in ART:
        for py in range(max(0, ay), min(H, ay + ah)):
            i = (py * W + max(0, ax)) * 3
            for px in range(max(0, ax), min(W, ax + aw)):
                out[i] = max(0, min(255, out[i] + int(_bnoise(px, py) * 15)))
                out[i + 1] = max(0, min(255, out[i + 1] + int(_bnoise(px + 5003, py + 911) * 15)))
                out[i + 2] = max(0, min(255, out[i + 2] + int(_bnoise(px + 1297, py + 6151) * 15)))
                i += 3
    raw = bytearray()
    for yy in range(H):
        raw.append(0)
        raw += out[yy * W * 3:(yy + 1) * W * 3]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", comp)
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    build()
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    n = save(os.path.join(outdir, "entry.png"))
    print("wrote entry.png:", n, "bytes")


if __name__ == "__main__":
    main()
