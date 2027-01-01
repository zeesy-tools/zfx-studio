"""Measure render time and peak memory (python + ffmpeg children) for representative jobs.
Usage: bench.py SOURCE_VIDEO WORK_DIR  (SOURCE is scaled to 1080p, 30 s)."""
import json, os, subprocess, sys, time, platform
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src, d = sys.argv[1], Path(sys.argv[2])
d.mkdir(parents=True, exist_ok=True)
clip = d / "bench30.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "3", "-i", src, "-t", "30", "-vf", "scale=1920:1080,fps=30",
                "-c:v", "libx264", "-crf", "18", "-c:a", "aac", str(clip)], check=True)
words = [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.35} for i, w in enumerate("yeh ek test video hai jo speed naapta hai".split() * 7)]
(d / "w.json").write_text(json.dumps(words))
base = {"input": str(clip), "captions": {"words": str(d / "w.json")}}
JOBS = {"captions + look": {**base, "effects": [{"fx": "look"}]},
        "captions + look + blur background": {**base, "effects": [{"fx": "look"}, {"fx": "bg_blur"}]},
        "captions only, 16:9": {**base, "aspect": "16:9", "effects": []}}


def tree_rss(pid):
    kids = {}
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                s = open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()
                kids.setdefault(int(s[1]), []).append((int(p), int(s[21])))
            except OSError:
                pass
    total, todo = int(open(f"/proc/{pid}/statm").read().split()[1]), [pid]
    while todo:
        for c, r in kids.get(todo.pop(), []):
            total += r
            todo.append(c)
    return total * os.sysconf("SC_PAGE_SIZE") / 1e6


out = []
for quality in ("preview", "final"):
    for name, plan in JOBS.items():
        f = d / "plan.json"
        f.write_text(json.dumps(plan))
        import shutil
        shutil.rmtree(d / ".zfx-cache", ignore_errors=True)
        t, peak = time.time(), 0
        p = subprocess.Popen([sys.executable, "-m", "zfx", "render", str(f), str(d / "o.mp4"), "--quality", quality],
                             cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        while p.poll() is None:
            try:
                peak = max(peak, tree_rss(p.pid))
            except OSError:
                pass
            time.sleep(0.2)
        row = {"job": name, "quality": quality, "seconds": round(time.time() - t, 1), "peak_mb": round(peak), "ok": p.returncode == 0}
        print(row, flush=True)
        out.append(row)
print(platform.platform(), os.cpu_count(), "cores")
(d / "bench.json").write_text(json.dumps(out, indent=1))
