"""Find the beat of a song with numpy only: tempo, beat times, probable bar starts and how loud each part is."""
import numpy as np
from .core import ZfxError, run

RATE, HOP, WIN = 22050, 256, 1024
FPS = RATE / HOP


def _onsets(a):
    """How much new sound starts in every frame: over all pitches, and for the bass alone."""
    n = 1 + (len(a) - WIN) // HOP
    edges = np.unique(np.round(np.geomspace(2, WIN // 2, 41)).astype(int))
    window, out = np.hanning(WIN).astype(np.float32), []
    for s in range(0, n, 2048):  # in pieces, so a long song needs little memory
        idx = np.arange(s, min(n, s + 2048))[:, None] * HOP + np.arange(WIN)
        mag = np.abs(np.fft.rfft(a[idx] * window, axis=1)).astype(np.float32)
        out.append(np.add.reduceat(mag, edges[:-1], axis=1) / np.diff(edges))
    rise = np.maximum(0, np.diff(np.log1p(20 * np.concatenate(out)), axis=0, prepend=0))
    rise[0] = 0
    return rise.mean(1), rise[:, edges[:-1] * RATE / WIN < 160].mean(1)


def _even_out(x, span):
    """Remove the slow rise and fall, so a quiet verse counts as much as a loud chorus."""
    k = np.ones(span) / span
    y = np.maximum(0, x - np.convolve(x, k, "same"))
    return y / (np.sqrt(np.convolve(y * y, k, "same")) + 0.15 * y.std() + 1e-9)


def _period(x):
    """Frames between beats: the spacing at which the song repeats itself best, with a mild preference for about 120 a minute."""
    size = 2 ** int(np.ceil(np.log2(2 * len(x))))
    auto = np.fft.irfft(np.abs(np.fft.rfft(x - x.mean(), size)) ** 2)[:len(x)]
    lags = np.arange(int(FPS * 60 / 200), min(int(FPS * 60 / 50), len(x) // 2))
    if len(lags) < 3:
        raise ZfxError("The song is too short to find a beat")
    pull = np.exp(-0.5 * (np.log2(60 * FPS / lags / 120) / 0.9) ** 2)
    i = int(np.argmax(auto[lags] * pull))
    lag = float(lags[i])
    if 0 < i < len(lags) - 1:  # between two frames
        a, b, c = auto[lags[i] - 1:lags[i] + 2]
        lag += float(np.clip(0.5 * (a - c) / (a - 2 * b + c - 1e-9), -0.5, 0.5))
    return lag


def _follow(x, period, tight=100.0):
    """The chain of beats that lands on the strongest starts while keeping the spacing steady."""
    back = np.arange(int(round(period / 2)), int(round(period * 2)) + 1)
    cost = -tight * np.log(back / period) ** 2
    total, came = x.copy(), np.full(len(x), -1)
    for t in range(back[0], len(x)):
        ok = back <= t
        s = total[t - back[ok]] + cost[ok]
        j = int(np.argmax(s))
        total[t] += s[j]
        came[t] = t - back[ok][j]
    tail = max(0, len(x) - int(period * 1.5))
    t, out = tail + int(np.argmax(total[tail:])), []
    while t >= 0:
        out.append(t)
        t = came[t]
    return np.array(out[::-1])


def listen(song):
    """{tempo, beats, bars, loud, steady, duration}. bars: index of beats that probably start a bar of four. loud: 0 to 1 for each beat."""
    a = np.frombuffer(run(["ffmpeg", "-v", "error", "-i", str(song), "-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]).stdout, np.float32)
    if len(a) < RATE * 4:
        raise ZfxError("The song must be at least 4 seconds long")
    if np.abs(a).max() < 1e-3:
        raise ZfxError("The song file is silent")
    full, bass = _onsets(a)
    x = _even_out(full, int(FPS * 4))
    period = _period(x)
    at = _follow(x, period)
    near = lambda v: np.array([v[max(0, t - 2):t + 3].max() for t in at])
    low = near(_even_out(bass, int(FPS * 4))) + 0.5 * near(x)
    bar = int(np.argmax([low[k::4].mean() for k in range(4)])) if len(at) >= 8 else 0
    times = (at * HOP + WIN / 2) / RATE
    ends = np.append(times[1:], times[-1] + period / FPS)
    rms = np.array([np.sqrt(np.mean(a[int(s * RATE):max(int(s * RATE) + 1, int(e * RATE))] ** 2)) if s * RATE < len(a) else 0.0 for s, e in zip(times, ends)])
    smooth = np.convolve(np.pad(rms, 2, mode="edge"), np.ones(5) / 5, "valid")
    half = np.array([x[max(0, t - 2):t + 3].max() for t in np.clip(at + int(period / 2), 0, len(x) - 1)])
    return {"tempo": round(60 * FPS / float(np.median(np.diff(at))) if len(at) > 2 else 60 * FPS / period, 1), "beats": [round(float(t), 3) for t in times],
            "bars": list(range(bar, len(at), 4)), "loud": [round(float(v), 3) for v in np.clip(smooth / (np.percentile(smooth, 95) + 1e-9), 0, 1)],
            "steady": bool(near(x).mean() > 1.3 * half.mean()), "duration": round(len(a) / RATE, 2)}


def best_part(song, length):
    """Index of the bar start from which `length` seconds are loudest and where the song lifts early in the part."""
    b, loud = np.array(song["beats"]), np.array(song["loud"])
    fits = [i for i in song["bars"] if b[i] + length <= song["duration"]] or song["bars"][:1]

    def score(i):
        j = int(np.searchsorted(b, b[i] + length))
        part = loud[i:j]
        lift = max([float(part[k:k + 8].mean() - part[max(0, k - 8):k].mean()) for k in range(4, max(5, len(part) // 2), 4)] or [0.0]) if len(part) > 12 else 0.0
        return float(part.mean()) + 0.6 * lift
    return max(fits, key=score)
