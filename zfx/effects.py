"""All native effects. One interface: fn(frame, ctx) -> frame, registered with documented parameters.
ctx: t (clip time), lt (time inside effect), p (0..1 progress), dur, k (intensity 0.5/1/1.4), params, W, H,
face (x,y,w,h in output pixels or None, live), anchor (median face while the effect runs: use it for fixed positions),
mask() (person 0..1 or None), env (loudness), rng (seeded), held (frame before start)."""
import math
from functools import lru_cache
import numpy as np
import cv2
from PIL import Image, ImageDraw
from . import text as T
from .core import ZfxError
from . import looks

REGISTRY = {}
# draw order, bottom to top
ORDER = ["color", "background", "subject", "camera", "transition", "broll", "scene", "overlay", "callout", "audio", "text"]


def effect(fx, cat, doc, when, /, dur=2.0, zone=None, needs=(), area=None, sound=None, **params):
    """zone: two effects with the same zone never overlap. area: screen part captions must avoid (lower, upper, full). sound: its own sound effect."""
    def deco(fn):
        REGISTRY[fx] = {"name": fx, "cat": cat, "doc": doc, "when": when, "dur": dur, "zone": zone, "area": area or (zone if zone in ("lower", "upper") else None), "sound": sound,
                          "needs": needs, "params": params, "fn": fn}
        return fn
    return deco


# ---------------- helpers ----------------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def out_back(x):
    x = clamp(x) - 1
    return 1 + 2.7 * x ** 3 + 1.7 * x ** 2


def envelope(c, ramp=0.25):
    """Fade in and out at the ends of the effect window."""
    return ease(min(c.lt, c.dur - c.lt) / ramp) if c.dur > 0 else 1.0


def rgb(s):
    s = str(s).lstrip("#")
    if len(s) != 6:
        raise ZfxError(f"Colour must look like #RRGGBB, got {s!r}")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def blend(a, b, m):
    if isinstance(m, (int, float)):
        return cv2.addWeighted(a, 1 - m, b, m, 0)
    return (a + (b.astype(np.float32) - a) * m).astype(np.uint8)


def blur(frame, sigma):
    if sigma <= 0.5:
        return frame
    f = max(1, int(sigma / 3))
    h, w = frame.shape[:2]
    small = cv2.resize(frame, (max(2, w // f), max(2, h // f)), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), sigma / f)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)


CAMERA = []  # matrices of the camera moves in the current effect, read by the engine so face and tracked points stay aligned


def zoom_at(frame, z, cx, cy, dx=0.0, dy=0.0, angle=0.0):
    h, w = frame.shape[:2]
    M = cv2.getRotationMatrix2D((float(cx), float(cy)), angle, max(1.0, z))
    M[0, 2] += dx
    M[1, 2] += dy
    CAMERA.append(M)
    return cv2.warpAffine(frame, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def focus(c):
    if c.face:
        x, y, w, h = c.face
        return x + w / 2, y + h / 2
    return c.W / 2, c.H * 0.42


def steady_focus(c):
    if c.anchor:
        x, y, w, h = c.anchor
        return x + w / 2, y + h / 2
    return c.W / 2, c.H * 0.42


def skin_mask(frame):
    """Rough skin-tone mask, used to hold back colour changes on faces and hands."""
    h, w = frame.shape[:2]
    small = cv2.resize(frame, (w // 8, h // 8), interpolation=cv2.INTER_AREA)
    y = cv2.cvtColor(small, cv2.COLOR_RGB2YCrCb)
    m = cv2.inRange(y, (40, 135, 80), (250, 178, 130)).astype(np.float32) / 255
    m = cv2.GaussianBlur(m, (0, 0), 1.5)
    return cv2.resize(m, (w, h))[..., None]


@lru_cache(maxsize=8)
def radial(w, h, cx=0.5, cy=0.5, inner=0.35, outer=1.0):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((x - w * cx) / (w / 2)) ** 2 + ((y - h * cy) / (h / 2)) ** 2) / math.sqrt(2)
    return np.clip((r - inner) / max(outer - inner, 1e-3), 0, 1)[..., None]


def shape_layer(c, draw):
    im = Image.new("RGBA", (c.W, c.H), (0, 0, 0, 0))
    draw(ImageDraw.Draw(im), im)
    return im


def label_image(c, s, size, fg=(255, 255, 255, 255), bg=(18, 18, 22, 225), pad=0.35, max_w=None, accent=None):
    words = str(s).split()
    lay, w, h = T.layout(words, size, max_w or int(c.W * 0.8), [fg] * len(words), 0, c.lang)
    p = int(size * pad)
    im = Image.new("RGBA", (w + 2 * p, h + 2 * p), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=int(size * 0.25), fill=bg)
    if accent:
        d.rectangle((0, int(size * 0.25), max(3, size // 10), im.height - int(size * 0.25)), fill=accent)
    for wim, x, y in lay:
        im.alpha_composite(wim, (p + x, p + y))
    return im


def unit_of(w, h):
    return min(w, h) / 1080.0


def unit(c):
    return unit_of(c.W, c.H)


def xy(c, v, what="at"):
    """'0.5,0.4' (fractions of the frame), 'face', or None."""
    if v in (None, "face"):
        return focus(c)
    try:
        a, b = (float(i) for i in str(v).split(",")[:2])
    except ValueError:
        raise ZfxError(f"{what} must be 'x,y' as fractions of the frame (e.g. 0.6,0.4) or 'face', got {v!r}")
    return a * c.W, b * c.H


def off_face(c, x, y, r):
    """Move a round graphic of radius r that would touch the face to the nearest free place inside the frame."""
    if not c.anchor:
        return x, y
    fx, fy, fw, fh = c.anchor
    x0, x1, y0, y1 = fx - fw * 0.1, fx + fw * 1.1, (c.span[0] if c.span else fy) - fh * 0.3, (c.span[1] if c.span else fy + fh) + fh * 0.05
    hits = lambda a, b: max(0, x0 - a, a - x1) ** 2 + max(0, y0 - b, b - y1) ** 2 < (r * 0.96) ** 2
    if not hits(x, y):
        return x, y
    lo, hi = r * 1.04, c.W - r * 1.04
    spots = [(min(hi, x1 + r), y), (max(lo, x0 - r), y), (min(hi, max(lo, x)), y1 + r), (min(hi, max(lo, x)), y0 - r)]
    free = [p for p in spots if not hits(*p) and r <= p[1] <= c.H * 0.84 - r]
    return min(free, key=lambda p: math.hypot(p[0] - x, p[1] - y)) if free else (x, y)


# ---------------- colour ----------------
@effect("auto_correct", "color", "Gentle white balance and exposure fix", "Dull or tinted phone footage", dur=0,
        strength=0.8)
def auto_correct(frame, c):
    if "gain" not in c.state:  # measured on stills from the whole clip, so it is identical in every chunk
        s = np.stack([np.asarray(im.resize((48, 48))) for im in c.thumbs()]).astype(np.float32)
        mean = s.reshape(-1, 3).mean(0) + 1
        wb = np.clip(mean.mean() / mean, 0.9, 1.1)
        lum = float((s @ [0.299, 0.587, 0.114]).mean()) / 255
        gamma = clamp(math.log(0.46) / math.log(clamp(lum, 0.05, 0.95)), 0.75, 1.2)
        x = np.arange(256, dtype=np.float32) / 255
        k = float(c.params["strength"])
        c.state["gain"] = np.stack([np.clip(((x ** (1 + (gamma - 1) * k)) * (1 + (g - 1) * k)) * 255, 0, 255) for g in wb], 1).astype(np.uint8)
    lut = c.state["gain"]
    return cv2.LUT(frame, lut.reshape(1, 256, 3))


LOOKS = {"warm": ((1.06, 1.01, 0.93), 1.05, 1.03), "cool": ((0.94, 1.0, 1.07), 0.98, 1.04),
         "cinema": ((1.02, 1.0, 0.98), 0.92, 1.14), "vivid": ((1.0, 1.0, 1.0), 1.25, 1.06),
         "soft": ((1.03, 1.01, 0.99), 0.95, 0.92), "bw": ((1.0, 1.0, 1.0), 0.0, 1.08)}


@effect("look", "color", "Colour grade with protected skin tones; 6 basic and 17 three-dimensional looks (zfx looks)",
        "Give the whole video one consistent mood", dur=0, style="warm", strength=0.8)
def look(frame, c):
    style = c.params["style"]
    if style in looks.LOOKS3D:
        k = clamp(float(c.params["strength"]) * min(c.k, 1.15)) * (envelope(c) if c.dur < c.clip - 0.1 else 1)
        return blend(frame, looks.apply(frame, style), float(k))
    if style not in LOOKS:
        raise ZfxError(f"look style must be one of {', '.join([*LOOKS, *looks.LOOKS3D])}")
    mul, sat, con = LOOKS[style]
    x = np.arange(256, dtype=np.float32)
    lut = np.dstack([np.clip((x * m - 128) * con + 128, 0, 255).astype(np.uint8) for m in mul])
    g = cv2.LUT(frame, lut)
    if sat != 1:
        gray = cv2.cvtColor(cv2.cvtColor(g, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
        g = cv2.addWeighted(g, sat, gray, 1 - sat, 0)
    k = clamp(float(c.params["strength"]) * c.k) * (envelope(c) if c.dur < c.clip - 0.1 else 1)
    if style == "bw":
        return blend(frame, g, k)
    w = (k * (1 - 0.6 * skin_mask(frame)[..., 0])).astype(np.float32)
    return cv2.blendLinear(frame, g, 1 - w, w)


@effect("lut", "color", "Applies your own .cube LUT file", "You already have a LUT for your camera or brand", dur=0, file="", strength=0.8)
def lut(frame, c):
    if not c.params["file"]:
        raise ZfxError("lut needs file=path/to/look.cube")
    k = clamp(float(c.params["strength"])) * (envelope(c) if c.dur < c.clip - 0.1 else 1)
    return blend(frame, looks.apply(frame, file=str(c.params["file"])), float(k))


@effect("vignette", "color", "Darkens the edges to pull the eye to the middle", "Interviews, product close-ups", dur=0,
        strength=0.45)
def vignette(frame, c):
    m = radial(c.W, c.H, 0.5, 0.45, 0.45, 1.0) * clamp(float(c.params["strength"]) * c.k)
    return (frame * (1 - m)).astype(np.uint8)


@effect("film_grain", "color", "Fine moving grain (seeded)", "Cinematic or travel footage that looks too digital", dur=0,
        amount=6.0)
def film_grain(frame, c):
    n = c.rng.standard_normal((c.H // 2, c.W // 2)).astype(np.float32) * float(c.params["amount"]) * c.k
    n = cv2.resize(n, (c.W, c.H))
    return np.clip(frame + n[..., None], 0, 255).astype(np.uint8)


# ---------------- background and subject ----------------
def _need_mask(c):
    m = c.mask()
    if m is None:
        c.warn("person segmentation unavailable; background effect skipped")
    return m


@effect("bg_blur", "background", "Blurs everything behind the person", "Messy room, talking head", dur=0, needs=("person",),
        amount=16.0)
def bg_blur(frame, c):
    m = _need_mask(c)
    if m is None:
        return frame
    b = blur(frame, float(c.params["amount"]) * unit(c) * c.k)
    return blend(b, frame, m)


@effect("bg_dim", "background", "Darkens and desaturates the background, person stays in colour", "Make a key sentence land",
        needs=("person",), dim=0.45)
def bg_dim(frame, c):
    m = _need_mask(c)
    if m is None:
        return frame
    gray = cv2.cvtColor(cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
    bg = (gray * (1 - float(c.params["dim"]) * c.k * 0.9)).astype(np.uint8)
    return blend(frame, blend(bg, frame, m), envelope(c))


@effect("bg_replace", "background", "Puts the person on a gradient or your own picture", "Bad background, brand colour intro",
        dur=0, needs=("person",), top="#151826", bottom="#3a2f6b", image="")
def bg_replace(frame, c):
    m = _need_mask(c)
    if m is None:
        return frame
    if "bg" not in c.state:
        path = c.params["image"]
        if path:
            try:
                im = Image.open(path).convert("RGB")
            except OSError:
                raise ZfxError(f"bg_replace: cannot open image {path!r}")
            s = max(c.W / im.width, c.H / im.height)
            im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1))
            bg = np.asarray(im)[:c.H, :c.W]
        else:
            g = np.linspace(0, 1, c.H)[:, None, None]
            bg = (np.array(rgb(c.params["top"])) * (1 - g) + np.array(rgb(c.params["bottom"])) * g) * np.ones((1, c.W, 1))
        c.state["bg"] = np.ascontiguousarray(bg).astype(np.uint8)
    return blend(c.state["bg"], frame, m)


@effect("spotlight", "subject", "Soft light on the subject, rest of the frame falls dark", "One important line",
        dark=0.6)
def spotlight(frame, c):
    if "c" not in c.state:
        x, y = steady_focus(c)
        c.state["c"] = (round(x / c.W, 2), round(min(y / c.H + 0.08, 0.8), 2))
    cx, cy = c.state["c"]
    m = radial(c.W, c.H, cx, cy, 0.18, 0.6) * clamp(float(c.params["dark"]) * c.k, 0, 0.85) * envelope(c)
    return (frame * (1 - m)).astype(np.uint8)


@effect("outline", "subject", "Coloured sticker outline around the person", "Hooks and energetic reels", needs=("person",),
        color="#ffffff", width=9)
def outline(frame, c):
    m = _need_mask(c)
    if m is None:
        return frame
    k = max(3, int(float(c.params["width"]) * unit(c)) | 1)
    hard = (m[..., 0] > 0.5).astype(np.uint8)
    ring = cv2.dilate(hard, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1))) - hard
    ring = cv2.GaussianBlur(ring.astype(np.float32), (3, 3), 0)[..., None] * envelope(c, 0.15)
    return blend(frame, np.full_like(frame, rgb(c.params["color"])), ring)


@effect("face_blur", "subject", "Blurs the tracked face", "Hide someone's identity", dur=0, needs=("face",), amount=30.0)
def face_blur(frame, c):
    if not c.face:
        c.warn("no face found; face_blur did nothing. Use pixelate with at=x,y instead")
        return frame
    x, y, w, h = c.face
    m = np.zeros(frame.shape[:2], np.float32)
    cv2.ellipse(m, (int(x + w / 2), int(y + h / 2)), (int(w * 0.75), int(h * 0.95)), 0, 0, 360, 1.0, -1)
    m = cv2.GaussianBlur(m, (0, 0), max(1, w * 0.05))[..., None]
    return blend(frame, blur(frame, float(c.params["amount"]) * unit(c)), m)


def _tracked(c, frame):
    """Centre and size of a callout: fixed, on the live face, or on a tracked object (path worked out by the engine)."""
    size = int(float(c.params.get("size", 0.18)) * min(c.W, c.H))
    if c.path is not None and c.params.get("at") not in (None, "face"):
        x, y = c.path(c.t)
    else:
        x, y = xy(c, c.params.get("at"))
    return x, y, size


def _beside(c, x):
    """(x, side to draw on, distance to the edge of the face). The side stays the same for the whole effect."""
    if c.params.get("at") in (None, "face") and c.anchor:
        fx, _, fw, _ = c.anchor
        return x, 1 if fx + fw / 2 < c.W / 2 else -1, fw * 0.62
    x0 = c.path(c.t - c.lt)[0] if c.path else x
    return x, 1 if x0 < c.W / 2 else -1, 0


@effect("pixelate", "subject", "Mosaic over a fixed or tracked area", "Number plates, phone numbers, screens",
        at="0.5,0.5", size=0.18, track=False)
def pixelate(frame, c):
    x, y, s = _tracked(c, frame)
    x0, y0, x1, y1 = int(max(0, x - s / 2)), int(max(0, y - s / 2)), int(min(c.W, x + s / 2)), int(min(c.H, y + s / 2))
    if x1 - x0 > 8 and y1 - y0 > 8:
        roi = frame[y0:y1, x0:x1]
        small = cv2.resize(roi, (9, 9), interpolation=cv2.INTER_AREA)
        frame[y0:y1, x0:x1] = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
    return frame


# ---------------- camera ----------------
@effect("punch_in", "camera", "Quick zoom toward the face and back", "Emphasise a word", dur=1.6, zoom=1.18)
def punch_in(frame, c):
    z = 1 + (float(c.params["zoom"]) - 1) * c.k * ease(c.lt / 0.18) * ease((c.dur - c.lt) / 0.3)
    return zoom_at(frame, z, *focus(c))


@effect("slow_push", "camera", "Slow steady zoom in", "Interviews, emotional or premium moments", dur=6.0, zoom=1.12)
def slow_push(frame, c):
    z = 1 + (float(c.params["zoom"]) - 1) * c.k * c.p
    return zoom_at(frame, z, *focus(c))


@effect("drift", "camera", "Ken Burns pan with slight zoom", "Product stills, landscapes, travel", dur=5.0, zoom=1.14,
        direction="right")
def drift(frame, c):
    z = 1 + (float(c.params["zoom"]) - 1) * c.k
    sign = {"right": -1, "left": 1}.get(c.params["direction"])
    if sign is None:
        raise ZfxError("drift direction must be left or right")
    slack = (z - 1) * c.W / 2
    return zoom_at(frame, z, c.W / 2, c.H / 2, dx=sign * slack * (2 * ease(c.p) - 1))


@effect("shake", "camera", "Short handheld impact shake (seeded)", "Hits, drops, surprises", dur=0.5, power=14.0)
def shake(frame, c):
    a = float(c.params["power"]) * unit(c) * c.k * (1 - c.p)
    ph = c.rng.uniform(0, math.tau)
    return zoom_at(frame, 1 + 2.4 * a / min(c.W, c.H), c.W / 2, c.H / 2, a * math.sin(c.lt * 61 + ph), a * math.cos(c.lt * 47 + ph))


# ---------------- transitions (at a cut or a beat) ----------------
@effect("flash", "transition", "White flash", "Photo moments, jump cuts", dur=0.35, color="#ffffff")
def flash(frame, c):
    return blend(frame, np.full_like(frame, rgb(c.params["color"])), (1 - c.p) ** 2 * min(0.92, 0.8 * c.k))


@effect("dip", "transition", "Dip to black and back", "Change of topic or location", dur=0.7)
def dip(frame, c):
    return (frame * (1 - (1 - abs(2 * c.p - 1)) ** 0.8)).astype(np.uint8)


@effect("whip", "transition", "Fast horizontal whip blur", "Energetic cuts", dur=0.36)
def whip(frame, c):
    s = math.sin(math.pi * c.p)
    n = int(140 * unit(c) * c.k * s) | 1
    f = cv2.blur(frame, (n, 1)) if n > 2 else frame
    return np.roll(f, int(c.W * 0.16 * s * (1 if c.p < 0.5 else -1)), axis=1)


@effect("zoom_blur", "transition", "Radial zoom smear", "Punchy jump between ideas", dur=0.4)
def zoom_blur(frame, c):
    s = math.sin(math.pi * c.p) * 0.22 * c.k
    acc = frame.astype(np.uint16)
    for i in range(1, 6):
        acc += zoom_at(frame, 1 + s * i / 5, c.W / 2, c.H / 2)
    return (acc // 6).astype(np.uint8)


@effect("glitch", "transition", "RGB split with shifted slices (seeded)", "Tech topics, hard reveals", dur=0.4)
def glitch(frame, c):
    s = math.sin(math.pi * c.p) * c.k
    d = int(24 * unit(c) * s)
    out = frame.copy()
    out[..., 0] = np.roll(frame[..., 0], d, 1)
    out[..., 2] = np.roll(frame[..., 2], -d, 1)
    for _ in range(int(9 * s)):
        y = int(c.rng.integers(0, c.H - 20))
        hh = int(c.rng.integers(6, max(7, c.H // 22)))
        out[y:y + hh] = np.roll(out[y:y + hh], int(c.rng.integers(-c.W // 9, c.W // 9)), 1)
    return out


@effect("wipe", "transition", "Previous frame wipes away to the next shot", "Before/after, next step", dur=0.5,
        needs=("held",), direction="left")
def wipe(frame, c):
    if c.held is None:
        return frame
    e = ease(c.p)
    x = int(c.W * e)
    if c.params["direction"] == "left":
        out = frame.copy()
        out[:, :c.W - x] = c.held[:, :c.W - x]
    else:
        out = frame.copy()
        out[:, x:] = c.held[:, x:]
    return out


@effect("iris", "transition", "Next shot opens from a circle over the previous frame", "Reveals", dur=0.55, needs=("held",))
def iris(frame, c):
    if c.held is None:
        return frame
    m = np.zeros((c.H, c.W), np.uint8)
    cx, cy = focus(c)
    cv2.circle(m, (int(cx), int(cy)), int(math.hypot(c.W, c.H) * ease(c.p)), 255, -1, cv2.LINE_AA)
    return np.where(m[..., None] > 127, frame, c.held)


@effect("light_sweep", "transition", "Warm light band crosses the frame", "Travel, lifestyle, premium cuts", dur=0.8,
        color="#ffb45a")
def light_sweep(frame, c):
    x = np.arange(c.W, dtype=np.float32) / c.W
    band = np.exp(-((x - (c.p * 1.8 - 0.4)) / 0.18) ** 2)
    a = band[None, :, None] * math.sin(math.pi * c.p) * min(1.0, 0.5 * c.k)
    col = np.array(rgb(c.params["color"]), np.float32)
    return (255 - (255 - frame.astype(np.float32)) * (1 - col / 255 * a)).astype(np.uint8)  # screen blend


# ---------------- overlays ----------------
@effect("progress_bar", "overlay", "Thin bar that fills over the whole video", "Keep viewers to the end", dur=0,
        color="#ffd400", position="top")
def progress_bar(frame, c):
    h = max(3, int(10 * unit(c)))
    y = 0 if c.params["position"] == "top" else c.H - h
    frame[y:y + h, :int(c.W * clamp(c.t / c.clip))] = rgb(c.params["color"])
    return frame


@effect("letterbox", "overlay", "Cinema bars slide in", "Story or travel moments (16:9 and 1:1)", dur=4.0, size=0.09)
def letterbox(frame, c):
    h = int(c.H * float(c.params["size"]) * envelope(c, 0.5))
    if h:
        frame[:h] = 0
        frame[-h:] = 0
    return frame


@effect("watermark", "overlay", "Your logo or handle in a corner", "Brand every video", dur=0, zone="corner",
        text="@yourname", image="", opacity=0.85, corner="tr")
def watermark(frame, c):
    if "im" not in c.state:
        if c.params["image"]:
            try:
                im = Image.open(c.params["image"]).convert("RGBA")
            except OSError:
                raise ZfxError(f"watermark: cannot open image {c.params['image']!r}")
            w = int(c.W * 0.16)
            im = im.resize((w, max(1, int(im.height * w / im.width))))
        else:
            im = label_image(c, c.params["text"], int(38 * unit(c)), bg=(0, 0, 0, 110))
        c.state["im"] = im
    im, m, cn = c.state["im"], int(36 * unit(c)), c.params["corner"]
    x = m if cn[1] == "l" else c.W - im.width - m
    y = m if cn[0] == "t" else c.H - im.height - m
    T.paste(frame, im, x, y, float(c.params["opacity"]))
    return frame


@effect("lower_third", "overlay", "Name and role strip that slides in", "Introduce the speaker", dur=3.5, zone="lower",
        name="Your Name", role="", color="#ffd400")
def lower_third(frame, c):
    if "im" not in c.state:
        u = unit(c)
        a = label_image(c, c.params["name"], int(64 * u), accent=rgb(c.params["color"]) + (255,))
        b = label_image(c, c.params["role"], int(38 * u), fg=(20, 20, 20, 255), bg=rgb(c.params["color"]) + (255,)) if c.params["role"] else None
        c.state["im"] = (a, b)
    a, b = c.state["im"]
    e = ease(c.lt / 0.35) * ease((c.dur - c.lt) / 0.3)
    x = int(-a.width + (a.width + c.W * 0.05) * e)
    y = int(c.H * (0.60 if c.H > c.W else 0.70))
    f = c.anchor
    if f and f[1] < y + a.height and f[1] + f[3] > y:
        y = int(min(c.H * 0.82, f[1] + f[3] * 1.25))
    T.paste(frame, a, x, y, e)
    if b is not None:
        T.paste(frame, b, x, y + a.height + int(6 * unit(c)), e)
    return frame


def _clear_y(c, h, prefer="top"):
    """A y position for a block of height h that does not cover the face."""
    top, bottom = int(c.H * 0.08), int(c.H * 0.72 - h / 2)
    if "y" in c.state:
        return c.state["y"]
    order = [top, bottom] if prefer == "top" else [bottom, top]
    y = order[0]
    if c.span:  # highest and lowest face position while this effect is on screen
        fy0, fy1 = c.span
        gap = [max(fy0 - (p + h), p - fy1) for p in order]
        y = order[0] if gap[0] >= 0 else order[1] if gap[1] >= 0 else order[int(gap[1] > gap[0])]
    c.state["y"] = max(0, min(y, c.H - h))
    return c.state["y"]


@effect("title", "text", "Big hook title that pops in, clear of the face", "First 3 seconds", dur=2.8, zone="upper",
        text="Your hook here", color="#ffffff", highlight="#ffd400", size=100, behind=False)
def title(frame, c):
    words = str(c.params["text"]).split()
    cols = [(rgb(c.params["highlight"]) if i == len(words) - 1 else rgb(c.params["color"])) + (255,) for i in range(len(words))]
    u = unit(c)
    lay, w, h = T.layout(words, float(c.params["size"]) * u, int(c.W * 0.88), cols, max(2, int(6 * u)), c.lang)
    mask = c.mask() if c.params["behind"] else None
    y = int(c.H * 0.1) if mask is not None else _clear_y(c, h)
    a = ease((c.dur - c.lt) / 0.25)
    for i, (im, x, dy) in enumerate(lay):
        q = clamp((c.lt - i * 0.07) / 0.25)
        if q <= 0:
            continue
        s = 0.6 + 0.4 * out_back(q)
        if abs(s - 1) > 0.01:
            im2 = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))))
        else:
            im2 = im
        T.paste(frame, im2, (c.W - w) / 2 + x + (im.width - im2.width) / 2, y + dy + (im.height - im2.height) / 2, a * min(1, q * 2), mask)
    return frame


@effect("typewriter", "text", "Text types itself out", "Quotes, prompts, definitions", dur=3.0, zone="upper",
        text="Type your line", size=58)
def typewriter(frame, c):
    s = T.check_text(str(c.params["text"]))
    words = s.split()
    shown = int(len(s) * clamp(c.lt / (c.dur * 0.65)))
    part = s[:shown].split()  # words grow letter by letter; RTL words appear whole so shaping stays correct
    if T.is_rtl(s):
        part = words[:max(0, math.ceil(len(words) * clamp(c.lt / (c.dur * 0.65))))]
    u = unit(c)
    size = int(float(c.params["size"]) * u)
    full = label_image(c, s, size)
    y = _clear_y(c, full.height)
    if part:
        im = label_image(c, " ".join(part), size)
        T.paste(frame, im, (c.W - full.width) / 2, y, envelope(c, 0.2))
    return frame


@effect("keyword_behind", "text", "One giant word sitting behind the person", "Name the topic", dur=2.2, zone="upper",
        needs=("person",), text="WOW", color="#ffd400")
def keyword_behind(frame, c):
    m = _need_mask(c)
    word = str(c.params["text"])
    im, _ = T.word_image(word, int(c.W * 0.42), rgb(c.params["color"]) + (255,), lang=c.lang)
    s = min(c.W * 0.94 / im.width, c.H * 0.3 / im.height) * (0.9 + 0.1 * out_back(c.lt / 0.3))
    im = im.resize((int(im.width * s), int(im.height * s)))
    top = c.state.setdefault("y", max(int(c.H * 0.04), int((c.anchor[1] if c.anchor else c.H * 0.3) - im.height * 0.9)))
    T.paste(frame, im, (c.W - im.width) / 2, top, envelope(c, 0.2), m)
    return frame


@effect("checklist", "text", "Points appear one by one with ticks", "Educational lists, steps", dur=5.0, zone="lower",
        items="First point|Second point|Third point", color="#37d67a")
def checklist(frame, c):
    items = [s.strip() for s in str(c.params["items"]).split("|") if s.strip()][:5]
    u = unit(c)
    if "ims" not in c.state:
        c.state["ims"] = [label_image(c, s, int(48 * u), accent=rgb(c.params["color"]) + (255,)) for s in items]
    ims = c.state["ims"]
    gap = int(12 * u)
    y = _clear_y(c, sum(i.height + gap for i in ims), "bottom")
    for n, im in enumerate(ims):
        q = ease((c.lt - n * c.dur * 0.7 / max(1, len(ims))) / 0.3)
        if q > 0:
            x = c.W * 0.07 - (1 - q) * 60 * u
            T.paste(frame, im, x, y, q * ease((c.dur - c.lt) / 0.3))
        y += im.height + gap
    return frame


@effect("counter", "text", "Number counts up", "Results, prices, statistics", dur=2.5, zone="upper",
        to=1000, prefix="", suffix="", color="#ffffff")
def counter(frame, c):
    try:
        to = float(c.params["to"])
    except ValueError:
        raise ZfxError("counter 'to' must be a number")
    v = int(round(to * (1 - (1 - clamp(c.lt / (c.dur * 0.7))) ** 3)))
    im, _ = T.word_image(f"{c.params['prefix']}{v:,}{c.params['suffix']}", int(150 * unit(c)), rgb(c.params["color"]) + (255,), int(7 * unit(c)))
    T.paste(frame, im, (c.W - im.width) / 2, _clear_y(c, im.height), envelope(c, 0.2))
    return frame


@effect("cta", "text", "Call-to-action pill that bounces in", "End of video: comment, follow, link", dur=2.5, zone="lower",
        text="Comment LINK", color="#ff3d71")
def cta(frame, c):
    if "im" not in c.state:
        c.state["im"] = label_image(c, c.params["text"], int(62 * unit(c)), bg=rgb(c.params["color"]) + (255,), pad=0.5)
    im = c.state["im"]
    s = max(0.05, out_back(c.lt / 0.4)) * (1 + 0.025 * math.sin(c.lt * 7))
    im2 = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))))
    y = _clear_y(c, im.height, "bottom")
    T.paste(frame, im2, (c.W - im2.width) / 2, y + (im.height - im2.height) / 2, ease((c.dur - c.lt) / 0.2))
    return frame


@effect("particles", "overlay", "Floating dust, snow or confetti (seeded)", "Celebration, winter, dreamy travel", dur=3.0,
        kind="dust", count=70)
def particles(frame, c):
    kind = c.params["kind"]
    if kind not in ("dust", "snow", "confetti"):
        raise ZfxError("particles kind must be dust, snow or confetti")
    if "p" not in c.state:
        n = int(min(300, float(c.params["count"]) * c.k))
        c.state["p"] = c.rng.random((n, 6))
    over = frame.copy()
    u = unit(c)
    for a, b, sp, sz, ph, hue in c.state["p"]:
        x = (a * c.W + math.sin(c.lt * (1 + sp) + ph * 6) * 30 * u) % c.W
        v = {"dust": -0.03, "snow": 0.12, "confetti": 0.35}[kind] * (0.5 + sp)
        y = ((b + v * c.lt) % 1.0) * c.H
        r = int((2 + sz * (4 if kind != "confetti" else 9)) * u) + 1
        if kind == "confetti":
            col = [(255, 212, 0), (255, 61, 113), (55, 214, 122), (74, 144, 255)][int(hue * 4) % 4]
            box = cv2.boxPoints(((x, y), (r * 2.4, r), (ph * 360 + c.lt * 260 * sp) % 360)).astype(np.int32)
            cv2.fillConvexPoly(over, box, col, cv2.LINE_AA)
        else:
            cv2.circle(over, (int(x), int(y)), r, (255, 255, 255), -1, cv2.LINE_AA)
    return blend(frame, over, envelope(c, 0.4) * (1.0 if kind == "confetti" else 0.55))


# ---------------- callouts ----------------
def _pt(c, frame):
    x, y, _ = _tracked(c, frame)
    return x, y


@effect("circle", "callout", "Hand-drawn circle around a spot", "Point out a detail", dur=2.0, at="0.5,0.5", size=0.22,
        color="#ffd400", track=False)
def circle(frame, c):
    x, y, s = _tracked(c, frame)
    out = frame.copy()
    cv2.ellipse(out, (int(x), int(y)), (int(s / 2), int(s / 2.3)), -8, -100, -100 + 390 * ease(c.lt / 0.45),
                rgb(c.params["color"]), max(3, int(11 * unit(c))), cv2.LINE_AA)
    return blend(frame, out, ease((c.dur - c.lt) / 0.25))


@effect("arrow", "callout", "Animated arrow pointing at a spot", "Product feature, on-screen button", dur=2.0, at="0.5,0.5",
        size=0.22, color="#ff3d71", track=False)
def arrow(frame, c):
    x, y, s = _tracked(c, frame)
    x, sx, reach = _beside(c, x)
    bob = math.sin(c.lt * 8) * 12 * unit(c)
    tip = np.array([x + sx * (reach or s * 0.25), y + s * 0.25]) + sx * bob * np.array([0.7, 0.7 * sx])
    tail = tip + np.array([sx * s, s]) * 0.9 * ease(c.lt / 0.3)
    out = frame.copy()
    for col, th in (((0, 0, 0), int(24 * unit(c))), (rgb(c.params["color"]), int(14 * unit(c)))):
        cv2.arrowedLine(out, (int(tail[0]), int(tail[1])), (int(tip[0]), int(tip[1])), col, max(2, th), cv2.LINE_AA, tipLength=0.3)
    return blend(frame, out, ease((c.dur - c.lt) / 0.25))


@effect("label", "callout", "Text label with a leader line, can follow an object", "Name parts of a product or scene",
        dur=3.0, at="0.5,0.5", size=0.18, text="Label", track=True)
def label(frame, c):
    x, y, _ = _tracked(c, frame)
    u = unit(c)
    if "im" not in c.state:
        c.state["im"] = label_image(c, c.params["text"], int(46 * u), fg=(20, 20, 20, 255), bg=(255, 255, 255, 240))
    im = c.state["im"]
    x, sx, reach = _beside(c, x)
    x += sx * reach * 0.8
    gap = 70 * u if reach else 160 * u
    lx = clamp(x + (gap if sx > 0 else -gap - im.width), 8, c.W - im.width - 8)
    ly = clamp(y - 170 * u, 8, c.H - im.height - 8)
    a = envelope(c, 0.2)
    out = frame.copy()
    cv2.line(out, (int(x), int(y)), (int(lx + im.width / 2), int(ly + im.height)), (255, 255, 255), max(2, int(4 * u)), cv2.LINE_AA)
    cv2.circle(out, (int(x), int(y)), int(11 * u), (255, 255, 255), -1, cv2.LINE_AA)
    frame = blend(frame, out, a)
    T.paste(frame, im, lx, ly, a)
    return frame


@effect("loupe", "callout", "Magnifier circle showing a detail larger", "Jewellery, textures, small text", dur=3.0,
        at="0.5,0.5", size=0.2, zoom=2.4, show="0.75,0.22", track=False)
def loupe(frame, c):
    x, y, s = _tracked(c, frame)
    px, py = xy(c, c.params["show"], "show")
    R = int(s * 0.95 * max(0.05, out_back(c.lt / 0.35)) * ease((c.dur - c.lt) / 0.25))
    if R < 4:
        return frame
    r = R / float(c.params["zoom"])
    M = np.float32([[R / r, 0, R - x * R / r], [0, R / r, R - y * R / r]])
    patch = cv2.warpAffine(frame, M, (2 * R, 2 * R), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    m = np.zeros((2 * R, 2 * R), np.uint8)
    cv2.circle(m, (R, R), R - 2, 255, -1, cv2.LINE_AA)
    px, py = clamp(px, R + 6, c.W - R - 6), clamp(py, R + 6, c.H - R - 6)
    cv2.line(frame, (int(x), int(y)), (int(px), int(py)), (255, 255, 255), max(2, int(3 * unit(c))), cv2.LINE_AA)
    T.paste(frame, np.dstack([patch, m]), px - R, py - R)
    cv2.circle(frame, (int(px), int(py)), R - 2, (255, 255, 255), max(3, int(7 * unit(c))), cv2.LINE_AA)
    return frame


@effect("sticker", "callout", "Your PNG follows the face", "Reactions, brand mascot", dur=3.0, needs=("face",), image="",
        scale=0.8, offset="0,-0.95")
def sticker(frame, c):
    if not c.params["image"]:
        raise ZfxError("sticker needs image=path/to/file.png")
    if not c.face:
        c.warn("no face found; sticker skipped")
        return frame
    if "im" not in c.state:
        try:
            c.state["im"] = Image.open(c.params["image"]).convert("RGBA")
        except OSError:
            raise ZfxError(f"sticker: cannot open image {c.params['image']!r}")
    x, y, w, h = c.face
    im = c.state["im"]
    s = w * float(c.params["scale"]) / im.width * max(0.05, out_back(c.lt / 0.3))
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))))
    ox, oy = (float(v) for v in str(c.params["offset"]).split(","))
    T.paste(frame, im, x + w / 2 + ox * w - im.width / 2, max(4, y + h / 2 + oy * h - im.height / 2), ease((c.dur - c.lt) / 0.2))
    return frame


# ---------------- audio reactive ----------------
@effect("beat_zoom", "camera", "Tiny zoom that follows the loudness of your audio", "Music edits, energetic speech", dur=0,
        zoom=1.06)
def beat_zoom(frame, c):
    z = 1 + (float(c.params["zoom"]) - 1) * c.k * float(c.env[c.i])
    return zoom_at(frame, z, *focus(c))


@effect("waveform", "audio", "Bars that dance with your audio", "Podcasts, voice notes, music", dur=0, zone="bar",
        color="#ffffff", y=0.9, bars=40)
def waveform(frame, c):
    n = int(c.params["bars"])
    bw = c.W * 0.8 / n
    y = int(c.H * float(c.params["y"]))
    col = rgb(c.params["color"])
    for i in range(n):
        j = max(0, c.i - abs(i - n // 2))  # ripple outward from the middle
        h = int(max(3, c.env[j] * c.H * 0.06 * c.k))
        x = int(c.W * 0.1 + i * bw)
        cv2.rectangle(frame, (x, y - h), (x + max(2, int(bw * 0.6)), y + h), col, -1)
    return frame


@effect("pulse_ring", "audio", "Ring around the face that pulses with your voice", "Audio-first talking clips", dur=0,
        needs=("face",), color="#37d67a")
def pulse_ring(frame, c):
    if not c.face:
        return frame
    x, y, w, h = c.face
    level = float(c.env[c.i])
    r = int(min(max(w, h) * (0.8 + 0.14 * level), c.W * 0.46))
    out = frame.copy()
    cv2.circle(out, (int(x + w / 2), int(y + h / 2)), r, rgb(c.params["color"]), max(2, int((4 + 10 * level) * unit(c))), cv2.LINE_AA)
    return blend(frame, out, 0.25 + 0.6 * level)


from . import designed, motion, stickers, graphics, broll  # noqa: E402,F401  (each module registers its effects)
