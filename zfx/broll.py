"""B-roll: your own pictures and clips over or beside the speaker, colour matched to the main footage."""
import cv2
import numpy as np
from .core import ZfxError
from .effects import blend, clamp, ease, effect, out_back, rgb, steady_focus, unit, zoom_at
from .kit import cache
from .media import Footage

LAYOUTS = ("full", "top", "bottom", "pip", "card", "circle")


def rounded(w, h, r):
    m = np.zeros((h, w), np.uint8)
    r = int(min(r, w / 2, h / 2))
    cv2.rectangle(m, (r, 0), (w - r - 1, h - 1), 255, -1)
    cv2.rectangle(m, (0, r), (w - 1, h - r - 1), 255, -1)
    for x in (r, w - r - 1):
        for y in (r, h - r - 1):
            cv2.circle(m, (x, y), r, 255, -1, cv2.LINE_AA)
    return m.astype(np.float32)[..., None] / 255


def drop(frame, pic, cx, cy, mask, alpha=1.0, edge=None):
    """Paste an RGB picture centred on (cx, cy) through a mask, with a soft shadow."""
    H, W = frame.shape[:2]
    h, w = pic.shape[:2]
    x, y = int(cx - w / 2), int(cy - h / 2)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 - x0 < 2 or y1 - y0 < 2 or alpha <= 0:
        return
    s = int(min(W, H) * 0.02)
    a0, b0, a1, b1 = max(0, x - s), max(0, y - s), min(W, x + w + s), min(H, y + h + s * 2)
    sh = np.zeros((b1 - b0, a1 - a0), np.float32)
    sh[max(0, y + s // 2 - b0):max(0, y + s // 2 - b0) + h, max(0, x - a0):max(0, x - a0) + w] = 1
    sh = cv2.GaussianBlur(sh, (0, 0), s * 0.6)[..., None] * 0.45 * alpha
    frame[b0:b1, a0:a1] = (frame[b0:b1, a0:a1] * (1 - sh)).astype(np.uint8)
    m = mask[y0 - y:y1 - y, x0 - x:x1 - x] * alpha
    src = pic[y0 - y:y1 - y, x0 - x:x1 - x]
    frame[y0:y1, x0:x1] = blend(frame[y0:y1, x0:x1], src, m)
    if edge:
        box = np.ascontiguousarray(frame[y0:y1, x0:x1])
        cnt, _ = cv2.findContours((mask[..., 0] > 0.5).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        line = box.copy()
        cv2.drawContours(line, cnt, -1, edge, max(2, int(min(W, H) * 0.006)), cv2.LINE_AA, offset=(x - x0, y - y0))
        frame[y0:y1, x0:x1] = blend(box, line, float(alpha))


def picture(c, key, file, w, h, start=0.0):
    f = cache(c, key, lambda: Footage(file, w, h, c.fps, start))
    return f.at(c.lt)


@effect("broll", "broll", "Your clip or picture: full, top, bottom, pip, card or circle; the voice keeps going", "Show what is being talked about",
        dur=3.0, sound="whoosh_soft", file="", layout="full", clip_start=0.0, move="in", side="right", match_color=True)
def broll(frame, c):
    p, u = c.params, unit(c)
    if not p["file"]:
        raise ZfxError("broll needs file=path/to/clip-or-picture")
    lay = p["layout"]
    if lay not in LAYOUTS:
        raise ZfxError(f"layout must be one of {', '.join(LAYOUTS)}")
    if p["move"] not in ("in", "out", "none"):
        raise ZfxError("move must be in, out or none")
    wide = c.W > c.H
    w, h = {"full": (c.W, c.H), "top": (c.W, int(c.H * 0.5)), "bottom": (c.W, int(c.H * 0.5)),
            "pip": (int(c.W * (0.34 if wide else 0.46)), int(c.H * (0.4 if wide else 0.3))),
            "card": (int(c.W * (0.44 if wide else 0.84)), int(c.H * (0.62 if wide else 0.36))),
            "circle": (int(min(c.W, c.H) * 0.46),) * 2}[lay]
    pic = picture(c, "foot", p["file"], w, h, float(p["clip_start"]))
    z = {"in": 1 + 0.09 * c.p, "out": 1.09 - 0.09 * c.p, "none": 1.0}[p["move"]]
    if z > 1:
        pic = zoom_at(pic, z, w / 2, h / 2)
    if p["match_color"]:
        pic = c.grade(pic)
    a, b = ease(c.lt / 0.3), ease((c.dur - c.lt) / 0.25)
    if lay == "full":
        return blend(frame, pic, float(min(ease(c.lt / 0.16), ease((c.dur - c.lt) / 0.16))))
    if lay in ("top", "bottom"):  # the speaker moves into the other half
        q = min(a, b)
        fy = steady_focus(c)[1]
        half = c.H - h
        y = int(clamp(fy - half * 0.45, 0, c.H - half))
        k = int(round(h * q))
        out = np.empty_like(frame)
        if lay == "top":
            y = int(round(y * q))
            out[k:] = frame[y:y + c.H - k] if y + c.H - k <= c.H else frame[k:]
            out[:k] = pic[h - k:]
            line = k
        else:
            y = int(round(min(y, k) * q))
            out[:c.H - k] = frame[y:y + c.H - k]
            out[c.H - k:] = pic[:k]
            line = c.H - k
        t = max(1, int(3 * u))
        if 0 < k:
            out[max(0, line - t):line + t] = rgb(c.theme["main"])
        return out
    fx, fy = steady_focus(c)
    sgn = 1 if p["side"] == "right" else -1
    if lay == "card":
        cx, cy = (c.W * (0.5 + 0.24 * sgn), c.H * 0.48) if wide else (c.W / 2, c.H * (0.25 if fy > c.H * 0.5 else 0.72))
    else:
        cx = c.W / 2 + sgn * (c.W / 2 - w / 2 - c.W * 0.05)
        cy = c.H * (0.09 if fy > c.H * 0.45 else 0.56) + h / 2
    m = cache(c, "mask", lambda: rounded(w, h, w / 2 if lay == "circle" else 32 * u))
    s = max(0.0, out_back(c.lt / 0.35)) if lay != "card" else 1.0
    if s < 0.05:
        return frame
    if abs(s - 1) > 0.01:
        size = (max(4, int(w * s)), max(4, int(h * s)))
        pic, m = cv2.resize(pic, size), cv2.resize(m, size)[..., None]
    frame = frame.copy()
    drop(frame, pic, cx, cy + ((1 - a) * c.H * 0.5 if lay == "card" else 0), m, b * min(1.0, c.lt / 0.12), rgb(c.theme["text"]) if lay != "card" else None)
    return frame


@effect("broll_grid", "broll", "Two to four clips or pictures share the screen", "Choices, places visited, product range", dur=3.0, sound="whoosh_soft", files="", gap=8)
def broll_grid(frame, c):
    fs = [f.strip() for f in str(c.params["files"]).split("|") if f.strip()]
    if not 2 <= len(fs) <= 4:
        raise ZfxError("broll_grid needs files=a.mp4|b.jpg with 2 to 4 files")
    n, g = len(fs), int(float(c.params["gap"]) * unit(c))
    if n == 4:
        cells = [(x * c.W // 2, y * c.H // 2, c.W // 2, c.H // 2) for y in (0, 1) for x in (0, 1)]
    elif c.W > c.H:
        cells = [(i * c.W // n, 0, c.W // n, c.H) for i in range(n)]
    else:
        cells = [(0, i * c.H // n, c.W, c.H // n) for i in range(n)]
    out = frame.copy()
    b = ease((c.dur - c.lt) / 0.2)
    for i, (x, y, w, h) in enumerate(cells):
        q = ease((c.lt - i * 0.12) / 0.35)
        if q <= 0:
            continue
        pic = c.grade(picture(c, f"foot{i}", fs[i], w, h))
        out[y:y + h, x:x + w] = rgb(c.theme["dark"])
        k = max(1, int(h * q))
        out[y + h - k:y + h, x:x + w] = pic[:k]
        for edge in ((slice(y, y + g // 2), slice(x, x + w)), (slice(y + h - g // 2, y + h), slice(x, x + w)),
                     (slice(y, y + h), slice(x, x + g // 2)), (slice(y, y + h), slice(x + w - g // 2, x + w))):
            out[edge] = rgb(c.theme["dark"])
    return blend(frame, out, float(b))
