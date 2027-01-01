"""Themes and brand kits: one palette, font and caption style for the whole video."""
import json
from pathlib import Path
from .core import ZfxError
from .effects import rgb
from . import text as T

# main: blocks and bars, highlight: spoken word and key word, text: normal words, dark: panels
THEMES = {
    "violet-lime": dict(main="#7c5cff", highlight="#c6f135", text="#ffffff", dark="#14111f", font="anton", caption="tile", look="clean_pop", mood="energetic"),
    "ivory-ink": dict(main="#8f6b4a", highlight="#f0e2c8", text="#fffaf2", dark="#17130f", font="wide", caption="clean", look="cream", mood="premium"),
    "rose-gold": dict(main="#b76e79", highlight="#f6d3c6", text="#fff7f3", dark="#241417", font="script", caption="duo", look="jewel", mood="product"),
    "coral-night": dict(main="#ff5a5f", highlight="#ffb4a2", text="#ffffff", dark="#11182b", font="anton", caption="pop", look="teal_orange", mood="energetic"),
    "mint-studio": dict(main="#12b886", highlight="#8ff0cf", text="#ffffff", dark="#0c1f1a", font="slab", caption="underline", look="clean_pop", mood="teach"),
    "terracotta": dict(main="#c4633f", highlight="#f1e3cd", text="#fffaf3", dark="#22150f", font="slab", caption="clean", look="desert", mood="travel"),
    "glacier": dict(main="#2f7fd1", highlight="#bfe6ff", text="#ffffff", dark="#0b1a2b", font="wide", caption="clean", look="alpine", mood="travel"),
    "mono-red": dict(main="#e5383b", highlight="#ffffff", text="#f5f3f4", dark="#0b090a", font="anton", caption="stack", look="noir", mood="bold"),
    "classroom": dict(main="#3a86ff", highlight="#ffcad4", text="#ffffff", dark="#1b2030", font="marker", caption="underline", look="clean_pop", mood="teach"),
    "newsroom": dict(main="#d62839", highlight="#bcd4e6", text="#ffffff", dark="#101820", font="slab", caption="boxed", look="moody", mood="news"),
    "festive": dict(main="#ff4d8d", highlight="#9bf6ff", text="#ffffff", dark="#2a0f3a", font="fun", caption="pop", look="golden_hour", mood="celebration"),
    "typewriter": dict(main="#6b705c", highlight="#ddbea9", text="#fff8ec", dark="#1d1e18", font="typewriter", caption="typewriter", look="film_fade", mood="story"),
}
PLAIN = dict(main="#7c5cff", highlight="#ffd400", text="#ffffff", dark="#14151b", font="anton", caption="karaoke", look="", mood="plain")
COLOURS = ("main", "highlight", "text", "dark")
BRAND_KEYS = {"name", "handle", "role", "tagline", "cta", "website", "logo", "theme", "colors", "font", "caption", "look"}


def luminance(c):
    v = [(x / 255 / 12.92) if x / 255 <= 0.03928 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in rgb(c)]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contrast(a, b):
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def ink_on(colour):
    """Black or white text, whichever reads better on this colour."""
    return "#121318" if contrast(colour, "#121318") > contrast(colour, "#ffffff") else "#ffffff"


def load_brand(src):
    """A brand kit from a path or a dict. File paths inside it are relative to the brand file."""
    base = Path(".")
    if isinstance(src, (str, Path)):
        p = Path(src).expanduser()
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise ZfxError(f"Cannot read brand file {src}: {e}")
        base = p.resolve().parent
    else:
        data = dict(src)
    bad = set(data) - BRAND_KEYS
    if bad:
        raise ZfxError(f"brand: unknown field(s) {', '.join(sorted(bad))}. Allowed: {', '.join(sorted(BRAND_KEYS))}")
    bad = set(data.get("colors", {})) - set(COLOURS)
    if bad:
        raise ZfxError(f"brand colors can be {', '.join(COLOURS)}; got {', '.join(sorted(bad))}")
    for v in data.get("colors", {}).values():
        rgb(v)
    for k in ("logo", "font"):
        v = data.get(k)
        if v and not (k == "font" and v in T.LATIN):
            f = Path(v).expanduser()
            f = f if f.is_absolute() else base / f
            if not f.is_file():
                raise ZfxError(f"brand {k} not found: {f}")
            data[k] = str(f)
    return data


def resolve(plan):
    """The full palette for a plan. The brand wins over the theme. 'chosen' is False when the plan names neither."""
    brand = load_brand(plan["brand"]) if plan.get("brand") else {}
    name = plan.get("theme") or brand.get("theme")
    if name and name not in THEMES:
        raise ZfxError(f"Unknown theme {name!r}. Use one of: {', '.join(THEMES)}")
    out = {**PLAIN, **(THEMES[name] if name else {}), **brand.get("colors", {})}
    out.update({k: brand[k] for k in ("font", "caption", "look") if brand.get(k)})
    out["chosen"] = bool(name or brand.get("colors") or brand.get("font"))
    out["brand"] = brand
    return out


def fill(params, given, theme):
    """Give an effect the theme's colours wherever the plan did not set one."""
    if theme["chosen"]:
        for k in ("color", "highlight"):
            if k in params and k not in given and str(params[k]).startswith("#"):
                light = luminance(params[k]) > 0.85
                params[k] = theme["text"] if light else theme["highlight"] if k == "highlight" else theme["main"]
    return params


EXAMPLE = {"name": "Your Brand", "handle": "@yourbrand", "role": "Founder", "tagline": "", "cta": "Follow for more", "website": "",
           "theme": "ivory-ink", "colors": {"main": "#8f6b4a", "highlight": "#f0e2c8"}, "font": "wide"}
