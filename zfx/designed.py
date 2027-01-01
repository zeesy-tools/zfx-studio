"""Designed ("scene") effects. Original designs; text comes from the user, sample text is a neutral placeholder."""
import math
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from . import text as T
from .core import ZfxError
from .effects import effect, blend, blur, clamp, ease, envelope, rgb, unit, zoom_at
from .kit import (clear_top, free_side, A, INK, PAPER, MUTE, GOLD, CORAL, MINT, SKY, cache, enter, fade, flame, glass, items, lower_y, panel,
                  paste_scaled, pictures, place, put, spots, text, thumb_card, upper_y)


def scene(fx, doc, when, /, dur=3.0, needs=(), **params):
    return effect(fx, "scene", doc, when, dur=dur, needs=needs, **params)


def person(c):
    m = c.mask()
    if m is None:
        c.warn("person cut-out unavailable: element drawn in front")
    return m


def head(c):
    if c.face:
        x, y, w, h = c.face
        return x + w / 2, y + h / 2, w
    return c.W / 2, c.H * 0.4, c.W * 0.22


def S(c, v):
    """A size designed for a 1080 px frame."""
    return max(1, int(v * unit(c)))


def room_above(c):
    """Free height between the safe top edge and the top of the head."""
    return spots(c)[0] - c.H * 0.035


def roomy(c, h):
    """True when a block of height h fits above the head; only a small overlap with the hair is allowed."""
    return room_above(c) >= h * 0.9


def tight(c):
    """Close-up: no useful space above the head, so words go in front, below the chin."""
    return room_above(c) < c.H * 0.085


def behind(c):
    return None if tight(c) else person(c)


# ================ big words behind the person ================
def big_word(c, word, frac, fill, stroke=0, max_h=0.24):
    """One huge word, sized so that it stays readable above the head (or below the chin on close-ups)."""
    def build():
        im = text(c, word, c.W * 0.34, fill, c.W * 3, stroke)
        room = c.H * 0.16 if tight(c) else room_above(c) * 1.15
        s = min(c.W * frac / im.width, c.H * max_h / im.height, room / im.height)
        return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))))
    return cache(c, "big", build)


def word_y(c, im):
    """Centre line for a word behind the head: about an eighth of it tucks behind the hair, the rest is clear."""
    def find():
        if tight(c):
            return lower_y(c, im.height)
        return max(im.height / 2 + c.H * 0.03, spots(c)[0] - im.height * 0.37)
    return cache(c, "y", find)


@scene("word_strike", "A huge word behind you, then a red line crosses it out", "Myth busting, 'not this'",
       needs=("person",), word="MYTH", strike_at=0.9, color="#f6f4ee")
def word_strike(frame, c):
    im = big_word(c, c.params["word"], 0.9, rgb(c.params["color"]))
    cy = word_y(c, im)
    layer = im.copy()
    p = ease((c.lt - float(c.params["strike_at"])) / 0.28)
    if p > 0:
        d = ImageDraw.Draw(layer)
        d.line((0, layer.height * 0.58, layer.width * p, layer.height * 0.46), fill=A(CORAL), width=max(4, layer.height // 9))
    place(frame, layer, c.W / 2, cy, 0.85 + 0.15 * enter(c), 0, envelope(c, 0.2), behind(c))
    return frame


@scene("marker_write", "Your word is written behind you and underlined with a marker", "Names, key terms",
       needs=("person",), word="Zaroori", color="#ff5260")
def marker_write(frame, c):
    col = rgb(c.params["color"])
    im = big_word(c, c.params["word"], 0.8, col)
    cy = word_y(c, im)
    p = ease(c.lt / 0.9)
    layer = Image.new("RGBA", (im.width, int(im.height * 1.3)), (0, 0, 0, 0))
    rtl = T.is_rtl(str(c.params["word"]))
    w = max(1, int(im.width * p))
    box = (im.width - w, 0, im.width, im.height) if rtl else (0, 0, w, im.height)
    layer.alpha_composite(im.crop(box), (box[0], 0))
    u = ease((c.lt - 0.9) / 0.4)
    if u > 0:
        pts = [(im.width * k / 40, im.height * 1.12 + math.sin(k * 0.7) * im.height * 0.025) for k in range(int(40 * u) + 1)]
        if len(pts) > 1:
            ImageDraw.Draw(layer).line(pts, fill=A(col), width=max(4, im.height // 14), joint="curve")
    place(frame, layer, c.W / 2, cy, 1.0, -3, envelope(c, 0.2), behind(c))
    return frame


@scene("fire_word", "A big word slams in behind you with a flickering flame", "Hot take, big news",
       needs=("person",), word="FIRE", color="#ffffff")
def fire_word(frame, c):
    im = big_word(c, c.params["word"], 0.72, rgb(c.params["color"]))
    cy = word_y(c, im)
    m = behind(c)
    slam = 1 + 0.7 * (1 - ease(c.lt / 0.22))
    place(frame, im, c.W * 0.46, cy, slam, 0, envelope(c, 0.15), m)
    f = flame(im.height * 0.75, c.t)
    place(frame, f, c.W * 0.46 + im.width / 2 + f.width * 0.45, cy, enter(c, 0.15), 0, envelope(c, 0.15), m)
    return frame


@scene("knockout_word", "A colour block behind you with your word cut out of it", "Bold chapter breaks",
       needs=("person",), word="SALE", top_word="BIG", color="#ff3d71")
def knockout_word(frame, c):
    def build():
        w, h = int(c.W * 0.92), int(c.H * 0.2)
        block = Image.new("L", (w, h), 255)
        t = text(c, c.params["word"], h * 0.8, (255, 255, 255), c.W * 4)
        s = min(w * 0.9 / t.width, h * 0.86 / t.height)
        t = t.resize((max(1, int(t.width * s)), max(1, int(t.height * s))))
        block.paste(0, ((w - t.width) // 2, (h - t.height) // 2), t.getchannel("A"))
        im = Image.new("RGBA", (w, h), A(rgb(c.params["color"])))
        im.putalpha(block)
        return im, text(c, c.params["top_word"], h * 0.45)
    im, top = cache(c, "k", build)
    total = im.height + top.height
    if roomy(c, total):
        cy, m = word_y(c, im), person(c)
    else:
        cy, m = lower_y(c, total), None
    place(frame, im, c.W / 2 - (1 - ease(c.lt / 0.35)) * c.W, cy + top.height * 0.4, 1, 0, envelope(c, 0.2), m)
    place(frame, top, c.W / 2, cy + top.height * 0.4 - im.height / 2 - top.height * 0.6, enter(c, 0.2), 0, envelope(c, 0.2), m)
    return frame


@scene("led_board", "The room dims and a dot-matrix sign lights up behind you", "Announcements, launches",
       needs=("person",), message="LIVE NOW", color="#ffb41f", dim=0.6)
def led_board(frame, c):
    m = person(c)
    k = float(c.params["dim"]) * envelope(c, 0.3)
    dark = (frame * (1 - k)).astype(np.uint8)
    frame = dark if m is None else (dark + (frame.astype(np.float32) - dark) * m).astype(np.uint8)

    def build():
        msg = str(c.params["message"])
        src = text(c, msg, c.W * 0.24, (255, 255, 255), c.W * 6)  # always one line
        room = c.H * 0.15 if tight(c) else min(c.H * 0.17, room_above(c) * 1.1)
        k_ = min(c.W * 0.86 / src.width, room * 0.8 / src.height)
        rows = 30 if T.is_rtl(msg) else 16  # Nastaliq needs more dots to stay readable
        cell = max(4, int(src.height * k_ / rows))
        a = np.asarray(src.getchannel("A").resize((max(1, int(src.width * k_ / cell)), max(1, int(src.height * k_ / cell))), Image.BOX))
        col = rgb(c.params["color"])
        im = Image.new("RGBA", (a.shape[1] * cell + cell * 4, a.shape[0] * cell + cell * 4), (10, 10, 12, 235))
        d = ImageDraw.Draw(im)
        for y in range(-2, a.shape[0] + 2):
            for x in range(-2, a.shape[1] + 2):
                lit = 0 <= y < a.shape[0] and 0 <= x < a.shape[1] and a[y, x] > 90
                d.ellipse(((x + 2) * cell, (y + 2) * cell, (x + 3) * cell - 2, (y + 3) * cell - 2),
                          fill=A(col) if lit else (52, 44, 30, 255))
        return im
    im = cache(c, "led", build)
    reveal = ease(c.lt / 0.8)
    part = im.copy()
    if reveal < 1:
        ImageDraw.Draw(part).rectangle((int(im.width * reveal), 0, im.width, im.height), fill=(10, 10, 12, 235))
    place(frame, part, c.W / 2, word_y(c, im), 1, 0, envelope(c, 0.2), behind(c))
    return frame


@scene("news_print", "A wall of newsprint behind you with your word boxed in red", "Research, headlines, 'in the news'",
       needs=("person",), word="SACH", filler="report kehti hai yeh baat ab har jagah charcha mein hai aur log pooch rahe hain")
def news_print(frame, c):
    def build():
        im = Image.new("RGBA", (int(c.W * 1.1), int(c.H * 0.46)), A((232, 226, 212), 255))
        words = str(c.params["filler"]).split() or ["..."]
        y, k, size = S(c, 10), 0, S(c, 44)
        while y < im.height:
            line = " ".join(words[(k + j) % len(words)] for j in range(26))
            put(im, text(c, line, size, (45, 42, 38), c.W * 4).crop((0, 0, im.width, int(size * 1.5))), S(c, 10) - (k % 3) * S(c, 40), y)
            y += int(size * 1.3)
            k += 4
        im = im.filter(ImageFilter.GaussianBlur(0.8))
        tag = text(c, c.params["word"], S(c, 110), (255, 255, 255), c.W)
        box, pad = panel(tag.width + S(c, 60), tag.height + S(c, 36), A((214, 36, 48)), S(c, 8))
        put(box, tag, pad + S(c, 30), pad + S(c, 18))
        return im, box
    wall, box = cache(c, "news", build)
    m = person(c)
    a = envelope(c, 0.2)
    zoom = 1.0 + 0.06 * c.p
    cy = max(wall.height * 0.5, spots(c)[0])
    place(frame, wall, c.W / 2, cy, zoom, 0, a, m)
    if c.anchor and spots(c)[0] < box.height * 1.2:  # the head would hide the word
        x0, x1 = free_side(c.W, c.anchor)
        place(frame, box, (x0 + x1) / 2, c.H * 0.22, (0.7 + 0.3 * enter(c, 0.2)) * min(1.0, (x1 - x0) * 0.9 / box.width), -3, a)
    else:
        place(frame, box, c.W / 2, max(box.height, spots(c)[0] - box.height * 0.5), 0.7 + 0.3 * enter(c, 0.2), -3, a, m)
    return frame


# ================ headlines and text layouts ================
@scene("headline_box", "Two-line headline, the second line on a white box", "Hooks in the first seconds",
       line1="Yeh galti", line2="mat karna")
def headline_box(frame, c):
    def build():
        a = text(c, c.params["line1"], S(c, 96), PAPER, stroke=S(c, 5))
        b = text(c, c.params["line2"], S(c, 96), INK)
        box, pad = panel(b.width + S(c, 56), b.height + S(c, 30), A((255, 255, 255)), S(c, 18))
        put(box, b, pad + S(c, 28), pad + S(c, 15))
        return a, box
    a, b = cache(c, "h", build)
    top = clear_top(c, a.height + b.height, c.H * (0.09 if c.H > c.W else 0.05))
    place(frame, a, c.W / 2, top + a.height / 2, 1, 0, fade(c))
    place(frame, b, c.W / 2, top + a.height + b.height / 2 - S(c, 12), 0.6 + 0.4 * enter(c, 0.18), 0, fade(c, 0.18, 0.15))
    return frame


@scene("split_headline", "A headline panel takes the top, you move to the lower part", "Big claim, chapter openers",
       headline="Yeh teen cheezen yaad rakhein", highlight="teen", tag="Zaroori", color="#34d38c")
def split_headline(frame, c):
    p = ease(c.lt / 0.45) * ease((c.dur - c.lt) / 0.35)
    ph = int(c.H * 0.36 * p)
    if ph < 4:
        return frame
    out = np.empty_like(frame)
    out[:] = PAPER
    out[ph:] = frame[int(ph * 0.35):int(ph * 0.35) + c.H - ph]

    def build():
        words = str(c.params["headline"]).split()
        hl = str(c.params["highlight"]).lower()
        cols = [A((255, 255, 255)) if w.lower().strip(".,!?") == hl else A(INK) for w in words]
        lay, w, h = T.layout(words, S(c, 104), int(c.W * 0.86), cols, 0, c.lang)
        im = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for (wim, x, y), word in zip(lay, words):
            if word.lower().strip(".,!?") == hl:
                d.rounded_rectangle((x - S(c, 12), y - S(c, 6), x + wim.width + S(c, 12), y + wim.height + S(c, 10)), S(c, 14), fill=A(rgb(c.params["color"])))
        for wim, x, y in lay:
            im.alpha_composite(wim, (max(0, x), max(0, y)))
        return im, text(c, c.params["tag"], S(c, 44), rgb(c.params["color"]))
    title, tag = cache(c, "s", build)
    s = min(1.0, c.H * 0.24 / title.height)
    frame = out
    place(frame, title, c.W / 2, ph - c.H * 0.18, s, 0, fade(c, 0.15))
    place(frame, tag, c.W / 2, ph - c.H * 0.36 + c.H * 0.035, enter(c, 0.35), 0, fade(c, 0.35, 0.1))
    cv2.line(frame, (0, ph), (c.W, ph), rgb(c.params["color"]), max(2, S(c, 6)))
    return frame


@scene("headline_wall", "Headline cards stack up behind you, then your total pops in front", "Proof, many results",
       needs=("person",), headlines="Pehli headline|Doosri headline|Teesri headline|Chauthi headline|Panchvin headline",
       total="5", label="headlines")
def headline_wall(frame, c):
    def build():
        cards = []
        for i, h in enumerate(items(c, "headlines", 9)):
            gold = i % 3 == 1
            t = text(c, h, S(c, 50), INK, c.W * 0.4)
            box, pad = panel(c.W * 0.46, t.height + S(c, 60), A(GOLD if gold else (255, 255, 255)), S(c, 14))
            put(box, t, pad + S(c, 24), pad + S(c, 30))
            cards.append(box)
        n = text(c, c.params["total"], S(c, 130), PAPER)
        lb = text(c, c.params["label"], S(c, 52), PAPER)
        box, pad = panel(n.width + lb.width + S(c, 90), n.height + S(c, 36), A(CORAL), S(c, 24))
        put(box, n, pad + S(c, 30), pad + S(c, 18))
        put(box, lb, pad + S(c, 56) + n.width, pad + S(c, 18) + (n.height - lb.height) / 2)
        return cards, box
    cards, total = cache(c, "w", build)
    m = person(c)
    rng = np.random.default_rng(11)
    top, chin = spots(c)
    high = top > c.H * 0.24
    if not high:  # no space above the head: stack below the chin, in front
        m = None
    for i, card in enumerate(cards):
        x = c.W * (0.27 if i % 2 == 0 else 0.73) + rng.uniform(-0.08, 0.08) * c.W
        y = max(card.height / 2, top - c.H * 0.1 + rng.uniform(-0.09, 0.12) * c.H)
        if not high:
            y = min(c.H - card.height / 2, chin + card.height * 0.85 + (i // 2) * card.height * 0.5 + rng.uniform(-0.01, 0.02) * c.H)
        d = i * 0.22
        place(frame, card, x, y - (1 - ease((c.lt - d) / 0.25)) * c.H * 0.15, 1, rng.uniform(-9, 9), fade(c, d, 0.12), m)
    d = len(cards) * 0.22 + 0.2
    x, y = c.W / 2, lower_y(c, total.height) if high else total.height / 2 + c.H * 0.02
    if not high and c.anchor and y + total.height / 2 > top + c.anchor[3] * 0.12:  # no room above the head: the corner beside it
        x0, x1 = free_side(c.W, c.anchor)
        x = min(max((x0 + x1) / 2, total.width / 2), c.W - total.width / 2)
    place(frame, total, x, y, enter(c, d), -2, fade(c, d, 0.1))
    return frame


@scene("poster_collage", "Black and white poster: giant red word behind you, three lines slam in", "Campaign style hooks",
       needs=("person",), word="NEW", lines="Ek video.|Saaf paighaam.|Abhi dekhein.")
def poster_collage(frame, c):
    a = envelope(c, 0.2)
    g = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
    g = np.clip((g.astype(np.float32) - 128) * 1.15 + 120, 0, 255)
    frame = (frame + (g - frame) * a).astype(np.uint8)
    im = big_word(c, c.params["word"], 0.95, (228, 33, 40))
    slam = 1 + 0.4 * (1 - ease(c.lt / 0.3))
    if tight(c) and c.anchor:
        x0, x1 = free_side(c.W, c.anchor)
        place(frame, im, (x0 + x1) / 2, c.H * 0.3, slam * min(1.0, (x1 - x0) * 0.86 / im.width), 0, a)
    else:
        place(frame, im, c.W / 2, c.H * 0.6 if tight(c) else word_y(c, im), slam, 0, a, behind(c))
    lines = cache(c, "l", lambda: [text(c, s, S(c, 84), PAPER if i != 1 else CORAL, stroke=S(c, 5)) for i, s in enumerate(items(c, "lines", 3))])
    y = c.H * 0.95 - sum(x.height for x in lines) - S(c, 10) * len(lines)
    for i, ln in enumerate(lines):
        d = 0.35 + i * 0.35
        place(frame, ln, S(c, 60) + ln.width / 2 - (1 - ease((c.lt - d) / 0.2)) * c.W, y + ln.height / 2, 1, 0, fade(c, d, 0.08))
        y += ln.height + S(c, 10)
    return frame


@scene("magazine_cover", "You become a magazine cover with the title behind your head", "Founder or customer features",
       needs=("person",), dur=4.0, title="ICON", lines="Asli kahani|Pehli baar|Is hafte", issue="SPECIAL ISSUE", color="#ffc42e")
def magazine_cover(frame, c):
    m = person(c)
    a = envelope(c, 0.3)
    warm = np.clip(frame.astype(np.float32) * [1.05, 1.0, 0.93] + 4, 0, 255)
    frame = (frame + (warm - frame) * a).astype(np.uint8)
    title = big_word(c, c.params["title"], 0.94, rgb(c.params["color"]), max_h=0.2)
    if c.anchor and spots(c)[0] < c.H * 0.12:  # the head would hide the title
        x0, x1 = free_side(c.W, c.anchor)
        place(frame, title, (x0 + x1) / 2, title.height / 2 + c.H * 0.08, min(1.0, (x1 - x0) * 0.86 / title.width), 0, a)
    else:
        place(frame, title, c.W / 2, title.height / 2 + c.H * 0.06, 1, 0, a, m)

    def build():
        iss = text(c, c.params["issue"], S(c, 36), PAPER, stroke=S(c, 2))
        ls = [text(c, s, S(c, 78 if i == 0 else 50), rgb(c.params["color"]) if i == 0 else PAPER, c.W * 0.46, S(c, 4))
              for i, s in enumerate(items(c, "lines", 3))]
        bar = Image.new("RGBA", (S(c, 220), S(c, 110)), (255, 255, 255, 255))
        d = ImageDraw.Draw(bar)
        rng, x = np.random.default_rng(3), S(c, 14)
        while x < bar.width - S(c, 20):
            w = int(rng.integers(1, 4)) * max(1, S(c, 3))
            d.rectangle((x, S(c, 14), x + w, bar.height - S(c, 14)), fill=(0, 0, 0, 255))
            x += w + max(2, S(c, 6))
        return iss, ls, bar
    iss, ls, bar = cache(c, "m", build)
    place(frame, iss, c.W / 2, c.H * 0.035, 1, 0, a)
    y = c.H * 0.66
    for i, ln in enumerate(ls):
        place(frame, ln, S(c, 54) + ln.width / 2, y + ln.height / 2, 1, 0, fade(c, 0.3 + i * 0.25))
        y += ln.height + S(c, 18)
    place(frame, bar, c.W - bar.width / 2 - S(c, 44), c.H - bar.height / 2 - S(c, 44), 1, 0, a)
    return frame


@scene("tape_label", "A strip of tape with your line lands on your chest", "Casual asides, context",
       message="Sach baat", color="#ffd84a")
def tape_label(frame, c):
    def build():
        t = text(c, c.params["message"], S(c, 66), INK, c.W * 0.7)
        w, h = t.width + S(c, 90), t.height + S(c, 44)
        im = Image.new("RGBA", (w, h), A(rgb(c.params["color"]), 238))
        d = ImageDraw.Draw(im)
        for y in range(0, h, max(4, S(c, 16))):
            d.polygon([(0, y), (S(c, 14), y + S(c, 8)), (0, y + S(c, 16))], fill=(0, 0, 0, 0))
            d.polygon([(w, y), (w - S(c, 14), y + S(c, 8)), (w, y + S(c, 16))], fill=(0, 0, 0, 0))
        put(im, t, S(c, 45), S(c, 22))
        return im
    im = cache(c, "t", build)
    place(frame, im, c.W / 2, lower_y(c, im.height), 1 + 0.35 * (1 - ease(c.lt / 0.18)), -2.5, fade(c, 0, 0.1))
    return frame


# ================ cards and app-style widgets ================
def card_list(c, frame, rows, title, y, draw_row, w_frac=0.72, row_h=96, behind=False):
    w, rh, head_h = int(c.W * w_frac), S(c, row_h), S(c, 92) if title else S(c, 20)
    h = head_h + rh * len(rows) + S(c, 20)
    box, pad = panel(w, h, A((255, 255, 255), 244), S(c, 30))
    if title:
        put(box, text(c, title, S(c, 44), (110, 113, 125), w - S(c, 60)), pad + S(c, 34), pad + S(c, 24))
    for i, row in enumerate(rows):
        draw_row(box, i, row, pad + S(c, 34), pad + head_h + i * rh, w - S(c, 68), rh)
    if behind and not roomy(c, h):
        behind, y = False, lambda hh: lower_y(c, hh)
    m = person(c) if behind else None
    cy = y(h) if callable(y) else y
    place(frame, box, c.W / 2, cy + (1 - enter(c)) * S(c, 60), 1, 0, fade(c, 0, 0.18), m)
    return frame


def ticks(c, n, first=0.6):
    step = max(0.25, (c.dur - first - 0.5) / max(1, n))
    return [first + i * step for i in range(n)]


def check(d, x, y, r, p, col):
    d.ellipse((x - r, y - r, x + r, y + r), outline=A((200, 202, 210)), width=max(2, r // 7))
    if p > 0:
        s = int(r * min(1.15, p))
        d.ellipse((x - s, y - s, x + s, y + s), fill=A(col))
        d.line([(x - s * 0.45, y), (x - s * 0.1, y + s * 0.35), (x + s * 0.5, y - s * 0.35)], fill=(255, 255, 255, 255), width=max(2, r // 5), joint="curve")


@scene("todo_card", "A to-do card beside your head that ticks itself off", "Steps, what is done",
       title="AAJ KA KAAM", items="Pehla kaam|Doosra kaam|Teesra kaam", dur=4.0)
def todo_card(frame, c):
    rows = items(c, n=5)
    at = ticks(c, len(rows))

    def row(box, i, s, x, y, w, rh):
        d = ImageDraw.Draw(box)
        r = S(c, 24)
        p = enter(c, at[i], 0.3)
        check(d, x + r, y + rh // 2, r, p, MINT)
        t = text(c, s, S(c, 46), MUTE if p > 0.9 else INK, w - r * 3)
        put(box, t, x + r * 2 + S(c, 24), y + (rh - t.height) / 2)
    return card_list(c, frame, rows, c.params["title"], lambda h: lower_y(c, h), row)


@scene("task_steps", "A task list where each step spins, then turns green", "Process, how it works",
       title="PROCESS", steps="Video dekhi|Effects chune|Render kiya", dur=4.5)
def task_steps(frame, c):
    rows = items(c, "steps", 5)
    at = ticks(c, len(rows), 0.9)

    def row(box, i, s, x, y, w, rh):
        d = ImageDraw.Draw(box)
        r, cy = S(c, 24), y + rh // 2
        start = at[i - 1] if i else 0.2
        if c.lt >= at[i]:
            check(d, x + r, cy, r, enter(c, at[i], 0.3), MINT)
        elif c.lt >= start:
            a = (c.t * 420) % 360
            d.arc((x, cy - r, x + 2 * r, cy + r), a, a + 250, fill=A(SKY), width=max(3, r // 4))
        else:
            d.ellipse((x, cy - r, x + 2 * r, cy + r), outline=A((215, 217, 224)), width=max(2, r // 7))
        t = text(c, s, S(c, 46), INK if c.lt >= start else MUTE, w - r * 3)
        put(box, t, x + r * 2 + S(c, 24), y + (rh - t.height) / 2)
    return card_list(c, frame, rows, c.params["title"], lambda h: lower_y(c, h), row)


@scene("toggle_card", "A settings card behind your head flips its switches on", "Features, what is included",
       needs=("person",), title="SETTINGS", rows="Free delivery|Easy exchange|Cash on delivery", color="#34d38c", dur=4.0)
def toggle_card(frame, c):
    data = items(c, "rows", 4)
    at = ticks(c, len(data))
    col = rgb(c.params["color"])

    def row(box, i, s, x, y, w, rh):
        d = ImageDraw.Draw(box)
        p = ease((c.lt - at[i]) / 0.2)
        tw, th = S(c, 104), S(c, 60)
        tx, ty = x + w - tw, y + (rh - th) // 2
        track = tuple(int(218 + (col[k] - 218) * p) for k in range(3))
        d.rounded_rectangle((tx, ty, tx + tw, ty + th), th // 2, fill=A(track))
        kx = tx + S(c, 6) + int((tw - th) * p)
        d.ellipse((kx, ty + S(c, 6), kx + th - S(c, 12), ty + th - S(c, 6)), fill=(255, 255, 255, 255))
        t = text(c, s, S(c, 46), INK, w - tw - S(c, 30))
        put(box, t, x, y + (rh - t.height) / 2)
    return card_list(c, frame, data, c.params["title"], lambda h: upper_y(c, h, 0.75), row, behind=True)


@scene("message_stack", "Chat notifications pop in and stack up", "Customer questions, social proof you really have",
       sender="Message", messages="Price kya hai?|Delivery kab tak?|Order kar diya", dur=4.0)
def message_stack(frame, c):
    def build():
        out = []
        for s in items(c, "messages", 4):
            who = text(c, c.params["sender"], S(c, 32), (110, 113, 125), c.W * 0.5)
            t = text(c, s, S(c, 44), INK, c.W * 0.62)
            w, h = int(c.W * 0.8), who.height + t.height + S(c, 48)
            box, pad = panel(w, h, A((250, 250, 252), 240), S(c, 30))
            d = ImageDraw.Draw(box)
            d.rounded_rectangle((pad + S(c, 24), pad + (h - S(c, 76)) // 2, pad + S(c, 100), pad + (h + S(c, 76)) // 2), S(c, 20), fill=A(MINT))
            cx, cy = pad + S(c, 62), pad + h // 2
            d.rounded_rectangle((cx - S(c, 22), cy - S(c, 16), cx + S(c, 22), cy + S(c, 10)), S(c, 10), fill=(255, 255, 255, 255))
            d.polygon([(cx - S(c, 14), cy + S(c, 6)), (cx - S(c, 18), cy + S(c, 22)), (cx, cy + S(c, 8))], fill=(255, 255, 255, 255))
            put(box, who, pad + S(c, 128), pad + S(c, 18))
            put(box, t, pad + S(c, 128), pad + S(c, 24) + who.height)
            out.append(box)
        return out
    cards = cache(c, "msg", build)
    gap = max(x.height for x in cards) - S(c, 24)
    step = min(0.7, (c.dur - 1) / max(1, len(cards)))
    base = c.H - S(c, 70) - cards[-1].height / 2
    for i, card in enumerate(cards):
        shift = sum(ease((c.lt - j * step) / 0.25) for j in range(i + 1, len(cards)))
        d = i * step
        y = base - shift * gap
        room = clamp((y - card.height / 2 - spots(c)[1]) / (card.height * 0.3) + 1) if c.anchor else 1.0  # old messages leave before they reach the face
        place(frame, card, c.W / 2, y + (1 - enter(c, d)) * S(c, 120), 1, 0, fade(c, d, 0.1) * room)
    return frame


@scene("comment_bar", "A comment box types your word and posts it", "Ask for a comment",
       word="LINK", handle="aap", button="Post")
def comment_bar(frame, c):
    word = str(c.params["word"])
    n = int(clamp((c.lt - 0.4) / 1.0) * len(word))
    typed = word if T.is_rtl(word) and n else word[:n]
    posted = c.lt > 1.75
    w, h = int(c.W * 0.86), S(c, 140)
    box, pad = panel(w, h, A((24, 25, 31), 240), h // 2)
    d = ImageDraw.Draw(box)
    d.ellipse((pad + S(c, 24), pad + S(c, 26), pad + S(c, 112), pad + S(c, 114)), fill=A(SKY))
    av = text(c, str(c.params["handle"])[:1].upper(), S(c, 48))
    put(box, av, pad + S(c, 68) - av.width / 2, pad + S(c, 70) - av.height / 2)
    t = text(c, typed or "...", S(c, 54), PAPER if typed else MUTE, w * 0.5)
    put(box, t, pad + S(c, 140), pad + (h - t.height) / 2)
    if typed and not posted and int(c.t * 3) % 2 == 0:
        d.line((pad + S(c, 148) + t.width, pad + S(c, 44), pad + S(c, 148) + t.width, pad + S(c, 96)), fill=A(PAPER), width=max(2, S(c, 4)))
    b = text(c, c.params["button"], S(c, 50), (255, 255, 255) if posted else SKY)
    if posted:
        d.rounded_rectangle((pad + w - b.width - S(c, 78), pad + S(c, 28), pad + w - S(c, 24), pad + h - S(c, 28)), S(c, 40), fill=A(SKY))
    put(box, b, pad + w - b.width - S(c, 50), pad + (h - b.height) / 2)
    y = lower_y(c, h)
    place(frame, box, c.W / 2, y, 1 + 0.04 * max(0, math.sin((c.lt - 1.75) * 12)) * (1.75 < c.lt < 2.0), 0, fade(c, 0, 0.15))
    return frame


@scene("follow_tap", "A follow button pops up, gets tapped and turns to Following", "End of reel",
       label="Follow", done="Following", tap_at=1.2, color="#7c5cff")
def follow_tap(frame, c):
    on = c.lt >= float(c.params["tap_at"])
    t = text(c, c.params["done" if on else "label"], S(c, 62))
    w, h = t.width + S(c, 110), t.height + S(c, 52)
    box, pad = panel(w, h, A((70, 72, 84) if on else rgb(c.params["color"])), h // 2)
    put(box, t, pad + S(c, 55), pad + S(c, 26))
    x, y = c.W / 2, lower_y(c, h)
    dt = c.lt - float(c.params["tap_at"])
    press = 0.9 if -0.08 < dt < 0.1 else 1.0
    place(frame, box, x, y, enter(c) * press, 0, envelope(c, 0.15))
    if -0.5 < dt < 0.5:
        p = ease((dt + 0.5) / 0.45)
        fx, fy = int(x + w * 0.25 + (1 - p) * S(c, 200)), int(y + h * 0.15 + (1 - p) * S(c, 240))
        layer = frame.copy()
        cv2.circle(layer, (fx, fy), S(c, 34), (255, 255, 255), -1, cv2.LINE_AA)
        frame = cv2.addWeighted(frame, 0.35, layer, 0.65, 0)
        if dt > 0:
            cv2.circle(frame, (fx, fy), S(c, 34 + 150 * dt), (255, 255, 255), max(1, S(c, 6 * (1 - dt * 2))), cv2.LINE_AA)
    return frame


def graph_panel(c, frame, box, frac, col, label, value, bars=False):
    x0, y0, x1, y1 = box
    glass(frame, box, S(c, 34), (20, 22, 30), 0.55, fade(c, 0, 0.2))
    a = fade(c, 0.1)
    lb = text(c, label, S(c, 34), (205, 208, 218), (x1 - x0) * 0.5)
    place(frame, lb, x0 + S(c, 30) + lb.width / 2, y0 + S(c, 44), 1, 0, a)
    v = text(c, value, S(c, 76), PAPER, x1 - x0)
    place(frame, v, x1 - S(c, 30) - v.width / 2, y0 + S(c, 58), 1, 0, a)
    gx0, gx1, gy0, gy1 = x0 + S(c, 34), x1 - S(c, 34), y0 + S(c, 120), y1 - S(c, 30)
    if gy1 - gy0 < 10:
        return
    if bars:
        hs = (0.28, 0.4, 0.5, 0.66, 0.8, 1.0)
        bw = (gx1 - gx0) / len(hs)
        for i, h in enumerate(hs):
            k = ease(frac * 1.5 - i * 0.1)
            cv2.rectangle(frame, (int(gx0 + i * bw + bw * 0.16), int(gy1 - (gy1 - gy0) * h * k)), (int(gx0 + (i + 1) * bw - bw * 0.16), int(gy1)), col, -1)
    else:
        n = 48
        pts = [(gx0 + (gx1 - gx0) * i / n, gy1 - (gy1 - gy0) * (0.08 + 0.88 * (i / n) ** 1.7 + 0.04 * math.sin(i * 0.8))) for i in range(int(n * frac) + 1)]
        if len(pts) > 1:
            p = np.array(pts, np.int32)
            area = np.vstack([p, [p[-1][0], gy1], [p[0][0], gy1]]).astype(np.int32)
            layer = frame.copy()
            cv2.fillPoly(layer, [area], col)
            cv2.addWeighted(layer, 0.25 * a, frame, 1 - 0.25 * a, 0, dst=frame)
            cv2.polylines(frame, [p], False, col, max(2, S(c, 7)), cv2.LINE_AA)
            cv2.circle(frame, tuple(p[-1]), S(c, 13), (255, 255, 255), -1, cv2.LINE_AA)


def count_value(c, frac, start, end, unit_):
    v = start + (end - start) * frac
    body = f"{v:,.0f}" if float(end).is_integer() and float(start).is_integer() else f"{v:,.1f}"
    return body + str(unit_)


@scene("glass_graph", "A frosted card where a line climbs and the number counts up", "Growth numbers you can prove",
       label="GROWTH", start=0.0, end=100.0, unit="%", color="#34d38c", bars=False)
def glass_graph(frame, c):
    frac = ease(c.lt / (c.dur * 0.65))
    h = S(c, 360)
    cy = lower_y(c, h)
    graph_panel(c, frame, (int(c.W * 0.1), int(cy - h / 2), int(c.W * 0.9), int(cy + h / 2)), frac, rgb(c.params["color"]),
                c.params["label"], count_value(c, frac, float(c.params["start"]), float(c.params["end"]), c.params["unit"]), c.params["bars"])
    return frame


@scene("corner_zoom", "Camera leans into a top corner and a glass graph appears there", "A number said in passing",
       label="VIEWS", start=0.0, end=100.0, unit="%", side="left", color="#58a6ff")
def corner_zoom(frame, c):
    p = ease(c.lt / 0.5) * ease((c.dur - c.lt) / 0.5)
    left = c.params["side"] != "right"
    frame = zoom_at(frame, 1 + 0.25 * p, c.W * (0.15 if left else 0.85), c.H * 0.15)
    w, h = int(c.W * 0.52), S(c, 290)
    x0 = S(c, 36) if left else c.W - w - S(c, 36)
    frac = ease((c.lt - 0.4) / (c.dur * 0.5))
    graph_panel(c, frame, (x0, S(c, 90), x0 + w, S(c, 90) + h), frac, rgb(c.params["color"]), c.params["label"],
                count_value(c, frac, float(c.params["start"]), float(c.params["end"]), c.params["unit"]))
    return frame


@scene("glass_widgets", "Small frosted widgets float around your head", "Dashboard look, several facts at once",
       big="3", big_label="branches", ring=75.0, ring_label="done", title="Your Brand", sub="Your city", footer="Made with ZFX Studio", dur=4.0)
def glass_widgets(frame, c):
    m = person(c)
    base = frame.copy()
    top = max(c.H * 0.05, spots(c)[0] - c.H * 0.09)
    u = lambda v: S(c, v)
    wide = c.anchor is not None and c.anchor[2] > c.W * 0.3  # big head: a row below the chin, in front
    boxes = [(c.W * 0.03, top, c.W * 0.26, top + u(230)), (c.W * 0.74, top - u(40), c.W * 0.97, top + u(190)),
             (c.W * 0.02, top + u(270), c.W * 0.24, top + u(420)), (c.W * 0.76, top + u(230), c.W * 0.98, top + u(380))]
    if wide:
        m = None
        y = min(c.H - u(420), max(spots(c)[1] + u(20), c.H * 0.66))
        boxes = [(c.W * (0.03 + 0.24 * i), y, c.W * (0.25 + 0.24 * i), y + u(220)) for i in range(4)]
    out = frame.copy()
    for i, b in enumerate(boxes):
        dy = math.sin(c.t * 1.8 + i * 1.7) * u(10) + (1 - enter(c, i * 0.15)) * u(80)
        a = fade(c, i * 0.15, 0.15)
        x0, y0, x1, y1 = b[0], b[1] + dy, b[2], b[3] + dy
        glass(out, (x0, y0, x1, y1), u(30), (20, 22, 30), 0.5, a)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if i == 0:
            n = text(c, c.params["big"], u(110), PAPER, x1 - x0)
            place(out, n, cx, cy - u(26), 1, 0, a)
            place(out, text(c, c.params["big_label"], u(34), (205, 208, 218), x1 - x0), cx, cy + u(70), 1, 0, a)
        elif i == 1:
            p = ease((c.lt - 0.4) / 1.0) * float(c.params["ring"])
            cv2.ellipse(out, (int(cx), int(cy - u(20))), (u(66), u(66)), -90, 0, 360, (90, 92, 104), u(14), cv2.LINE_AA)
            cv2.ellipse(out, (int(cx), int(cy - u(20))), (u(66), u(66)), -90, 0, 3.6 * p, MINT, u(14), cv2.LINE_AA)
            place(out, text(c, f"{p:.0f}%", u(40)), cx, cy - u(20), 1, 0, a)
            place(out, text(c, c.params["ring_label"], u(30), (205, 208, 218), x1 - x0), cx, cy + u(80), 1, 0, a)
        else:
            s = c.params["title" if i == 2 else "sub"]
            place(out, text(c, s, u(52 if i == 2 else 42), PAPER, x1 - x0 - u(30)), cx, cy, 1, 0, a)
    if m is not None:  # widgets stay behind the person
        out = (out + (base.astype(np.float32) - out) * m).astype(np.uint8)
    t = text(c, c.params["footer"], u(38))
    y = c.H - u(110)
    glass(out, (c.W / 2 - t.width / 2 - u(36), y - u(40), c.W / 2 + t.width / 2 + u(36), y + u(40)), u(40), (20, 22, 30), 0.5, fade(c, 0.6))
    place(out, t, c.W / 2, y, 1, 0, fade(c, 0.6))
    return out


@scene("tier_list", "A tier list drops in and your item flies to the top tier", "Rankings, comparisons",
       title="Best tareeqa?", winner="Hamara", others="Option B|Option C|Option D", dur=4.0)
def tier_list(frame, c):
    tiers = [("S", CORAL), ("A", GOLD), ("B", MINT), ("C", SKY)]
    others = items(c, "others", 3)
    w, rh = int(c.W * 0.86), S(c, 104)
    h = rh * len(tiers) + S(c, 20)
    box, pad = panel(w, h, A((24, 25, 31), 240), S(c, 24))
    d = ImageDraw.Draw(box)
    chip = lambda s: text(c, s, S(c, 40), PAPER, w * 0.5)
    for i, (letter, col) in enumerate(tiers):
        y = pad + S(c, 10) + i * rh
        d.rounded_rectangle((pad + S(c, 14), y + S(c, 6), pad + S(c, 110), y + rh - S(c, 6)), S(c, 14), fill=A(col))
        t = text(c, letter, S(c, 58), INK)
        put(box, t, pad + S(c, 62) - t.width / 2, y + (rh - t.height) / 2)
        if i and i - 1 < len(others):
            ch = chip(others[i - 1])
            d.rounded_rectangle((pad + S(c, 132), y + S(c, 18), pad + S(c, 180) + ch.width, y + rh - S(c, 18)), S(c, 14), fill=(58, 60, 72, 255))
            put(box, ch, pad + S(c, 156), y + (rh - ch.height) / 2)
    cy = lower_y(c, h)
    place(frame, box, c.W / 2, cy - (1 - enter(c)) * S(c, 120), 1, 0, fade(c, 0, 0.15))
    if c.lt > 0.9:
        t = chip(c.params["winner"])
        win, p2 = panel(t.width + S(c, 60), rh - S(c, 30), A(CORAL), S(c, 14), shadow=True)
        put(win, t, p2 + S(c, 30), p2 + (rh - S(c, 30) - t.height) / 2)
        p = ease((c.lt - 0.9) / 0.5)
        tx = c.W / 2 - w / 2 + S(c, 132) + (win.width - 2 * p2) / 2
        ty = cy - h / 2 + S(c, 10) + rh / 2
        place(frame, win, c.W * 0.5 + (tx - c.W * 0.5) * p, c.H * 0.3 + (ty - c.H * 0.3) * p, 1.4 - 0.4 * p, 0, fade(c, 0.9, 0.1))
    title = cache(c, "tt", lambda: text(c, c.params["title"], S(c, 72), GOLD, stroke=S(c, 4)))
    place(frame, title, c.W / 2, S(c, 140), 1, 0, fade(c))
    return frame


@scene("receipt", "A receipt prints out above your head", "Costs, order summary, what you get",
       needs=("person",), title="RECEIPT", lines="Item 1 ... 1|Item 2 ... 1|Total ... 2", dur=3.5)
def receipt(frame, c):
    def build():
        ttl = text(c, c.params["title"], S(c, 56), INK, c.W * 0.5)
        rows = [text(c, s, S(c, 38), (60, 60, 66), c.W * 0.5) for s in items(c, "lines", 6)]
        w, h = int(c.W * 0.58), ttl.height + sum(r.height + S(c, 20) for r in rows) + S(c, 110)
        im = Image.new("RGBA", (w, h), (252, 250, 244, 255))
        d = ImageDraw.Draw(im)
        put(im, ttl, (w - ttl.width) / 2, S(c, 30))
        y = S(c, 50) + ttl.height
        for x in range(S(c, 24), w - S(c, 24), S(c, 22)):
            d.line((x, y, x + S(c, 10), y), fill=(120, 120, 126, 255), width=max(1, S(c, 3)))
        y += S(c, 26)
        for r in rows:
            put(im, r, S(c, 30), y)
            y += r.height + S(c, 20)
        z = max(6, S(c, 22))
        for x in range(0, w, z):
            d.polygon([(x, h), (x + z // 2, h - z // 2), (x + z, h)], fill=(0, 0, 0, 0))
        return im
    im = cache(c, "r", build)
    p = ease(c.lt / 1.2)
    part = im.crop((0, int(im.height * (1 - p)), im.width, im.height)) if p < 1 else im
    if part.height < 2:
        return frame
    if roomy(c, im.height):
        m, y0 = person(c), c.H * 0.04
    else:
        m, y0 = None, min(c.H - im.height - c.H * 0.03, max(spots(c)[1], c.H * 0.6))
    place(frame, part, c.W / 2, y0 + part.height / 2, 1, 0, envelope(c, 0.15), m)
    cv2.rectangle(frame, (int(c.W * 0.17), int(y0 - S(c, 26))), (int(c.W * 0.83), int(y0 + S(c, 4))), (28, 29, 36), -1)
    return frame


@scene("flip_countdown", "A flip clock counts down", "Build up before a reveal", dur=3.0, start_from=3, label="")
def flip_countdown(frame, c):
    n = max(1, int(float(c.params["start_from"])))
    step = c.dur / n
    i = min(n - 1, int(c.lt / step))
    p = clamp((c.lt - i * step) / 0.22)
    w, h = S(c, 230), S(c, 290)
    box, pad = panel(w, h, A((24, 25, 31), 246), S(c, 30))
    t = text(c, str(n - i), S(c, 220), PAPER, w * 3)
    put(box, t, pad + (w - t.width) / 2, pad + (h - t.height) / 2)
    d = ImageDraw.Draw(box)
    d.line((pad, pad + h // 2, pad + w, pad + h // 2), fill=(8, 8, 10, 255), width=max(2, S(c, 7)))
    if p < 1:
        half = box.crop((0, 0, box.width, pad + h // 2))
        squash = half.resize((half.width, max(1, int(half.height * abs(math.cos(p * math.pi / 2))))))
        blank = Image.new("RGBA", half.size, (0, 0, 0, 0))
        blank.alpha_composite(squash, (0, half.height - squash.height))
        box.paste(blank, (0, 0), blank)
    if roomy(c, h):
        cy, m = max(h / 2 + S(c, 70), spots(c)[0] - h * 0.4), person(c)
    else:
        cy, m = lower_y(c, h), None
    place(frame, box, c.W / 2, cy, 1, 0, envelope(c, 0.15), m)
    if c.params["label"]:
        place(frame, text(c, c.params["label"], S(c, 58), PAPER, stroke=S(c, 4)), c.W / 2, S(c, 90) if m is None else lower_y(c, S(c, 100)), 1, 0, fade(c))
    return frame


@scene("stamp", "A big stamp slams onto the screen", "Verdict: rejected, approved, sold out",
       message="SOLD OUT", color="#e4212e", angle=-12.0, y=0.74)
def stamp(frame, c):
    def build():
        t = text(c, c.params["message"], S(c, 130), rgb(c.params["color"]), c.W * 0.72)
        w, h = t.width + S(c, 80), t.height + S(c, 50)
        im = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, w - 1, h - 1), S(c, 20), fill=(255, 255, 255, 215), outline=A(rgb(c.params["color"])), width=max(4, S(c, 14)))
        put(im, t, S(c, 40), S(c, 25))
        a = np.array(im)
        worn = np.random.default_rng(5).random(a.shape[:2]) < 0.07
        a[worn, 3] = (a[worn, 3] * 0.25).astype(np.uint8)
        return Image.fromarray(a)
    im = cache(c, "st", build)
    hit = ease(c.lt / 0.16)
    if 0.16 < c.lt < 0.4:
        frame = zoom_at(frame, 1.03, c.W / 2, c.H / 2, dx=math.sin(c.lt * 90) * S(c, 12))
    place(frame, im, c.W / 2, c.H * float(c.params["y"]), 2.6 - 1.6 * hit, float(c.params["angle"]), hit * envelope(c, 0.15))
    return frame


@scene("confetti_slam", "A word slams in and confetti bursts, some behind you", "Wins, milestones",
       needs=("person",), word="MUBARAK", count=150)
def confetti_slam(frame, c):
    m = person(c)
    rng = np.random.default_rng(21)
    n = int(float(c.params["count"]) * c.k)
    ox, oy = c.W / 2, max(c.H * 0.14, spots(c)[0] - c.H * 0.05)
    ang, sp = rng.uniform(0, 2 * math.pi, n), rng.uniform(0.2, 1.0, n) * c.W
    cols = [GOLD, CORAL, MINT, SKY, (180, 120, 255), (255, 255, 255)]

    def burst(layer, idx):
        t = c.lt
        for i in idx:
            x = ox + math.cos(ang[i]) * sp[i] * (1 - math.exp(-3 * t)) + math.sin(t * 6 + i) * S(c, 12)
            y = oy + math.sin(ang[i]) * sp[i] * 0.7 * (1 - math.exp(-3 * t)) + c.H * 0.16 * t * t
            r = S(c, 10 + (i % 5) * 3)
            pts = cv2.boxPoints(((x, y), (r * 2, max(2, r * abs(math.cos(t * 7 + i)))), (i * 37 + t * 220) % 360))
            cv2.fillConvexPoly(layer, pts.astype(np.int32), cols[i % len(cols)], cv2.LINE_AA)

    back = frame.copy()
    burst(back, range(0, n, 2))
    frame = back if m is None else (back + (frame.astype(np.float32) - back) * m).astype(np.uint8)
    im = big_word(c, c.params["word"], 0.86, (255, 255, 255))
    place(frame, im, c.W / 2, word_y(c, im), 1 + 0.9 * (1 - ease(c.lt / 0.2)), 0, envelope(c, 0.15), behind(c))
    burst(frame, range(1, n, 6))
    return frame


@scene("key_rain", "Keyboard keys rain down behind you", "Shortcuts, tech tips", needs=("person",), keys="Ctrl|C|V|Z|Shift|Enter", count=26)
def key_rain(frame, c):
    def build():
        out = []
        for s in items(c, "keys", 10):
            t = text(c, s, S(c, 50), INK, c.W)
            box, pad = panel(max(S(c, 110), t.width + S(c, 44)), S(c, 104), A((244, 244, 246)), S(c, 20))
            put(box, t, (box.width - t.width) / 2, (box.height - t.height) / 2)
            out.append(box)
        return out
    keys = cache(c, "k", build)
    m = person(c)
    rng = np.random.default_rng(9)
    for i in range(int(float(c.params["count"]) * c.k)):
        x, d, sp, rot = rng.uniform(0.04, 0.96), rng.uniform(0, c.dur * 0.75), rng.uniform(0.35, 0.65), rng.uniform(-90, 90)
        t = c.lt - d
        if t > 0:
            y = -S(c, 100) + t * sp * c.H + 0.12 * c.H * t * t
            if y < c.H + S(c, 100):
                place(frame, keys[i % len(keys)], x * c.W, y, 1, rot * t, envelope(c, 0.15), m)
    return frame


# ================ your pictures: grids, fans, orbits ================
def cards_of(c, n, w, h):
    return cache(c, f"cards{n}", lambda: [thumb_card(p, w, h, S(c, 20)) for p in pictures(c, n)])


@scene("orbit_cards", "Your pictures circle your head, behind at the back and in front below", "Portfolio, many posts",
       needs=("person",), images="", count=8, speed=0.22, dur=4.0)
def orbit_cards(frame, c):
    n = int(clamp(float(c.params["count"]), 3, 14))
    cards = cards_of(c, n, S(c, 215), S(c, 300))
    m = person(c)
    hx, hy, fw = head(c)
    rx, ry = min(c.W * 0.4, fw * 1.7), fw * 0.75
    pos = sorted(((math.sin(2 * math.pi * (i / n + c.t * float(c.params["speed"]))), i) for i in range(n)))
    for depth, i in pos:
        a = 2 * math.pi * (i / n + c.t * float(c.params["speed"]))
        low = max(ry, spots(c)[1] - hy + cards[i].height * 0.52)  # in front: pass below the chin
        x, y = hx + math.cos(a) * rx * enter(c), hy + math.sin(a) * (low if depth > 0 else ry)
        place(frame, cards[i], x, y, 0.75 + 0.25 * (depth + 1) / 2, 0, fade(c, 0, 0.2), m if depth < 0 else None)
    return frame


@scene("carousel_ring", "Your pictures spin around you in a 3D ring and slow to a stop", "Collections, galleries",
       needs=("person",), images="", count=10, turns=1.2, dur=4.0)
def carousel_ring(frame, c):
    n = int(clamp(float(c.params["count"]), 4, 16))
    cards = cards_of(c, n, S(c, 250), S(c, 350))
    m = person(c)
    spin = float(c.params["turns"]) * (1 - (1 - clamp(c.lt / c.dur)) ** 3)
    cy = min(c.H - S(c, 190), max(c.H * 0.74, spots(c)[1] + S(c, 190)))
    order = sorted((math.cos(2 * math.pi * (i / n + spin)), i) for i in range(n))
    for z, i in order:
        a = 2 * math.pi * (i / n + spin)
        s = 0.55 + 0.45 * (z + 1) / 2
        squeeze = max(0.18, abs(math.cos(a)))
        im = cards[i].resize((max(2, int(cards[i].width * squeeze)), cards[i].height))
        place(frame, im, c.W / 2 + math.sin(a) * c.W * 0.46, cy - (1 - z) * S(c, 60), s * enter(c), 0, envelope(c, 0.2), m if z < 0 else None)
    return frame


def fan(frame, c, cards, cx, cy, spread, radius, behind, step):
    n = len(cards)
    m = person(c) if behind else None
    for i, card in enumerate(cards):
        target = -spread / 2 + spread * i / max(1, n - 1)
        a = target * ease((c.lt - i * step) / 0.35)
        x, y = cx + math.sin(math.radians(a)) * radius, cy + radius - math.cos(math.radians(a)) * radius
        place(frame, card, x, y, 1, -a, fade(c, i * step, 0.1), m)


@scene("phone_fan", "Your pictures fan out like phones under a headline", "Showing many reels or products",
       images="", count=5, headline="Yeh sab hamara kaam hai", dur=3.5)
def phone_fan(frame, c):
    n = int(clamp(float(c.params["count"]), 3, 7))

    def build():
        out = []
        for p in pictures(c, n):
            body, pad = panel(S(c, 250), S(c, 480), A((14, 14, 18)), S(c, 40))
            put(body, thumb_card(p, S(c, 226), S(c, 456), S(c, 30), (14, 14, 18)), pad + S(c, 12), pad + S(c, 12))
            ImageDraw.Draw(body).rounded_rectangle((pad + S(c, 85), pad + S(c, 20), pad + S(c, 165), pad + S(c, 44)), S(c, 12), fill=(14, 14, 18, 255))
            out.append(body)
        return out
    phones = cache(c, "ph", build)
    fan(frame, c, phones, c.W / 2, c.H - S(c, 250), 48, S(c, 760), False, 0.08)
    t = cache(c, "hl", lambda: text(c, c.params["headline"], S(c, 76), PAPER, stroke=S(c, 5)))
    place(frame, t, c.W / 2, S(c, 90) + t.height / 2, 0.8 + 0.2 * enter(c), 0, fade(c))
    return frame


@scene("card_fan", "Covers are dealt into a fan behind your head, one by one", "Series, catalogue",
       needs=("person",), images="", count=9, dur=3.5)
def card_fan(frame, c):
    n = int(clamp(float(c.params["count"]), 4, 13))
    hx, hy, fw = head(c)
    r = min(c.W * 0.42, fw * 1.9)
    fan(frame, c, cards_of(c, n, S(c, 190), S(c, 290)), hx, max(S(c, 180), hy - r * 0.95), 170, r, True, min(0.18, c.dur * 0.5 / n))
    return frame


@scene("card_storm", "Pictures pile up behind your head, one after another", "Overwhelm, 'so much content'",
       needs=("person",), images="", count=16)
def card_storm(frame, c):
    n = int(clamp(float(c.params["count"]), 4, 24))
    cards = cards_of(c, n, S(c, 270), S(c, 380))
    m = person(c)
    rng = np.random.default_rng(4)
    for i, card in enumerate(cards):
        x, y, rot = rng.uniform(0.1, 0.9), rng.uniform(-0.04, 0.24), rng.uniform(-18, 18)
        d = i * c.dur * 0.7 / n
        if c.lt >= d:
            place(frame, card, x * c.W, max(card.height * 0.35, spots(c)[0] + y * c.H - c.H * 0.06), 1 + 0.5 * (1 - ease((c.lt - d) / 0.18)), rot, envelope(c, 0.15), m)
    return frame


@scene("number_arc", "Numbered tiles fan out in an arc above your head", "Top 5, series of tips",
       needs=("person",), labels="Pehla|Doosra|Teesra|Chautha|Panchvan", color="#ffc42e")
def number_arc(frame, c):
    labels = items(c, "labels", 8)
    per = len(labels) if len(labels) <= 5 else -(-len(labels) // 2)  # two rows from six labels up
    gap = S(c, 14)
    tw = int(min(S(c, 190), (c.W * 0.92 - gap * (per - 1)) / per))
    th = int(tw * 1.08)

    def build():
        out = []
        for i, s in enumerate(labels):
            n = text(c, f"{i + 1:02d}", tw * 0.34, rgb(c.params["color"]))
            t = text(c, s, tw * 0.2, PAPER, tw * 0.9)
            t = t.resize((max(1, int(t.width * min(1, th * 0.4 / t.height))), max(1, int(min(t.height, th * 0.4)))))
            box, pad = panel(tw, th, A((24, 25, 31), 246), S(c, 22))
            put(box, n, (box.width - n.width) / 2, pad + th * 0.12)
            put(box, t, (box.width - t.width) / 2, pad + th * 0.72 - t.height / 2)
            out.append(box)
        return out
    tiles = cache(c, "n", build)
    rows = -(-len(tiles) // per)
    block = rows * th + (rows - 1) * gap + S(c, 50)
    mid = spots(c)[0] - block / 2 if roomy(c, block) else lower_y(c, block)
    top = max(c.H * 0.04, mid - block / 2)
    for i, tile in enumerate(tiles):
        row, col = divmod(i, per)
        n = min(per, len(tiles) - row * per)
        u = 0.0 if n == 1 else 2 * col / (n - 1) - 1  # -1 left, 0 middle, 1 right
        q = ease((c.lt - i * 0.12) / 0.35)
        x = c.W / 2 + u * (n - 1) / 2 * (tw + gap) * q
        y = top + th / 2 + row * (th + gap) + u * u * S(c, 46)
        place(frame, tile, x, y, 0.7 + 0.3 * enter(c, i * 0.12), -u * 7, fade(c, i * 0.12, 0.12))
    return frame


@scene("profile_grid", "Your profile grid fills the wall behind you while a counter ticks", "Follower or post milestones",
       needs=("person",), images="", name="Your Brand", total=100.0, label="posts", dur=3.5)
def profile_grid(frame, c):
    def build():
        tiles = [thumb_card(p, S(c, 250), S(c, 330), S(c, 6)) for p in pictures(c, 9)]
        w = S(c, 250) * 3 + S(c, 40)
        box, pad = panel(w, S(c, 330) * 3 + S(c, 40), A((16, 17, 22), 248), S(c, 30))
        for i, t in enumerate(tiles):
            put(box, t, pad + S(c, 10) + (i % 3) * (S(c, 250) + S(c, 10)), pad + S(c, 10) + (i // 3) * (S(c, 330) + S(c, 10)))
        return box
    grid = cache(c, "g", build)
    src = frame.copy()
    close = c.anchor is not None and c.anchor[2] > c.W * 0.28
    if close:  # the head would hide the wall: shrink the video into a card in front of it instead
        p = ease(c.lt / 0.45) * ease((c.dur - c.lt) / 0.3)
        frame = blend(frame, (blur(frame, 40 * unit(c)) * 0.35).astype(np.uint8), p)
        place(frame, grid, c.W / 2, c.H * 0.36 - (1 - p) * c.H * 0.4, min(1.0, c.W * 0.92 / grid.width, c.H * 0.66 / grid.height), 0, p)
        ch = c.H * (1 - 0.56 * p)
        cw = c.W * (1 - 0.56 * p)
        paste_scaled(frame, src, (c.W / 2 - cw / 2, (c.H - ch) * 0.86, c.W / 2 + cw / 2, (c.H - ch) * 0.86 + ch), S(c, 36 * p) if p > 0.02 else 0)
    else:
        place(frame, grid, c.W / 2, c.H * 0.34 - (1 - ease(c.lt / 0.5)) * c.H * 0.5, min(1.0, c.W * 0.92 / grid.width), 0, envelope(c, 0.2), person(c))
    v = text(c, f"{float(c.params['total']) * ease(c.lt / (c.dur * 0.6)):,.0f}", S(c, 120))
    lb = text(c, f"{c.params['name']}  {c.params['label']}", S(c, 42), (210, 212, 222))
    h = v.height + lb.height + S(c, 50)
    cy = c.H * 0.9 if close else lower_y(c, h)
    w = max(v.width, lb.width) + S(c, 90)
    glass(frame, (c.W / 2 - w / 2, cy - h / 2, c.W / 2 + w / 2, cy + h / 2), S(c, 34), (20, 22, 30), 0.55, fade(c, 0.2))
    place(frame, v, c.W / 2, cy - h / 2 + S(c, 22) + v.height / 2, 1, 0, fade(c, 0.2))
    place(frame, lb, c.W / 2, cy + h / 2 - S(c, 18) - lb.height / 2, 1, 0, fade(c, 0.2))
    return frame


@scene("grid_place", "You shrink into the middle of a 3x3 grid of your pictures", "'This reel among all reels'",
       images="", captions="", dur=3.5)
def grid_place(frame, c):
    pics = cache(c, "p8", lambda: pictures(c, 8))
    labels = items(c, "captions", 9)
    p = ease(c.lt / 0.5) * ease((c.dur - c.lt) / 0.4)
    gap = S(c, 14)
    cw, ch = (c.W - gap * 4) // 3, (c.H - gap * 4) // 3
    out = np.empty_like(frame)
    out[:] = (236, 234, 228)
    cells = [(gap + (i % 3) * (cw + gap), gap + (i // 3) * (ch + gap)) for i in range(9)]
    tiles = cache(c, "tl", lambda: [thumb_card(im, cw, ch, S(c, 18)) for im in pics])
    k = 0
    for i, (x, y) in enumerate(cells):
        if i != 4:
            place(out, tiles[k], x + cw / 2, y + ch / 2, enter(c, 0.3 + k * 0.09), 0, fade(c, 0.3 + k * 0.09, 0.05))
            k += 1
    x4, y4 = cells[4]
    box = (x4 * p, y4 * p, c.W - (c.W - x4 - cw) * p, c.H - (c.H - y4 - ch) * p)
    paste_scaled(out, frame, box, int(S(c, 18) * p))
    if p > 0.5:
        cv2.rectangle(out, (int(box[0]), int(box[1])), (int(box[2]), int(box[3])), CORAL, max(2, S(c, 8)))
    for (x, y), s in zip(cells, labels):
        t = text(c, s, S(c, 36), PAPER, cw, S(c, 3))
        place(out, t, x + t.width / 2 + S(c, 14), y + ch - t.height / 2 - S(c, 14), 1, 0, fade(c, 1.0))
    return out


@scene("broll_split", "A picture on top with a tag, you below", "Show the product while you talk",
       images="", tag="Naya design", dur=3.5)
def broll_split(frame, c):
    pic = cache(c, "pic", lambda: np.array(pictures(c, 1)[0].convert("RGB")))
    p = ease(c.lt / 0.4) * ease((c.dur - c.lt) / 0.3)
    ph = int(c.H * 0.45 * p)
    if ph < 4:
        return frame
    out = frame.copy()
    low = c.H - ph
    shift = int(min(ph, max(0, (c.H - low) * 0.35)))
    out[ph:] = frame[shift:shift + low]
    paste_scaled(out, zoom_at(pic, 1 + 0.08 * c.p, pic.shape[1] / 2, pic.shape[0] / 2), (0, 0, c.W, ph))
    cv2.line(out, (0, ph), (c.W, ph), (255, 255, 255), max(2, S(c, 8)))
    t = text(c, c.params["tag"], S(c, 58), INK, c.W * 0.7)
    box, pad = panel(t.width + S(c, 60), t.height + S(c, 30), A((255, 255, 255)), S(c, 12))
    put(box, t, pad + S(c, 30), pad + S(c, 15))
    place(out, box, c.W * 0.6, ph - S(c, 20), enter(c, 0.4), -4, fade(c, 0.4, 0.1))
    return out


@scene("logo_orbit", "Your logos pop onto white tiles and circle your head", "Partners, platforms you really use",
       needs=("person",), images="", count=6, speed=0.18, dur=4.0)
def logo_orbit(frame, c):
    if not c.params["images"]:
        raise ZfxError("logo_orbit needs images=<folder of logo pictures you are allowed to use>")
    n = int(clamp(float(c.params["count"]), 2, 10))

    def build():
        out = []
        for im in pictures(c, n):
            box, pad = panel(S(c, 170), S(c, 170), A((255, 255, 255)), S(c, 36))
            logo = im.convert("RGBA")
            logo.thumbnail((S(c, 120), S(c, 120)))
            put(box, logo, (box.width - logo.width) / 2, (box.height - logo.height) / 2)
            out.append(box)
        return out
    tiles = cache(c, "lg", build)
    m = person(c)
    hx, hy, fw = head(c)
    for i, tile in enumerate(tiles):
        a = 2 * math.pi * (i / n + c.t * float(c.params["speed"]))
        depth = math.sin(a)
        place(frame, tile, hx + math.cos(a) * min(c.W * 0.4, fw * 1.7), hy + depth * fw * 0.9,
              (0.75 + 0.25 * (depth + 1) / 2) * enter(c, i * 0.12), 0, envelope(c, 0.2), m if depth < 0 else None)
    return frame


# ================ frame looks and camera moments ================
@scene("phone_frame", "Your video shrinks into a reel card with icons", "'Watch this reel', recaps",
       handle="@yourbrand", dur=3.0)
def phone_frame(frame, c):
    p = ease(c.lt / 0.45) * ease((c.dur - c.lt) / 0.35)
    bg = (blur(frame, S(c, 40)) * 0.4).astype(np.uint8)
    w, h = int(c.W * (1 - 0.24 * p)), int(c.H * (1 - 0.24 * p))
    x0, y0 = (c.W - w) // 2, (c.H - h) // 2
    paste_scaled(bg, frame, (x0, y0, x0 + w, y0 + h), int(S(c, 48) * p))
    if p > 0.6:
        x, y = x0 + w - S(c, 70), y0 + h - S(c, 360)
        r = S(c, 24)
        cv2.circle(bg, (x - r // 2, y), r // 2 + 4, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(bg, (x + r // 2, y), r // 2 + 4, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.fillConvexPoly(bg, np.array([(x - r - 2, y + 2), (x + r + 2, y + 2), (x, y + r + 12)], np.int32), (255, 255, 255), cv2.LINE_AA)
        cv2.circle(bg, (x, y + S(c, 110)), r, (255, 255, 255), max(2, S(c, 6)), cv2.LINE_AA)
        cv2.polylines(bg, [np.array([(x - r, y + S(c, 200)), (x + r, y + S(c, 190)), (x, y + S(c, 235))], np.int32)], True, (255, 255, 255), max(2, S(c, 6)), cv2.LINE_AA)
        t = text(c, c.params["handle"], S(c, 42), PAPER, w * 0.6, S(c, 3))
        place(bg, t, x0 + S(c, 40) + t.width / 2, y0 + h - S(c, 60), 1, 0, fade(c, 0.4))
    return bg


@scene("before_after", "A slider sweeps across showing your footage before and after grading", "Colour or product transformations",
       before="Pehle", after="Baad", strength=1.0)
def before_after(frame, c):
    f = frame.astype(np.float32)
    flat = f.mean(axis=2, keepdims=True)
    before = np.clip((f * 0.35 + flat * 0.65 - 128) * 0.82 + 118, 0, 255).astype(np.uint8)
    p = ease(c.lt / (c.dur * 0.75))
    x = int(c.W * (1 - p))
    out = frame.copy()
    out[:, :x] = before[:, :x]
    a = envelope(c, 0.2)
    if 0 < x < c.W:
        cv2.line(out, (x, 0), (x, c.H), (255, 255, 255), max(2, S(c, 6)))
        cv2.circle(out, (x, c.H // 2), S(c, 38), (255, 255, 255), -1, cv2.LINE_AA)
    for s, cx in ((c.params["before"], 0.18), (c.params["after"], 0.82)):
        t = text(c, s, S(c, 46), PAPER, c.W * 0.3, S(c, 3))
        place(out, t, c.W * cx, c.H - S(c, 120), 1, 0, a)
    return out


@scene("editor_timeline", "A cinematic red grade with an editing timeline and moving playhead", "Behind the scenes, 'how I edit'",
       needs=("person",), title="AUTO EDIT", sub="ZFX Studio")
def editor_timeline(frame, c):
    m = person(c)
    a = envelope(c, 0.3)
    g = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY).astype(np.float32)[..., None]
    red = np.clip(g * [0.95, 0.24, 0.22] + [18, 0, 0], 0, 255)
    if m is not None:
        red = red + (frame - red) * m * 0.85
    frame = (frame + (red - frame) * a).astype(np.uint8)
    h = S(c, 300)

    def build():
        im = text(c, c.params["title"], S(c, 130), PAPER, c.W * 6)
        k = min(1.0, c.W * 0.9 / im.width)
        return im.resize((int(im.width * k), int(im.height * k))), text(c, c.params["sub"], S(c, 42), (255, 176, 176))
    t, sb = cache(c, "t", build)
    block = t.height + sb.height + S(c, 24)
    up = roomy(c, block + S(c, 90))
    y = S(c, 96) if up else c.H - h - S(c, 80) - block  # no room above the head: sit just above the timeline
    x, k = c.W / 2, 1.0
    if not up and c.anchor:
        room = c.H - h - S(c, 80) - spots(c)[1]
        k = min(1.0, room / block)
        if k < 0.45:  # close shot: use the empty side of the frame
            x0, x1 = free_side(c.W, c.anchor)
            x, k, y = (x0 + x1) / 2, min(1.0, (x1 - x0) * 0.86 / t.width), c.H * 0.3
        else:
            y = spots(c)[1] + S(c, 10)
    place(frame, t, x, y + t.height * k / 2, k, 0, a)
    place(frame, sb, x, y + (t.height + S(c, 24) + sb.height / 2) * k, max(k, 0.7), 0, fade(c, 0.3))
    rec = f"REC {int(c.t // 60):02d}:{int(c.t % 60):02d}"
    if int(c.t * 2) % 2 == 0:
        cv2.circle(frame, (S(c, 56), S(c, 56)), S(c, 12), (255, 60, 60), -1, cv2.LINE_AA)
    rt = text(c, rec, S(c, 34))
    place(frame, rt, S(c, 82) + rt.width / 2, S(c, 56), 1, 0, a)
    y0 = int(c.H - h - S(c, 50) + (1 - ease(c.lt / 0.4)) * h)
    glass(frame, (S(c, 30), y0, c.W - S(c, 30), y0 + h), S(c, 24), (10, 10, 14), 0.7, a)
    rng = np.random.default_rng(2)
    for row in range(3):
        x = S(c, 60)
        while x < c.W - S(c, 80):
            w = int(rng.uniform(70, 220) * unit(c))
            y = y0 + S(c, 60) + row * S(c, 74)
            cv2.rectangle(frame, (x, y), (min(c.W - S(c, 60), x + w), y + S(c, 54)), (228, 52, 52) if row < 2 else (130, 40, 40), -1)
            x += w + S(c, 10)
    px = int(S(c, 60) + (c.W - S(c, 120)) * c.p)
    cv2.line(frame, (px, y0 + S(c, 24)), (px, y0 + h - S(c, 20)), (255, 255, 255), max(2, S(c, 5)))
    return frame


@scene("focus_lock", "Corner brackets snap onto your face and the camera follows", "'Listen to this'",
       zoom=1.3, tag="")
def focus_lock(frame, c):
    p = ease(c.lt / 0.35) * ease((c.dur - c.lt) / 0.35)
    hx, hy, fw = head(c)
    z = 1 + (float(c.params["zoom"]) - 1) * p * min(1.0, c.k)
    frame = zoom_at(frame, z, hx, hy)
    r = min(c.W * 0.4, fw * z * 0.6) * (1 + 0.9 * (1 - ease(c.lt / 0.25)))
    ln, th = int(r * 0.35), max(3, S(c, 8))
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = int(hx + sx * r), int(hy + sy * r * 1.15)
            cv2.line(frame, (x, y), (x - sx * ln, y), (255, 255, 255), th, cv2.LINE_AA)
            cv2.line(frame, (x, y), (x, y - sy * ln), (255, 255, 255), th, cv2.LINE_AA)
    if c.params["tag"]:
        t = text(c, c.params["tag"], S(c, 44), INK)
        box, pad = panel(t.width + S(c, 40), t.height + S(c, 22), A(GOLD), S(c, 10))
        put(box, t, pad + S(c, 20), pad + S(c, 11))
        place(frame, box, hx, hy + r * 1.15 + box.height * 0.6, enter(c, 0.3), 0, fade(c, 0.3, 0.1))
    return frame


@scene("point_out", "A pause badge and a hand drawn arrow point to you", "Call out something on screen",
       label="Yeh dekhein", color="#ffc42e", side="right")
def point_out(frame, c):
    col = rgb(c.params["color"])
    hx, hy, fw = head(c)
    right = c.params["side"] != "left"
    sx = c.W * (0.86 if right else 0.14)
    sy = max(c.H * 0.1, hy - fw * 1.9)
    ex, ey = hx + (fw * 0.85 if right else -fw * 0.85), hy - fw * 0.25
    mid = (sx + (S(c, 40) if right else -S(c, 40)), ey - fw * 0.5)
    n = int(30 * ease((c.lt - 0.2) / 0.5))
    pts = [tuple(int((1 - t) ** 2 * a + 2 * (1 - t) * t * m_ + t ** 2 * b) for a, m_, b in zip((sx, sy), mid, (ex, ey))) for t in (i / 30 for i in range(n + 1))]
    if len(pts) > 1:
        cv2.polylines(frame, [np.array(pts, np.int32)], False, col, max(3, S(c, 10)), cv2.LINE_AA)
    if n >= 30:
        ang = math.atan2(ey - mid[1], ex - mid[0])
        for da in (2.6, -2.6):
            cv2.line(frame, (int(ex), int(ey)), (int(ex + math.cos(ang + da) * S(c, 55)), int(ey + math.sin(ang + da) * S(c, 55))), col, max(3, S(c, 10)), cv2.LINE_AA)
    a = envelope(c, 0.15)
    badge, pad = panel(S(c, 100), S(c, 100), A((24, 25, 31), 230), S(c, 24))
    d = ImageDraw.Draw(badge)
    for dx in (S(c, 30), S(c, 58)):
        d.rectangle((pad + dx, pad + S(c, 28), pad + dx + S(c, 14), pad + S(c, 72)), fill=A(PAPER))
    place(frame, badge, S(c, 100), S(c, 100), enter(c), 0, a)
    t = text(c, c.params["label"], S(c, 58), col, c.W * 0.4, S(c, 4))
    place(frame, t, clamp(sx, t.width / 2 + S(c, 20), c.W - t.width / 2 - S(c, 20)), sy - t.height * 0.7, 1, -4, fade(c, 0.1))
    return frame


@scene("doodle", "Marker doodles draw themselves around you", "Playful emphasis", message="Yeh main", color="#ffc42e", dur=3.0)
def doodle(frame, c):
    col = rgb(c.params["color"])
    hx, hy, fw = head(c)
    th = max(3, S(c, 8))
    p = ease(c.lt / 0.8)
    rng = np.random.default_rng(6)
    jitter = int(c.t * 8) % 3
    pts = [(hx + math.cos(t) * fw * (0.86 + 0.03 * math.sin(3 * t + jitter)), hy + math.sin(t) * fw * (1.12 + 0.03 * math.cos(4 * t + jitter)))
           for t in np.linspace(-1.9, -1.9 + 6.6 * p, max(2, int(70 * p)))]
    cv2.polylines(frame, [np.array(pts, np.int32)], False, col, th, cv2.LINE_AA)
    for i in range(6):
        q = ease((c.lt - 0.6 - i * 0.12) / 0.25)
        if q <= 0:
            continue
        x = hx + (-1 if i % 2 else 1) * fw * rng.uniform(1.15, 1.6)
        y = hy + fw * rng.uniform(-1.4, 1.2)
        r = S(c, 30) * q
        for a in (0, math.pi / 2, math.pi / 4, 3 * math.pi / 4):
            rr = r if a in (0, math.pi / 2) else r * 0.5
            cv2.line(frame, (int(x - math.cos(a) * rr), int(y - math.sin(a) * rr)), (int(x + math.cos(a) * rr), int(y + math.sin(a) * rr)), col, max(2, th // 2), cv2.LINE_AA)
    t = cache(c, "t", lambda: text(c, c.params["message"], S(c, 60), col, c.W * 0.4, S(c, 4)))
    place(frame, t, min(c.W - t.width / 2 - S(c, 20), hx + fw * 1.1), max(t.height, hy - fw * 1.5), 1, 8, fade(c, 0.8) * 1.0)
    return frame


@scene("select_resize", "An editor selection box grabs your number and drags it bigger", "'Double', 'grow'",
       needs=("person",), value="2X", color="#3b82f6")
def select_resize(frame, c):
    col = rgb(c.params["color"])
    im = cache(c, "v", lambda: text(c, c.params["value"], S(c, 300), PAPER, c.W * 2))
    s = 0.4 + 0.6 * ease((c.lt - 0.7) / 0.7)
    s = min(s, c.W * 0.86 / im.width, max(0.3, (spots(c)[0] - S(c, 50)) * 1.15 / im.height) if c.anchor else 9)
    w, h = im.width * s, im.height * s
    cx, cy = c.W / 2, max(h / 2 + S(c, 80), spots(c)[0] - h * 0.15)
    m = person(c)
    a = envelope(c, 0.15)
    place(frame, im, cx, cy, s, 0, a, m)
    x0, y0, x1, y1 = int(cx - w / 2 - S(c, 20)), int(cy - h / 2 - S(c, 20)), int(cx + w / 2 + S(c, 20)), int(cy + h / 2 + S(c, 20))
    if c.lt > 0.3:
        cv2.rectangle(frame, (x0, y0), (x1, y1), col, max(2, S(c, 5)))
        r = S(c, 14)
        for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            cv2.rectangle(frame, (x - r, y - r), (x + r, y + r), (255, 255, 255), -1)
            cv2.rectangle(frame, (x - r, y - r), (x + r, y + r), col, max(2, S(c, 4)))
        q = ease((c.lt - 0.3) / 0.35)
        px, py = int(x1 + (1 - q) * S(c, 220)), int(y1 + (1 - q) * S(c, 260))
        arrow = np.array([(0, 0), (0, 60), (15, 46), (27, 72), (40, 66), (28, 41), (47, 40)], np.float32) * unit(c) + (px, py)
        cv2.fillPoly(frame, [arrow.astype(np.int32)], (255, 255, 255), cv2.LINE_AA)
        cv2.polylines(frame, [arrow.astype(np.int32)], True, (0, 0, 0), max(1, S(c, 3)), cv2.LINE_AA)
    return frame


@scene("wave_trim", "Your voice waveform: silent ends collapse until only words remain", "Editing tips, 'cut the silence'",
       title="SILENCE CUT")
def wave_trim(frame, c):
    n = 64

    def build():
        env = np.asarray(c.env, np.float32)
        a = int(max(0, (c.t - c.lt)) * c.fps)
        seg = env[a:a + max(2, int(c.dur * c.fps))]
        v = np.interp(np.linspace(0, len(seg) - 1, n), np.arange(len(seg)), seg) if len(seg) > 1 else np.zeros(n)
        v = v / (v.max() or 1)
        v[:12] *= 0.05
        v[-12:] *= 0.05
        return v
    v = cache(c, "v", build)
    w, h = int(c.W * 0.82), S(c, 250)
    cy = clear_top(c, h, S(c, 60)) + h / 2
    glass(frame, (c.W / 2 - w / 2, cy - h / 2, c.W / 2 + w / 2, cy + h / 2), S(c, 30), (16, 17, 22), 0.75, fade(c, 0, 0.2))
    q = ease((c.lt - c.dur * 0.4) / (c.dur * 0.25))
    widths = [(1 - q) if (i < 12 or i >= n - 12) else 1.0 for i in range(n)]
    bw = (w - S(c, 60)) / n
    x = c.W / 2 - sum(widths) * bw / 2
    for i in range(n):
        bh = max(S(c, 3), v[i] * h * 0.34)
        col = CORAL if (i < 12 or i >= n - 12) else PAPER
        if widths[i] > 0.05:
            cv2.rectangle(frame, (int(x), int(cy + S(c, 24) - bh)), (int(x + bw * widths[i] * 0.65) + 1, int(cy + S(c, 24) + bh)), col, -1)
        x += bw * widths[i]
    place(frame, text(c, c.params["title"], S(c, 38), GOLD), c.W / 2, cy - h / 2 + S(c, 40), 1, 0, fade(c))
    return frame


@scene("progress_glitch", "A progress bar runs while the picture breaks apart", "'Delete this habit'",
       message="Purani aadat hata rahe hain", color="#58a6ff")
def progress_glitch(frame, c):
    p = clamp(c.lt / (c.dur * 0.85))
    a = envelope(c, 0.15)
    rng = np.random.default_rng([8, int(c.t * 12)])
    out = frame.copy()
    for _ in range(int(3 + 9 * p)):
        y, h = int(rng.integers(0, c.H - 10)), int(rng.integers(S(c, 10), S(c, 90) + 11))
        out[y:y + h] = np.roll(out[y:y + h], int(rng.integers(-S(c, 90), S(c, 90) + 1) * p), axis=1)
    off = int(S(c, 16) * p)
    out[..., 0] = np.roll(out[..., 0], off, axis=1)
    out[..., 2] = np.roll(out[..., 2], -off, axis=1)
    out = (frame + (out.astype(np.float32) - frame) * a).astype(np.uint8)
    t = text(c, c.params["message"], S(c, 44), INK, c.W * 0.7)
    w, h = int(c.W * 0.8), t.height + S(c, 120)
    box, pad = panel(w, h, A((250, 250, 252), 246), S(c, 24))
    put(box, t, pad + S(c, 34), pad + S(c, 28))
    d = ImageDraw.Draw(box)
    by = pad + h - S(c, 56)
    d.rounded_rectangle((pad + S(c, 34), by, pad + w - S(c, 34), by + S(c, 22)), S(c, 11), fill=(222, 224, 230, 255))
    d.rounded_rectangle((pad + S(c, 34), by, pad + S(c, 56) + (w - S(c, 90)) * p, by + S(c, 22)), S(c, 11), fill=A(rgb(c.params["color"])))
    place(out, box, c.W / 2, clear_top(c, box.height, S(c, 50)) + box.height / 2, enter(c), 0, fade(c, 0, 0.1))
    return out


@scene("tunnel", "The frame repeats into itself and spins", "'It goes deeper'", speed=1.0, spin=20.0)
def tunnel(frame, c):
    p = ease(c.lt / 0.4) * ease((c.dur - c.lt) / 0.4)
    ratio = 0.72
    z = ratio ** -((c.lt * float(c.params["speed"])) % 1.0)
    out = frame.copy()
    for k in range(1, 7):
        s = ratio ** k * z
        if s >= 0.999:
            continue
        M = cv2.getRotationMatrix2D((c.W / 2, c.H * 0.45), float(c.params["spin"]) * k * p / 2, s)
        layer = cv2.warpAffine(frame, M, (c.W, c.H), flags=cv2.INTER_LINEAR)
        mask = cv2.warpAffine(np.full((c.H, c.W), 255, np.uint8), M, (c.W, c.H))
        edge = cv2.morphologyEx(mask, cv2.MORPH_GRADIENT, np.ones((max(3, S(c, 8)),) * 2, np.uint8))
        out[mask > 127] = layer[mask > 127]
        out[edge > 127] = (255, 255, 255)
    return (frame + (out.astype(np.float32) - frame) * p).astype(np.uint8)


@scene("dot_reveal", "Your shot builds out of glowing dots, then snaps sharp", "Opening shot", dur=1.8, cell=22)
def dot_reveal(frame, c):
    if c.p >= 0.999:
        return frame
    cell = max(6, S(c, float(c.params["cell"])))
    small = cv2.resize(frame, (c.W // cell + 1, c.H // cell + 1), interpolation=cv2.INTER_AREA)
    big = cv2.resize(small, (small.shape[1] * cell, small.shape[0] * cell), interpolation=cv2.INTER_NEAREST)[:c.H, :c.W]

    def build():
        yy, xx = np.mgrid[0:c.H, 0:c.W]
        return np.hypot(xx % cell - cell / 2, yy % cell - cell / 2), np.random.default_rng(1).random((c.H // cell + 1, c.W // cell + 1))
    dist, delay = cache(c, "d", build)
    d = cv2.resize(delay, (delay.shape[1] * cell, delay.shape[0] * cell), interpolation=cv2.INTER_NEAREST)[:c.H, :c.W]
    r = np.clip((c.p * 2.2 - d), 0, 1) * cell * 0.55
    out = np.where((dist < r)[..., None], np.clip(big.astype(np.int16) + 18, 0, 255), 6).astype(np.uint8)
    q = ease((c.p - 0.75) / 0.25)
    return cv2.addWeighted(out, 1 - q, frame, q, 0)


@scene("studio_backdrop", "A soft colour studio behind you, giant word and a profile card", "Creator intro",
       needs=("person",), word="REELS", name="Your Brand", handle="@yourbrand", button="Follow", color="#c9b8ff")
def studio_backdrop(frame, c):
    m = person(c)
    a = envelope(c, 0.3)
    if m is not None:
        col = np.array(rgb(c.params["color"]), np.float32)
        grad = cache(c, "bg", lambda: np.clip(col + np.linspace(-26, 40, c.H, dtype=np.float32)[:, None, None], 0, 255) * np.ones((1, c.W, 1), np.float32))
        bg = frame + (grad - frame) * a
        frame = (bg + (frame - bg) * m).astype(np.uint8)
    im = big_word(c, c.params["word"], 0.92, (255, 255, 255))
    if not tight(c):  # on close-ups the profile card needs the lower area
        place(frame, im, c.W / 2, word_y(c, im), 0.8 + 0.2 * enter(c), 0, a, m)
    nm, hd = text(c, c.params["name"], S(c, 48), INK), text(c, c.params["handle"], S(c, 32), MUTE)
    bt = text(c, c.params["button"], S(c, 40))
    w, h = int(c.W * 0.84), S(c, 150)
    box, pad = panel(w, h, A((255, 255, 255), 244), S(c, 32))
    d = ImageDraw.Draw(box)
    d.ellipse((pad + S(c, 24), pad + S(c, 28), pad + S(c, 118), pad + S(c, 122)), fill=A((150, 120, 240)))
    put(box, nm, pad + S(c, 142), pad + S(c, 28))
    put(box, hd, pad + S(c, 142), pad + S(c, 92))
    d.rounded_rectangle((pad + w - bt.width - S(c, 84), pad + S(c, 40), pad + w - S(c, 28), pad + h - S(c, 40)), S(c, 35), fill=A((124, 92, 255)))
    put(box, bt, pad + w - bt.width - S(c, 56), pad + (h - bt.height) / 2)
    place(frame, box, c.W / 2, lower_y(c, h) + (1 - enter(c, 0.4)) * S(c, 100), 1, 0, fade(c, 0.4, 0.15))
    return frame


@scene("pill_clicks", "A cursor clicks your points one by one as pills light up", "Feature lists",
       pills="Delivery|Warranty|Exchange|Gift box", color="#3b82f6", dur=4.0)
def pill_clicks(frame, c):
    labels = items(c, "pills", 6)
    at = ticks(c, len(labels), 0.5)
    col = rgb(c.params["color"])
    _, chin = spots(c)
    base = min(c.H - S(c, 380), max(chin + S(c, 80), c.H * 0.66))
    spots_ = [(c.W * (0.27 if i % 2 == 0 else 0.73), base + (i // 2) * S(c, 130)) for i in range(len(labels))]
    for i, (s, (x, y)) in enumerate(zip(labels, spots_)):
        on = c.lt >= at[i]
        t = text(c, s, S(c, 46), PAPER if on else INK, c.W * 0.36)
        box, pad = panel(t.width + S(c, 70), S(c, 96), A(col if on else (255, 255, 255)), S(c, 48))
        put(box, t, pad + S(c, 35), pad + (S(c, 96) - t.height) / 2)
        place(frame, box, x, y, enter(c, 0.08 * i) * (0.92 if 0 <= c.lt - at[i] < 0.12 else 1), 0, fade(c, 0.08 * i, 0.1))
    nxt = next((i for i, a in enumerate(at) if c.lt < a + 0.15), len(labels) - 1)
    prev = spots_[nxt - 1] if nxt else (c.W * 0.9, c.H * 0.95)
    q = ease((c.lt - (at[nxt - 1] + 0.15 if nxt else 0)) / 0.35)
    px, py = (prev[k] + (spots_[nxt][k] - prev[k]) * q for k in (0, 1))
    arrow = np.array([(0, 0), (0, 60), (15, 46), (27, 72), (40, 66), (28, 41), (47, 40)], np.float32) * unit(c) + (px, py)
    if c.dur - c.lt > 0.2:
        cv2.fillPoly(frame, [arrow.astype(np.int32)], (255, 255, 255), cv2.LINE_AA)
        cv2.polylines(frame, [arrow.astype(np.int32)], True, (0, 0, 0), max(1, S(c, 3)), cv2.LINE_AA)
    return frame


@scene("ramp_panel", "The camera surges in with blur while a speed curve draws above you", "Speed ramp moments (pair with plan 'speed')",
       top_speed=4.0, zoom=1.3, dur=2.2)
def ramp_panel(frame, c):
    bell = math.sin(math.pi * c.p) ** 2
    hx, hy, _ = head(c)
    z = 1 + (float(c.params["zoom"]) - 1) * bell
    out = zoom_at(frame, z, hx, hy).astype(np.float32)
    spread = math.sin(math.pi * c.p) * abs(math.cos(math.pi * c.p)) * 0.07
    if spread > 0.005:
        for k in (1, 2, 3):
            out += zoom_at(frame, z + spread * k / 3, hx, hy)
        out /= 4
    out = out.astype(np.uint8)
    w, h = int(c.W * 0.7), S(c, 230)
    x0, y0 = (c.W - w) // 2, int(S(c, 80) if clear_top(c, h, S(c, 80)) == S(c, 80) else c.H * 0.95 - h)
    glass(out, (x0, y0, x0 + w, y0 + h), S(c, 28), (16, 17, 22), 0.7, envelope(c, 0.15))
    top = float(c.params["top_speed"])
    pts = [(x0 + S(c, 30) + (w - S(c, 60)) * i / 40, y0 + h - S(c, 34) - (h - S(c, 110)) * math.sin(math.pi * i / 40) ** 2) for i in range(41)]
    cv2.polylines(out, [np.array(pts, np.int32)], False, MUTE, max(1, S(c, 4)), cv2.LINE_AA)
    i = int(c.p * 40)
    if i > 1:
        cv2.polylines(out, [np.array(pts[:i + 1], np.int32)], False, GOLD, max(2, S(c, 8)), cv2.LINE_AA)
    cv2.circle(out, tuple(int(v) for v in pts[i]), S(c, 12), (255, 255, 255), -1, cv2.LINE_AA)
    place(out, text(c, f"{1 + (top - 1) * bell:.1f}x", S(c, 56), GOLD), x0 + w - S(c, 90), y0 + S(c, 46), 1, 0, envelope(c, 0.15))
    place(out, text(c, "SPEED", S(c, 36), (205, 208, 218)), x0 + S(c, 100), y0 + S(c, 46), 1, 0, envelope(c, 0.15))
    return out
