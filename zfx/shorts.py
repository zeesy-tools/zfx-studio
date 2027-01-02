"""One long talk to several short videos: finds passages that stand on their own, then edits the chosen ones."""
import json
import re
from pathlib import Path
import numpy as np
from .captions import load_words
from .core import ZfxError, file_key, probe, run
from .cut import END, color_args, phrases
from .director import ASK, GREET, NUMBER, clean_line, edit, loud_words, moments, plain, stamp, sure

# a passage that starts with one of these needs the sentence before it
LEANS = set("and so but because then also or which aur lekin magar kyunke kyunki isliye islye phir toh to ya balke jaise اور لیکن مگر کیونکہ پھر تو یا".split())


def find(words, loud, dur, most=5, shortest=20.0, longest=60.0):
    """The best passages, strongest first. Each says why it was chosen. Rules only: whoever reads the text decides."""
    lines, strength = phrases(words), {id(w): k for w, k in zip(words, loud)}
    found = [m for m in moments(words, loud) if m["kind"] != "sticker"]
    at = np.array([m["at"] for m in found])
    opening, closing = [], []
    for i, p in enumerate(lines):
        s, why, first = 0.0, [], plain(p[0]["word"])
        if p[-1]["word"][-1] in "?؟" or (first in ASK and len(p) <= 12):
            s, why = s + 1.0, why + ["opens with a question"]
        if any(NUMBER.fullmatch(plain(w["word"])) for w in p):
            s, why = s + 0.6, why + ["a number in the first line"]
        force = float(np.mean([strength[id(w)] for w in p]))
        if force > 1.12:
            s, why = s + min(0.6, (force - 1) * 2), why + ["said with force"]
        s += 0.3 if 3 <= len(p) <= 12 else -0.2
        s -= 1.0 if {plain(w["word"]) for w in p} & GREET else 0
        s -= 0.8 if first in LEANS else 0
        s -= 0 if sure(p) else 0.5
        opening.append((s, why))
        rest = lines[i + 1][0]["start"] - p[-1]["end"] if i + 1 < len(lines) else 9.0
        done = p[-1]["word"][-1] in END
        e, why = (0.4 if done else 0) + (0.4 if rest > 0.9 else 0), []
        if i + 1 < len(lines) and plain(lines[i + 1][0]["word"]) in LEANS:
            e -= 0.4
        elif rest > 0.9:
            why = ["ends at a pause"]
        closing.append((e, why))
    talk, options = np.array([sum(w["end"] - w["start"] for w in p) for p in lines]), []
    for i, p in enumerate(lines):
        for j in range(i, len(lines)):
            a, b = p[0]["start"], lines[j][-1]["end"]
            if b - a > longest:
                break
            if b - a < shortest:
                continue
            inside = int(((at >= a) & (at < b)).sum())
            s = opening[i][0] + closing[j][0] + min(0.8, inside * 0.2 * 30 / (b - a)) + 0.8 * min(1.0, float(talk[i:j + 1].sum()) / (b - a)) - 0.008 * abs(b - a - 35)
            options.append((s, i, j, inside))
    out = []
    for s, i, j, inside in sorted(options, key=lambda o: -o[0]):
        a, b = lines[i][0]["start"], lines[j][-1]["end"]
        if any(a < o["end"] and o["start"] < b for o in out):
            continue
        said = [w for p in lines[i:j + 1] for w in p]
        out.append({"start": round(a, 2), "end": round(b, 2), "seconds": round(b - a, 1), "score": round(s, 2), "title": clean_line(lines[i], 8),
                    "why": opening[i][1] + closing[j][1] + ([f"{inside} strong moments"] if inside > 1 else []), "text": " ".join(w["word"] for w in said)})
        if len(out) == most:
            break
    return out


def read_picks(text):
    """'1,3' are numbers from the list; '12.5-48' or '2:10-2:55' are times in the long video."""
    def sec(x):
        n = 0.0
        for q in x.split(":"):
            n = n * 60 + float(q)
        return n
    out = []
    for x in filter(None, (x.strip() for x in text.split(","))):
        m = re.fullmatch(r"([\d:.]+)\s*-\s*([\d:.]+)", x)
        try:
            out.append((sec(m[1]), sec(m[2])) if m else int(x))
        except ValueError:
            raise ZfxError(f"Cannot read {x!r}. Use numbers from the list (1,3) or times (2:10-2:55)")
    if not out:
        raise ZfxError("Nothing to make. Use numbers from the list (1,3) or times (2:10-2:55)")
    return out


def piece(video, a, b, out):
    """Copy one passage to its own file, in full quality, without reading the whole long video."""
    info, tmp = probe(video), Path(out).with_suffix(".tmp.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-i", str(video), "-t", f"{b - a:.3f}", "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
         *color_args(info), "-c:a", "aac", "-b:a", "256k", str(tmp)])
    tmp.replace(out)


def shorts(video, out_dir, make=None, most=5, shortest=20.0, longest=60.0, lang="auto", model=None, names="", words=None, log=print, **look):
    """Without `make`: list the best passages. With it: cut those and take each one to its own storyboard. `look` goes to the director."""
    src, out = Path(video).expanduser().resolve(), Path(out_dir)
    dur = probe(src)["dur"]
    if not 5 <= shortest < longest <= 180:
        raise ZfxError("--min and --max must be between 5 and 180 seconds, and --min the smaller one")
    if most < 1:
        raise ZfxError("-n must be at least 1")
    picks = read_picks(make) if make else None
    out.mkdir(parents=True, exist_ok=True)
    wf, lf, tag = out / "words.json", out / "shorts.json", file_key(src)
    known = json.loads(lf.read_text(encoding="utf-8")) if lf.is_file() else {}
    if words:
        wl = load_words(Path(words).expanduser())
    elif wf.is_file() and known.get("video") == tag:  # also keeps corrections made by hand
        wl = load_words(wf)
    else:
        from .transcribe import save, transcribe
        log("Listening to the whole video; this is the slow part and happens once")
        wl, lang = transcribe(src, lang, model, names, log=log)
        save(wl, wf, lang)
    if not wl:
        raise ZfxError("No speech found. Shorts are chosen from what is said; for footage without speech use zfx montage")
    if words:
        from .transcribe import save
        save(wl, wf, lang)
    if picks is None or (known.get("video") != tag and any(isinstance(p, int) for p in picks)):
        found = find(wl, loud_words(wl, src, dur), dur, most, shortest, longest)
        known = {"video": tag, "shorts": [{"n": i, **f} for i, f in enumerate(found, 1)]}
        lf.write_text(json.dumps(known, indent=1, ensure_ascii=False), encoding="utf-8")
        md = [f"## {f['n']}. {f['title']}\n\n{stamp(f['start'])} to {stamp(f['end'])}, {f['seconds']} s. {'; '.join(f['why']).capitalize()}.\n\n{f['text']}\n" for f in known["shorts"]]
        (out / "shorts.md").write_text("\n".join(md) or "No passage of this length found.\n", encoding="utf-8")
    if picks is None:
        return {"length": round(dur, 1), "words": str(wf), "shorts": known["shorts"], "page": str(out / "shorts.md"),
                "next": "Read the passages, fix the edges where a thought is cut, and show them. After a yes: zfx shorts VIDEO --make 1,3 or --make 2:10-2:55"}
    if not known:
        lf.write_text(json.dumps({"video": tag, "shorts": []}), encoding="utf-8")
    have, done = {f["n"]: f for f in known.get("shorts", [])}, []
    for p in picks:
        if isinstance(p, int) and p not in have:
            raise ZfxError(f"There is no short {p}. The list has {len(have)}")
        a, b = (have[p]["start"], have[p]["end"]) if isinstance(p, int) else p
        if not 0 <= a < b <= dur + 0.5 or b - a < 3:
            raise ZfxError(f"{stamp(a)}-{stamp(b)} is not inside the video, or shorter than 3 seconds")
        done.append((p, a, b))
    made = []
    for k, (p, a, b) in enumerate(done, 1):
        name = f"short-{p}" if isinstance(p, int) else f"short-{int(a)}-{int(b)}"
        log(f"Short {k} of {len(done)}: {stamp(a)} to {stamp(b)}")
        mine = [w for w in wl if a - 0.05 <= (w["start"] + w["end"]) / 2 <= b + 0.05]
        if not mine:
            raise ZfxError(f"Nobody speaks between {stamp(a)} and {stamp(b)}")
        before = max((w["end"] for w in wl if w["start"] < mine[0]["start"]), default=0.0)
        after = min((w["start"] for w in wl if w["start"] > mine[-1]["start"]), default=dur)
        # a breath of room at both ends, but never a piece of the neighbour's word
        x, y = max(0.0, min(before, mine[0]["start"]), mine[0]["start"] - 0.15), min(dur, max(after, mine[-1]["end"]), mine[-1]["end"] + 0.35)
        d = out / name
        d.mkdir(exist_ok=True)
        piece(src, x, y, d / "0-part.mp4")
        (d / "0-words.json").write_text(json.dumps({"words": [{**w, "start": round(max(0.0, w["start"] - x), 3), "end": round(w["end"] - x, 3)} for w in mine]}, ensure_ascii=False), encoding="utf-8")
        made.append({"short": name, **edit(d / "0-part.mp4", d, lang=lang, words=d / "0-words.json", log=lambda m: log("   " + m), **look)})
    you = [m.pop("you") for m in made][0]
    return {"made": made, "you": you, "next": "Improve each plan.json, show the storyboards, wait for a yes for each one, then zfx render"}
