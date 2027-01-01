"""3D colour looks. Every recipe here is our own maths (no bought or downloaded LUTs). Reads and writes .cube files."""
from functools import lru_cache
from pathlib import Path
import numpy as np
from .core import ZfxError

N = 33
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def _lum(x):
    return (x @ LUMA)[..., None]


def _sat(x, k):
    g = _lum(x)
    return g + (x - g) * k


def _curve(x, contrast=0.0, lift=0.0, roll=0.0):
    """S-curve contrast, lifted blacks and softened highlights."""
    s = x * x * (3 - 2 * x)
    x = x + (s - x) * contrast
    return lift + x * (1 - lift - roll)


def _split(x, shadow, high, k=1.0):
    """Tint shadows and highlights separately; tints are small RGB offsets."""
    y = _lum(x)
    return x + k * ((1 - y) ** 2 * np.array(shadow, np.float32) + y ** 2 * np.array(high, np.float32))


def _pull(x, hue, width, to, k):
    """Move colours near `hue` (degrees) toward the RGB colour `to`, keeping brightness."""
    mx, mn = x.max(-1), x.min(-1)
    d = mx - mn + 1e-6
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    near = np.clip(1 - np.abs((h - hue + 180) % 360 - 180) / width, 0, 1) * np.clip(d * 2.5, 0, 1)
    t = np.array(to, np.float32)
    t = t / (float(t @ LUMA) + 1e-6) * _lum(x)
    return x + (t - x) * (near * k)[..., None]


def _skin(x):
    """0..1 likelihood that a colour is skin, for light to deep tones."""
    y = _lum(x)[..., 0]
    cr, cb = (x[..., 0] - y) / 1.5748, (x[..., 2] - y) / 1.8556
    s = y + 0.12
    return np.exp(-(((cr / s - 0.17) / 0.10) ** 2 + ((cb / s + 0.14) / 0.10) ** 2)) * np.clip((y - 0.08) / 0.1, 0, 1)


# name: (function, what it is for, skin protection 0..1)
LOOKS3D = {
    "teal_orange": (lambda x: _split(_sat(_curve(x, 0.45), 1.05), (-0.05, 0.02, 0.07), (0.06, 0.01, -0.06)), "Cinema contrast for people outdoors", 0.55),
    "golden_hour": (lambda x: _split(_sat(_curve(x, 0.2, 0.015), 1.08), (0.03, 0.0, -0.02), (0.07, 0.03, -0.07)), "Warm evening sun", 0.45),
    "moody": (lambda x: _split(_sat(_curve(x * 0.93, 0.5, 0.02, 0.03), 0.78), (-0.02, 0.0, 0.04), (0.02, 0.01, -0.02)), "Serious stories", 0.4),
    "film_fade": (lambda x: _split(_sat(_curve(x, 0.25, 0.055, 0.03), 0.88), (0.0, 0.02, 0.03), (0.04, 0.02, -0.02)), "Faded film stock", 0.4),
    "pastel": (lambda x: _sat(_curve(x ** 0.86, 0.0, 0.05, 0.01), 0.82), "Soft, bright lifestyle", 0.5),
    "noir": (lambda x: np.repeat(_curve(_lum(x), 0.75), 3, -1), "High contrast black and white", 0.0),
    "silver": (lambda x: _split(np.repeat(_curve(_lum(x), 0.2, 0.05, 0.03), 3, -1), (0.0, 0.005, 0.02), (0.02, 0.01, 0.0)), "Gentle black and white portraits", 0.0),
    "bleach": (lambda x: _curve(x + (_lum(x) - x) * 0.55, 0.7), "Hard, silvery action", 0.3),
    "vintage": (lambda x: _split(_sat(_curve(x, 0.15, 0.06, 0.06), 0.82), (0.05, 0.0, 0.03), (0.05, 0.04, -0.08)), "Old photo album", 0.35),
    "rose": (lambda x: _split(_curve(x, 0.18, 0.02), (0.03, -0.01, 0.02), (0.04, 0.0, 0.01)), "Bridal and beauty", 0.5),
    "jewel": (lambda x: _pull(_curve(_sat(x, 1.02), 0.42), 42, 26, (1.0, 0.72, 0.30), 0.4), "Gold glows, whites stay white: jewellery close-ups", 0.55),
    "emerald": (lambda x: _split(_pull(_curve(x, 0.35), 120, 60, (0.16, 0.52, 0.34), 0.45), (-0.02, 0.03, 0.02), (0.02, 0.02, -0.02)), "Hills, forests, green valleys", 0.5),
    "alpine": (lambda x: _split(_pull(_sat(_curve(x, 0.3), 1.06), 215, 50, (0.16, 0.42, 0.78), 0.35), (-0.02, 0.0, 0.04), (0.02, 0.015, 0.0)), "Mountains, lakes, clear sky", 0.55),
    "desert": (lambda x: _split(_sat(_curve(x, 0.32), 0.95), (0.04, 0.0, -0.02), (0.06, 0.035, -0.05)), "Sand, old city, brick", 0.45),
    "night": (lambda x: _split(_sat(_curve(x, 0.35), 0.95), (-0.03, 0.0, 0.08), (0.05, 0.02, -0.03)), "City at night", 0.45),
    "clean_pop": (lambda x: _sat(_curve(x ** 0.95, 0.28), 1.14), "Bright, crisp talking head", 0.6),
    "cream": (lambda x: _split(_sat(_curve(x ** 0.93, 0.12, 0.02, 0.01), 0.9), (0.015, 0.01, 0.0), (0.03, 0.018, -0.025)), "Quiet luxury, interiors", 0.5),
}


def grid():
    v = np.linspace(0, 1, N, dtype=np.float32)
    r, g, b = np.meshgrid(v, v, v, indexing="ij")
    return np.stack([r, g, b], -1)


def cube(style):
    """The look as a (33,33,33,3) table indexed [red, green, blue]."""
    fn, _, protect = LOOKS3D[style]
    x = grid()
    y = np.clip(fn(x), 0, 1)
    if protect:
        w = (_skin(x) * protect)[..., None]
        y = y * (1 - w) + np.clip(_curve(x, 0.12), 0, 1) * w
    return y.astype(np.float32)


def read_cube(path):
    size, rows, lo, hi = None, [], np.zeros(3, np.float32), np.ones(3, np.float32)
    try:
        text = Path(path).expanduser().read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise ZfxError(f"Cannot open LUT file {path!r}")
    for ln in text.splitlines():
        p = ln.split()
        if not p or p[0].startswith("#") or p[0] == "TITLE":
            continue
        if p[0] == "LUT_1D_SIZE":
            raise ZfxError(f"{path}: only 3D .cube files are supported")
        if p[0] == "LUT_3D_SIZE":
            size = int(p[1])
        elif p[0] == "DOMAIN_MIN":
            lo = np.array(p[1:4], np.float32)
        elif p[0] == "DOMAIN_MAX":
            hi = np.array(p[1:4], np.float32)
        elif len(p) == 3:
            try:
                rows.append([float(v) for v in p])
            except ValueError:
                continue
    if not size or not 2 <= size <= 129 or len(rows) != size ** 3:
        raise ZfxError(f"{path} is not a complete 3D .cube file")
    if np.any(lo != 0) or np.any(hi != 1):
        raise ZfxError(f"{path}: only LUTs with a 0 to 1 domain are supported")
    return np.clip(np.array(rows, np.float32).reshape(size, size, size, 3).transpose(2, 1, 0, 3), 0, 1)


def write_cube(style, path):
    if style not in LOOKS3D:
        raise ZfxError(f"Unknown look {style!r}. Use one of: {', '.join(LOOKS3D)}")
    t = cube(style).transpose(2, 1, 0, 3).reshape(-1, 3)
    Path(path).write_text(f'TITLE "zfx {style}"\nLUT_3D_SIZE {N}\n' + "\n".join("%.6f %.6f %.6f" % tuple(r) for r in t) + "\n")


@lru_cache(maxsize=2)
def table(style, file=""):
    """Every 8-bit colour looked up once (64 MB), so applying a look is a single array read with no banding."""
    c = read_cube(file) if file else cube(style)
    n = c.shape[0]
    pos = np.linspace(0, n - 1, 256)
    i = np.minimum(pos.astype(int), n - 2)
    w = np.zeros((256, n), np.float32)
    w[np.arange(256), i] = 1 - (pos - i)
    w[np.arange(256), i + 1] += pos - i
    out = np.zeros((256, 65536), np.uint32)
    for r in range(256):
        plane = c[i[r]] * w[r, i[r]] + c[i[r] + 1] * w[r, i[r] + 1]
        p = np.stack([w @ plane[..., k] @ w.T for k in range(3)], -1)
        q = (np.clip(p, 0, 1) * 255 + 0.5).astype(np.uint32).reshape(-1, 3)
        out[r] = q[:, 0] | q[:, 1] << 8 | q[:, 2] << 16
    return out.reshape(-1)


def apply(frame, style="", file=""):
    idx = frame[..., 0].astype(np.int32) << 16 | frame[..., 1].astype(np.int32) << 8 | frame[..., 2]
    px = table(style, file).take(idx)
    return np.dstack([(px >> s & 255).astype(np.uint8) for s in (0, 8, 16)])
