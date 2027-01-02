"""A music montage: the best moments of many clips, cut on the beat of a song."""
import hashlib
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from . import engine, home
from .beats import best_part, listen
from .core import ASPECTS, ZfxError, even, file_key, probe, read_frames, run
from .director import STYLES, next_theme, sheet, stamp, tidy, write_plan
from .effects import REGISTRY
from .intents import scene_cuts
from .media import PICTURES, VIDEOS, listing, open_picture

PACE = {"calm": (8, 4), "normal": (4, 2), "fast": (2, 1)}  # beats for each shot in the quiet and in the loud parts
SEEN = 4  # looks per second while judging a clip


def gather(sources):
    files = []
    for s in sources:
        p = Path(s).expanduser()
        if p.is_dir():
            files += listing(p)
        elif p.suffix.lower() in PICTURES + VIDEOS and p.is_file():
            files.append(p)
        else:
            raise ZfxError(f"Not a clip, picture or folder: {s}")
    files = list(dict.fromkeys(f.resolve() for f in files))
    if not files:
        raise ZfxError("No clips or pictures found")
    return files


def rhythm(song, start, length, pace):
    """Shot edges in seconds from the start of the part. Louder bars get shorter shots; the last shot is held."""
    b, loud = np.array(song["beats"]), np.array(song["loud"])
    i, last = start, int(np.searchsorted(b, b[start] + length + 0.05)) - 1
    typical, edges, beat = float(np.median(loud[start:last + 1])), [0.0], 60 / song["tempo"]
    while i < last:
        quiet, strong = PACE[pace]
        n = strong if loud[i:i + 4].mean() >= typical else quiet
        while n * beat < 0.45:  # shorter than this nobody sees the picture
            n *= 2
        while n > 1 and n * beat > 5.0:
            n //= 2
        if last - i < n * 2:  # no crumb at the end
            n = last - i
        i += n
        edges.append(float(b[i] - b[start]))
    if len(edges) < 3:
        raise ZfxError("The part of the song is too short for a montage. Use a longer --length")
    return [round(e * 30) / 30 for e in edges]


def judge(path, cache):
    """Sharpness, light and movement several times a second, and the cuts already inside the clip. Kept on disk."""
    f = Path(cache) / f"judge-{file_key(path)}.json"
    if f.is_file():
        return json.loads(f.read_text())
    info = probe(path)
    w, h = (320, even(320 * info["h"] / info["w"])) if info["w"] >= info["h"] else (even(320 * info["w"] / info["h"]), 320)
    rows, before = [], None
    for fr in read_frames(path, w, h, SEEN, vf=f"scale={w}:{h}"):
        g = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY)
        rows.append([float(cv2.Laplacian(g, cv2.CV_32F).var()), float(g.mean()), float(cv2.absdiff(g, before).mean()) if before is not None else 0.0])
        before = g
    out = {"dur": info["dur"], "rows": rows, "cuts": [c for c in scene_cuts(path) if 0.1 < c < info["dur"] - 0.1]}
    f.write_text(json.dumps(out))
    return out


def worth(rows, typical):
    """One number for every look: sharp and well lit, with some movement but no shake."""
    r = np.array(rows, float)
    sharp = np.clip(np.log2((r[:, 0] + 1) / (typical + 1)), -2, 1)
    light = np.where((r[:, 1] > 45) & (r[:, 1] < 205), 0.0, -1.0)
    move = np.interp(r[:, 2], [0, 2, 8, 20, 40], [-0.3, 0.2, 0.4, 0, -1.2])
    return sharp + light + move


def choose(lengths, clips):
    """A different moment for every shot. Clips take turns in their own order, so neighbours never come from one clip while there is a choice."""
    used, turns, shots = {c["file"]: [] for c in clips}, {c["file"]: 0 for c in clips}, []

    def best(c, need):
        if c["picture"]:
            return None if used[c["file"]] else (0.0, 0.0)
        top, edges = None, [0.0, *c["cuts"], c["dur"]]
        for a in np.arange(0, c["dur"] - need + 1e-6, 1 / SEEN):
            z = a + need
            if any(a - 0.1 < e < z + 0.1 for e in edges[1:-1]) or any(a < y + 0.3 and x - 0.3 < z for x, y in used[c["file"]]):
                continue
            v = c["worth"][int(a * SEEN):max(int(a * SEEN) + 1, int(np.ceil(z * SEEN)))]
            s = float(np.mean(v) + 0.5 * np.min(v)) if len(v) else -9.0
            if top is None or s > top[0]:
                top = (s, float(a))
        return top

    for k, need in enumerate(lengths):
        open_ = [(c, best(c, need)) for c in clips]
        open_ = [(c, b) for c, b in open_ if b]
        if len(open_) > 1 and shots:
            open_ = [(c, b) for c, b in open_ if c["file"] != shots[-1]["file"]]
        if not open_:
            break
        if k == 0:  # the first picture decides whether anyone stays
            c, b = max(open_, key=lambda x: (not x[0]["picture"], x[1][0]))  # a moving one, if there is any
        else:
            c, b = min(open_, key=lambda x: turns[x[0]["file"]])  # ties keep the order of the clips
        turns[c["file"]] += 1
        used[c["file"]].append((b[1], b[1] + need))
        shots.append({"file": c["file"], "start": round(b[1], 3), "length": need, "picture": c["picture"]})
    return shots


def moving_picture(path, need, aspect, cache):
    """A photo as a short clip; the camera move is added by the plan."""
    W, H = ASPECTS[aspect]
    out = Path(cache) / f"photo-{hashlib.sha1(f'{file_key(path)}{need:.3f}{aspect}'.encode()).hexdigest()[:12]}.mp4"
    if not out.is_file():
        im = open_picture(path)
        k = min(1.0, 1.25 * max(W / im.width, H / im.height))  # large enough to move in, never larger than it was
        im = im.resize((even(im.width * k), even(im.height * k)), Image.LANCZOS)
        png = out.with_suffix(".png")
        im.save(png)
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", str(png), "-t", f"{need + 0.3:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", str(out)])
        png.unlink()
    return str(out)


def montage(sources, music, out_dir, length=30.0, pace="normal", start=None, aspect="9:16", style=None, theme=None, brand=None, title=None, cta=None, keep_sound=False, seed=7, log=print):
    """Clips and a song to a plan and a picture of every shot. Stops before rendering."""
    if pace not in PACE:
        raise ZfxError(f"pace must be one of {', '.join(PACE)}")
    if style and style not in STYLES:
        raise ZfxError(f"style must be one of {', '.join(STYLES)}")
    if not 5 <= length <= 180:
        raise ZfxError("--length must be between 5 and 180 seconds")
    music = Path(music).expanduser()
    if not music.is_file():
        raise ZfxError(f"Music file not found: {music}")
    files, out, notes = gather(sources), Path(out_dir), []
    cache = out / ".zfx-cache"
    cache.mkdir(parents=True, exist_ok=True)

    log("1/4 Listening to the song")
    song = listen(music)
    if start is not None:
        if not 0 <= start < song["duration"] - 5:
            raise ZfxError(f"--start must be between 0 and {song['duration'] - 5:.0f}")
        first = int(np.argmin(np.abs(np.array(song["beats"]) - start)))
    else:
        first = best_part(song, min(length, song["duration"] - 1))
    edges = rhythm(song, first, min(length, song["duration"] - song["beats"][first]), pace)
    if not song["steady"]:
        notes.append("The song has no clear beat, so the cuts only follow its probable rhythm. Listen before approving")

    clips = []
    for i, f in enumerate(files, 1):
        log(f"2/4 Looking at clip {i} of {len(files)}")
        pic = f.suffix.lower() in PICTURES
        clips.append({"file": str(f), "picture": pic, **({"dur": 0, "cuts": []} if pic else judge(f, cache))})
    sharp = [r[0] for c in clips if not c["picture"] for r in c["rows"]]
    for c in clips:
        if not c["picture"]:
            c["worth"] = worth(c["rows"], float(np.median(sharp))) if c["rows"] else np.array([])
    shots = choose([b - a for a, b in zip(edges, edges[1:])], clips)
    if not shots:
        raise ZfxError("The clips are too short for this rhythm. Use --pace fast or longer clips")
    if len(shots) < len(edges) - 1:
        notes.append(f"Not enough different footage for {edges[-1]:.0f} s: the montage ends after {edges[len(shots)]:.0f} s. Add clips or use --pace calm with long clips")
        edges = edges[:len(shots) + 1]
    small = [Path(s["file"]).name for s in shots if s["picture"] and min(open_picture(s["file"]).size) < 720]
    if small:
        notes.append("Small photos that will look soft: " + ", ".join(small))
    missing = [Path(c["file"]).name for c in clips if c["file"] not in {s["file"] for s in shots}]
    if missing:
        notes.append("Not used: " + ", ".join(missing[:15]))

    log("3/4 Choosing the edit")
    dur, style = edges[-1], style or ("travel" if pace == "calm" else "energetic" if pace == "fast" else "launch")
    beats, loud = np.array(song["beats"]) - song["beats"][first], np.array(song["loud"])
    lift = lambda t: float(loud[(beats >= t - 0.05) & (beats < t + 2.5)].mean() - loud[(beats < t - 0.05) & (beats >= t - 2.5)].mean())
    marks, big = [], sorted(edges[1:-1], key=lift, reverse=True)
    for t in big:  # a designed transition where the song lifts; every other cut stays a clean cut on the beat
        if len(marks) < max(1, dur / 7) and all(abs(t - m) >= 4 for m in marks):
            marks.append(t)
    facts = {"duration": dur, "cuts": sorted(marks), "moments": [], "loud": [], "face": False, "style": style}
    plan = write_plan(clips[0]["file"], [], facts, aspect, style, next_theme(style, theme, brand), brand, title, cta=cta, music=music, seed=seed)
    pairs = [(e, w.replace("real cut in the footage", "the song lifts here")) for e, w in zip(plan["effects"], plan["storyboard"]) if REGISTRY[e["fx"]]["cat"] != "camera"]
    for e, _ in pairs:
        if e["fx"] == "hook_title" and len(title) <= 24 and e["params"].get("style") != "one_word":  # no captions below it, so it may be large
            e["params"]["size"] = 150
    cams = [c for c in STYLES[style]["camera"] if c != "parallax"]
    for i, (s, a, b) in enumerate(zip(shots, edges, edges[1:])):
        if s["picture"] or (b - a > 1.4 and i % 3 == 1):
            cam = ("slow_push", "pull_out")[i % 2] if s["picture"] else cams[i % len(cams)]
            pairs.append(({"fx": cam, "start": round(a, 3), "duration": round(b - a, 3)}, "a photo needs movement" if s["picture"] else "gives a longer shot movement"))
    plan["effects"], plan["storyboard"] = [p[0] for p in pairs], [p[1] for p in pairs]
    plan.pop("input")
    plan["clips"] = [{"file": moving_picture(s["file"], s["length"], aspect, cache), "start": 0, "end": round(s["length"], 4)} if s["picture"]
                     else {"file": s["file"], "start": s["start"], "end": round(s["start"] + s["length"], 4)} for s in shots]
    plan["music"]["start"] = song["beats"][first]
    if keep_sound:
        plan["voice_gain"], plan["music"]["duck"], plan["music"]["gain"] = -13, False, 6
    else:
        plan["mute"] = True
    plan = tidy(plan, dur)
    if notes:
        plan["notes"] = ". ".join(notes)
    pf = out / "plan.json"
    pf.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")

    log("4/4 Drawing every shot")
    board = out / "storyboard"
    board.mkdir(exist_ok=True)
    times = [round(a + (b - a) * 0.6, 2) for a, b in zip(edges, edges[1:])]
    res = engine.render(plan, board / "frame.mp4", cache=cache, quality="draft", stills=times[:48])
    sheet([(p, f"{i}. {stamp(a)}") for i, (p, a) in enumerate(zip(res["stills"], edges), 1)], board / "storyboard.png")
    rows = ["| Shot | Time | Clip | From | On top |", "|---|---|---|---|---|"]
    for i, (s, a, b) in enumerate(zip(shots, edges, edges[1:]), 1):
        top = ", ".join(e["fx"] for e in plan["effects"] if "start" in e and a - 0.3 <= e["start"] < b - 0.3)
        rows.append(f"| {i} | {stamp(a)}-{stamp(b)} | {Path(s['file']).name.replace('|', '/')} | {'photo' if s['picture'] else stamp(s['start'])} | {top} |")
    (board / "storyboard.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return {"length": round(dur, 2), "shots": len(shots), "clips_used": len({s["file"] for s in shots}), "style": style, "theme": plan["theme"],
            "song": {"tempo": song["tempo"], "starts_at": song["beats"][first], "clear_beat": song["steady"]}, "plan": str(pf),
            "storyboard": {"sheet": str(board / "storyboard.png"), "table": str(board / "storyboard.md")}, "dropped": res["dropped"], "warnings": res["warnings"], "notes": notes,
            "you": {"profile": home.profile(), "rules": home.rules(), "last_videos": home.history()[-3:]},
            "next": f"Show the sheet and wait for a yes. Then: zfx render {pf} {out / 'final.mp4'}"}
