"""Video IO, analysis cache, face tracking and person masks. Memory use is bounded: one frame at a time."""
import hashlib, json, math, os, re, shutil, subprocess
from functools import lru_cache
from pathlib import Path
import numpy as np
import cv2

os.environ.setdefault("GLOG_minloglevel", "2")
ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
ASPECTS = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080)}
QUALITY = {"preview": (0.5, 15, 28, "ultrafast"), "draft": (2 / 3, 24, 23, "veryfast"), "final": (1.0, 30, 18, "medium")}


class ZfxError(Exception):
    """An error the user can act on."""


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, **kw)
    if p.returncode:
        tail = p.stderr.decode(errors="replace").strip().splitlines()[-6:]
        raise ZfxError(f"{cmd[0]} failed:\n" + "\n".join(tail))
    return p


@lru_cache(maxsize=1)
def filters():
    """Names of the filters this ffmpeg build has."""
    out = run(["ffmpeg", "-hide_banner", "-filters"]).stdout.decode(errors="replace")
    return {ln.split()[1] for ln in out.splitlines() if "->" in ln and len(ln.split()) > 2}


def tonemap_vf(info):
    """Filter prefix that turns HDR phone footage (HLG or PQ) into normal video; empty for normal footage."""
    if not info.get("hdr") or not {"zscale", "tonemap"} <= filters():
        return ""
    return ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
            "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,")


def _probe_ffmpeg(path):
    """The same facts read from ffmpeg's own banner, for computers without ffprobe."""
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path)], capture_output=True).stderr.decode(errors="replace")
    d = re.search(r"Duration: (\d+):(\d\d):([\d.]+)", err)
    v = next((ln for ln in err.splitlines() if "Video:" in ln and "attached pic" not in ln), "")
    size = re.search(r"[ ,](\d{2,5})x(\d{2,5})[ ,\[]", v)
    if not d or not size:
        raise ZfxError(f"{path} is not a readable video file. Re-export it as MP4 (H.264) and try again.")
    w, h = int(size[1]), int(size[2])
    rot = re.search(r"rotation of (-?[\d.]+) degrees", err)
    if rot and round(abs(float(rot[1]))) in (90, 270):
        w, h = h, w
    fps = re.search(r"([\d.]+) fps", v)
    trc = next((t for t in ("arib-std-b67", "smpte2084") if t in v), None)
    return {"w": w, "h": h, "dur": int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]), "fps": float(fps[1]) if fps else 30.0,
            "hdr": bool(trc), "trc": trc, "audio": "Audio:" in err}


def probe(path):
    if not Path(path).is_file():
        raise ZfxError(f"Video not found: {path}")
    if not shutil.which("ffprobe"):
        return _probe_ffmpeg(path)
    try:
        info = json.loads(run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)]).stdout)
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        dur = float(info["format"]["duration"])
    except (ZfxError, StopIteration, KeyError, ValueError):
        raise ZfxError(f"{path} is not a readable video file. Re-export it as MP4 (H.264) and try again.")
    w, h = v["width"], v["height"]
    rot = abs(int(next((d.get("rotation", 0) for d in v.get("side_data_list", []) if "rotation" in d), 0)))
    if rot in (90, 270):
        w, h = h, w
    n, d = (v.get("avg_frame_rate") or "30/1").split("/")
    fps = float(n) / float(d or 1) if float(d or 1) else 30.0
    return {"w": w, "h": h, "dur": dur, "fps": fps or 30.0,
            "hdr": v.get("color_transfer") in ("arib-std-b67", "smpte2084"), "trc": v.get("color_transfer"),
            "audio": any(s["codec_type"] == "audio" for s in info["streams"])}


def even(x):
    return max(2, int(round(x / 2)) * 2)


def out_size(aspect, quality):
    if aspect not in ASPECTS:
        raise ZfxError(f"Unknown aspect {aspect!r}. Use one of: {', '.join(ASPECTS)}")
    if quality not in QUALITY:
        raise ZfxError(f"Unknown quality {quality!r}. Use one of: {', '.join(QUALITY)}")
    w, h = ASPECTS[aspect]
    s = QUALITY[quality][0]
    return even(w * s), even(h * s)


def read_frames(path, w, h, fps, start=0.0, count=None, vf=""):
    """Yield RGB frames scaled to cover w x h (cropping is done by the caller through vf)."""
    chain = f"fps={fps}," + (vf or f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}")
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}", "-i", str(path), "-vf", chain,
           "-f", "rawvideo", "-pix_fmt", "rgb24"]
    if count is not None:
        cmd += ["-frames:v", str(count)]
    p = subprocess.Popen(cmd + ["-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=w * h * 3)
    try:
        while True:
            buf = p.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                break
            yield np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy()
    finally:
        p.stdout.close()
        p.kill()
        p.wait()


def file_key(path):
    st = os.stat(path)
    return hashlib.sha1(f"{Path(path).resolve()}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:12]


def face_track(path, cache, step=0.2):
    """Largest face every `step` seconds, as normalised source boxes. Cached on disk."""
    f = Path(cache) / f"faces-{file_key(path)}.json"
    if f.is_file():
        return json.loads(f.read_text())
    info = probe(path)
    w = even(min(info["w"], 640))
    h = even(info["h"] * w / info["w"])
    rows = []
    try:
        import mediapipe as mp
        det = mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=0.4)
    except Exception:
        det = None  # graceful fallback: centre crop, face effects skip
    if det is not None:
        for i, fr in enumerate(read_frames(path, w, h, 1 / step, vf=f"scale={w}:{h}")):
            r = det.process(fr)
            if r.detections:
                b = max((d.location_data.relative_bounding_box for d in r.detections), key=lambda b: b.width * b.height)
                rows.append([round(i * step, 3), b.xmin, b.ymin, b.width, b.height])
        det.close()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(rows))
    return rows


class Track:
    """Smoothed face box in output-frame pixels."""

    def __init__(self, rows):
        self.t = np.array([r[0] for r in rows], float)
        self.b = np.array([r[1:] for r in rows], float).reshape(len(rows), 4)
        if len(rows) > 4:
            pad = np.pad(self.b, ((2, 2), (0, 0)), mode="edge")
            self.b = np.stack([np.convolve(pad[:, i], np.ones(5) / 5, "valid") for i in range(4)], 1)

    def __bool__(self):
        return len(self.t) > 0

    def at(self, t):
        if not len(self.t):
            return None
        return [float(np.interp(t, self.t, self.b[:, i])) for i in range(4)]


class Framer:
    """Maps the source picture onto the output aspect, keeping the face in view."""

    FITS = ("auto", "crop", "follow", "blur")

    def __init__(self, info, w, h, rows, fit="auto"):
        if fit not in self.FITS:
            raise ZfxError(f"fit must be one of {', '.join(self.FITS)}")
        sw, sh = info["w"], info["h"]
        s = max(w / sw, h / sh)
        self.sw, self.sh = even(max(sw * s, w)), even(max(sh * s, h))
        self.w, self.h = w, h
        self.path = None
        if fit in ("auto", "follow"):
            fit = "follow" if self._plan_path(rows, always=fit == "follow") else "crop"
        self.fit = fit
        pre = tonemap_vf(info)
        cx = cy = 0.5
        if rows:
            cx = float(np.median([r[1] + r[3] / 2 for r in rows]))
            cy = float(np.median([r[2] + r[4] / 2 for r in rows]))
        self.x = int(min(max(cx * self.sw - w / 2, 0), self.sw - w))
        self.y = int(min(max(cy * self.sh - h * 0.42, 0), self.sh - h))
        if fit == "blur":  # whole picture on a blurred copy of itself
            s2 = min(w / sw, h / sh)
            fw, fh = even(sw * s2), even(sh * s2)
            self.vf = (pre + f"split[a][b];[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=20:2[bg];"
                       f"[b]scale={fw}:{fh}[fg];[bg][fg]overlay={(w - fw) // 2}:{(h - fh) // 2}")
            mapped = [[r[0], (r[1] * fw + (w - fw) / 2), (r[2] * fh + (h - fh) / 2), r[3] * fw, r[4] * fh] for r in rows]
        elif fit == "follow":
            self.vf = f"{pre}scale={self.sw}:{self.sh}:flags=lanczos"
            mapped = []
            for r in rows:
                ox, oy = self.offset(r[0])
                mapped.append([r[0], r[1] * self.sw - ox, r[2] * self.sh - oy, r[3] * self.sw, r[4] * self.sh])
        else:
            self.vf = pre + f"scale={self.sw}:{self.sh}:flags=lanczos,crop={w}:{h}:{self.x}:{self.y}"
            mapped = [[r[0], r[1] * self.sw - self.x, r[2] * self.sh - self.y, r[3] * self.sw, r[4] * self.sh] for r in rows]
        self.track = Track(mapped)

    def _plan_path(self, rows, always):
        """A smooth crop path that follows the face. Cuts (sudden jumps) are kept as jumps. False when a fixed crop is enough."""
        if len(rows) < 3:
            return False
        t = np.array([r[0] for r in rows], float)
        slack = np.array([self.sw - self.w, self.sh - self.h], float)
        want = np.array([[(r[1] + r[3] / 2) * self.sw - self.w / 2, (r[2] + r[4] / 2) * self.sh - self.h * 0.42] for r in rows])
        want = np.clip(want, 0, slack)
        travel = np.percentile(want, 95, axis=0) - np.percentile(want, 5, axis=0)
        if not always and travel[0] < self.w * 0.12 and travel[1] < self.h * 0.12:
            return False
        grid = np.arange(t[0], t[-1] + 0.05, 0.1)
        g = np.stack([np.interp(grid, t, want[:, i]) for i in range(2)], 1)
        jump = np.abs(np.diff(want, axis=0)).max(1) > self.w * 0.22
        edges = [0] + [int(np.searchsorted(grid, (t[i] + t[i + 1]) / 2)) for i in np.flatnonzero(jump)] + [len(grid)]
        kern = np.exp(-0.5 * (np.arange(-20, 21) / 7.0) ** 2)
        kern /= kern.sum()
        for a, b in zip(edges, edges[1:]):
            if b - a < 2:
                continue
            real = [i for i in range(len(t)) if grid[a] <= t[i] <= grid[b - 1]]
            if real:  # inside one shot, ignore values interpolated across the cut
                for i in range(2):
                    g[a:b, i] = np.interp(grid[a:b], t[real], want[real, i])
            pad = np.pad(g[a:b], ((20, 20), (0, 0)), mode="edge")
            g[a:b] = np.stack([np.convolve(pad[:, i], kern, "valid") for i in range(2)], 1)
        self.path = (grid, g)
        return True

    def offset(self, t):
        grid, g = self.path
        i = int(min(len(grid) - 1, max(0, np.searchsorted(grid, t + 1e-6) - 1)))
        j = min(i + 1, len(grid) - 1)
        q = 0.0 if j == i else min(1.0, max(0.0, (t - grid[i]) / (grid[j] - grid[i])))
        p = g[j] if np.abs(g[j] - g[i]).max() > self.w * 0.1 and q > 0.5 else g[i] if np.abs(g[j] - g[i]).max() > self.w * 0.1 else g[i] * (1 - q) + g[j] * q
        return int(round(min(max(p[0], 0), self.sw - self.w))), int(round(min(max(p[1], 0), self.sh - self.h)))

    def read(self, path, fps, start=0.0, count=None):
        """Frames already framed for the output."""
        if self.path is None:
            yield from read_frames(path, self.w, self.h, fps, start, count, self.vf)
            return
        for i, fr in enumerate(read_frames(path, self.sw, self.sh, fps, start, count, self.vf)):
            x, y = self.offset(start + i / fps)
            yield fr[y:y + self.h, x:x + self.w].copy()


def object_path(src, framer, fps, start, end, at, size, cache):
    """Follow the thing at `at` (pixels) from start to end. Returns {"t": [...], "xy": [...]}, cached on disk."""
    key = hashlib.sha1(json.dumps([file_key(src), framer.w, framer.h, framer.fit, fps, start, end, at, size]).encode()).hexdigest()[:14]
    f = Path(cache) / f"track-{key}.json"
    if f.is_file():
        return json.loads(f.read_text())
    s = min(1.0, 480 / min(framer.w, framer.h))
    trk, ts, pts, last = None, [], [], list(at)
    n = max(1, int(math.ceil((end - start) * fps)) + 1)
    for i, fr in enumerate(framer.read(src, fps, start, n)):
        small = cv2.resize(fr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        if trk is None:
            b = max(16, int(size * s * 0.6))
            x = int(min(max(at[0] * s - b / 2, 0), small.shape[1] - b - 1))
            y = int(min(max(at[1] * s - b / 2, 0), small.shape[0] - b - 1))
            trk = cv2.TrackerCSRT_create() if hasattr(cv2, "TrackerCSRT_create") else cv2.TrackerMIL_create()
            trk.init(small, (x, y, b, b))
        else:
            ok, box = trk.update(small)
            if ok:  # when lost, hold the last good position
                last = [(box[0] + box[2] / 2) / s, (box[1] + box[3] / 2) / s]
        ts.append(round(start + i / fps, 4))
        pts.append([round(last[0], 1), round(last[1], 1)])
    out = {"t": ts or [start], "xy": pts or [list(at)]}
    f.write_text(json.dumps(out))
    return out


class Segmenter:
    """Person mask (0..1 float) computed only for frames whose effects need it."""

    def __init__(self):
        self.model = None
        self.prev = None
        self.failed = False

    def __call__(self, frame):
        h, w = frame.shape[:2]
        if self.failed:
            return None
        if self.model is None:
            try:
                import mediapipe as mp
                self.model = mp.solutions.selfie_segmentation.SelfieSegmentation(model_selection=1)
            except Exception:
                self.failed = True
                return None
        s = 384 / max(w, h)
        small = cv2.resize(frame, (even(w * s), even(h * s)), interpolation=cv2.INTER_AREA)
        m = self.model.process(small).segmentation_mask
        if self.prev is not None and self.prev.shape == m.shape:
            m = 0.7 * m + 0.3 * self.prev  # less edge flicker
        self.prev = m
        m = cv2.resize(np.clip((m - 0.35) / 0.4, 0, 1).astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
        k = max(3, int(min(w, h) * 0.006) | 1)  # pull the edge in and feather it to hide the halo
        m = cv2.erode(m, np.ones((k, k), np.uint8))
        return cv2.GaussianBlur(m, (0, 0), k * 0.8)[..., None]


def audio_envelope(path, fps, dur):
    """Per-output-frame loudness (0..1) and onset times, from the clip's own audio."""
    n = int(math.ceil(dur * fps)) + 2
    if not probe(path)["audio"]:
        return np.zeros(n, np.float32), []
    raw = run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "f32le", "-"]).stdout
    a = np.frombuffer(raw, np.float32)
    hop = 8000 / fps
    env = np.array([math.sqrt(float(np.mean(a[int(i * hop):int((i + 1) * hop) + 1] ** 2))) if int(i * hop) < len(a) else 0.0
                    for i in range(n)], np.float32)
    top = float(np.percentile(env, 98)) or 1.0
    env = np.clip(env / top, 0, 1)
    onsets, last = [], -1.0
    for i in range(2, n):
        if env[i] - env[i - 2] > 0.3 and i / fps - last > 0.35:
            last = i / fps
            onsets.append(round(last, 3))
    return env, onsets
