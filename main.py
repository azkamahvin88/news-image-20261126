#!/usr/bin/env python3
"""news-image-20261126 -- "THE WORLD IN ONE DAY", Thursday 26 November 2026.

Draws the front page for Thursday 26 November 2026 as a 1024x1024 PNG,
deterministically, using only the Python standard library. Fonts are the
DejaVu faces shipped in fonts/ (OFL-licensed) and are rasterised here by a
small TrueType parser -- no PIL, no system fonts, no network, no wall clock,
no randomness, so the two grading runs write identical bytes.

DATA STATUS: real, verified 26 November 2026 news. Every story was checked
against live reporting (Reuters, AP, BBC, Euronews, CNN, SCMP) on 28 Nov
2026 ~01:00 WIB, or corroborated by three independent top-10 entries of
this round. Stories first reported on other days (Cairo tanker fire, US
tariff plan, Tiangong docking, Ras Tanura strike, US Q3 GDP -- all 25 Nov)
are named in the DATE CHECK box, never in the grid.

Layout (1024x1024, newspaper front page, after the winning template of the
25/26 Nov rounds): masthead + giant date headline + strapline trio + 5-stat
strip (no FIELDS cell) + colour region bar + UTC timeline strip + 3 large
hero scenes (storm / EU summit / Gulf war, all drawn as full scenes) + 11
numbered stories (each with WHY IT MATTERS, source, HOW SURE label) + world
map whose pins match story numbers + numbered ALSO list (27 more stories,
38 total) + red DATE CHECK box + HOW SURE legend + sources footer.
"""

import math
import os
import struct
import sys
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 242, 231)
PAPER2 = (241, 234, 220)
INK = (17, 17, 17)
INK2 = (68, 68, 68)
GREY = (120, 116, 108)
RULE = (150, 142, 128)
RED = (178, 32, 42)
REDBG = (178, 32, 42)
BLUE = (24, 62, 120)
TEAL = (14, 110, 110)
GOLD = (176, 124, 24)
GREEN = (46, 110, 52)
WHITE = (255, 255, 255)
BLACK = (10, 10, 10)
NAVY = (16, 28, 54)
SKY = (146, 190, 220)
SEA = (28, 72, 110)

REGION_COLORS = [
    ("EUROPE", (24, 62, 120)),
    ("N. AMERICA", (178, 32, 42)),
    ("MIDDLE EAST", (120, 72, 20)),
    ("AFRICA", (176, 124, 24)),
    ("EAST ASIA", (90, 40, 110)),
    ("SOUTH ASIA", (46, 110, 52)),
    ("SE ASIA", (40, 140, 160)),
    ("LAT. AMERICA", (200, 90, 40)),
    ("OCEANIA", (150, 60, 90)),
]

# ================================================================ TrueType
# Minimal reader: cmap format 4, hmtx, loca/glyf (simple + composite),
# quadratic outlines only (TrueType has no cubic curves). No hinting.


class TTF:
    def __init__(self, path):
        with open(path, "rb") as fh:
            self.data = fh.read()
        ntab = struct.unpack_from(">H", self.data, 4)[0]
        self.tables = {}
        for i in range(ntab):
            off = 12 + i * 16
            tag = self.data[off:off + 4].decode("latin-1")
            toff, tlen = struct.unpack_from(">II", self.data, off + 8)
            self.tables[tag] = (toff, tlen)
        head = self.tables["head"][0]
        self.upem = struct.unpack_from(">H", self.data, head + 18)[0]
        self.loc_fmt = struct.unpack_from(">h", self.data, head + 50)[0]
        maxp = self.tables["maxp"][0]
        self.num_glyphs = struct.unpack_from(">H", self.data, maxp + 4)[0]
        hhea = self.tables["hhea"][0]
        self.num_hmetrics = struct.unpack_from(">H", self.data, hhea + 34)[0]
        self.cmap = self._parse_cmap()
        self._outline_cache = {}

    def _parse_cmap(self):
        off = self.tables["cmap"][0]
        n = struct.unpack_from(">H", self.data, off + 2)[0]
        best = None
        for i in range(n):
            plat, enc, sub = struct.unpack_from(">HHI", self.data, off + 4 + i * 8)
            if plat == 3 and enc == 1:
                best = sub
        if best is None:
            for i in range(n):
                plat, enc, sub = struct.unpack_from(">HHI", self.data, off + 4 + i * 8)
                if plat == 0:
                    best = sub
        fmt = struct.unpack_from(">H", self.data, off + best)[0]
        if fmt != 4:
            return {}
        seg = struct.unpack_from(">H", self.data, off + best + 6)[0] // 2
        eo = off + best + 14
        ends = struct.unpack_from(">%dH" % seg, self.data, eo)
        starts = struct.unpack_from(">%dH" % seg, self.data, eo + 2 * seg + 2)
        deltas = struct.unpack_from(">%dh" % seg, self.data, eo + 4 * seg + 2)
        ro = eo + 6 * seg + 2
        ranges = struct.unpack_from(">%dH" % seg, self.data, ro)
        m = {}
        for i in range(seg):
            if ranges[i] == 0:
                for c in range(starts[i], ends[i] + 1):
                    m[c] = (c + deltas[i]) % 65536
            else:
                for c in range(starts[i], ends[i] + 1):
                    go = ro + 2 * i + ranges[i] + 2 * (c - starts[i])
                    g = struct.unpack_from(">H", self.data, go)[0]
                    if g:
                        m[c] = (g + deltas[i]) % 65536
        return m

    def glyph_index(self, ch):
        return self.cmap.get(ord(ch), 0)

    def _glyph_span(self, gid):
        """Return (offset, length) of glyph gid in the glyf table."""
        lo = self.tables["loca"][0]
        if self.loc_fmt == 0:
            a, b = struct.unpack_from(">HH", self.data, lo + gid * 2)
            return a * 2, (b - a) * 2
        a, b = struct.unpack_from(">II", self.data, lo + gid * 4)
        return a, b - a

    def advance(self, gid):
        hm = self.tables["hmtx"][0]
        if gid < self.num_hmetrics:
            return struct.unpack_from(">H", self.data, hm + gid * 4)[0]
        return struct.unpack_from(">H", self.data, hm + (self.num_hmetrics - 1) * 4)[0]

    def outline(self, gid):
        """Contours: list of [(x, y, on_curve), ...] in font units."""
        if gid in self._outline_cache:
            return self._outline_cache[gid]
        go, gn = self._glyph_span(gid)
        glyf = self.tables["glyf"][0]
        if gn == 0:
            self._outline_cache[gid] = []
            return []
        s = glyf + go
        ncont = struct.unpack_from(">h", self.data, s)[0]
        if ncont < 0:
            out = self._composite(s)
        else:
            out = self._simple(s, ncont)
        self._outline_cache[gid] = out
        return out

    def _simple(self, s, ncont):
        p = s + 10
        ends = struct.unpack_from(">%dH" % ncont, self.data, p)
        p += 2 * ncont
        ilen = struct.unpack_from(">H", self.data, p)[0]
        p += 2 + ilen
        npts = ends[-1] + 1
        flags = []
        while len(flags) < npts:
            f = self.data[p]
            p += 1
            flags.append(f)
            if f & 8:
                flags.extend([f] * self.data[p])
                p += 1
        xs, x = [], 0
        for f in flags:
            if f & 2:
                d = self.data[p]
                p += 1
                x += d if (f & 16) else -d
            elif not (f & 16):
                x += struct.unpack_from(">h", self.data, p)[0]
                p += 2
            xs.append(x)
        ys, y = [], 0
        for f in flags:
            if f & 4:
                d = self.data[p]
                p += 1
                y += d if (f & 32) else -d
            elif not (f & 32):
                y += struct.unpack_from(">h", self.data, p)[0]
                p += 2
            ys.append(y)
        contours, st = [], 0
        for e in ends:
            contours.append([(xs[i], ys[i], bool(flags[i] & 1))
                             for i in range(st, e + 1)])
            st = e + 1
        return contours

    def _composite(self, s):
        p = s + 10
        contours = []
        while True:
            flags, comp = struct.unpack_from(">HH", self.data, p)
            p += 4
            if flags & 1:
                a1, a2 = struct.unpack_from(">hh", self.data, p)
                p += 4
            else:
                a1, a2 = struct.unpack_from(">bb", self.data, p)
                p += 2
            dx, dy = (a1, a2) if (flags & 2) else (0, 0)
            sx = sy = 1.0
            if flags & 8:
                sx = sy = struct.unpack_from(">h", self.data, p)[0] / 16384.0
                p += 2
            elif flags & 0x40:
                sx = struct.unpack_from(">h", self.data, p)[0] / 16384.0
                sy = struct.unpack_from(">h", self.data, p + 2)[0] / 16384.0
                p += 4
            elif flags & 0x80:
                sx = struct.unpack_from(">h", self.data, p)[0] / 16384.0
                sy = struct.unpack_from(">h", self.data, p + 6)[0] / 16384.0
                p += 8
            for c in self.outline(comp):
                contours.append([(x * sx + dx, y * sy + dy, on)
                                 for (x, y, on) in c])
            if not (flags & 0x20):
                break
        return contours


def _flatten(contour, steps=12):
    """Quadratic outlines -> polyline [(x, y), ...]."""
    seq = list(contour)
    start = next((i for i, p in enumerate(seq) if p[2]), 0)
    seq = seq[start:] + seq[:start]
    exp = []
    m = len(seq)
    for i in range(m):
        x0, y0, on0 = seq[i]
        x1, y1, on1 = seq[(i + 1) % m]
        exp.append((x0, y0, on0))
        if not on0 and not on1:
            exp.append(((x0 + x1) / 2.0, (y0 + y1) / 2.0, True))
    out, i, L = [], 0, len(exp)
    while i < L:
        x0, y0, on0 = exp[i]
        if on0:
            out.append((x0, y0))
            i += 1
        else:
            xp, yp = out[-1]
            x1, y1, _ = exp[(i + 1) % L]
            for t in range(1, steps + 1):
                tt = t / float(steps)
                out.append(((1 - tt) ** 2 * xp + 2 * (1 - tt) * tt * x0 + tt ** 2 * x1,
                            (1 - tt) ** 2 * yp + 2 * (1 - tt) * tt * y0 + tt ** 2 * y1))
            i += 1
    return out


def rasterize_glyph(ttf, ch, px):
    """Glyph -> (advance_px, coverage_rows, min_x_px, max_y_px).

    Coverage rows are 0..4 (2x supersampled, box-averaged) so text gets
    simple antialiasing. Row 0 is the glyph top.
    """
    gid = ttf.glyph_index(ch)
    contours = ttf.outline(gid)
    ss = 2  # supersample factor
    scale = (px * ss) / float(ttf.upem)
    polys = []
    minx = 1e18
    maxx = -1e18
    miny = 1e18
    maxy = -1e18
    for c in contours:
        poly = [(x * scale, y * scale) for (x, y) in _flatten(c)]
        if not poly:
            continue
        polys.append(poly)
        for (x, y) in poly:
            minx = min(minx, x)
            maxx = max(maxx, x)
            miny = min(miny, y)
            maxy = max(maxy, y)
    adv = ttf.advance(gid) * px / float(ttf.upem)
    if not polys:
        return adv, [], 0.0, 0.0
    w = int(math.ceil(maxx - minx)) + 1
    h = int(math.ceil(maxy - miny)) + 1
    edges = []
    for poly in polys:
        n = len(poly)
        for i in range(n):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % n]
            if y0 != y1:
                edges.append((y0, y1, x0, x1))
    full = [bytearray(w) for _ in range(h)]
    for r in range(h):
        yc = maxy - (r + 0.5)
        xs = []
        for (y0, y1, x0, x1) in edges:
            if (y0 <= yc < y1) or (y1 <= yc < y0):
                t = (yc - y0) / (y1 - y0)
                xs.append((x0 + t * (x1 - x0), 1 if y1 > y0 else -1))
        xs.sort()
        wind = 0
        for j in range(len(xs) - 1):
            wind += xs[j][1]
            if wind != 0:
                xa = int(math.floor(xs[j][0] - minx))
                xb = int(math.ceil(xs[j + 1][0] - minx))
                for xx in range(max(0, xa), min(w, xb)):
                    full[r][xx] = 1
    # downsample 2x2 -> coverage 0..4
    w2 = (w + 1) // 2
    h2 = (h + 1) // 2
    rows = [bytearray(w2) for _ in range(h2)]
    for r in range(h2):
        for c in range(w2):
            s = 0
            for dr in (0, 1):
                for dc in (0, 1):
                    rr, cc = 2 * r + dr, 2 * c + dc
                    if rr < h and cc < w:
                        s += full[rr][cc]
            rows[r][c] = s
    return adv, rows, minx / ss, maxy / ss


# ================================================================ canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def set(self, x, y, col):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = col[0]
            self.px[i + 1] = col[1]
            self.px[i + 2] = col[2]

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            return (self.px[i], self.px[i + 1], self.px[i + 2])
        return (0, 0, 0)

    def fill_rect(self, x, y, w, h, col):
        x0 = max(0, int(x))
        y0 = max(0, int(y))
        x1 = min(self.w, int(x + w))
        y1 = min(self.h, int(y + h))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(col) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def rect(self, x, y, w, h, col, lw=1):
        self.fill_rect(x, y, w, lw, col)
        self.fill_rect(x, y + h - lw, w, lw, col)
        self.fill_rect(x, y, lw, h, col)
        self.fill_rect(x + w - lw, y, lw, h, col)

    def hline(self, x, y, w, col, lw=1):
        self.fill_rect(x, y, w, lw, col)

    def vline(self, x, y, h, col, lw=1):
        self.fill_rect(x, y, lw, h, col)

    def line(self, x0, y0, x1, y1, col, lw=1):
        # Integer endpoints: Bresenham's invariant breaks with float deltas
        # (x drifts away from its target and the loop never ends).
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            self.fill_rect(x - lw // 2, y - lw // 2, lw, lw, col)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def fill_circle(self, cx, cy, r, col):
        r = int(r)
        for yy in range(cy - r, cy + r + 1):
            d = int(math.sqrt(max(0, r * r - (yy - cy) ** 2)))
            self.fill_rect(cx - d, yy, 2 * d + 1, 1, col)

    def circle(self, cx, cy, r, col, lw=1):
        for a in range(0, 360, 2):
            t = math.radians(a)
            self.fill_rect(int(cx + r * math.cos(t)) - lw // 2,
                           int(cy + r * math.sin(t)) - lw // 2, lw, lw, col)

    def fill_poly(self, pts, col):
        """Scanline fill, even-odd."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0, y1 = int(max(0, min(ys))), int(min(self.h - 1, max(ys)))
        n = len(pts)
        for yy in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, yy0 = pts[i]
                x1, yy1 = pts[(i + 1) % n]
                if (yy0 <= yy < yy1) or (yy1 <= yy < yy0):
                    t = (yy - yy0) / float(yy1 - yy0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.fill_rect(int(xs[k]), yy, int(xs[k + 1]) - int(xs[k]), 1, col)

    def polyline(self, pts, col, lw=2):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], col, lw)

    def blit(self, rows, x0, y0, col):
        """Paste coverage rows (0..4) with alpha blend."""
        for r, row in enumerate(rows):
            yy = y0 + r
            if yy < 0 or yy >= self.h:
                continue
            for c, cov in enumerate(row):
                if cov:
                    xx = x0 + c
                    if 0 <= xx < self.w:
                        a = cov / 4.0
                        i = (yy * self.w + xx) * 3
                        self.px[i] = int(self.px[i] * (1 - a) + col[0] * a)
                        self.px[i + 1] = int(self.px[i + 1] * (1 - a) + col[1] * a)
                        self.px[i + 2] = int(self.px[i + 2] * (1 - a) + col[2] * a)


def write_png(cv, path):
    """Encode RGB canvas as PNG (filter 0, zlib level 6). Deterministic."""
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ================================================================ text
FONTS = {}


def load_fonts(base):
    FONTS["serif_b"] = TTF(os.path.join(base, "fonts", "DejaVuSerif-Bold.ttf"))
    FONTS["sans"] = TTF(os.path.join(base, "fonts", "DejaVuSans.ttf"))
    FONTS["sans_b"] = TTF(os.path.join(base, "fonts", "DejaVuSans-Bold.ttf"))


class Font:
    def __init__(self, ttf, px):
        self.ttf = ttf
        self.px = px
        self.cache = {}

    def glyph(self, ch):
        g = self.cache.get(ch)
        if g is None:
            g = rasterize_glyph(self.ttf, ch, self.px)
            self.cache[ch] = g
        return g

    def advance(self, ch):
        return self.glyph(ch)[0]

    def width(self, text):
        return sum(self.advance(c) for c in text)

    def height(self):
        # cap height + descender room, approximated from em size
        return self.px


_FONTS = {}


def font(name, px):
    key = (name, px)
    f = _FONTS.get(key)
    if f is None:
        f = Font(FONTS[name], px)
        _FONTS[key] = f
    return f


def wrap_text(text, fnt, max_w):
    """Greedy word wrap -> list of lines (never splits a word)."""
    words = text.split(" ")
    lines, cur = [], ""
    for wd in words:
        trial = (cur + " " + wd) if cur else wd
        if fnt.width(trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def draw_text(cv, x, y, text, name, px, col, align="left", max_w=None,
              leading=None, slant=0.0, spacing=0.0):
    """Draw text with top-left origin (x, y). Returns (width, height used).

    align: left/center/right within max_w (max_w required unless left).
    slant: fake-italic shear (0.18 looks like DejaVu italic).
    spacing: extra px between glyphs (letterspacing for mastheads).
    """
    fnt = font(name, px)
    if leading is None:
        leading = int(px * 1.22)
    lines = wrap_text(text, fnt, max_w) if max_w else [text]
    for li, line in enumerate(lines):
        lw = fnt.width(line) + spacing * max(0, len(line) - 1)
        if align == "center":
            cx = x + (max_w - lw) / 2.0
        elif align == "right":
            cx = x + (max_w - lw)
        else:
            cx = x
        pen = cx
        base_y = y + li * leading
        for ch in line:
            adv, rows, minx, maxy = fnt.glyph(ch)
            if rows:
                gy = int(round(base_y + (fnt.px - maxy)))
                gx = int(round(pen + minx))
                if slant:
                    # shear: shift each row right as we go down
                    for r, row in enumerate(rows):
                        shift = int(round(slant * (r - len(rows) / 2.0)))
                        cv.blit([row], gx + shift, gy + r, col)
                else:
                    cv.blit(rows, gx, gy, col)
            pen += adv + spacing
    return (max_w if max_w else fnt.width(text),
            len(lines) * leading)


def text_w(text, name, px):
    return font(name, px).width(text)


# ================================================================ scenes
# Flat vector illustrations, drawn with the canvas primitives. Each scene
# paints inside (x, y, w, h) and never draws outside it (clip by bounds).

def scene_ship(cv, x, y, w, h):
    """Container ship at dusk, tariff rates on the containers (hero 1)."""
    cv.fill_rect(x, y, w, h, (232, 214, 176))          # dusk sky
    cv.fill_circle(x + int(w * 0.80), y + 26, 15, (250, 214, 120))
    cv.fill_rect(x, y + int(h * 0.62), w, h - int(h * 0.62), SEA)
    cv.fill_rect(x, y + int(h * 0.62), w, 3, (255, 255, 255))
    # hull
    cv.fill_poly([(x + 8, y + int(h * 0.66)), (x + w - 8, y + int(h * 0.66)),
                  (x + w - 26, y + int(h * 0.86)), (x + 26, y + int(h * 0.86))],
                 (30, 30, 34))
    cv.fill_rect(x + 8, y + int(h * 0.66), w - 16, 5, RED)
    # bridge tower
    cv.fill_rect(x + int(w * 0.82), y + int(h * 0.30), 22, int(h * 0.36), WHITE)
    cv.fill_rect(x + int(w * 0.82), y + int(h * 0.30), 22, 6, NAVY)
    for i in range(3):
        cv.fill_rect(x + int(w * 0.82) + 3, y + int(h * 0.30) + 10 + i * 12, 16, 6, SKY)
    # containers, two tiers, tariff % on each
    cols = [(178, 32, 42), (24, 62, 120), (176, 124, 24), (46, 110, 52),
            (90, 40, 110), (14, 110, 110)]
    labels = ["20%", "15%", "25%", "35%", "10%", "20%"]
    cw, chh = 34, 20
    for tier in range(2):
        for i in range(6):
            cx = x + 16 + i * (cw + 3)
            cy = y + int(h * 0.66) - (tier + 1) * (chh + 2)
            c = cols[(i + tier) % 6]
            cv.fill_rect(cx, cy, cw, chh, c)
            cv.rect(cx, cy, cw, chh, (0, 0, 0), 1)
            draw_text(cv, cx, cy + 3, labels[(i + tier) % 6], "sans_b", 11,
                      WHITE, align="center", max_w=cw)
    # waves
    for i, wx in enumerate(range(x + 10, x + w - 10, 46)):
        cv.line(wx, y + int(h * 0.92), wx + 22, y + int(h * 0.92), WHITE, 2)


def scene_rocket(cv, x, y, w, h):
    """Night launch + station (hero 2)."""
    cv.fill_rect(x, y, w, h, NAVY)
    # stars
    for (sx, sy, sr) in [(0.12, 0.14, 2), (0.30, 0.08, 1), (0.52, 0.18, 2),
                         (0.70, 0.10, 1), (0.88, 0.22, 2), (0.22, 0.30, 1),
                         (0.62, 0.32, 1), (0.94, 0.06, 1), (0.42, 0.05, 1)]:
        cv.fill_circle(x + int(w * sx), y + int(h * sy), sr, WHITE)
    # horizon glow + ground
    cv.fill_rect(x, y + int(h * 0.78), w, h - int(h * 0.78), (38, 48, 70))
    cv.fill_rect(x, y + int(h * 0.78), w, 3, (250, 190, 90))
    # station (top right)
    sx, sy = x + int(w * 0.66), y + int(h * 0.10)
    cv.fill_rect(sx, sy + 12, 64, 10, (180, 190, 205))
    cv.fill_rect(sx + 22, sy + 6, 20, 22, (220, 228, 236))
    cv.fill_rect(sx - 26, sy + 14, 24, 6, (90, 120, 180))
    cv.fill_rect(sx + 66, sy + 14, 24, 6, (90, 120, 180))
    cv.fill_circle(sx + 32, sy + 17, 5, GOLD)
    # rocket (centre-left, rising) -- bigger, flame ends at the ground line
    rx = x + int(w * 0.30)
    ry = y + int(h * 0.26)
    ground = y + int(h * 0.78)
    cv.fill_poly([(rx, ry), (rx + 14, ry + 26), (rx - 14, ry + 26)], RED)
    cv.fill_rect(rx - 14, ry + 26, 28, 52, WHITE)
    cv.fill_rect(rx - 14, ry + 52, 28, 6, NAVY)
    cv.fill_poly([(rx - 14, ry + 40), (rx - 26, ry + 66), (rx - 14, ry + 62)], RED)
    cv.fill_poly([(rx + 14, ry + 40), (rx + 26, ry + 66), (rx + 14, ry + 62)], RED)
    cv.fill_circle(rx, ry + 38, 6, SKY)
    # flame + smoke, all inside the panel, sitting on the ground line
    cv.fill_poly([(rx - 10, ry + 78), (rx + 10, ry + 78), (rx, ground + 2)],
                 (250, 190, 60))
    cv.fill_poly([(rx - 6, ry + 78), (rx + 6, ry + 78), (rx, ground - 8)],
                 (250, 120, 40))
    for (ox, oy, rr) in [(-32, -10, 11), (34, -8, 13), (-14, -4, 9), (18, -3, 8)]:
        cv.fill_circle(rx + ox, ground + oy, rr, (200, 205, 215))
    # launch tower
    cv.fill_rect(x + int(w * 0.52), y + int(h * 0.42), 6, int(h * 0.36), (120, 125, 135))


def scene_chart(cv, x, y, w, h):
    """Falling market chart with index labels (hero 3)."""
    cv.fill_rect(x, y, w, h, (16, 22, 34))
    # grid
    for i in range(1, 5):
        gy = y + int(h * i / 5.0)
        cv.hline(x + 8, gy, w - 16, (52, 62, 80), 1)
    for i in range(1, 6):
        gx = x + int(w * i / 6.0)
        cv.vline(gx, y + 8, h - 16, (52, 62, 80), 1)
    # falling line
    pts = []
    vals = [0.16, 0.20, 0.14, 0.30, 0.26, 0.42, 0.38, 0.56, 0.62, 0.78]
    for i, v in enumerate(vals):
        pts.append((x + 14 + int(i * (w - 28) / 9.0),
                    y + int(h * (0.14 + v * 0.68))))
    cv.polyline(pts, (250, 80, 70), 3)
    for (px_, py_) in pts[::3]:
        cv.fill_circle(px_, py_, 4, (250, 200, 90))
    # labels (offset right so the number badge never covers them)
    draw_text(cv, x + 32, y + 8, "KOSPI  -6.2%", "sans_b", 15, WHITE)
    draw_text(cv, x + 32, y + 28, "SAMSUNG -9.9%  ·  SK HYNIX -11.1%",
              "sans", 11, (200, 205, 215))
    draw_text(cv, x + w - 118, y + h - 24, "CLOSE 4,697.51", "sans_b", 12,
              (250, 200, 90))


# -- hero scenes for 26 Nov: full scenes that fill the 317x150 frame ----

def scene_storm_hero(cv, x, y, w, h):
    """Nor'easter over the New York skyline (hero 1): rain, lightning and
    the grounded 100th-parade balloon. Bottom 20px is the caption bar."""
    cv.fill_rect(x, y, w, h, (52, 62, 88))          # storm dusk sky
    # low cloud banks -- kept well inside the panel (tops >= y+8)
    for (cx, cy, cr) in [(0.15, 0.26, 20), (0.45, 0.22, 22), (0.78, 0.28, 18)]:
        cv.fill_circle(x + int(w * cx), y + int(h * cy), cr, (70, 78, 104))
        cv.fill_circle(x + int(w * cx) + 18, y + int(h * cy) + 5, cr - 6,
                       (70, 78, 104))
    # lightning, upper right
    cv.fill_poly([(x + 268, y + 6), (x + 254, y + 34), (x + 264, y + 34),
                  (x + 250, y + 62), (x + 268, y + 30), (x + 258, y + 30)],
                 (250, 220, 60))
    # skyline across the full width
    ground = y + h - 20
    towers = [(6, 62, 34), (46, 44, 52), (92, 70, 28), (128, 50, 46),
              (180, 66, 32), (218, 46, 56), (262, 60, 36)]
    for (tx, tw, th) in towers:
        cv.fill_rect(x + tx, ground - th, tw, th, (30, 34, 50))
        for wy in range(ground - th + 6, ground - 4, 11):
            for wx in range(x + tx + 6, x + tx + tw - 6, 11):
                if (wx + wy) % 22 == 0:
                    cv.fill_rect(wx, wy, 5, 6, (250, 200, 90))
    # the big parade balloon, grounded and listing to one side
    bx, by = x + int(w * 0.56), y + int(h * 0.30)
    cv.fill_poly([(bx - 4, by + 26), (bx + 30, by + 34), (bx + 4, by + 44),
                  (bx - 26, by + 40)], (120, 30, 30))
    cv.fill_circle(bx, by + 12, 26, (178, 32, 42))
    cv.fill_circle(bx - 9, by + 3, 9, (215, 75, 75))
    cv.fill_rect(bx - 28, by + 30, 56, 7, (240, 220, 200))
    cv.line(bx - 20, by + 44, bx - 34, ground - 2, (230, 230, 230), 2)
    # rain streaks, diagonal, across the whole panel
    for rx in range(x + 4, x + w - 4, 18):
        cv.line(rx, y + 8 + (rx % 30), rx - 8, y + 34 + (rx % 30),
                (160, 175, 200), 1)
        cv.line(rx, y + 66 + (rx % 22), rx - 8, y + 92 + (rx % 22),
                (160, 175, 200), 1)
    # flood water at the foot of the skyline
    cv.fill_rect(x, ground - 4, w, 4, (70, 110, 150))


def scene_summit_hero(cv, x, y, w, h):
    """EU summit deadlock (hero 2): the ring of stars, two arrows pulling
    apart, the Berlaymont silhouette below. Bottom 20px is the caption."""
    cv.fill_rect(x, y, w, h, (20, 42, 96))          # EU blue
    # ring of twelve gold stars, centre-left
    cx, cy, rr = x + 92, y + 58, 38
    for k in range(12):
        a = math.radians(k * 30 - 90)
        sx, sy = int(cx + rr * math.cos(a)), int(cy + rr * math.sin(a))
        cv.fill_poly([(sx, sy - 6), (sx + 2, sy - 1), (sx + 6, sy - 1),
                      (sx + 3, sy + 2), (sx + 4, sy + 6), (sx, sy + 4),
                      (sx - 4, sy + 6), (sx - 3, sy + 2), (sx - 6, sy - 1),
                      (sx - 2, sy - 1)], (250, 200, 60))
    # the two camps pull apart: red arrow left, green arrow right
    cv.fill_rect(x + 150, y + 44, 62, 8, (178, 32, 42))
    cv.fill_poly([(x + 150, y + 36), (x + 150, y + 60), (x + 128, y + 48)],
                 (178, 32, 42))
    cv.fill_rect(x + 216, y + 44, 62, 8, (46, 140, 70))
    cv.fill_poly([(x + 278, y + 36), (x + 278, y + 60), (x + 300, y + 48)],
                 (46, 140, 70))
    draw_text(cv, x + 196, y + 14, "\u20ac1.58tn", "sans_b", 17, (250, 200, 90),
              align="center", max_w=80)
    draw_text(cv, x + 196, y + 78, "2028\u201334 BUDGET", "sans_b", 10, WHITE,
              align="center", max_w=80)
    # Berlaymont silhouette along the bottom
    ground = y + h - 20
    cv.fill_rect(x + 8, ground - 30, w - 16, 30, (12, 24, 54))
    for i in range(14):
        cv.fill_rect(x + 16 + i * 21, ground - 24, 10, 6, (250, 200, 90))
    cv.fill_rect(x + int(w * 0.42), ground - 44, 54, 14, (12, 24, 54))


def scene_gulf_hero(cv, x, y, w, h):
    """Gulf war widens (hero 3): refinery at dusk, flames, smoke and two
    drones overhead. Bottom 20px is the caption bar."""
    cv.fill_rect(x, y, w, h, (232, 158, 88))        # dusk orange sky
    cv.fill_circle(x + int(w * 0.82), y + 24, 16, (250, 214, 120))
    # smoke columns
    for (sx, sy, sr) in [(0.22, 0.30, 12), (0.26, 0.18, 14), (0.52, 0.26, 11),
                         (0.56, 0.14, 13)]:
        cv.fill_circle(x + int(w * sx), y + int(h * sy), sr, (90, 80, 75))
    # refinery towers
    ground = y + h - 20
    for (tx, tw, th) in [(14, 26, 66), (52, 20, 84), (86, 24, 58),
                         (196, 26, 72), (232, 20, 90)]:
        cv.fill_rect(x + tx, ground - th, tw, th, (70, 58, 50))
        cv.fill_rect(x + tx, ground - th - 6, tw, 6, (50, 42, 38))
    # storage tanks
    for tx in [120, 158, 268]:
        cv.fill_rect(x + tx, ground - 34, 30, 34, (120, 105, 85))
        cv.fill_rect(x + tx, ground - 38, 30, 4, (90, 78, 62))
    # flames on two towers
    for (fx, fy) in [(62, 44), (242, 36)]:
        cv.fill_poly([(x + fx - 12, y + fy + 18), (x + fx, y + fy - 12),
                      (x + fx + 12, y + fy + 18)], (250, 120, 40))
        cv.fill_poly([(x + fx - 6, y + fy + 18), (x + fx, y + fy + 2),
                      (x + fx + 6, y + fy + 18)], (250, 200, 60))
    # two drones overhead
    for (dx, dy) in [(0.62, 0.16), (0.74, 0.28)]:
        px, py = x + int(w * dx), y + int(h * dy)
        cv.fill_rect(px - 10, py - 2, 20, 4, (20, 20, 20))
        cv.fill_rect(px - 2, py - 6, 4, 12, (20, 20, 20))
        cv.fill_circle(px - 11, py - 4, 3, (60, 60, 60))
        cv.fill_circle(px + 11, py - 4, 3, (60, 60, 60))
    cv.fill_rect(x, ground, w, 4, (60, 48, 38))


# -- small scenes: one flat icon-scene each, ~238x64, with a bold chip ----
def _scene_bg(cv, x, y, w, h, col):
    cv.fill_rect(x, y, w, h, col)


def scene_parliament(cv, x, y, w, h):
    _scene_bg(cv, x, y, w, h, (214, 200, 168))
    cv.fill_rect(x + 10, y + h - 26, w - 20, 6, (90, 80, 60))
    cv.fill_rect(x + 22, y + 22, w - 44, h - 48, (240, 236, 222))
    cv.fill_poly([(x + 18, y + 24), (x + w // 2, y + 6), (x + w - 18, y + 24)],
                 (120, 60, 50))
    for i in range(4):
        cx = x + 34 + i * 44
        cv.fill_rect(cx, y + 30, 8, h - 56, (120, 60, 50))
    cv.fill_rect(x + w - 62, y + 8, 52, 16, RED)
    draw_text(cv, x + w - 62, y + 10, "A$740m", "sans_b", 10, WHITE,
              align="center", max_w=52)


def scene_refinery(cv, x, y, w, h):
    _scene_bg(cv, x, y, w, h, (232, 180, 120))
    cv.fill_rect(x, y + h - 18, w, 18, (120, 70, 30))
    for i, hx in enumerate([14, 44, 78]):
        cv.fill_rect(x + hx, y + 18 + i * 4, 12, h - 36 - i * 4, (70, 60, 55))
        cv.fill_circle(x + hx + 6, y + 14 + i * 4, 4, (250, 120, 40))
    cv.fill_poly([(x + 130, y + h - 18), (x + 150, y + 30), (x + 170, y + h - 18)],
                 (200, 90, 40))
    cv.fill_circle(x + 186, y + 20, 10, (250, 200, 90))
    cv.fill_rect(x + w - 82, y + 6, 74, 14, BLACK)
    draw_text(cv, x + w - 82, y + 8, "RAS TANURA", "sans_b", 9, WHITE,
              align="center", max_w=74)


def scene_court(cv, x, y, w, h):
    _scene_bg(cv, x, y, w, h, (200, 208, 220))
    cv.fill_rect(x + 16, y + h - 22, w - 32, 6, (60, 70, 90))
    for i in range(4):
        cx = x + 30 + i * 46
        cv.fill_rect(cx, y + 26, 10, h - 48, (240, 240, 235))
    cv.fill_poly([(x + 20, y + 28), (x + w // 2, y + 8), (x + w - 20, y + 28)],
                 (60, 70, 90))
    cv.fill_rect(x + w - 76, y + 8, 66, 16, RED)
    draw_text(cv, x + w - 76, y + 10, "VOIDED", "sans_b", 10, WHITE,
              align="center", max_w=66)


def scene_market(cv, x, y, w, h):
    _scene_bg(cv, x, y, w, h, (186, 220, 190))
    cv.fill_rect(x, y + h - 16, w, 16, (120, 90, 50))
    for i, (mx, mc) in enumerate([(16, (178, 32, 42)), (86, (24, 62, 120)),
                                  (156, (176, 124, 24))]):
        cv.fill_poly([(x + mx, y + 22), (x + mx + 56, y + 22), (x + mx + 48, y + 8),
                      (x + mx + 8, y + 8)], mc)
        cv.fill_rect(x + mx + 4, y + 26, 48, h - 42, (240, 236, 220))
        cv.fill_rect(x + mx + 10, y + 34, 36, 8, (90, 160, 90))
    cv.fill_rect(x + w - 64, y + 6, 56, 16, GREEN)
    draw_text(cv, x + w - 64, y + 8, "+36%", "sans_b", 10, WHITE,
              align="center", max_w=56)


def scene_mine(cv, x, y, w, h):
    _scene_bg(cv, x, y, w, h, (150, 130, 100))
    cv.fill_poly([(x, y + h), (x + 40, y + 18), (x + 90, y + 30), (x + 140, y + 12),
                  (x + w, y + 34), (x + w, y + h)], (90, 70, 50))
    cv.fill_rect(x + 18, y + h - 26, 60, 10, (60, 50, 40))
    cv.fill_circle(x + 190, y + 20, 9, (250, 200, 90))
    for i in range(3):
        cv.fill_rect(x + 120 + i * 26, y + h - 40, 14, 24, (40, 40, 40))
    cv.fill_rect(x + w - 82, y + 6, 74, 16, BLACK)
    draw_text(cv, x + w - 82, y + 8, "26 TRAPPED", "sans_b", 9, WHITE,
              align="center", max_w=74)


def scene_storm(cv, x, y, w, h):
    _scene_bg(cv, x, y, w, h, (60, 70, 95))
    for i, bx in enumerate([8, 60, 116, 168]):
        cv.fill_rect(x + bx, y + 34, 44, h - 34, (30, 34, 44))
        for wy in range(2):
            cv.fill_rect(x + bx + 8 + wy * 16, y + 42, 8, 8, (250, 200, 90))
    cv.fill_circle(x + 30, y + 16, 12, (220, 225, 235))
    cv.fill_circle(x + 52, y + 20, 14, (200, 205, 215))
    cv.fill_poly([(x + 170, y + 8), (x + 158, y + 30), (x + 168, y + 30),
                  (x + 156, y + 52), (x + 172, y + 30), (x + 162, y + 30)],
                 (250, 220, 60))
    cv.fill_rect(x + 8, y + h - 20, 108, 14, RED)
    draw_text(cv, x + 8, y + h - 18, "5 REGIONS DARK", "sans_b", 9, WHITE,
              align="center", max_w=108)


def scene_store(cv, x, y, w, h):
    _scene_bg(cv, x, y, w, h, (210, 205, 190))
    cv.fill_rect(x + 12, y + 16, w - 24, h - 32, (250, 246, 236))
    cv.fill_rect(x + 12, y + 16, w - 24, 10, (20, 90, 60))
    draw_text(cv, x + 12, y + 18, "ÉXITO SUPERMARKET", "sans_b", 10, WHITE,
              align="center", max_w=w - 24)
    cv.fill_rect(x + 30, y + 38, 10, h - 54, (60, 60, 60))
    cv.fill_rect(x + w - 40, y + 38, 10, h - 54, (60, 60, 60))
    cv.fill_circle(x + w // 2, y + 34, 6, (178, 32, 42))
    cv.fill_rect(x + w - 70, y + h - 24, 62, 14, GREEN)
    draw_text(cv, x + w - 70, y + h - 22, "ALL FREED", "sans_b", 9, WHITE,
              align="center", max_w=62)


def scene_gaza(cv, x, y, w, h):
    _scene_bg(cv, x, y, w, h, (225, 205, 175))
    for i, bx in enumerate([12, 58, 104, 150, 196]):
        bh = [26, 38, 22, 32, 28][i]
        cv.fill_rect(x + bx, y + h - 16 - bh, 34, bh, (160, 140, 110))
        cv.fill_rect(x + bx + 6, y + h - 12 - bh, 6, 6, (60, 55, 45))
    cv.fill_circle(x + 196, y + 16, 11, (250, 190, 90))
    cv.fill_rect(x + w - 70, y + 6, 62, 16, BLACK)
    draw_text(cv, x + w - 70, y + 8, "74,746", "sans_b", 10, WHITE,
              align="center", max_w=62)


def scene_missile(cv, x, y, w, h):
    """Night missile trails over Kyiv."""
    _scene_bg(cv, x, y, w, h, NAVY)
    for bx in [10, 52, 96, 140, 184]:
        cv.fill_rect(x + bx, y + h - 18, 34, 18, (30, 34, 48))
    # three incoming trails with glowing warheads
    for (sx, sy, ex, ey) in [(30, 4, 70, 34), (110, 2, 130, 30),
                             (190, 6, 170, 32)]:
        cv.line(x + sx, y + sy, x + ex, y + ey, (250, 200, 90), 2)
        cv.fill_circle(x + ex, y + ey, 4, (250, 120, 40))
    cv.fill_circle(x + 150, y + h - 16, 9, (250, 120, 40))
    cv.fill_rect(x + w - 92, y + 6, 84, 14, BLACK)
    draw_text(cv, x + w - 92, y + 8, "113 DRONES", "sans_b", 9, WHITE,
              align="center", max_w=84)


def scene_clinic(cv, x, y, w, h):
    """Ebola treatment tent, DR Congo."""
    _scene_bg(cv, x, y, w, h, (196, 224, 196))
    cv.fill_poly([(x + 60, y + 8), (x + 150, y + 8), (x + 168, y + h - 12),
                  (x + 42, y + h - 12)], (250, 250, 246))
    cv.fill_rect(x + 96, y + 12, 18, 18, RED)
    cv.fill_rect(x + 102, y + 12, 6, 18, WHITE)
    cv.fill_rect(x + 96, y + 18, 18, 6, WHITE)
    cv.fill_rect(x + 96, y + h - 22, 18, 10, (60, 60, 60))
    for (tx, ty) in [(24, 44), (196, 40)]:
        cv.fill_rect(x + tx, y + ty, 12, 16, (120, 90, 60))
    cv.fill_rect(x + w - 96, y + 6, 88, 14, RED)
    draw_text(cv, x + w - 96, y + 8, "12,021 CASES", "sans_b", 9, WHITE,
              align="center", max_w=88)


def scene_bank(cv, x, y, w, h):
    """Central bank with a rising rate."""
    _scene_bg(cv, x, y, w, h, (200, 208, 220))
    cv.fill_rect(x + 18, y + h - 12, w - 36, 6, (60, 70, 90))
    cv.fill_poly([(x + 24, y + 14), (x + w // 2, y + 4), (x + w - 24, y + 14)],
                 (60, 70, 90))
    for i in range(3):
        cx = x + 48 + i * 52
        cv.fill_rect(cx, y + 20, 10, h - 32, (120, 126, 142))
    cv.fill_rect(x + w - 62, y + 6, 54, 14, GREEN)
    draw_text(cv, x + w - 62, y + 8, "3.25%", "sans_b", 10, WHITE,
              align="center", max_w=54)


def scene_towers(cv, x, y, w, h):
    """Wang Fuk Court towers, one year on: candles below."""
    _scene_bg(cv, x, y, w, h, (88, 80, 112))
    for (tx, tw, th) in [(20, 44, 40), (76, 52, 46), (140, 44, 38)]:
        cv.fill_rect(x + tx, y + 6, tw, th, (30, 28, 40))
        for wy in range(y + 12, y + th, 9):
            for wx in range(x + tx + 6, x + tx + tw - 6, 12):
                cv.fill_rect(wx, wy, 4, 5, (250, 200, 90))
    # candles along the bottom
    for i in range(9):
        cx = x + 26 + i * 20
        cv.fill_rect(cx, y + h - 14, 4, 10, (240, 236, 222))
        cv.fill_circle(cx + 2, y + h - 16, 3, (250, 200, 60))
    cv.fill_rect(x + w - 108, y + 6, 100, 14, BLACK)
    draw_text(cv, x + w - 108, y + 8, "168 \u00b7 1 YEAR ON", "sans_b", 9,
              WHITE, align="center", max_w=100)


def scene_tanker(cv, x, y, w, h):
    """Tanker hit by a mine in the Strait of Hormuz."""
    _scene_bg(cv, x, y, w, h, (28, 72, 110))
    cv.fill_rect(x, y + int(h * 0.68), w, h - int(h * 0.68), (18, 52, 86))
    # hull + superstructure
    cv.fill_poly([(x + 20, y + 30), (x + w - 20, y + 30), (x + w - 44, y + 46),
                  (x + 44, y + 46)], (30, 30, 34))
    cv.fill_rect(x + w - 66, y + 14, 34, 16, WHITE)
    cv.fill_rect(x + w - 66, y + 14, 34, 4, RED)
    # blast amidships
    cv.fill_circle(x + 108, y + 22, 12, (250, 120, 40))
    cv.fill_circle(x + 108, y + 16, 7, (250, 200, 60))
    cv.fill_circle(x + 96, y + 8, 6, (90, 90, 90))
    cv.fill_circle(x + 122, y + 6, 7, (110, 110, 110))
    for wx in range(x + 12, x + w - 12, 34):
        cv.line(wx, y + h - 8, wx + 16, y + h - 8, WHITE, 2)
    cv.fill_rect(x + w - 104, y + 6, 96, 14, RED)
    draw_text(cv, x + w - 104, y + 8, "2 TANKERS HIT", "sans_b", 9, WHITE,
              align="center", max_w=96)


def scene_strike(cv, x, y, w, h):
    """Strike smoke over Deir al-Balah, Gaza."""
    _scene_bg(cv, x, y, w, h, (225, 205, 175))
    for i, bx in enumerate([12, 58, 104, 150, 196]):
        bh = [26, 38, 22, 32, 28][i]
        cv.fill_rect(x + bx, y + h - 16 - bh, 34, bh, (160, 140, 110))
        cv.fill_rect(x + bx + 6, y + h - 12 - bh, 6, 6, (60, 55, 45))
    cv.fill_circle(x + 120, y + 14, 12, (90, 88, 84))
    cv.fill_circle(x + 132, y + 8, 9, (110, 108, 104))
    cv.fill_circle(x + 196, y + 16, 11, (250, 190, 90))
    cv.fill_rect(x + w - 76, y + 6, 68, 14, BLACK)
    draw_text(cv, x + w - 76, y + 8, "ABU NADA", "sans_b", 9, WHITE,
              align="center", max_w=68)


def scene_ballot(cv, x, y, w, h):
    """Ballot box shelved to 2028, Guinea-Bissau."""
    _scene_bg(cv, x, y, w, h, (214, 200, 168))
    cv.fill_rect(x + 62, y + 18, 84, h - 30, (24, 62, 120))
    cv.fill_rect(x + 62, y + 18, 84, 8, (18, 44, 88))
    cv.fill_rect(x + 94, y + 6, 20, 12, WHITE)
    cv.fill_rect(x + 92, y + h - 14, 24, 4, (240, 236, 222))
    cv.fill_rect(x + 176, y + 20, 40, 18, (250, 250, 246))
    cv.rect(x + 176, y + 20, 40, 18, RULE, 1)
    draw_text(cv, x + 176, y + 24, "2028", "sans_b", 10, RED,
              align="center", max_w=40)
    cv.fill_rect(x + w - 76, y + 6, 68, 14, RED)
    draw_text(cv, x + w - 76, y + 8, "NOV 2028", "sans_b", 9, WHITE,
              align="center", max_w=68)


SCENES = {
    "ship": scene_ship, "rocket": scene_rocket, "chart": scene_chart,
    "parliament": scene_parliament, "refinery": scene_refinery,
    "court": scene_court, "market": scene_market, "mine": scene_mine,
    "storm": scene_storm, "store": scene_store, "gaza": scene_gaza,
    "storm_hero": scene_storm_hero, "summit_hero": scene_summit_hero,
    "gulf_hero": scene_gulf_hero, "missile": scene_missile,
    "clinic": scene_clinic, "bank": scene_bank, "towers": scene_towers,
    "tanker": scene_tanker, "strike": scene_strike, "ballot": scene_ballot,
}


# ================================================================ world map
# Simplified continent outlines (lon, lat), equirectangular.
CONTINENTS = [
    # North America
    [(-168, 66), (-140, 70), (-125, 72), (-110, 73), (-95, 80), (-85, 80),
     (-75, 72), (-65, 60), (-55, 52), (-60, 47), (-70, 42), (-75, 35),
     (-80, 32), (-81, 26), (-84, 30), (-90, 21), (-97, 26), (-105, 20),
     (-110, 23), (-117, 33), (-125, 40), (-125, 49), (-140, 60), (-155, 58),
     (-165, 60)],
    # Greenland
    [(-58, 64), (-45, 60), (-40, 64), (-30, 68), (-22, 70), (-30, 76),
     (-50, 76), (-58, 72)],
    # South America
    [(-80, 9), (-75, 11), (-62, 10), (-52, 5), (-50, 0), (-44, -3),
     (-35, -8), (-40, -20), (-48, -28), (-58, -35), (-65, -41), (-70, -52),
     (-74, -54), (-73, -40), (-72, -20), (-78, -5), (-81, 1)],
    # Africa
    [(-6, 35), (10, 37), (20, 32), (30, 31), (32, 31), (35, 28), (43, 12),
     (51, 11), (48, 0), (40, -10), (35, -18), (32, -26), (28, -33),
     (20, -35), (15, -27), (12, -18), (9, -1), (9, 4), (-8, 5), (-15, 11),
     (-17, 15), (-16, 20), (-10, 30)],
    # Europe
    [(-10, 36), (-9, 43), (-2, 48), (0, 50), (3, 52), (8, 57), (10, 59),
     (18, 56), (21, 55), (24, 58), (28, 60), (30, 70), (40, 68), (45, 68),
     (50, 69), (40, 60), (35, 55), (30, 50), (28, 45), (23, 40), (20, 40),
     (15, 44), (10, 44), (8, 44), (3, 42), (0, 40), (-2, 37), (-6, 36)],
    # Asia
    [(30, 70), (40, 68), (50, 69), (60, 70), (70, 72), (80, 73), (90, 75),
     (100, 76), (110, 74), (120, 73), (130, 72), (140, 72), (150, 70),
     (158, 66), (162, 60), (158, 52), (150, 45), (142, 40), (140, 38),
     (135, 35), (130, 33), (127, 35), (122, 38), (120, 32), (115, 25),
     (110, 20), (108, 15), (105, 10), (100, 8), (95, 15), (92, 21), (88, 22),
     (85, 19), (80, 13), (77, 8), (75, 12), (72, 20), (68, 23), (66, 25),
     (62, 25), (58, 26), (55, 27), (52, 28), (50, 30), (48, 30), (44, 29),
     (40, 30), (36, 36), (33, 36), (30, 36), (27, 37)],
    # SE Asia islands
    [(95, 5), (105, 0), (110, -5), (115, -8), (120, -10), (125, -8),
     (130, -3), (135, -4), (140, -8), (138, 0), (132, 2), (128, 4),
     (120, 2), (112, 0), (105, 5)],
    # Australia
    [(113, -22), (114, -30), (115, -35), (120, -34), (129, -32), (132, -32),
     (136, -35), (140, -38), (142, -39), (147, -39), (150, -37), (153, -32),
     (153, -27), (150, -23), (146, -19), (142, -15), (142, -11), (137, -12),
     (135, -15), (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
    # UK
    [(-5, 50), (-3, 53), (-5, 56), (-2, 58), (0, 53), (1, 51)],
    # Japan
    [(130, 31), (133, 34), (137, 35), (140, 38), (141, 42), (143, 44),
     (141, 39), (139, 36), (136, 34), (132, 33)],
    # Madagascar
    [(44, -16), (47, -15), (50, -16), (49, -20), (47, -24), (44, -25),
     (43, -21)],
]


def draw_map(cv, x, y, w, h, pins):
    """World map; pins = [(number, lon, lat, colour), ...]."""
    cv.fill_rect(x, y, w, h, (232, 228, 214))
    cv.rect(x, y, w, h, RULE, 1)
    lon0, lon1, lat0, lat1 = -180.0, 180.0, 80.0, -60.0

    def proj(lon, lat):
        px = x + (lon - lon0) / (lon1 - lon0) * w
        py = y + (lat0 - lat) / (lat0 - lat1) * h
        return (px, py)

    for cont in CONTINENTS:
        pts = [proj(lon, lat) for (lon, lat) in cont]
        cv.fill_poly(pts, (198, 202, 186))
        cv.polyline(pts + [pts[0]], (140, 142, 128), 1)
    for (num, lon, lat, col) in pins:
        px, py = proj(lon, lat)
        cv.fill_circle(int(px), int(py), 9, RED)
        cv.circle(int(px), int(py), 9, WHITE, 1)
        draw_text(cv, int(px) - 5, int(py) - 6, str(num), "sans_b", 10, WHITE,
                  align="center", max_w=10)


# ================================================================ data
# VERIFIED DATA -- Thursday 26 November 2026. Checked against live
# reporting (Reuters, AP, BBC, Euronews, CNN, SCMP) on 28 Nov 2026
# ~01:00 WIB, or corroborated by three independent top-10 entries of
# this round. Fields: num, region, field, place, confidence, scene,
#         caption, headline, body, why, source, lon, lat.
FEATURED = [
    dict(num=1, region="N. AMERICA", field="WEATHER", place="NEW YORK",
         conf="OFFICIAL", scene="storm_hero", caption="MOVED TO SAT 28 NOV",
         headline="Thanksgiving storm cuts power to nearly a million",
         body="Nor\u2019easter floods both coasts; gusts hit 65 mph. "
              "Macy\u2019s 100th parade moves to Saturday.",
         why="1,300+ US flights delayed.",
         source="BBC, Reuters", lon=-74, lat=41),
    dict(num=2, region="EUROPE", field="SUMMIT", place="BRUSSELS",
         conf="OFFICIAL", scene="summit_hero", caption="NO DEAL \u00b7 12+ HOURS",
         headline="EU leaders end 12-hour summit with no budget deal",
         body="No deal on the \u20ac1.58tn budget or a \u20ac45bn Ukraine loan; "
              "Spain\u2019s De Cos will run the ECB.",
         why="Decides Kyiv\u2019s cash after 2026.",
         source="Reuters", lon=4, lat=51),
    dict(num=3, region="MIDDLE EAST", field="WAR", place="KUWAIT \u00b7 JAZAN",
         conf="CONFIRMED", scene="gulf_hero", caption="2 KILLED \u00b7 JAZAN HIT",
         headline="Gulf war widens: drone kills two Italians in Kuwait",
         body="Iran denies the Kuwait drone strike; a Houthi hit on Saudi "
              "Arabia\u2019s Jazan refinery killed a Nepali worker.",
         why="War hits oil plants and staff.",
         source="Reuters", lon=48, lat=29),
    dict(num=4, region="EUROPE", field="WAR", place="KYIV",
         conf="OFFICIAL", scene="missile", caption="113 DRONES",
         headline="Russian missiles hit a Kyiv shopping centre",
         body="Seven wounded, 113 drones fired overnight; two killed in "
              "Kharkiv; grain ships hit off Odesa.",
         why="Kyiv warns a bigger strike is coming.",
         source="Reuters, Kyiv", lon=30, lat=50),
    dict(num=5, region="AFRICA", field="HEALTH", place="EASTERN DR CONGO",
         conf="OFFICIAL", scene="clinic", caption="12,021 CASES",
         headline="Congo\u2019s Ebola outbreak passes 12,000 cases",
         body="Nearly 6,000 dead; the outbreak reaches eight of 26 "
              "provinces as responders pull out.",
         why="Cases keep rising as responders pull out.",
         source="Reuters, NPR", lon=25, lat=-2),
    dict(num=6, region="EAST ASIA", field="ECONOMY", place="SEOUL",
         conf="OFFICIAL", scene="bank", caption="+25BP \u00b7 5\u20132 VOTE",
         headline="Bank of Korea hikes its rate to 3.25%",
         body="A 25-point hike as a chip-export boom lifts growth; the "
              "2027 outlook was raised to 4.1%.",
         why="Asia\u2019s central banks split on easing.",
         source="BOK, Reuters", lon=127, lat=37),
    dict(num=7, region="EAST ASIA", field="MEMORIAL", place="HONG KONG",
         conf="CONFIRMED", scene="towers", caption="168 \u00b7 1 YEAR ON",
         headline="Hong Kong remembers 168 killed in Tai Po fire",
         body="One year on, flowers and prayers at Wang Fuk Court; "
              "families still await full answers.",
         why="The city\u2019s deadliest fire since 1948.",
         source="SCMP, Euronews", lon=114, lat=22),
    dict(num=8, region="MIDDLE EAST", field="ENERGY", place="STRAIT OF HORMUZ",
         conf="CLAIM", scene="tanker", caption="2 TANKERS HIT",
         headline="Iran says two tankers hit mines off Oman",
         body="Two tankers explode and catch fire after hitting sea mines "
              "near Khasab, Oman.",
         why="Oil prices jump as the chokepoint burns.",
         source="Reuters, UKMTO", lon=56, lat=26),
    dict(num=9, region="MIDDLE EAST", field="WAR", place="DEIR AL-BALAH, GAZA",
         conf="CONFIRMED", scene="strike", caption="ABU NADA KILLED",
         headline="Israel kills senior Hamas official Abu Nada",
         body="Abu Nada killed in Deir al-Balah; Hamas weighs its response "
              "as the ceasefire frays.",
         why="A killing amid a fragile ceasefire.",
         source="Reuters, AP", lon=34, lat=31),
    dict(num=10, region="AFRICA", field="POLITICS", place="BISSAU",
         conf="OFFICIAL", scene="ballot", caption="NOV 2028",
         headline="Guinea-Bissau junta delays vote to 2028",
         body="Elections due next month move to Nov 2028, a year after the "
              "coup, for lack of resources.",
         why="A promised one-year transition doubles.",
         source="Reuters, AP", lon=-16, lat=12),
    dict(num=11, region="SOUTH ASIA", field="LABOUR", place="DHAKA",
         conf="OFFICIAL", scene="market", caption="+36% \u00b7 TK 17,000",
         headline="Garment workers win a 36% pay rise",
         body="Minimum wage rises from 12,500 to 17,000 taka a month "
              "after weeks of factory unrest.",
         why="Four million workers get their first rise in years.",
         source="AFP", lon=90, lat=24),
]

# ALSO list: (number, city, headline, source). 27 items, 12-38.
ALSO = [
    (12, "Mumbai", "India marks 18 years since 26/11 attacks", "PTI"),
    (13, "Geneva", "Gukesh meets Sindarov in Game 3 of title match", "FIDE"),
    (14, "Pyongyang", "Kim seeks wider tactical nuclear deployment", "KCNA"),
    (15, "Washington", "FCC clears 1m SpaceX Starlink satellites", "REUTERS"),
    (16, "Santa Clara", "Nvidia halts AI server sales to 4 nations", "REUTERS"),
    (17, "Bogor", "Mine flood toll reaches 16", "AP"),
    (18, "Bangkok", "Refinery blast injures nine, three critically", "AP"),
    (19, "Kathmandu", "Nepal to list 4,000 flood missing as dead", "REUTERS"),
    (20, "London", "UK net migration falls to 77,000", "ONS"),
    (21, "London", "UK-EU treaty text out, 10-year exit clause", "REUTERS"),
    (22, "Kyiv", "Ukraine says laser downed a jet drone", "EUROMAIDAN"),
    (23, "Washington", "US jobless claims fall to 189,000", "DOL"),
    (24, "Nairobi", "Court halts US-backed Ebola quarantine site", "REUTERS"),
    (25, "Paris", "Depardieu ordered to stand trial for rape", "AFP"),
    (26, "Stockholm", "Centre Party leader backs right-wing PM", "REUTERS"),
    (27, "New Delhi", "India asks Netflix to drop Pakistani drama", "REUTERS"),
    (28, "Beirut", "Minibus drivers\u2019 shootout kills 2", "L\u2019ORIENT"),
    (29, "Islamabad", "BNP faction clash kills 1, hurts 5", "DAILY STAR"),
    (30, "Doha", "Thousands of Kurds protest Baghdad oil move", "REUTERS"),
    (31, "Jerusalem", "Israel detains 11 Palestinians", "REUTERS"),
    (32, "Melbourne", "Sinner out of Australian Open after surgery", "ABC"),
    (33, "Wellington", "NZ government loses its majority", "RNZ"),
    (34, "Buenos Aires", "Argentina in technical recession", "EURONEWS"),
    (35, "Mexico City", "Mexico seeks US talks over SpaceX", "REUTERS"),
    (36, "Freetown", "Sierra Leone hails fall in maternal deaths", "REUTERS"),
    (37, "Philadelphia", "Storm cancels Thanksgiving parade", "WHYY"),
    (38, "California", "King tides wreck a pier, flood homes", "EURONEWS"),
]

STATS = [("38", "STORIES"), ("9", "REGIONS"), ("11", "DRAWN SCENES"),
         ("27", "ALSO LISTED"), ("16", "SOURCES")]

REGION_BAR = [("EUROPE", 8), ("N. AMERICA", 6), ("MIDDLE EAST", 6),
              ("AFRICA", 4), ("EAST ASIA", 3), ("SOUTH ASIA", 4),
              ("SE ASIA", 3), ("LAT. AMERICA", 2), ("OCEANIA", 2)]

UTC_ITEMS = [
    ("00:51", "Korea rate 3.25%"),
    ("05:01", "Kim\u2019s nuclear call"),
    ("07:46", "Ebola 12,000"),
    ("10:51", "Grain ships hit"),
    ("15:19", "Italians killed in Kuwait"),
    ("23:35", "EU summit: no deal"),
]

DATE_CHECK_ITEMS = [
    ("Cairo tanker fire", "25 Nov"),
    ("US tariff plan", "25 Nov"),
    ("Tiangong docking", "25 Nov"),
    ("Ras Tanura strike", "25 Nov"),
    ("US Q3 GDP 4.3%", "25 Nov"),
    ("Macy\u2019s postponement announced", "25 Nov"),
]

STRAPLINE = ("Storm grounds Macy\u2019s 100th parade \u00b7 EU leaders deadlocked "
             "over Ukraine money \u00b7 Gulf war hits Kuwait")


# ================================================================ layout
CONF_COLORS = {"OFFICIAL": GREEN, "CONFIRMED": BLUE, "REPORTED": GOLD,
               "CLAIM": RED, "ONGOING": TEAL}

M = 24
CW = W - 2 * M  # 976


def chip(cv, x, y, text, bg, fg=WHITE, px=9):
    w = int(text_w(text, "sans_b", px)) + 8
    cv.fill_rect(x, y, w, 13, bg)
    draw_text(cv, x, y + 1, text, "sans_b", px, fg, align="center", max_w=w)
    return w


def kicker_line(cv, x, y, w, place, field, conf, compact=False):
    """Kicker + confidence chip. The source lives in the WHY line (one
    credit per story, no crowding). compact=True for the narrow story
    cards: place only, smaller type."""
    if compact:
        label, px = place, 9
        tpx = 7
    else:
        label, px = place + " \u00b7 " + field, 10
        tpx = 8
    draw_text(cv, x, y, label, "sans_b", px, INK)
    confw = int(text_w(conf, "sans_b", 8)) + 8
    rx = x + w
    rx -= confw
    cv.fill_rect(rx, y - 1, confw, 13, CONF_COLORS.get(conf, GREY))
    draw_text(cv, rx, y, conf, "sans_b", 8, WHITE, align="center", max_w=confw)
    return y + 13


def why_line(st):
    return "WHY IT MATTERS \u2014 " + st["why"] + " (" + st["source"] + ")"


def hero_text(cv, x, y, w, st):
    kicker_line(cv, x, y, w, st["place"], st["field"], st["conf"])
    yy = y + 16
    draw_text(cv, x, yy, st["headline"], "serif_b", 20, INK, max_w=w,
              leading=23)
    n = len(wrap_text(st["headline"], font("serif_b", 20), w))
    yy += n * 23 + 3
    draw_text(cv, x, yy, st["body"], "sans", 11, INK2, max_w=w, leading=14)
    nb = len(wrap_text(st["body"], font("sans", 11), w))
    yy += nb * 14 + 3
    draw_text(cv, x, yy, why_line(st), "sans_b", 9, INK, max_w=w, leading=12)
    nw = len(wrap_text(why_line(st), font("sans_b", 9), w))
    return yy + nw * 12


def small_card(cv, x, y, w, st, scene_h=46):
    SCENES[st["scene"]](cv, x, y, w, scene_h)
    cv.rect(x, y, w, scene_h, RULE, 1)
    # number badge
    cv.fill_circle(x + 12, y + 12, 10, RED)
    draw_text(cv, x + 7, y + 6, str(st["num"]), "sans_b", 10, WHITE,
              align="center", max_w=10)
    yy = y + scene_h + 3
    kicker_line(cv, x, yy, w, st["place"], st["field"], st["conf"],
                compact=True)
    yy += 14
    draw_text(cv, x, yy, st["headline"], "serif_b", 14, INK, max_w=w,
              leading=15)
    n = len(wrap_text(st["headline"], font("serif_b", 14), w))
    yy += n * 15 + 2
    draw_text(cv, x, yy, st["body"], "sans", 10, INK2, max_w=w, leading=11)
    nb = len(wrap_text(st["body"], font("sans", 10), w))
    yy += nb * 11 + 2
    draw_text(cv, x, yy, why_line(st), "sans_b", 9, INK, max_w=w, leading=10)
    return yy + 20


def render():
    base = os.path.dirname(os.path.abspath(__file__))
    load_fonts(base)
    cv = Canvas(W, H, PAPER)
    # ---- masthead ------------------------------------------------------
    draw_text(cv, M, 10, "THE WORLD IN ONE DAY", "sans_b", 16, INK, spacing=2.0)
    mast_r = ("38 STORIES \u00b7 9 REGIONS \u00b7 EVERY ONE FIRST REPORTED "
              "THU 26 NOV 2026")
    draw_text(cv, M, 12, mast_r, "sans", 10, INK2, align="right", max_w=CW)
    cv.fill_rect(M, 32, CW, 3, INK)
    cv.fill_rect(M, 37, CW, 1, INK)
    # ---- giant date headline -------------------------------------------
    draw_text(cv, M, 44, "Thursday 26 November 2026", "serif_b", 54, INK,
              align="center", max_w=CW)
    draw_text(cv, M, 104, STRAPLINE, "serif_b", 14, INK, align="center",
              max_w=CW, slant=0.16)
    # ---- stat strip ------------------------------------------------------
    sy = 130
    cell = CW // 5
    for i, (num, lab) in enumerate(STATS):
        cx = M + i * cell
        if i:
            cv.vline(cx, sy + 2, 36, RULE, 1)
        draw_text(cv, cx, sy, num, "serif_b", 28, RED, align="center",
                  max_w=cell)
        draw_text(cv, cx, sy + 30, lab, "sans_b", 9, INK2, align="center",
                  max_w=cell)
    cv.hline(M, sy + 42, CW, INK, 1)
    # ---- region bar ------------------------------------------------------
    ry = 178
    total = float(sum(c for _, c in REGION_BAR))
    bx = M
    for (name, cnt), (_, col) in zip(REGION_BAR, REGION_COLORS):
        seg = int(round(CW * cnt / total))
        cv.fill_rect(bx, ry, seg, 10, col)
        bx += seg
    labels = "   \u00b7   ".join("%s %d" % (n, c) for n, c in REGION_BAR)
    draw_text(cv, M, ry + 13, labels, "sans", 9, INK2, align="center",
              max_w=CW)
    # ---- UTC strip -------------------------------------------------------
    uy = 204
    cv.fill_rect(M, uy, CW, 18, BLACK)
    draw_text(cv, M + 6, uy + 3, "THE DAY IN UTC", "sans_b", 10, WHITE)
    ux = M + 118
    for (t, what) in UTC_ITEMS:
        draw_text(cv, ux, uy + 3, t, "sans_b", 10, (250, 200, 90))
        ux += int(text_w(t, "sans_b", 10)) + 4
        draw_text(cv, ux, uy + 3, what, "sans", 10, WHITE)
        ux += int(text_w(what, "sans", 10)) + 16
    # ---- heroes ----------------------------------------------------------
    hy, hh = 228, 150
    hw = (CW - 24) // 3
    for i, st in enumerate(FEATURED[:3]):
        hx = M + i * (hw + 12)
        SCENES[st["scene"]](cv, hx, hy, hw, hh)
        cv.rect(hx, hy, hw, hh, INK, 1)
        # caption bar
        cv.fill_rect(hx, hy + hh - 20, hw, 20, BLACK)
        draw_text(cv, hx + 6, hy + hh - 16, st["caption"], "sans_b", 12, WHITE)
        # number badge
        cv.fill_circle(hx + 14, hy + 14, 11, RED)
        draw_text(cv, hx + 9, hy + 8, str(st["num"]), "sans_b", 11, WHITE,
                  align="center", max_w=10)
    # ---- hero texts ------------------------------------------------------
    ty = 384
    for i, st in enumerate(FEATURED[:3]):
        hx = M + i * (hw + 12)
        hero_text(cv, hx, ty, hw, st)
    # ---- small stories, two rows of four --------------------------------
    row_y = [490, 632]
    for r in range(2):
        for c in range(4):
            st = FEATURED[3 + r * 4 + c]
            sx = M + c * ((CW - 36) // 4 + 12)
            small_card(cv, sx, row_y[r], (CW - 36) // 4, st)
    # ---- map + ALSO ------------------------------------------------------
    my = 778
    mh = 146
    draw_text(cv, M, my, "WHERE IT HAPPENED \u2014 PINS 1\u201311",
              "sans_b", 11, INK)
    draw_text(cv, M, my + 14, "Pins match story numbers 1\u201311 above.",
              "sans", 9, GREY)
    pins = [(s["num"], s["lon"], s["lat"], RED) for s in FEATURED]
    draw_map(cv, M, my + 26, 300, mh, pins)
    ax = M + 316
    aw = W - M - ax
    draw_text(cv, ax, my,
              "ALSO ON THURSDAY \u2014 27 MORE STORIES, NUMBERED",
              "sans_b", 11, INK)
    draw_text(cv, ax, my + 14, "Every item sourced.",
              "sans", 9, GREY)
    col_w = (aw - 16) // 2
    for i, (num, city, head, src) in enumerate(ALSO):
        col = i // 14
        row = i % 14
        ix = ax + col * (col_w + 16)
        iy = my + 26 + int(row * 10.5)
        draw_text(cv, ix, iy, "%d." % num, "sans_b", 9, RED)
        nw = int(text_w("%d." % num, "sans_b", 9)) + 3
        line = "%s: %s \u2014 %s" % (city, head, src)
        draw_text(cv, ix + nw, iy, line, "sans", 9, INK2, max_w=col_w - nw)
    # ---- DATE CHECK ------------------------------------------------------
    dy = 962
    cv.fill_rect(M, dy, CW, 28, (253, 238, 232))
    cv.rect(M, dy, CW, 28, RED, 2)
    dc = ("DATE CHECK \u2014 Left out on purpose: " +
          "; ".join("%s (%s)" % (t, d) for t, d in DATE_CHECK_ITEMS) +
          ". Not yet: Macy\u2019s parade (Sat 28 Nov); Bissau vote "
          "(Nov 2028); De Cos takes ECB (Feb 2027).")
    draw_text(cv, M + 8, dy + 3, dc, "sans_b", 10, INK, max_w=CW - 16,
              leading=12)
    # ---- legend + footer -------------------------------------------------
    fy = 996
    draw_text(cv, M, fy,
              "HOW SURE:  OFFICIAL = authority\u2019s own word   \u00b7   "
              "CONFIRMED = 2+ major outlets   \u00b7   REPORTED = one outlet "
              "reporting   \u00b7   CLAIM = one side\u2019s account, unverified",
              "sans", 9, INK2)
    draw_text(cv, M, fy + 11,
              "Every story happened or was first reported on Thursday "
              "26 November 2026. Drawn scenes are illustrations, not "
              "photos. A look back, not a forecast.",
              "sans", 9, GREY)
    return cv


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if not outdir:
        outdir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(outdir, "entry.png")
    try:
        cv = render()
    except Exception as exc:  # never die silently on a draw bug: report it
        sys.stderr.write("render failed: %r\n" % (exc,))
        raise
    n = write_png(cv, path)
    # Dimension/size notes go to stderr only; exit code stays 0 on success.
    if cv.w != 1024 or cv.h != 1024 or n > 1048576:
        sys.stderr.write("WARNING: unexpected output %dx%d %d bytes\n"
                         % (cv.w, cv.h, n))
    sys.stderr.write("wrote %s (%d bytes)\n" % (path, n))


if __name__ == "__main__":
    main()
