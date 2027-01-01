"""Word-timed captions in ten styles. Placed clear of the face, of on-screen graphics and of the app's own buttons."""
import json
import re
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from . import text as T
from .core import ZfxError
from .effects import clamp, ease, out_back, rgb, unit_of

STYLES = {
    "karaoke": "Three words at a time, the spoken word lights up",
    "boxed": "Dark rounded box, the spoken word sits on a colour block",
    "pop": "Words pop in one by one as they are spoken",
    "clean": "Small, quiet line for interviews",
    "tile": "The spoken word jumps onto a solid colour tile, no box behind the rest",
    "underline": "A marker line draws itself under the spoken word",
    "stack": "Words stack in lines, each one fills the width",
    "duo": "The key word of each line is large and coloured, the rest small around it, in spoken order",
    "typewriter": "Words appear one by one behind a cursor",
    "glow": "Spoken word gets a soft coloured glow",
}
END = ".?!۔؟"
# grammar words, never worth enlarging or colouring
STOP = set("""a an the and or but so of to in on at for from with by is are was were be been am i you he she it we they me my your our his her its their this that these those
as if then than not no yes do does did have has had will would can could should just very really about into out up down over all some any what when where who how why which there here
ye yeh wo woh hai hain tha thi the ho hun hoon hota hoti hote ka ki ke ko se mein main hum tum aap ap mera meri mere hamara apna apni apne is us in un jo jab tab to toh bhi hi na nahi nahin aur ya par pe kar karna
karne karta karte karti kiya kia gaya gayi gaye raha rahi rahe kya kyun kaise kab kahan kuch koi sab bohat bahut ek do liye lekin magar agar phir ab abhi wala wali wale jaise matlab han haan jee ji log cheez baat upar neeche pata karein karo lagane tor abhi foran jaise tarah saal wajah bataya hoga hogi jayein dein lein ke yeh har ja fori jaye jata jati""".split())
STAMP = re.compile(r"(\d+):(\d\d):(\d\d)[,.](\d{1,3})")


def _seconds(s):
    h, m, sec, ms = STAMP.search(s).groups()
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms.ljust(3, "0")) / 1000


def read_srt(path):
    """SRT or VTT. Words inside one subtitle share its time in proportion to their length."""
    out = []
    for block in re.split(r"\n\s*\n", Path(path).read_text(encoding="utf-8-sig").replace("\r", "")):
        lines = block.strip().splitlines()
        at = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if at is None:
            continue
        a, b = (x if STAMP.search(x) else "00:" + x.strip() for x in lines[at].split("-->")[:2])
        a, b = _seconds(a), _seconds(b)
        words = re.sub(r"<[^>]+>", "", " ".join(lines[at + 1:])).split()
        total = sum(len(w) + 1 for w in words) or 1
        t = a
        for w in words:
            d = (b - a) * (len(w) + 1) / total
            out.append({"word": w, "start": round(t, 3), "end": round(t + d, 3)})
            t += d
    return out


def load_words(src):
    """Accepts [{word|text,start,end}], {"words": [...]} or whisper segments (path or data), or an .srt/.vtt path."""
    if isinstance(src, (str, Path)):
        try:
            if str(src).lower().endswith((".srt", ".vtt")):
                data = read_srt(src)
            else:
                data = json.loads(Path(src).read_text(encoding="utf-8"))
        except (OSError, ValueError, AttributeError) as e:
            raise ZfxError(f"Cannot read words file {src}: {e}")
    else:
        data = src
    if isinstance(data, dict):
        data = data.get("words") or [w for s in data.get("segments", []) for w in s.get("words", [])]
    out = []
    for w in data or []:
        s = str(w.get("word", w.get("text", ""))).strip()
        if not s:
            continue
        try:
            out.append({"word": T.check_text(s), "start": float(w["start"]), "end": float(w["end"]), **({k: w[k] for k in ("eos", "p") if w.get(k) is not None})})
        except (KeyError, ValueError, TypeError):
            raise ZfxError(f"Every caption word needs start and end times. Bad entry: {w}")
    return sorted(out, key=lambda w: w["start"])


def group(words, per=3, gap=0.6, chars=24):
    """Short caption lines that break at pauses and sentence ends."""
    groups, cur = [], []
    for w in words:
        full = cur and (len(cur) >= per or sum(len(x["word"]) + 1 for x in cur) + len(w["word"]) > chars)
        if cur and (full or w["start"] - cur[-1]["end"] > gap or cur[-1]["word"][-1] in END or cur[-1].get("eos")):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    out = []
    for i, g in enumerate(groups):
        end = g[-1]["end"] + 0.25
        if i + 1 < len(groups):
            end = min(end, groups[i + 1][0]["start"])
        out.append({"start": g[0]["start"], "end": max(end, g[0]["start"] + 0.05), "words": g})
    return out


def to_srt(words, per=7):
    def ts(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    gs = group(words, per, chars=42)
    return "\n".join(f"{i}\n{ts(g['start'])} --> {ts(g['end'])}\n{' '.join(w['word'] for w in g['words'])}\n" for i, g in enumerate(gs, 1))


class Captions:
    def __init__(self, cfg, W, H, track, lang, avoid=()):
        self.style = cfg.get("style", "karaoke")
        if self.style not in STYLES:
            raise ZfxError(f"caption style must be one of {', '.join(STYLES)}")
        self.color = rgb(cfg.get("color", "#ffffff")) + (255,)
        self.hl = rgb(cfg.get("highlight", "#ffd400")) + (255,)
        self.dark = rgb(cfg.get("dark", "#0c0c10")) + (255,)
        self.W, self.H, self.track, self.lang = W, H, track, lang
        self.u = unit_of(W, H)
        self.size = float(cfg.get("size", 82)) * self.u
        self.place = cfg.get("position", "auto")
        if self.place not in ("auto", "top", "middle", "bottom"):
            raise ZfxError("caption position must be auto, top, middle or bottom")
        self.keys = {k.lower() for k in cfg.get("keywords", [])}
        per = {"clean": 5, "duo": 4, "stack": 3, "typewriter": 5}.get(self.style, 3)
        self.groups = group(load_words(cfg["words"]), int(cfg.get("per_line", per)), chars=int(cfg.get("max_chars", 34 if per > 3 else 24)))
        self.avoid = list(avoid)  # (start, end, "lower" | "upper" | "full"): areas used by graphics
        self.blocks = []  # (start, end, top, bottom): graphics measured by the engine
        self.y = {}
        self.boxes = []  # (t, x, y, w, h) for the report

    def _y(self, i, h):
        """Fixed per group: the free height closest to the wanted one, clear of face, graphics and app buttons."""
        if i in self.y:
            return self.y[i]
        g, H = self.groups[i], self.H
        tall = H > self.W
        floor = H * (0.84 if tall else 0.94)  # below this, apps draw their own buttons and text
        want = H * {"top": 0.14, "middle": 0.5}.get(self.place, 0.72 if tall else 0.82)
        pad = 14 * self.u
        used = [(y0, y1, 4) for a, b, y0, y1 in self.blocks if a < g["end"] and g["start"] < b]
        for a, b, z in self.avoid:
            if a < g["end"] and g["start"] < b and z in ("upper", "lower"):
                used.append((0, H * 0.36, 3) if z == "upper" else (H * 0.58, H, 3))
        faces = [f for f in (self.track.at(t) for t in (g["start"], (g["start"] + g["end"]) / 2, g["end"])) if f]
        if faces:  # from the hair to the chin
            used.append((min(f[1] - f[3] * 0.55 for f in faces), max(f[1] + f[3] * 1.12 for f in faces), 10))

        def cost(y):
            hit = sum(k * max(0.0, min(y + h + pad, b) - max(y - pad, a)) for a, b, k in used)
            return hit * 10 + abs(y + h / 2 - want)
        ys = np.arange(H * 0.05, max(H * 0.05 + 1, floor - h + 1), max(2.0, H * 0.01))
        self.y[i] = int(max(0, min(ys[int(np.argmin([cost(y) for y in ys]))], H - h)))
        return self.y[i]

    def _shrink(self, i, lay, w, h):
        """Tall styles get smaller when neither the space under the chin nor the space over the hair can hold them."""
        g, H = self.groups[i], self.H
        faces = [f for f in (self.track.at(t) for t in (g["start"], (g["start"] + g["end"]) / 2, g["end"])) if f]
        if not faces:
            return lay, w, h
        pad = 14 * self.u
        under = H * (0.84 if H > self.W else 0.94) - max(f[1] + f[3] * 1.12 for f in faces) - pad
        over = min(f[1] - f[3] * 0.55 for f in faces) - H * 0.05 - pad
        k = max(0.4, min(1.0, max(under, over) / h))
        if k == 1.0:
            return lay, w, h
        return [(im.resize((max(1, int(im.width * k)), max(1, int(im.height * k)))), x * k, y * k) for im, x, y in lay], w * k, h * k

    def _plate(self, w, h, radius, fill):
        im = Image.new("RGBA", (max(2, int(w)), max(2, int(h))), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=int(radius), fill=fill)
        return im

    def _key(self, g):
        """The word worth enlarging: a marked keyword, else the longest."""
        words = [w["word"].lower().strip(END + ",") for w in g["words"]]
        return next((n for n, w in enumerate(words) if w in self.keys), max(range(len(words)), key=lambda n: (words[n] not in STOP, len(words[n]))))

    def _stacked(self, g, active):
        """Each word its own line, scaled to a common width."""
        key, rows, y = self._key(g), [], 0
        for n, w in enumerate(g["words"]):
            im, _ = T.word_image(w["word"], int(self.size * 1.3), self.hl if n == key else self.color, max(2, int(6 * self.u)), lang=self.lang)
            s = min(self.W * 0.62 / im.width, self.size * 1.9 / im.height)
            im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))))
            rows.append((im, (self.W * 0.62 - im.width) / 2, y))
            y += im.height + int(4 * self.u)
        return rows, int(self.W * 0.62), y

    def _duo(self, g):
        """The key word large on its own line, the rest small; always in the order it is spoken."""
        words = [w["word"] for w in g["words"]]
        plain = [w.lower().strip(END + ",") for w in words]
        wide, stroke = int(self.W * 0.8), max(2, int(5 * self.u))
        if all(w in STOP and w not in self.keys for w in plain):  # nothing worth enlarging
            return T.layout(words, self.size * 0.95, wide, [self.color] * len(words), stroke, self.lang, T.body_font())
        key = self._key(g)
        big, _ = T.word_image(words[key], int(self.size * 1.55), self.hl, max(2, int(7 * self.u)), lang=self.lang)
        s = min(1.0, self.W * 0.86 / big.width)
        big = big.resize((int(big.width * s), int(big.height * s)))
        rows = []
        for part in (words[:key], None, words[key + 1:]):
            if part is None:
                rows.append(([(big, 0, 0)], big.width, big.height))
            elif part:
                rows.append(T.layout(part, self.size * 0.78, wide, [self.color] * len(part), stroke, self.lang, T.body_font()))
        W_, y, out = max(r[1] for r in rows), 0, []
        for lay, w, h in rows:
            out += [(im, x + (W_ - w) / 2, y + dy) for im, x, dy in lay]
            y += h
        return out, W_, y

    def __call__(self, frame, t):
        i = next((i for i, g in enumerate(self.groups) if g["start"] <= t < g["end"]), None)
        if i is None:
            return frame
        g, u, st = self.groups[i], self.u, self.style
        words = [w["word"] for w in g["words"]]
        active = max((n for n, w in enumerate(g["words"]) if t >= w["start"]), default=0)
        if st == "stack":
            lay, w, h = self._shrink(i, *self._stacked(g, active))
        elif st == "duo":
            lay, w, h = self._shrink(i, *self._duo(g))
        else:
            cols = [self.hl if x.lower().strip(END + ",") in self.keys else self.color for x in words]
            if st in ("karaoke", "pop", "glow"):
                cols[active] = self.hl
            elif st == "tile":
                cols[active] = self.dark
            stroke = 0 if st == "boxed" else max(2, int((3 if st in ("clean", "typewriter") else 7) * u))
            size = self.size * (0.72 if st in ("clean", "typewriter") else 1)
            lay, w, h = T.layout(words, size, int(self.W * 0.84), cols, stroke, self.lang, T.body_font())
            if st == "tile":  # the active word is dark on a colour tile, so it must not carry a black outline
                lay[active] = (T.word_image(words[active], int(size), cols[active], 0, lang=self.lang)[0].resize(lay[active][0].size),) + lay[active][1:]
        y, x0 = self._y(i, h), (self.W - w) / 2
        self.boxes.append((round(t, 3), int(x0), y, int(w), int(h)))
        p = int(20 * u)
        if st == "boxed":
            T.paste(frame, self._plate(w + 2 * p, h + 2 * p, p, self.dark[:3] + (214,)), x0 - p, y - p)
        im, x, dy = lay[active]
        since = t - g["words"][active]["start"]
        if st in ("boxed", "tile"):
            s = 0.85 + 0.15 * out_back(clamp(since / 0.15))
            pl = self._plate((im.width + p * 1.2) * s, (im.height + p) * s, p / 2 + 2, self.hl)
            if st == "boxed" and sum(self.hl[:3]) > 420:  # light accent: keep the word readable
                lay[active] = (T.word_image(words[active], int(self.size), self.dark, 0, lang=self.lang)[0].resize(im.size), x, dy)
            T.paste(frame, pl, x0 + x + im.width / 2 - pl.width / 2, y + dy + im.height / 2 - pl.height / 2)
        elif st == "glow":
            g_im = Image.new("RGBA", (im.width + 4 * p, im.height + 4 * p), self.hl[:3] + (0,))
            g_im.putalpha(self._pad_alpha(im, 2 * p).filter(ImageFilter.GaussianBlur(max(2, 13 * u))))
            T.paste(frame, g_im, x0 + x - 2 * p, y + dy - 2 * p, 0.9)
        for n, (im, x, dy) in enumerate(lay):
            age = t - g["words"][n]["start"]
            if st in ("pop", "stack", "duo", "typewriter") and age < 0:
                continue
            if st in ("pop", "stack", "duo") and age < 0.18:
                s = 0.7 + 0.3 * out_back(clamp(age / 0.18))
                im2 = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))))
                T.paste(frame, im2, x0 + x + (im.width - im2.width) / 2, y + dy + (im.height - im2.height) / 2)
            else:
                T.paste(frame, im, x0 + x, y + dy)
        im, x, dy = lay[active]
        if st == "underline":
            q = ease(since / 0.18)
            bar = self._plate(max(2, im.width * q), max(3, 11 * u), 5 * u, self.hl)
            right = T.is_rtl(words[active])
            T.paste(frame, bar, x0 + x + (im.width - bar.width if right else 0), y + dy + im.height + 2 * u)
        elif st == "typewriter" and int(t * 2.5) % 2 == 0:
            cur = self._plate(max(2, 6 * u), self.size * 0.72, 1, self.hl)
            T.paste(frame, cur, x0 + x - 14 * u if T.is_rtl(words[active]) else x0 + x + im.width + 8 * u, y + dy)
        return frame

    @staticmethod
    def _pad_alpha(im, p):
        a = Image.new("L", (im.width + 2 * p, im.height + 2 * p), 0)
        a.paste(im.getchannel("A"), (p, p))
        return a
