"""The installer, without downloading anything. Run: .venv/bin/python -m unittest tests.test_install"""
import hashlib, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from zfx import transcribe  # noqa: E402
from zfx.core import ZfxError  # noqa: E402


class Install(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.d = Path(self.t.name).resolve()
        (self.d / "home").mkdir()

    def sh(self, *args, **env):
        e = {k: v for k, v in os.environ.items() if not k.startswith(("ZFX_", "CLAUDE_"))}
        return subprocess.run(["bash", str(ROOT / "install.sh"), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              env={**e, "HOME": str(self.d / "home"), **env}, start_new_session=True)

    def left(self):
        return sorted(str(p.relative_to(self.d)) for p in self.d.rglob("*"))

    def test_dry_run_changes_nothing(self):
        r = self.sh("--dry-run", "--prefix", str(self.d / "zfx"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("nothing was changed", r.stdout)
        self.assertIn(str(self.d / "zfx"), r.stdout)
        self.assertEqual(self.left(), ["home"])

    def test_does_not_touch_what_is_not_its_own(self):
        (self.d / "mine").mkdir()
        (self.d / "mine/a.txt").write_text("x")
        self.assertEqual(self.sh("--prefix", str(self.d / "mine")).returncode, 1)
        other = self.d / "home/.claude/skills/zfx-studio"
        other.mkdir(parents=True)
        before = self.left()
        self.assertEqual(self.sh("--prefix", str(self.d / "zfx")).returncode, 1)
        self.assertEqual(self.left(), before)

    def test_failed_install_is_undone(self):
        stop = self.d / "bin"
        stop.mkdir()
        (stop / "df").write_text("#!/bin/sh\necho h; echo d 1 1 1024 1 /\n")
        (stop / "df").chmod(0o755)
        r = self.sh("--prefix", str(self.d / "zfx"), PATH=f"{stop}:{os.environ['PATH']}")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("removed again", r.stdout)
        self.assertEqual(self.left(), ["bin", "bin/df", "home"])

    def test_uninstall_removes_only_its_own(self):
        venv, skills = self.d / "venv", self.d / "home/.claude/skills"
        skills.mkdir(parents=True)
        (skills / "zfx-studio").symlink_to(ROOT)
        venv.mkdir()
        (venv / "pyvenv.cfg").write_text("")
        self.assertEqual(self.sh("--uninstall", ZFX_VENV=str(venv)).returncode, 1)  # nobody said yes
        self.assertTrue(venv.exists())
        self.assertEqual(self.sh("--uninstall", "--yes", ZFX_VENV=str(venv)).returncode, 0)
        self.assertFalse(venv.exists() or (skills / "zfx-studio").is_symlink())
        self.assertTrue((ROOT / "zfx/engine.py").is_file())
        venv.mkdir()
        (venv / "a.txt").write_text("x")  # a folder that is not a Python environment stays
        self.sh("--uninstall", "--yes", ZFX_VENV=str(venv))
        self.assertTrue((venv / "a.txt").exists())

    def test_no_usage_reports(self):
        r = subprocess.run([sys.executable, "-c", "import zfx, time; from faster_whisper.vad import get_vad_model; get_vad_model(); time.sleep(2); print('ok')"], cwd=ROOT, capture_output=True, text=True,
                           env={**{k: v for k, v in os.environ.items() if "TELEMETRY" not in k}, "HOME": str(self.d / "home")})
        self.assertIn("ok", r.stdout, r.stderr)
        self.assertEqual([p for p in self.left() if "onnxruntime" in p], [])

    def test_every_package_is_locked(self):
        for name in ("requirements.lock", "requirements-ffmpeg.lock"):
            packs = re.split(r"\n(?=[a-z])", (ROOT / name).read_text())[1:]
            self.assertTrue(packs)
            for p in packs:
                self.assertRegex(p, r"^[a-z0-9-]+==[\w.]+")
                self.assertIn("--hash=sha256:", p)
        lock = (ROOT / "requirements.lock").read_text()
        for line in (ROOT / "requirements.txt").read_text().splitlines():
            if line and line[0] != "#":
                self.assertIn("\n" + re.split("[=<>]", line)[0] + "==", lock)

    def test_wrong_speech_model_is_deleted(self):
        self.assertEqual(set(transcribe.PINNED), set(transcribe.MODELS))
        f = self.d / "model.bin"
        f.write_bytes(b"good")
        transcribe.verify(f, hashlib.sha256(b"good").hexdigest())
        with self.assertRaisesRegex(ZfxError, "SHA-256"):
            transcribe.verify(f, "0" * 64)
        self.assertFalse(f.exists())


if __name__ == "__main__":
    unittest.main()
