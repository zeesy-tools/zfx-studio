"""Look over a finished video before it is posted: size, sound level, black or frozen parts, captions on the face."""
import json
import re
from pathlib import Path
from .core import ASPECTS, probe, run


def check(video, plan=None):
    """Returns a list of {check, ok, value, note}. Measures only: taste still needs eyes and ears."""
    v, rows = Path(video), []
    info = probe(v)

    def row(name, ok, value, note=""):
        rows.append({"check": name, "ok": bool(ok), "value": value, "note": "" if ok else note})

    row("size", [info["w"], info["h"]] in [list(x) for x in ASPECTS.values()], f"{info['w']}x{info['h']}", "not a full-size 9:16, 1:1 or 16:9 file; render with --quality final")
    row("frame rate", info["fps"] >= 23.5, round(info["fps"], 2), "looks like a preview; render with --quality final")
    err = run(["ffmpeg", "-hide_banner", "-i", str(v), "-an", "-vf", "scale=320:-2,blackdetect=d=0.3:pix_th=0.08,freezedetect=n=0.0008:d=2.5", "-f", "null", "-"]).stderr.decode(errors="replace")
    black = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)]
    row("black parts", not black, [f"{a:.1f}-{b:.1f}s" for a, b in black], "black picture on screen")
    row("first frame", not any(a < 0.05 for a, _ in black), "black" if any(a < 0.05 for a, _ in black) else "picture", "the cover would be black")
    still = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", err)]
    row("frozen picture", not still, [f"{x:.1f}s" for x in still], "picture stands still for over 2.5 s; fine only if planned")
    if info["audio"]:
        err = run(["ffmpeg", "-hide_banner", "-i", str(v), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr.decode(errors="replace").split("Summary:")[-1]
        loud = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", err)
        peak = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", err)
        if loud:
            x = float(loud[1])
            row("loudness", -17.5 <= x <= -12, f"{x} LUFS", "aim for about -14 to -16 LUFS")
        if peak:
            row("peak", float(peak[1]) <= -0.5, f"{peak[1]} dBFS", "may crackle on phones")
    else:
        row("sound", False, "none", "the video has no sound")
    rep = v.with_suffix(".report.json")
    if rep.is_file():
        r = json.loads(rep.read_text())
        row("caption over face", not r.get("caption_frames_over_face"), r.get("caption_frames_over_face"), "captions touch the face; set captions.position")
        row("effects dropped", not r.get("dropped"), len(r.get("dropped") or []), "; ".join(f"{d[0]} at {d[1]:.1f}s: {d[2]}" for d in r.get("dropped") or []))
        row("warnings", not r.get("warnings"), len(r.get("warnings") or []), "; ".join(r.get("warnings") or []))
    return rows
