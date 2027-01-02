"""Free add-ons that fill what ZFX itself does not do. One list feeds `zfx tools` and docs/TOOLS.md.
ZFX needs none of them. Nothing here runs unless the user asks for that tool by name."""
import shutil
import subprocess
from pathlib import Path
from . import home
from .core import ZfxError

CHECKED = "1 January 2027"
TOOLS = {
    "pexels": dict(title="Pexels", adds="Stock video clips for B-roll", without="Film your own, or use Pixabay", site="https://www.pexels.com/api/", key=True,
                   price="Free key", note="`zfx stock` uses it. Pexels asks for a credit where possible; ZFX writes credits.txt."),
    "pixabay": dict(title="Pixabay", adds="Stock video clips for B-roll", without="Film your own, or use Pexels", site="https://pixabay.com/api/docs/", key=True,
                    price="Free key", note="`zfx stock` uses it. Music from its website is separate: read the licence of each song."),
    "youtube-audio": dict(title="YouTube Audio Library", adds="Free music and sound effects", without="Your own music", site="https://www.youtube.com/audiolibrary",
                          price="Free with a Google account", note="Some songs need a credit line. Download by hand, then use `--music`."),
    "hyperframes": dict(title="HyperFrames", adds="Custom motion graphics written in HTML", without="ZFX's own 51 designed scenes", site="https://github.com/heygen-com/hyperframes",
                        price="Free, Apache 2.0", add=["npx", "-y", "hyperframes", "skills", "update"], seen="hyperframes", note="Needs Node."),
    "urdu-not-hindi": dict(title="Urdu, not Hindi", adds="Keeps Claude's own Urdu from turning into Hindi", without="ZFX captions already do this", site="https://github.com/zeesy-tools/urdu-not-hindi",
                           price="Free, MIT", add=["npx", "-y", "skills", "add", "zeesy-tools/urdu-not-hindi", "-g", "-y", "-a", "claude-code"], seen="urdu-not-hindi", note="Made by the same people as ZFX. Needs Node."),
}


def status(name):
    t = TOOLS[name]
    if t.get("key"):
        return "connected" if home.key(name) else "no key yet"
    if t.get("seen"):
        return "installed" if any((d / t["seen"]).exists() for d in (Path.home() / ".claude/skills", Path.home() / ".agents/skills", Path(".claude/skills"))) else "not installed"
    return "website"


def table():
    rows = []
    for n, t in TOOLS.items():
        rows += [f"{n:15} {t['adds']}  [{status(n)}]", f"{'':15} {t['price']}. Without it: {t['without']}", f"{'':15} {t['site']}"]
    return "\n".join(rows) + "\n\nAll free, and ZFX works without them. Connect one: zfx tools --add NAME"


def add(name, go=subprocess.run):
    """Run the tool's own official install command."""
    if name not in TOOLS:
        raise ZfxError(f"Unknown tool {name!r}. Use one of: {', '.join(TOOLS)}")
    t = TOOLS[name]
    if t.get("key"):
        return f"{t['title']}: get the free key at {t['site']}, then type this in your own terminal (never in the chat): zfx.sh key {name}"
    if not t.get("add"):
        return f"{t['title']}: nothing to install. Open {t['site']}"
    if status(name) == "installed":
        return f"{t['title']} is already installed"
    if not shutil.which(t["add"][0]):
        raise ZfxError(f"{t['title']} needs Node (https://nodejs.org). Then run: {' '.join(t['add'])}")
    if go(t["add"]).returncode:
        raise ZfxError(f"{t['title']} was not added. The command was: {' '.join(t['add'])}")
    return f"{t['title']} added. Start a new Claude Code session"


def markdown():
    out = ["# Free add-ons", "", "<!-- Written by `zfx tools --markdown`. Change zfx/tools.py, not this page. -->", "",
           f"Everything here is free, and ZFX Studio works without it. Checked on {CHECKED}.", "",
           "| Add-on | What it adds | Cost | Without it | Connect |", "|---|---|---|---|---|"]
    for n, t in TOOLS.items():
        how = f"`zfx.sh key {n}` in your own terminal" if t.get("key") else f"`{' '.join(t['add'])}`" if t.get("add") else "Nothing to install"
        out.append(f"| [{t['title']}]({t['site']}) | {t['adds']} | {t['price']} | {t['without']} | {how}{'<br>' + t['note'] if t['note'] else ''} |")
    return "\n".join(out + ["", "Or tell Claude: `connect hyperframes for ZFX`. Never type a key or password into the chat.", "All names belong to their owners. None of them sponsors or checks ZFX Studio.", ""])
