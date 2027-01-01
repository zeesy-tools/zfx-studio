"""Render every caption style as moving video in every shape: render_captions.py CLIP.mp4 WORDS.json OUT. Saves one picture strip per style and shape."""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zfx import core, engine  # noqa: E402
from zfx.captions import STYLES  # noqa: E402


def one(job):
    clip, words, out, style, shape = job
    file = Path(out) / f"{style}-{shape.replace(':', 'x')}.mp4"
    r = engine.render({"input": clip, "aspect": shape, "theme": "violet-lime", "captions": {"words": words, "style": style}}, file, quality="preview", cache=Path(out) / "cache")
    W, H = r["size"]
    got = list(core.read_frames(file, W, H, r["fps"]))
    w = round(320 * W / H)
    sheet = Image.new("RGB", (4 * w, 320))
    for k, i in enumerate(np.linspace(6, len(got) - 6, 4).astype(int)):
        sheet.paste(Image.fromarray(got[i]).resize((w, 320)), (k * w, 0))
    sheet.save(file.with_suffix(".jpg"), quality=88)
    return f"{file.stem} {r['warnings'] or 'ok'}"


if __name__ == "__main__":
    clip, words, out = (str(Path(a).resolve()) for a in sys.argv[1:4])
    Path(out).mkdir(parents=True, exist_ok=True)
    jobs = [(clip, words, out, s, shape) for s in STYLES for shape in ("9:16", "16:9", "1:1")]
    one(jobs[0]), one(jobs[1]), one(jobs[2])  # fills the face cache once
    with ProcessPoolExecutor(3) as pool:
        print(*pool.map(one, jobs[3:]), sep="\n")
