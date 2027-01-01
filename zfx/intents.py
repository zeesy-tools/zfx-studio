"""Intent presets: turn 'what kind of video is this' into a restrained plan."""
from .captions import load_words
from .core import ZfxError, probe, run

INTENTS = {
    "premium-interview": {"intensity": "low", "look": "soft", "caption": "clean", "camera": ["slow_push"], "cuts": ["dip"],
                          "extra": ["vignette"], "every": 14.0, "sfx": False},
    "energetic-reel": {"intensity": "high", "look": "vivid", "caption": "pop", "camera": ["punch_in", "shake", "punch_in"],
                       "cuts": ["whip", "zoom_blur", "flash"], "extra": ["progress_bar"], "every": 4.0, "sfx": True},
    "product-showcase": {"intensity": "medium", "look": "warm", "caption": "boxed", "camera": ["drift", "slow_push"],
                         "cuts": ["light_sweep", "wipe"], "extra": ["vignette"], "every": 6.0, "sfx": False},
    "travel": {"intensity": "medium", "look": "cinema", "caption": "clean", "camera": ["drift"],
               "cuts": ["light_sweep", "iris", "dip"], "extra": ["film_grain"], "every": 7.0, "sfx": False},
    "educational-explainer": {"intensity": "medium", "look": "cool", "caption": "karaoke", "camera": ["punch_in"],
                              "cuts": ["wipe"], "extra": ["progress_bar"], "every": 9.0, "sfx": True},
}


def scene_cuts(video):
    """Real cuts already in the footage, so transitions land on them."""
    p = run(["ffmpeg", "-i", str(video), "-an", "-vf", "scale=160:-2,select='gt(scene,0.32)',showinfo", "-f", "null", "-"])
    out = []
    for line in p.stderr.decode(errors="replace").splitlines():
        if "pts_time:" in line:
            out.append(float(line.split("pts_time:")[1].split()[0]))
    return out


def beats(dur, every, words, cuts):
    """Moments for emphasis: scene cuts, else sentence ends, else a steady rhythm."""
    marks = [t for t in cuts if 1.0 < t < dur - 1.0]
    if not marks and words:
        marks = [b["start"] for a, b in zip(words, words[1:]) if a["word"][-1] in ".?!۔؟" and 1.0 < b["start"] < dur - 1.0]
    if not marks:
        marks = [round(every * i, 2) for i in range(1, int(dur / every) + 1) if every * i < dur - 1.0]
    out = []
    for m in marks:
        if not out or m - out[-1] >= every * 0.6:
            out.append(round(m, 2))
    return out


def make_plan(video, intent, words=None, title=None, name=None, role=None, cta=None, aspect="9:16", intensity=None, seed=7):
    if intent not in INTENTS:
        raise ZfxError(f"Unknown intent {intent!r}. Use one of: {', '.join(INTENTS)}")
    p = INTENTS[intent]
    info = probe(video)
    dur = info["dur"]
    wl = load_words(words) if words else []
    plan = {"input": str(video), "aspect": aspect, "intensity": intensity or p["intensity"], "seed": seed, "sfx": p["sfx"], "effects": []}
    fx = plan["effects"]
    fx.append({"fx": "auto_correct"})
    fx.append({"fx": "look", "params": {"style": p["look"], "strength": 0.7}})
    fx += [{"fx": x} for x in p["extra"]]
    if words:
        plan["captions"] = {"words": str(words) if isinstance(words, str) else words, "style": p["caption"]}
    if title:
        fx.append({"fx": "title", "start": 0.1, "duration": min(2.8, dur * 0.4), "params": {"text": title}})
    if name:
        at = min(3.2, max(0.5, dur * 0.25))
        fx.append({"fx": "lower_third", "start": at, "duration": 3.5, "params": {"name": name, "role": role or ""}})
    if cta:
        fx.append({"fx": "cta", "start": max(0, dur - 2.6), "duration": 2.6, "params": {"text": cta}})
    cuts = scene_cuts(video)
    marks = beats(dur, p["every"], wl, cuts)
    for i, m in enumerate(marks):
        if cuts:
            name_ = p["cuts"][i % len(p["cuts"])]
            from .effects import REGISTRY
            d = REGISTRY[name_]["dur"]
            centred = name_ not in ("wipe", "iris", "flash")
            fx.append({"fx": name_, "start": max(0, m - d / 2 if centred else m)})
        else:  # one continuous shot: move the camera instead of faking transitions
            cam = p["camera"][i % len(p["camera"])]
            fx.append({"fx": cam, "start": m, **({"duration": p["every"] * 0.8} if cam in ("drift", "slow_push") else {})})
    if cuts:  # keep movement between the real cuts too
        step = p["every"]
        t, i = 1.2, 0
        while t < dur - 1.5:
            if all(abs(t - m) > 1.5 for m in marks):
                cam = p["camera"][i % len(p["camera"])]
                fx.append({"fx": cam, "start": round(t, 2), **({"duration": step * 0.8} if cam in ("drift", "slow_push") else {})})
                i += 1
            t += step
    if not marks:
        fx.append({"fx": p["camera"][0], "start": 0, "duration": dur})
    return plan
