"""Profile, rules, history, add-ons, stock and cover. No internet. Run: .venv/bin/python -m unittest tests.test_home"""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from zfx import home, stock, tools  # noqa: E402
from zfx.core import ZfxError  # noqa: E402


class Home(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        os.environ["ZFX_HOME"] = str(self.d / "home")

    def test_profile_rules_and_keys(self):
        home.set_profile(name="A", language="roman", platform="youtube")
        self.assertEqual(home.set_profile(name=""), {"language": "roman", "platform": "youtube"})
        with self.assertRaises(ZfxError):
            home.set_profile(platform="nowhere")
        home.learn("No emoji"); home.learn("no  emoji")
        self.assertEqual(home.rules(), ["No emoji"])
        self.assertEqual(home.forget(1), "No emoji")
        home.set_key("pexels", "x")
        self.assertEqual((home.folder() / "keys.json").stat().st_mode & 0o777, 0o600)

    def test_next_video_gets_another_theme(self):
        self.assertEqual(home.fresh(("a", "b"), "theme"), "a")
        home.remember({"theme": "a", "effects": [{"fx": "push"}]}, self.d / "1.mp4")
        self.assertEqual(home.fresh(("a", "b"), "theme"), "b")
        home.remember({"theme": "b", "effects": []}, self.d / "2.mp4")
        self.assertEqual(home.fresh(("a", "b"), "theme"), "a")

    def test_tools_page_is_current(self):
        self.assertEqual(tools.markdown().strip(), (ROOT / "docs/TOOLS.md").read_text(encoding="utf-8").strip())

    def test_stock_reads_both_sites(self):
        f = {"file_type": "video/mp4", "width": 1080, "height": 1920, "link": "u"}
        self.assertEqual(list(stock.read_pexels({"videos": [{"id": 1, "duration": 5, "video_files": [f, {**f, "width": 2160, "height": 3840}], "url": "p", "user": {"name": "n"}}]}))[0]["w"], 1080)
        self.assertEqual(list(stock.read_pixabay({"hits": [{"id": 1, "duration": 5, "videos": {"large": {"url": "", "width": 0, "height": 0}, "medium": {"url": "m", "width": 1920, "height": 1080}}, "pageURL": "p", "user": "n"}]}))[0]["url"], "m")
        with self.assertRaisesRegex(ZfxError, "No stock key"):
            stock.search("road")

    def test_cover(self):
        from zfx.cover import cover
        v = self.d / "v.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=3", "-pix_fmt", "yuv420p", str(v)], check=True)
        a, b = cover(v, self.d / "a.png", "TWO WORDS", 1.0), cover(v, self.d / "b.png", "", 1.0)
        self.assertEqual(a["size"], [1080, 1920])
        self.assertNotEqual(Image.open(a["cover"]).tobytes(), Image.open(b["cover"]).tobytes())


if __name__ == "__main__":
    unittest.main()
