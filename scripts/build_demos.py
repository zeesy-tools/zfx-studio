#!/usr/bin/env python3
"""Make the README GIFs: build_demos.py A.mp4[+B.mp4...]=NAME[@START-END] ... (short clips that you may publish; several are put side by side). Writes docs/demos/NAME.gif"""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
out = ROOT / "docs/demos"
out.mkdir(parents=True, exist_ok=True)
for item in sys.argv[1:]:
    src, name, a, b = re.fullmatch(r"(.+)=([\w-]+)(?:@([\d.]+)-([\d.]+))?", item).groups()
    cut = ["-ss", a, "-to", b] if a else []
    files = src.split("+")
    each = [300, 300, 270, 200][min(len(files), 4) - 1] if len(files) != 2 else 420
    join = "".join(f"[{i}:v]fps=10,scale={each}:-2:flags=lanczos[v{i}];" for i in range(len(files))) + "".join(f"[v{i}]" for i in range(len(files)))
    f = join + (f"hstack=inputs={len(files)}:shortest=1," if len(files) > 1 else "") + "split[x][y];[x]palettegen=max_colors=96:stats_mode=diff[p];[y][p]paletteuse=dither=bayer:bayer_scale=4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *[x for s in files for x in (*cut, "-i", s)], "-an", "-filter_complex", f, str(out / f"{name}.gif")], check=True)
    print(name, (out / f"{name}.gif").stat().st_size // 1024, "KB")
