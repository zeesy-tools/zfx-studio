"""Builds test clips. Audio is synthesised here (no recordings, no music). Footage is either a generated scene or,
if --face VIDEO is given, a trim of that video (you must have the right to use it)."""
import argparse, math, subprocess, wave
from pathlib import Path
import numpy as np


def speechlike(path, dur, rate=48000, seed=1):
    rng = np.random.default_rng(seed)
    t = np.arange(int(dur * rate)) / rate
    a = np.zeros_like(t)
    s = 0.2
    while s < dur - 0.3:
        n = rng.uniform(0.18, 0.42)
        m = (t >= s) & (t < s + n)
        f = rng.uniform(140, 260)
        a[m] = (np.sin(2 * math.pi * f * t[m]) + 0.4 * np.sin(4 * math.pi * f * t[m])) * np.sin(math.pi * (t[m] - s) / n) ** 2 * rng.uniform(0.15, 0.4)
        s += n + rng.uniform(0.05, 0.3)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--face")
    ap.add_argument("--seconds", type=float, default=12)
    a = ap.parse_args()
    d = Path(a.out_dir)
    d.mkdir(parents=True, exist_ok=True)
    speechlike(d / "speech.wav", a.seconds)
    enc = ["-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"]
    sub = ["ffmpeg", "-v", "error", "-y"]
    subprocess.run(sub + ["-f", "lavfi", "-i", f"testsrc2=s=1280x720:r=30:d={a.seconds}", "-i", str(d / "speech.wav"), *enc, str(d / "scene.mp4")], check=True)
    if a.face:
        subprocess.run(sub + ["-ss", "2", "-t", str(a.seconds), "-i", a.face, "-i", str(d / "speech.wav"), "-map", "0:v", "-map", "1:a", *enc, str(d / "face.mp4")], check=True)


if __name__ == "__main__":
    main()
