#!/usr/bin/env python3
"""Adds known damage to a clean clip, repairs it and measures what is left: repair_measure.py CLEAN_CLIP WORKDIR [CLEAN_VOICE] (a few steady seconds)"""
import subprocess, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zfx.core import run  # noqa: E402
from zfx.repair import measure, repair  # noqa: E402

src, work = sys.argv[1], Path(sys.argv[2])
speech = sys.argv[3] if len(sys.argv) > 3 else src
work.mkdir(parents=True, exist_ok=True)
ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)
V = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-c:a", "aac", "-b:a", "256k"]
clean, shaky, grainy, hiss, talk = (work / f"{n}.mp4" for n in ("clean", "shaky", "grainy", "hiss", "talk"))
ff("-t", 10, "-i", src, "-vf", "scale=720:-2,fps=30", *V, clean)
ff("-i", clean, "-vf", "crop=iw-48:ih-48:24+14*sin(n*1.9)+8*sin(n*0.7):24+14*cos(n*2.3)+8*sin(n*1.1)", *V, shaky)
ff("-i", clean, "-vf", "noise=alls=14:allf=t", *V, grainy)
ff("-t", 10, "-i", speech, *V, talk)
ff("-i", talk, "-f", "lavfi", "-i", "anoisesrc=a=0.02:c=pink:r=48000", "-filter_complex", "[0:a]aresample=48000[a];[a][1:a]amix=2:duration=first:normalize=0[o]", "-map", "0:v", "-map", "[o]", *V, hiss)


def floor(v):
    """(quiet level, speech level) in dB: 10th and 90th percentile of 50 ms loudness."""
    x = np.frombuffer(run(["ffmpeg", "-v", "error", "-i", str(v), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]).stdout, np.float32)
    r = 20 * np.log10(np.sqrt((x[:len(x) // 800 * 800].reshape(-1, 800) ** 2).mean(1)) + 1e-6)
    return np.percentile(r, 10), np.percentile(r, 90)


m = lambda v: measure(str(v))
for name, f, kw, key in (("shake", shaky, {"stabilize": "normal"}, "shake"), ("picture noise", grainy, {"denoise": "normal"}, "noise")):
    out = work / f"{f.stem}_fixed.mp4"
    repair(str(f), str(out), **kw)
    a, b, c = m(clean), m(f), m(out)
    print(f"{name}: clean {a[key]}, damaged {b[key]}, repaired {c[key]} | sharpness clean {a['sharpness']}, repaired {c['sharpness']}")
out = work / "hiss_fixed.mp4"
repair(str(hiss), str(out), voice="normal")
for n, f in (("clean", talk), ("damaged", hiss), ("repaired", out)):
    lo, hi = floor(f)
    print(f"voice {n}: speech stands {hi - lo:.1f} dB above the quiet parts")
