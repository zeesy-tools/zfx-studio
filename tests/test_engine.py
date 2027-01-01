"""End-to-end checks with generated media only (no face needed). Run: .venv/bin/python -m unittest discover -s tests"""
import json, os, signal, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from zfx import core, engine, timeline  # noqa: E402
from zfx.core import ZfxError  # noqa: E402


def sh(*a):
    subprocess.run(a, check=True, capture_output=True)


def marker_clip(path, mark=4.0, dur=8):
    """Grey video with a white frame burst and a beep at the same moment: the sync reference."""
    sh("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x404040:s=640x360:r=30:d={dur}",
       "-f", "lavfi", "-i", f"sine=f=1000:r=48000:d={dur}", "-vf", f"drawbox=c=white:t=fill:enable='between(t,{mark},{mark + 0.2})'",
       "-af", f"volume='if(between(t,{mark},{mark + 0.2}),1,0)':eval=frame", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path))


def flash_and_beep(path):
    info = core.probe(path)
    fps = info["fps"]
    frames = core.read_frames(path, 64, 36, fps)
    flash = next(i / fps for i, f in enumerate(frames) if f.mean() > 180)
    raw = core.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "f32le", "-"]).stdout
    a = np.abs(np.frombuffer(raw, np.float32))
    return flash, float(np.argmax(a > a.max() * 0.3)) / 8000, info


class Engine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp())
        cls.clip = cls.d / "clip.mp4"
        marker_clip(cls.clip)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def render(self, plan, name, **kw):
        kw.setdefault("quality", "preview")
        return engine.render({"input": str(self.clip), "normalize": False, **plan}, self.d / name, **kw)

    def test_sizes(self):
        for aspect, size in (("9:16", [540, 960]), ("16:9", [960, 540]), ("1:1", [540, 540])):
            r = self.render({"aspect": aspect, "effects": [{"fx": "title", "params": {"text": "Hello"}}]}, f"s{size[0]}{size[1]}.mp4")
            i = core.probe(r["output"])
            self.assertEqual([i["w"], i["h"]], size)
            self.assertAlmostEqual(i["dur"], 8, delta=0.15)
            self.assertTrue(i["audio"])

    def test_sync_plain_and_after_speed_and_freeze(self):
        f, b, _ = flash_and_beep(self.render({}, "plain.mp4")["output"])
        self.assertLess(abs(f - b), 0.1)
        plan = {"speed": [{"start": 1, "end": 3, "rate": 2}], "freeze": [{"at": 3.5, "hold": 1}]}
        r = self.render(plan, "sp.mp4")
        f, b, info = flash_and_beep(r["output"])
        want = timeline.mapper(timeline.pieces(8.0, plan["speed"], plan["freeze"]))
        self.assertAlmostEqual(info["dur"], want(8.0), delta=0.2)
        self.assertAlmostEqual(f, want(4.0), delta=0.15)
        self.assertLess(abs(f - b), 0.12, f"flash {f} beep {b}")

    def test_resume_after_lost_chunk(self):
        plan = {"effects": [{"fx": "film_grain"}]}
        a = self.render(plan, "r.mp4", chunk_s=2)
        self.assertEqual(a["chunks_reused"], 0)
        work = next(p for p in (self.d / ".zfx-cache").glob("render-*") if len(list(p.glob("0*.mp4"))) == 4)
        first = sorted(work.glob("0*.mp4"))[0].read_bytes()
        sorted(work.glob("0*.mp4"))[2].unlink()  # as if the render stopped part way
        b = self.render(plan, "r.mp4", chunk_s=2)
        self.assertEqual(b["chunks_reused"], 3)
        self.assertEqual(sorted(work.glob("0*.mp4"))[0].read_bytes(), first)
        self.assertAlmostEqual(core.probe(b["output"])["dur"], 8, delta=0.15)

    def test_seed_is_reproducible(self):
        plan = {"seed": 3, "effects": [{"fx": "particles", "duration": 2, "params": {"kind": "confetti"}}]}
        x = self.render(plan, "p1.mp4", cache=self.d / "c1")
        y = self.render(plan, "p2.mp4", cache=self.d / "c2")
        fx, fy = (next(core.read_frames(p["output"], 540, 960, 15, start=1, count=1)) for p in (x, y))
        self.assertTrue(np.array_equal(fx, fy))

    def test_registry_metadata(self):
        from zfx.effects import REGISTRY
        for s in REGISTRY.values():
            self.assertFalse({"dur", "zone", "needs"} & set(s["params"]), s["name"])
        self.assertEqual(REGISTRY["look"]["dur"], 0)
        self.assertIn("held", REGISTRY["wipe"]["needs"])

    def test_full_clip_effect_lasts_whole_clip_and_wipe_uses_previous_frame(self):
        kept, _ = engine.normalise({"effects": [{"fx": "look"}]}, 30)
        self.assertEqual((kept[0]["start"], kept[0]["end"]), (0, 30))
        v = self.d / "cut.mp4"
        sh("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=white:s=320x240:d=2:r=30", "-f", "lavfi", "-i",
           "color=c=black:s=320x240:d=2:r=30", "-filter_complex", "[0][1]concat=n=2:v=1:a=0", "-pix_fmt", "yuv420p", str(v))
        from PIL import Image
        r = engine.render({"input": str(v), "effects": [{"fx": "wipe", "start": 2.0, "duration": 0.6}]}, self.d / "w.mp4",
                          quality="preview", stills=[2.2])
        a = np.asarray(Image.open(r["stills"][0]).convert("L"))
        self.assertGreater(a.mean(), 60)  # part of the old white shot is still visible
        self.assertLess(a.mean(), 220)

    def test_conflicts_and_clutter(self):
        clip = 8.0
        mk = lambda *n: [{"fx": x, "start": 1, "duration": 2} for x in n]
        kept, drop = engine.normalise({"effects": mk("punch_in", "drift")}, clip)
        self.assertEqual([k["fx"] for k in kept], ["punch_in"])
        kept, drop = engine.normalise({"intensity": "low", "effects": mk("title", "cta", "circle")}, clip)
        self.assertEqual(len(kept), 1)
        self.assertEqual(len(drop), 2)

    def test_actionable_errors(self):
        for plan, text in (({"effects": [{"fx": "nope"}]}, "Unknown effect"),
                           ({"effects": [{"fx": "title", "params": {"colour": 1}}]}, "unknown parameter"),
                           ({"aspect": "4:3"}, "Unknown aspect"),
                           ({"speed": [{"start": 1, "end": 2, "rate": 9}]}, "rate between"),
                           ({"effects": [{"fx": "title", "params": {"text": "\u0928\u092e"}}]}, "Devanagari"),
                           ({"captions": {"words": [{"word": "x"}]}}, "start and end")):
            with self.assertRaisesRegex(ZfxError, text):
                self.render(plan, "err.mp4")
        self.assertFalse((self.d / "err.mp4").exists())
        bad = self.d / "bad.mp4"
        bad.write_bytes(b"not a video")
        with self.assertRaisesRegex(ZfxError, "not a readable video"):
            core.probe(bad)

    def test_no_audio_input(self):
        v = self.d / "mute.mp4"
        sh("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:d=2", "-pix_fmt", "yuv420p", str(v))
        r = engine.render({"input": str(v), "effects": [{"fx": "waveform"}, {"fx": "bg_blur"}]}, self.d / "m.mp4", quality="preview")
        self.assertAlmostEqual(core.probe(r["output"])["dur"], 2, delta=0.15)


if __name__ == "__main__":
    unittest.main()
