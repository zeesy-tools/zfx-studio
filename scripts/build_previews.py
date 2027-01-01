#!/usr/bin/env python3
"""Rebuild docs/CATALOGUE.md. With the folder tests/render_all.py wrote (made from footage you may publish), the pictures too: build_previews.py [WORK_FOLDER]"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from zfx import core  # noqa: E402
from zfx.effects import REGISTRY, ORDER  # noqa: E402

work = Path(sys.argv[1]) / "9x16" if len(sys.argv) > 1 else None
out = ROOT / "docs/previews"
out.mkdir(parents=True, exist_ok=True)
lines = ["# Effect catalogue", "", f"{len(REGISTRY)} effects. Each picture shows three moments of the effect on real footage, left to right.",
         "The words, prices and reviews in the pictures are samples. Rebuild with `scripts/build_previews.py`.", ""]
for cat in ORDER:
    lines += [f"## {cat.title()}", ""]
    for s in REGISTRY.values():
        if s["cat"] != cat:
            continue
        n = s["name"]
        if work:
            dur, start = min(s["dur"] or 3.0, 3.6), 0.2
            if cat == "transition":
                start = 2.0 if "held" in s["needs"] else 2.0 - dur / 2
            info = core.probe(work / f"{n}.mp4")
            row = Image.new("RGB", (3 * 212 - 2, 374), "white")
            for k, q in enumerate((0.2, 0.5, 0.8)):
                fr = next(core.read_frames(work / f"{n}.mp4", 420, 748, info["fps"], start=start + dur * q, count=1))
                row.paste(Image.fromarray(np.asarray(fr)).resize((210, 374), Image.LANCZOS), (k * 212, 0))
            row.save(out / f"{n}.jpg", quality=78, optimize=True)
        params = ", ".join(f"`{k}`={v!r}" for k, v in s["params"].items()) or "none"
        lines += [f"### {n}", "", f"{s['doc']}.", "", f"- **Use it for:** {s['when']}",
                  f"- **Duration:** {'whole video' if not s['dur'] else str(s['dur']) + ' s'}",
                  f"- **Parameters:** {params}", ""]
        if (out / f"{n}.jpg").is_file():
            lines += [f"![{n}](previews/{n}.jpg)", ""]
(ROOT / "docs/CATALOGUE.md").write_text("\n".join(lines), encoding="utf-8")
print("docs/CATALOGUE.md written")
