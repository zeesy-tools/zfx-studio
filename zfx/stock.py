"""Free stock clips from Pexels and Pixabay with the user's own free key. The spoken word goes into the file name,
so `zfx edit --broll FOLDER` can place each clip where that word is said."""
import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from . import home
from .core import ZfxError

SITES = {"pexels": ("https://www.pexels.com/api/", "Pexels License, https://www.pexels.com/license/"),
         "pixabay": ("https://pixabay.com/api/docs/", "Pixabay Content License, https://pixabay.com/service/license-summary/")}
AGENT = {"User-Agent": "zfx-studio"}


def fetch(url, headers=None):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers={**AGENT, **(headers or {})}), timeout=60)
    except urllib.error.HTTPError as e:
        # never print the address: Pixabay carries the key in it
        raise ZfxError({400: "The stock site refused the request; check the key", 401: "The stock site refused the key", 403: "The stock site refused the key",
                        429: "Too many requests to the stock site; wait a little"}.get(e.code, f"The stock site answered with error {e.code}"))
    except OSError:
        raise ZfxError("Cannot reach the stock site; check the internet connection")


def ask(url, headers=None):
    """Answers are kept for a day, as Pixabay asks."""
    f = home.folder() / "cache" / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
    if f.is_file() and time.time() - f.stat().st_mtime < 86400:
        return json.loads(f.read_text(encoding="utf-8"))
    with fetch(url, headers) as r:
        data = json.load(r)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data), encoding="utf-8")
    return data


def read_pexels(d):
    for v in d.get("videos", []):
        files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and f.get("width") and f.get("height")]
        files = [f for f in files if min(f["width"], f["height"]) <= 1080] or files
        if files:
            f = max(files, key=lambda f: f["width"] * f["height"])
            yield dict(site="pexels", id=v["id"], dur=v["duration"], w=f["width"], h=f["height"], url=f["link"], page=v["url"], by=v["user"]["name"])


def read_pixabay(d):
    for v in d.get("hits", []):
        files = [f for f in v.get("videos", {}).values() if f.get("url") and f.get("width") and f.get("height")]
        files = [f for f in files if min(f["width"], f["height"]) <= 1080] or files
        if files:
            f = max(files, key=lambda f: f["width"] * f["height"])
            yield dict(site="pixabay", id=v["id"], dur=v["duration"], w=f["width"], h=f["height"], url=f["url"], page=v["pageURL"], by=v["user"])


def search(words, aspect="9:16", most=6, shortest=3, longest=30):
    """Best shape first. Sites without a key are skipped."""
    tall, found = aspect == "9:16", []
    k = {s: home.key(s) for s in SITES}
    if not any(k.values()):
        raise ZfxError("No stock key yet. It is free: get one at " + " or ".join(v[0] for v in SITES.values()) + ", then type `zfx key pexels` in your own terminal")
    if k["pexels"]:
        q = {"query": words, "per_page": 30, "orientation": {"9:16": "portrait", "1:1": "square"}.get(aspect, "landscape")}
        found += read_pexels(ask("https://api.pexels.com/videos/search?" + urllib.parse.urlencode(q), {"Authorization": k["pexels"]}))
    if k["pixabay"]:
        found += read_pixabay(ask("https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": k["pixabay"], "q": words[:100], "per_page": 30, "safesearch": "true"})))
    found = [f for f in found if shortest <= f["dur"] <= longest]
    return sorted(found, key=lambda f: (f["h"] >= f["w"]) != tall)[:most]


def download(items, words, folder):
    d, made = Path(folder).expanduser(), []
    d.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^a-z0-9]+", "-", words.lower()).strip("-")[:50] or "clip"
    for f in items:
        out = d / f"{name}-{f['site']}-{f['id']}.mp4"
        if not out.is_file():
            part = out.with_suffix(".part")
            with fetch(f["url"]) as r, open(part, "wb") as w:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    w.write(b)
            part.replace(out)
            with open(d / "credits.txt", "a", encoding="utf-8") as c:
                c.write(f"{out.name}: by {f['by']}, {f['page']} ({SITES[f['site']][1]})\n")
        made.append(str(out))
    return made
