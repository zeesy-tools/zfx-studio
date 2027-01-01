#!/usr/bin/env python3
"""Mac only. Speaks a known text in several system voices, then measures: words heard wrongly, and words lost or clipped by `zfx cut`.
voices.py WORKDIR [voice ...]   The audio is made on the spot and never published."""
import json, re, subprocess, sys
from difflib import SequenceMatcher
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from zfx import cut, transcribe  # noqa: E402

SAY = ("Good morning. Today I will show you three simple ways to edit a video. [[slnc 1800]] First, choose the best ten seconds. [[slnc 1500]] "
       "Um, second, remove every long pause. [[slnc 1400]] Third, add captions that people can read. [[slnc 900]] "
       "Third, add captions that people can read easily. [[slnc 1600]] Thank you for watching.")
TRUE = re.sub(r"\[\[.*?\]\]", " ", SAY)
NUM = {"10": "ten", "3": "three", "1": "one", "2": "two"}
plain = lambda s: [NUM.get(w, w) for w in re.sub(r"[^a-z0-9 ]", " ", s.lower()).split()]


def wrong(a, b):
    """Share of the true words that were not heard in order."""
    return 1 - sum(m.size for m in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()) / len(a)


quiet = lambda *_: None

if __name__ == "__main__":
    work = Path(sys.argv[1])
    work.mkdir(parents=True, exist_ok=True)
    for v in sys.argv[2:] or ["Samantha", "Daniel", "Rishi", "Tessa"]:
        wav, clip, out = work / f"{v}.aiff", work / f"{v}.mp4", work / f"{v}_cut.mp4"
        subprocess.run(["say", "-v", v, "-o", str(wav), SAY], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=gray:s=320x568:r=30", "-i", str(wav), "-shortest", "-c:v", "libx264",
                        "-preset", "ultrafast", "-c:a", "aac", str(clip)], check=True)
        words, lang = transcribe.transcribe(str(clip), log=quiet)
        f = work / f"{v}.json"
        f.write_text(json.dumps(words))
        _, rep, _ = cut.cut_file(str(clip), str(out), str(f), retake=True)
        again, _ = transcribe.transcribe(str(out), log=quiet)
        text = lambda ws: plain(" ".join(w["word"] for w in ws))
        print(v, lang, f"| heard wrong {wrong(plain(TRUE), text(words)):.0%} | {rep['input_s']}s -> {rep['output_s']}s, fillers {rep['fillers_cut']}, retakes {len(rep['retakes_found'])}")
        print("   after:", " ".join(w["word"] for w in again), flush=True)
