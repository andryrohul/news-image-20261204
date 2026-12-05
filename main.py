#!/usr/bin/env python3
"""THE DAILY WORLD - one image summing up the world news of Friday 4 December 2026.

Pure Python standard library. Draws a rich front page at 2x supersampling
(2000x2048) and box-downscales to 1000x1024, writing a PNG to
$MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
Deterministic: all variation comes from one seeded LCG.
"""

import os
import struct
import zlib

SS = 2                      # supersampling factor
FW, FH = 1000, 1024         # final size
W, H = FW * SS, FH * SS     # device size

# ---------------------------------------------------------------- LCG
class LCG:
    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFF

    def f(self):
        self.s = (self.s * 1664525 + 1013904223) & 0xFFFFFFFF
        return self.s / 4294967296.0

    def r(self, a, b):
        return a + (b - a) * self.f()

    def i(self, a, b):
        return a + int(self.f() * (b - a + 1))

# ---------------------------------------------------------------- colours
INK    = (26, 23, 20)
BODY   = (62, 55, 47)
FAINT  = (122, 112, 98)
PAPER  = (247, 242, 231)
CREAM  = (252, 248, 238)
GOLD   = (176, 124, 32)
RED    = (178, 34, 28)
NAVY   = (24, 24, 44)
WHITE  = (255, 255, 255)

LABEL_COL = {
    "CONFIRMED": (33, 122, 62),
    "CLAIM":     (206, 84, 26),
    "REPORTED":  (38, 92, 168),
    "PENDING":   (124, 72, 164),
    "FORECAST":  (0, 128, 138),
}

# ---------------------------------------------------------------- 5x7 sans font
_S = {
'A': (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
'B': ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
'C': (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
'D': ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
'E': ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
'F': ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
'G': (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
'H': ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
'I': (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
'J': ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
'K': ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
'L': ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
'M': ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
'N': ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
'O': (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
'P': ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
'Q': (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
'R': ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
'S': (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
'T': ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
'U': ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
'V': ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
'W': ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
'X': ("#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"),
'Y': ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
'Z': ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
'0': (".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."),
'1': ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
'2': (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
'3': ("#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."),
'4': ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
'5': ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
'6': (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
'7': ("#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."),
'8': (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
'9': (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
' ': (".....", ".....", ".....", ".....", ".....", ".....", "....."),
'.': (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
',': (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
';': (".....", ".##..", ".##..", ".....", ".##..", ".##..", ".#..."),
':': (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
"'": ("..#..", "..#..", ".....", ".....", ".....", ".....", "....."),
'-': (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
'%': ("##..#", "##.#.", "...#.", "..#..", ".#...", ".#.##", "#..##"),
'+': (".....", "..#..", "..#..", ".###.", "..#..", "..#..", "....."),
'/': ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
'(': ("..##.", ".#...", "#....", "#....", "#....", ".#...", "..##."),
')': (".##..", "...#.", "....#", "....#", "....#", "...#.", ".##.."),
'!': ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
'?': (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
'"': (".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."),
'&': (".##..", "#..#.", "#.#..", ".#...", "#.#.#", "#..#.", ".##.#"),
'$': ("..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."),
'=': (".....", ".....", ".###.", ".....", ".###.", ".....", "....."),
'\u00b0': (".##..", "#..#.", ".##..", ".....", ".....", ".....", "....."),
'\u00b7': (".....", ".....", ".....", ".##..", ".##..", ".....", "....."),
'\u2022': (".....", ".....", ".###.", ".###.", ".###.", ".....", "....."),
}

# ---------------------------------------------------------------- 10x14 serif font (masthead + lead headline)
_F = {
'T': ("##########", "##########", "...####...", "...####...", "...####...",
      "...####...", "...####...", "...####...", "...####...", "...####...",
      "...####...", "...####...", "...####...", "..######.."),
'H': ("###....###", "###....###", "###....###", "###....###", "###....###",
      "###....###", "##########", "##########", "###....###", "###....###",
      "###....###", "###....###", "###....###", "###....###"),
'E': ("##########", "##########", "###.......", "###.......", "###.......",
      "###.......", "########..", "########..", "###.......", "###.......",
      "###.......", "###.......", "##########", "##########"),
'D': ("#######...", "########..", "###...###.", "###....###", "###....###",
      "###....###", "###....###", "###....###", "###....###", "###....###",
      "###....###", "###...###.", "########..", "#######..."),
'A': ("....##....", "....##....", "...####...", "...####...", "..##..##..",
      "..##..##..", "..######..", ".########.", ".##....##.", "##......##",
      "##......##", "##......##", "##......##", "##......##"),
'I': (".########.", ".########.", "....##....", "....##....", "....##....",
      "....##....", "....##....", "....##....", "....##....", "....##....",
      "....##....", "....##....", ".########.", ".########."),
'L': ("###.......", "###.......", "###.......", "###.......", "###.......",
      "###.......", "###.......", "###.......", "###.......", "###.......",
      "###.......", "###.......", "##########", "##########"),
'Y': ("##......##", "##......##", ".##....##.", ".##....##.", "..##..##..",
      "...####...", "....##....", "....##....", "....##....", "....##....",
      "....##....", "....##....", "....##....", "....##...."),
'W': ("##......##", "##......##", "##......##", "##......##", "##..##..##",
      "##..##..##", "##..##..##", "##..##..##", ".#..##..#.", ".#..##..#.",
      ".##.##.##.", "..##..##..", "..##..##..", "...#..#..."),
'O': ("..######..", ".########.", "###....###", "##......##", "##......##",
      "##......##", "##......##", "##......##", "##......##", "##......##",
      "##......##", "###....###", ".########.", "..######.."),
'R': ("#########.", "##########", "###....###", "###....###", "###....###",
      "#########.", "########..", "###.###...", "###..###..", "###...###.",
      "###...###.", "###....###", "###....###", "###....###"),
'K': ("###....###", "###...###.", "###..###..", "###.###...", "#####.....",
      "#####.....", "###.###...", "###..###..", "###...###.", "###....###",
      "###....###", "###....###", "###....###", "###....###"),
'V': ("##......##", "##......##", "##......##", "##......##", "##......##",
      ".##....##.", ".##....##.", "..##..##..", "..##..##..", "...####...",
      "...####...", "....##....", "....##....", "....##...."),
'M': ("##......##", "###....###", "####..####", "####..####", "##.####.##",
      "##..##..##", "##..##..##", "##......##", "##......##", "##......##",
      "##......##", "##......##", "##......##", "##......##"),
'N': ("##......##", "###.....##", "####....##", "####....##", "##.###..##",
      "##..###.##", "##...####.", "##....####", "##.....###", "##......##",
      "##......##", "##......##", "##......##", "##......##"),
'U': ("##......##", "##......##", "##......##", "##......##", "##......##",
      "##......##", "##......##", "##......##", "##......##", "##......##",
      "##......##", "##......##", ".########.", "..######.."),
'S': ("..######..", ".########.", "###....###", "###.......", "###.......",
      ".#####....", "..#####...", "...#####..", ".......###", ".......###",
      "###....###", "###....###", ".########.", "..######.."),
' ': ("..........",) * 14,
}

def _prep(s):
    s = s.upper()
    s = (s.replace("\u2212", "-").replace("\u2013", "-").replace("\u2014", "-")
          .replace("\u2019", "'").replace("\u2018", "'")
          .replace("\u201c", '"').replace("\u201d", '"'))
    return s

def text_w(s, ds, bold=False, spacing=1):
    """Width in final px of sans text drawn with font-pixel size ds (SS px)."""
    s = _prep(s)
    adv = 5 * ds + spacing + (1 if bold else 0)
    return (len(s) * adv - spacing) / SS

def serif_w(s, scale, spacing=2):
    s = _prep(s)
    adv = 10 * scale + spacing
    return (len(s) * adv - spacing) / SS

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def fill_all(self, c):
        self.buf[:] = bytes(c) * (W * H)

    def rect(self, x, y, w, h, c, alpha=1.0):
        """Filled rect; coords in final px."""
        x0 = max(0, int(x * SS)); y0 = max(0, int(y * SS))
        x1 = min(W, int((x + w) * SS)); y1 = min(H, int((y + h) * SS))
        if x1 <= x0 or y1 <= y0:
            return
        n = x1 - x0
        if alpha >= 1.0:
            row = bytes(c) * n
            for yy in range(y0, y1):
                i = (yy * W + x0) * 3
                self.buf[i:i + 3 * n] = row
        else:
            a = alpha; ia = 1.0 - a
            r, g, b = c
            for yy in range(y0, y1):
                i = (yy * W + x0) * 3
                for xx in range(n):
                    j = i + 3 * xx
                    self.buf[j]     = int(self.buf[j] * ia + r * a)
                    self.buf[j + 1] = int(self.buf[j + 1] * ia + g * a)
                    self.buf[j + 2] = int(self.buf[j + 2] * ia + b * a)

    def px_blend(self, X, Y, c, a):
        if 0 <= X < W and 0 <= Y < H and a > 0.0:
            j = (Y * W + X) * 3
            ia = 1.0 - a
            self.buf[j]     = int(self.buf[j] * ia + c[0] * a)
            self.buf[j + 1] = int(self.buf[j + 1] * ia + c[1] * a)
            self.buf[j + 2] = int(self.buf[j + 2] * ia + c[2] * a)

    def vgrad(self, x, y, w, h, stops):
        """Vertical gradient; stops = [(frac, colour), ...]."""
        x0 = max(0, int(x * SS)); x1 = min(W, int((x + w) * SS))
        y0 = int(y * SS); y1 = int((y + h) * SS)
        n = x1 - x0
        if n <= 0:
            return
        total = y1 - y0
        for yy in range(y0, y1):
            f = (yy - y0) / max(1, total - 1)
            c = _grad_at(stops, f)
            row = bytes(c) * n
            i = (yy * W + x0) * 3
            self.buf[i:i + 3 * n] = row

    def hgrad(self, x, y, w, h, stops):
        y0 = max(0, int(y * SS)); y1 = min(H, int((y + h) * SS))
        x0 = int(x * SS); x1 = int((x + w) * SS)
        total = x1 - x0
        if total <= 0:
            return
        pattern = bytearray()
        for xx in range(x0, x1):
            pattern += bytes(_grad_at(stops, (xx - x0) / max(1, total - 1)))
        for yy in range(y0, y1):
            i = (yy * W + x0) * 3
            self.buf[i:i + 3 * (x1 - x0)] = pattern

    def disc(self, cx, cy, r, c, alpha=1.0, soft=1.0):
        """Radial disc in final px; soft=1 -> alpha falls to 0 at edge."""
        cxd, cyd, rd = cx * SS, cy * SS, r * SS
        x0 = max(0, int(cxd - rd)); x1 = min(W, int(cxd + rd) + 1)
        y0 = max(0, int(cyd - rd)); y1 = min(H, int(cyd + rd) + 1)
        r2 = rd * rd
        for yy in range(y0, y1):
            dy = yy - cyd
            base = yy * W * 3
            for xx in range(x0, x1):
                dx = xx - cxd
                d2 = dx * dx + dy * dy
                if d2 < r2:
                    t = 1.0 - d2 / r2
                    a = alpha * (t if soft >= 1.0 else t ** soft)
                    if a > 0.003:
                        j = base + xx * 3
                        ia = 1.0 - a
                        self.buf[j]     = int(self.buf[j] * ia + c[0] * a)
                        self.buf[j + 1] = int(self.buf[j + 1] * ia + c[1] * a)
                        self.buf[j + 2] = int(self.buf[j + 2] * ia + c[2] * a)

    def line(self, x0, y0, x1, y1, c, wdt=1.0, alpha=1.0):
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * SS) + 1
        r = max(0.6, wdt / 2.0)
        for k in range(steps + 1):
            t = k / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, c, alpha, soft=0.35)

    def dashed(self, pts, c, wdt=1.0, dash=5.0, gap=4.0, alpha=1.0):
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            seg = max(abs(bx - ax), abs(by - ay))
            steps = int(seg * SS) + 1
            for k in range(steps + 1):
                t = k / steps
                along = t * seg
                if (along % (dash + gap)) < dash:
                    self.disc(ax + (bx - ax) * t, ay + (by - ay) * t,
                              max(0.6, wdt / 2.0), c, alpha, soft=0.35)

    def poly(self, pts, c, alpha=1.0):
        """Scanline polygon fill; pts in final px."""
        P = [(px * SS, py * SS) for px, py in pts]
        ys = [p[1] for p in P]
        y0 = max(0, int(min(ys))); y1 = min(H, int(max(ys)) + 1)
        n = len(P)
        for yy in range(y0, y1):
            yc = yy + 0.5
            xs = []
            for k in range(n):
                ax, ay = P[k]; bx, by = P[(k + 1) % n]
                if (ay <= yc < by) or (by <= yc < ay):
                    xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                xa = max(0, int(xs[k])); xb = min(W, int(xs[k + 1]) + 1)
                if xb <= xa:
                    continue
                if alpha >= 1.0:
                    row = bytes(c) * (xb - xa)
                    i = (yy * W + xa) * 3
                    self.buf[i:i + 3 * (xb - xa)] = row
                else:
                    for xx in range(xa, xb):
                        self.px_blend(xx, yy, c, alpha)

    def texture(self, x, y, w, h, amp, seed):
        """Deterministic fine value-noise over a region (art texture)."""
        x0 = max(0, int(x * SS)); x1 = min(W, int((x + w) * SS))
        y0 = max(0, int(y * SS)); y1 = min(H, int((y + h) * SS))
        buf = self.buf
        for yy in range(y0, y1):
            base = yy * W * 3
            hrow = (yy * 668265263 + seed) & 0xFFFFFFFF
            for xx in range(x0, x1):
                v = (xx * 374761393 + hrow) & 0xFFFFFFFF
                v = (v ^ (v >> 13)) & 0xFFFFFFFF
                v = (v * 1274126177) & 0xFFFFFFFF
                v = (v ^ (v >> 16)) & 0xFFFFFFFF
                off = int((v / 4294967296.0 - 0.5) * 2 * amp)
                if off:
                    j = base + xx * 3
                    buf[j]     = _cl(buf[j] + off)
                    buf[j + 1] = _cl(buf[j + 1] + off)
                    buf[j + 2] = _cl(buf[j + 2] + off)

    # ---------------- text ----------------
    def text(self, x, y, s, ds=3, c=INK, bold=False, spacing=1, align="l"):
        """Draw sans text; x,y = top-left in final px. Returns width (final px)."""
        s = _prep(s)
        wdt = text_w(s, ds, bold, spacing)
        if align == "c":
            x -= wdt / 2.0
        elif align == "r":
            x -= wdt
        adv = 5 * ds + spacing + (1 if bold else 0)
        X = int(x * SS)
        Y = int(y * SS)
        col = bytes(c)
        for ch in s:
            g = _S.get(ch, _S[' '])
            for ry, row in enumerate(g):
                for rx, cell in enumerate(row):
                    if cell == '#':
                        gx = X + rx * ds
                        gy = Y + ry * ds
                        self._block(gx, gy, ds, col)
                        if bold:
                            self._block(gx + 1, gy, ds, col)
            X += adv
        return wdt

    def _block(self, gx, gy, ds, col):
        if gx < 0 or gy < 0 or gx + ds > W or gy + ds > H:
            # clip per pixel row
            for yy in range(max(0, gy), min(H, gy + ds)):
                i = (yy * W + max(0, gx)) * 3
                n = min(W, gx + ds) - max(0, gx)
                if n > 0:
                    self.buf[i:i + 3 * n] = col * n
            return
        row = col * ds
        for yy in range(gy, gy + ds):
            i = (yy * W + gx) * 3
            self.buf[i:i + 3 * ds] = row

    def serif(self, x, y, s, scale=6, c=INK, spacing=2, align="l"):
        s = _prep(s)
        wdt = serif_w(s, scale, spacing)
        if align == "c":
            x -= wdt / 2.0
        elif align == "r":
            x -= wdt
        adv = 10 * scale + spacing
        X = int(x * SS); Y = int(y * SS)
        col = bytes(c)
        for ch in s:
            g = _F.get(ch, _F[' '])
            for ry, row in enumerate(g):
                for rx, cell in enumerate(row):
                    if cell == '#':
                        gx = X + rx * scale
                        gy = Y + ry * scale
                        r_ = col * scale
                        for yy in range(gy, gy + scale):
                            if 0 <= yy < H:
                                i = (yy * W + gx) * 3
                                self.buf[i:i + 3 * scale] = r_
            X += adv
        return wdt

def _cl(v):
    return 0 if v < 0 else (255 if v > 255 else v)

def _grad_at(stops, f):
    if f <= stops[0][0]:
        return stops[0][1]
    for k in range(1, len(stops)):
        if f <= stops[k][0]:
            f0, c0 = stops[k - 1]
            f1, c1 = stops[k]
            t = (f - f0) / max(1e-9, f1 - f0)
            return (int(c0[0] + (c1[0] - c0[0]) * t),
                    int(c0[1] + (c1[1] - c0[1]) * t),
                    int(c0[2] + (c1[2] - c0[2]) * t))
    return stops[-1][1]

def wrap(s, ds, bold, maxw, spacing=1):
    words = _prep(s).split()
    lines = []
    cur = ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if text_w(t, ds, bold, spacing) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines

def chip_w(label, ds=2):
    return text_w(label, ds, True) + 9

def draw_chip(cv, x, y, label, ds=2):
    wdt = chip_w(label, ds)
    col = LABEL_COL[label]
    h = 7 * ds / SS + 3.5
    cv.disc(x + h / 2, y + h / 2, h / 2, col)
    cv.disc(x + wdt - h / 2, y + h / 2, h / 2, col)
    cv.rect(x + h / 2, y, wdt - h, h, col)
    cv.text(x + wdt / 2, y + 1.9, label, ds, WHITE, bold=True, align="c")
    return wdt

# ================================================================ content
TOP_STORIES = [
    ("MORE STRIKES AT DUSK", "Ballistic missiles hit central Kyiv: 2 killed, 8 hurt.", "CONFIRMED"),
    ("UN COUNTS THE COST", "33 killed, 217 hurt in Kyiv, Kharkiv, Zaporizhzhia.", "CONFIRMED"),
    ("FRANCE: UN MEETING", "Paris calls an emergency Security Council session.", "CONFIRMED"),
]

EUROPE = [
    ("ITALY GRINDS TO A HALT", "General strike halts planes, trains and motorways for a day.", None),
    ("LAGARDE TO LEAD THE WEF", "Outgoing ECB chief elected WEF chair.", None),
    ("EU HITS CHINA WITH DUTIES", "Anti-subsidy tariffs on Chinese tyres and thermal paper.", None),
    ("'A NEW LOW', SAY UK, FRANCE", "Russia claims a leaked Burnham-Macron call; both deny it.", "CLAIM"),
    ("UK PENSION SITES BACK UP", "Pension sites back after cyber-attack.", None),
    ("RUSSIAN MISSILES HIT POLAND", "Two cruise missiles and a jet drone fell on Polish soil.", None),
    ("BLAST AT NUCLEAR CENTRE", "Five killed in an explosion at Russia's Sarov research centre.", "REPORTED"),
    ("WARRANT FOR EX-PRESIDENT", "Madagascar court seeks Rajoelina on money-laundering charges.", None),
    ("MOZAMBIQUE DEBT TALKS", "Debt talks reach an advanced stage.", None),
    ("CELINE DION BACK IN BRITAIN", "First UK concerts in eight years.", None),
]

ASIA = [
    ("KIM BACK FROM CHINA", "North Korea's leader ends first state visit to Beijing.", None),
    ("SPICEJET GROUNDED", "India orders cash-strapped airline to suspend flights for days.", "REPORTED"),
    ("SYDNEY SWELTERS AT 42\u00b0C", "First big heatwave of summer; total fire bans across NSW.", None),
    ("WOOLWORTHS HACKED", "Database of about 14m customers breached; cards not taken.", None),
    ("MONASH IVF DATA BREACH", "Health and treatment data of patients exposed in China.", None),
    ("PAPUA RIOTS: 62 DEAD", "Police say at least 62 killed, most of them civilians.", None),
    ("ABBY CHOI MURDER VERDICT", "Ex-husband and in-laws found guilty of murder in Hong Kong.", None),
    ("VERSTAPPEN TOPS PRACTICE", "Fastest in first practice at the Abu Dhabi Grand Prix.", None),
    ("STARLINK CLEARED IN INDIA", "Musk's satellite firm says it met India's security norms.", "REPORTED"),
]

AMERICAS = [
    ("GONZALEZ RETURNS HOME", "Venezuela's election winner ends 27 months of exile in Spain.", None),
    ("TRUMP: PUTIN TO SKIP G20", "US President says Putin will miss Florida summit; Lavrov to go.", None),
    ("BOLTON JAILED FOR 6 MONTHS", "Ex-Trump adviser sentenced over mishandled classified material.", None),
    ("TRUMP PARDONS BILLIE HOLIDAY", "Jazz legend pardoned nearly 80 years after drug conviction.", None),
    ("FORT HOOD EXECUTION SET", "Supreme Court will not stop Saturday execution of Nidal Hasan.", "PENDING"),
    ("NEW YORK BANS FAST E-BIKES", "City council votes to ban e-bikes above 25 mph after fatal crashes.", None),
    ("WALL ST TO TRADE ALL NIGHT", "US markets move to launch round-the-clock share trading.", None),
    ("FED HIKE EXPECTED NEXT WEEK", "Markets price a quarter-point rise at the Dec 9 meeting.", "FORECAST"),
    ("NVIDIA SHARES TUMBLE", "Trump defends Huang after Senate grilling over smuggled chips.", None),
]

NUMBERS = [
    ("14", "KILLED IN KYIV, 2-3 DEC", False),
    ("33", "KILLED IN 3 DAYS (UN)", False),
    ("-6,000", "US JOBS, NOVEMBER", True),
    ("-5.01%", "KOSPI FALL", True),
    ("14M", "WOOLWORTHS RECORDS", False),
    ("42\u00b0C", "SYDNEY HEAT", False),
]

LEGEND = [
    ("CONFIRMED", "Verified by two or more sources"),
    ("CLAIM", "One side's assertion, unverified"),
    ("REPORTED", "Named source; not yet confirmed"),
    ("PENDING", "The outcome is still to come"),
    ("FORECAST", "Expected; not yet happened"),
]

DATECHECK = [
    "Buffett died 2 Dec - not 4 Dec, so not listed.",
    "Huang grilled 3 Dec; only 4 Dec fallout listed.",
    "Gonzalez landed 3 Dec eve; reported 4 Dec.",
    "Kim's China visit was 1-3 Dec; wrap-up reported 4 Dec.",
    "Sarov blast was Thu evening; first reported 4 Dec.",
    "WSJ OpenAI report 2 Dec; KOSPI fall was 4 Dec.",
]

# ================================================================ scenes
def draw_masthead(cv):
    cv.text(500, 17, "THE DAILY WORLD", 6, INK, align="c") if False else None
    cv.serif(500, 3, "THE DAILY WORLD", scale=6, c=INK, align="c")
    # globe ornament (left)
    cx, cy, r = 74, 24, 15
    for k in range(40):
        t = k / 40.0 * 6.28318
        import math
        cv.disc(cx + r * _cos(t), cy + r * _sin(t), 1.1, INK, 0.9, soft=0.3)
    for k in range(24):
        t = k / 24.0 * 6.28318
        cv.disc(cx + r * 0.45 * _cos(t), cy + r * _sin(t), 0.9, INK, 0.8, soft=0.3)
    cv.line(cx - r, cy, cx + r, cy, INK, 1.0, 0.7)
    cv.line(cx, cy - r, cx, cy + r, INK, 1.0, 0.7)
    # sun ornament (right)
    cx2 = 926
    cv.disc(cx2, cy, 8.5, GOLD, 1.0, soft=0.25)
    cv.disc(cx2, cy, 5.5, (240, 178, 84), 1.0, soft=0.2)
    for k in range(8):
        t = k / 8.0 * 6.28318
        cv.line(cx2 + 11.5 * _cos(t), cy + 11.5 * _sin(t),
                cx2 + 15.5 * _cos(t), cy + 15.5 * _sin(t), GOLD, 1.6, 0.95)
    # rules
    cv.rect(16, 47, 968, 1.6, INK)
    cv.rect(16, 50.5, 968, 0.8, INK)
    # dateline
    cv.text(16, 53, "FRIDAY 4 DECEMBER 2026", 3, INK, bold=True)
    cv.text(984, 53, "38 STORIES \u00b7 ONE DAY", 3, INK, bold=True, align="r")
    cv.rect(16, 63, 968, 0.9, INK)

import math
def _cos(t):
    return math.cos(t)
def _sin(t):
    return math.sin(t)

def draw_hero(cv, rng):
    x0, y0, w, h = 0, 64, 1000, 240
    yb = y0 + h  # 304
    # sky
    cv.vgrad(x0, y0, w, h, [
        (0.00, (7, 11, 34)), (0.32, (26, 24, 66)), (0.52, (63, 44, 92)),
        (0.70, (116, 62, 92)), (0.85, (196, 100, 62)), (1.00, (238, 158, 92))])
    # stars (upper sky)
    for _ in range(260):
        sx = rng.r(4, 996)
        sy = rng.r(y0 + 3, y0 + h * 0.52)
        fade = 1.0 - (sy - y0) / (h * 0.55)
        a = max(0.0, fade) * rng.r(0.25, 0.95)
        cv.disc(sx, sy, rng.r(0.7, 1.5), (235, 238, 255), a, soft=0.4)
    # cloud bands
    for _ in range(11):
        cxx = rng.r(0, 1000)
        cyy = rng.r(y0 + h * 0.10, y0 + h * 0.52)
        cwd = rng.r(90, 260)
        for k in range(7):
            cv.disc(cxx + rng.r(-cwd / 2, cwd / 2), cyy + rng.r(-4, 4),
                    rng.r(10, 26), (16, 13, 38), 0.16, soft=1.0)
    for _ in range(5):
        cxx = rng.r(0, 1000)
        cyy = rng.r(y0 + h * 0.58, y0 + h * 0.78)
        for k in range(6):
            cv.disc(cxx + rng.r(-70, 70), cyy + rng.r(-3, 3),
                    rng.r(8, 20), (255, 166, 96), 0.13, soft=1.0)
    # sun + halo, low, right of centre
    sunx, suny = 688, y0 + h * 0.80
    cv.disc(sunx, suny, 95, (255, 176, 96), 0.30, soft=1.0)
    cv.disc(sunx, suny, 52, (255, 190, 104), 0.42, soft=1.0)
    cv.disc(sunx, suny, 17, (255, 214, 140), 0.98, soft=0.25)
    cv.disc(sunx, suny, 12, (255, 232, 178), 1.0, soft=0.15)

    horizon = y0 + h * 0.90  # 280
    layers = [
        (horizon - 4,  (58, 48, 94),  26, 62, 0),    # far
        (horizon + 2,  (36, 31, 66),  34, 88, 1),    # mid
        (horizon + 8,  (18, 16, 36),  44, 112, 2),   # near
    ]
    rooftops = []
    for base, colr, hmin, hmax, li in layers:
        x = -12.0
        while x < 1012:
            bw = rng.r(17, 44)
            bh = rng.r(hmin, hmax)
            cv.rect(x, base - bh, bw, bh, colr)
            if rng.f() < 0.30:  # pitched cap
                cv.poly([(x, base - bh), (x + bw / 2, base - bh - rng.r(4, 9)),
                         (x + bw, base - bh)], colr)
            if rng.f() < 0.22:  # antenna
                ax = x + bw * rng.r(0.3, 0.7)
                cv.rect(ax, base - bh - rng.r(6, 13), 1.1, rng.r(6, 13), colr)
            if li == 2:
                rooftops.append((x + bw / 2, base - bh))
            # lit windows
            if li >= 1:
                cols = int(bw // 7)
                rows = int(bh // 11)
                for ci in range(cols):
                    for ri in range(rows):
                        if rng.f() < 0.30:
                            wx = x + 3 + ci * 7 + rng.r(-1.2, 1.2)
                            wy = base - bh + 5 + ri * 11 + rng.r(-1.0, 1.0)
                            warm = [(255, 196, 96), (255, 214, 140), (214, 164, 92)][rng.i(0, 2)]
                            cv.rect(wx, wy, 2.1, 3.0, warm, alpha=rng.r(0.5, 1.0))
            x += bw + rng.r(1.5, 6)
    # gold domes on the mid layer
    for dx in (298, 520):
        dome(cv, dx, horizon + 2, 15, rng)
    # smoke plumes from near rooftops
    plume(cv, 205, horizon - 96, rng, big=True)
    plume(cv, 762, horizon - 78, rng, big=False)
    plume(cv, 452, horizon - 104, rng, big=False)
    # river / foreground band
    cv.vgrad(0, horizon + 8, 1000, yb - horizon - 8, [
        (0.0, (26, 30, 58)), (0.35, (16, 20, 44)), (1.0, (7, 9, 20))])
    # reflection streaks
    for _ in range(140):
        rx = rng.r(0, 1000)
        ry = rng.r(horizon + 10, yb - 3)
        near_sun = max(0.0, 1.0 - abs(rx - sunx) / 260.0)
        a = 0.10 + 0.5 * near_sun * rng.f()
        c = (255, 186, 104) if rng.f() < 0.6 else (170, 180, 220)
        cv.rect(rx, ry, rng.r(4, 22) * (0.5 + near_sun), 1.1, c, alpha=a)
    # dark bank silhouette at very bottom
    cv.poly([(0, yb), (0, yb - 7), (140, yb - 10), (330, yb - 6), (560, yb - 11),
             (760, yb - 7), (1000, yb - 10), (1000, yb)], (6, 6, 13))
    # art texture (fine value noise in the sky/water only)
    cv.texture(0, y0, 1000, h, 8, 1234567)
    cv.texture(0, y0, 500, h, 5, 987654)
    # caption chip
    cv.rect(18, yb - 24, 196, 15, (8, 8, 18), alpha=0.62)
    cv.text(26, yb - 21.5, "KYIV AT DUSK \u00b7 4 DECEMBER", 2, (240, 236, 224))

def dome(cv, cx, base, r, rng):
    # onion dome: stacked ellipses + spire + cross, gold gradient bands
    bands = [(0.0, (122, 80, 22)), (0.45, (196, 138, 44)), (0.75, (244, 201, 93)),
             (1.0, (168, 112, 30))]
    steps = 14
    for k in range(steps):
        t0 = k / steps
        t1 = (k + 1) / steps
        # onion profile: wide at bottom third, pinching to top
        wdt0 = r * (0.25 + 0.95 * _sin(3.14159 * (0.12 + 0.80 * t0)) ** 0.8) * (1 - 0.35 * t0)
        wdt1 = r * (0.25 + 0.95 * _sin(3.14159 * (0.12 + 0.80 * t1)) ** 0.8) * (1 - 0.35 * t1)
        yy0 = base - t0 * r * 1.55
        yy1 = base - t1 * r * 1.55
        c = _grad_at(bands, t0)
        cv.poly([(cx - wdt0, yy0), (cx + wdt0, yy0), (cx + wdt1, yy1), (cx - wdt1, yy1)], c)
    # highlight
    for k in range(9):
        t0 = k / 9
        yy = base - t0 * r * 1.5
        cv.disc(cx - r * 0.34, yy, 1.6, (255, 226, 150), 0.5, soft=0.4)
    # drum + spire + cross
    cv.rect(cx - r * 0.42, base - 2, r * 0.84, 4, (96, 62, 18))
    top = base - r * 1.55
    cv.line(cx, top, cx, top - 8, (244, 201, 93), 1.4)
    cv.line(cx - 3.4, top - 5.6, cx + 3.4, top - 5.6, (244, 201, 93), 1.4)

def plume(cv, x, top_y, rng, big=False):
    n = 30 if big else 22
    rmax = 30 if big else 21
    drift = -34 if big else -22
    for k in range(n):
        t = k / (n - 1)
        cxp = x + drift * t + rng.r(-4, 4) + 10 * _sin(t * 5.0)
        cyp = top_y + (1 - t) * 96 - rng.r(0, 3)
        r = 6 + (rmax - 6) * t
        shade = int(96 - 30 * t)
        cv.disc(cxp, cyp, r, (shade + 14, shade + 6, shade + 22), 0.19, soft=1.0)
    for k in range(n // 2):
        t = k / (n // 2 - 1)
        cxp = x + drift * t * 0.8 + rng.r(-3, 3)
        cyp = top_y + (1 - t) * 88
        r = 4 + 9 * t
        cv.disc(cxp, cyp, r, (52, 46, 62), 0.24, soft=1.0)
    # fire glow at the base
    cv.disc(x, top_y + 99, 13 if big else 9, (255, 128, 48), 0.5, soft=1.0)
    cv.disc(x, top_y + 99, 6 if big else 4, (255, 178, 84), 0.65, soft=0.6)

def draw_lead(cv):
    y = 304
    cv.rect(16, y + 4, 968, 0.8, GOLD)
    cv.serif(16, y + 12, "KYIV MOURNS", scale=8, c=INK)
    cv.rect(16, y + 70, 530, 1.2, RED)
    # standfirst, right of the headline
    sx = 586
    cv.rect(sx - 18, y + 12, 0.9, 56, FAINT)
    lines = wrap("Fourteen killed in Kyiv over 2-3 Dec. The UN counts 33 killed "
                 "and 217 hurt in Kyiv, Kharkiv and Zaporizhzhia over three days.",
                 3, False, 384)
    yy = y + 16
    for ln in lines[:3]:
        cv.text(sx, yy, ln, 3, BODY)
        yy += 12.5
    cv.text(sx, yy + 1, "THE WAR IN UKRAINE", 2, RED, bold=True)

def draw_top(cv):
    y = 376
    xs = [16, 343, 670]
    for (head, body, lab), x in zip(TOP_STORIES, xs):
        cv.rect(x, y, 313, 54, CREAM)
        cv.rect(x, y, 313, 0.9, INK)
        cv.rect(x, y + 53.1, 313, 0.9, (200, 192, 172))
        cv.text(x + 9, y + 7, head, 3, INK, bold=True)
        draw_chip(cv, x + 313 - chip_w(lab) - 8, y + 5.5, lab)
        lines = wrap(body, 3, False, 295)
        yy = y + 21
        for ln in lines[:2]:
            cv.text(x + 9, yy, ln, 3, BODY)
            yy += 11.5

def draw_panels(cv, rng):
    y = 430
    # ---- Hormuz (left)
    x, w = 16, 477
    cv.rect(x, y, w, 94, CREAM)
    cv.rect(x, y, w, 0.9, INK); cv.rect(x, y + 93.1, w, 0.9, (200, 192, 172))
    cv.rect(x + 313, y, 0.9, 94, (200, 192, 172)) if False else None
    cv.text(x + 9, y + 6, "THE STRAIT OF HORMUZ", 3, INK, bold=True)
    mx, my, mw, mh = x + 9, y + 22, 196, 64
    cv.vgrad(mx, my, mw, mh, [(0.0, (30, 104, 122)), (1.0, (15, 58, 84))])
    land = (233, 216, 172); land2 = (203, 176, 122)
    iran = [(mx, my), (mx + mw, my), (mx + mw, my + 20), (mx + 148, my + 24),
            (mx + 126, my + 15), (mx + 103, my + 24), (mx + 78, my + 19),
            (mx + 52, my + 28), (mx + 25, my + 23), (mx, my + 31)]
    oman = [(mx, my + mh), (mx, my + 44), (mx + 30, my + 42), (mx + 58, my + 50),
            (mx + 85, my + 44), (mx + 112, my + 52), (mx + 142, my + 46),
            (mx + 170, my + 54), (mx + mw, my + 50), (mx + mw, my + mh)]
    cv.poly(iran, land); cv.poly(oman, land)
    cv.poly([(p[0], p[1] + 2.5) for p in iran[:4]], land2, alpha=0.55)
    cv.dashed([(mx + 5, my + 37), (mx + 58, my + 35), (mx + 100, my + 37),
               (mx + 132, my + 33), (mx + mw - 5, my + 35)], (255, 244, 214), 1.1, 4.5, 3.5, 0.9)
    # mine
    mxp, myp = mx + 103, my + 38
    for k in range(8):
        t = k / 8.0 * 6.28318
        cv.line(mxp + 2.6 * _cos(t), myp + 2.6 * _sin(t),
                mxp + 5.2 * _cos(t), myp + 5.2 * _sin(t), (220, 60, 44), 1.2)
    cv.disc(mxp, myp, 3.1, (220, 60, 44), 1.0, soft=0.2)
    # drones
    for dxp, dyp in ((mx + 50, my + 33), (mx + 152, my + 40)):
        cv.poly([(dxp - 5, dyp + 2.4), (dxp + 6, dyp), (dxp - 5, dyp - 2.4)], (20, 22, 30))
        cv.line(dxp - 9, dyp + 3.4, dxp - 5, dyp + 2.2, (235, 240, 240), 0.8, 0.7)
    cv.text(mx + 6, my + 4, "IRAN", 2, (110, 88, 44), bold=True)
    cv.text(mx + mw - 34, my + mh - 10, "OMAN", 2, (110, 88, 44), bold=True)
    cv.texture(mx, my, mw, mh, 4, 777)
    tx = x + 218
    lines = wrap("US destroys a 2nd Iranian mine-laying sea drone.", 3, False, 250)
    yy = y + 24
    for ln in lines[:2]:
        cv.text(tx, yy, ln, 3, BODY); yy += 11.5
    draw_chip(cv, tx, yy + 1, "CLAIM")
    cv.text(tx + chip_w("CLAIM") + 7, yy + 2.5, "IRGC: 3 TANKERS HIT", 3, INK, bold=True)
    lines = wrap("mines near the strait since Thu night.", 3, False, 250)
    yy += 14.5
    for ln in lines[:2]:
        cv.text(tx, yy, ln, 3, BODY); yy += 11.5
    # ---- Markets (right, dark)
    x2 = 507
    cv.rect(x2, y, 477, 94, (13, 17, 34))
    cv.rect(x2, y, 477, 0.9, GOLD)
    cv.text(x2 + 9, y + 6, "MARKETS: AI FEARS HIT STOCKS", 3, (240, 238, 230), bold=True)
    gx, gy, gw, gh = x2 + 9, y + 24, 196, 56
    for f in (0.25, 0.5, 0.75):
        cv.rect(gx, gy + gh * f, gw, 0.5, (255, 255, 255), alpha=0.16)
    cv.rect(gx, gy, gw, 0.5, (255, 255, 255), alpha=0.22)
    chart_line(cv, rng, gx, gy, gw, gh, 0.62, (96, 204, 255), "KOSPI -5.01%")
    chart_line(cv, rng, gx, gy + 6, gw, gh, 0.94, (255, 164, 64), "BITCOIN -12%")
    cv.text(gx + 2, gy + gh + 3.5, "KOSDAQ -5.92% \u00b7 GOLD -2.4%", 2, (168, 176, 200))
    tx2 = x2 + 218
    cv.text(tx2, y + 23, "RBI RATE NOW 6.00%", 3, (240, 238, 230), bold=True)
    draw_chip(cv, tx2 + 250 - chip_w("CONFIRMED") - 2, y + 21.5, "CONFIRMED")
    lines = wrap("India hikes repo rate 50bp as inflation tops tolerance.", 3, False, 250)
    yy = y + 35.5
    for ln in lines[:2]:
        cv.text(tx2, yy, ln, 3, (196, 200, 214)); yy += 11
    cv.text(tx2, y + 58, "US JOBS FALL 6,000", 3, (240, 238, 230), bold=True)
    lines = wrap("November payrolls shrink; jobless rate dips to 4.0%.", 3, False, 250)
    yy = y + 70.5
    for ln in lines[:2]:
        cv.text(tx2, yy, ln, 3, (196, 200, 214)); yy += 11
    cv.texture(x2, y, 477, 94, 3, 4242)

def chart_line(cv, rng, gx, gy, gw, gh, drop, colr, label):
    pts = []
    n = 9
    for k in range(n + 1):
        t = k / n
        px = gx + 4 + (gw - 88) * t
        py = gy + 4 + (gh - 16) * (t * drop) + rng.r(-2.4, 2.4) * (1 - t)
        pts.append((px, py))
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        cv.line(ax, ay, bx, by, colr, 1.7, 0.95)
    ex, ey = pts[-1]
    cv.disc(ex, ey, 2.6, colr, 1.0, soft=0.2)
    cv.text(ex + 6, ey - 3.5, label, 2, (236, 238, 244), bold=True)

# ---------------- columns ----------------
def story_h(head, body, label, w, hp, bp, gap):
    hl = wrap(head, 3, True, w)
    bl = wrap(body, 3, False, w)
    return len(hl) * hp + len(bl) * bp + gap, hl, bl

def draw_story(cv, x, y, w, head, body, label, hp, bp):
    hl = wrap(head, 3, True, w)
    bl = wrap(body, 3, False, w)
    yy = y
    for ln in hl:
        cv.text(x, yy, ln, 3, INK, bold=True)
        yy += hp
    if label and len(hl) == 1:
        cw = chip_w(label)
        if text_w(head, 3, True) + cw + 8 <= w:
            draw_chip(cv, x + w - cw, y - 0.5, label)
    for ln in bl:
        cv.text(x, yy, ln, 3, BODY)
        yy += bp
    return yy - y

def draw_column(cv, x, y, w, h, title, stories):
    cv.rect(x, y, w, 19, NAVY)
    cv.text(x + 8, y + 4.6, title, 3, WHITE, bold=True)
    cv.rect(x, y + 19, w, 1.6, GOLD)
    top = y + 26
    avail = h - 26
    for hp, bp, gap in ((12.5, 11.5, 6), (12, 11.5, 5), (12, 11, 4), (11.5, 10.5, 3.5)):
        total = sum(story_h(hd, bd, lb, w - 2, hp, bp, gap)[0] for hd, bd, lb in stories)
        if total <= avail:
            break
    yy = top
    for hd, bd, lb in stories:
        hh = draw_story(cv, x + 1, yy, w - 2, hd, bd, lb, hp, bp)
        yy += hh + gap

def draw_columns(cv):
    y, h = 524, 378
    draw_column(cv, 16, y, 313, h, "EUROPE & AFRICA", EUROPE)
    cv.rect(336, y + 2, 0.8, h - 4, (206, 198, 178))
    draw_column(cv, 343, y, 313, h, "ASIA-PACIFIC", ASIA)
    cv.rect(663, y + 2, 0.8, h - 4, (206, 198, 178))
    draw_column(cv, 670, y, 313, h, "AMERICAS & MARKETS", AMERICAS)

def draw_numbers(cv):
    y = 902
    cv.rect(16, y, 968, 0.9, INK)
    cv.rect(16, y + 23.5, 968, 0.9, INK)
    cw = 968 / 6
    for k, (num, cap, neg) in enumerate(NUMBERS):
        x = 16 + k * cw
        if k:
            cv.rect(x, y + 3, 0.7, 17, (206, 198, 178))
        cv.text(x + 8, y + 1.2, num, 4, RED if neg else INK, bold=True)
        cv.text(x + 8, y + 15.8, cap, 2, FAINT, bold=True)

def draw_footer(cv):
    y = 926
    # legend (left)
    cv.text(16, y, "HOW WE LABEL EVERY STORY", 3, INK, bold=True)
    cv.text(16, y + 13, "Unmarked stories are CONFIRMED.", 2, FAINT)
    yy = y + 23.5
    for lab, gloss in LEGEND:
        wdt = draw_chip(cv, 16, yy, lab)
        cv.text(16 + wdt + 7, yy + 2.2, gloss, 3, BODY)
        yy += 11.8
    # date check (right)
    bx, bw = 512, 472
    cv.rect(bx, y, bw, 82, (252, 240, 238))
    cv.rect(bx, y, bw, 0.9, RED); cv.rect(bx, y + 81.1, bw, 0.9, RED)
    cv.rect(bx, y, 0.9, 82, RED); cv.rect(bx + bw - 0.9, y, 0.9, 82, RED)
    cv.text(bx + 9, y + 5, "DATE CHECK - WHAT WE LEFT OUT", 3, RED, bold=True)
    yy = y + 19.5
    for item in DATECHECK:
        cv.disc(bx + 12, yy + 3.4, 1.5, RED, 0.9, soft=0.3)
        cv.text(bx + 19, yy, item, 3, BODY)
        yy += 10.2
    # sources
    cv.text(500, 1013, "SOURCES: REUTERS \u00b7 AP \u00b7 BBC \u00b7 BLS \u00b7 RBI \u00b7 CENTCOM "
            "\u00b7 KYIV CITY ADMIN \u00b7 UN HRMMU - ALL STORIES DATED 4 DEC 2026",
            2, FAINT, align="c")

# ================================================================ build
def build():
    rng = LCG(20261204)
    cv = Canvas()
    cv.fill_all(PAPER)
    draw_masthead(cv)
    draw_hero(cv, rng)
    draw_lead(cv)
    draw_top(cv)
    draw_panels(cv, rng)
    draw_columns(cv)
    draw_numbers(cv)
    draw_footer(cv)
    return downscale(cv.buf)

def downscale(src):
    out = bytearray(FW * FH * 3)
    sw = W * 3
    for fy in range(FH):
        r0 = (2 * fy) * sw
        r1 = (2 * fy + 1) * sw
        ro = fy * FW * 3
        for fx in range(FW):
            i0 = r0 + fx * 6
            i1 = r1 + fx * 6
            o = ro + fx * 3
            out[o]     = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
    return out

def grain_final(img, x, y, w, h, amp, seed):
    """Fine deterministic texture applied at final resolution, art areas only."""
    for yy in range(y, min(FH, y + h)):
        base = yy * FW * 3
        hrow = (yy * 668265263 + seed) & 0xFFFFFFFF
        for xx in range(x, min(FW, x + w)):
            v = (xx * 374761393 + hrow) & 0xFFFFFFFF
            v = (v ^ (v >> 13)) & 0xFFFFFFFF
            v = (v * 1274126177) & 0xFFFFFFFF
            v = (v ^ (v >> 16)) & 0xFFFFFFFF
            off = int((v / 4294967296.0 - 0.5) * 2 * amp)
            if off:
                j = base + xx * 3
                img[j]     = _cl(img[j] + off)
                img[j + 1] = _cl(img[j + 1] + off)
                img[j + 2] = _cl(img[j + 2] + off)

def encode_png(img):
    raw = bytearray()
    stride = FW * 3
    prev = bytearray(stride)
    for yy in range(FH):
        row = img[yy * stride:(yy + 1) * stride]
        best = None
        for ft in (0, 1, 2, 3, 4):
            if ft == 0:
                filt = row
            elif ft == 1:
                filt = bytearray(stride)
                for i in range(stride):
                    left = row[i - 3] if i >= 3 else 0
                    filt[i] = (row[i] - left) & 0xFF
            elif ft == 2:
                filt = bytearray((row[i] - prev[i]) & 0xFF for i in range(stride))
            elif ft == 3:
                filt = bytearray(stride)
                for i in range(stride):
                    left = row[i - 3] if i >= 3 else 0
                    filt[i] = (row[i] - ((left + prev[i]) >> 1)) & 0xFF
            else:
                filt = bytearray(stride)
                for i in range(stride):
                    a = row[i - 3] if i >= 3 else 0
                    b = prev[i]
                    c = prev[i - 3] if i >= 3 else 0
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                    filt[i] = (row[i] - pr) & 0xFF
            score = 0
            for v in filt:
                score += v if v < 128 else 256 - v
            if best is None or score < best[0]:
                best = (score, ft, filt)
        raw.append(best[1])
        raw += best[2]
        prev = bytearray(row)
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        ch = struct.pack(">I", len(data)) + tag + data
        return ch + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", FW, FH, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", comp) + chunk(b"IEND", b""))

def main():
    img = build()
    grain_final(img, 0, 64, 1000, 240, 7, 20261204)      # hero artwork
    grain_final(img, 507, 430, 477, 94, 6, 555)          # markets panel
    grain_final(img, 25, 452, 196, 64, 5, 777)           # hormuz map water
    data = encode_png(img)
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    print("wrote", path, len(data), "bytes")

if __name__ == "__main__":
    main()
