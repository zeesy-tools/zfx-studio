"""The director: understands a video, writes an edit plan from what is really said, and makes a storyboard to approve.
It is rule based and local. Claude (or a person) is expected to read the storyboard and improve the plan before rendering."""
import html
import json
import re
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from . import cut as CUT, engine, home, repair as REPAIR, themes
from .captions import STOP, load_words
from .core import FONTS, ZfxError, audio_envelope, face_track, probe
from .effects import REGISTRY
from .intents import scene_cuts
from .media import listing, match_broll
from .text import is_rtl

STYLES = {
    # every: seconds between camera accents. Lists rotate, so neighbours differ
    "premium": dict(intensity="low", theme="ivory-ink", also=("glacier", "newsroom"), every=13, camera=["slow_push", "pull_out"], cuts=["dip", "cloud_melt"], title="rise", tag="line", sfx=False, extra=["vignette"]),
    "energetic": dict(intensity="high", theme="violet-lime", also=("coral-night", "festive"), every=4.5, camera=["punch_in", "snap_zoom", "parallax", "punch_in", "roll"], cuts=["push", "zoom_through", "spin_cut", "slide_over"], title="blocks", tag="split", sfx=True, extra=["progress_bar"]),
    "product": dict(intensity="medium", theme="rose-gold", also=("ivory-ink", "festive"), every=7, camera=["slow_push", "drift"], cuts=["shape_open", "light_sweep", "slide_over"], title="highlighter", tag="card", sfx=True, extra=["vignette"]),
    "travel": dict(intensity="medium", theme="glacier", also=("terracotta", "typewriter"), every=8, camera=["drift", "pull_out"], cuts=["film_burn", "ink_bloom", "zoom_through"], title="outline", tag="line", sfx=True, extra=["film_grain"]),
    "explainer": dict(intensity="medium", theme="mint-studio", also=("classroom", "newsroom"), every=8, camera=["punch_in", "slow_push"], cuts=["slide_over", "push"], title="highlighter", tag="bar", sfx=True, extra=["progress_bar"]),
    "story": dict(intensity="low", theme="typewriter", also=("terracotta", "mono-red"), every=10, camera=["slow_push", "parallax"], cuts=["film_burn", "cloud_melt"], title="rise", tag="line", sfx=False, extra=["film_grain"]),
    # never chosen automatically: ask for these by name
    "launch": dict(intensity="medium", theme="coral-night", also=("violet-lime", "mono-red"), every=6, camera=["slow_push", "snap_zoom"], cuts=["zoom_through", "push"], title="one_word", tag="tab", sfx=True, extra=[]),
    "editorial": dict(intensity="medium", theme="mono-red", also=("newsroom", "ivory-ink"), every=9, camera=["slow_push", "punch_in"], cuts=["dip", "split_open"], title="poster", tag="split", sfx=True, extra=["film_grain", "vignette"]),
    "documentary": dict(intensity="low", theme="terracotta", also=("typewriter", "glacier"), every=12, camera=["slow_push", "drift"], cuts=["cloud_melt", "dip"], title="outline", tag="line", sfx=False, extra=["film_grain"]),
    "app_ad": dict(intensity="high", theme="mint-studio", also=("classroom", "violet-lime"), every=5, camera=["snap_zoom", "punch_in"], cuts=["push", "slide_over", "zoom_through"], title="blocks", tag="card", sfx=True, extra=["progress_bar"]),
}
NUMBER = re.compile(r"(?:rs\.?|pkr|\$|£|€)?\d[\d,]*(?:\.\d+)?(?:%|k|m|\+)?", re.I)
# word said -> drawn sticker that means the same thing
STICKERS = {
    "heart": "love pyar pyaar muhabbat mohabbat dil heart", "fire": "fire aag hot trending viral", "diamond": "diamond diamonds heera heeray heere jewel jewellery jewelry zevar",
    "ring": "ring rings anguthi angoothi engagement mangni", "crown": "king queen luxury royal shahi", "money": "money paisa paise paisay profit munafa income kamai sale sales",
    "cart": "buy order kharido khareedna shopping cart", "bag": "shop store dukaan dukan bag", "bulb": "idea ideas tip tips trick secret raaz", "clock": "time waqt minute minutes hour hours ghante deadline",
    "pin": "location place jagah address shehar city", "phone": "phone mobile call whatsapp", "camera": "camera photo video tasveer", "trophy": "win winner jeet award success kamyabi kamyab",
    "rocket": "grow growth launch start shuru barhao", "plane": "travel flight safar airport", "mountain": "mountain mountains pahar paharon north", "sun": "sun dhoop summer garmi morning subah",
    "cup": "chai tea coffee", "laugh": "funny hasi hansi joke mazaq mazak", "wow": "wow amazing hairan unbelievable kamaal kamal", "sad": "sad dukh afsos problem masla mushkil", "cross": "wrong galat ghalat mistake ghalti galti",
    "check": "right correct sahi theek done", "bell": "subscribe notification yaad remember", "mic": "podcast interview mic", "hundred": "sure guarantee pakka",
}
STICKER_OF = {w: k for k, v in STICKERS.items() for w in v.split()}
ORDINAL = {w: n for n, ws in enumerate(("first pehla pehli pehle firstly", "second doosra doosri dusra dusri secondly", "third teesra teesri tisra thirdly", "fourth chautha chauthi", "fifth paanchwa panchwa"), 1) for w in ws.split()}
ASK = {"kya", "kyun", "kyu", "kaise", "kahan", "kaun"}  # English questions are taken from the question mark


GREET = set("hello hi salam assalam assalam-o-alaikum alaikum walaikum welcome thank shukriya".split())
OFFER = set("sale discount off offer flat deal".split())
PRODUCT = set("sale discount offer product products jewellery ring rings collection arrival arrivals shop store order price".split())


def plain(w):
    return re.sub(r"[^\w%$.,-]", "", w.lower()).strip(".,")


def sure(words, mean=0.6, least=0.3):
    """Was this line heard well enough to put it up large? A misheard title is worse than none. Words from an .srt carry no doubt."""
    p = [1.0 if w.get("p") is None else w["p"] for w in words]
    return bool(p) and min(p) >= least and sum(p) / len(p) >= mean


UNIT = set("hazaar hazar thousand lakh lac lakhs million crore crores karor billion arab".split())


def clean_line(words, most=7):
    return " ".join(w["word"] for w in words[:most]).strip(" ,.-")


def loud_words(words, video, dur):
    """Loudness of every word compared with its neighbours: stress is where the speaker put it."""
    env, _ = audio_envelope(video, 20, dur)
    val = []
    for w in words:
        a = env[int(w["start"] * 20):max(int(w["start"] * 20) + 1, int(w["end"] * 20))]
        val.append(float(np.max(a)) if len(a) else 0.0)
    v = np.array(val)
    return [float(v[i] / (np.median(v[max(0, i - 8):i + 9]) + 1e-6)) for i in range(len(v))]


def keywords(words, loud, most):
    """Content words worth colouring: stressed, long or repeated. Filler grammar words never qualify."""
    count, score = {}, {}
    for w in words:
        count[plain(w["word"])] = count.get(plain(w["word"]), 0) + 1
    for w, k in zip(words, loud):
        p = plain(w["word"])
        if p in STOP or (len(p) < 4 and not NUMBER.fullmatch(p)) or not p:
            continue
        score[p] = max(score.get(p, 0), min(k, 2.0) + 0.08 * min(len(p), 9) + 0.25 * min(count[p] - 1, 3) + (0.8 if NUMBER.fullmatch(p) else 0))
    return [p for p, _ in sorted(score.items(), key=lambda x: -x[1])[:most]]


def moments(words, loud):
    """What the speech offers: numbers, questions, lists and stressed lines. Each: {at, end, kind, text, why, ...}"""
    out, lines = [], CUT.phrases(words)
    strength = {id(w): k for w, k in zip(words, loud)}
    for ph in lines:
        said, first = " ".join(w["word"] for w in ph), plain(ph[0]["word"])
        for i, w in enumerate(ph):
            p = plain(w["word"])
            if NUMBER.fullmatch(p) and (len(re.sub(r"\D", "", p)) >= 2 or p.endswith(("%", "k", "m", "+"))) and not re.fullmatch(r"(19|20)\d\d", p) and sure([w]):
                nxt = [x["word"] for x in ph[i + 1:i + 4]]
                unit = nxt.pop(0).strip(".,") if nxt and plain(nxt[0]) in UNIT else ""
                out.append({"at": w["start"], "end": ph[-1]["end"], "kind": "number", "text": (w["word"].strip(".,") + " " + unit).strip(), "label": " ".join(nxt).strip(" ,."), "offer": not unit and any(plain(x["word"]) in OFFER for x in words if -9 < x["start"] - w["start"] < 3), "why": f'number said: "{w["word"]}"'})
            if p in STICKER_OF and sure([w]):
                out.append({"at": w["start"], "end": w["end"], "kind": "sticker", "text": STICKER_OF[p], "why": f'"{w["word"]}" is said'})
        if sure(ph) and (said.rstrip().endswith(("?", "؟")) or (first in ASK and len(ph) <= 12)):
            out.append({"at": ph[0]["start"], "end": ph[-1]["end"], "kind": "question", "text": said, "why": "a question is asked"})
        k = max(strength[id(w)] for w in ph)
        if 3 <= len(ph) <= 9 and k > 1.35 and sure(ph):
            out.append({"at": ph[0]["start"], "end": ph[-1]["end"], "kind": "strong", "text": said, "force": k, "why": f"said with force ({k:.1f}x louder than around it)"})
    run = []  # first ... second ... third
    for ph in lines:
        n = next((ORDINAL[plain(w["word"])] for w in ph[:4] if plain(w["word"]) in ORDINAL), None)
        if n == len(run) + 1 and sure(ph, 0.5, 0.15):
            rest = [w for w in ph if plain(w["word"]) not in ORDINAL and plain(w["word"]) not in STOP] or ph
            run.append({"at": ph[0]["start"], "end": ph[-1]["end"], "text": clean_line(rest, 4)})
    if len(run) >= 3:
        out.append({"at": run[-1]["at"], "end": run[-1]["end"], "kind": "list", "items": [r["text"] for r in run], "text": " | ".join(r["text"] for r in run), "why": f"{len(run)} numbered points"})
    return sorted(out, key=lambda m: m["at"])


def hook(words, loud, dur):
    """The strongest short line in the first part, in the speaker's own words."""
    early = [p for p in CUT.phrases(words) if p[0]["start"] < max(8.0, dur * 0.25) and 2 < len(p) <= 12 and not {plain(w["word"]) for w in p} & GREET and sure(p)]
    if not early:
        return ""
    strength = {id(w): k for w, k in zip(words, loud)}

    def score(p):
        s = np.mean([strength[id(w)] for w in p]) + (0.5 if p[-1]["word"][-1:] in "?؟" else 0) + (0.4 if any(NUMBER.fullmatch(plain(w["word"])) for w in p) else 0)
        return s - 0.12 * abs(min(len(p), 12) - 5) - 0.04 * p[0]["start"]
    return clean_line(max(early, key=score), 7)


def understand(video, words, cache):
    """Facts about the video that decide the style."""
    info = probe(video)
    rows, dur = face_track(video, cache), info["dur"]
    cuts = [c for c in scene_cuts(video) if 0.6 < c < dur - 0.6]
    speech = sum(w["end"] - w["start"] for w in words)
    pace = len(words) / (speech / 60) if speech > 3 else 0
    loud = loud_words(words, video, dur) if words else []
    found = moments(words, loud) if words else []
    asked = sum(m["kind"] == "question" for m in found)
    teach = any(m["kind"] == "list" for m in found) or sum(m["kind"] == "number" for m in found) >= 3
    talk = speech / max(dur, 1) > 0.35
    hits = {m["text"] for m in found if m["kind"] == "sticker"}
    sells = sum(plain(w["word"]) in PRODUCT for w in words)
    if hits & {"plane", "mountain", "pin"} and len(cuts) >= 3:
        style, why = "travel", "place words and several shots"
    elif hits & {"diamond", "ring", "cart", "bag"} or sells >= 2:
        style, why = "product", "product words are spoken"
    elif not talk:
        style, why = ("travel", "little speech, several shots") if len(cuts) >= 2 else ("product", "little speech, one shot")
    elif teach:
        style, why = "explainer", "numbered points or figures"
    elif pace > 165 or asked >= 3:
        style, why = "energetic", f"fast speech ({pace:.0f} words a minute)" if pace > 165 else "many questions"
    elif pace < 115:
        style, why = "story", f"slow speech ({pace:.0f} words a minute)"
    else:
        style, why = "premium", f"calm speech ({pace:.0f} words a minute)"
    return {"duration": round(dur, 2), "size": [info["w"], info["h"]], "face": bool(rows), "shots": len(cuts) + 1, "cuts": [round(c, 2) for c in cuts],
            "words": len(words), "pace": round(pace), "style": style, "why": why, "loud": loud, "moments": found}


def write_plan(video, words, facts, aspect="9:16", style=None, theme=None, brand=None, title=None, name=None, role=None, cta=None, broll=None, music=None, seed=7, words_file=None, joints=()):
    """A plan with a reason for every choice. Nothing is put on screen that was not said or given."""
    style = style or facts["style"]
    if style not in STYLES:
        raise ZfxError(f"style must be one of {', '.join(STYLES)}")
    st, dur, found = STYLES[style], facts["duration"], facts["moments"]
    kit = themes.load_brand(brand) if brand else {}
    use = theme or kit.get("theme") or st["theme"]
    plan = {"input": str(video), "aspect": aspect, "intensity": st["intensity"], "seed": seed, "theme": use, "sfx": st["sfx"], "intent": style, "effects": []}
    if brand:
        plan["brand"] = str(Path(brand).expanduser().resolve())
    if music:
        if not Path(music).expanduser().is_file():
            raise ZfxError(f"Music file not found: {music}")
        plan["music"] = {"file": str(Path(music).expanduser().resolve())}
    fx, why, busy = plan["effects"], [], []  # busy: windows that already hold something to read

    def add(name, /, start=None, duration=None, why_="", hold=True, **params):
        e = {"fx": name}
        if start is not None:
            e["start"] = round(max(0.0, min(start, dur - 0.3)), 2)
        if duration:
            e["duration"] = round(min(duration, dur - e.get("start", 0)), 2)
        if params:
            e["params"] = params
        fx.append(e)
        why.append(why_)
        if hold and start is not None:
            busy.append((e["start"], e["start"] + e.get("duration", REGISTRY[name]["dur"] or dur)))

    def free(a, b, gap=0.4):
        return all(b + gap <= x or a >= y + gap for x, y in busy)

    pal = themes.resolve(plan)
    add("auto_correct", why_="even exposure and white balance")
    if pal["look"]:
        add("look", why_=f"one colour mood for the whole video ({use})", style=pal["look"], strength=0.6)
    for x in st["extra"]:
        if x != "progress_bar" or dur > 15:
            add(x, why_="fits the style")

    first = title or hook(words, facts["loud"], dur)
    offer = next((m for m in found if m.get("offer")), None)
    if not first and offer:  # both words were really said
        first = " ".join(x for x in ("Flat" if any(plain(w["word"]) == "flat" for w in words) else "", offer["text"], "Sale" if any(plain(w["word"]) == "sale" for w in words) else "") if x)
    if first:
        rtl = is_rtl(first)
        add("hook_title", 0.1, min(3.0, dur * 0.3), "your title" if title else "strongest opening line, in the speaker's words", text=first, style="blocks" if rtl and st["title"] == "outline" else st["title"])
    if cta or kit.get("name") or kit.get("handle"):
        given = {k: v for k, v in (("cta", cta), ("name", kit.get("name") or "")) if v}
        if dur > 12 and (kit.get("name") or kit.get("handle")):
            add("end_card", dur - 3.0, 3.0, "closing card from the brand kit", **given)
        elif cta:
            add("cta", dur - 2.6, 2.6, "asks the viewer to act", text=cta)
    who = name or ""
    if who and dur > 8:
        add("name_tag", 3.4, 3.6, "introduces the speaker", name=who, role=role or "", style=st["tag"])

    if broll:
        files = listing(broll)
        hits = match_broll(broll, words) if words else []
        used = set()
        for i, h in enumerate(hits):
            a, d = max(0.0, h["at"] - 0.2), 2.8
            if h["file"] in used or not free(a, a + d, 0.3) or a + d > dur - 0.5:
                continue
            used.add(h["file"])
            lay = ("full", "top", "card", "full", "pip")[i % 5]
            add("broll", a, d, f'"{h["word"]}" is said and a file has that name', file=h["file"], layout=lay, move=("in", "out")[i % 2])
        left = [str(f) for f in files if str(f) not in used]
        if left:
            plan["notes"] = "B-roll not placed (no spoken word matches the file name): " + ", ".join(Path(f).name for f in left[:12])

    every = {"low": 11.0, "medium": 6.5, "high": 4.5}[st["intensity"]]  # room between graphics
    scenes = 0
    rank = {"list": 0, "number": 1, "question": 2, "strong": 3, "sticker": 4}
    for m in sorted(found, key=lambda m: (rank[m["kind"]], -m.get("force", 0))):
        a, kind = max(0.0, m["at"] - 0.05), m["kind"]
        near = every * (0.35 if kind in ("list", "number") else 0.6 if kind == "sticker" else 0.8)
        d = {"list": 5.0, "number": 2.4, "question": 2.4, "strong": 2.4, "sticker": 1.6}[kind]
        if a < 3.0 or a + d > dur - 0.4 or not free(a, a + d, near):
            continue
        if kind == "list":
            back = max(3.0, a - 1.0)
            add("process_line" if max(len(x) for x in m["items"]) < 14 else "checklist", back, d, m["why"], **({"steps": m["text"]} if max(len(x) for x in m["items"]) < 14 else {"items": m["text"]}))
        elif kind == "number":
            pct = re.fullmatch(r"(\d{1,3})%", m["text"])
            if m.get("offer"):
                if any(e["fx"] == "price_burst" for e in fx):
                    continue
                add("price_burst", a, 3.0, m["why"] + ", an offer", price=m["text"], label=min((w for w in words if plain(w["word"]) in OFFER), key=lambda w: abs(w["start"] - m["at"]))["word"].title())
            elif pct and int(pct[1]) <= 100:
                add("donut", a, d, m["why"], value=int(pct[1]), label=m["label"])
            else:
                mm = re.fullmatch(r"(\D*)([\d,]+)(.*)", m["text"])
                if not mm:
                    continue
                add("counter", a, d, m["why"], to=int(mm[2].replace(",", "")), prefix=mm[1], suffix=mm[3])
        elif kind == "question":
            if len(m["text"]) > 60:
                continue
            add(("hook_title", "typewriter")[scenes % 2], a, d, m["why"], text=m["text"], **({"style": "highlighter", "size": 78} if scenes % 2 == 0 else {}))
        elif kind == "strong":
            if len(m["text"]) > 48 or scenes >= max(1, dur / 15):
                continue
            pickable = [w for w in m["text"].split() if plain(w) not in STOP and len(plain(w)) > 3]
            if facts["face"] and pickable and scenes % 3 == 1:
                add("marker_write", a, d, m["why"], word=max(pickable, key=len).strip(".,!?"))
            else:
                add("quote_card" if scenes % 3 == 2 else "hook_title", a, d, m["why"], **({"quote": m["text"]} if scenes % 3 == 2 else {"text": m["text"], "style": ("poster", "one_word")[scenes // 3 % 2], "size": 92}))
        elif kind == "sticker":
            n = sum(e["fx"] == "sticker_pop" for e in fx)
            if st["intensity"] == "low" or n >= dur / 9 or any(e.get("params", {}).get("name") == m["text"] for e in fx if e["fx"] == "sticker_pop"):
                continue
            add("sticker_pop", a, d, m["why"], name=m["text"], at=("0.82,0.3", "0.18,0.3")[n % 2], motion=("pop", "bounce", "wiggle", "drop")[n % 4])
        if kind in ("question", "strong"):
            scenes += 1

    cams, last, i = st["camera"], -9.0, 0
    for t in facts["cuts"]:
        if not 0.6 < t < dur - 0.6 or t - last < 1.2:
            continue
        name_, last, i = st["cuts"][i % len(st["cuts"])], t, i + 1
        s = REGISTRY[name_]
        add(name_, t if "held" in s["needs"] else t - s["dur"] / 2, None, "real cut in the footage", hold=False)
    edges = [0.0, *joints, dur]
    held = [(a, b) for a, b in list(zip(edges, edges[1:]))[1::2] if b - a > 0.8]
    for a, b in held:  # silence cuts jump: every second piece is framed a little closer
        add("hold_zoom", a, b - a, "hides the jump of a silence cut", hold=False)
    marks = [m["at"] for m in found if m["kind"] in ("strong", "question", "number")]
    t, i = 3.2 if first else 0.5, 0
    while t < dur - 2:
        near = next((m for m in marks if t <= m < t + st["every"]), None)
        at = near if near is not None else t
        cam = cams[i % len(cams)]
        if cam == "parallax" and not facts["face"]:
            cam = "slow_push"
        length = REGISTRY[cam]["dur"] if REGISTRY[cam]["dur"] <= 3 else st["every"] * 0.8
        if not any(abs(c - at) < 0.5 or at < c < at + length for c in facts["cuts"]) and not any(at < b and a < at + length for a, b in held):  # a move must not run across a cut
            add(cam, at, length, "on a stressed word" if near is not None else "keeps the picture alive", hold=False)
            i += 1
        t = at + st["every"]

    if words:
        plan["captions"] = {"words": words_file or words, "style": pal["caption"], "keywords": keywords(words, facts["loud"], max(4, int(dur / 4)))}
        plan["lang"] = "ur"
    plan["storyboard"] = why
    return tidy(plan, dur)


def tidy(plan, dur):
    """Drop what the engine would refuse, so the storyboard shows exactly what will be rendered."""
    kept, gone = engine.normalise(plan, dur)
    ids = {e["n"] for e in kept}
    why = plan.get("storyboard") or [""] * len(plan["effects"])
    pairs_ = [(e, w) for n, (e, w) in enumerate(zip(plan["effects"], why)) if n in ids]
    pairs_.sort(key=lambda x: (x[0].get("start", -1)))
    plan["effects"], plan["storyboard"] = [p[0] for p in pairs_], [p[1] for p in pairs_]
    return plan


# ---------------- storyboard ----------------
def stamp(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def said_at(words, a, b):
    return " ".join(w["word"] for w in words if w["end"] > a and w["start"] < b)


def sheet(pictures, out):
    """One picture sheet from [(picture file, line below it)]."""
    small, cells = ImageFont.truetype(str(FONTS / "RobotoSlab-Variable.ttf"), 20), []
    for path, line in pictures:
        im = Image.open(path).convert("RGB")
        w = 270 if im.height >= im.width else 420
        im = im.resize((w, int(im.height * w / im.width)))
        cell = Image.new("RGB", (w, im.height + 34), (20, 21, 27))
        cell.paste(im, (0, 0))
        ImageDraw.Draw(cell).text((8, im.height + 5), line, font=small, fill=(240, 240, 244))
        cells.append(cell)
    cols = min(len(cells), 6 if cells[0].width < 300 else 4)
    cw, ch = cells[0].size
    page = Image.new("RGB", (cols * (cw + 10) + 10, -(-len(cells) // cols) * (ch + 10) + 10), (10, 10, 14))
    for i, im in enumerate(cells):
        page.paste(im, (10 + i % cols * (cw + 10), 10 + i // cols * (ch + 10)))
    page.save(out)


def next_theme(style, theme=None, brand=None):
    """The colour mood for this video. When the last videos already had it, its neighbour. A given theme or brand always wins."""
    kit = themes.load_brand(brand) if brand else {}
    if theme or kit.get("theme") or kit.get("colors"):
        return theme
    return home.fresh((STYLES[style]["theme"], *STYLES[style]["also"]), "theme")


def storyboard(plan, out_dir, cache=None, most=16):
    """Real frames of the planned edit, a picture sheet and a page with the reason for each choice."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    words = load_words(plan["captions"]["words"]) if plan.get("captions") else []
    if plan.get("clips"):
        from .media import assemble
        plan = {**plan, "input": assemble(plan["clips"], plan.get("aspect", "9:16"), cache or out / ".zfx-cache", plan.get("fit", "auto"))[0]}
        plan.pop("clips")
    dur = probe(plan["input"])["dur"]
    why = plan.get("storyboard") or []
    rows, whole = [], []
    for n, e in enumerate(plan["effects"]):
        s = REGISTRY.get(e["fx"])
        if not s:
            raise ZfxError(f"Unknown effect {e['fx']!r}. Run: zfx list")
        d = float(e.get("duration", s["dur"]) or 0)
        reason = why[n] if n < len(why) else ""
        if not d or d > dur - 0.2:
            whole.append((e["fx"], e.get("params", {}), reason))
            continue
        a = float(e.get("start", 0))
        rows.append({"at": a, "end": min(dur, a + d), "fx": e["fx"], "cat": s["cat"], "params": e.get("params", {}), "why": reason,
                     "shot": min(dur - 0.1, a + d * (0.45 if s["cat"] == "transition" else 0.72)), "said": said_at(words, a, a + d)})
    rows.sort(key=lambda r: r["at"])
    show = sorted(sorted(rows, key=lambda r: {"scene": 0, "text": 0, "broll": 0, "overlay": 1, "callout": 1, "transition": 2}.get(r["cat"], 3))[:most], key=lambda r: r["at"])
    times = sorted({round(r["shot"], 2) for r in show}) or [round(dur / 2, 2)]
    res = engine.render(plan, out / "frame.mp4", cache=cache or out / ".zfx-cache", quality="draft", stills=times)
    pics = dict(zip(times, res["stills"]))
    sheet([(pics[round(r["shot"], 2)], f"{stamp(r['at'])}  {r['fx']}") for r in show or [{"at": times[0], "fx": "whole video", "shot": times[0]}]], out / "storyboard.png")

    esc = lambda s: html.escape(str(s))
    par = lambda p: ", ".join(f"{k}: {Path(v).name if k in ('file', 'logo') else v}" for k, v in p.items())
    body = []
    for r in rows:
        pic = pics.get(round(r["shot"], 2)) if r in show else None
        img = f'<img src="{esc(Path(pic).name)}" alt="picture">' if pic else ""
        body.append(f"<tr><td>{stamp(r['at'])}<br>to {stamp(r['end'])}</td><td>{img}</td>"
                    f"<td><b>{esc(r['fx'])}</b><br>{esc(par(r['params']))}</td><td dir=auto>{esc(r['said'])}</td><td>{esc(r['why'])}</td></tr>")
    facts = [f"Length {stamp(dur)}", f"Shape {plan.get('aspect', '9:16')}", f"Style {plan.get('intent', 'custom')}", f"Theme {plan.get('theme', 'none')}",
             f"Captions {plan['captions'].get('style', 'theme style')}" if plan.get("captions") else "No captions", f"Sound effects {'on' if plan.get('sfx') else 'off'}",
             f"Music {Path(plan['music']['file'] if isinstance(plan['music'], dict) else plan['music']).name}" if plan.get("music") else "No music"]
    (out / "storyboard.html").write_text(
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Storyboard</title><style>body{font:16px/1.5 system-ui;margin:2rem auto;max-width:1100px;padding:0 1rem;"
        "background:#fff;color:#16171d}table{border-collapse:collapse;width:100%}td,th{border-top:1px solid #d9dae1;padding:.6rem;text-align:left;vertical-align:top}img{width:150px;border-radius:6px;display:block}</style>"
        f"<h1>Storyboard</h1><p>{esc(' · '.join(facts))}</p><p>Whole video: {esc('; '.join(f'{n} ({par(p)})' if p else n for n, p, _ in whole) or 'nothing')}</p>"
        + (f"<p>{esc(plan['notes'])}</p>" if plan.get("notes") else "")
        + "<table><tr><th>Time<th>Frame<th>Effect<th>Words spoken<th>Why</tr>" + "".join(body) + "</table>", encoding="utf-8")
    md = [f"{' · '.join(facts)}", "", "| Time | Effect | On screen | Why |", "|---|---|---|---|"]
    cell_ = lambda s: str(s).replace("|", "/").replace("\n", " ")
    md += [f"| {stamp(r['at'])}-{stamp(r['end'])} | {r['fx']} | {cell_(par(r['params']))} | {cell_(r['why'])} |" for r in rows]
    (out / "storyboard.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return {"sheet": str(out / "storyboard.png"), "page": str(out / "storyboard.html"), "table": str(out / "storyboard.md"), "moments": len(rows),
            "dropped": res["dropped"], "warnings": res["warnings"]}


def edit(video, out_dir, lang="auto", model=None, names="", words=None, aspect="9:16", style=None, theme=None, brand=None, title=None, name=None, role=None, cta=None,
         broll=None, music=None, cut=True, fix=True, retakes=False, seed=7, log=print):
    """Raw video to storyboard. Stops before rendering: the person approves first."""
    src, out = Path(video).expanduser().resolve(), Path(out_dir)
    if style and style not in STYLES:
        raise ZfxError(f"style must be one of {', '.join(STYLES)}")
    info = probe(src)
    out.mkdir(parents=True, exist_ok=True)
    cache, done, work = out / ".zfx-cache", [], src
    if words and not Path(words).expanduser().is_file():
        raise ZfxError(f"Words file not found: {words}")
    if fix:
        log("1/5 Checking the footage")
        m = REPAIR.measure(src)
        todo = REPAIR.suggest(m)
        if m["hdr"] or any(todo.values()):
            work = out / "1-repaired.mp4"
            done += REPAIR.repair(src, work, **todo)["done"]
    wl = load_words(Path(words).expanduser()) if words else []
    if not wl and info["audio"]:
        from .transcribe import transcribe
        log("2/5 Listening to the speech")
        try:
            wl, lang = transcribe(work, lang, model, names, log=lambda *_: None)
        except ZfxError as e:
            if "No speech" not in str(e):
                raise
            log("   No speech found: editing without captions")
    found, joints = [], []
    if cut and wl:
        log("3/5 Cutting pauses and fillers")
        keep, rep, new = CUT.cut_file(work, out / "2-cut.mp4", wl, retake=retakes, short=1440)
        joints = [round(float(x), 3) for x in np.cumsum([b - a for a, b in keep])[:-1]]
        work, wl, found = out / "2-cut.mp4", new, rep["retakes_found"]
        done.append(f"cut {rep['input_s']}s to {rep['output_s']}s")
    wf = None
    if wl:
        from .transcribe import save
        wf = out / "words.json"
        save(wl, wf, lang)
        wf = str(wf.resolve())
    log("4/5 Choosing the edit")
    facts = understand(work, wl, cache)
    theme = next_theme(style or facts["style"], theme, brand)
    plan = write_plan(work.resolve(), wl, facts, aspect, style, theme, brand, title, name, role, cta, broll, music, seed, wf, joints)
    pf = out / "plan.json"
    pf.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    log("5/5 Drawing the storyboard")
    board = storyboard(plan, out / "storyboard", cache)
    return {"understood": {k: v for k, v in facts.items() if k not in ("loud", "moments")}, "done": done, "plan": str(pf), "storyboard": board,
            "said_twice": [f"{stamp(r['start'])} {r['text']}" for r in found] if not retakes else [], "notes": plan.get("notes", ""),
            "you": {"profile": home.profile(), "rules": home.rules(), "last_videos": home.history()[-3:]},
            "next": f"Show the storyboard and wait for a yes. Then: zfx render {pf} {out / 'final.mp4'}"}
