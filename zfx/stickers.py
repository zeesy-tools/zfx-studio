"""Animated stickers drawn from scratch: no emoji font, no downloaded artwork."""
import math
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from . import text as T
from .core import ZfxError
from .effects import clamp, ease, effect, off_face, out_back, rgb, unit, xy
from .kit import place

INK, WHITE, GOLD, RED, ORANGE = (28, 27, 36), (255, 255, 255), (246, 190, 70), (240, 66, 84), (255, 138, 52)
GREEN, BLUE, VIOLET, PINK, SKIN, GREY = (38, 184, 122), (62, 134, 245), (124, 92, 255), (255, 110, 158), (255, 205, 92), (196, 201, 214)


class Pen:
    """Draws in a 100 x 100 space on a large canvas."""

    def __init__(self, px):
        self.k = px / 100
        self.im = Image.new("RGBA", (px, px), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def _p(self, pts):
        return [(x * self.k, y * self.k) for x, y in pts]

    def poly(self, pts, col):
        self.d.polygon(self._p(pts), fill=col)

    def oval(self, x0, y0, x1, y1, col):
        self.d.ellipse((x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k), fill=col)

    def box(self, x0, y0, x1, y1, col, r=0):
        self.d.rounded_rectangle((x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k), r * self.k, fill=col)

    def line(self, pts, col, w):
        self.d.line(self._p(pts), fill=col, width=max(1, int(w * self.k)), joint="curve")
        for x, y in (pts[0], pts[-1]):
            self.oval(x - w / 2, y - w / 2, x + w / 2, y + w / 2, col)

    def arc(self, x0, y0, x1, y1, a, b, col, w):
        self.d.arc((x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k), a, b, fill=col, width=max(1, int(w * self.k)))

    def star(self, cx, cy, r, n, inner, col, turn=0.0):
        pts = []
        for i in range(n * 2):
            a = math.pi * i / n - math.pi / 2 + turn
            q = r if i % 2 == 0 else r * inner
            pts.append((cx + math.cos(a) * q, cy + math.sin(a) * q))
        self.poly(pts, col)


def heart(p, col=RED, cx=50, cy=50, r=2.45):
    p.poly([(cx + 16 * math.sin(t) ** 3 * r, cy - (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) * r) for t in np.linspace(0, 2 * math.pi, 90)], col)


def _face(p, mouth, eyes="dot"):
    p.oval(8, 8, 92, 92, SKIN)
    if eyes == "dot":
        p.oval(30, 34, 40, 48, INK), p.oval(60, 34, 70, 48, INK)
    elif eyes == "shut":
        p.arc(24, 34, 44, 54, 200, 340, INK, 5), p.arc(56, 34, 76, 54, 200, 340, INK, 5)
    elif eyes == "hearts":
        heart(p, RED, 33, 40, 0.72), heart(p, RED, 67, 40, 0.72)
    elif eyes == "wide":
        for x in (34, 66):
            p.oval(x - 10, 28, x + 10, 50, WHITE), p.oval(x - 4, 35, x + 4, 45, INK)
    mouth(p)


def _open(p):
    p.d.pieslice((26 * p.k, 36 * p.k, 74 * p.k, 82 * p.k), 0, 180, fill=(120, 30, 44))
    p.d.pieslice((36 * p.k, 62 * p.k, 64 * p.k, 82 * p.k), 180, 360, fill=PINK)


def _drop(p, cx, cy, r, col):
    p.oval(cx - r, cy - r, cx + r, cy + r, col)
    p.poly([(cx - r * 0.9, cy - r * 0.42), (cx, cy - r * 2.3), (cx + r * 0.9, cy - r * 0.42)], col)


def s_heart(p): heart(p), p.oval(24, 24, 38, 36, (255, 150, 165))
def s_star(p): p.star(50, 53, 45, 5, 0.5, GOLD), p.star(50, 53, 26, 5, 0.5, (255, 220, 130))
def s_fire(p): _drop(p, 50, 64, 28, ORANGE), _drop(p, 34, 68, 17, ORANGE), _drop(p, 66, 68, 16, ORANGE), _drop(p, 50, 73, 15, (255, 214, 100))
def s_check(p): p.oval(8, 8, 92, 92, GREEN), p.line([(29, 52), (44, 67), (72, 35)], WHITE, 11)
def s_cross(p): p.oval(8, 8, 92, 92, RED), p.line([(33, 33), (67, 67)], WHITE, 11), p.line([(67, 33), (33, 67)], WHITE, 11)
def s_question(p): p.oval(8, 8, 92, 92, VIOLET), p.arc(33, 24, 67, 56, 160, 410, WHITE, 10), p.line([(50, 55), (50, 62)], WHITE, 10), p.oval(44, 70, 56, 82, WHITE)
def s_exclaim(p): p.poly([(50, 8), (95, 88), (5, 88)], ORANGE), p.line([(50, 36), (50, 60)], WHITE, 10), p.oval(44, 69, 56, 81, WHITE)
def s_arrow(p): p.line([(50, 12), (50, 66)], RED, 17), p.poly([(20, 56), (80, 56), (50, 92)], RED)
def s_sparkle(p): p.star(44, 54, 40, 4, 0.22, GOLD), p.star(79, 24, 18, 4, 0.25, (255, 232, 170)), p.star(80, 80, 12, 4, 0.25, (255, 232, 170))


def s_diamond(p):
    top, mid, low = [(28, 16), (72, 16)], [(8, 40), (34, 40), (66, 40), (92, 40)], (50, 92)
    p.poly([*top, mid[3], low, mid[0]], (96, 196, 240))
    p.poly([top[0], mid[0], mid[1]], (168, 228, 252)), p.poly([(50, 16), mid[1], mid[2]], (214, 244, 255)), p.poly([top[1], mid[2], mid[3]], (132, 212, 246))
    p.poly([mid[1], mid[2], low], (150, 220, 248)), p.poly([mid[2], mid[3], low], (70, 166, 222))


def s_ring(p):
    p.arc(18, 32, 82, 96, 0, 360, GOLD, 9), p.arc(22, 36, 78, 92, 190, 260, (255, 226, 150), 3)
    p.poly([(38, 10), (62, 10), (72, 22), (50, 42), (28, 22)], (120, 210, 246)), p.poly([(38, 10), (62, 10), (57, 22), (43, 22)], (220, 246, 255))


def s_crown(p): p.poly([(10, 30), (30, 52), (50, 16), (70, 52), (90, 30), (82, 82), (18, 82)], GOLD), p.box(18, 74, 82, 86, (226, 160, 44), 3), p.oval(44, 56, 56, 68, RED), p.oval(24, 60, 33, 69, BLUE), p.oval(67, 60, 76, 69, BLUE)
def s_bell(p): p.oval(41, 76, 59, 94, (214, 150, 40)), p.d.pieslice((22 * p.k, 14 * p.k, 78 * p.k, 86 * p.k), 180, 360, fill=GOLD), p.poly([(22, 50), (78, 50), (90, 78), (10, 78)], GOLD), p.oval(43, 6, 57, 20, GOLD)
def s_pin(p): p.oval(20, 8, 80, 68, RED), p.poly([(25, 54), (75, 54), (50, 95)], RED), p.oval(37, 25, 63, 51, WHITE)
def s_cart(p): p.line([(8, 20), (22, 20), (36, 66), (80, 66)], INK, 7), p.poly([(25, 30), (92, 30), (82, 58), (34, 58)], BLUE), p.oval(34, 74, 48, 88, INK), p.oval(68, 74, 82, 88, INK)
def s_bag(p): p.arc(33, 8, 67, 50, 180, 360, INK, 6), p.box(16, 30, 84, 92, PINK, 8), heart(p, WHITE, 50, 62, 0.95)
def s_phone(p): p.box(26, 6, 74, 94, INK, 10), p.box(31, 14, 69, 82, (120, 196, 255), 3), p.oval(46, 84, 54, 92, GREY)
def s_camera(p): p.box(32, 16, 68, 36, INK, 6), p.box(8, 26, 92, 84, INK, 11), p.oval(30, 34, 70, 74, GREY), p.oval(37, 41, 63, 67, BLUE), p.oval(42, 45, 51, 54, WHITE), p.oval(77, 33, 85, 41, RED)
def s_mic(p): p.box(36, 8, 64, 58, VIOLET, 14), p.arc(25, 26, 75, 74, 0, 180, INK, 6), p.line([(50, 74), (50, 88)], INK, 6), p.line([(34, 90), (66, 90)], INK, 6), p.line([(42, 26), (58, 26)], WHITE, 3), p.line([(42, 37), (58, 37)], WHITE, 3)
def s_play(p): p.box(6, 18, 94, 82, RED, 18), p.poly([(40, 34), (40, 66), (68, 50)], WHITE)
def s_bulb(p): p.oval(20, 6, 80, 66, GOLD), p.poly([(32, 56), (68, 56), (62, 74), (38, 74)], GOLD), p.box(38, 74, 62, 90, GREY, 4), p.line([(42, 42), (50, 52), (58, 42)], WHITE, 4), p.line([(50, 52), (50, 70)], WHITE, 4)
def s_clock(p): p.oval(8, 8, 92, 92, BLUE), p.oval(17, 17, 83, 83, WHITE), p.line([(50, 50), (50, 28)], INK, 6), p.line([(50, 50), (67, 58)], INK, 6)
def s_money(p): p.box(4, 26, 90, 72, (24, 138, 92), 6), p.box(10, 32, 96, 78, GREEN, 6), p.oval(41, 43, 65, 67, (190, 244, 216)), p.oval(17, 50, 25, 58, (190, 244, 216)), p.oval(81, 50, 89, 58, (190, 244, 216))
def s_trophy(p): p.arc(8, 16, 42, 52, 60, 300, GOLD, 7), p.arc(58, 16, 92, 52, 240, 480, GOLD, 7), p.poly([(24, 8), (76, 8), (70, 48), (56, 60), (44, 60), (30, 48)], GOLD), p.box(44, 58, 56, 76, (226, 160, 44)), p.box(28, 76, 72, 92, INK, 4), p.star(50, 32, 13, 5, 0.5, WHITE)
def s_rocket(p): _drop(p, 50, 84, 9, ORANGE), p.poly([(34, 52), (16, 78), (36, 74)], RED), p.poly([(66, 52), (84, 78), (64, 74)], RED), p.poly([(50, 4), (68, 32), (66, 76), (34, 76), (32, 32)], (236, 238, 246)), p.poly([(50, 4), (63, 25), (37, 25)], RED), p.oval(41, 34, 59, 52, BLUE)
def s_sun(p): p.star(50, 50, 46, 12, 0.72, ORANGE), p.oval(23, 23, 77, 77, GOLD)
def s_mountain(p): p.poly([(4, 86), (38, 20), (66, 86)], (88, 106, 138)), p.poly([(40, 86), (68, 38), (97, 86)], (116, 136, 168)), p.poly([(38, 20), (26, 44), (34, 40), (40, 47), (48, 42)], WHITE), p.poly([(68, 38), (59, 54), (66, 51), (72, 56), (78, 54)], WHITE)
def s_plane(p): p.poly([(6, 50), (94, 10), (66, 90), (46, 62)], (228, 238, 252)), p.poly([(46, 62), (94, 10), (36, 54)], (150, 182, 226)), p.poly([(46, 62), (50, 84), (57, 68)], (108, 142, 196))
def s_cup(p): p.arc(62, 38, 94, 68, 270, 450, (150, 92, 62), 7), p.poly([(14, 34), (76, 34), (69, 84), (21, 84)], WHITE), p.oval(14, 27, 76, 41, GREY), p.oval(19, 30, 71, 39, (118, 70, 44)), p.line([(36, 20), (40, 8)], GREY, 4), p.line([(53, 20), (57, 8)], GREY, 4), p.box(10, 86, 80, 92, GREY, 3)
def s_smile(p): _face(p, lambda q: q.arc(28, 34, 72, 76, 20, 160, INK, 6))
def s_laugh(p): _face(p, _open, "shut"), _drop(p, 15, 62, 7, (96, 190, 250)), _drop(p, 85, 62, 7, (96, 190, 250))
def s_wow(p): _face(p, lambda q: q.oval(40, 58, 60, 82, (120, 30, 44)), "wide")
def s_sad(p): _face(p, lambda q: q.arc(32, 60, 68, 90, 205, 335, INK, 6)), _drop(p, 70, 64, 7, (96, 190, 250))
def s_love(p): _face(p, _open, "hearts")
def s_hundred(p): p.line([(18, 78), (82, 70)], RED, 6), p.line([(28, 90), (74, 84)], RED, 5)


ART = {k[2:]: v for k, v in list(globals().items()) if k.startswith("s_")}
MOTIONS = ("pop", "bounce", "wiggle", "spin", "float", "pulse", "drop")


@lru_cache(maxsize=48)
def art(name, px, border=True):
    """One sticker as RGBA with a white die-cut edge and a soft shadow."""
    if name not in ART:
        raise ZfxError(f"Unknown sticker {name!r}. Use one of: {', '.join(ART)}")
    big = max(16, int(px)) * 3
    p = Pen(big)
    ART[name](p)
    if name == "hundred":
        n, _ = T.word_image("100", int(big * 0.52), RED + (255,))
        n = n.resize((int(big * 0.84), int(big * 0.84 * n.height / n.width)))
        p.im.alpha_composite(n.rotate(7, Image.BICUBIC, expand=True), (int(big * 0.05), int(big * 0.04)))
    m = int(big * 0.09)
    im = Image.new("RGBA", (big + 2 * m, big + 2 * m), (0, 0, 0, 0))
    im.paste(p.im, (m, m))
    if border:
        a = im.getchannel("A").resize((im.width // 3, im.height // 3))
        edge = a.filter(ImageFilter.MaxFilter(max(3, int(px * 0.055) * 2 + 1))).filter(ImageFilter.GaussianBlur(0.8)).resize(im.size)
        base = Image.new("RGBA", im.size, (0, 0, 0, 0))
        base.putalpha(edge.filter(ImageFilter.GaussianBlur(big * 0.018)).point(lambda v: v * 0.4))
        shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
        shadow.paste(base, (0, int(big * 0.02)))
        white = Image.new("RGBA", im.size, WHITE + (0,))
        white.putalpha(edge)
        shadow.alpha_composite(white)
        shadow.alpha_composite(im)
        im = shadow
    return im.resize((im.width // 3, im.height // 3), Image.LANCZOS)


@effect("sticker_pop", "callout", "Drawn animated sticker: heart, fire, diamond, ring, tick, laugh and more (zfx stickers)", "React to a word the moment it is said",
        dur=1.8, sound="pop", name="star", at="0.8,0.3", size=0.24, motion="pop", track=False)
def sticker_pop(frame, c):
    kind = c.params["motion"]
    if kind not in MOTIONS:
        raise ZfxError(f"motion must be one of {', '.join(MOTIONS)}")
    im = art(str(c.params["name"]), int(float(c.params["size"]) * min(c.W, c.H)))
    x, y = c.path(c.t) if c.path else off_face(c, *xy(c, c.params["at"]), im.width / 2) if c.params["at"] != "face" else xy(c, "face")
    u, t = unit(c), c.lt
    s, ang, out = max(0.0, out_back(t / 0.3)), 0.0, ease((c.dur - t) / 0.18)
    if kind == "bounce":
        y -= abs(math.sin(t * 5)) * 46 * u * math.exp(-t * 0.9)
    elif kind == "wiggle":
        ang = 11 * math.sin(t * 11)
    elif kind == "spin":
        ang, s = 360 * (1 - ease(t / 0.5)), ease(t / 0.35)
    elif kind == "float":
        y, ang = y + math.sin(t * 2.4) * 16 * u, 5 * math.sin(t * 1.7)
    elif kind == "pulse":
        s *= 1 + 0.1 * max(0.0, math.sin(t * 8))
    elif kind == "drop":
        q = clamp(t / 0.35)
        y, s = y - (1 - q * q) * c.H * 0.5, 1.0 + 0.14 * math.sin(clamp((t - 0.35) / 0.25) * math.pi)
    place(frame, im, x, y, s * (0.6 + 0.4 * out), ang, out)
    return frame


@effect("sticker_rain", "overlay", "The same sticker falls or rises all over the frame (seeded)", "Celebrations, love, sale day", dur=3.0, sound="sparkle",
        name="heart", count=16, direction="up")
def sticker_rain(frame, c):
    if c.params["direction"] not in ("up", "down"):
        raise ZfxError("direction must be up or down")
    im = art(str(c.params["name"]), int(0.11 * min(c.W, c.H)))
    r = np.random.default_rng(17).random((int(clamp(float(c.params["count"]), 1, 60)), 5))
    for a, b, v, z, ph in r:
        q = (c.lt - b * c.dur * 0.55) * (0.38 + 0.3 * v)
        if not 0 < q < 1.15:
            continue
        y = c.H * (1.05 - q * 1.15) if c.params["direction"] == "up" else c.H * (q * 1.15 - 0.05)
        x = a * c.W + math.sin(c.lt * 2.2 + ph * 6) * 34 * unit(c)
        place(frame, im, x, y, 0.5 + 0.7 * z, 16 * math.sin(c.lt * 2 + ph * 6), ease((1.1 - q) / 0.25) * ease((c.dur - c.lt) / 0.3))
    return frame


@effect("emphasis_lines", "callout", "Comic lines burst around a point", "Surprise, loud words", dur=0.9, sound="pop_low", at="face", size=0.3, color="#ffffff")
def emphasis_lines(frame, c):
    x, y = xy(c, c.params["at"])
    r = float(c.params["size"]) * min(c.W, c.H)
    if c.params["at"] == "face" and c.face:
        r = max(c.face[2], c.face[3]) * 0.92
    im = Image.new("RGBA", (c.W, c.H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    a, b = ease(c.lt / 0.18), ease((c.lt - c.dur * 0.35) / (c.dur * 0.6))
    for i in range(14):
        ang = math.tau * i / 14 + 0.12
        long = 0.5 if i % 2 else 0.34
        p0, p1 = r * (1.02 + long * b), r * (1.02 + long * a)
        if p1 - p0 > 2:
            d.line([(x + math.cos(ang) * p0, y + math.sin(ang) * p0), (x + math.cos(ang) * p1, y + math.sin(ang) * p1)],
                   fill=rgb(c.params["color"]) + (255,), width=max(3, int(13 * unit(c))))
    T.paste(frame, im, 0, 0)
    return frame
