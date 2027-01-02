"""Montage and shorts, with generated media. Run: .venv/bin/python -m unittest tests.test_more"""
import json, os, re, shutil, subprocess, sys, tempfile, unittest, wave
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["ZFX_HOME"] = tempfile.mkdtemp()
from zfx import beats, engine, montage, shorts, transcribe  # noqa: E402
from zfx.core import ZfxError, probe  # noqa: E402
from zfx.intents import scene_cuts  # noqa: E402


def song(path, bpm, secs=24, first=0.37, quiet=0.0):
    """Kick on 1 and 3, snare on 2 and 4, the first beat of a bar louder. Before `quiet` seconds it plays softly. Returns the true beat times."""
    sr, rng = 22050, np.random.default_rng(0)
    n = sr * secs
    a, true = rng.normal(0, 0.005, n), np.arange(first, secs - 0.5, 60 / bpm)
    for i, b in enumerate(true):
        k = int(b * sr)
        m = min(n - k, int(0.2 * sr))
        e = np.exp(-np.arange(m) / sr * 25)
        a[k:k + m] += ((0.8 if i % 4 == 0 else 0.35) * np.sin(2 * np.pi * 60 * np.arange(m) / sr) if i % 2 == 0 else 0.3 * rng.normal(0, 1, m)) * e
    a[:int(quiet * sr)] *= 0.15
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes((np.clip(a, -1, 1) * 32000).astype(np.int16).tobytes())
    return true


def said(text, at=0.0, step=0.4):
    return [{"word": w, "start": round(at + i * step, 2), "end": round(at + i * step + step * 0.9, 2), "p": 0.95} for i, w in enumerate(text.split())]


class Beats(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)

    def test_beats_and_bars(self):
        for bpm in (96, 120, 140):
            with self.subTest(bpm=bpm):
                true = song(self.d / "s.wav", bpm)
                r = beats.listen(self.d / "s.wav")
                self.assertAlmostEqual(r["tempo"], bpm, delta=2)
                b = np.array(r["beats"])
                miss = np.array([np.abs(b - t).min() for t in true])
                self.assertLess(np.median(miss), 0.025)
                self.assertGreater((miss < 0.05).mean(), 0.9)
                self.assertTrue(r["steady"])
                phase = (b[r["bars"][1]] - 0.37) / (60 / bpm) % 4
                self.assertLess(min(phase, 4 - phase), 0.3)

    def test_strongest_part_skips_a_quiet_start(self):
        song(self.d / "s.wav", 120, quiet=10)
        r = beats.listen(self.d / "s.wav")
        self.assertGreater(r["beats"][beats.best_part(r, 10)], 5)

    def test_no_song(self):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=d=8", str(self.d / "q.wav")], check=True)
        with self.assertRaisesRegex(ZfxError, "silent"):
            beats.listen(self.d / "q.wav")


class Montage(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        (self.d / "in").mkdir()
        for n, c in (("a", "red"), ("b", "green"), ("c", "blue")):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=640x360:r=30:d=9,drawbox=c={c}:t=fill:w=500", "-pix_fmt", "yuv420p", str(self.d / "in" / f"{n}.mp4")], check=True)
        Image.fromarray(np.random.default_rng(1).integers(0, 255, (900, 900, 3), np.uint8)).save(self.d / "in" / "p.png")
        song(self.d / "s.wav", 120)

    def test_cuts_are_on_the_beat_and_no_moment_repeats(self):
        r = montage.montage([self.d / "in"], self.d / "s.wav", self.d / "out", length=10, pace="normal", title="ONE|TWO", log=lambda *_: None)
        plan = json.loads(Path(r["plan"]).read_text())
        self.assertEqual((r["dropped"], r["clips_used"]), ([], 4))
        ends, beat = np.cumsum([c["end"] - c["start"] for c in plan["clips"]]), np.array(beats.listen(self.d / "s.wav")["beats"])
        for t in ends:
            self.assertLess(np.abs(beat - beat[0] - t + (beat[0] - plan["music"]["start"])).min(), 0.02)
        by = {}
        for a, b in zip(plan["clips"], plan["clips"][1:]):
            self.assertNotEqual(a["file"], b["file"])
        for c in plan["clips"]:
            for a, b in by.setdefault(c["file"], []):
                self.assertFalse(c["start"] < b and a < c["end"], "the same moment twice")
            by[c["file"]].append((c["start"], c["end"]))
        out = engine.render(plan, self.d / "m.mp4", quality="draft", cache=self.d / "k")
        self.assertAlmostEqual(out["duration"], ends[-1], delta=0.1)
        self.assertTrue(probe(self.d / "m.mp4")["audio"])
        seen = scene_cuts(self.d / "m.mp4")
        self.assertTrue(seen and all(np.abs(ends - t).min() < 0.3 for t in seen), (seen, list(ends)))

    def test_too_little_footage_is_said(self):
        r = montage.montage([self.d / "in" / "a.mp4", self.d / "in" / "p.png"], self.d / "s.wav", self.d / "out", length=20, log=lambda *_: None)
        self.assertLess(r["length"], 20)
        self.assertIn("Not enough", r["notes"][0])


class Shorts(unittest.TestCase):
    talk = (said("hello and welcome everyone to this talk today.", 0) + said("so and that is what we did before lunch with them.", 5)
            + said("why do most small shops close in two years?", 12) + said("they buy stock before they know the customer and then the money is gone.", 17)
            + said("start with ten people and ask them what they need.", 24) + said("but there is also another thing to say here now.", 33) + said("thank you.", 40))

    def test_best_passage_opens_with_the_question(self):
        got = shorts.find(self.talk, [1.0] * len(self.talk), 42, 3, 10, 20)
        self.assertEqual(got[0]["start"], 12)
        self.assertIn("opens with a question", got[0]["why"])
        for a in got:
            self.assertTrue(10 <= a["seconds"] <= 20)
            self.assertFalse(any(a is not b and a["start"] < b["end"] and b["start"] < a["end"] for b in got))

    def test_picks(self):
        self.assertEqual(shorts.read_picks("1, 3"), [1, 3])
        self.assertEqual(shorts.read_picks("2:10-2:55.5"), [(130.0, 175.5)])
        for bad in ("x", "1-", ","):
            with self.assertRaises(ZfxError):
                shorts.read_picks(bad)

    def test_list_then_make(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=42", "-f", "lavfi", "-i", "sine=f=300:d=42", "-pix_fmt", "yuv420p", "-shortest", str(d / "v.mp4")], check=True)
        (d / "w.json").write_text(json.dumps({"words": self.talk}))
        r = shorts.shorts(d / "v.mp4", d / "o", None, 2, 10, 20, words=d / "w.json", log=lambda *_: None)
        self.assertEqual(r["shorts"][0]["start"], 12)
        r = shorts.shorts(d / "v.mp4", d / "o", "1,33-37", log=lambda *_: None, lang="english", cut=False, fix=False)
        self.assertEqual([m["short"] for m in r["made"]], ["short-1", "short-33-37"])
        w = json.loads((d / "o/short-1/words.json").read_text())["words"]
        self.assertEqual(w[0]["word"].lower(), "why")
        self.assertLess(w[0]["start"], 0.3)
        plan = json.loads(Path(r["made"][0]["plan"]).read_text())
        self.assertLess(abs(probe(plan["input"])["dur"] - (w[-1]["end"] + 0.35)), 0.4)
        with self.assertRaisesRegex(ZfxError, "no short 9"):
            shorts.shorts(d / "v.mp4", d / "o", "9", log=lambda *_: None)


class Doubt(unittest.TestCase):
    """Urdu that was written down as doubtful English is heard again; sure English beside it stays."""

    def run_it(self, first, second):
        heard = transcribe._listen
        transcribe._listen = lambda *_: [dict(w) for w in second]
        try:
            n = transcribe.RATE * 9
            return transcribe._doubted(None, np.ones(n * 2, np.float32) * 0.1, first, [(0, n), (n, n * 2)], "urdu", print)
        finally:
            transcribe._listen = heard

    def words(self, text, at, p):
        return [{**w, "p": p} for w in said(text, at)]

    def test_translated_urdu_is_replaced(self):
        sure, odd = self.words("this is real english said well today my friends", 0, 0.9), self.words("I started with one dollar in a small place", 10, 0.5)
        got, changed = self.run_it(sure + odd, self.words("mein ne aik lakh se start kya tha", 10, 0.9))
        self.assertTrue(changed)
        self.assertEqual(" ".join(w["word"] for w in got), "this is real english said well today my friends mein ne aik lakh se start kya tha")

    def test_english_line_beside_urdu_survives(self):
        sure = self.words("this is real english said well today my friends", 0, 0.9)
        mixed = self.words("why did I refuse", 9.5, 0.8) + self.words("they offered a big amount here you know sir", 12, 0.4)
        got, _ = self.run_it(sure + mixed, self.words("yeh bohat bari amount hoti hai", 12, 0.85))
        self.assertIn("why did I refuse yeh bohat", " ".join(w["word"] for w in got))

    def test_sure_english_is_left_alone(self):
        sure = self.words("this is real english said well today my friends", 0, 0.9) + self.words("and this is more of the same thing here", 10, 0.8)
        self.assertEqual(self.run_it(sure, self.words("kuch aur hi baat hai yahan", 10, 0.99)), (sure, False))


class Pages(unittest.TestCase):
    def test_the_pages_list_exactly_what_the_code_has(self):
        from zfx.effects import REGISTRY
        page = (ROOT / "docs/FEATURES.md").read_text(encoding="utf-8")
        self.assertEqual(sorted(re.findall(r"^\| `(\w+)` \|", page, re.M)), sorted(REGISTRY))
        scenes = sum(1 for s in REGISTRY.values() if s["cat"] == "scene")
        for text in (page, (ROOT / "README.md").read_text(encoding="utf-8")):
            self.assertIn(f"{len(REGISTRY)} effects", text)
            self.assertIn(f"{scenes} designed scenes", text)


if __name__ == "__main__":
    unittest.main()
