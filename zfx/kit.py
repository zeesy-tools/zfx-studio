"""Drawing kit for the designed ("scene") effects: sprites, glass panels, entrances, behind-the-person placement."""
import math
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from . import text as T
from .core import ZfxError
from .effects import blur, ease, envelope, out_back

INK, PAPER, MUTE = (17, 18, 24), (246, 244, 238), (140, 143, 155)
GOLD, CORAL, MINT, SKY = (255, 196, 46), (255, 82, 96), (52, 211, 140), (88, 166, 255)


def A(c, a=255):
    return tuple(c[:3]) + (int(a),)


def items(c, key="items", n=8):
    out = [s.strip() for s in str(c.params[key]).split("|") if s.strip()]
    return out[:n]


def cache(c, key, build):
    if key not in c.state:
        c.state[key] = build()
    return c.state[key]


def text(c, s, size, fill=PAPER, max_w=None, stroke=0):
    """Wrapped, shaped text (English, Roman Urdu, Urdu) as a tight RGBA image."""
    words = str(s).split() or [" "]
    lay, w, h = T.layout(words, int(size), int(max_w or c.W * 0.86), [A(fill)] * len(words), stroke, c.lang)
    im = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
    for wim, x, y in lay:
        im.alpha_composite(wim, (max(0, x), max(0, y)))
    return im


def panel(w, h, fill=A(INK, 232), radius=28, border=None, shadow=True):
    """Rounded card with a soft shadow. The card sits at (pad, pad) inside the returned image."""
    w, h, pad = int(w), int(h), 24
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    if shadow:
        ImageDraw.Draw(im).rounded_rectangle((pad, pad + 8, pad + w, pad + h + 8), radius, fill=(0, 0, 0, 120))
        im = im.filter(ImageFilter.GaussianBlur(10))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad, pad, pad + w, pad + h), radius, fill=fill, outline=border, width=2 if border else 0)
    return im, pad


def put(card, im, x, y):
    card.alpha_composite(im, (int(max(0, x)), int(max(0, y))))


def place(frame, im, cx, cy, scale=1.0, angle=0.0, alpha=1.0, mask=None):
    """Draw a sprite centred on (cx, cy). With a person mask the sprite goes behind the person."""
    if scale <= 0.02 or alpha <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if abs(angle) > 0.05:
        im = im.rotate(angle, Image.BICUBIC, expand=True)
    T.paste(frame, im, cx - im.width / 2, cy - im.height / 2, alpha, mask)


def glass(frame, box, radius=30, tint=(255, 255, 255), amount=0.14, alpha=1.0):
    """Frosted panel: blurs what is behind it, adds a tint and a thin light edge."""
    H, W = frame.shape[:2]
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 8 or y1 - y0 < 8 or alpha <= 0:
        return
    roi = frame[y0:y1, x0:x1]
    soft = blur(roi.copy(), min(W, H) * 0.022).astype(np.float32)
    soft = soft * (1 - amount) + np.array(tint, np.float32) * amount
    m = Image.new("L", (x1 - x0, y1 - y0), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, 0, x1 - x0 - 1, y1 - y0 - 1), radius, fill=255)
    a = np.asarray(m, np.float32)[..., None] / 255 * alpha
    out = roi + (soft - roi) * a
    edge = Image.new("L", m.size, 0)
    ImageDraw.Draw(edge).rounded_rectangle((0, 0, x1 - x0 - 1, y1 - y0 - 1), radius, outline=130, width=2)
    e = np.asarray(edge, np.float32)[..., None] / 255 * alpha
    frame[y0:y1, x0:x1] = (out + (255 - out) * e).astype(np.uint8)


def enter(c, delay=0.0, length=0.4):
    """0..1 entrance progress, with overshoot, for an element appearing `delay` seconds in."""
    return max(0.0, out_back((c.lt - delay) / length)) if c.lt > delay else 0.0


def fade(c, delay=0.0, length=0.25):
    return ease((c.lt - delay) / length) * envelope(c, 0.2)


def spots(c):
    """(head top, chin) in pixels, steady for the whole effect, with sensible defaults when no face is found."""
    if c.anchor:
        x, y, w, h = c.anchor
        return max(0.0, y - h * 0.35), min(c.H * 1.0, y + h * 1.12)
    return c.H * 0.24, c.H * 0.6


def clear_top(c, h, y):
    """Top edge for a panel of height h wanted at y: as asked when it clears the head, else below the chin."""
    top, chin = spots(c)
    if not c.anchor or y + h <= top + c.anchor[3] * 0.12:
        return y
    return max(0, min(c.H * 0.96 - h, chin + c.H * 0.04))


def free_side(W, anchor):
    """(x0, x1) of the wider empty strip beside the face."""
    x, _, w, _ = anchor
    left, right = x - w * 0.16, W - (x + w * 1.16)
    return (0, int(left)) if left > right else (int(W - right), W)


def upper_y(c, h, lift=0.4):
    """Centre line for an element above or partly behind the head."""
    top, _ = spots(c)
    return max(h / 2 + c.H * 0.035, top - h * (lift - 0.5) - h * 0.5 + h * 0.2)


def lower_y(c, h):
    _, chin = spots(c)
    return min(c.H - h / 2 - c.H * 0.06, max(chin + h / 2 + c.H * 0.05, c.H * 0.74))


def thumb_card(im, w, h, radius=18, border=(255, 255, 255)):
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.BILINEAR)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    im = im.crop((x, y, x + w, y + h)).convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    im.putalpha(m)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), radius, outline=A(border, 235), width=max(2, w // 60))
    return im


def pictures(c, n):
    """The user's own pictures from a folder, else still frames taken from this video."""
    def load():
        folder = c.params.get("images")
        if folder:
            paths = sorted(p for p in Path(folder).glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
            if not paths:
                raise ZfxError(f"No pictures (png, jpg, webp) in folder {folder!r}")
            ims = [Image.open(p).convert("RGB") for p in paths]
        else:
            ims = c.thumbs()
        return [ims[i % len(ims)] for i in range(n)]
    return cache(c, "pics", load)


def flame(size, t):
    """A small flickering flame drawn from scratch."""
    s = int(size)
    im = Image.new("RGBA", (s, int(s * 1.3)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k, col in enumerate(((255, 92, 40), (255, 160, 30), (255, 226, 90))):
        r = s * (0.48 - 0.12 * k)
        cx, base = s / 2, s * 1.25
        tip = (cx + math.sin(t * 13 + k * 2) * s * 0.07, base - r * 2.5 - math.sin(t * 17 + k) * s * 0.05)
        d.polygon([(cx - r * 0.93, base - r * 1.1), tip, (cx + r * 0.93, base - r * 1.1)], fill=A(col))
        d.ellipse((cx - r, base - r * 2, cx + r, base), fill=A(col))
    return im


def paste_scaled(frame, src, box, radius=0):
    """Put a picture of `src` (an RGB array) into box, centre cropped, optionally rounded."""
    x0, y0, x1, y1 = [int(v) for v in box]
    w, h = x1 - x0, y1 - y0
    if w < 4 or h < 4:
        return
    H, W = src.shape[:2]
    s = max(w / W, h / H)
    big = cv2.resize(src, (max(w, int(W * s) + 1), max(h, int(H * s) + 1)), interpolation=cv2.INTER_AREA)
    ox, oy = (big.shape[1] - w) // 2, (big.shape[0] - h) // 2
    crop = big[oy:oy + h, ox:ox + w]
    im = Image.fromarray(crop).convert("RGBA")
    if radius:
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
        im.putalpha(m)
    T.paste(frame, im, x0, y0)
