"""Speed ramps and freeze frames: build a retimed intermediate clip and map old times to new ones."""
from pathlib import Path
from .core import ZfxError, probe, run, file_key


def pieces(dur, speed, freeze):
    """Return [(src_start, src_end, rate)] plus freezes as (src_time, None, hold_seconds)."""
    marks = []
    for s in speed or []:
        a, b, r = float(s["start"]), float(s["end"]), float(s["rate"])
        if not (0 <= a < b <= dur + 0.05) or not 0.25 <= r <= 4:
            raise ZfxError(f"speed needs 0 <= start < end <= {dur:.2f} and rate between 0.25 and 4, got {s}")
        b = min(b, dur)
        ramp = min(float(s.get("ramp", 0.3)), (b - a) / 3)
        if ramp > 0.05:  # ease in and out in 3 steps each side
            n = 3
            for i in range(n):
                q = (i + 0.5) / n
                marks.append((a + ramp * i / n, a + ramp * (i + 1) / n, 1 + (r - 1) * q))
                marks.append((b - ramp * (i + 1) / n, b - ramp * i / n, 1 + (r - 1) * q))
            marks.append((a + ramp, b - ramp, r))
        else:
            marks.append((a, b, r))
    marks.sort()
    for x, y in zip(marks, marks[1:]):
        if y[0] < x[1] - 1e-6:
            raise ZfxError("speed ranges overlap")
    holds = sorted((float(f["at"]), float(f.get("hold", 1.0))) for f in freeze or [])
    if any(not 0 <= t <= dur or not 0.1 <= h <= 10 for t, h in holds):
        raise ZfxError("freeze needs 'at' inside the clip and 'hold' between 0.1 and 10 seconds")
    cuts = sorted({0.0, dur, *[m[0] for m in marks], *[m[1] for m in marks], *[t for t, _ in holds]})
    out = []
    for a, b in zip(cuts, cuts[1:]):
        out += [(t, None, h) for t, h in holds if abs(t - a) < 1e-6]
        if b - a > 0.02:
            mid = (a + b) / 2
            out.append((a, b, next((r for x, y, r in marks if x <= mid < y), 1.0)))
    out += [(t, None, h) for t, h in holds if abs(t - dur) < 1e-6]
    return out


def mapper(segs):
    def to_new(t):
        new = 0.0
        for a, b, r in segs:
            if b is None:
                if t > a:
                    new += r
                continue
            if t < b:
                return new + max(0.0, t - a) / r
            new += (b - a) / r
        return new
    return to_new


def atempo(r):
    parts = []
    while r > 2.0:
        parts.append(2.0)
        r /= 2.0
    while r < 0.5:
        parts.append(0.5)
        r /= 0.5
    parts.append(r)
    return ",".join(f"atempo={p:.5f}" for p in parts)


def retime(video, speed, freeze, cache):
    info = probe(video)
    segs = pieces(info["dur"], speed, freeze)
    out = Path(cache) / f"retime-{file_key(video)}-{abs(hash(tuple(segs))) % 10**9}.mp4"
    if not out.is_file():
        fps = min(30.0, info["fps"])
        fc, labels = [], []
        frame = 1 / fps
        for i, (a, b, r) in enumerate(segs):
            if b is None:
                at = min(a, info["dur"] - 2 * frame)
                fc.append(f"[0:v]trim={at:.4f}:{at + frame * 1.5:.4f},setpts=PTS-STARTPTS,fps={fps},"
                          f"trim=end_frame=1,tpad=stop_mode=clone:stop_duration={r:.4f},trim=0:{r:.4f}[v{i}]")
                fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{r:.4f}[a{i}]")
            else:
                d = (b - a) / r
                fc.append(f"[0:v]trim={a:.4f}:{b:.4f},setpts=(PTS-STARTPTS)/{r:.5f},fps={fps},"
                          f"tpad=stop_mode=clone:stop_duration=0.2,trim=0:{d:.4f}[v{i}]")
                if info["audio"]:
                    fc.append(f"[0:a]atrim={a:.4f}:{b:.4f},asetpts=PTS-STARTPTS,{atempo(r)},aresample=48000,"
                              f"aformat=channel_layouts=stereo,apad,atrim=0:{d:.4f}[a{i}]")
                else:
                    fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{d:.4f}[a{i}]")
            labels.append(f"[v{i}][a{i}]")
        fc.append("".join(labels) + f"concat=n={len(segs)}:v=1:a=1[v][a]")
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp.mp4")
        run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(tmp)])
        tmp.replace(out)
    return str(out), mapper(segs)
