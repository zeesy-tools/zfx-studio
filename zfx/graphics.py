"""Titles, name tags, charts, quotes, prices and end cards. Colours come from the theme or brand kit."""
import math
import cv2
import numpy as np
from PIL import Image, ImageDraw
from . import text as T
from .core import ZfxError
from .effects import _clear_y, blend, blur, clamp, ease, effect, out_back, rgb, unit
from .kit import A, cache, enter, fade, glass, items, panel, place, put, text, thumb_card
from .media import open_picture
from .stickers import art
from .themes import ink_on


def pick(c, key, allowed):
    v = str(c.params[key])
    if v not in allowed:
        raise ZfxError(f"{key} must be one of {', '.join(allowed)}")
    return v


def col(c, name):
    return rgb(c.theme[name])


def ink(colour):
    """Readable text colour for a block of this colour (r, g, b)."""
    return rgb(ink_on("#%02x%02x%02x" % tuple(colour[:3])))


def spot(c, w, h, prefer="bottom"):
    """Centre for a card: beside the face on wide videos, above or below it on tall ones."""
    if c.W > c.H:
        fx = (c.anchor[0] + c.anchor[2] / 2) / c.W if c.anchor else 0.3
        return (c.W * 0.96 - w / 2 if fx < 0.55 else c.W * 0.04 + w / 2), c.H * 0.47
    return c.W / 2, _clear_y(c, h, prefer) + h / 2


def number(s, what):
    try:
        return float(str(s).replace(",", "").replace("%", "").strip())
    except ValueError:
        raise ZfxError(f"{what} needs numbers, got {s!r}")


def pairs(c, key, n=6):
    """'Label:12|Other:30' -> [(label, value)]"""
    out = []
    for s in items(c, key, n):
        if ":" not in s:
            raise ZfxError(f"{key} looks like 'Name:12|Other:30', got {s!r}")
        a, b = s.rsplit(":", 1)
        out.append((a.strip(), number(b, key)))
    if not out:
        raise ZfxError(f"{key} is empty")
    return out


def lines_of(c, s, size, max_w):
    """Words split into lines that fit, without drawing them. "|" forces a new line."""
    if "|" in str(s):
        return [r for part in str(s).split("|") for r in lines_of(c, part, size, max_w)]
    out, cur, w = [], [], 0
    for word in str(s).split():
        ww = T.word_image(word, size, (255, 255, 255, 255), lang=c.lang)[0].width + size * 0.24
        if cur and w + ww > max_w:
            out.append(" ".join(cur))
            cur, w = [], 0
        cur.append(word)
        w += ww
    return out + ([" ".join(cur)] if cur else [])


def stack(ims, gap):
    w, h = max(i.width for i in ims), sum(i.height for i in ims) + gap * (len(ims) - 1)
    return w, h


# ---------------- titles ----------------
TITLES = ("rise", "outline", "blocks", "one_word", "highlighter", "poster")


@effect("hook_title", "text", "Opening title in six styles: rise, outline, blocks, one_word, highlighter, poster", "Hook, topic change; pick the style that suits the mood",
        dur=3.0, zone="upper", sound="impact", text="Your hook here", style="rise", size=104, color="#7c5cff")
def hook_title(frame, c):
    style, u = pick(c, "style", TITLES), unit(c)
    size, main, ink_ = int(float(c.params["size"]) * u), rgb(c.params["color"]), col(c, "text")
    s, gone = str(c.params["text"]), ease((c.dur - c.lt) / 0.22)
    if not s.strip():
        return frame
    if style == "one_word":
        words = s.replace("|", " ").split()
        per = max(0.18, c.dur * 0.85 / len(words))
        i = min(len(words) - 1, int(c.lt / per))
        im = cache(c, f"w{i}", lambda: text(c, words[i], size * 1.9, main if i % 2 else ink_, c.W * 0.9, max(2, int(7 * u))))
        place(frame, im, c.W / 2, _clear_y(c, int(size * 2.4)) + size * 1.2, 0.72 + 0.28 * out_back((c.lt - i * per) / 0.16), 0, gone)
        return frame

    def build():
        if style == "poster":  # every line is stretched to the same width
            words = s.replace("|", " ").split()
            n = max(1, round(len(words) / 2)) if len(words) > 2 else len(words)
            cut = [words[round(i * len(words) / n):round((i + 1) * len(words) / n)] for i in range(n)]
            out = []
            for i, ws in enumerate(cut):
                im = text(c, " ".join(ws), size, main if i % 2 else ink_, 9999, max(2, int(4 * u)))
                k = min(c.W * 0.86 / im.width, size * 1.9 / max(1, im.height))
                out.append(im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS))
            return out
        rows = lines_of(c, s, size, c.W * 0.82)
        if style == "blocks":
            out = []
            for i, r in enumerate(rows):
                bg = main if i % 2 == 0 else col(c, "text")
                im = text(c, r, size * 0.86, ink(bg), 9999)
                box = Image.new("RGBA", (im.width + int(44 * u), im.height + int(26 * u)), A(bg))
                put(box, im, 22 * u, 13 * u)
                out.append(box)
            return out
        return [text(c, r, size, ink_, 9999, 0 if style == "outline" else max(2, int(5 * u))) for r in rows]

    ims = cache(c, "ims", build)
    gap = int((8 if style in ("blocks", "poster") else 16) * u)
    _, h = stack(ims, gap)
    y = _clear_y(c, h)
    for i, im in enumerate(ims):
        q = ease((c.lt - i * 0.12) / 0.38)
        x = (c.W - im.width) / 2
        if q > 0:
            if style == "rise":  # the line comes up from behind an invisible edge
                cut = int(im.height * (1 - q))
                T.paste(frame, im.crop((0, 0, im.width, max(1, im.height - cut))), x, y + cut, gone)
            elif style == "outline":
                arr = np.asarray(im.getchannel("A"))
                k = max(2, int(3 * u))
                edge = cache(c, f"e{i}", lambda: cv2.dilate(arr, np.ones((k, k), np.uint8)) - cv2.erode(arr, np.ones((k, k), np.uint8)))
                line = Image.new("RGBA", im.size, A(ink_, 0))
                line.putalpha(Image.fromarray(edge))
                T.paste(frame, line, x, y, q * gone)
                w = int(im.width * ease((c.lt - 0.45 - i * 0.18) / 0.5))
                if w > 1:
                    solid = Image.new("RGBA", im.size, A(main, 0))
                    solid.putalpha(im.getchannel("A"))
                    T.paste(frame, solid.crop((im.width - w, 0, im.width, im.height)) if T.is_rtl(s) else solid.crop((0, 0, w, im.height)), x + (im.width - w if T.is_rtl(s) else 0), y, gone)
            elif style == "highlighter":
                w = int((im.width + 30 * u) * ease((c.lt - 0.35 - i * 0.2) / 0.4))
                if w > 2 and i == len(ims) - 1:
                    bar = Image.new("RGBA", (w, int(im.height * 0.62)), A(main, 235))
                    T.paste(frame, bar, x - 15 * u, y + im.height * 0.3, gone)
                T.paste(frame, im, x, y, q * gone)
            else:
                side = -1 if i % 2 else 1
                T.paste(frame, im, x + side * (1 - q) * c.W * (1 if style == "blocks" else 0.25), y, gone * (1 if style == "blocks" else q))
        y += im.height + gap
    return frame


TAGS = ("bar", "line", "tab", "card", "split")


@effect("name_tag", "overlay", "Name and role in five styles: bar, line, tab, card, split", "Introduce a speaker; matches the theme", dur=3.8, zone="lower",
        sound="whoosh_soft", name="", role="", style="line", color="#7c5cff", image="")
def name_tag(frame, c):
    style, u, brand = pick(c, "style", TAGS), unit(c), c.theme.get("brand", {})
    name, role = str(c.params["name"] or brand.get("name") or "Your Name"), str(c.params["role"] or brand.get("role") or "")
    main, dark, light = rgb(c.params["color"]), col(c, "dark"), col(c, "text")

    def build():
        fg = {"bar": ink(main), "split": ink(main)}.get(style, light)
        edge = max(1, int(3 * u)) if style == "line" else 0
        a = text(c, name, 62 * u, fg, c.W * 0.7, edge)
        b = text(c, role, 36 * u, light if style != "bar" else ink(main), c.W * 0.7, edge) if role else None
        return a, b
    a, b = cache(c, "ims", build)
    p = int(24 * u)
    w = max(a.width, b.width if b else 0)
    h = a.height + (b.height + int(10 * u) if b else 0)
    q, out = ease(c.lt / 0.45), ease((c.dur - c.lt) / 0.3)
    x, y = c.W * 0.06, c.H * (0.66 if c.H > c.W else 0.74)
    if c.span and c.span[0] < y + h + 2 * p and c.span[1] > y:
        y = min(c.H * 0.84 - h, c.span[1] + 20 * u)
    im = Image.new("RGBA", (int(w + 4 * p + (h + 2 * p if style == "card" else 0)), int(h + 3 * p)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = ease((c.lt - 0.2) / 0.4)
    if style == "bar":
        d.rectangle((0, 0, (w + 2 * p) * q, h + 2 * p), fill=A(main))
        ox, oy = p, p
    elif style == "line":
        d.rectangle((0, p, max(3, int(7 * u)), p + (h + p) * q), fill=A(main))
        ox, oy = p * 1.3, p * 1.5
    elif style == "tab":
        d.rounded_rectangle((0, 0, w + 2 * p, h + 2 * p), 14 * u, fill=A(dark, 225 * q))
        d.rectangle((p, h + 2 * p - 6 * u, p + w * q, h + 2 * p), fill=A(main))
        ox, oy = p, p
    elif style == "split":
        d.rectangle((0, 0, (a.width + 2 * p) * q, a.height + p), fill=A(main))
        if b:
            d.rectangle((0, a.height + p, (b.width + 2 * p) * r, h + 2 * p), fill=A(dark, 235))
        ox, oy = p, p / 2
    else:
        d.rounded_rectangle((0, 0, w + h + 4 * p, h + 2 * p), (h + 2 * p) / 2, fill=A(dark, 225 * q))
        face = c.params["image"] or brand.get("logo")
        size = int(h + p)
        av = cache(c, "av", lambda: thumb_card(open_picture(face), size, size, size // 2, main) if face else None)
        if av:
            put(im, av, p / 2, p / 2)
        else:
            d.ellipse((p / 2, p / 2, p / 2 + size, p / 2 + size), fill=A(main))
            first = text(c, name[:1], 60 * u, ink(main))
            put(im, first, p / 2 + (size - first.width) / 2, p / 2 + (size - first.height) / 2)
        ox, oy = h + 2 * p, p
    words = Image.new("RGBA", im.size, (0, 0, 0, 0))
    put(words, a, ox, oy)
    if b:
        put(words, b, ox, oy + a.height + (int(10 * u) if style != "split" else p * 0.9))
    alpha = np.asarray(words, np.float32).copy()
    alpha[..., 3] *= r
    im.alpha_composite(Image.fromarray(alpha.astype(np.uint8), "RGBA"))
    if style == "line":  # no panel behind it, so a soft shadow keeps it readable
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(Image.fromarray(cv2.GaussianBlur(np.asarray(im.getchannel("A")), (0, 0), max(1.0, 7 * u))))
        T.paste(frame, sh, x, y + 3 * u, out * 0.8)
    T.paste(frame, im, x - (1 - q) * 30 * u, y, out)
    return frame


# ---------------- data ----------------
def card(c, w, h, title=""):
    """Dark panel image with an optional heading. Returns (image, pad, y where content starts)."""
    u = unit(c)
    im, pad = panel(w, h, A(col(c, "dark"), 236), int(34 * u))
    y = pad + 34 * u
    if title:
        t = text(c, title, 46 * u, col(c, "text"), w - 70 * u)
        put(im, t, pad + 35 * u, y)
        y += t.height + 26 * u
    return im, pad, y


@effect("bar_chart", "scene", "Bars grow to your real numbers, the biggest one in colour", "Comparisons, growth, survey results", dur=4.0, area="lower", sound="success",
        title="", data="2024:40|2025:65|2026:90", unit="", color="#7c5cff")
def bar_chart(frame, c):
    rows, u = pairs(c, "data"), unit(c)
    top = max(abs(v) for _, v in rows) or 1
    w = min(c.W * 0.86, 920 * u)
    rh = 74 * u
    title = str(c.params["title"])
    h = len(rows) * (rh + 22 * u) + (150 if title else 70) * u
    base, pad, y0 = cache(c, "card", lambda: card(c, w, h, title))
    im = base.copy()
    d = ImageDraw.Draw(im)
    labs = cache(c, "labs", lambda: [text(c, a, 34 * u, col(c, "text"), w * 0.28) for a, _ in rows])
    lw = max(i.width for i in labs)
    x0, room = pad + 35 * u + lw + 20 * u, w - lw - 250 * u
    best = max(range(len(rows)), key=lambda i: rows[i][1])
    for i, (_, v) in enumerate(rows):
        q = ease((c.lt - 0.3 - i * 0.14) / 0.7)
        y = y0 + i * (rh + 22 * u)
        put(im, labs[i], pad + 35 * u + lw - labs[i].width, y + (rh - labs[i].height) / 2)
        bw = max(rh * 0.3, room * abs(v) / top * q)
        fill = rgb(c.params["color"]) if i == best else (118, 120, 134)
        d.rounded_rectangle((x0, y, x0 + bw, y + rh), 12 * u, fill=A(fill))
        shown = f"{v * q:,.0f}" if v == int(v) else f"{v * q:,.1f}"
        n = text(c, shown + str(c.params["unit"]), 38 * u, col(c, "text"))
        put(im, n, x0 + bw + 14 * u, y + (rh - n.height) / 2)
    x, y = spot(c, w, h)
    place(frame, im, x, y + (1 - ease(c.lt / 0.4)) * 60 * u, 1, 0, fade(c))
    return frame


@effect("donut", "scene", "A ring fills to your percentage", "One share or success rate", dur=3.2, area="lower", sound="success", value=72, label="", color="#7c5cff")
def donut(frame, c):
    v, u = clamp(number(c.params["value"], "value"), 0, 100), unit(c)
    s = int(380 * u)
    q = ease(c.lt / 1.1)
    lab = cache(c, "lab", lambda: text(c, c.params["label"], 40 * u, col(c, "text"), s * 1.5) if c.params["label"] else None)
    w, h = max(s, lab.width if lab else 0) + 80 * u, s + 80 * u + (lab.height + 24 * u if lab else 0)
    base, pad, _ = cache(c, "card", lambda: card(c, w, h))
    im = base.copy()
    k, ring = 2, Image.new("RGBA", (s * 2, s * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(ring)
    t = int(52 * u * k)
    d.arc((0, 0, s * k - 1, s * k - 1), 0, 360, fill=(255, 255, 255, 40), width=t)
    if v * q > 0.2:
        d.arc((0, 0, s * k - 1, s * k - 1), -90, -90 + 3.6 * v * q, fill=A(rgb(c.params["color"])), width=t)
    put(im, ring.resize((s, s), Image.LANCZOS), pad + (w - s) / 2, pad + 40 * u)
    n = text(c, f"{v * q:.0f}%", 110 * u, col(c, "text"))
    put(im, n, pad + (w - n.width) / 2, pad + 40 * u + (s - n.height) / 2)
    if lab:
        put(im, lab, pad + (w - lab.width) / 2, pad + s + 64 * u)
    place(frame, im, *spot(c, w, h), 0.85 + 0.15 * enter(c), 0, fade(c))
    return frame


@effect("versus", "scene", "Two sides compared, line by line", "This or that, before and after, us and others", dur=4.5, area="lower", sound="whoosh_soft",
        left="Option A", right="Option B", left_points="", right_points="", color="#7c5cff")
def versus(frame, c):
    u, main = unit(c), rgb(c.params["color"])
    w = min(c.W * 0.9, 960 * u)
    half = w / 2 - 12 * u
    a, b = items(c, "left_points", 4), items(c, "right_points", 4)

    def side(head, pts, bg, fg):
        ims = [text(c, p, 42 * u, fg, half - 96 * u) for p in pts]
        t = text(c, head, 52 * u, fg, half - 50 * u)
        return t, ims, bg
    A_, B_ = cache(c, "sides", lambda: (side(c.params["left"], a, col(c, "dark"), col(c, "text")), side(c.params["right"], b, main, ink(main))))
    h = max(t.height + 70 * u + sum(i.height + 18 * u for i in ims) for t, ims, _ in (A_, B_))
    cx, cy = spot(c, w, h)
    for sgn, (t, ims, bg) in ((-1, A_), (1, B_)):
        q = ease(c.lt / 0.4)
        im, pad = panel(half, h, A(bg, 240), int(30 * u))
        put(im, t, pad + (half - t.width) / 2, pad + 30 * u)
        y = pad + 46 * u + t.height
        for i, line in enumerate(ims):
            r = ease((c.lt - 0.6 - i * 0.45 - (0.2 if sgn > 0 else 0)) / 0.3)
            if r > 0:
                put(im, line, pad + (30 if sgn < 0 else 62) * u - (1 - r) * 20 * u, y)
            y += line.height + 18 * u
        place(frame, im, cx + sgn * (half / 2 + 12 * u + (1 - q) * c.W * 0.5), cy, 1, 0, fade(c))
    k = enter(c, 0.35, 0.3)
    if k > 0:
        r = int(92 * u)
        dot = Image.new("RGBA", (r, r), (0, 0, 0, 0))
        ImageDraw.Draw(dot).ellipse((0, 0, r - 1, r - 1), fill=A(col(c, "text")))
        vs = text(c, "VS", 38 * u, ink(col(c, "text")))
        put(dot, vs, (r - vs.width) / 2, (r - vs.height) / 2)
        place(frame, dot, cx, cy, k, 0, fade(c))
    return frame


@effect("process_line", "scene", "A line runs through your steps and lights each one", "How it works, timelines, history", dur=4.5, area="lower", sound="click",
        steps="Design|Cast|Polish|Deliver", title="", color="#7c5cff")
def process_line(frame, c):
    st, u, main = items(c, "steps", 5), unit(c), rgb(c.params["color"])
    if not st:
        raise ZfxError("steps is empty")
    w = min(c.W * 0.92, 980 * u)
    cell = (w - 60 * u) / len(st)
    labs = cache(c, "labs", lambda: [text(c, s, 32 * u, col(c, "text"), cell - 14 * u) for s in st])
    title = str(c.params["title"])
    h = 170 * u + max(i.height for i in labs) + (90 * u if title else 0)
    base, pad, y0 = cache(c, "card", lambda: card(c, w, h, title))
    im = base.copy()
    d = ImageDraw.Draw(im)
    y, xs = y0 + 40 * u, [pad + 30 * u + cell * (i + 0.5) for i in range(len(st))]
    run = clamp((c.lt - 0.3) / (c.dur * 0.6)) * (len(st) - 1 or 1)
    d.line((xs[0], y, xs[-1], y), fill=(255, 255, 255, 60), width=max(2, int(8 * u)))
    i = min(int(run), len(st) - 1)
    end = xs[i] + ((xs[i + 1] - xs[i]) * (run - i) if i + 1 < len(st) else 0)
    d.line((xs[0], y, end, y), fill=A(main), width=max(2, int(8 * u)))
    for n, x in enumerate(xs):
        on = run >= n - 0.02 and c.lt > 0.3
        r = (34 if on else 25) * u
        d.ellipse((x - r, y - r, x + r, y + r), fill=A(main) if on else (90, 92, 106, 255))
        num = text(c, str(n + 1), 34 * u, ink(main) if on else col(c, "text"))
        put(im, num, x - num.width / 2, y - num.height / 2)
        put(im, labs[n], x - labs[n].width / 2, y + 56 * u)
    place(frame, im, *spot(c, w, h), 1, 0, fade(c))
    return frame


# ---------------- words in cards ----------------
@effect("quote_card", "scene", "Frosted card with a big quote mark, lines fade in", "A strong line, a saying, a customer's words", dur=4.5, area="lower", sound="whoosh_soft",
        quote="Your line here", by="", color="#7c5cff")
def quote_card(frame, c):
    u = unit(c)
    w = min(c.W * 0.84, 900 * u)

    def build():
        rows = [text(c, r, 54 * u, col(c, "text"), 9999) for r in lines_of(c, c.params["quote"], int(54 * u), w - 100 * u)]
        by = text(c, c.params["by"], 32 * u, rgb(c.params["color"]) if c.theme["chosen"] else col(c, "text"), w - 100 * u) if c.params["by"] else None
        return rows, by
    rows, by = cache(c, "ims", build)
    gap = 16 * u
    h = 150 * u + sum(r.height + gap for r in rows) + (by.height + 30 * u if by else 0)
    cx, cy = spot(c, w, h)
    a = fade(c)
    x0, y0 = cx - w / 2, cy - h / 2
    glass(frame, (x0, y0, x0 + w, y0 + h), int(34 * u), col(c, "dark"), 0.62, a)
    mark = Image.new("RGBA", (int(96 * u), int(72 * u)), (0, 0, 0, 0))
    d = ImageDraw.Draw(mark)
    for k in (0, 50):
        d.ellipse((k * u, 28 * u, (k + 42) * u, 70 * u), fill=A(rgb(c.params["color"])))
        d.polygon([(k * u, 48 * u), ((k + 32) * u, 2 * u), ((k + 42) * u, 10 * u), ((k + 22) * u, 42 * u)], fill=A(rgb(c.params["color"])))
    place(frame, mark, x0 + 98 * u, y0 + 74 * u, enter(c, 0.1), 0, a)
    y = y0 + 125 * u
    for i, r in enumerate(rows):
        q = ease((c.lt - 0.3 - i * 0.25) / 0.4)
        T.paste(frame, r, x0 + (w - r.width) / 2, y + (1 - q) * 18 * u, q * a)
        y += r.height + gap
    if by:
        T.paste(frame, by, x0 + (w - by.width) / 2, y + 12 * u, ease((c.lt - 0.5 - len(rows) * 0.25) / 0.4) * a)
    return frame


@effect("review_card", "scene", "Stars fill up over a customer's words", "Real reviews only", dur=4.0, area="lower", sound="sparkle", quote="", by="", stars=5)
def review_card(frame, c):
    if not str(c.params["quote"]).strip():
        raise ZfxError("review_card needs quote=... with the customer's real words")
    u, n = unit(c), clamp(number(c.params["stars"], "stars"), 0, 5)
    w = min(c.W * 0.84, 860 * u)
    body = cache(c, "body", lambda: text(c, c.params["quote"], 42 * u, col(c, "text"), w - 90 * u))
    by = cache(c, "by", lambda: text(c, c.params["by"] or " ", 30 * u, (190, 192, 204), w - 90 * u))
    h = 215 * u + body.height + by.height
    base, pad, _ = cache(c, "card", lambda: card(c, w, h))
    im = base.copy()
    put(im, body, pad + (w - body.width) / 2, pad + 150 * u)
    put(im, by, pad + (w - by.width) / 2, pad + 178 * u + body.height)
    cx, cy = spot(c, w, h)
    place(frame, im, cx, cy, 1, 0, fade(c))
    star = art("star", int(78 * u), False)
    for i in range(5):
        x, y = cx + (i - 2) * 92 * u, cy - h / 2 + 84 * u
        place(frame, star, x, y, 1, 0, 0.22 * fade(c))
        part = clamp(n - i)
        k = enter(c, 0.3 + i * 0.13, 0.3)
        if part > 0 and k > 0:
            place(frame, star.crop((0, 0, max(1, int(star.width * part)), star.height)), x - star.width * (1 - part) / 2, y, k, 0, fade(c))
    return frame


@effect("poll_card", "scene", "A question with answers people can pick in the comments", "End with a question that gets replies", dur=4.5, area="lower", sound="pop",
        question="Which one would you choose?", options="A|B", color="#7c5cff")
def poll_card(frame, c):
    u, main, opts = unit(c), rgb(c.params["color"]), items(c, "options", 4)
    w = min(c.W * 0.82, 820 * u)
    q = cache(c, "q", lambda: text(c, c.params["question"], 50 * u, col(c, "text"), w - 70 * u))
    rh = 88 * u
    h = q.height + 90 * u + len(opts) * (rh + 18 * u)
    base, pad, _ = cache(c, "card", lambda: card(c, w, h))
    im = base.copy()
    put(im, q, pad + (w - q.width) / 2, pad + 36 * u)
    d = ImageDraw.Draw(im)
    labs = cache(c, "labs", lambda: [text(c, o, 40 * u, col(c, "text"), w - 200 * u) for o in opts])
    for i, lab in enumerate(labs):
        k = ease((c.lt - 0.5 - i * 0.2) / 0.3)
        if k <= 0:
            continue
        x, y = pad + 35 * u + (1 - k) * 40 * u, pad + q.height + 70 * u + i * (rh + 18 * u)
        d.rounded_rectangle((x, y, pad + w - 35 * u, y + rh), rh / 2, outline=A(main), width=max(2, int(4 * u)), fill=(255, 255, 255, 18))
        d.ellipse((x + 12 * u, y + 12 * u, x + rh - 12 * u, y + rh - 12 * u), fill=A(main))
        n = text(c, "ABCD"[i], 38 * u, ink(main))
        put(im, n, x + (rh - n.width) / 2, y + (rh - n.height) / 2)
        put(im, lab, x + rh + 14 * u, y + (rh - lab.height) / 2)
    place(frame, im, *spot(c, w, h), 0.9 + 0.1 * enter(c), 0, fade(c))
    return frame


@effect("price_burst", "callout", "Starburst with your price, the old price struck through", "Offers and launches; use real prices", dur=3.0, sound="coin",
        price="", old="", label="", at="0.78,0.3", size=0.36, color="#ff3d71")
def price_burst(frame, c):
    from .effects import off_face, xy
    if not str(c.params["price"]).strip():
        raise ZfxError("price_burst needs price=...")
    u, main = unit(c), rgb(c.params["color"])
    s = int(float(c.params["size"]) * min(c.W, c.H))

    def burst():
        k = 3
        im = Image.new("RGBA", (s * k, s * k), (0, 0, 0, 0))
        pts = []
        for i in range(36):
            r = s * k * (0.49 if i % 2 == 0 else 0.43)
            pts.append((s * k / 2 + r * math.cos(math.tau * i / 36), s * k / 2 + r * math.sin(math.tau * i / 36)))
        ImageDraw.Draw(im).polygon(pts, fill=A(main))
        return im.resize((s, s), Image.LANCZOS)

    def words():
        fg = ink(main)
        rows = [text(c, c.params["label"], s * 0.16, fg, s * 0.7)] if c.params["label"] else []
        if c.params["old"]:
            o = text(c, c.params["old"], s * 0.13, fg, s * 0.7)
            ImageDraw.Draw(o).line((0, o.height * 0.62, o.width, o.height * 0.38), fill=A(fg), width=max(2, int(6 * u)))
            rows.append(o)
        rows.append(text(c, c.params["price"], s * (0.22 if c.params["old"] else 0.34), fg, s * 0.8))
        w, h = stack(rows, int(8 * u))
        im, y = Image.new("RGBA", (w, int(h)), (0, 0, 0, 0)), 0
        for r in rows:
            put(im, r, (w - r.width) / 2, y)
            y += r.height + int(8 * u)
        return im
    b, t = cache(c, "burst", burst), cache(c, "words", words)
    x, y = off_face(c, *xy(c, c.params["at"]), s / 2)
    k, a = enter(c, 0, 0.35), ease((c.dur - c.lt) / 0.2)
    place(frame, b, x, y, k, c.lt * 14, a)
    place(frame, t, x, y, k * (1 + 0.03 * math.sin(c.lt * 6)), -8, a)
    return frame


@effect("place_tag", "overlay", "A pin drops and the place name slides out of it", "Travel, shop visits, events", dur=3.2, zone="upper", sound="pop_low", place="", sub="")
def place_tag(frame, c):
    if not str(c.params["place"]).strip():
        raise ZfxError("place_tag needs place=...")
    u = unit(c)
    pin = cache(c, "pin", lambda: art("pin", int(112 * u)))
    a = cache(c, "a", lambda: text(c, c.params["place"], 54 * u, col(c, "text"), c.W * 0.62))
    b = cache(c, "b", lambda: text(c, c.params["sub"], 30 * u, col(c, "highlight"), c.W * 0.62) if c.params["sub"] else None)
    h = a.height + (b.height + 8 * u if b else 0)
    w = max(a.width, b.width if b else 0) + 60 * u
    x, y, out = c.W * 0.06, c.H * 0.13, ease((c.dur - c.lt) / 0.25)
    if c.span and c.span[0] < y + h:
        y = max(c.H * 0.04, c.span[0] - h - 50 * u)
    q = ease((c.lt - 0.35) / 0.4)
    cy = y + h / 2
    if q > 0:
        im, pad = cache(c, "panel", lambda: panel(w + 50 * u, h + 40 * u, A(col(c, "dark"), 220), int(24 * u)))
        im = im.copy()
        put(im, a, pad + 80 * u, pad + 20 * u)
        if b:
            put(im, b, pad + 80 * u, pad + 28 * u + a.height)
        show = im.crop((0, 0, max(1, int(im.width * q)), im.height))
        T.paste(frame, show, x + 40 * u - pad, cy - im.height / 2, out)
    fall = clamp(c.lt / 0.3)
    bounce = math.sin(clamp((c.lt - 0.3) / 0.25) * math.pi) * 12 * u
    place(frame, pin, x + 46 * u, cy - (1 - fall * fall) * c.H * 0.2 - bounce, 1, 0, min(1, fall * 2) * out)
    return frame


@effect("chapter_card", "scene", "Short full-screen card with a chapter number and title", "New section in a longer video", dur=1.6, area="full", sound="whoosh",
        number="1", title="Chapter title", color="#7c5cff")
def chapter_card(frame, c):
    u, main = unit(c), rgb(c.params["color"])
    a, b = ease(c.lt / 0.35), ease((c.dur - c.lt) / 0.35)
    n = cache(c, "n", lambda: text(c, c.params["number"], 330 * u, ink(main)))
    t = cache(c, "t", lambda: text(c, c.params["title"], 84 * u, ink(main), c.W * 0.8))
    top, bottom = int(c.H * (1 - a)), int(c.H * b)
    if bottom > top:
        frame[top:bottom] = main
    q = ease((c.lt - 0.2) / 0.35) * ease((c.dur - c.lt - 0.15) / 0.2)
    T.paste(frame, n, (c.W - n.width) / 2, c.H * 0.46 - n.height - (1 - q) * 40 * u, q)
    T.paste(frame, t, (c.W - t.width) / 2, c.H * 0.5 + (1 - q) * 40 * u, q)
    return frame


@effect("end_card", "scene", "Closing card: logo, name, handle and one button, from the brand kit", "Last 3 to 4 seconds", dur=3.5, area="full", sound="sparkle",
        name="", handle="", cta="", logo="", color="#7c5cff")
def end_card(frame, c):
    u, brand = unit(c), c.theme.get("brand", {})
    get = lambda k: str(c.params[k] or brand.get(k) or "")
    main, a = rgb(c.params["color"]), ease(c.lt / 0.45)
    soft = blur(frame, 26 * u).astype(np.float32) * 0.35 + np.array(col(c, "dark"), np.float32) * 0.65
    frame = blend(frame, np.clip(soft, 0, 255).astype(np.uint8), float(a))
    size = int(250 * u)
    rows = []
    if get("logo"):
        def load():
            im = open_picture(get("logo"), "RGBA")
            k = min(size * 1.5 / im.width, size / im.height)
            return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
        rows.append(cache(c, "logo", load))
    if get("name"):
        rows.append(cache(c, "name", lambda: text(c, get("name"), 92 * u, col(c, "text"), c.W * 0.84)))
    if get("handle"):
        rows.append(cache(c, "handle", lambda: text(c, get("handle"), 50 * u, col(c, "highlight"), c.W * 0.84)))
    if get("cta"):
        def button():
            t = text(c, get("cta"), 52 * u, ink(main), c.W * 0.7)
            im, pad = panel(t.width + 96 * u, t.height + 52 * u, A(main), int((t.height + 52 * u) / 2))
            put(im, t, pad + 48 * u, pad + 26 * u)
            return im
        rows.append(cache(c, "cta", button))
    if not rows:
        raise ZfxError("end_card needs name, handle, cta or logo (or a brand file with them)")
    gap = 40 * u
    y = c.H * 0.46 - (sum(r.height for r in rows) + gap * (len(rows) - 1)) / 2
    for i, r in enumerate(rows):
        k = ease((c.lt - 0.25 - i * 0.16) / 0.4)
        beat = 1 + 0.03 * max(0, math.sin((c.lt - 1.2) * 5)) if get("cta") and i == len(rows) - 1 and c.lt > 1.2 else 1
        place(frame, r, c.W / 2, y + r.height / 2 + (1 - k) * 36 * u, beat, 0, k)
        y += r.height + gap
    return frame
