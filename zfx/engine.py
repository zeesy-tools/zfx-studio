"""Renders a plan. Frames are streamed, output is built in chunks that are cached, so a stopped render resumes."""
import hashlib, json, shutil, subprocess, time
from pathlib import Path
import numpy as np
from . import __version__
from .core import (QUALITY, ZfxError, Framer, Segmenter, audio_envelope, face_track, file_key, object_path, out_size, probe, run)
from . import effects as FX
from .effects import ORDER, REGISTRY
from .captions import Captions, load_words
from .kit import free_side
from . import sound, text as T, themes, timeline as TL

LEVEL = {"low": 0.6, "medium": 1.0, "high": 1.4}
BUDGET = {"low": 1, "medium": 2, "high": 3}  # timed decorative elements allowed at once (captions and full-clip grades not counted)
EXCLUSIVE = {"camera", "transition", "background", "scene", "broll"}
PLAN_KEYS = {"input", "clips", "aspect", "intensity", "seed", "sfx", "sfx_gain", "sounds", "music", "mute", "voice", "voice_gain", "normalize", "captions",
             "speed", "freeze", "effects", "fit", "lang", "quality", "theme", "brand", "intent", "notes", "storyboard"}


def normalise(plan, clip):
    """Validate, fill defaults, and drop effects that would fight each other. Returns (effects, dropped)."""
    level = plan.get("intensity", "medium")
    if level not in LEVEL:
        raise ZfxError("intensity must be low, medium or high")
    bad = set(plan) - PLAN_KEYS
    if bad:
        raise ZfxError(f"Unknown plan field(s): {', '.join(sorted(bad))}. Allowed: {', '.join(sorted(PLAN_KEYS))}")
    theme = themes.resolve(plan)
    items, dropped = [], []
    for n, e in enumerate(plan.get("effects", [])):
        name = e.get("fx")
        if name not in REGISTRY:
            raise ZfxError(f"Unknown effect {name!r}. Run: zfx list")
        spec = REGISTRY[name]
        params = dict(spec["params"])
        bad = set(e.get("params", {})) - set(params)
        if bad:
            raise ZfxError(f"{name}: unknown parameter(s) {', '.join(sorted(bad))}. Allowed: {', '.join(params) or 'none'}")
        params.update(e.get("params", {}))
        themes.fill(params, e.get("params", {}), theme)
        start = float(e.get("start", 0))
        dur = float(e.get("duration", spec["dur"])) or (clip - start)
        if start < 0 or dur <= 0:
            raise ZfxError(f"{name}: start must be >= 0 and duration > 0")
        if start >= clip - 0.05:
            dropped.append((name, start, "starts after the video ends"))
            continue
        dur = min(dur, clip - start)
        items.append({"n": n, "fx": name, "spec": spec, "start": start, "end": start + dur, "dur": dur, "params": params})
    kept = []
    for e in items:
        spec, cat = e["spec"], e["spec"]["cat"]
        over = [k for k in kept if k["start"] < e["end"] - 1e-6 and e["start"] < k["end"] - 1e-6]
        why = None
        if any(k["fx"] == e["fx"] for k in over):
            why = "same effect already running"
        elif cat in EXCLUSIVE and e["fx"] != "handheld" and any(k["spec"]["cat"] == cat and k["fx"] != "handheld" and not (cat == "transition" and min(k["end"], e["end"]) - max(k["start"], e["start"]) < 0.08) for k in over):
            why = f"another {cat} effect is running"
        elif e["fx"] == "look" and any(k["fx"] == "look" for k in over):
            why = "another colour look is running"
        elif spec["zone"] and any(k["spec"]["zone"] == spec["zone"] for k in over):
            why = f"the {spec['zone']} area is already used"
        elif cat == "scene" and any(k["spec"]["cat"] == "broll" for k in over):
            why = "B-roll is on screen"
        elif cat == "callout" and e["params"].get("at") == "face" and any(k["spec"]["cat"] == "broll" for k in over):
            why = "B-roll hides the face"
        elif cat == "text" and any(k["spec"]["cat"] == "scene" for k in over):
            why = "a designed scene is on screen"
        elif cat in ("text", "callout", "overlay") and e["dur"] < clip - 0.1:
            busy = [k for k in over if k["spec"]["cat"] in ("text", "callout", "overlay") and k["dur"] < clip - 0.1]
            # worst simultaneous count, not just anything that touches the window
            peak = max([sum(k["start"] <= p < k["end"] for k in busy) for p in [e["start"]] + [k["start"] for k in busy if k["start"] > e["start"]]] or [0])
            if peak >= BUDGET[level]:
                why = f"too much on screen for {level} intensity"
        if why:
            dropped.append((e["fx"], e["start"], why))
        else:
            kept.append(e)
    kept.sort(key=lambda e: (ORDER.index(e["spec"]["cat"]), e["n"]))
    return kept, dropped


def _asset_keys(effects, plan):
    """Fingerprints of every file the plan points at, so a changed picture or song is never served from the cache."""
    vals = [v for e in effects for v in e["params"].values() if isinstance(v, str) and v]
    music = plan.get("music")
    vals += [music.get("file", "") if isinstance(music, dict) else music or "", plan.get("brand") if isinstance(plan.get("brand"), str) else ""]
    words = (plan.get("captions") or {}).get("words")
    vals.append(words if isinstance(words, str) else "")
    out = []
    for v in vals:
        if not v or len(v) > 1000 or "\n" in v:
            continue
        f = Path(v).expanduser()
        try:
            if f.is_file():
                out.append(file_key(f))
            elif f.is_dir() and v not in (".", "/"):
                out += [file_key(x) for x in sorted(f.iterdir())[:200] if x.is_file()]
        except OSError:
            continue
    return out


class Ctx:
    def __init__(self, **kw):
        self.__dict__.update(kw)


# Cards that would sit on the face in a close, wide shot: they are laid out in the empty strip beside it
BESIDE = set("""message_stack tier_list task_steps todo_card toggle_card bar_chart poll_card review_card quote_card process_line versus receipt
headline_box headline_wall wave_trim phone_fan select_resize broll""".split())


def strip_for(e, anchor, W, H):
    if e["fx"] not in BESIDE or anchor is None or W < H * 1.3 or e["params"].get("track") or e["params"].get("layout", "card") != "card":
        return None
    if e["params"].get("at") != e["spec"]["params"].get("at"):  # the user chose the place
        return None
    x0, x1 = free_side(W, anchor)
    return (x0, x1) if x1 - x0 >= W * 0.26 else None


def render(plan, out, cache=None, quality=None, chunk_s=4.0, stills=None, log=lambda *_: None):
    t0 = time.time()
    out = Path(out)
    video = plan.get("input")
    if plan.get("clips"):
        from .media import assemble
        video, _ = assemble(plan["clips"], plan.get("aspect", "9:16"), Path(cache or out.parent / ".zfx-cache"), plan.get("fit", "auto"))
    if not video:
        raise ZfxError("Plan needs an 'input' video path (or a 'clips' list)")
    if out.resolve() == Path(video).resolve():
        raise ZfxError("Output must not be the input file")
    cache = Path(cache or out.parent / ".zfx-cache")
    cache.mkdir(parents=True, exist_ok=True)
    quality = quality or plan.get("quality", "final")
    aspect = plan.get("aspect", "9:16")
    W, H = out_size(aspect, quality)
    _, qfps, crf, preset = QUALITY[quality]
    info = probe(video)
    mapping = lambda t: t
    src = video
    if plan.get("speed") or plan.get("freeze"):
        src, mapping = TL.retime(video, plan.get("speed"), plan.get("freeze"), cache)
        info = probe(src)
    fps = min(qfps, max(12, round(info["fps"])))
    clip = info["dur"]
    effects = []
    for e in plan.get("effects", []):  # plan times refer to the original clip
        e = dict(e)
        if "start" in e:
            a = float(e["start"])
            e["start"] = mapping(a)
            if e.get("duration"):
                e["duration"] = mapping(a + float(e["duration"])) - mapping(a)
        effects.append(e)
    effects, dropped = normalise({**plan, "effects": effects}, clip)
    nframes = max(1, int(round(clip * fps)))
    rows = face_track(src, cache)
    framer = Framer(info, W, H, rows, plan.get("fit", "auto"))
    theme = themes.resolve(plan)
    T.use_font(theme["font"])
    env, onsets = audio_envelope(src, fps, clip)
    if len(env) < nframes:
        env = np.pad(env, (0, nframes - len(env)))
    caps = None
    if plan.get("captions"):
        cfg = {"style": theme["caption"], **plan["captions"]}
        if theme["chosen"]:
            cfg = {"color": theme["text"], "highlight": theme["highlight"], "dark": theme["dark"], **cfg}
        cfg["words"] = [{**w, "start": mapping(w["start"]), "end": mapping(w["end"])} for w in load_words(cfg.get("words"))]
        caps = Captions(cfg, W, H, framer.track, plan.get("lang", "ur"))
    seed = int(plan.get("seed", 7))
    k = LEVEL[plan.get("intensity", "medium")]
    seg = Segmenter()
    warnings = set()
    held = {}
    for e in effects:
        if "held" in e["spec"]["needs"]:
            t = max(0.0, e["start"] - 1.5 / fps)
            held[e["n"]] = next(framer.read(src, fps, t, 1), None)
    states = {}
    stills_cache = []

    def thumbs():  # still frames from this video, used when an effect needs pictures and none were given
        if not stills_cache:
            from PIL import Image
            for k in range(9):
                fr = next(framer.read(src, fps, max(0.0, clip * (k + 0.5) / 9 - 1 / fps), 1), None)
                if fr is not None:
                    stills_cache.append(Image.fromarray(fr))
            if not stills_cache:
                raise ZfxError("Could not read pictures from the video")
        return stills_cache

    def placement(e):
        """Median face while the effect runs, and the full height range the face covers: both identical in every chunk."""
        ts = np.linspace(e["start"], e["end"], 9)
        boxes = np.array([framer.track.at(t) for t in ts]) if framer.track else None
        if boxes is None:
            return None, None
        return [float(v) for v in np.median(boxes, 0)], (float((boxes[:, 1] - boxes[:, 3] * 0.25).min()), float((boxes[:, 1] + boxes[:, 3] * 1.1).max()))

    places = {e["n"]: placement(e) for e in effects}
    beside = {e["n"]: strip_for(e, places[e["n"]][0], W, H) for e in effects}
    trails = {}

    def path_of(e):
        """Tracked position over time for effects with track=True; worked out once for the whole effect."""
        if not e["params"].get("track") or e["params"].get("at") in (None, "face"):
            return None
        if e["n"] not in trails:
            at = FX.xy(Ctx(W=W, H=H, face=None), e["params"]["at"])
            d = object_path(src, framer, fps, e["start"], e["end"], at, float(e["params"].get("size", 0.18)) * min(W, H), cache)
            tx, pts = np.array(d["t"]), np.array(d["xy"])
            trails[e["n"]] = lambda t: (float(np.interp(t, tx, pts[:, 0])), float(np.interp(t, tx, pts[:, 1])))
        return trails[e["n"]]

    def moved(M, pt):
        return (M[0, 0] * pt[0] + M[0, 1] * pt[1] + M[0, 2], M[1, 0] * pt[0] + M[1, 1] * pt[1] + M[1, 2])

    def draw(frame, i, only=None):
        t = i / fps
        face = framer.track.at(t)
        box = {}

        def mask():
            if "m" not in box:
                box["m"] = seg(src_frame)
            return box["m"]

        src_frame = frame.copy()
        moves = []  # camera moves so far in this frame: they carry the face and tracked points with them
        colour = [e for e in effects if e["spec"]["cat"] == "color" and e["fx"] in ("look", "lut") and e["start"] - 1e-6 <= t < e["end"] - 1e-6]
        for e in effects:
            if not e["start"] - 1e-6 <= t < e["end"] - 1e-6 or only and e is not only:
                continue
            def make(e, face=face):
                track_ = path_of(e)
                if track_ and moves:
                    at_ = track_
                    def track_(tt):
                        pt = at_(tt)
                        for M in moves:
                            pt = moved(M, pt)
                        return pt
                anchor, span = places[e["n"]]
                return Ctx(t=t, lt=t - e["start"], p=min(1.0, max(0.0, (t - e["start"]) / max(e["dur"] - 1 / fps, 1 / fps))), dur=e["dur"],
                           clip=clip, k=k, params=e["params"], W=W, H=H, face=face, anchor=anchor, span=span, path=track_, mask=mask, env=env, i=i,
                           rng=np.random.default_rng([seed, e["n"], i if e["fx"] in ("film_grain", "glitch") else 0]),
                           held=held.get(e["n"]), state=states.setdefault(e["n"], {}), lang=plan.get("lang", "ur"),
                           warn=warnings.add, thumbs=thumbs, fps=fps, theme=theme, grade=grade)

            def grade(pic):  # B-roll gets the same colour look as the main footage
                for g in colour:
                    pic = g["spec"]["fn"](pic, make(g))
                return pic

            FX.CAMERA.clear()
            ctx, strip = make(e), beside.get(e["n"])
            if strip:  # drawn as if the empty strip beside the face were the whole frame
                x0, x1 = strip
                part = Ctx(**{**ctx.__dict__, "W": x1 - x0, "face": None, "anchor": None, "span": None, "mask": lambda: None if mask() is None else mask()[:, x0:x1]})
                frame[:, x0:x1] = e["spec"]["fn"](np.ascontiguousarray(frame[:, x0:x1]), part)
            else:
                frame = e["spec"]["fn"](frame, ctx)
            if e["spec"]["cat"] in ("camera", "transition"):
                src_frame = frame.copy()
                box.pop("m", None)
            if e["spec"]["cat"] == "camera" and FX.CAMERA:
                M = FX.CAMERA[-1]
                moves.append(M)
                if face:
                    (x, y), z = moved(M, face[:2]), float(np.hypot(M[0, 0], M[1, 0]))
                    face = [x, y, face[2] * z, face[3] * z]
        if caps and not only:
            frame = caps(frame, t)
        return frame

    def footprint(e):
        """Rows an effect really covers, measured by drawing it once or twice, so captions can go round it."""
        rows_ = np.zeros(H, bool)
        for q in (0.45, 0.8):
            i = min(nframes - 1, int((e["start"] + e["dur"] * q) * fps))
            base = next(framer.read(src, fps, i / fps, 1), None)
            if base is None:
                return None
            diff = np.abs(draw(base.copy(), i, e).astype(np.int16) - base).max(2) > 40
            if diff.mean() > 0.45:
                return None
            rows_ |= diff.mean(1) > 0.03
        ys = np.flatnonzero(rows_)
        return (e["start"], e["end"], int(ys[0]), int(ys[-1])) if len(ys) and ys[-1] - ys[0] < H * 0.7 else None

    if caps:
        shown = [e for e in effects if e["spec"]["cat"] in ("scene", "text", "overlay", "callout") and e["dur"] < clip - 0.1]
        if stills:  # only the graphics near the wanted pictures matter
            shown = [e for e in shown if any(e["start"] - 3 < mapping(s) < e["end"] + 3 for s in stills)]
        found = {e["n"]: footprint(e) for e in shown}
        caps.blocks = [b for b in found.values() if b]
        caps.avoid = [(e["start"], e["end"], e["spec"]["area"]) for e in effects if e["spec"].get("area") and e["dur"] < clip - 0.1 and not found.get(e["n"])]
        states.clear()
        seg.prev = None
        warnings.clear()

    if stills:
        from PIL import Image
        paths = []
        for s in stills:
            i = min(nframes - 1, max(0, int(mapping(s) * fps)))
            fr = next(framer.read(src, fps, i / fps, 1), None)
            if fr is None:
                raise ZfxError(f"No frame at {s}s")
            out.parent.mkdir(parents=True, exist_ok=True)
            p = out.parent / f"{out.stem}-{s:g}s.png"
            Image.fromarray(draw(fr, i)).save(p)
            paths.append(str(p))
        return {"stills": paths, "dropped": dropped, "warnings": sorted(warnings)}

    # ---- chunked render: each chunk is cached under a key covering everything that changes its pixels
    assets = _asset_keys(effects, plan)
    code = "".join(file_key(f) for f in sorted(Path(__file__).parent.glob("*.py")))
    key = hashlib.sha1(json.dumps([__version__, code, plan, quality, file_key(video), assets, chunk_s], sort_keys=True, default=str).encode()).hexdigest()[:16]
    work = cache / f"render-{key}"
    work.mkdir(exist_ok=True)
    per = max(1, int(round(chunk_s * fps)))
    parts, reused = [], 0
    for c0 in range(0, nframes, per):
        n = min(per, nframes - c0)
        part = work / f"{c0:07d}.mp4"
        parts.append(part)
        if part.is_file():
            reused += 1
            continue
        tmp = work / f"{c0:07d}.tmp.mp4"
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                                "-pix_fmt", "yuv420p", str(tmp)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            got, last = 0, None
            states.clear()  # a resumed chunk must look the same as a first-run chunk
            seg.prev = None
            for j, fr in enumerate(framer.read(src, fps, c0 / fps, n)):
                last = fr
                enc.stdin.write(draw(fr.copy(), c0 + j).tobytes())
                got += 1
            if last is None:
                last = np.zeros((H, W, 3), np.uint8)
            for j in range(got, n):
                enc.stdin.write(draw(last.copy(), c0 + j).tobytes())
            enc.stdin.close()
            if enc.wait():
                raise ZfxError("ffmpeg encode failed: " + enc.stderr.read().decode(errors="replace")[-400:])
            enc.stderr.close()
        finally:
            if enc.poll() is None:
                enc.kill()
        tmp.replace(part)
        log(f"chunk {len(parts)}/{-(-nframes // per)}")

    # ---- audio
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    total = nframes / fps
    extra = [{**x, "at": mapping(float(x["at"]))} if "at" in x else x for x in plan.get("sounds", [])]
    evs = sound.events(effects, extra, auto=bool(plan.get("sfx")))
    wav = work / "sfx.wav"
    has_fx = bool(evs) and sound.track(evs, total, wav)
    ins, graph, maps = sound.mix_args(plan, src, info["audio"] and not plan.get("mute"), wav if has_fx else None, total)
    tmp_out = work / "final.tmp.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), *ins]
    cmd += (["-filter_complex", graph] if graph else []) + ["-map", "0:v", *maps]
    run(cmd + ["-c:v", "copy", "-movflags", "+faststart", str(tmp_out)])
    out.parent.mkdir(parents=True, exist_ok=True)
    if graph and plan.get("normalize", True):
        sound.level(tmp_out)
    shutil.move(str(tmp_out), out)
    face_over = None
    if caps and caps.boxes:
        hit = 0
        for t, x, y, w, h in caps.boxes:
            f = framer.track.at(t)
            if f and x < f[0] + f[2] and f[0] < x + w and y < f[1] + f[3] and f[1] < y + h:
                hit += 1
        face_over = round(hit / len(caps.boxes), 3)
    report = {"output": str(out), "size": [W, H], "fps": fps, "duration": round(total, 3), "frames": nframes,
              "chunks": len(parts), "chunks_reused": reused, "seconds": round(time.time() - t0, 2),
              "effects": [e["fx"] for e in effects], "sounds": len(evs), "reframe": framer.fit, "dropped": dropped, "warnings": sorted(warnings),
              "caption_frames_over_face": face_over, "face_found": bool(rows)}
    out.with_suffix(".report.json").write_text(json.dumps(report, indent=1))
    return report
