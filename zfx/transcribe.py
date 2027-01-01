"""Speech to word-timed text on this computer with faster-whisper (MIT). The model downloads once, then works offline."""
import json
import re
from pathlib import Path
from .captions import to_srt
import numpy as np
from .core import ZfxError, probe, run
from .roman import fix_names, phrases, to_roman

MODELS = {"tiny": "75 MB, rough", "base": "145 MB, fine for clear English", "small": "480 MB, the default for Urdu", "turbo": "1.6 GB, clearly better Urdu, used by itself when already downloaded", "medium": "1.5 GB, slow, tight on 8 GB memory"}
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
    if lang == "auto":
        odds = dict(model.detect_language(sound, vad_filter=True)[2])
        # Urdu mixed with English words scores as weak English; real English leaves almost nothing for Urdu and its sister languages
        lang = "roman" if sum(odds.get(k, 0) for k in ("ur", "hi", "pa", "sd")) > 0.1 or odds.get("en", 0) < 0.5 else "english"
        log(f"Detected: {lang}")
    code = {"english": "en", "urdu": "ur", "roman": "hi" if route == "phonetic" else "ur"}[lang]
    segs, _ = model.transcribe(sound, language=code, word_timestamps=True, vad_filter=True, beam_size=5,
                               condition_on_previous_text=False)
    words = []
    for s in segs:
        for w in s.words or []:
            t = w.word.strip()
            if lang == "roman":
                t = to_roman(t)
            if not t or DEVANAGARI.search(t):
                continue
            words.append({"word": t, "start": round(float(w.start), 3), "end": round(float(max(w.end, w.start + 0.05)), 3), "p": round(float(w.probability), 2)})
        if words:
            words[-1]["eos"] = True  # the model ended a line here; kept because Urdu speech comes back without full stops
        log(f"  {s.end:6.1f}s")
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
