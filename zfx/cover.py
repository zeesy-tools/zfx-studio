"""A cover picture: the sharpest frame with a face, and two or three words."""
import tempfile
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from . import engine, themes
from .core import ZfxError, face_track, probe, run, tonemap_vf


def best_moment(video, cache, samples=14):
    dur = probe(video)["dur"]
    faces = [r[0] for r in face_track(video, cache)]
    lo = min(0.3, dur * 0.5)
    cap, best = cv2.VideoCapture(str(video)), (-1.0, lo)
    try:
        for t in np.linspace(lo, max(lo, dur - 0.4), samples):
            cap.set(cv2.CAP_PROP_POS_MSEC, float(t) * 1000)
            ok, fr = cap.read()
            if not ok:
                continue
            g = cv2.cvtColor(cv2.resize(fr, (480, int(480 * fr.shape[0] / fr.shape[1]))), cv2.COLOR_BGR2GRAY)
            light = 1.0 if 50 < g.mean() < 205 else 0.3
            near = any(abs(f - t) <= 0.25 for f in faces)
            best = max(best, (float(cv2.Laplacian(g, cv2.CV_64F).var()) * light * (4 if near else 1), float(t)))
    finally:
        cap.release()
    return best[1]


def cover(video, out, title="", at=None, aspect="9:16", theme=None, brand=None, style="blocks", size=128):
    v, out = Path(video).expanduser(), Path(out).expanduser()
    if out.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        raise ZfxError("A cover is a .png or .jpg file")
    info = probe(v)
    if at is not None and not 0 <= at < info["dur"]:
        raise ZfxError(f"--at must be between 0 and {info['dur']:.1f}")
    with tempfile.TemporaryDirectory() as d:
        t = best_moment(v, d) if at is None else at
        pic, held = Path(d) / "frame.png", Path(d) / "held.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(v), "-frames:v", "1", "-vf", tonemap_vf(info) + "format=rgb24", str(pic)])
        if not pic.is_file():
            raise ZfxError(f"No frame at {t:.1f}s")
        # the chosen frame stands still for three seconds, so the title has time to settle on it
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", str(pic), "-t", "3", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
             "-c:v", "libx264", "-crf", "8", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(held)])
        plan = {"input": str(held), "aspect": aspect, "effects": [{"fx": "auto_correct"}]}
        if theme:
            plan["theme"] = theme
        if brand:
            plan["brand"] = str(Path(brand).expanduser().resolve())
        pal = themes.resolve(plan)
        if pal["look"]:
            plan["effects"].append({"fx": "look", "params": {"style": pal["look"], "strength": 0.6}})
        if title:
            plan["effects"].append({"fx": "hook_title", "start": 0, "duration": 3.0, "params": {"text": title, "style": style, "size": size}})
        res = engine.render(plan, Path(d) / "cover.mp4", cache=Path(d) / "c", quality="final", stills=[2.0])
        out.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(res["stills"][0]).convert("RGB")
        im.save(out, **({} if out.suffix.lower() == ".png" else {"quality": 94}))
    return {"cover": str(out), "at": round(t, 2), "size": list(im.size), "warnings": res["warnings"], "dropped": res["dropped"]}
