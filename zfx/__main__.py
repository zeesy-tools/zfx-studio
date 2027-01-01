"""Command line: python -m zfx <command>. `zfx --help` lists them; `zfx edit VIDEO` does the whole job up to the storyboard."""
import argparse, json, shutil, subprocess, sys
from pathlib import Path
from . import __version__
from .core import ASPECTS, QUALITY, ROOT, ZfxError, filters, probe, run
from .effects import REGISTRY, ORDER
from .intents import INTENTS, make_plan
from . import engine


def doctor():
    ok = True

    def row(name, good, fix):
        nonlocal ok
        ok &= bool(good)
        print(f"  {'OK ' if good else 'FAIL'} {name}" + ("" if good else f"  ->  {fix}"))

    print(f"zfx {__version__}, Python {sys.version.split()[0]}")
    row("ffmpeg", shutil.which("ffmpeg"), "run scripts/setup.sh, or on a Mac: brew install ffmpeg")
    if shutil.which("ffmpeg"):
        enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
        row("H.264 encoder (libx264)", "libx264" in enc, "install an ffmpeg build with libx264")
    row("Python 3.9 to 3.12", (3, 9) <= sys.version_info[:2] <= (3, 12), "run scripts/setup.sh with python3.12")
    for mod in ("numpy", "cv2", "PIL", "mediapipe", "uharfbuzz", "freetype"):
        try:
            __import__(mod)
            row(mod, True, "")
        except Exception:
            row(mod, False, "run scripts/setup.sh")
    for f in ("Anton-Regular.ttf", "NotoNastaliqUrdu-Bold.ttf", "NotoNaskhArabic-Bold.ttf", "RobotoSlab-Variable.ttf", "LuckiestGuy-Regular.ttf"):
        row(f"font {f}", (ROOT / "fonts" / f).is_file(), "reinstall the repo; the fonts folder is incomplete")
    free = shutil.disk_usage(".").free / 1e9
    row(f"free disk {free:.1f} GB", free > 1.0, "free at least 1 GB")
    try:
        import faster_whisper  # noqa: F401
        print("  OK  speech to text (the model downloads once, on first use)")
    except Exception:
        print("  --  speech to text is off: run scripts/setup.sh again, or bring your own .srt")
    if shutil.which("ffmpeg"):
        have = filters()
        print("  OK  stabiliser (vidstab)" if "vidstabtransform" in have else "  --  this ffmpeg has no vidstab: a simpler stabiliser is used")
    print("READY" if ok else "NOT READY")
    return 0 if ok else 1


def beside_plan(v, folder):
    """File names in a plan may be relative to the plan itself, not only to the current folder."""
    if isinstance(v, dict):
        return {k: beside_plan(x, folder) for k, x in v.items()}
    if isinstance(v, list):
        return [beside_plan(x, folder) for x in v]
    if isinstance(v, str) and "." in v and len(v) < 2000:
        return "|".join(str((folder / x).resolve()) if x and not Path(x).expanduser().exists() and (folder / x).is_file() else x for x in v.split("|"))
    return v


def join(args):
    """Concatenate clips with ffmpeg's own xfade transitions."""
    infos = [probe(c) for c in args.clips]
    if len(infos) < 2:
        raise ZfxError("join needs two or more clips")
    d = args.duration
    if any(i["dur"] <= d * 2 for i in infos):
        raise ZfxError(f"Every clip must be longer than {d * 2:.1f}s for a {d}s transition")
    w, h = ASPECTS[args.aspect]
    cmd, fc = ["ffmpeg", "-v", "error", "-y"], []
    for i, c in enumerate(args.clips):
        cmd += ["-i", c]
        fc.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps=30,format=yuv420p,settb=AVTB[v{i}]")
        if infos[i]["audio"]:
            fc.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{infos[i]['dur']:.4f}[a{i}]")
        else:
            fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{infos[i]['dur']:.4f}[a{i}]")
    v, a, off = "v0", "a0", 0.0
    for i in range(1, len(infos)):
        off += infos[i - 1]["dur"] - d
        fc.append(f"[{v}][v{i}]xfade=transition={args.transition}:duration={d}:offset={off:.4f}[x{i}]")
        fc.append(f"[{a}][a{i}]acrossfade=d={d}[y{i}]")
        v, a = f"x{i}", f"y{i}"
    run(cmd + ["-filter_complex", ";".join(fc), "-map", f"[{v}]", "-map", f"[{a}]", "-c:v", "libx264", "-crf", "18",
               "-preset", "medium", "-c:a", "aac", "-b:a", "192k", args.out])
    print(args.out)


LANG = ["auto", "english", "roman", "urdu"]
LEVELS = ["light", "normal", "strong"]


def read_plan(path):
    try:
        return beside_plan(json.loads(Path(path).read_text(encoding="utf-8")), Path(path).parent)
    except (OSError, ValueError) as e:
        raise ZfxError(f"Cannot read plan {path}: {e}")


def show(x):
    print(json.dumps(x, indent=1, ensure_ascii=False))


def extra_commands(sub):
    from .director import STYLES
    from .themes import THEMES
    shape = dict(default="9:16", choices=list(ASPECTS))
    p = sub.add_parser("edit", help="raw video to storyboard: repair, transcribe, cut, choose effects; stops for approval")
    p.add_argument("video")
    p.add_argument("--out", help="working folder (default: <video name>-edit next to the video)")
    p.add_argument("--lang", default="auto", choices=LANG)
    p.add_argument("--model", help="speech model: tiny, base, small, turbo, medium")
    p.add_argument("--names", default="", help="names and brand words the speaker uses, to help spelling")
    p.add_argument("--words", help="your own .srt, .vtt or words.json instead of transcribing")
    p.add_argument("--aspect", **shape)
    p.add_argument("--style", choices=list(STYLES))
    p.add_argument("--theme", choices=list(THEMES))
    for a, h in (("brand", "brand.json"), ("title", "opening title"), ("name", "speaker"), ("role", "speaker's role"), ("cta", "closing line"),
                 ("broll", "folder with your own clips and pictures"), ("music", "a song you may use")):
        p.add_argument("--" + a, help=h)
    p.add_argument("--retakes", action="store_true", help="also remove lines that are said again")
    p.add_argument("--no-cut", action="store_true")
    p.add_argument("--no-fix", action="store_true")
    p.add_argument("--seed", type=int, default=7)
    p = sub.add_parser("storyboard", help="picture sheet and table for a plan")
    p.add_argument("plan")
    p.add_argument("out_dir")
    p = sub.add_parser("check", help="look over a finished video")
    p.add_argument("video")
    p = sub.add_parser("transcribe", help="speech to word-timed text, on this computer")
    p.add_argument("video")
    p.add_argument("out", help="words.json (an .srt is written next to it)")
    p.add_argument("--lang", default="auto", choices=LANG)
    p.add_argument("--model")
    p.add_argument("--names", default="")
    p.add_argument("--route", default="urdu", choices=["phonetic", "urdu"], help="how Roman Urdu is made; try the other if spelling looks wrong")
    p = sub.add_parser("cut", help="remove silence, fillers and (with --retakes) repeated lines")
    p.add_argument("video")
    p.add_argument("out")
    p.add_argument("--words")
    p.add_argument("--gap", type=float, default=0.6)
    p.add_argument("--noise", type=float, default=-32.0)
    p.add_argument("--retakes", action="store_true")
    p.add_argument("--keep-fillers", action="store_true")
    p = sub.add_parser("repair", help="stabilise, denoise, clean the voice, HDR to normal")
    p.add_argument("video")
    p.add_argument("out", nargs="?", help="leave out to only measure")
    for a in ("stabilize", "denoise", "voice"):
        p.add_argument("--" + a, nargs="?", const="normal", choices=LEVELS)
    p.add_argument("--auto", action="store_true", help="measure and choose")
    p = sub.add_parser("reframe", help="change the shape, following the face")
    p.add_argument("video")
    p.add_argument("out")
    p.add_argument("--aspect", **shape)
    p.add_argument("--fit", default="auto", choices=["auto", "crop", "follow", "blur"])
    p.add_argument("--quality", default="final", choices=list(QUALITY))
    p = sub.add_parser("assemble", help="put several clips on one timeline with straight cuts")
    p.add_argument("clips", nargs="+")
    p.add_argument("--out", required=True)
    p.add_argument("--aspect", **shape)
    p = sub.add_parser("looks", help="colour looks; --export writes .cube files for other editors")
    p.add_argument("--export", metavar="FOLDER")
    for a, h in (("themes", "colour, font and caption themes"), ("captions", "caption styles"), ("stickers", "drawn stickers")):
        sub.add_parser(a, help=h)
    p = sub.add_parser("sounds", help="sound effects made by this project; --export writes .wav files")
    p.add_argument("--export", metavar="FOLDER")
    p = sub.add_parser("brand", help="write a brand.json to fill in")
    p.add_argument("out")


def more(args):
    cmd = args.cmd
    if cmd == "edit":
        from .director import edit
        v = Path(args.video).expanduser()
        show(edit(v, args.out or v.parent / f"{v.stem}-edit", args.lang, args.model, args.names, args.words, args.aspect, args.style, args.theme, args.brand, args.title,
                  args.name, args.role, args.cta, args.broll, args.music, not args.no_cut, not args.no_fix, args.retakes, args.seed, log=lambda m: print(m, file=sys.stderr)))
    elif cmd == "storyboard":
        from .director import storyboard
        show(storyboard(read_plan(args.plan), args.out_dir))
    elif cmd == "check":
        from .check import check
        rows = check(args.video)
        for r in rows:
            print(f"  {'OK  ' if r['ok'] else 'LOOK'} {r['check']:18} {r['value']}" + (f"  ->  {r['note']}" if r["note"] else ""))
        return 0 if all(r["ok"] for r in rows) else 1
    elif cmd == "transcribe":
        from .transcribe import save, transcribe
        words, lang = transcribe(args.video, args.lang, args.model, args.names, args.route, log=lambda m: print(m, file=sys.stderr))
        show(save(words, args.out, lang))
    elif cmd == "cut":
        from .cut import cut_file
        _, rep, words = cut_file(args.video, args.out, args.words, args.gap, args.noise, not args.keep_fillers, args.retakes)
        if words:
            f = Path(args.out).with_suffix(".words.json")
            f.write_text(json.dumps({"words": words}, ensure_ascii=False, indent=1), encoding="utf-8")
            rep["words"] = str(f)
        show(rep)
    elif cmd == "repair":
        from .repair import measure, repair, suggest
        m = measure(args.video) if args.auto or not args.out else None
        if not args.out:
            show({"measured": m, "suggested": suggest(m)})
        else:
            pick = suggest(m) if args.auto else {}
            show({**repair(args.video, args.out, args.stabilize or pick.get("stabilize"), args.denoise or pick.get("denoise"), args.voice), "measured": m})
    elif cmd == "reframe":
        show(engine.render({"input": args.video, "aspect": args.aspect, "fit": args.fit, "normalize": False}, args.out, quality=args.quality))
    elif cmd == "assemble":
        from .media import assemble
        out = Path(args.out)
        made, cuts = assemble(args.clips, args.aspect, out.parent / ".zfx-cache")
        shutil.copyfile(made, out)
        show({"output": str(out), "cuts": cuts})
    elif cmd == "looks":
        from . import looks
        from .effects import LOOKS
        if args.export:
            d = Path(args.export)
            d.mkdir(parents=True, exist_ok=True)
            for k in looks.LOOKS3D:
                looks.write_cube(k, d / f"zfx-{k}.cube")
            print(f"{len(looks.LOOKS3D)} .cube files in {d}")
        else:
            print("basic: " + ", ".join(LOOKS) + "\n3D:    " + ", ".join(looks.LOOKS3D))
    elif cmd == "themes":
        from .themes import THEMES
        for k, t in THEMES.items():
            print(f"{k:14} {t['main']} {t['highlight']}  {t['font']:11} captions {t['caption']:11} look {t['look']:12} {t['mood']}")
    elif cmd == "captions":
        from .captions import STYLES
        for k, v in STYLES.items():
            print(f"{k:11} {v}")
    elif cmd == "stickers":
        from .stickers import ART, MOTIONS
        print(", ".join(ART) + "\nmotion: " + ", ".join(MOTIONS))
    elif cmd == "sounds":
        from . import sound
        if args.export:
            d = Path(args.export)
            d.mkdir(parents=True, exist_ok=True)
            for k in sound.SFX:
                sound.write_wav(d / f"{k}.wav", sound.sfx(k) * 0.8)
            print(f"{len(sound.SFX)} sounds in {d}")
        else:
            for k, v in sound.SFX.items():
                print(f"{k:12} {v[3]}")
    elif cmd == "brand":
        from .themes import EXAMPLE
        out = Path(args.out)
        if out.exists():
            raise ZfxError(f"{out} already exists; edit it instead")
        out.write_text(json.dumps(EXAMPLE, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{out} written. Fill in your name, colours, font and logo, then use --brand {out}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="zfx", description="ZFX Studio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="check the setup")
    p = sub.add_parser("list", help="all effects")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("info", help="one effect's parameters")
    p.add_argument("name")
    p = sub.add_parser("render", help="render a plan.json")
    p.add_argument("plan")
    p.add_argument("out")
    p.add_argument("--quality", choices=list(QUALITY))
    p.add_argument("--stills", help="comma separated seconds: only save those frames as PNG")
    p = sub.add_parser("preview", help="try one effect quickly (half size, 15 fps)")
    p.add_argument("video")
    p.add_argument("effect")
    p.add_argument("out")
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--duration", type=float)
    p.add_argument("--aspect", default="9:16", choices=list(ASPECTS))
    p.add_argument("--intensity", default="medium", choices=["low", "medium", "high"])
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--quality", default="preview", choices=list(QUALITY))
    p.add_argument("--set", action="append", default=[], metavar="key=value")
    p = sub.add_parser("auto", help="write a plan from an intent")
    p.add_argument("video")
    p.add_argument("intent", choices=list(INTENTS))
    p.add_argument("plan_out")
    for a in ("words", "title", "name", "role", "cta"):
        p.add_argument("--" + a)
    p.add_argument("--aspect", default="9:16", choices=list(ASPECTS))
    p.add_argument("--intensity", choices=["low", "medium", "high"])
    p.add_argument("--seed", type=int, default=7)
    p = sub.add_parser("join", help="join clips with a transition")
    p.add_argument("clips", nargs="+")
    p.add_argument("--out", required=True)
    p.add_argument("--transition", default="fade",
                   choices=["fade", "fadeblack", "wipeleft", "wiperight", "slideleft", "slideright", "circleopen", "dissolve", "smoothleft", "zoomin"])
    p.add_argument("--duration", type=float, default=0.5)
    p.add_argument("--aspect", default="9:16", choices=list(ASPECTS))
    extra_commands(sub)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "doctor":
            return doctor()
        if args.cmd == "list":
            if args.json:
                print(json.dumps([{k: v for k, v in s.items() if k != "fn"} for s in REGISTRY.values()], indent=1))
            else:
                for cat in ORDER:
                    for s in REGISTRY.values():
                        if s["cat"] == cat:
                            print(f"{cat:11} {s['name']:15} {s['doc']}")
                print(f"{len(REGISTRY)} effects")
        elif args.cmd == "info":
            s = REGISTRY.get(args.name)
            if not s:
                raise ZfxError(f"Unknown effect {args.name!r}. Run: zfx list")
            print(json.dumps({k: v for k, v in s.items() if k != "fn"}, indent=1))
        elif args.cmd == "render":
            try:
                plan = beside_plan(json.loads(Path(args.plan).read_text(encoding="utf-8")), Path(args.plan).parent)
            except (OSError, ValueError) as e:
                raise ZfxError(f"Cannot read plan {args.plan}: {e}")
            stills = [float(x) for x in args.stills.split(",")] if args.stills else None
            print(json.dumps(engine.render(plan, args.out, quality=args.quality, stills=stills, log=lambda m: print(m, file=sys.stderr)), indent=1))
        elif args.cmd == "preview":
            params = {}
            for kv in args.set:
                if "=" not in kv:
                    raise ZfxError(f"--set needs key=value, got {kv!r}")
                k, v = kv.split("=", 1)
                d = REGISTRY.get(args.effect, {}).get("params", {}).get(k)
                params[k] = v.lower() in ("1", "true", "yes") if isinstance(d, bool) else float(v) if isinstance(d, (int, float)) else v
            e = {"fx": args.effect, "start": args.start, "params": params}
            if args.duration:
                e["duration"] = args.duration
            plan = {"input": args.video, "aspect": args.aspect, "intensity": args.intensity, "seed": args.seed, "effects": [e]}
            print(json.dumps(engine.render(plan, args.out, quality=args.quality), indent=1))
        elif args.cmd == "auto":
            plan = make_plan(args.video, args.intent, args.words, args.title, args.name, args.role, args.cta, args.aspect, args.intensity, args.seed)
            Path(args.plan_out).write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
            print(args.plan_out)
        elif args.cmd == "join":
            join(args)
        else:
            return more(args)
    except ZfxError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
