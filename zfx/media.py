"""Extra footage: B-roll frames for effects, and joining several clips into one timeline."""
import hashlib
import json
import re
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps
from .core import ASPECTS, Framer, ZfxError, face_track, file_key, probe, read_frames, run, tonemap_vf

PICTURES = (".png", ".jpg", ".jpeg", ".webp")
VIDEOS = (".mp4", ".mov", ".m4v", ".mkv", ".webm")


def listing(folder):
    """Pictures and videos in a folder, sorted by name."""
    d = Path(folder).expanduser()
    if not d.is_dir():
        raise ZfxError(f"Folder not found: {folder}")
    return [p for p in sorted(d.iterdir()) if p.suffix.lower() in PICTURES + VIDEOS and not p.name.startswith(".")]


def open_picture(path, mode="RGB"):
    try:
        return ImageOps.exif_transpose(Image.open(Path(path).expanduser())).convert(mode)
    except OSError:
        raise ZfxError(f"Cannot open picture {path!r}")


class Footage:
    """A picture or a video as frames that cover w x h. Videos loop; asking for times in order is cheap."""

    def __init__(self, path, w, h, fps, start=0.0):
        self.path, self.w, self.h, self.fps, self.start = Path(path).expanduser(), int(w), int(h), fps, float(start)
        if not self.path.is_file():
            raise ZfxError(f"B-roll file not found: {path}")
        self.still = None
        self.it, self.next, self.last = None, 0, None
        if self.path.suffix.lower() in PICTURES:
            im = np.asarray(open_picture(self.path))
            s = max(self.w / im.shape[1], self.h / im.shape[0])
            im = cv2.resize(im, (max(self.w, round(im.shape[1] * s)), max(self.h, round(im.shape[0] * s))), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
            x, y = (im.shape[1] - self.w) // 2, (im.shape[0] - self.h) // 2
            self.still = im[y:y + self.h, x:x + self.w].copy()
        else:
            info = probe(self.path)
            self.start = min(self.start, max(0.0, info["dur"] - 0.2))
            self.n = max(1, int((info["dur"] - self.start) * fps))
            self.vf = tonemap_vf(info) + f"scale={self.w}:{self.h}:force_original_aspect_ratio=increase:flags=lanczos,crop={self.w}:{self.h}"

    def at(self, t):
        if self.still is not None:
            return self.still
        i = int(round(max(0.0, t) * self.fps)) % self.n
        if self.it is None or i < self.next - 1 or i > self.next + self.fps:
            self.it, self.next = read_frames(self.path, self.w, self.h, self.fps, self.start + i / self.fps, vf=self.vf), i
        while self.next <= i:
            fr = next(self.it, None)
            self.next += 1
            if fr is None:
                break
            self.last = fr
        if self.last is None:
            raise ZfxError(f"Cannot read frames from {self.path}")
        return self.last


def assemble(clips, aspect, cache, fit="auto"):
    """Hard-cut several clips together at full size. Returns (path, [cut times]). Each clip: path or {file, start, end}."""
    if aspect not in ASPECTS:
        raise ZfxError(f"Unknown aspect {aspect!r}. Use one of: {', '.join(ASPECTS)}")
    w, h = ASPECTS[aspect]
    items = []
    for c in clips:
        c = {"file": c} if isinstance(c, str) else dict(c)
        if not c.get("file"):
            raise ZfxError(f"Each clip needs a 'file'. Bad clip: {c}")
        info = probe(c["file"])
        a, b = float(c.get("start", 0)), min(float(c.get("end") or info["dur"]), info["dur"])
        if b - a < 0.1:
            raise ZfxError(f"{c['file']}: clip range {a}-{b} is empty")
        items.append((c["file"], a, b, info, c.get("fit", fit)))
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(json.dumps([[file_key(f), a, b, ft] for f, a, b, _, ft in items] + [aspect]).encode()).hexdigest()[:14]
    out, parts, cuts, t = cache / f"timeline-{key}.mp4", [], [], 0.0
    for n, (f, a, b, info, ft) in enumerate(items):
        part = cache / f"timeline-{key}-{n:03d}.mp4"
        d = round((b - a) * 30) / 30
        if not part.is_file() and not out.is_file():
            framer = Framer(info, w, h, face_track(f, cache), "crop" if ft in ("auto", "follow") else ft)
            cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.4f}", "-t", f"{d + 0.2:.4f}", "-i", str(f)]
            audio = "[0:a]aresample=48000,aformat=channel_layouts=stereo,apad" if info["audio"] else "anullsrc=r=48000:cl=stereo"
            tmp = part.with_suffix(".tmp.mp4")
            run(cmd + ["-filter_complex", f"[0:v]fps=30,{framer.vf},format=yuv420p,setsar=1,tpad=stop_mode=clone:stop_duration=1[v];{audio}[a]",
                       "-map", "[v]", "-map", "[a]", "-t", f"{d:.4f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
                       "-c:a", "aac", "-b:a", "256k", str(tmp)])
            tmp.replace(part)
        parts.append(part)
        t += d
        cuts.append(round(t, 3))
    if not out.is_file():
        lst = cache / f"timeline-{key}.txt"
        lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
        tmp = out.with_suffix(".tmp.mp4")
        run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(tmp)])
        tmp.replace(out)
        for p in parts:
            p.unlink(missing_ok=True)
    return str(out), cuts[:-1]


def match_broll(folder, words):
    """Match file names with spoken words: 'gold-ring_02.mp4' is offered when 'ring' is said. No guessing beyond that."""
    def clean(s):
        return re.sub(r"[^\w]", "", s.lower())
    said = [(clean(w["word"]), w["start"]) for w in words]
    out = []
    for p in listing(folder):
        tags = {clean(x) for x in re.split(r"[\s_\-.]+", p.stem)} - {""}
        tags = {x for x in tags if len(x) > 2 and not x.isdigit()}
        for w, t in said:
            if w in tags or any(len(x) > 4 and len(w) > 4 and (w.startswith(x) or x.startswith(w)) for x in tags):
                out.append({"file": str(p), "at": t, "word": w})
                break
    return sorted(out, key=lambda m: m["at"])
