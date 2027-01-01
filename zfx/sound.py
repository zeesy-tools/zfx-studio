"""Sound effects made with maths (no recordings, no downloads) and the final sound mix with music ducking."""
import math
import re
import wave
from functools import lru_cache
from pathlib import Path
import numpy as np
from .core import ZfxError, run

SR = 48000
TAU = 2 * math.pi


def _t(d):
    return np.arange(int(d * SR)) / SR


def _noise(d, seed=1):
    return np.random.default_rng(seed).standard_normal(int(d * SR))


def _sweep(f0, f1, d, curve=1.0):
    """Sine whose pitch glides from f0 to f1."""
    p = (_t(d) / d) ** curve
    return np.sin(TAU * np.cumsum(f0 * (f1 / f0) ** p) / SR)


def _band(x, fc, q=1.2, block=256):
    """Band-pass whose centre moves over time: overlapping windowed FFT blocks."""
    n = len(x)
    fc = np.broadcast_to(np.asarray(fc, float), (n,)) if np.ndim(fc) == 0 else np.interp(np.arange(n), np.linspace(0, n, len(fc)), fc)
    size, out = block * 4, np.zeros(n + block * 8)
    win = np.hanning(size)
    f = np.fft.rfftfreq(size, 1 / SR)
    x = np.concatenate([np.zeros(size), x, np.zeros(size)])
    y = np.zeros(len(x))
    for i in range(0, len(x) - size, block):
        c = fc[min(n - 1, max(0, i - size // 2))]
        g = np.exp(-0.5 * (np.log2(np.maximum(f, 1) / c) * q * 1.6) ** 2)
        y[i:i + size] += np.fft.irfft(np.fft.rfft(x[i:i + size] * win) * g, size) * win
    out = y[size:size + n]
    return out


def _tail(x, d=0.5, wet=0.25, seed=5):
    """Small room: convolution with decaying noise."""
    ir = _noise(d, seed) * np.exp(-_t(d) * 7 / d)
    n = len(x) + len(ir)
    w = np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)
    w *= np.abs(x).max() / (np.abs(w).max() + 1e-9)
    return np.concatenate([x, np.zeros(len(ir))]) + w * wet


def _ad(d, attack=0.003, decay=6.0):
    t = _t(d)
    return np.minimum(t / attack, 1) * np.exp(-t * decay / d)


def _bump(d, peak=0.5, sharp=2.0):
    p = _t(d) / d
    return np.where(p < peak, p / peak, (1 - p) / (1 - peak)) ** sharp


def whoosh(d=0.55, lo=300, hi=2600, seed=1):
    return _band(_noise(d, seed), np.concatenate([np.geomspace(lo, hi, 50), np.geomspace(hi, lo * 1.5, 50)])) * _bump(d, 0.5, 2.2)


def riser(d=1.6):
    return (_band(_noise(d, 3), np.geomspace(300, 7000, 80), 1.5) * 1.5 + 0.35 * _sweep(110, 880, d, 1.6)) * (_t(d) / d) ** 2.2


def boom():
    return _tail(_sweep(95, 34, 0.9, 0.5) * _ad(0.9, 0.004, 5) + 0.25 * _band(_noise(0.9, 7), 900) * _ad(0.9, 0.001, 40), 0.9, 0.2)


def impact():
    return _tail(_sweep(180, 48, 0.4, 0.4) * _ad(0.4, 0.001, 7) + 0.7 * _band(_noise(0.4, 9), 2400, 0.7) * _ad(0.4, 0.001, 22), 0.45, 0.25)


def pop(f=420):
    return _sweep(f, f * 2.3, 0.075, 0.6) * _ad(0.075, 0.002, 4.5)


def click():
    return _band(_noise(0.03, 11), 3200, 1.0) * _ad(0.03, 0.0005, 9) + 0.4 * _sweep(1700, 900, 0.03) * _ad(0.03, 0.0005, 9)


def bell(f=1318.5, d=0.9, parts=((1, 1), (2.76, 0.45), (5.4, 0.22), (8.93, 0.1))):
    t = _t(d)
    return sum(a * np.sin(TAU * f * r * t) * np.exp(-t * (4 + 2.5 * r) / d) for r, a in parts) * np.minimum(t / 0.002, 1)


def _seq(parts, d):
    out = np.zeros(int(d * SR))
    for at, x in parts:
        i = int(at * SR)
        n = min(len(x), len(out) - i)
        out[i:i + n] += x[:n]
    return out


def sparkle():
    r = np.random.default_rng(4)
    return _tail(_seq([(i * 0.055, bell(f, 0.35) * 0.7) for i, f in enumerate(r.permutation([2093, 2637, 3136, 3520, 4186, 4699]))], 0.8), 0.5, 0.3)


def success():
    return _seq([(0, bell(783.99, 0.5)), (0.11, bell(1046.5, 0.8))], 0.95)


def error():
    t = _t(0.16)
    b = np.tanh(3 * np.sin(TAU * 155 * t)) * _ad(0.16, 0.004, 3)
    return _seq([(0, b), (0.19, b)], 0.38)


def typing(n=7):
    r = np.random.default_rng(8)
    at, parts = 0.0, []
    for i in range(n):
        parts.append((at, (click() + 0.5 * _seq([(0.0, _band(_noise(0.03, 20 + i), 1300) * _ad(0.03, 0.001, 8))], 0.03)) * r.uniform(0.6, 1)))
        at += r.uniform(0.06, 0.12)
    return _seq(parts, at + 0.05)


def shutter():
    a = _band(_noise(0.05, 31), 2600, 0.8) * _ad(0.05, 0.001, 8)
    return _seq([(0, a), (0.075, a[::-1] * 0.5), (0.11, a * 0.9)], 0.19)


def glitch():
    r, parts, at = np.random.default_rng(13), [], 0.0
    for _ in range(8):
        d = r.uniform(0.015, 0.05)
        parts.append((at, np.sign(np.sin(TAU * r.choice([90, 220, 700, 1800, 3100]) * _t(d))) * r.uniform(0.3, 0.8)))
        at += d + r.uniform(0, 0.02)
    return _band(_seq(parts, at + 0.02), 1800, 0.5)


def marker():
    n = _band(_noise(0.42, 17), np.concatenate([np.geomspace(1500, 3400, 30), np.geomspace(3400, 1900, 30)]), 1.6)
    return n * _bump(0.42, 0.35, 0.8) * (0.75 + 0.25 * np.sin(TAU * 31 * _t(0.42)))


def coin():
    return _seq([(0, bell(2489, 0.3)), (0.07, bell(3322, 0.6))], 0.7)


def heartbeat():
    b = _sweep(70, 42, 0.16) * _ad(0.16, 0.008, 4)
    return _seq([(0, b), (0.24, b * 0.75)], 0.5)


def tape_stop():
    d = 0.8
    x = _sweep(420, 28, d, 1.4)
    return np.tanh(2 * (x + 0.4 * np.sign(x))) * (1 - _t(d) / d) ** 0.7


def page():
    return _band(_noise(0.32, 41), np.geomspace(5200, 1700, 30), 0.9) * _bump(0.32, 0.3, 1.2)


# name: (function, peak position in seconds, level in dB under full scale, what it suits)
SFX = {
    "whoosh": (whoosh, 0.27, -15, "Transitions, things flying in"),
    "whoosh_soft": (lambda: whoosh(0.8, 200, 1100, 2), 0.40, -20, "Slow pushes, calm edits"),
    "whip": (lambda: whoosh(0.26, 700, 6000, 3), 0.13, -15, "Whip pans, snap zooms"),
    "riser": (riser, 1.58, -19, "Build up just before a reveal"),
    "boom": (boom, 0.02, -11, "Deep hit on a big statement"),
    "impact": (impact, 0.01, -12, "Words slamming in, stamps"),
    "pop": (pop, 0.03, -16, "Stickers, bubbles, small cards"),
    "pop_low": (lambda: pop(240), 0.03, -16, "Second pop in a row"),
    "click": (click, 0.0, -17, "Buttons, toggles"),
    "ding": (lambda: bell(), 0.0, -19, "Notification, tip"),
    "success": (success, 0.11, -18, "Tick, approval"),
    "error": (error, 0.0, -20, "Cross, wrong answer"),
    "sparkle": (sparkle, 0.05, -20, "Jewellery, shine"),
    "coin": (coin, 0.07, -19, "Prices, savings"),
    "typing": (typing, 0.0, -19, "Typed text"),
    "shutter": (shutter, 0.0, -16, "Photo flash, freeze frame"),
    "glitch": (glitch, 0.05, -21, "Glitch cuts"),
    "marker": (marker, 0.1, -20, "Underlines, circles, doodles"),
    "page": (page, 0.1, -19, "Paper, cards, slides"),
    "heartbeat": (heartbeat, 0.0, -14, "Tension"),
    "tape_stop": (tape_stop, 0.0, -19, "Sudden stop, 'wait'"),
}


@lru_cache(maxsize=32)
def sfx(name):
    if name not in SFX:
        raise ZfxError(f"Unknown sound {name!r}. Use one of: {', '.join(SFX)}, or a path to an audio file you own")
    x = SFX[name][0]().astype(np.float32)
    n = min(len(x), int(0.004 * SR))
    x[-n:] *= np.linspace(1, 0, n)
    return x / (np.abs(x).max() + 1e-9)


@lru_cache(maxsize=16)
def _file(path):
    raw = run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]).stdout
    return np.frombuffer(raw, np.float32).copy()


def write_wav(path, x):
    x = np.atleast_2d(x.T).T
    with wave.open(str(path), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


# which sound an effect makes on its own; None means silent on purpose
BY_FX = {
    "flash": "shutter", "dip": None, "whip": "whip", "glitch": "glitch", "wipe": "page", "iris": "whoosh_soft", "light_sweep": "whoosh_soft",
    "punch_in": "whoosh_soft", "snap_zoom": "whip", "shake": "boom", "slow_push": None, "drift": None, "handheld": None,
    "title": "impact", "typewriter": "typing", "counter": "coin", "cta": "pop", "checklist": "success", "keyword_behind": "boom",
    "lower_third": "whoosh_soft", "circle": "marker", "arrow": "marker", "label": "click", "loupe": "pop", "sticker": "pop",
    "word_strike": "marker", "marker_write": "marker", "fire_word": "impact", "knockout_word": "impact", "led_board": "click",
    "news_print": "page", "headline_box": "impact", "headline_wall": "page", "poster_collage": "impact", "tape_label": "page",
    "todo_card": "success", "task_steps": "success", "toggle_card": "click", "message_stack": "ding", "comment_bar": "typing",
    "follow_tap": "click", "glass_graph": "success", "receipt": "page", "flip_countdown": "click", "stamp": "impact",
    "confetti_slam": "sparkle", "card_fan": "page", "card_storm": "page", "number_arc": "pop", "focus_lock": "click", "doodle": "marker",
    "progress_glitch": "glitch", "pill_clicks": "click", "ramp_panel": "riser", "before_after": "whoosh",
}
BY_CAT = {"transition": "whoosh", "scene": "whoosh_soft", "broll": "whoosh_soft"}


def events(effects, extra=(), auto=True, gap=0.3):
    """[(time, name or file, gain dB)] from the effects on screen plus the plan's own 'sounds'."""
    out = []
    for e in effects if auto else []:
        fx, cat = e["fx"], e["spec"]["cat"]
        name = e["spec"].get("sound") or (BY_FX[fx] if fx in BY_FX else BY_CAT.get(cat))
        if name:
            at = e["start"] + (e["dur"] / 2 if cat == "transition" else 0.12)
            out.append((at, name, 0.0))
    out.sort()
    thin, last = [], -9.0
    for ev in out:  # two automatic sounds on top of each other turn to mush
        if ev[0] - last >= gap:
            thin.append(ev)
            last = ev[0]
    for s in extra or []:
        if "at" not in s or not (s.get("name") or s.get("file")):
            raise ZfxError(f"Each item in 'sounds' needs 'at' and 'name' (or 'file'). Bad item: {s}")
        thin.append((float(s["at"]), s.get("file") or s["name"], float(s.get("gain", 0))))
    return thin


def track(evs, total, path):
    """Mix all sound effects into one stereo WAV. Returns False when there is nothing to play."""
    mix = np.zeros((int(total * SR) + 1, 2), np.float32)
    for k, (at, name, gain) in enumerate(evs):
        if name in SFX:
            x, peak, db = sfx(name), SFX[name][1], SFX[name][2]
        elif Path(name).expanduser().is_file():
            x, peak, db = _file(Path(name).expanduser()), 0.0, -12
        else:
            sfx(name)  # raises the helpful error
        i = int((at - peak) * SR)
        x = x[max(0, -i):]
        i = max(0, i)
        n = min(len(x), len(mix) - i)
        if n <= 0:
            continue
        pan = (0.0, -0.25, 0.25)[k % 3]  # slight width, never hard left or right
        g = 10 ** ((db + gain) / 20)
        mix[i:i + n, 0] += x[:n] * g * (1 - max(0, pan))
        mix[i:i + n, 1] += x[:n] * g * (1 + min(0, pan))
    if not evs or not np.abs(mix).max() > 0:
        return False
    write_wav(path, mix / max(1.0, float(np.abs(mix).max()) / 0.9))
    return True


VOICE = {
    "light": "highpass=f=70,afftdn=nr=8:nf=-35",
    "normal": "highpass=f=80,afftdn=nr=18:nf=-30,deesser=i=0.3,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=160:makeup=1.5,equalizer=f=3000:t=q:w=1.2:g=1.5",
    "strong": "highpass=f=90,afftdn=nr=24:nf=-28,anlmdn=s=0.0005,deesser=i=0.4,acompressor=threshold=-22dB:ratio=3:attack=6:release=180:makeup=2,equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1.2:g=2",
}


def voice_chain(level):
    if level in (None, False, "", "off"):
        return ""
    level = "normal" if level is True else level
    if level not in VOICE:
        raise ZfxError(f"voice must be off, {', '.join(VOICE)}")
    return VOICE[level]


def mix_args(plan, src, has_voice, sfx_wav, total, first=1):
    """ffmpeg inputs, filter graph and map for the sound of a finished video. `first` is the index of the next input."""
    ins, fc, tracks = [], [], []
    idx, norm = first, plan.get("normalize", True)
    music = plan.get("music")
    music = {"file": music} if isinstance(music, str) else music
    duck = bool(music) and has_voice and music.get("duck", True)
    if has_voice:
        ins += ["-i", str(src)]
        chain = ["aresample=48000", "aformat=channel_layouts=stereo", voice_chain(plan.get("voice")),
                 "loudnorm=I=-15:TP=-2:LRA=11,aresample=48000" if norm else "", f"volume={float(plan.get('voice_gain', 0))}dB", f"apad,atrim=0:{total:.4f}"]
        fc.append(f"[{idx}:a]{','.join(c for c in chain if c)}" + (",asplit[voice][key]" if duck else "[voice]"))
        tracks.append("[voice]")
        idx += 1
    if music:
        f = Path(str(music.get("file", ""))).expanduser()
        if not f.is_file():
            raise ZfxError(f"Music file not found: {f}. Give the path of a song you may use")
        ins += ["-stream_loop", "-1", "-ss", str(float(music.get("start", 0))), "-i", str(f)]
        fade = min(float(music.get("fade", 1.2)), total / 3)
        level = -14 if not has_voice else -20
        fc.append(f"[{idx}:a]atrim=0:{total:.4f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,"
                  f"loudnorm=I={level}:TP=-2:LRA=11,aresample=48000,volume={float(music.get('gain', 0 if not has_voice else -3))}dB,"
                  f"afade=t=in:d={fade * 0.4:.2f},afade=t=out:st={max(0, total - fade):.3f}:d={fade:.2f}[m0]")
        if duck:
            fc.append("[m0][key]sidechaincompress=threshold=0.03:ratio=6:attack=25:release=450:makeup=1[music]")
        tracks.append("[music]" if duck else "[m0]")
        idx += 1
    if sfx_wav:
        ins += ["-i", str(sfx_wav)]
        fc.append(f"[{idx}:a]volume={float(plan.get('sfx_gain', 0))}dB[fx]")
        tracks.append("[fx]")
    if not tracks:
        return [], "", []
    fc.append("".join(tracks) + f"amix=inputs={len(tracks)}:duration=longest:normalize=0,alimiter=limit=0.84:level=disabled,apad,atrim=0:{total:.4f}[a]")
    return ins, ";".join(fc), ["-map", "[a]", "-c:a", "aac", "-b:a", "192k"]


def level(video, target=-15.0):
    """Bring the finished mix to the usual social media loudness when it is off by more than 1.5 LU; peaks are held down. The picture is not touched."""
    err = run(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af", "ebur128", "-f", "null", "-"]).stderr.decode(errors="replace").split("Summary:")[-1]
    m = re.search(r"I:\s+(-?[\d.]+) LUFS", err)
    if not m or float(m[1]) < -45 or abs(target - float(m[1])) <= 1.5:
        return
    gain = min(12.0, target - float(m[1]))
    tmp = video.with_suffix(".level.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-c:v", "copy", "-af", f"volume={gain:.2f}dB,alimiter=limit=0.84:level=disabled,aresample=48000",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)])
    tmp.replace(video)
