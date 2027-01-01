"""Speech to word-timed text on this computer with faster-whisper (MIT). The model downloads once, then works offline."""
import json
import re
from pathlib import Path
from .captions import to_srt
import numpy as np
from .core import ZfxError, probe, run
from .roman import fix_names, phrases, to_roman

MODELS = {"tiny": "75 MB, rough", "base": "145 MB, fine for clear English", "small": "480 MB, the default for Urdu", "turbo": "1.6 GB, clearly better Urdu, used by itself when already downloaded", "medium": "1.5 GB, slow, tight on 8 GB memory"}
RATE = 16000
LANGS = ("auto", "english", "roman", "urdu")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def _model(size):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise ZfxError("Speech to text is not installed. Run: bash scripts/setup.sh")
    kw = dict(device="cpu", compute_type="int8", cpu_threads=4)
    try:
        return WhisperModel(size, local_files_only=True, **kw)
    except Exception:
        print(f"Downloading the speech model '{size}' ({MODELS[size]}). This happens once.")
        try:
            return WhisperModel(size, **kw)
        except Exception as e:
            raise ZfxError(f"Could not download the speech model: {e}. Connect to the internet once, or pass your own transcript (.srt or words.json)")


def _best():
    """turbo when it is on this computer already, else small: no surprise 1.6 GB download."""
    try:
        from faster_whisper.utils import download_model
        download_model("turbo", local_files_only=True)
        return "turbo"
    except Exception:
        return "small"


def _urdu(odds):
    return sum(odds.get(k, 0) for k in ("ur", "hi", "pa", "sd"))


def _by_language(model, sound, step=9.0):
    """[(first sample, last sample, language)] for a video that changes language; cut at the quietest moment near each step."""
    cuts, n = [0], len(sound)
    while n - cuts[-1] > step * 1.5 * RATE:
        a = cuts[-1] + int((step - 2.5) * RATE)
        part = np.abs(sound[a:a + 5 * RATE])
        k = RATE // 5
        loud = np.convolve(part[:len(part) // 160 * 160].reshape(-1, 160).mean(1), np.ones(k // 160), "valid")
        cuts.append(a + int(loud.argmin()) * 160 + k // 2)
    out = []
    for a, b in zip(cuts, cuts[1:] + [n]):
        k = "roman" if _urdu(dict(model.detect_language(sound[a:b])[2])) > 0.25 else "english"
        if out and out[-1][2] == k:
            out[-1] = (out[-1][0], b, k)
        else:
            out.append((a, b, k))
    return out


def _listen(model, sound, lang, route, log, at=0.0):
    """Words of one stretch in one language; `at` is where the stretch begins in the video."""
    code = {"english": "en", "urdu": "ur", "roman": "hi" if route == "phonetic" else "ur"}[lang]
    segs, _ = model.transcribe(sound, language=code, word_timestamps=True, vad_filter=True, beam_size=5, condition_on_previous_text=False)
    words = []
    for s in segs:
        for w in s.words or []:
            heard = w.word.strip()
            t = to_roman(heard) if lang == "roman" else heard
            stray = lang != "urdu" and any(ch.isalpha() and ch > ("\x7f" if lang == "roman" else "\u024f") for ch in t)
            if not t or stray or DEVANAGARI.search(t):  # letters of a third language are the model guessing at noise
                continue
            words.append({"word": t, "start": round(at + float(w.start), 3), "end": round(at + float(max(w.end, w.start + 0.05)), 3), "p": round(float(w.probability), 2)})
            if lang == "roman" and re.search(r"[\u0600-\u06FF]", heard):
                words[-1]["urdu"] = heard  # what was really heard: lets you correct the Roman spelling
        if words:
            words[-1]["eos"] = True  # the model ended a line here; kept because Urdu speech comes back without full stops
        log(f"  {at + s.end:6.1f}s")
    return words


def transcribe(video, lang="auto", size=None, names="", route="urdu", log=print):
    """Word list [{word,start,end,p}] plus the language used.
    lang: english, roman (Roman Urdu), urdu (Urdu script), auto (English stays English, Urdu becomes Roman Urdu).
    route for roman: 'urdu' goes through Urdu script (better on real speech); 'phonetic' goes by sound.
    names: brand and people names, used afterwards to fix spelling."""
    if lang not in LANGS:
        raise ZfxError(f"language must be one of {', '.join(LANGS)}")
    if size and size not in MODELS:
        raise ZfxError(f"model must be one of {', '.join(MODELS)}")
    if route not in ("phonetic", "urdu"):
        raise ZfxError("route must be phonetic or urdu")
    if not probe(video)["audio"]:
        raise ZfxError("This video has no sound, so there is nothing to transcribe")
    model = _model(size or ("base" if lang == "english" else _best()))
    # read with our own ffmpeg: faster-whisper's reader breaks with some versions of PyAV
    sound = np.frombuffer(run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]).stdout, np.float32)
    spans = None
    if lang == "auto":
        odds = dict(model.detect_language(sound, vad_filter=True)[2])
        # Urdu mixed with English words scores as weak English; real English leaves almost nothing for Urdu and its sister languages
        lang = "roman" if _urdu(odds) > 0.1 or odds.get("en", 0) < 0.5 else "english"
        log(f"Detected: {lang}")
        if lang == "english":  # only the start was heard: an English question may have an Urdu answer
            words = _listen(model, sound, "english", route, log)
            if words and np.mean([w["p"] < 0.5 for w in words]) < 0.2:
                spans = []
            else:
                spans = _by_language(model, sound)
                log("Detected: " + ", ".join(f"{k} {x / RATE:.0f}-{y / RATE:.0f}s" for x, y, k in spans))
                lang = "roman" if any(k == "roman" for *_, k in spans) else "english"
    if spans != []:
        words = [w for x, y, k in spans or [(0, len(sound), lang)] for w in _listen(model, sound[x:y], k, route, log, x / RATE)]
    if not words:
        raise ZfxError("No speech was found. If there is speech, try a larger model with --model")
    words = _tidy(words)
    if lang == "roman":
        words = phrases(words)
    return _capital(fix_names(words, names) if lang != "urdu" else words), lang


def _tidy(words):
    """Join loose punctuation, drop stuck repeats, keep times in order, start sentences with a capital."""
    out = []
    for w in words:
        if out and not re.search(r"\w", w["word"]):
            out[-1]["word"] += w["word"]
            if w.get("eos"):
                out[-1]["eos"] = True
            continue
        if len(out) >= 4 and all(x["word"].lower() == w["word"].lower() for x in out[-4:]):
            continue
        if out and w["start"] < out[-1]["end"]:
            out[-1]["end"] = max(out[-1]["start"] + 0.04, w["start"])
        out.append(w)
    return out


def _capital(out):
    first = True
    for w in out:
        if first and w["word"][:1].isascii():
            w["word"] = w["word"][:1].upper() + w["word"][1:]
        first = w["word"][-1:] in ".?!۔؟" or w.get("eos", False)
    return out


def save(words, out, lang, srt=True):
    """words.json for editing and rendering, and an .srt next to it for review."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"language": lang, "words": words}, ensure_ascii=False, indent=1), encoding="utf-8")
    if srt:
        out.with_suffix(".srt").write_text(to_srt(words), encoding="utf-8")
    weak = [w for w in words if w.get("p", 1) < 0.45]
    return {"words": str(out), "language": lang, "count": len(words), "check_these": [f"{w['start']:.1f}s {w['word']}" for w in weak[:25]]}
