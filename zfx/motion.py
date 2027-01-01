"""Two-shot transitions and camera moves. Transitions with needs=("held",) start exactly on the cut: the last frame
of the old shot is held and keeps drifting, so nothing looks frozen."""
import math
import cv2
import numpy as np
from .core import ZfxError
from .effects import blend, blur, clamp, ease, effect, focus, radial, rgb, steady_focus, unit, zoom_at


def old(c, zoom=0.05):
    """The outgoing shot, still moving slightly."""
    return zoom_at(c.held, 1 + zoom * c.p, c.W / 2, c.H / 2)


def shift(frame, dx, dy, fill=None):
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    h, w = frame.shape[:2]
    return cv2.warpAffine(frame, M, (w, h), borderMode=cv2.BORDER_CONSTANT if fill is not None else cv2.BORDER_REPLICATE, borderValue=fill or (0, 0, 0))


def inout(x):
    """Strong ease for fast moves: slow start, quick middle, soft landing."""
    x = clamp(x)
    return 8 * x ** 4 if x < 0.5 else 1 - (-2 * x + 2) ** 4 / 2


def direction(c, allowed=("left", "right", "up", "down")):
    d = str(c.params["direction"])
    if d not in allowed:
        raise ZfxError(f"direction must be one of {', '.join(allowed)}")
    return {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}[d]


def smear(frame, dx, dy, amount):
    n = int(amount)
    return cv2.blur(frame, (n | 1, 1) if dx else (1, n | 1)) if n > 2 else frame


def noise_map(c, cells=7, seed=5):
    """Smooth 0..1 cloud pattern, the same for the whole transition."""
    def build():
        r = np.random.default_rng(seed)
        out = np.zeros((c.H, c.W), np.float32)
        for k, a in ((1, 1.0), (2.3, 0.5), (5, 0.25)):
            n = r.random((int(cells * k * c.H / c.W) + 2, int(cells * k) + 2)).astype(np.float32)
            out += a * cv2.resize(n, (c.W, c.H), interpolation=cv2.INTER_CUBIC)
        out -= out.min()
        return out / out.max()
    if "noise" not in c.state:
        c.state["noise"] = build()
    return c.state["noise"]


def by_mask(a, b, m):
    """a where m is 0, b where m is 1."""
    return blend(a, b, m[..., None].astype(np.float32))


def two_shot(fx, doc, when, /, dur=0.5, sound=None, **params):
    """Register a transition that needs the old shot; without one it does nothing."""
    def deco(fn):
        def run(frame, c):
            return frame if c.held is None else fn(frame, c)
        run.__name__ = fn.__name__
        effect(fx, "transition", doc, when, dur=dur, needs=("held",), sound=sound, **params)(run)
        return fn
    return deco


@two_shot("push", "New shot pushes the old one off screen, with motion blur", "Next point, next place", dur=0.45, sound="whip", direction="left")
def push(frame, c):
    dx, dy = direction(c)
    q = inout(c.p)
    size = c.W if dx else c.H
    a = shift(old(c, 0), dx * size * q, dy * size * q, (0, 0, 0))
    b = shift(frame, -dx * size * (1 - q), -dy * size * (1 - q), (0, 0, 0))
    m = np.zeros((c.H, c.W), np.float32)
    edge = int(round(size * q))
    if dx < 0:
        m[:, c.W - edge:] = 1
    elif dx > 0:
        m[:, :edge] = 1
    elif dy < 0:
        m[c.H - edge:] = 1
    else:
        m[:edge] = 1
    return smear(by_mask(a, b, m), dx, dy, 90 * unit(c) * math.sin(math.pi * c.p) * c.k)


@two_shot("slide_over", "New shot slides over the old one like a card, with a shadow", "Calm change of topic", dur=0.55, sound="page", direction="left")
def slide_over(frame, c):
    dx, dy = direction(c)
    q = inout(c.p)
    size = c.W if dx else c.H
    a = (shift(old(c), dx * size * q * 0.25, dy * size * q * 0.25) * (1 - 0.45 * q)).astype(np.uint8)
    off = (-dx * size * (1 - q), -dy * size * (1 - q))
    m = shift(np.ones((c.H, c.W), np.float32), *off, 0)
    shade = blur(np.dstack([m] * 3), 28 * unit(c))[..., :1]
    a = (a * (1 - 0.5 * shade)).astype(np.uint8)
    return by_mask(a, shift(frame, *off, (0, 0, 0)), m)


@two_shot("zoom_through", "Camera flies into the old shot and lands in the new one", "Energetic jump to a new idea", dur=0.45, sound="whip")
def zoom_through(frame, c):
    cx, cy = steady_focus(c)
    if c.p < 0.5:
        z, pic, s = 1 + 2.2 * (c.p * 2) ** 3, c.held, c.p * 2
    else:
        z, pic, s = 1 + 0.7 * (1 - ease(c.p * 2 - 1)), frame, 2 - c.p * 2
    out = zoom_at(pic, z, cx, cy)
    if s > 0.3:
        acc = out.astype(np.uint16)
        for i in range(1, 5):
            acc += zoom_at(out, 1 + 0.045 * i * s, cx, cy)
        out = (acc // 5).astype(np.uint8)
    return out


@two_shot("spin_cut", "Both shots spin through the cut", "Music edits, outfit or product change", dur=0.5, sound="whoosh")
def spin_cut(frame, c):
    s = math.sin(math.pi * c.p)
    ang = -70 * (c.p * 2) ** 2.2 if c.p < 0.5 else 70 * (2 - c.p * 2) ** 2.2
    pic = c.held if c.p < 0.5 else frame
    out = zoom_at(pic, 1 + 0.9 * s, c.W / 2, c.H / 2, angle=ang)
    acc = out.astype(np.uint16)
    for i in range(1, 4):
        acc += zoom_at(pic, 1 + 0.9 * s, c.W / 2, c.H / 2, angle=ang + 4.5 * i * s)
    return (acc // 4).astype(np.uint8)


@two_shot("cloud_melt", "Old shot dissolves away in soft cloud shapes", "Dreamy travel, memories", dur=0.9, sound="whoosh_soft")
def cloud_melt(frame, c):
    n = noise_map(c, 5)
    return by_mask(old(c), frame, np.clip((c.p * 1.5 - n) / 0.25 * 0.5 + 0.0, 0, 1))


@two_shot("ink_bloom", "New shot blooms from the middle with a ragged ink edge", "Reveals, chapter starts", dur=0.8, sound="whoosh_soft")
def ink_bloom(frame, c):
    cx, cy = steady_focus(c)
    r = radial(c.W, c.H, round(cx / c.W, 2), round(cy / c.H, 2), 0.0, 1.3)[..., 0]
    d = r * 0.75 + noise_map(c, 9) * 0.3
    return by_mask(old(c), frame, np.clip((ease(c.p) * 1.15 - d) / 0.03, 0, 1))


@two_shot("blinds", "New shot opens in slats", "Lists, step changes", dur=0.55, sound="page", slats=7.0)
def blinds(frame, c):
    n = max(2, int(c.params["slats"]))
    y = (np.arange(c.H, dtype=np.float32) / c.H * n)
    k = np.floor(y) / n
    m = ((y % 1) < np.clip((inout(c.p) * 1.5 - k * 0.5), 0, 1)).astype(np.float32)
    return by_mask(old(c), frame, np.repeat(m[:, None], c.W, 1))


@two_shot("clock_wipe", "New shot sweeps round like a clock hand", "Time passing", dur=0.7, sound="whoosh")
def clock_wipe(frame, c):
    if "ang" not in c.state:
        y, x = np.mgrid[0:c.H, 0:c.W].astype(np.float32)
        c.state["ang"] = (np.arctan2(x - c.W / 2, -(y - c.H / 2)) / (2 * math.pi)) % 1.0
    return by_mask(old(c), frame, np.clip((inout(c.p) * 1.02 - c.state["ang"]) / 0.004, 0, 1))


@two_shot("film_burn", "Old shot burns out in warm light, the new one cools down from it", "Travel, vintage, music", dur=0.8, sound="whoosh_soft", color="#ff7a2f")
def film_burn(frame, c):
    s = math.sin(math.pi * c.p)
    pic = (old(c) if c.p < 0.5 else frame).astype(np.float32)
    n = noise_map(c, 3)
    x = np.linspace(-0.2, 0.2, c.W, dtype=np.float32)[None]
    glow = np.clip((n + x * (1 if c.p < 0.5 else -1) + s * 1.3 - 1.0) * 2.2, 0, 1.5)[..., None]
    col = np.array(rgb(c.params["color"]), np.float32)
    return np.clip(pic + glow * col + np.clip(glow - 0.6, 0, 1) * 255, 0, 255).astype(np.uint8)


@two_shot("split_open", "Old shot splits in half and slides apart", "Big reveal, product drop", dur=0.55, sound="whoosh", direction="up")
def split_open(frame, c):
    dx, dy = direction(c)
    q = inout(c.p)
    out = zoom_at(frame, 1.12 - 0.12 * q, c.W / 2, c.H / 2)
    if dy:
        half, g = c.H // 2, int(c.H / 2 * q)
        if half - g > 0:
            out[:half - g] = c.held[g:half]
            out[c.H - (half - g):] = c.held[c.H - half:c.H - g]
    else:
        half, g = c.W // 2, int(c.W / 2 * q)
        if half - g > 0:
            out[:, :half - g] = c.held[:, g:half]
            out[:, c.W - (half - g):] = c.held[:, c.W - half:c.W - g]
    return out


@two_shot("pixel_melt", "Shots swap through growing and shrinking blocks", "Tech, gaming, screens", dur=0.5, sound="glitch")
def pixel_melt(frame, c):
    s = math.sin(math.pi * c.p)
    pic = blend(c.held, frame, float(clamp((c.p - 0.35) / 0.3)))
    n = max(1, int(min(c.W, c.H) * 0.09 * s))
    if n < 3:
        return pic
    small = cv2.resize(pic, (max(2, c.W // n), max(2, c.H // n)), interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (c.W, c.H), interpolation=cv2.INTER_NEAREST)


@two_shot("shape_open", "New shot opens inside a growing diamond, heart or star", "Jewellery, weddings, celebrations", dur=0.7, sound="sparkle", shape="diamond")
def shape_open(frame, c):
    name = c.params["shape"]
    t = np.linspace(0, 2 * math.pi, 120, endpoint=False)
    if name == "diamond":
        pts = np.array([[0, -1], [0.8, 0], [0, 1], [-0.8, 0]])
    elif name == "heart":
        pts = np.stack([16 * np.sin(t) ** 3, -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))], 1) / 17
    elif name == "star":
        a = np.arange(10) * math.pi / 5
        r = np.where(np.arange(10) % 2 == 0, 1.0, 0.45)
        pts = np.stack([np.sin(a) * r, -np.cos(a) * r], 1)
    else:
        raise ZfxError("shape must be diamond, heart or star")
    cx, cy = steady_focus(c)
    size = math.hypot(c.W, c.H) * 2.4 * inout(c.p) ** 1.3
    m = np.zeros((c.H, c.W), np.uint8)
    edge = np.zeros_like(m)
    poly = np.clip(pts * size + [cx, cy], -30000, 30000).astype(np.int32)
    cv2.fillPoly(m, [poly], 255, cv2.LINE_AA)
    cv2.polylines(edge, [poly], True, 255, max(2, int(9 * unit(c))), cv2.LINE_AA)
    out = by_mask(old(c), frame, m.astype(np.float32) / 255)
    return by_mask(out, np.full_like(out, c_text(c)), edge.astype(np.float32) / 255 * (1 - c.p))


def c_text(c):
    return rgb(c.theme["text"])


@two_shot("stretch_cut", "Old shot stretches like rubber and snaps into the new one", "Comedy, quick before and after", dur=0.45, sound="whip")
def stretch_cut(frame, c):
    if c.p < 0.5:
        k, pic = 1 + 2.4 * (c.p * 2) ** 2.5, c.held
    else:
        q = c.p * 2 - 1
        k, pic = 1 + 1.6 * (1 - q) ** 3 * abs(math.cos(q * 7)), frame
    M = np.float32([[k, 0, c.W / 2 * (1 - k)], [0, 1, 0]])
    return cv2.warpAffine(pic, M, (c.W, c.H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


# ---------------- camera ----------------
@effect("keyframes", "camera", "Your own camera path: zoom and position at chosen times", "Exact moves over a product or screen", dur=4.0,
        path="0:1.0:0.5,0.5|2:1.4:0.5,0.4|4:1.0:0.5,0.5")
def keyframes(frame, c):
    if "keys" not in c.state:
        rows = []
        try:
            for part in str(c.params["path"]).split("|"):
                t, z, pos = part.split(":")
                x, y = pos.split(",")
                rows.append((float(t), float(z), float(x), float(y)))
        except ValueError:
            raise ZfxError("keyframes path looks like 'time:zoom:x,y|time:zoom:x,y', x and y from 0 to 1")
        c.state["keys"] = sorted(rows)
    keys = c.state["keys"]
    a = max((k for k in keys if k[0] <= c.lt), default=keys[0])
    b = min((k for k in keys if k[0] > c.lt), default=a)
    q = ease((c.lt - a[0]) / (b[0] - a[0])) if b[0] > a[0] else 1.0
    z, x, y = (a[i] + (b[i] - a[i]) * q for i in (1, 2, 3))
    z = max(1.0, z)
    # the chosen point goes to the centre as far as the picture allows, so no empty edges appear
    fx, fy = clamp(x, 0.5 / z, 1 - 0.5 / z) * c.W, clamp(y, 0.5 / z, 1 - 0.5 / z) * c.H
    return zoom_at(frame, z, fx, fy, c.W / 2 - fx, c.H / 2 - fy)


@effect("snap_zoom", "camera", "Zooms in sharp steps, one per beat", "Lists, punchlines, rising tension", dur=1.5, steps=3.0, zoom=1.36)
def snap_zoom(frame, c):
    n = max(1, int(c.params["steps"]))
    per = c.dur * 0.8 / n
    i = min(n, int(c.lt / per) + 1)
    done = (i - 1) + ease((c.lt - (i - 1) * per) / 0.09) if c.lt < n * per else n
    return zoom_at(frame, 1 + (float(c.params["zoom"]) - 1) * c.k * done / n * ease((c.dur - c.lt) / 0.16), *focus(c))


@effect("handheld", "camera", "Gentle breathing movement, as if filmed by hand", "Tripod shots that feel stiff", dur=0, power=1.0)
def handheld(frame, c):
    a = float(c.params["power"]) * c.k * 7 * unit(c)
    t = c.t
    dx = a * (math.sin(t * 1.1) + 0.6 * math.sin(t * 2.3 + 1.3) + 0.3 * math.sin(t * 4.1 + 0.4))
    dy = a * (math.sin(t * 0.9 + 2.0) + 0.6 * math.sin(t * 1.9 + 0.7) + 0.3 * math.sin(t * 3.7))
    return zoom_at(frame, 1 + 4.6 * a / min(c.W, c.H), c.W / 2, c.H / 2, dx, dy, 0.22 * c.k * math.sin(t * 0.8))


@effect("roll", "camera", "Camera tilts to an angle and comes back", "Doubt, chaos, a twist in the story", dur=2.0, angle=6.0)
def roll(frame, c):
    e = ease(c.lt / 0.5) * ease((c.dur - c.lt) / 0.4)
    a = float(c.params["angle"]) * c.k * e
    r = math.radians(abs(a))
    cover = math.cos(r) + math.sin(r) * max(c.W / c.H, c.H / c.W)
    return zoom_at(frame, cover, c.W / 2, c.H / 2, angle=a)


@effect("parallax", "camera", "You move toward the viewer faster than the background: a 3D feel", "Hero line, intro", dur=3.0, needs=("person",), depth=1.16)
def parallax(frame, c):
    m = c.mask()
    k = (float(c.params["depth"]) - 1) * c.k * ease(c.p)
    cx, cy = c.W / 2, c.H  # grow from the bottom edge, so shoulders never lift off the frame
    back = zoom_at(frame, 1 + k * 0.25, cx, cy)
    if m is None:
        c.warn("person cut-out unavailable: parallax used a plain zoom")
        return zoom_at(frame, 1 + k, cx, cy)
    near = zoom_at(frame, 1 + k, cx, cy)
    mm = zoom_at(m[..., 0], 1 + k, cx, cy)
    return by_mask(back, near, mm)


@effect("hold_zoom", "camera", "Stays a little closer for one stretch, with no movement", "Every second piece after silence cuts: the jump looks like a change of lens", dur=3.0, zoom=1.14)
def hold_zoom(frame, c):
    return zoom_at(frame, float(c.params["zoom"]), *steady_focus(c))


@effect("pull_out", "camera", "Starts close and pulls back to the full picture", "Opening shot, reveal the place", dur=2.5, zoom=1.5)
def pull_out(frame, c):
    z = 1 + (float(c.params["zoom"]) - 1) * c.k * (1 - (1 - (1 - c.p) ** 3)) if c.p < 1 else 1.0
    return zoom_at(frame, z, *focus(c))
