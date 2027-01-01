"""Fix the raw footage before editing: shake, picture noise, HDR, voice."""
import tempfile
from pathlib import Path
import cv2
import numpy as np
from .core import ZfxError, even, filters, probe, read_frames, run, tonemap_vf
from .sound import voice_chain

LEVELS = {"light": (8, 4.0, 0.05, 0.15), "normal": (14, 6.0, 0.1, 0.3), "strong": (24, 10.0, 0.2, 0.8)}  # stabilise smoothing in frames; denoise: inside the frame, over time (two limits)


def measure(video, seconds=12.0):
    """Shake, noise, brightness and sharpness from a few short samples. Numbers are relative, for choosing repairs."""
    info = probe(video)
    w = 320
    h = even(info["h"] * w / info["w"])
    shake, noise, light, sharp = [], [], [], []
    spots = [info["dur"] * f for f in (0.15, 0.5, 0.8)]
    for at in spots:
        prev, path = None, []
        for fr in read_frames(video, w, h, 15, start=max(0, at - seconds / 6), count=int(15 * seconds / 3), vf=f"{tonemap_vf(info)}scale={w}:{h}"):
            g = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY).astype(np.float32)
            if prev is not None:
                (dx, dy), ok = cv2.phaseCorrelate(prev, g, cv2.createHanningWindow((w, h), cv2.CV_32F))
                if ok > 0.1:
                    path.append((dx, dy))
            hp = np.abs(g - cv2.GaussianBlur(g, (0, 0), 1.2))
            noise.append(float(np.percentile(hp, 30)))
            sharp.append(float(cv2.Laplacian(g, cv2.CV_32F).var()))
            light.append(float(g.mean()) / 255)
            prev = g
        if len(path) > 4:
            d = np.array(path)
            smooth = np.stack([np.convolve(d[:, i], np.ones(5) / 5, "same") for i in range(2)], 1)
            shake.append(float(np.abs(d - smooth).mean()))  # jitter, not deliberate panning
    return {"shake": round(float(np.median(shake)) if shake else 0.0, 3), "noise": round(float(np.median(noise)) if noise else 0.0, 2),
            "brightness": round(float(np.mean(light)) if light else 0.5, 2), "sharpness": round(float(np.median(sharp)) if sharp else 0.0, 1), "hdr": info["hdr"]}


def suggest(m):
    """Which repairs the measurements call for. Kept careful: doing nothing is better than soft footage."""
    return {"stabilize": "normal" if m["shake"] > 0.9 else "light" if m["shake"] > 0.45 else None,
            "denoise": "normal" if m["noise"] > 2.6 else "light" if m["noise"] > 1.7 else None}


def repair(video, out, stabilize=None, denoise=None, voice=None):
    """Run the chosen repairs in one encode. Each option is None, 'light', 'normal' or 'strong'."""
    for v in (stabilize, denoise):
        if v and v not in LEVELS:
            raise ZfxError(f"level must be one of {', '.join(LEVELS)}")
    info = probe(video)
    done, vf = [], []
    tone = tonemap_vf(info).rstrip(",")
    with tempfile.TemporaryDirectory() as tmp:
        if denoise:
            _, k, near, far = LEVELS[denoise]  # averages each point over time where little moves, then smooths lightly inside the frame
            vf.append("atadenoise=" + "".join(f"{i}a={near}:{i}b={far}:" for i in range(3)) + f"s=9,hqdn3d={k}:{k * 0.75}:{k * 1.5}:{k * 1.1}")
            done.append(f"picture noise ({denoise})")
        if tone:  # after the noise filter: brightening HDR first makes the grain several times stronger
            vf.append(tone)
            done.append("HDR to normal colour")
        if stabilize:
            smooth = LEVELS[stabilize][0]
            if {"vidstabdetect", "vidstabtransform"} <= filters():
                # the default binary file cannot be read back by some vid.stab builds; older builds only know text and lack the option
                text = ":fileformat=ascii" if b"fileformat" in run(["ffmpeg", "-hide_banner", "-h", "filter=vidstabdetect"]).stdout else ""
                run(["ffmpeg", "-v", "error", "-y", "-i", str(Path(video).resolve()), "-an", "-vf", f"vidstabdetect=shakiness=6:accuracy=12{text}:result=shake.trf", "-f", "null", "-"], cwd=tmp)
                vf.append(f"vidstabtransform=input=shake.trf:smoothing={smooth}:optzoom=1:interpol=bicubic,unsharp=5:5:0.4:3:3:0.2")
            else:
                vf.append("deshake=rx=32:ry=32:edge=mirror,crop=iw*0.95:ih*0.95")
            done.append(f"shake ({stabilize})")
        af = voice_chain(voice) if info["audio"] else ""
        if af:
            done.append(f"voice ({voice if isinstance(voice, str) else 'normal'})")
        if not done:
            raise ZfxError("Nothing to repair: choose --stabilize, --denoise or --voice, or use --auto")
        out = Path(out).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        part = out.with_suffix(".tmp.mp4")
        vf.append("scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p")
        run(["ffmpeg", "-v", "error", "-y", "-i", str(Path(video).resolve()), "-vf", ",".join(vf), *(["-af", af + ",aresample=48000"] if af else []),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-c:a", "aac", "-b:a", "256k", str(part)], cwd=tmp)
        part.replace(out)
    return {"output": str(out), "done": done}
