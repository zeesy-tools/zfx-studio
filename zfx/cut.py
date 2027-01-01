"""Tighten a talking video: dead air, filler sounds and repeated takes."""
import re
from difflib import SequenceMatcher
from pathlib import Path
from .captions import load_words
import numpy as np
from .core import ZfxError, audio_envelope, even, probe, run

FILLERS = {"um", "umm", "uh", "uhh", "uhm", "erm", "hmm", "hmmm", "mmm", "aaa", "aah", "emm", "ummm", "ہمم", "اں", "اممم", "آں"}
END = ".?!۔؟"


def _plain(w):
    return re.sub(r"[^\w]", "", w.lower())


def silences(video, noise=-32.0, gap=0.6):
    err = run(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af", f"silencedetect=noise={noise}dB:d={gap}", "-f", "null", "-"]).stderr.decode(errors="replace")
    a = [max(0.0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    b = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    return list(zip(a, b + [float("inf")] * (len(a) - len(b))))


def phrases(words, gap=0.55):
    """Sentences, split at punctuation or a pause."""
    out, cur = [], []
    for w in words:
        if cur and (w["start"] - cur[-1]["end"] > gap or cur[-1]["word"][-1] in END or cur[-1].get("eos")):
            out.append(cur)
            cur = []
        cur.append(w)
    return out + ([cur] if cur else [])


def retakes(words, within=14.0):
    """Lines said again straight after: the earlier attempt is offered for removal. Short echoes are left alone."""
    ph, out = phrases(words), []
    for i, p in enumerate(ph):
        a = [_plain(w["word"]) for w in p]
        if len(a) < 3:
            continue
        for q in ph[i + 1:i + 4]:
            if q[0]["start"] - p[-1]["end"] > within:
                break
            b = [_plain(w["word"]) for w in q]
            n = min(len(a), len(b))
            same = SequenceMatcher(None, a[:n], b[:n]).ratio()
            if n >= 3 and same >= 0.75 and len(b) >= len(a) * 0.7:
                out.append({"start": p[0]["start"], "end": q[0]["start"] - 0.05, "text": " ".join(w["word"] for w in p),
                            "kept": " ".join(w["word"] for w in q), "match": round(same, 2)})
                break
    return out


def plan(video, words=None, gap=0.6, noise=-32.0, pad=0.12, fillers=True, drop=()):
    """Parts to keep as [(start, end)] and a list of what goes. drop: extra (start, end) ranges, e.g. approved retakes."""
    dur = probe(video)["dur"]
    # no breath is kept at the very start and end of the clip
    gone = [(0.0 if a < 0.05 else a + pad, dur if b >= dur - 0.15 else b - pad, "silence") for a, b in silences(video, noise, gap)]
    if words:  # music or room noise hides silence from the loudness test; long gaps between words still count
        edges = [0.0] + [x for w in words for x in (w["start"], w["end"])] + [dur]
        env, _ = audio_envelope(video, 20, dur)
        level = lambda a, b: float(np.mean(env[int(a * 20):max(int(a * 20) + 1, int(b * 20))]))
        voice = np.median([level(w["start"], w["end"]) for w in words])
        # quiet gaps only: a loud gap is speech the transcript missed, and must stay
        gone += [(a + pad * 2, b - pad * 2, "pause") for a, b in zip(edges[::2], edges[1::2]) if b - a > max(gap, 0.6) + 0.5 and level(a + 0.2, b - 0.2) < voice * 0.3]
        if fillers:
            gone += [(w["start"], w["end"], "filler") for w in words if _plain(w["word"]) in FILLERS]
        # never cut into a spoken word
        safe = []
        for a, b, why in gone:
            if why == "silence":
                for w in words:
                    if w["start"] < b and a < w["end"] and w["end"] - w["start"] < 1.5:
                        if w["start"] - a >= b - w["end"]:
                            b = min(b, w["start"] - 0.04)
                        else:
                            a = max(a, w["end"] + 0.04)
            safe.append((a, b, why))
        gone = safe
    gone += [(float(a), float(b), "chosen") for a, b in drop]
    gone = sorted((max(0.0, a), min(dur, b), why) for a, b, why in gone if b - a > 0.08)
    keep, t = [], 0.0
    for a, b, _ in gone:
        if a - t > 0.1:
            keep.append((round(t, 3), round(a, 3)))
        t = max(t, b)
    if dur - t > 0.1:
        keep.append((round(t, 3), round(dur, 3)))
    if not keep:
        raise ZfxError("Everything was detected as silence. Use a lower --noise, e.g. -45")
    return keep, gone


def remap(words, keep):
    """Word times after the cut; words that were cut are dropped."""
    out, off = [], 0.0
    for a, b in keep:
        for w in words:
            if a <= (w["start"] + w["end"]) / 2 < b:
                out.append({**w, "start": round(off + max(0.0, w["start"] - a), 3), "end": round(off + min(b, w["end"]) - a, 3)})
        off += b - a
    return out


def apply(video, out, keep, voice_filter="", short=None):
    """Write the cut video with tiny audio fades at each joint, so there are no clicks."""
    info = probe(video)
    fps = min(60.0, info["fps"])
    small = ""
    if short and min(info["w"], info["h"]) > short:  # a working copy: still larger than the finished video
        k = short / min(info["w"], info["h"])
        small = f"scale={even(info['w'] * k)}:{even(info['h'] * k)}:flags=area,"
    g = [f"[0:v]{small}fps={fps:.5f},split={len(keep)}" + "".join(f"[i{i}]" for i in range(len(keep)))]
    if info["audio"]:
        g.append(f"[0:a]aresample=48000,asplit={len(keep)}" + "".join(f"[j{i}]" for i in range(len(keep))))
    for i, (a, b) in enumerate(keep):
        g.append(f"[i{i}]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}]")
        if info["audio"]:
            g.append(f"[j{i}]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.015,afade=t=out:st={max(0, b - a - 0.015):.3f}:d=0.015[a{i}]")
    n, au = len(keep), int(info["audio"])
    g.append("".join(f"[v{i}]" + (f"[a{i}]" if au else "") for i in range(n)) + f"concat=n={n}:v=1:a={au}[v]" + ("[a0x]" if au else ""))
    if au:
        g.append(f"[a0x]{voice_filter or 'anull'}[a]")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-filter_complex", ";".join(g), "-map", "[v]", *(["-map", "[a]", "-c:a", "aac", "-b:a", "256k"] if au else []),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", *color_args(info), str(tmp)])
    tmp.replace(out)
    return out


def color_args(info):
    """HDR clips stay 10-bit until the engine tone-maps them."""
    if info.get("hdr"):
        return ["-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020", "-color_trc", info.get("trc") or "arib-std-b67", "-colorspace", "bt2020nc"]
    return ["-pix_fmt", "yuv420p"]


def cut_file(video, out, words=None, gap=0.6, noise=-32.0, fillers=True, retake=False, short=None):
    """One call: cut, save, and return a report. Repeated takes are only removed when retake=True."""
    wl = load_words(words) if words else []
    found = retakes(wl)
    keep, gone = plan(video, wl, gap, noise, fillers=fillers, drop=[(r["start"], r["end"]) for r in found] if retake else ())
    apply(video, out, keep, short=short)
    return keep, {"input_s": round(probe(video)["dur"], 2), "output_s": round(sum(b - a for a, b in keep), 2), "parts": len(keep),
                  "fillers_cut": sum(g[2] == "filler" for g in gone), "retakes_found": found, "retakes_cut": bool(retake and found)}, remap(wl, keep)
