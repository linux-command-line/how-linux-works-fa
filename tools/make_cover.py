#!/usr/bin/env python3
"""Draw the covers of the Persian edition as outline-only SVG (10 units = 1 mm):
cover.svg (front, 170 x 240 mm) and cover_wrap.svg (front, spine and back with bleed).
The artwork is original to this project: an exploded view of a Linux system.  Text is
shaped with HarfBuzz and written as paths, so no installed font is needed.
usage: make_cover.py"""
import math
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from common import BOOK, load_yaml, write_atomic

W, H, BLEED = 1700, 2400, 30
INK, PAPER, AMBER, AQUA, CORAL = "#0a1a2f", "#f4f7f8", "#ffb23f", "#6fe0d2", "#ff6f5e"
C, S = 0.866, 0.44                          # projection of the two ground axes
FONTS = {}

# ---------- text ----------
def font(weight):
    if weight not in FONTS:
        path = BOOK / f"assets/fonts/Vazirmatn-{weight}.ttf"
        tt = TTFont(path)
        FONTS[weight] = (hb.Font(hb.Face(hb.Blob.from_file_path(str(path)))), tt.getGlyphSet(),
                         tt.getGlyphOrder(), tt["head"].unitsPerEm)
    return FONTS[weight]

def text(s, x, y, size, fill, weight="Regular", anchor="end", matrix=None):
    """One line in one direction.  With matrix, x and y are ignored and the baseline starts
    (or ends, or is centred) at the matrix origin."""
    face, glyphs, order, upem = font(weight)
    buf = hb.Buffer(); buf.add_str(s); buf.guess_segment_properties(); hb.shape(face, buf)
    k = size / upem
    width = sum(p.x_advance for p in buf.glyph_positions) * k
    pen_x = (0 if matrix else x) - {"start": 0, "middle": width / 2, "end": width}[anchor]
    base = 0 if matrix else y
    out = []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        pen = SVGPathPen(glyphs); glyphs[order[info.codepoint]].draw(pen)
        if pen.getCommands():
            out.append(f'<path transform="translate({pen_x + pos.x_offset * k:.1f} {base - pos.y_offset * k:.1f}) '
                       f'scale({k:.5f} {-k:.5f})" d="{pen.getCommands()}"/>')
        pen_x += pos.x_advance * k
    t = f' transform="matrix({" ".join(f"{v:.3f}" for v in matrix)})"' if matrix else ""
    return f'<g fill="{fill}"{t}>{"".join(out)}</g>'

# ---------- isometric primitives ----------
class Iso:
    def __init__(self, cx, cy): self.cx, self.cy = cx, cy
    def p(self, x, y, z=0): return (self.cx + (x - y) * C, self.cy + (x + y) * S - z)
    def poly(self, pts, fill, extra=""):
        d = " ".join(f"{a:.1f},{b:.1f}" for a, b in (self.p(*q) for q in pts))
        return f'<polygon points="{d}" fill="{fill}" {extra}/>'
    def line(self, pts, stroke, width, extra=""):
        d = " ".join(f"{a:.1f},{b:.1f}" for a, b in (self.p(*q) for q in pts))
        return f'<polyline points="{d}" fill="none" stroke="{stroke}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round" {extra}/>'
    def box(self, x, y, z, dx, dy, dz, top, left, right, edge=""):
        e = f'stroke="{edge}" stroke-width="3" stroke-linejoin="round"' if edge else ""
        return (self.poly([(x, y + dy, z), (x + dx, y + dy, z), (x + dx, y + dy, z + dz), (x, y + dy, z + dz)], left, e)
                + self.poly([(x + dx, y, z), (x + dx, y + dy, z), (x + dx, y + dy, z + dz), (x + dx, y, z + dz)], right, e)
                + self.poly([(x, y, z + dz), (x + dx, y, z + dz), (x + dx, y + dy, z + dz), (x, y + dy, z + dz)], top, e))
    def ring(self, x, y, z, r, n=48):
        return [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n), z) for i in range(n)]
    def cylinder(self, x, y, z, r, h, top, side, edge=""):
        e = f'stroke="{edge}" stroke-width="2"' if edge else ""
        return "".join(self.poly(self.ring(x, y, z + i, r), side) for i in range(0, h, 3)) + self.poly(self.ring(x, y, z + h, r), top, e)
    def gear(self, x, y, z, r, teeth, h, top, side, turn=0):
        def outline(zz):
            pts = []
            for i in range(teeth):
                a = turn + 2 * math.pi * i / teeth
                for frac, rr in ((0, .80), (.18, 1), (.46, 1), (.64, .80)):
                    b = a + frac * 2 * math.pi / teeth
                    pts.append((x + rr * r * math.cos(b), y + rr * r * math.sin(b), zz))
            return pts
        o = "".join(self.poly(outline(z + i), side) for i in range(0, h, 3))
        o += self.poly(outline(z + h), top, f'stroke="{side}" stroke-width="2"')
        o += self.poly(self.ring(x, y, z + h, r * .42), side) + self.poly(self.ring(x, y, z + h, r * .18), top)
        return o
    def on_left(self, x, y, z):             # text lying on a face that runs along the x axis
        a, b = self.p(x, y, z); return (C, S, 0, 1, a, b)
    def on_right(self, x, y, z):            # ... and on a face that runs along the y axis
        a, b = self.p(x, y, z); return (C, -S, 0, 1, a, b)

N = 700                                      # side of a layer
def slab(g, top, left, right, edge, fa, en, ink):
    return (g.box(0, 0, -74, N, N, 74, top, left, right, edge)
            + text(fa, 0, 0, 50, ink, "ExtraBold", "middle", g.on_left(N / 2, N, -20))
            + text(en, 0, 0, 40, ink, "Bold", "middle", g.on_right(N, N / 2, -22)))

def hardware(g):
    o = [slab(g, "#14695f", "#0f534c", "#0b403b", AQUA, "سخت‌افزار", "hardware", PAPER)]
    for pts in ([(40, 560), (200, 560), (260, 470), (360, 470)], [(40, 610), (320, 610), (420, 520)],
                [(520, 660), (520, 520), (440, 440)], [(660, 420), (560, 420), (470, 330)],
                [(120, 40), (120, 160), (240, 280)], [(380, 40), (380, 120), (330, 190)]):
        o.append(g.line([(a, b, 1) for a, b in pts], AQUA, 5, 'opacity="0.6"'))
        o.append(g.poly(g.ring(pts[0][0], pts[0][1], 1, 11, 16), AQUA))
    # memory modules
    for i in range(4):
        o.append(g.box(55 + i * 48, 400, 0, 22, 210, 58, "#d9f7f2", "#1d9486", "#23b0a0"))
        for k in range(4):
            o.append(g.box(77 + i * 48, 416 + k * 48, 12, 2, 30, 34, INK, INK, INK))
    # disk with its arm
    o.append(g.cylinder(530, 180, 0, 140, 26, "#c9d6df", "#667f90", PAPER))
    for r in (112, 82, 52):
        o.append(g.line(g.ring(530, 180, 27, r) + [(530 + r, 180, 27)], "#7d97a8", 3))
    o.append(g.cylinder(530, 180, 27, 24, 14, INK, "#37546b"))
    o.append(g.line([(665, 320, 46), (560, 222, 46)], AMBER, 17) + g.cylinder(665, 320, 0, 22, 48, AMBER, "#b5721a"))
    # processor
    for k in range(9):
        o.append(g.box(325 + k * 26, 340, 2, 10, 210, 8, AMBER, "#b5721a", "#b5721a"))
        o.append(g.box(300, 365 + k * 20, 2, 260, 8, 8, AMBER, "#b5721a", "#b5721a"))
    o.append(g.box(320, 360, 8, 220, 170, 42, "#27405c", "#13253b", "#0d1b2d", AQUA))
    o.append(text("CPU", 0, 0, 62, PAPER, "ExtraBold", "middle", (C, S, -C, S, *g.p(430, 445, 51))))
    # network port
    o.append(g.box(560, 560, 0, 100, 90, 66, "#d5dee5", "#8499a8", "#9fb2c0"))
    o.append(g.poly([(582, 650, 12), (638, 650, 12), (638, 650, 48), (582, 650, 48)], INK))
    return "".join(o)

def kernel(g):
    o = [slab(g, "#ffbe55", "#e8922a", "#c4731a", "#ffe1ac", "هستهٔ لینوکس", "kernel", INK)]
    # page table
    for i in range(4):
        for j in range(4):
            hot = (i * 3 + j * 5) % 7 < 3
            o.append(g.box(40 + i * 48, 385 + j * 48, 0, 38, 38, 26 if hot else 10,
                           CORAL if hot else "#fff0d2", "#b9453a" if hot else "#d99a45", "#cf5347" if hot else "#e8ad58"))
    # file tree
    root = (520, 70)
    for child in ((430, 210), (545, 230), (650, 190)):
        o.append(g.line([(*root, 14), (*child, 14)], INK, 8))
    for x, y in ((510, 300), (600, 300)):
        o.append(g.line([(545, 230, 14), (x, y, 14)], INK, 8))
    for x, y in (root, (430, 210), (545, 230), (650, 190), (510, 300), (600, 300)):
        o.append(g.box(x - 26, y - 26, 0, 52, 52, 30, PAPER, "#8fa6b8", "#b6c8d6", INK))
    # scheduler: meshed gears
    o.append(g.gear(405, 420, 0, 135, 14, 40, "#1d3557", "#0b1b30", .12))
    o.append(g.gear(450, 605, 0, 76, 9, 40, "#2b4c74", "#13294a", .35))
    o.append(g.gear(300, 615, 0, 58, 8, 40, "#f4f7f8", "#8fa6b8", .05))
    # driver pipes
    for k, col in enumerate((INK, "#14695f", CORAL)):
        o.append(g.line([(700, 370 + k * 55, 20), (625 - k * 32, 370 + k * 55, 20), (625 - k * 32, 670, 20)], col, 19))
    return "".join(o)

def window(g, x0, x1, y, z, h, lines, accent):
    """A terminal window standing on the top layer."""
    face = [(x0, y, z), (x1, y, z), (x1, y, z + h), (x0, y, z + h)]
    o = [g.poly([(a, b - 14, c) for a, b, c in face], "#06101d"),
         g.poly(face, "#0d2038", f'stroke="{accent}" stroke-width="5" stroke-linejoin="round"'),
         g.poly([(x0, y, z + h - 34), (x1, y, z + h - 34), (x1, y, z + h), (x0, y, z + h)], accent)]
    for k in range(3):
        a, b = g.p(x0 + 24 + k * 24, y, z + h - 17)
        o.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="7" fill="{INK}"/>')
    for i, s in enumerate(lines):
        o.append(text(s, 0, 0, 33, PAPER if i == 0 else AQUA, "Medium", "start", g.on_left(x0 + 24, y, z + h - 76 - i * 40)))
    return "".join(o)

def userland(g):
    o = [slab(g, "#e6f6f7", "#a6d8dd", "#7fc0c9", PAPER, "فضای کاربر", "user space", INK)]
    for k in range(1, 7):
        o.append(g.line([(k * 100, 0, 1), (k * 100, N, 1)], "#b7dde1", 3))
        o.append(g.line([(0, k * 100, 1), (N, k * 100, 1)], "#b7dde1", 3))
    o.append(window(g, 50, 320, 150, 0, 180, ["$ ps aux", "init  sshd", "bash  cron"], AQUA))
    o.append(window(g, 370, 650, 270, 0, 190, ["$ ls /dev", "sda  tty0", "null  zero"], AMBER))
    o.append(window(g, 80, 420, 570, 0, 180, ["$ ssh pi@host", "$ make -j4"], CORAL))
    for x, y, col in ((555, 520, CORAL), (625, 450, AMBER), (520, 620, "#1d9486")):
        o.append(g.box(x, y, 0, 54, 54, 54, PAPER, col, col, INK))
    return "".join(o)

def streams(lower, upper, pts, colour):
    """System calls: dashed paths rising from one layer to the next, with packets on them."""
    o = []
    for i, (x, y) in enumerate(pts):
        a, b = lower.p(x, y, 0); c = upper.p(x, y, -74)[1]
        o.append(f'<path d="M{a:.1f} {b:.1f}V{c:.1f}" stroke="{colour}" stroke-width="16" opacity="0.18"/>'
                 f'<path d="M{a:.1f} {b:.1f}V{c:.1f}" stroke="{colour}" stroke-width="5" stroke-dasharray="4 17" stroke-linecap="round"/>'
                 f'<circle cx="{a:.1f}" cy="{b:.1f}" r="11" fill="{colour}"/>')
        t = b + (c - b) * (.3 + .16 * (i % 3))
        o.append(f'<path d="M{a - 13:.1f} {t:.1f}l13 -13 13 13 -13 13z" fill="{PAPER}" stroke="{colour}" stroke-width="4"/>')
    return "".join(o)

def artwork(top):
    """The exploded view; top = y of the back corner of the uppermost layer."""
    user, kern, hard = (Iso(W / 2, top + k * 410) for k in range(3))
    o = []
    for corner in ((0, 0), (N, 0), (0, N), (N, N)):      # assembly guides
        x, y = user.p(*corner, -74)
        o.append(f'<path d="M{x:.1f} {y:.1f}V{hard.p(*corner)[1]:.1f}" stroke="{PAPER}" stroke-width="3" stroke-dasharray="3 12" opacity="0.35"/>')
    o.append(hardware(hard))
    o.append(streams(hard, kern, [(30, 660), (690, 480), (690, 60)], AQUA))
    o.append(kernel(kern))
    o.append(streams(kern, user, [(25, 660), (680, 400), (665, 40)], AMBER))
    o.append(userland(user))
    return "".join(o)

def background(w, h, glow_x):
    o = [f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0a1a2f"/>'
         f'<stop offset="1" stop-color="#112f4a"/></linearGradient>'
         f'<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{glow_x}" cy="1400" r="900">'
         f'<stop offset="0" stop-color="#2a6f86" stop-opacity="0.75"/><stop offset="1" stop-color="#2a6f86" stop-opacity="0"/></radialGradient></defs>'
         f'<rect width="{w}" height="{h}" fill="url(#bg)"/><rect width="{w}" height="{h}" fill="url(#glow)"/>']
    step, slope = 110, S / C
    d = []
    for k in range(-int(w * slope / step) - 1, int(h / step) + int(w * slope / step) + 2):
        d.append(f"M0 {k * step}L{w} {k * step + w * slope:.0f}M0 {k * step}L{w} {k * step - w * slope:.0f}")
    o.append(f'<path d="{"".join(d)}" stroke="#8fd8ff" stroke-width="1.5" opacity="0.07" fill="none"/>')
    return "".join(o)

# ---------- faces ----------
def front(meta):
    right, left = W - 110, 110
    return "".join([
        text("لینوکس", right, 350, 330, PAPER, "ExtraBold"),
        text("چگونه کار می‌کند؟", right, 545, 150, AMBER, "ExtraBold"),
        text(meta["subtitle_fa"], right, 665, 60, PAPER, "Medium"),
        f'<rect x="{left}" y="112" width="270" height="76" rx="38" fill="none" stroke="{AQUA}" stroke-width="4"/>',
        text("ویراست سوم", left + 135, 164, 40, AQUA, "Bold", "middle"),
        text(meta["author"], left, 665, 64, AQUA, "Bold", "start"),
        f'<g transform="translate({W / 2} 790) scale(.9) translate({-W / 2} -790)">{artwork(790)}</g>',
        f'<rect x="{left}" y="2196" width="{right - left}" height="4" fill="{AMBER}"/>',
        text("ترجمهٔ " + meta["translator"], right, 2292, 92, PAPER, "ExtraBold"),
        text(meta["website"], left, 2288, 48, AQUA, "Bold", "start")])

def spine(meta, width):
    """Read from top to bottom; drawn in a box width x H."""
    def along(s, pos, size, fill, weight, anchor):
        # Persian runs right to left, so this turn makes it start at the upper end
        return text(s, 0, 0, size, fill, weight, anchor, (0, -1, 1, 0, width / 2 + size * .32, pos))
    k = width / 2
    return "".join([
        f'<rect y="{-BLEED}" width="{width}" height="{H + 2 * BLEED}" fill="#07121f" opacity="0.65"/>',
        f'<rect x="{k - 60}" y="120" width="120" height="10" fill="{AMBER}"/>',
        along(meta["title_fa"], 190, 88, PAPER, "ExtraBold", "end"),
        along(meta["author"], 1390, 50, AQUA, "Bold", "middle"),
        along("ترجمهٔ " + meta["translator"], 2140, 58, AMBER, "Bold", "start"),
        "".join(f'<path d="M{k} {y}l70 35 -70 35 -70 -35z" fill="{c}"/>' for y, c in ((2190, "#e6f6f7"), (2225, AMBER), (2260, "#1d9486")))])

BACK_TEXT = ["وقتی فرمانی را در پوسته می‌نویسید، پشت صحنه چه می‌گذرد؟",
             "سامانه چگونه بوت می‌شود، دیسک چگونه پرونده می‌شود",
             "و بسته‌ها چگونه راهشان را در شبکه پیدا می‌کنند؟",
             "این کتاب لینوکس را از درون نشانتان می‌دهد تا به‌جای",
             "حفظ‌کردن دستورها، کار سامانه را بفهمید و هنگام",
             "خرابی بدانید کجا را باید نگاه کنید."]
TOPICS = ["هسته، فرایندها و فراخوان‌های سیستمی", "دستگاه‌ها، دیسک‌ها و سامانه‌های پرونده",
          "بوت، systemd و پیکربندی سامانه", "شبکه و سرویس‌های آن",
          "اسکریپت پوسته و ابزارهای توسعه", "دسکتاپ، چاپ و مجازی‌سازی"]

def back(meta):
    right, left = W - 130, 130
    o = [text("درون لینوکس را ببینید", right, 320, 112, PAPER, "ExtraBold"),
         f'<rect x="{right - 300}" y="380" width="300" height="12" fill="{AMBER}"/>']
    o += [text(s, right, 500 + i * 92, 54, PAPER) for i, s in enumerate(BACK_TEXT)]
    o.append(text("در این کتاب", right, 1180, 64, AMBER, "ExtraBold"))
    for i, s in enumerate(TOPICS):
        y = 1300 + i * 98
        o.append(f'<path d="M{right - 26} {y - 40}l26 13 -26 13 -26 -13z" fill="{AQUA}"/>')
        # a Latin word inside a right-to-left line is shaped as its own run
        if "systemd" in s:
            a, b = s.split("systemd")
            x = right - 80
            for part in (a.strip(), "systemd", b.strip()):
                face, _, _, upem = font("Medium")
                buf = hb.Buffer(); buf.add_str(part); buf.guess_segment_properties(); hb.shape(face, buf)
                o.append(text(part, x, y, 52, PAPER, "Medium"))
                x -= sum(p.x_advance for p in buf.glyph_positions) * 52 / upem + 16
        else:
            o.append(text(s, right - 80, y, 52, PAPER, "Medium"))
    o += [f'<path d="M{left} 1960H{right}" stroke="{AQUA}" stroke-width="3"/>',
          text(f'نوشتهٔ {meta["author_fa"]}', right, 2060, 54, PAPER, "Bold"),
          text(f'ترجمهٔ {meta["translator"]}', right, 2150, 54, PAPER, "Bold"),
          text("تارنمای رسمی ترجمه و آخرین اصلاحات", right, 2260, 40, AQUA, "Medium"),
          text(meta["website"], right, 2325, 52, PAPER, "ExtraBold")]
    o.append(text("CC BY-NC-ND 4.0", left, 2325, 40, AQUA, "Bold", "start"))
    mark = Iso(left + 190, 2060)
    for k, (c1, c2, c3) in enumerate((("#14695f", "#0f534c", "#0b403b"), ("#ffbe55", "#e8922a", "#c4731a"), ("#e6f6f7", "#a6d8dd", "#7fc0c9"))):
        o.append(mark.box(0, 0, k * 62, 190, 190, 22, c1, c2, c3))
    return "".join(o)

def svg(w, h, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w / 10:g}mm" height="{h / 10:g}mm" role="img">'
            f'<title>{label}</title>{body}</svg>\n')

def main():
    meta = load_yaml(BOOK / "meta/book.yaml")
    label = f'{meta["title_fa"]} {meta["author"]}، ترجمهٔ {meta["translator"]}'
    sp = round(meta["spine_mm"] * 10)
    write_atomic(BOOK / "assets/cover/cover.svg", svg(W, H, background(W, H, W / 2) + front(meta), label))
    # right-hand binding: seen from outside, the front is on the left and the back on the right
    ww, wh = 2 * BLEED + 2 * W + sp, 2 * BLEED + H
    body = (background(ww, wh, BLEED + W / 2)
            + f'<g transform="translate({BLEED} {BLEED})">{front(meta)}</g>'
            + f'<g transform="translate({BLEED + W} {BLEED})">{spine(meta, sp)}</g>'
            + f'<g transform="translate({BLEED + W + sp} {BLEED})">{back(meta)}</g>')
    write_atomic(BOOK / "assets/cover/cover_wrap.svg", svg(ww, wh, body, label))

if __name__ == "__main__":
    main()
