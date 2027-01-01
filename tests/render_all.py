"""Render effects as moving video in every shape and save picture strips to look at.
render_all.py CLIP.mp4 OUT [--second OTHER.mp4] [--shapes 9:16,16:9,1:1] [--only a,b] [--workers 3]
CLIP: at least 4 s with one person. OTHER: a different shot, so that transitions have a real cut. Finished effects are skipped when run again."""
import argparse, json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zfx import core, engine, looks  # noqa: E402
from zfx.effects import REGISTRY  # noqa: E402

FRAMES = 6


def given(out, clip):
    star = out / "star.png"
    if not star.is_file():
        im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        ImageDraw.Draw(im).regular_polygon((100, 100, 95), 5, fill=(124, 92, 255, 255))
        im.save(star)
        (out / "logos").mkdir(exist_ok=True)
        im.save(out / "logos" / "a.png")
        looks.write_cube(next(iter(looks.LOOKS3D)), out / "look.cube")
    return {"sticker": {"image": str(star), "scale": 0.5}, "circle": {"at": "face", "size": 0.5}, "arrow": {"at": "face"},
            "label": {"at": "face", "text": "Yeh dekho"}, "loupe": {"at": "face"}, "pixelate": {"at": "face", "size": 0.25},
            "title": {"text": "Asli baat yeh hai"}, "lower_third": {"name": "Your Name", "role": "Founder"}, "lut": {"file": str(out / "look.cube")},
            "broll": {"file": clip, "layout": "card"}, "broll_grid": {"files": f"{clip}|{star}"}, "price_burst": {"price": "Rs 1,000", "old": "Rs 2,000"},
            "place_tag": {"place": "Lahore"}, "review_card": {"quote": "Sample review text", "by": "Sample"},
            "versus": {"left_points": "One|Two", "right_points": "Three|Four"}, "end_card": {"name": "Your Brand", "handle": "@yourbrand", "cta": "Follow"},
            "name_tag": {"name": "Your Name", "role": "Founder"}, "logo_orbit": {"images": str(out / "logos")}}


def one(job):
    name, shape, clip, second, out = job
    out, tag = Path(out), shape.replace(":", "x")
    row, strip = {"fx": name, "shape": shape}, out / tag / f"{name}.jpg"
    try:
        s, t0 = REGISTRY[name], time.time()
        cut = s["cat"] == "transition"
        dur = min(s["dur"] or 3.0, 3.6)
        start = (2.0 if "held" in s["needs"] else 2.0 - dur / 2) if cut else 0.2
        src = {"clips": [{"file": clip, "start": 0, "end": 2}, {"file": second, "start": 0, "end": 2}]} if cut and second else {"input": clip}
        plan = {**src, "aspect": shape, "theme": "violet-lime"}
        cache = out / "cache"
        r = engine.render({**plan, "effects": [{"fx": name, "start": start, "duration": dur, "params": given(out, clip).get(name, {})}]},
                          out / tag / f"{name}.mp4", quality="preview", cache=cache)
        base = out / tag / ("base_cut.mp4" if cut else "base.mp4")
        W, H = r["size"]
        got = list(core.read_frames(out / tag / f"{name}.mp4", W, H, r["fps"]))
        plain = list(core.read_frames(base, W, H, r["fps"]))
        a, b = int(start * r["fps"]), min(len(got), int((start + dur) * r["fps"]))
        move = [float(np.abs(got[i].astype(int) - plain[min(i, len(plain) - 1)]).mean()) for i in range(a, b)]
        spots = max((float((np.abs(got[i].astype(int) - plain[min(i, len(plain) - 1)]).max(2) > 60).mean()) for i in range(a, b)), default=0)
        pick = np.linspace(a + 1, max(a + 1, b - 2), FRAMES).astype(int)
        h = 240
        w = round(h * W / H)
        sheet = Image.new("RGB", (FRAMES * w, h + 20), "black")
        for k, i in enumerate(pick):
            sheet.paste(Image.fromarray(got[i]).resize((w, h)), (k * w, 0))
        ImageDraw.Draw(sheet).text((4, h + 4), f"{name}  {shape}", fill="white")
        sheet.save(strip, quality=85)
        after = [float(np.abs(got[i].astype(int) - plain[min(i, len(plain) - 1)]).mean()) for i in range(min(len(got) - 1, b + 1), len(got))]
        row.update(ok=not r["dropped"] and not r["warnings"] and (max(move, default=0) > 0.5 or spots > 0.0005), most=round(max(move, default=0), 1),
                   left_over=round(max(after, default=0), 1), dropped=r["dropped"], warnings=r["warnings"], seconds=round(time.time() - t0, 1))
    except Exception as ex:
        row.update(ok=False, error=f"{type(ex).__name__}: {ex}")
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("clip"), ap.add_argument("out")
    ap.add_argument("--second"), ap.add_argument("--shapes", default="9:16,16:9,1:1"), ap.add_argument("--only"), ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    out, clip = Path(a.out).resolve(), str(Path(a.clip).resolve())
    second = str(Path(a.second).resolve()) if a.second else None
    names = a.only.split(",") if a.only else list(REGISTRY)
    out.mkdir(parents=True, exist_ok=True)
    given(out, clip)
    jobs = []
    for shape in a.shapes.split(","):
        d = out / shape.replace(":", "x")
        d.mkdir(exist_ok=True)
        plan = {"aspect": shape, "theme": "violet-lime", "effects": []}
        if not (d / "base.mp4").is_file():
            engine.render({"input": clip, **plan}, d / "base.mp4", quality="preview", cache=out / "cache")
            if second:
                engine.render({"clips": [{"file": clip, "start": 0, "end": 2}, {"file": second, "start": 0, "end": 2}], **plan}, d / "base_cut.mp4", quality="preview", cache=out / "cache")
        jobs += [(n, shape, clip, second, str(out)) for n in names if a.only or not (d / f"{n}.jpg").is_file()]
    log = out / "results.json"
    rows = {(r["fx"], r["shape"]): r for r in (json.loads(log.read_text()) if log.is_file() else [])}
    with ProcessPoolExecutor(a.workers) as pool:
        for r in pool.map(one, jobs):
            rows[r["fx"], r["shape"]] = r
            log.write_text(json.dumps(list(rows.values()), indent=1))
            if not r["ok"]:
                print(r, flush=True)
    print(sum(r["ok"] for r in rows.values()), "of", len(rows), "ok")


if __name__ == "__main__":
    main()
