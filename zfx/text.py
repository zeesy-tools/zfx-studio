"""Text rendering with per-word script detection: English / Roman Urdu (LTR) and Urdu / Arabic (RTL).
Urdu is shaped with HarfBuzz and drawn with FreeType, both from pip, so nothing else has to be installed.
Hindi (Devanagari) is refused on purpose."""
import re
from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .core import FONTS, ZfxError

ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
DEVANAGARI = re.compile(r"[\u0900-\u097F\uA8E0-\uA8FF]")
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")
LTR_RUN = re.compile(r"([A-Za-z]+|[0-9]+(?:[.,:/][0-9]+)*%?|[\u06F0-\u06F9\u0660-\u0669]+(?:[.,:/\u066B\u066C][\u06F0-\u06F9\u0660-\u0669]+)*)")
FILES = {"nastaliq": "NotoNastaliqUrdu-Bold.ttf", "naskh": "NotoNaskhArabic-Bold.ttf"}
# name: (file, size factor so that fonts look equally large, weight for variable fonts)
LATIN = {"anton": ("Anton-Regular.ttf", 1.0, None), "slab": ("RobotoSlab-Variable.ttf", 0.84, 800),
         "fun": ("LuckiestGuy-Regular.ttf", 0.9, None), "marker": ("PermanentMarker-Regular.ttf", 0.9, None),
         "typewriter": ("SpecialElite-Regular.ttf", 0.92, None), "wide": ("Syncopate-Bold.ttf", 0.66, None),
         "script": ("Yellowtail-Regular.ttf", 1.12, None)}
_latin = {"font": "anton"}


def use_font(name="anton"):
    """Choose the Latin font for everything drawn from now on: a name from LATIN or a path to a .ttf/.otf file."""
    name = str(name or "anton")
    if name not in LATIN and not Path(name).expanduser().is_file():
        raise ZfxError(f"Unknown font {name!r}. Use one of {', '.join(LATIN)} or a path to a .ttf/.otf file")
    if name != _latin["font"]:
        _latin["font"] = name
        word_image.cache_clear()


def check_text(s):
    if DEVANAGARI.search(s):
        raise ZfxError("Devanagari (Hindi) text is not allowed. Write it in Roman Urdu or Urdu script.")
    return s


def is_rtl(s):
    return bool(ARABIC.search(s))


def _latin_file(name):
    return FONTS / LATIN[name][0] if name in LATIN else Path(name).expanduser()


@lru_cache(maxsize=32)
def _ft(path):
    import freetype
    return freetype.Face(str(path))


@lru_cache(maxsize=512)
def _covers(name, word):
    face = _ft(_latin_file(name))
    return all(ch.isspace() or face.get_char_index(ch) for ch in word)


@lru_cache(maxsize=64)
def font(name, size):
    _, k, weight = LATIN.get(name, (None, 1.0, None))
    f = ImageFont.truetype(str(_latin_file(name)), max(8, int(size * k)))
    if weight:
        f.set_variation_by_axes([weight])
    return f


@lru_cache(maxsize=4)
def _hb(kind):
    import uharfbuzz as hb
    return hb.Font(hb.Face((FONTS / FILES[kind]).read_bytes()))


def _shape(run, size, kind, lang, rtl):
    """One direction run as (coverage array, x origin, baseline row, advance)."""
    import freetype
    import uharfbuzz as hb
    f, face = _hb(kind), _ft(FONTS / FILES[kind])
    face.set_pixel_sizes(0, int(size))
    k = size / f.face.upem
    buf = hb.Buffer()
    buf.add_str(run)
    buf.guess_segment_properties()
    buf.direction = "rtl" if rtl else "ltr"
    buf.script = "Arab"
    buf.language = lang
    hb.shape(f, buf)
    bits, pen = [], [0.0, 0.0]
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        face.load_glyph(info.codepoint, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING)
        g = face.glyph
        bm = g.bitmap
        if bm.width and bm.rows:
            a = np.array(bm.buffer, np.uint8).reshape(bm.rows, bm.pitch)[:, :bm.width]
            bits.append((a, int(round((pen[0] + pos.x_offset) * k)) + g.bitmap_left, -int(round((pen[1] + pos.y_offset) * k)) - g.bitmap_top))
        pen[0] += pos.x_advance
        pen[1] += pos.y_advance
    adv = pen[0] * k
    if not bits:
        return np.zeros((1, 1), np.uint8), 0, 0, adv
    x0, y0 = min(b[1] for b in bits), min(b[2] for b in bits)
    x1, y1 = max(b[1] + b[0].shape[1] for b in bits), max(b[2] + b[0].shape[0] for b in bits)
    out = np.zeros((y1 - y0, x1 - x0), np.uint8)
    for a, x, y in bits:
        d = out[y - y0:y - y0 + a.shape[0], x - x0:x - x0 + a.shape[1]]
        np.maximum(d, a, out=d)
    return out, x0, -y0, adv


def _latin_run(run, size):
    f = font("anton", size)
    l, t, r, b = f.getbbox(run, anchor="ls")
    im = Image.new("L", (max(1, int(r - l) + 2), max(1, int(b - t) + 2)), 0)
    ImageDraw.Draw(im).text((1 - l, 1 - t), run, font=f, anchor="ls", fill=255)
    return np.asarray(im), int(l) - 1, int(1 - t), float(f.getlength(run))


def _rtl_word(word, size, fill, stroke, stroke_fill, lang):
    kind = "naskh" if lang == "ar" else "nastaliq"
    runs = []
    for part in LTR_RUN.split(word):
        if part:
            ascii_run = bool(re.match(r"[A-Za-z0-9]", part))
            runs.append(_latin_run(part, size * 0.62) if ascii_run else _shape(part, size, kind, lang, not LTR_RUN.fullmatch(part)))
    runs.reverse()  # numbers and Latin keep their own order, the word as a whole reads right to left
    pen, placed = 0.0, []
    for a, x, base, adv in runs:
        placed.append((a, int(round(pen + x)), -base))
        pen += adv
    pad = stroke + 2
    x0, y0 = min(p[1] for p in placed), min(p[2] for p in placed)
    x1, y1 = max(p[1] + p[0].shape[1] for p in placed), max(p[2] + p[0].shape[0] for p in placed)
    cov = np.zeros((y1 - y0 + 2 * pad, x1 - x0 + 2 * pad), np.uint8)
    for a, x, y in placed:
        d = cov[y - y0 + pad:y - y0 + pad + a.shape[0], x - x0 + pad:x - x0 + pad + a.shape[1]]
        np.maximum(d, a, out=d)
    al = cov.astype(np.float32) / 255 * (fill[3] / 255 if len(fill) > 3 else 1.0)
    rgb = np.full((*cov.shape, 3), fill[:3], np.float32)
    if stroke:
        ring = cv2.dilate(cov, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * stroke + 1, 2 * stroke + 1))).astype(np.float32) / 255
        rgb = rgb * al[..., None] + np.array(stroke_fill[:3], np.float32) * (1 - al[..., None])
        al = np.maximum(al, ring)
    im = Image.fromarray(np.dstack([rgb, al * 255]).round().astype(np.uint8), "RGBA")
    return im, pad - y0


@lru_cache(maxsize=768)
def word_image(word, size, fill, stroke=0, stroke_fill=(0, 0, 0, 255), lang="ur", face=None):
    """One word as an RGBA image plus its baseline offset. face: a Latin font other than the chosen one."""
    check_text(word)
    word = EMOJI.sub("", word)  # no colour emoji font is bundled; use the sticker effect
    if not word:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0)), 1
    size = max(8, int(size))
    if is_rtl(word):
        return _rtl_word(word, size, tuple(fill), int(stroke), stroke_fill, lang)
    name = face or _latin["font"]
    f = font(name if _covers(name, word) else "anton", size)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), word, font=f, anchor="ls", stroke_width=stroke)
    im = Image.new("RGBA", (max(1, int(r - l) + 4), max(1, int(b - t) + 4)), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((2 - l, 2 - t), word, font=f, anchor="ls", fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return im, int(2 - t)


def _visual_order(flags):
    """Left-to-right drawing order of a right-to-left line; neighbouring Latin words keep their own order."""
    out, i = [], len(flags) - 1
    while i >= 0:
        if flags[i]:
            out.append(i)
            i -= 1
        else:
            j = i
            while j >= 0 and not flags[j]:
                j -= 1
            out += range(j + 1, i + 1)
            i = j
    return out


def body_font():
    """Handwriting is hard to read when small: running text then uses a plain font."""
    return "slab" if _latin["font"] == "script" else None


def layout(words, size, max_w, colors, stroke, lang="ur", face=None):
    """Wrap words into lines no wider than max_w. Returns [(image, x, baseline_y)], width, height.
    A line containing Urdu/Arabic is laid out right to left."""
    size = int(size)
    for _ in range(8):  # shrink until the widest single word fits
        ims = [word_image(w, size, c, stroke, lang=lang, face=face) for w, c in zip(words, colors)]
        if max((i.width for i, _ in ims), default=0) <= max_w:
            break
        size = int(size * 0.85)
    rtl = any(is_rtl(w) for w in words)
    gap = int(size * (0.34 if rtl else 0.24))
    lines, cur, cw = [], [], 0
    for im, base in ims:
        if cur and cw + gap + im.width > max_w:
            lines.append((cur, cw))
            cur, cw = [], 0
        cur.append((im, base))
        cw += (gap if len(cur) > 1 else 0) + im.width
    if cur:
        lines.append((cur, cw))
    width = max((w for _, w in lines), default=0)
    out, y = [None] * len(ims), 0
    k = 0
    for line, lw in lines:
        asc = max(b for _, b in line)
        desc = max(i.height - b for i, b in line)
        x = (width - lw) // 2
        order = _visual_order([is_rtl(w) for w in words[k:k + len(line)]]) if rtl else range(len(line))
        for j in order:
            im, base = line[j]
            out[k + j] = (im, x, y + asc - base)
            x += im.width + gap
        k += len(line)
        y += asc + desc + int(size * 0.14)
    return out, width, y


def paste(frame, im, x, y, alpha=1.0, mask=None):
    """Alpha-composite an RGBA PIL image (or array) onto an RGB array in place. mask (person) keeps text behind."""
    src = np.asarray(im)
    H, W = frame.shape[:2]
    h, w = src.shape[:2]
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0 or alpha <= 0:
        return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]
    a = s[..., 3:4].astype(np.float32) * (min(alpha, 1.0) / 255.0)
    if mask is not None:
        a = a * (1 - mask[y0:y1, x0:x1])
    d = frame[y0:y1, x0:x1]
    frame[y0:y1, x0:x1] = (d + (s[..., :3].astype(np.float32) - d) * a).astype(np.uint8)
