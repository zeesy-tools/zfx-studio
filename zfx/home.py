"""What ZFX remembers about its user, on this computer only: profile, house rules, finished videos, free API keys.
Kept in ~/.zfx (or $ZFX_HOME), outside the program folder, so an update never removes it."""
import datetime
import json
import os
from pathlib import Path
from .core import ZfxError

LANGS = ("auto", "english", "roman", "urdu")
PLATFORMS = {"instagram": "9:16", "tiktok": "9:16", "shorts": "9:16", "facebook": "9:16", "linkedin": "9:16", "youtube": "16:9"}
FIELDS = ("name", "role", "handle", "about", "language", "platform", "brand")


def folder():
    return Path(os.environ.get("ZFX_HOME") or "~/.zfx").expanduser()


def _read(name, empty):
    f = folder() / name
    if not f.is_file():
        return empty
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ZfxError(f"Cannot read {f}: {e}. Fix it or move it away")
    if not isinstance(data, type(empty)):
        raise ZfxError(f"{f} has the wrong form. Fix it or move it away")
    return data


def _write(name, data, private=False):
    d = folder()
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / (name + ".part")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600 if private else 0o644), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, d / name)


def profile():
    return _read("profile.json", {})


def set_profile(**given):
    """Change only the fields that were given. An empty text removes a field."""
    p = profile()
    for k, v in given.items():
        if k not in FIELDS:
            raise ZfxError(f"profile fields are {', '.join(FIELDS)}")
        if v is None:
            continue
        if v and k == "language" and v not in LANGS:
            raise ZfxError(f"language must be one of {', '.join(LANGS)}")
        if v and k == "platform" and v not in PLATFORMS:
            raise ZfxError(f"platform must be one of {', '.join(PLATFORMS)}")
        if v and k == "brand":
            from .themes import load_brand
            load_brand(v)  # a broken brand file is refused now, not in the middle of an edit
            v = str(Path(v).expanduser().resolve())
        if v:
            p[k] = v
        else:
            p.pop(k, None)
    _write("profile.json", p)
    return p


def rules():
    return _read("rules.json", [])


def learn(text):
    text, have = " ".join(text.split()), rules()
    if not text:
        raise ZfxError("Write the rule in one sentence")
    if text.lower() not in [r.lower() for r in have]:
        have.append(text)
        _write("rules.json", have)
    return have


def forget(n):
    have = rules()
    if not 1 <= n <= len(have):
        raise ZfxError(f"There is no rule {n}. See: zfx learn")
    gone = have.pop(n - 1)
    _write("rules.json", have)
    return gone


def history():
    return _read("history.json", [])


def remember(plan, out):
    """One line per finished video, so the next one can look different. Rendering the same file again replaces its line."""
    out = str(Path(out).resolve())
    cap = plan.get("captions") or {}
    row = {"date": datetime.date.today().isoformat(), "video": out, "style": plan.get("intent", ""), "theme": plan.get("theme", ""),
           "captions": cap.get("style", "") if isinstance(cap, dict) else "", "effects": sorted({e["fx"] for e in plan.get("effects", [])})}
    _write("history.json", ([h for h in history() if h.get("video") != out] + [row])[-50:])


def fresh(options, key, last=3):
    """The first option that the last few videos did not use; if all were used, the one used longest ago."""
    used = [h.get(key) for h in history()][-last:]
    return next((o for o in options if o not in used), min(options, key=lambda o: max((i for i, u in enumerate(used) if u == o), default=-1)))


def key(name):
    return os.environ.get(name.upper() + "_API_KEY") or _read("keys.json", {}).get(name)


def set_key(name, value):
    if not value.strip():
        raise ZfxError("Nothing was typed; no key saved")
    _write("keys.json", {**_read("keys.json", {}), name: value.strip()}, private=True)
