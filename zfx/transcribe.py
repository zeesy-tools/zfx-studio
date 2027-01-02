"""Speech to word-timed text on this computer with faster-whisper (MIT). The model downloads once, then works offline."""
import hashlib
import json
import re
from pathlib import Path
from .captions import to_srt
import numpy as np
from .core import ZfxError, probe, run
from .roman import fix_names, phrases, to_roman

MODELS = {"tiny": "75 MB, rough", "base": "145 MB, fine for clear English", "small": "480 MB, the default for Urdu", "turbo": "1.6 GB, clearly better Urdu, used by itself when already downloaded", "medium": "1.5 GB, slow, tight on 8 GB memory"}
# The exact version of each model on Hugging Face and the SHA-256 of its model.bin: a changed file is refused, not run
PINNED = {"tiny": ("d90ca5fe260221311c53c58e660288d3deb8d356", "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1"),
          "base": ("ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66", "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9"),
          "small": ("536b0662742c02347bc0e980a01041f333bce120", "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"),
          "medium": ("08e178d48790749d25932bbc082711ddcfdfbc4f", "9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae"),
          "turbo": ("0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf", "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da")}
RATE = 16000
LANGS = ("auto", "english", "roman", "urdu")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")


def _on_disk(size):
    """Folder of a model that is on this computer already, or None. Never goes online."""
    from faster_whisper.utils import download_model
    for rev in (PINNED[size][0], None):
        try:
            return download_model(size, local_files_only=True, revision=rev)
        except Exception:
            pass


def verify(file, sha):
    """Delete a downloaded file that is not the expected one, and say so."""
    h = hashlib.sha256()
    with open(file, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    if h.hexdigest() != sha:
        real = Path(file).resolve()
        Path(file).unlink()
        real.unlink(missing_ok=True)
        raise ZfxError("The downloaded speech model does not have the expected SHA-256. It was deleted and not used. Try again on another connection.")


def _download(size):
    from faster_whisper.utils import download_model
    print(f"Downloading the speech model '{size}' ({MODELS[size]}) from Hugging Face. This happens once.")
    try:
        folder = download_model(size, revision=PINNED[size][0])
    except Exception as e:
        raise ZfxError(f"Could not download the speech model: {e}. Connect to the internet once, or pass your own transcript (.srt or words.json)")
    verify(Path(folder) / "model.bin", PINNED[size][1])
    return folder


def _model(size):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise ZfxError("Speech to text is not installed. Run: bash install.sh")
    return WhisperModel(_on_disk(size) or _download(size), device="cpu", compute_type="int8", cpu_threads=4)


def _best():
    """turbo when it is on this computer already, else small: no surprise 1.6 GB download."""
    try:
        return "turbo" if _on_disk("turbo") else "small"
    except ImportError:
        return "small"


def _urdu(odds):
    return sum(odds.get(k, 0) for k in ("ur", "hi", "pa", "sd"))


def _pieces(sound, step=9.0):
    """[(first sample, last sample)] of about nine seconds, cut at the quietest moment near each step."""
    cuts, n = [0], len(sound)
    while n - cuts[-1] > step * 1.5 * RATE:
        a = cuts[-1] + int((step - 2.5) * RATE)
        part = np.abs(sound[a:a + 5 * RATE])
        k = RATE // 5
        loud = np.convolve(part[:len(part) // 160 * 160].reshape(-1, 160).mean(1), np.ones(k // 160), "valid")
        cuts.append(a + int(loud.argmin()) * 160 + k // 2)
    return list(zip(cuts, cuts[1:] + [n]))


def _by_language(model, sound, pieces):
    """[(first sample, last sample, language)] for a video that changes language; neighbours in one language are joined."""
    out = []
    for a, b in pieces:
        k = "roman" if _urdu(dict(model.detect_language(sound[a:b])[2])) > 0.25 else "english"
        if out and out[-1][2] == k:
            out[-1] = (out[-1][0], b, k)
        else:
            out.append((a, b, k))
    return out


def _trust(words):
    return float(np.mean([w["p"] for w in words])) if words else 0.0


def _doubted(model, sound, words, pieces, route, log):
    """Asked for English, the model translates Urdu or leaves it out instead of writing what was said, but its doubt shows it.
    Doubtful pieces are heard again as Urdu and the surer text stays. Returns (words, was any piece changed)."""
    power = [float(np.sqrt(np.mean(sound[a:b] ** 2))) for a, b in pieces]
    mine = [[w for w in words if a <= (w["start"] + w["end"]) / 2 * RATE < b] for a, b in pieces]
    usual, changed = float(np.median(power)), False
    for i, (a, b) in enumerate(pieces):
        thin = len(mine[i]) < (b - a) / RATE * 0.7 and power[i] > usual * 0.5  # sound, but hardly a word
        if b - a < 2 * RATE or not (thin or mine[i] and _trust(mine[i]) < 0.65):
            continue
        other = _listen(model, sound[a:b], "roman", route, log, a / RATE)
        if len(other) > 3 and _trust(other) > (0.7 if thin else _trust(mine[i]) + 0.03):
            before = [w for w in mine[i] if w["end"] <= other[0]["start"] + 0.1]
            after = [w for w in mine[i] if w["start"] >= other[-1]["end"] - 0.1]
            # a real English sentence beside the Urdu is kept: the second listening may skip it
            mine[i], changed = [*(before if _trust(before) > 0.55 else []), *other, *(after if _trust(after) > 0.55 else [])], True
    return [w for m in mine for w in m], changed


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
    if lang != "auto":
        words = _listen(model, sound, lang, route, log)
    else:
        odds, pieces, spans = dict(model.detect_language(sound, vad_filter=True)[2]), _pieces(sound), None
        # Urdu mixed with English words scores as weak English; real English leaves almost nothing for Urdu and its sister languages
        lang = "roman" if _urdu(odds) > 0.1 or odds.get("en", 0) < 0.5 else "english"
        if lang == "english" and len(pieces) > 1:  # only the start was heard: look in a few more places
            spots = {int(i) for i in np.linspace(0, len(pieces) - 1, min(6, len(pieces)))}
            if any(_urdu(dict(model.detect_language(sound[slice(*pieces[i])])[2])) > 0.25 for i in spots):
                spans = _by_language(model, sound, pieces)
                lang = "roman"
        log(f"Detected: {lang}" if spans is None else "Detected: " + ", ".join(f"{k} {x / RATE:.0f}-{y / RATE:.0f}s" for x, y, k in spans))
        words, mixed = [], lang == "roman"
        for x, y, k in spans or [(0, len(sound), lang)]:
            got = _listen(model, sound[x:y], k, route, log, x / RATE)
            if k == "english":
                got, changed = _doubted(model, sound, got, [p for p in pieces if x <= p[0] < y], route, log)
                mixed |= changed
            words += got
        lang = "roman" if mixed else "english"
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
