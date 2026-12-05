#!/usr/bin/env python3
"""news-image-20261204 -- The Daily World: Friday 4 December 2026 in one image.

A broadsheet front page drawn entirely in code with the Python standard
library only.  It renders at 2x (2000x2048), downsamples with its own
averaging downscaler to 1000x1024, and writes a PNG with its own encoder
(zlib + struct).  Deterministic: two runs write byte-identical files.

Layout, top to bottom:
  masthead + date line
  dawn hero scene over Kyiv (the lead story)
  three tiered top stories
  two visual panels: a Strait of Hormuz map and a markets chart
  three regional columns (Europe & Africa, Asia-Pacific, Americas & Markets)
  an IN NUMBERS strip, a label legend and a DATE CHECK box
  a sources footer

Every story is labelled CONFIRMED / CLAIM / REPORTED / PENDING / FORECAST.
The DATE CHECK box names items that looked like 4 December news but belong
to another day, so they are not listed as the day's news.
"""

import math
import os
import struct
import zlib

# --------------------------------------------------------------------------
# Canvas size.  We draw at 2x and downsample to the final size.
# --------------------------------------------------------------------------
W, H = 2000, 2048
OUT_W, OUT_H = 1000, 1024

# --------------------------------------------------------------------------
# Colours
# --------------------------------------------------------------------------
PAPER = (247, 242, 231)
INK = (26, 26, 26)
NAVY = (31, 58, 95)
DARK = (16, 24, 46)
RED = (160, 30, 30)
GOLD = (198, 148, 52)
GREY = (110, 110, 108)
WHITE = (255, 255, 255)
TAN = (216, 198, 162)
SEA = (64, 110, 158)

GREEN = (30, 122, 52)      # CONFIRMED
ORANGE = (179, 84, 30)     # CLAIM
BLUE = (31, 95, 168)       # REPORTED
PURPLE = (122, 90, 160)    # PENDING
OLIVE = (138, 109, 0)      # FORECAST

LABEL_COLOURS = {
    "CONFIRMED": GREEN,
    "CLAIM": ORANGE,
    "REPORTED": BLUE,
    "PENDING": PURPLE,
    "FORECAST": OLIVE,
}

# --------------------------------------------------------------------------
# A small 5x7 bitmap font, drawn from scratch.  Each glyph is 7 rows of
# 5 characters, '1' = ink, '0' = blank.  Lowercase letters sit on the
# same 7-row grid.
# --------------------------------------------------------------------------
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "a": ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    "b": ("10000", "10000", "11110", "10001", "10001", "10001", "11110"),
    "c": ("00000", "00000", "01110", "10001", "10000", "10001", "01110"),
    "d": ("00001", "00001", "01111", "10001", "10001", "10001", "01111"),
    "e": ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    "f": ("00110", "01001", "01000", "11110", "01000", "01000", "01000"),
    "g": ("00000", "01111", "10001", "10001", "01111", "00001", "01110"),
    "h": ("10000", "10000", "11110", "10001", "10001", "10001", "10001"),
    "i": ("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    "j": ("00010", "00000", "00110", "00010", "00010", "10010", "01100"),
    "k": ("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    "l": ("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    "m": ("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    "n": ("00000", "00000", "11110", "10001", "10001", "10001", "10001"),
    "o": ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    "p": ("00000", "11110", "10001", "10001", "11110", "10000", "10000"),
    "q": ("00000", "01111", "10001", "10001", "01111", "00001", "00001"),
    "r": ("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    "s": ("00000", "00000", "01111", "10000", "01110", "00001", "11110"),
    "t": ("01000", "01000", "11110", "01000", "01000", "01000", "00110"),
    "u": ("00000", "00000", "10001", "10001", "10001", "10011", "01101"),
    "v": ("00000", "00000", "10001", "10001", "10001", "01010", "00100"),
    "w": ("00000", "00000", "10001", "10101", "10101", "10101", "01010"),
    "x": ("00000", "00000", "10001", "01010", "00100", "01010", "10001"),
    "y": ("00000", "00000", "10001", "10001", "01111", "00001", "01110"),
    "z": ("00000", "00000", "11111", "00010", "00100", "01000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00010", "00100", "00000", "00100"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '"': ("01010", "01010", "01010", "00000", "00000", "00000", "00000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "$": ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    "#": ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
    "@": ("01110", "10001", "10111", "10101", "10110", "10000", "01110"),
    "*": ("00000", "00100", "10101", "01110", "10101", "00100", "00000"),
    "<": ("00010", "00100", "01000", "10000", "01000", "00100", "00010"),
    ">": ("01000", "00100", "00010", "00001", "00010", "00100", "01000"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    "[": ("01110", "01000", "01000", "01000", "01000", "01000", "01110"),
    "]": ("01110", "00010", "00010", "00010", "00010", "00010", "01110"),
    "~": ("00000", "00000", "01001", "10110", "00000", "00000", "00000"),
    "\u00b0": ("01100", "10010", "01100", "00000", "00000", "00000", "00000"),
    "\u2022": ("00000", "01110", "11111", "11111", "01110", "00000", "00000"),
    "\u00b7": ("00000", "00000", "00000", "01100", "01100", "00000", "00000"),
    "\u00d7": ("00000", "10001", "01010", "00100", "01010", "10001", "00000"),
    "\u2014": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "?": ("01110", "10001", "00001", "00010", "00100", "00000", "00100"),
}

# Normalise a few punctuation marks to glyphs we have.
NORMALISE = {
    "\u2013": "-", "\u2019": "'", "\u2018": "'", "\u201c": '"',
    "\u201d": '"', "\u00e9": "e", "\u00ed": "i", "\u00f3": "o",
}


def clean(text):
    return "".join(NORMALISE.get(ch, ch) for ch in text)


# --------------------------------------------------------------------------
# Canvas: a flat RGB bytearray with fast rectangle fills.
# --------------------------------------------------------------------------
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.buf = bytearray(bytes(bg) * (w * h))

    def rect(self, x, y, w, h, color):
        """Fill an axis-aligned rectangle (clipped to the canvas)."""
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        stride = self.w * 3
        for yy in range(y0, y1):
            o = yy * stride + x0 * 3
            self.buf[o:o + len(row)] = row

    def hline(self, x, y, w, color):
        self.rect(x, y, w, 1, color)

    def vline(self, x, y, h, color):
        self.rect(x, y, 1, h, color)

    def circle(self, cx, cy, r, color):
        """Filled circle, drawn row by row."""
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.rect(cx - dx, cy + dy, 2 * dx + 1, 1, color)

    def poly(self, pts, color):
        """Filled polygon via a scanline fill."""
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                x0 = int(xs[i])
                x1 = int(xs[i + 1])
                self.rect(x0, y, x1 - x0 + 1, 1, color)

    def gradient_rows(self, y0, y1, stops):
        """Vertical gradient.  stops = [(fraction, (r,g,b)), ...] sorted."""
        span = y1 - y0
        for y in range(y0, y1):
            f = (y - y0) / max(1, span)
            for i in range(len(stops) - 1):
                f0, c0 = stops[i]
                f1, c1 = stops[i + 1]
                if f0 <= f <= f1:
                    t = 0.0 if f1 == f0 else (f - f0) / (f1 - f0)
                    col = tuple(int(c0[k] + (c1[k] - c0[k]) * t)
                                for k in range(3))
                    break
            else:
                col = stops[-1][1]
            self.rect(0, y, self.w, 1, col)

    def vgrad_rect(self, x, y, w, h, stops):
        """Vertical gradient inside one rectangle (x, y, w, h)."""
        for yy in range(y, y + h):
            f = (yy - y) / max(1, h - 1)
            for i in range(len(stops) - 1):
                f0, c0 = stops[i]
                f1, c1 = stops[i + 1]
                if f0 <= f <= f1:
                    t = 0.0 if f1 == f0 else (f - f0) / (f1 - f0)
                    col = tuple(int(c0[k] + (c1[k] - c0[k]) * t)
                                for k in range(3))
                    break
            else:
                col = stops[-1][1]
            self.rect(x, yy, w, 1, col)


# --------------------------------------------------------------------------
# Text: measure, wrap and draw with the bitmap font.
# --------------------------------------------------------------------------
def text_width(s, scale):
    return len(s) * 6 * scale


def draw_text(cv, x, y, s, scale, color, bold=False):
    """Draw text; returns the x just past the last character."""
    s = clean(s)
    shift = 1 if bold else 0
    for ch in s:
        g = FONT.get(ch, FONT["?"])
        for r in range(7):
            row = g[r]
            for c in range(5):
                if row[c] == "1":
                    cv.rect(x + c * scale, y + r * scale, scale, scale, color)
                    if shift:
                        cv.rect(x + c * scale + shift, y + r * scale,
                                scale, scale, color)
        x += 6 * scale
    return x


def draw_centred(cv, cx, y, s, scale, color, bold=False):
    draw_text(cv, cx - text_width(s, scale) // 2, y, s, scale, color, bold)


def wrap(s, max_w, scale):
    """Word-wrap to lines no wider than max_w pixels."""
    s = clean(s)
    lines = []
    cur = ""
    for word in s.split(" "):
        trial = word if not cur else cur + " " + word
        if text_width(trial, scale) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_wrapped(cv, x, y, s, max_w, scale, color, bold=False, leading=None):
    """Draw wrapped text; returns the y just below the last line."""
    if leading is None:
        leading = 7 * scale + 6
    for line in wrap(s, max_w, scale):
        draw_text(cv, x, y, line, scale, color, bold)
        y += leading
    return y


def draw_label_tag(cv, x, y, label):
    """Small coloured tag with the label word in white, right-aligned at x."""
    col = LABEL_COLOURS[label]
    w = text_width(label, 2) + 16
    cv.rect(x - w, y, w, 22, col)
    draw_text(cv, x - w + 8, y + 4, label, 2, WHITE, bold=True)
    return w


# --------------------------------------------------------------------------
# The day's stories.  (headline, detail, label)
# --------------------------------------------------------------------------
TOP_STORIES = [
    ("MORE STRIKES AT DUSK",
     "Ballistic missiles hit central Kyiv: 2 killed, 8 hurt.",
     "CONFIRMED"),
    ("UN COUNTS THE COST",
     "33 killed, 217 hurt in Kyiv, Kharkiv, Zaporizhzhia.",
     "CONFIRMED"),
    ("FRANCE: UN MEETING",
     "Paris calls an emergency Security Council session.",
     "CONFIRMED"),
]

COLUMNS = [
    ("EUROPE & AFRICA", [
        ("ITALY GRINDS TO A HALT",
         "General strike halts planes, trains and motorways for a day.",
         "CONFIRMED"),
        ("LAGARDE TO LEAD THE WEF",
         "Outgoing ECB chief elected World Economic Forum chair.",
         "CONFIRMED"),
        ("EU HITS CHINA WITH DUTIES",
         "Anti-subsidy tariffs on Chinese tyres and thermal paper.",
         "CONFIRMED"),
        ("A 'NEW LOW', SAY UK, FRANCE",
         "Russia claims a leaked Burnham-Macron call; both deny it.",
         "CLAIM"),
        ("UK PENSION SITES BACK UP",
         "State pension and child maintenance sites return after cyber-attack.",
         "CONFIRMED"),
        ("RUSSIAN MISSILES HIT POLAND",
         "Two cruise missiles and a jet drone fell on Polish soil.",
         "CONFIRMED"),
        ("BLAST AT NUCLEAR CENTRE",
         "Five killed in an explosion at Russia's Sarov research centre.",
         "REPORTED"),
        ("WARRANT FOR EX-PRESIDENT",
         "Madagascar court seeks Andry Rajoelina on terror-financing charges.",
         "CONFIRMED"),
        ("MOZAMBIQUE DEBT TALKS",
         "Paris Club debt-relief negotiations reach an advanced stage.",
         "CONFIRMED"),
        ("CELINE DION BACK IN BRITAIN",
         "Singer announces first UK concerts in eight years.",
         "CONFIRMED"),
    ]),
    ("ASIA-PACIFIC", [
        ("KIM BACK FROM CHINA",
         "North Korea's leader ends first state visit to Beijing.",
         "CONFIRMED"),
        ("SPICEJET GROUNDED",
         "India orders cash-strapped airline to suspend flights for days.",
         "REPORTED"),
        ("SYDNEY SWELTERS AT 42\u00b0C",
         "First big heatwave of summer; total fire bans across NSW.",
         "CONFIRMED"),
        ("WOOLWORTHS HACKED",
         "Database of about 14m customers breached; cards not taken.",
         "CONFIRMED"),
        ("MONASH IVF DATA BREACH",
         "Health and treatment data of patients exposed in hack.",
         "CONFIRMED"),
        ("PAPUA RIOTS: 62 DEAD",
         "Police say at least 62 killed, most of them civilians.",
         "CONFIRMED"),
        ("ABBY CHOI MURDER VERDICT",
         "Ex-husband and in-laws found guilty of murder in Hong Kong.",
         "CONFIRMED"),
        ("VERSTAPPEN TOPS PRACTICE",
         "Fastest in first practice at the Abu Dhabi Grand Prix.",
         "CONFIRMED"),
        ("STARLINK CLEARED IN INDIA",
         "Musk's satellite firm says it met India's security norms.",
         "REPORTED"),
    ]),
    ("AMERICAS & MARKETS", [
        ("GONZALEZ RETURNS HOME",
         "Venezuela's election winner ends 27 months of exile in Spain.",
         "CONFIRMED"),
        ("TRUMP: PUTIN TO SKIP G20",
         "US president says Putin will miss the Florida summit; Lavrov to go.",
         "CONFIRMED"),
        ("BOLTON JAILED FOR 6 MONTHS",
         "Ex-Trump adviser sentenced over mishandled classified material.",
         "CONFIRMED"),
        ("TRUMP PARDONS BILLIE HOLIDAY",
         "Jazz legend pardoned nearly 80 years after drug conviction.",
         "CONFIRMED"),
        ("FORT HOOD EXECUTION SET",
         "Supreme Court will not stop Saturday execution of Nidal Hasan.",
         "PENDING"),
        ("NEW YORK BANS FAST E-BIKES",
         "City council votes to ban e-bikes above 25 mph after fatal crashes.",
         "CONFIRMED"),
        ("WALL ST TO TRADE ALL NIGHT",
         "US markets move to launch round-the-clock share trading.",
         "CONFIRMED"),
        ("FED HIKE EXPECTED NEXT WEEK",
         "Markets price a quarter-point rise at the Dec 9 meeting.",
         "FORECAST"),
        ("NVIDIA SHARES TUMBLE",
         "Trump defends Huang after Senate grilling over smuggled chips.",
         "CONFIRMED"),
    ]),
]

NUMBERS = [
    ("14", "KILLED IN KYIV, 2-3 DEC"),
    ("33", "KILLED IN 3 DAYS (UN)"),
    ("-6,000", "US JOBS, NOVEMBER"),
    ("-5.01%", "KOSPI FALL"),
    ("14m", "WOOLWORTHS RECORDS"),
    ("42\u00b0C", "SYDNEY HEAT"),
]

LEGEND = [
    ("CONFIRMED", "Verified by two or more sources, or by an official record."),
    ("CLAIM", "One side's assertion; not independently verified."),
    ("REPORTED", "Reported by a named source; not yet confirmed."),
    ("PENDING", "The outcome is still to come."),
    ("FORECAST", "Expected, not yet happened."),
]

DATE_CHECK = [
    "Buffett died 2 Dec \u2014 not 4 Dec, so not listed.",
    "Huang grilled by Senate 3 Dec; only 4 Dec fallout listed.",
    "Gonzalez landed 3 Dec evening; the return was reported 4 Dec.",
    "Kim's China visit was 1-3 Dec; wrap-up reported 4 Dec.",
    "Sarov blast was Thu evening; first reported 4 Dec.",
    "WSJ OpenAI report 2 Dec; the KOSPI fall it drove was 4 Dec.",
]

MARGIN = 24
CONTENT_W = W - 2 * MARGIN  # 1952


# --------------------------------------------------------------------------
# Sections
# --------------------------------------------------------------------------
def draw_masthead(cv):
    # A small globe at the left of the masthead, a dawn emblem at the right.
    cv.circle(190, 78, 46, NAVY)
    cv.circle(190, 78, 42, (196, 214, 232))
    cv.rect(148, 76, 84, 3, NAVY)
    cv.rect(188, 36, 3, 84, NAVY)
    cv.circle(176, 62, 8, (90, 140, 90))
    cv.circle(204, 92, 6, (90, 140, 90))
    cv.circle(1810, 78, 46, NAVY)
    cv.circle(1810, 78, 42, (244, 172, 96))
    cv.circle(1810, 88, 26, (255, 214, 130))
    for k in range(7):
        ang = math.radians(-160 + k * 26)
        ex = 1810 + int(58 * math.cos(ang))
        ey = 88 + int(58 * math.sin(ang))
        cv.rect(ex - 2, ey - 2, 4, 4, GOLD)
    cv.rect(1768, 96, 84, 6, NAVY)
    draw_centred(cv, W // 2, 24, "THE DAILY WORLD", 14, INK, bold=True)
    cv.rect(MARGIN, 132, CONTENT_W, 4, GOLD)
    draw_text(cv, MARGIN, 146, "FRIDAY 4 DECEMBER 2026", 4, NAVY, bold=True)
    right = "38 STORIES \u00b7 ONE DAY"
    draw_text(cv, W - MARGIN - text_width(right, 4), 146, right, 4, NAVY,
              bold=True)
    cv.rect(MARGIN, 176, CONTENT_W, 3, NAVY)


def draw_hero(cv):
    """Dawn over Kyiv: gradient sky, rising sun, skyline, smoke, birds."""
    y0, y1 = 186, 470
    cv.gradient_rows(y0, y1, [
        (0.0, (24, 32, 78)),
        (0.18, (48, 40, 88)),
        (0.36, (84, 54, 96)),
        (0.52, (128, 66, 92)),
        (0.66, (168, 82, 82)),
        (0.80, (200, 104, 72)),
        (0.90, (226, 140, 84)),
        (1.0, (244, 172, 96)),
    ])
    # Sun with a wide halo and a layered glow, low on the horizon.
    cv.circle(1500, 452, 190, (245, 140, 90))
    cv.circle(1500, 452, 172, (250, 150, 88))
    cv.circle(1500, 452, 150, (255, 170, 100))
    cv.circle(1500, 452, 128, (255, 184, 108))
    cv.circle(1500, 452, 108, (255, 196, 116))
    cv.circle(1500, 452, 72, (255, 214, 130))
    cv.circle(1500, 452, 48, (255, 232, 170))
    # Early stars fading into the dawn sky (fixed-seed, deterministic).
    seed = 1234567
    for si in range(300):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        sx = 30 + seed % 1940
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        sy = 192 + seed % 110
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        sz = 2 + seed % 2
        cv.rect(sx, sy, sz, sz, (235, 225, 200))
        if si % 7 == 0:
            cv.rect(sx - 3, sy, sz + 6, 1, (235, 225, 200))
            cv.rect(sx, sy - 3, 1, sz + 6, (235, 225, 200))
    # Layered dawn clouds with shaded undersides, painted in three tones.
    for cx, cy, cw in ((200, 280, 280), (600, 260, 240), (1050, 270, 300),
                       (1500, 260, 260), (1850, 280, 220), (750, 340, 220),
                       (1650, 350, 200), (500, 352, 200), (1400, 342, 240),
                       (100, 362, 180)):
        cv.circle(cx, cy, cw // 4, (232, 170, 150))
        cv.circle(cx - cw // 4, cy + 8, cw // 5, (232, 170, 150))
        cv.circle(cx + cw // 4, cy + 8, cw // 5, (232, 170, 150))
        cv.circle(cx - cw // 3, cy - 6, cw // 6, (240, 190, 170))
        cv.circle(cx + cw // 3, cy - 4, cw // 7, (244, 200, 160))
        cv.circle(cx + cw // 5, cy + 2, cw // 8, (210, 180, 190))
        cv.rect(cx - cw // 2, cy + 6, cw, cw // 6, (196, 130, 130))
        cv.rect(cx - cw // 2, cy + 6 + cw // 6, cw, 3, (170, 105, 115))
    # Small distant cloud puffs high in the sky.
    for px, py, pr in ((360, 210, 18), (520, 226, 14), (760, 208, 20),
                       (980, 222, 15), (1180, 206, 17), (1420, 224, 14),
                       (1640, 210, 19), (1800, 228, 13), (240, 232, 12),
                       (660, 300, 16), (1120, 306, 13), (1560, 312, 15)):
        cv.circle(px, py, pr, (236, 182, 158))
        cv.circle(px + pr, py + 3, pr * 2 // 3, (236, 182, 158))
        cv.rect(px - pr, py + 2, pr * 2, pr // 2, (204, 146, 142))
    # Birds.
    for bx, by in ((620, 250), (700, 232), (790, 262), (880, 240),
                   (1150, 250), (1240, 232), (1330, 262), (1420, 240),
                   (1600, 255), (1700, 238), (300, 280), (420, 260),
                   (980, 230), (1560, 250), (1800, 240), (520, 240),
                   (1500, 270), (360, 300), (900, 300), (1350, 290)):
        for i in range(10):
            cv.rect(bx + i, by + i // 2, 2, 2, DARK)
            cv.rect(bx + 20 - i, by + i // 2, 2, 2, DARK)
    # Skyline silhouette: a taller, fainter back row, then the main front row.
    back_heights = [60, 95, 55, 110, 70, 120, 58, 90, 64, 108, 56, 85,
                    64, 100, 60, 105, 68, 92, 62, 110, 56, 88, 66, 80]
    back_widths = [80, 60, 90, 70, 60, 80, 70, 60, 90, 70, 60, 80,
                   70, 60, 90, 70, 60, 80, 70, 60, 90, 70, 60, 80]
    bx = -30
    for bhgt, bwd in zip(back_heights, back_widths):
        cv.rect(bx, y1 - bhgt, bwd, bhgt, (58, 60, 110))
        for fy in range(y1 - bhgt + 10, y1 - 4, 10):
            cv.rect(bx, fy, bwd, 1, (74, 76, 128))
        for wy in range(y1 - bhgt + 10, y1 - 8, 18):
            for wx in range(bx + 8, bx + bwd - 8, 18):
                if (wx * 5 + wy * 11) % 11 < 2:
                    cv.rect(wx, wy, 4, 6, (120, 140, 180))
        bx += bwd
        if bx >= W:
            break
    heights = [62, 92, 52, 112, 72, 132, 56, 96, 62, 122, 52, 86,
               62, 102, 56, 116, 72, 96, 62, 112, 52, 92, 66, 82]
    widths = [70, 50, 80, 60, 90, 60, 70, 80, 60, 90, 70, 60,
              80, 70, 60, 90, 70, 80, 60, 90, 70, 80, 70, 60]
    x = 0
    tops = []
    facades = [(16, 24, 46), (46, 28, 34), (52, 36, 28), (30, 40, 52),
               (40, 36, 52)]
    roofs = [(40, 48, 80), (72, 48, 56), (80, 58, 46), (52, 64, 84),
             (64, 58, 84)]
    for bi, (hgt, wd) in enumerate(zip(heights, widths)):
        cv.rect(x, y1 - hgt, wd, hgt, facades[bi % 5])
        cv.rect(x, y1 - hgt, wd, 4, roofs[bi % 5])
        tops.append((x + wd // 2, y1 - hgt))
        # Brickwork: horizontal mortar courses with staggered verticals.
        bc = tuple(min(255, c + 14) for c in facades[bi % 5])
        row = 0
        for fy in range(y1 - hgt + 8, y1 - 4, 8):
            cv.rect(x, fy, wd, 1, bc)
            off = 8 if row % 2 == 0 else 0
            for vx in range(x + off, x + wd - 2, 16):
                cv.rect(vx, fy, 1, 8, bc)
            row += 1
        # Floor lines across each facade.
        for fy in range(y1 - hgt + 14, y1 - 4, 16):
            cv.rect(x, fy, wd, 1, (38, 44, 74))
        # Rooftop variety: a beacon antenna, a water tower, a chimney.
        if bi % 4 == 0:
            cv.rect(x + wd // 2 - 2, y1 - hgt - 26, 4, 26, DARK)
            cv.circle(x + wd // 2, y1 - hgt - 28, 4, (255, 120, 70))
        elif bi % 4 == 2:
            cv.rect(x + wd // 2 - 10, y1 - hgt - 14, 20, 14, DARK)
            cv.poly([(x + wd // 2 - 12, y1 - hgt - 14),
                     (x + wd // 2 + 12, y1 - hgt - 14),
                     (x + wd // 2, y1 - hgt - 30)], DARK)
        if bi % 5 == 1:
            cv.rect(x + wd - 16, y1 - hgt - 12, 8, 12, DARK)
        # Lit windows: a denser deterministic pattern across every facade.
        for wy in range(y1 - hgt + 12, y1 - 10, 12):
            for wx in range(x + 8, x + wd - 8, 10):
                if (wx * 7 + wy * 13 + bi * 5) % 7 < 3:
                    cv.rect(wx, wy, 6, 8, (255, 196, 110))
                elif (wx * 7 + wy * 13 + bi * 5) % 7 == 3:
                    cv.rect(wx, wy, 6, 8, (140, 160, 200))
        x += wd
        if x >= W:
            break
    # A domed church and a spired tower among the rooftops.
    cv.circle(465, 396, 42, DARK)
    cv.rect(423, 396, 84, 74, DARK)
    # Gilded dome highlight and lit church windows.
    cv.circle(452, 382, 16, (212, 164, 80))
    cv.circle(452, 382, 8, (240, 200, 120))
    for wx in (438, 458, 478):
        cv.rect(wx, 420, 6, 18, (255, 196, 110))
    # A gold cross crowning the dome, and brick courses on the church.
    cv.rect(463, 340, 4, 18, GOLD)
    cv.rect(455, 346, 20, 4, GOLD)
    for by in range(404, 468, 12):
        cv.rect(423, by, 84, 1, (38, 44, 74))
    cv.poly([(1180, 470), (1210, 330), (1240, 470)], DARK)
    cv.rect(1206, 300, 8, 34, DARK)
    # Spire highlight and a lit slit window.
    cv.rect(1212, 340, 3, 100, (90, 100, 140))
    cv.rect(1208, 400, 4, 26, (255, 196, 110))
    # Riverside trees and a row of mourners' candles along the bank.
    for tx in (60, 200, 380, 620, 760, 880, 1080, 1240, 1420, 1500,
               1640, 1760, 1880, 1940):
        cv.rect(tx, 424, 4, 26, (10, 16, 34))
        cv.circle(tx + 2, 412, 16, (14, 22, 42))
        cv.circle(tx - 10, 420, 10, (14, 22, 42))
        cv.circle(tx + 14, 420, 10, (14, 22, 42))
    for cx in range(40, W - 20, 26):
        if any(abs(cx - fx) < 44 for fx in (330, 980, 1560)):
            continue
        cv.rect(cx, 434, 4, 14, (230, 220, 200))
        cv.circle(cx + 2, 430, 4, (255, 196, 110))
        cv.circle(cx + 2, 430, 2, (255, 230, 160))
    # A river in the foreground: dark water with dawn reflections.
    cv.rect(0, 448, W, 22, (24, 34, 66))
    cv.rect(0, 448, W, 2, (120, 110, 150))
    for rx in range(60, W, 90):
        cv.rect(rx, 454, 46, 2, (255, 180, 100))
        cv.rect(rx + 12, 460, 30, 2, (255, 150, 80))
    for rx in range(20, W, 70):
        cv.rect(rx, 466, 34, 2, (150, 150, 190))
        cv.rect(rx + 30, 458, 22, 1, (200, 190, 220))
    # The sun's reflection path on the water, widening towards us.
    for ry in range(450, 470, 4):
        wdt = 60 + (ry - 450) * 6
        cv.rect(1500 - wdt // 2, ry, wdt, 2, (255, 196, 120))
    # Smoke rising from five struck buildings, soft-edged and layered.
    for sx, sy in ((330, 358), (640, 366), (980, 348), (1300, 362),
                   (1560, 374)):
        for i, r in enumerate((10, 13, 16, 20, 24)):
            cx = sx + i * 10 - 20 + (i % 2) * 8
            cy = sy - i * 24
            cv.circle(cx, cy, r + 5, (198, 182, 178))
            cv.circle(cx, cy, r, (178, 162, 158))
            cv.circle(cx - r // 3, cy - r // 3, r // 2, (190, 174, 170))
    # Small fires at the rooftops, with glow and rising spark trails.
    for fx in (330, 980, 1560):
        cv.circle(fx, 462, 26, (200, 90, 40))
        cv.circle(fx, 462, 18, (255, 120, 50))
        cv.circle(fx, 462, 12, (255, 150, 60))
        cv.circle(fx, 462, 6, (255, 210, 90))
        for j in range(8):
            ex = fx + (j * 13 % 40) - 20
            ey = 440 - j * 10
            col = (255, 180, 80) if j % 2 == 0 else (255, 220, 140)
            cv.circle(ex, ey, 3, col)
        # Burning windows on the struck building.
        for k in range(10):
            wx = fx + (k * 17 % 56) - 28
            wy = 400 + (k * 11 % 44)
            cv.rect(wx, wy, 6, 8, (255, 140, 60))
    # Headline band across the bottom of the hero.
    cv.rect(0, 470, W, 110, DARK)
    cv.rect(0, 470, W, 4, GOLD)
    draw_text(cv, MARGIN, 488, "KYIV MOURNS", 11, WHITE, bold=True)
    draw_text(cv, MARGIN, 488 + 11 * 7 + 14,
              "A day of mourning as 14 are killed in two days of Russian strikes",
              4, (232, 226, 210))
    draw_label_tag(cv, W - MARGIN, 488, "CONFIRMED")


def draw_top_stories(cv):
    y0, h = 592, 124
    col_w = 640
    for i, (head, detail, label) in enumerate(TOP_STORIES):
        x = MARGIN + i * (col_w + 16)
        cv.rect(x, y0, col_w, h, WHITE)
        cv.rect(x, y0, col_w, 3, NAVY)
        cv.rect(x, y0, 3, h, NAVY)
        cv.rect(x + col_w - 3, y0, 3, h, NAVY)
        cv.rect(x, y0 + h - 3, col_w, 3, NAVY)
        draw_text(cv, x + 16, y0 + 14, head, 4, NAVY, bold=True)
        draw_label_tag(cv, x + col_w - 14, y0 + 12, label)
        draw_wrapped(cv, x + 16, y0 + 52, detail, col_w - 32, 3, INK)


def draw_hormuz_map(cv, x, y, w, h):
    """Schematic map panel: Iran above, the strait, Oman below."""
    cv.rect(x, y, w, h, WHITE)
    cv.rect(x, y, w, 3, NAVY)
    cv.rect(x, y, 3, h, NAVY)
    cv.rect(x + w - 3, y, 3, h, NAVY)
    cv.rect(x, y + h - 3, w, 3, NAVY)
    draw_text(cv, x + 16, y + 12, "THE STRAIT OF HORMUZ", 4, NAVY, bold=True)
    mx0, mx1 = x + 16, x + w - 16
    my0, my1 = y + 48, y + 118
    cv.rect(mx0, my0, mx1 - mx0, my1 - my0, TAN)
    # The strait: a shaded blue band between the two shores.
    cv.vgrad_rect(mx0, my0 + 26, mx1 - mx0, 22,
                  [(0.0, (84, 132, 178)), (1.0, (44, 88, 138))])
    # Wavy coastlines: sand coves jutting into the strait on both shores.
    for wx in range(mx0 + 40, mx1 - 40, 70):
        cv.circle(wx, my0 + 26, 12, TAN)
        cv.circle(wx + 35, my0 + 48, 10, TAN)
    # Wave lines across the strait.
    for wx in range(mx0 + 24, mx1 - 24, 44):
        cv.rect(wx, my0 + 32, 26, 2, (190, 215, 235))
        cv.rect(wx + 12, my0 + 42, 20, 2, (170, 198, 222))
        cv.rect(wx + 6, my0 + 37, 18, 2, (180, 205, 228))
    draw_text(cv, mx0 + 8, my0 + 4, "IRAN", 3, (90, 70, 40), bold=True)
    draw_text(cv, mx0 + 8, my0 + 52, "OMAN", 3, (90, 70, 40), bold=True)
    # Two drone interceptions marked on the strait, labels on dark chips.
    for dx, lab in ((mx0 + 210, "1st: 29 NOV"), (mx0 + 560, "2nd: 3 DEC")):
        cv.circle(dx, my0 + 37, 9, RED)
        cv.circle(dx, my0 + 37, 4, WHITE)
        cv.rect(dx + 10, my0 + 28, text_width(lab, 2) + 10, 20,
                (36, 78, 128))
        draw_text(cv, dx + 15, my0 + 31, lab, 2, WHITE, bold=True)
    # A small tanker crossing the strait, with a wake.
    tx0, ty0 = mx0 + 740, my0 + 30
    cv.rect(tx0, ty0 + 6, 110, 8, (40, 40, 46))
    cv.rect(tx0 + 70, ty0, 18, 8, (200, 60, 50))
    cv.rect(tx0 + 20, ty0 - 4, 30, 10, (230, 225, 210))
    for wx in range(tx0 - 30, tx0 + 130, 26):
        cv.rect(wx, ty0 + 16, 16, 2, (210, 228, 240))
    # A small compass rose on the Omani shore.
    ccx, ccy = mx1 - 46, my0 + 56
    cv.circle(ccx, ccy, 13, (90, 70, 40))
    cv.circle(ccx, ccy, 10, TAN)
    cv.poly([(ccx, ccy - 9), (ccx - 3, ccy + 3), (ccx + 3, ccy + 3)], RED)
    cv.poly([(ccx, ccy + 9), (ccx - 3, ccy - 3), (ccx + 3, ccy - 3)],
            (90, 70, 40))
    # Captions: the two Hormuz stories, each with its label tag.
    cy = y + 128
    draw_label_tag(cv, x + w - 16, cy, "CLAIM")
    draw_text(cv, x + 16, cy + 3,
              "US destroys 2nd Iranian mine-laying sea drone this week.",
              2, INK, bold=True)
    cy += 26
    draw_label_tag(cv, x + w - 16, cy, "CLAIM")
    draw_text(cv, x + 16, cy + 3,
              "IRGC: three tankers hit mines near the strait since Thu night.",
              2, INK, bold=True)


def draw_markets(cv, x, y, w, h):
    """Markets panel: falling-bars chart plus RBI and US jobs stories."""
    cv.rect(x, y, w, h, WHITE)
    cv.rect(x, y, w, 3, NAVY)
    cv.rect(x, y, 3, h, NAVY)
    cv.rect(x + w - 3, y, 3, h, NAVY)
    cv.rect(x, y + h - 3, w, 3, NAVY)
    draw_text(cv, x + 16, y + 12, "MARKETS: AI FEARS HIT STOCKS", 4, NAVY,
              bold=True)
    # Bars hanging below a zero line: KOSPI, KOSDAQ, Bitcoin, Gold.
    bars = [("KOSPI", "-5.01%", 5.01), ("KOSDAQ", "-5.92%", 5.92),
            ("BITCOIN", "-12%", 12.0), ("GOLD", "-2.4%", 2.4)]
    chart_x = x + 20
    zero_y = y + 62
    # Faint dotted grid across the chart area.
    for gx in range(chart_x + 6, chart_x + 420, 14):
        for gy in range(y + 52, zero_y + 76, 14):
            cv.rect(gx, gy, 2, 2, (228, 228, 224))
    # Horizontal gridlines.
    for gi in (24, 48, 72):
        cv.rect(chart_x, zero_y + gi, 420, 1, (200, 200, 198))
    cv.rect(chart_x, zero_y, 420, 3, INK)
    bw, gap = 84, 24
    for i, (name, val, mag) in enumerate(bars):
        bx = chart_x + i * (bw + gap)
        bh = int(mag / 12.0 * 72)
        cv.vgrad_rect(bx, zero_y + 3, bw, bh,
                      [(0.0, (196, 60, 50)), (1.0, (128, 24, 24))])
        cv.rect(bx, zero_y + 3, bw, 2, (220, 90, 70))
        draw_text(cv, bx, zero_y + 3 + bh + 8, val, 2, RED, bold=True)
        draw_text(cv, bx, zero_y + 3 + bh + 26, name, 2, INK)
    # Right-hand text stories: RBI and US jobs.
    tx = x + 480
    draw_text(cv, tx, y + 52, "RBI RATE NOW 6.00%", 3, INK, bold=True)
    draw_wrapped(cv, tx, y + 82,
                 "India hikes repo rate 50bp as inflation tops tolerance.",
                 w - 496, 2, INK)
    draw_text(cv, tx, y + 128, "US JOBS FALL 6,000", 3, INK, bold=True)
    draw_wrapped(cv, tx, y + 158,
                 "November payrolls shrink; jobless rate dips to 4.0%.",
                 w - 496, 2, INK)
    draw_label_tag(cv, x + w - 16, y + 48, "CONFIRMED")
    draw_label_tag(cv, x + w - 16, y + 124, "CONFIRMED")


def draw_columns(cv):
    # A thin ornamented divider between the panels and the columns.
    cv.rect(MARGIN, 931, CONTENT_W, 1, (200, 192, 176))
    cv.poly([(W // 2, 926), (W // 2 + 6, 931), (W // 2, 936),
             (W // 2 - 6, 931)], GOLD)
    y0 = 976
    col_w = 640
    for ci, (title, stories) in enumerate(COLUMNS):
        x = MARGIN + ci * (col_w + 16)
        cv.rect(x, 938, col_w, 32, NAVY)
        cv.rect(x, 938, col_w, 2, (70, 100, 150))
        draw_text(cv, x + 14, 944, title, 4, WHITE, bold=True)
        cv.rect(x, 970, col_w, 3, GOLD)
        y = y0
        for head, detail, label in stories:
            draw_label_tag(cv, x + col_w, y, label)
            draw_text(cv, x, y + 2, head, 3, INK, bold=True)
            lines = wrap(detail, col_w, 2)
            ly = y + 30
            for line in lines[:2]:
                draw_text(cv, x, ly, line, 2, (60, 60, 60))
                ly += 18
            y = ly + 8
        # Thin rule under each column.
        cv.rect(x, y0 + 712, col_w, 2, (200, 192, 176))
        # Where a column ends early, fill the gap with a mini skyline.
        if y <= 1648:
            mh = [18, 30, 14, 36, 22, 40, 16, 28, 20, 34, 14, 26]
            mw = [52, 44, 58, 48, 62, 46, 56, 50, 60, 44, 58, 52]
            mx = x
            for mi, (mhh, mww) in enumerate(zip(mh, mw)):
                cv.rect(mx, 1686 - mhh, mww, mhh, DARK)
                for wy in range(1686 - mhh + 6, 1682, 8):
                    for wx in range(mx + 5, mx + mww - 5, 10):
                        if (wx * 3 + wy * 5 + mi) % 5 < 2:
                            cv.rect(wx, wy, 3, 4, (255, 196, 110))
                mx += mww
                if mx >= x + col_w:
                    break
            cv.circle(x + col_w - 60, y + 14, 9, (255, 190, 110))
            cv.circle(x + col_w - 60, y + 14, 5, (255, 214, 130))


def draw_numbers(cv):
    y0 = 1698
    cv.rect(MARGIN, y0, CONTENT_W, 88, (232, 224, 206))
    cv.rect(MARGIN, y0, CONTENT_W, 3, NAVY)
    cell = CONTENT_W // 6
    for i in range(6):
        if i % 2 == 0:
            cv.rect(MARGIN + i * cell, y0 + 3, cell, 82, (240, 234, 220))
    cv.rect(MARGIN, y0 + 85, CONTENT_W, 3, GOLD)
    for i, (num, lab) in enumerate(NUMBERS):
        x = MARGIN + i * cell
        draw_centred(cv, x + cell // 2, y0 + 12, num, 6, RED, bold=True)
        draw_centred(cv, x + cell // 2, y0 + 58, lab, 2, INK)
        sparks = [(4, 7, 5, 9, 6), (6, 4, 8, 5, 7), (3, 6, 9, 4, 8),
                  (8, 5, 6, 9, 4), (5, 9, 4, 7, 6), (7, 4, 6, 8, 5)][i]
        sx0 = x + cell // 2 - 23
        for j, sh in enumerate(sparks):
            cv.rect(sx0 + j * 10, y0 + 84 - sh, 6, sh, (150, 120, 80))
        if i:
            cv.vline(x, y0 + 10, 68, (200, 192, 176))


def draw_legend_and_datecheck(cv):
    y0 = 1796
    h = 200
    # Legend, left.
    lx, lw = MARGIN, 940
    cv.rect(lx, y0, lw, h, WHITE)
    cv.rect(lx, y0, lw, 3, NAVY)
    cv.rect(lx, y0, 3, h, NAVY)
    cv.rect(lx + lw - 3, y0, 3, h, NAVY)
    cv.rect(lx, y0 + h - 3, lw, 3, NAVY)
    draw_text(cv, lx + 16, y0 + 12, "HOW WE LABEL EVERY STORY", 4, NAVY,
              bold=True)
    cv.rect(lx + 8, y0 + 8, lw - 16, 1, (200, 200, 198))
    cv.rect(lx + 8, y0 + h - 9, lw - 16, 1, (200, 200, 198))
    cv.rect(lx + 8, y0 + 8, 1, h - 16, (200, 200, 198))
    cv.rect(lx + lw - 9, y0 + 8, 1, h - 16, (200, 200, 198))
    ly = y0 + 48
    for label, expl in LEGEND:
        draw_text(cv, lx + 16, ly, label, 3, LABEL_COLOURS[label], bold=True)
        draw_text(cv, lx + 16 + text_width(label, 3) + 18, ly + 3,
                  "\u2014 " + expl, 2, INK)
        ly += 28
    # Date check, right.
    dx, dw = MARGIN + 976, 976
    cv.rect(dx, y0, dw, h, WHITE)
    cv.rect(dx, y0, dw, 3, RED)
    cv.rect(dx, y0, 3, h, RED)
    cv.rect(dx + dw - 3, y0, 3, h, RED)
    cv.rect(dx, y0 + h - 3, dw, 3, RED)
    draw_text(cv, dx + 16, y0 + 12, "DATE CHECK \u2014 WHAT WE LEFT OUT", 4,
              RED, bold=True)
    cv.rect(dx + 8, y0 + 8, dw - 16, 1, (220, 190, 190))
    cv.rect(dx + 8, y0 + h - 9, dw - 16, 1, (220, 190, 190))
    cv.rect(dx + 8, y0 + 8, 1, h - 16, (220, 190, 190))
    cv.rect(dx + dw - 9, y0 + 8, 1, h - 16, (220, 190, 190))
    dy = y0 + 48
    for item in DATE_CHECK:
        draw_text(cv, dx + 16, dy, "\u2022  " + item, 2, INK)
        dy += 24


def draw_footer(cv):
    draw_centred(
        cv, W // 2, 2010,
        "Sources: Reuters \u00b7 AP \u00b7 BBC \u00b7 BLS \u00b7 RBI \u00b7 CENTCOM "
        "\u00b7 Kyiv City Admin \u00b7 UN HRMMU \u2014 All stories dated 4 Dec 2026.",
        2, GREY)


# --------------------------------------------------------------------------
# Downsampling and PNG encoding.
# --------------------------------------------------------------------------
def downscale(src, sw, sh, dw, dh):
    """Average each 2x2 block of the source into one output pixel."""
    out = bytearray(dw * dh * 3)
    for oy in range(dh):
        sy = oy * 2
        for ox in range(dw):
            sx = ox * 2
            i = (sy * sw + sx) * 3
            j = i + sw * 3
            o = (oy * dw + ox) * 3
            out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3]) // 4
            out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1]
                          + src[j + 4]) // 4
            out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2]
                          + src[j + 5]) // 4
    return out


def png_bytes(rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


# --------------------------------------------------------------------------
# Build the page.
# --------------------------------------------------------------------------
def build():
    cv = Canvas(W, H, PAPER)
    # Outer frame.
    cv.rect(0, 0, W, 8, NAVY)
    cv.rect(0, H - 8, W, 8, NAVY)
    cv.rect(0, 0, 8, H, NAVY)
    cv.rect(W - 8, 0, 8, H, NAVY)

    draw_masthead(cv)
    draw_hero(cv)
    draw_top_stories(cv)
    draw_hormuz_map(cv, MARGIN, 728, 960, 200)
    draw_markets(cv, MARGIN + 976, 728, 976, 200)
    draw_columns(cv)
    draw_numbers(cv)
    draw_legend_and_datecheck(cv)
    draw_footer(cv)
    return downscale(cv.buf, W, H, OUT_W, OUT_H)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "out")
    os.makedirs(out_dir, exist_ok=True)
    rgb = build()
    data = png_bytes(rgb, OUT_W, OUT_H)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    print("wrote %s (%d bytes, %dx%d)" % (path, len(data), OUT_W, OUT_H))


if __name__ == "__main__":
    main()
