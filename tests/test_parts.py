"""Checks for the parts added in 0.4: designed and new effects, themes, sound, cutting, director. Generated media only.
Run: .venv/bin/python -m unittest tests.test_parts"""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["ZFX_HOME"] = tempfile.mkdtemp()  # never touch the real profile
from zfx import captions, check, core, cut, director, engine, looks, roman, sound, text, themes  # noqa: E402
from zfx.core import ZfxError  # noqa: E402
from zfx.effects import REGISTRY  # noqa: E402

GIVEN = {"price_burst": {"price": "Rs 1,000", "old": "Rs 2,000"}, "place_tag": {"place": "Lahore"}, "review_card": {"quote": "Sample words"},
         "versus": {"left_points": "One|Two", "right_points": "Three"}, "end_card": {"name": "Brand", "cta": "Follow"}}
QUICK = {"iris": 1.2}  # over before the moment the test looks at


def words(s, step=0.4):
    return [{"word": w, "start": round(i * step, 2), "end": round(i * step + step * 0.9, 2)} for i, w in enumerate(s.split())]


class Parts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp())
        cls.clip = cls.d / "clip.mp4"  # two different shots, cut at 4 s
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=4", "-f", "lavfi", "-i", "mandelbrot=s=640x360:r=30",
                        "-f", "lavfi", "-i", "sine=f=300:d=8", "-filter_complex", "[1:v]trim=duration=4,setpts=PTS-STARTPTS[b];[0:v][b]concat=n=2:v=1:a=0[v]",
                        "-map", "[v]", "-map", "2:a", "-pix_fmt", "yuv420p", "-t", "8", str(cls.clip)], check=True, capture_output=True)
        Image.fromarray(np.random.default_rng(1).integers(0, 255, (300, 200, 3), np.uint8)).save(cls.d / "pic.png")
        (cls.d / "logos").mkdir()
        shutil.copy(cls.d / "pic.png", cls.d / "logos" / "a.png")
        looks.write_cube(next(iter(looks.LOOKS3D)), cls.d / "look.cube")
        cls.given = {**GIVEN, "broll": {"file": str(cls.d / "pic.png")}, "broll_grid": {"files": f"{cls.d / 'pic.png'}|{cls.clip}"},
                     "lut": {"file": str(cls.d / "look.cube")}, "sticker": {"image": str(cls.d / "pic.png")}, "logo_orbit": {"images": str(cls.d / "logos")}}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def stills(self, plan, name, at):
        return engine.render({"input": str(self.clip), **plan}, self.d / name, quality="preview", cache=self.d / "cache", stills=at)

    def test_every_effect_draws_upright(self):
        self.every_effect("9:16")

    def test_every_effect_draws_wide(self):
        self.every_effect("16:9")

    def test_every_effect_draws_square(self):
        self.every_effect("1:1")

    def every_effect(self, *shapes):
        plain = {}
        for aspect in shapes:
            plain[aspect] = np.asarray(Image.open(self.stills({"aspect": aspect}, f"plain{aspect[0]}.mp4", [4.3])["stills"][0])).astype(int)
        quiet = {"face_blur", "pulse_ring", "sticker", "focus_lock", "beat_zoom"}  # need a face or a loud moment
        for name, s in REGISTRY.items():
            dur = QUICK.get(name) or s["dur"] or 3.0
            start = 4.0 if "held" in s["needs"] else max(0.0, 4.3 - dur * (0.5 if s["cat"] == "transition" else 0.7))
            for aspect in shapes:
                with self.subTest(effect=name, aspect=aspect):
                    r = self.stills({"aspect": aspect, "theme": "violet-lime", "effects": [{"fx": name, "start": start, "duration": dur, "params": self.given.get(name, {})}]}, f"{name}{aspect[0]}.mp4", [4.3])
                    self.assertEqual(r["dropped"], [])
                    a = np.asarray(Image.open(r["stills"][0])).astype(int)
                    self.assertEqual(a.shape, plain[aspect].shape)
                    if name not in quiet and "person" not in s["needs"]:
                        self.assertGreater(np.abs(a - plain[aspect]).mean(), 0.01, "nothing was drawn")

    def test_caption_styles(self):
        for style in captions.STYLES:
            for line in ("Yeh asli baat hai suno", "This is the real point", "یہ اصل بات ہے سنو"):
                with self.subTest(style=style, line=line):
                    self.stills({"captions": {"words": words(line), "style": style}}, f"cap-{style}.mp4", [0.9])

    def test_srt_round_trip(self):
        w = words("one two three four. five six")
        f = self.d / "a.srt"
        f.write_text(captions.to_srt(w), encoding="utf-8")
        self.assertEqual([x["word"] for x in captions.load_words(f)], [x["word"] for x in w])

    def test_urdu_shaping_needs_no_raqm(self):
        im, _ = text.word_image("زیشان", 80, (255, 255, 255, 255))
        self.assertGreater(np.asarray(im)[..., 3].mean(), 5)

    def test_roman_urdu_uses_latin_letters_only(self):
        for w in ("پاکستان", "محنت", "شکریہ", "کیا"):
            self.assertTrue(roman.to_roman(w).isascii(), w)

    def test_sounds_and_ducked_music(self):
        for name in sound.SFX:
            x = sound.sfx(name)
            self.assertTrue(np.isfinite(x).all() and 0.5 < np.abs(x).max() <= 1.0, name)
        song = self.d / "song.wav"
        sound.write_wav(song, np.sin(np.arange(sound.SR * 3) * 0.05).astype(np.float32) * 0.5)
        r = engine.render({"input": str(self.clip), "sfx": True, "music": str(song), "voice": "normal", "effects": [{"fx": "push", "start": 4}]}, self.d / "mix.mp4", quality="preview")
        self.assertGreaterEqual(r["sounds"], 1)
        self.assertAlmostEqual(core.probe(r["output"])["dur"], 8, delta=0.15)

    def test_themes_read_well(self):
        for name, t in themes.THEMES.items():
            self.assertGreater(themes.contrast(t["text"], t["dark"]), 7, name)
            self.assertGreater(themes.contrast(t["highlight"], t["dark"]), 4.5, name)
        with self.assertRaisesRegex(ZfxError, "unknown field"):
            themes.load_brand({"colour": "#fff"})

    def test_looks_leave_black_and_white_usable(self):
        ramp = np.repeat(np.linspace(0, 255, 64, dtype=np.uint8)[None, :, None], 3, 2)
        for name in looks.LOOKS3D:
            out = looks.apply(ramp.copy(), name).astype(int).mean(2)[0]
            self.assertTrue((np.diff(out) >= -2).all(), name)
            self.assertGreater(out[-1] - out[0], 130, name)

    def test_retakes_and_remap(self):
        w = words("we make rings by hand") + [{**x, "start": x["start"] + 3, "end": x["end"] + 3} for x in words("we make rings by hand in Lahore")]
        self.assertEqual(len(cut.retakes(w)), 1)
        new = cut.remap(w, [(3.0, 6.0)])
        self.assertEqual((new[0]["word"], new[0]["start"]), ("we", 0.0))

    def test_probe_without_ffprobe_agrees(self):
        a, b = core.probe(self.clip), core._probe_ffmpeg(self.clip)
        self.assertEqual((a["w"], a["h"], a["audio"], a["hdr"]), (b["w"], b["h"], b["audio"], b["hdr"]))
        self.assertAlmostEqual(a["dur"], b["dur"], delta=0.05)

    def test_director_writes_a_plan_the_engine_accepts(self):
        said = "Pehla kaam design hai. Doosra kaam polish hai. Teesra kaam delivery hai. Hum ne 250 rings banayi. Kya aap tayyar hain?"
        w = words(said, 0.36)
        facts = director.understand(self.clip, w, self.d / "cache")
        kinds = {m["kind"] for m in facts["moments"]}
        self.assertLessEqual({"list", "number", "question"}, kinds)
        for style in director.STYLES:
            plan = director.write_plan(self.clip, w, facts, style=style, name="A Name", cta="Comment RING")
            kept, dropped = engine.normalise(plan, facts["duration"])
            self.assertEqual(dropped, [], style)
            self.assertEqual(len(plan["storyboard"]), len(plan["effects"]))
        board = director.storyboard(json.loads(json.dumps(plan)), self.d / "board", self.d / "cache")
        for k in ("sheet", "page", "table"):
            self.assertTrue(Path(board[k]).is_file())

    def test_self_check_flags_a_preview(self):
        rows = {r["check"]: r["ok"] for r in check.check(self.clip)}
        self.assertFalse(rows["size"])


class Misheard(unittest.TestCase):
    def line(self, text, p):
        return [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.3, "p": p} for i, w in enumerate(text.split())]

    def test_doubted_words_never_become_titles(self):
        from zfx import director
        loud = [1.0, 2.0, 1.0, 1.0]
        self.assertTrue(director.moments(self.line("yeh bohat khaas din", 0.9), loud))
        self.assertFalse(director.moments(self.line("yeh bohat khaas din", 0.2), loud))

    def test_number_keeps_its_unit_and_is_not_a_discount(self):
        from zfx import director
        m = [x for x in director.moments(self.line("offer of 50 crores", 0.9), [1.0] * 4) if x["kind"] == "number"][0]
        self.assertEqual((m["text"], m["offer"]), ("50 crores", False))


if __name__ == "__main__":
    unittest.main()
