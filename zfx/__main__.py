"""Command line: python -m zfx <command>. `zfx --help` lists them; `zfx edit VIDEO` does the whole job up to the storyboard."""
import argparse, json, shutil, subprocess, sys
from pathlib import Path
from . import __version__
from .core import ASPECTS, QUALITY, ROOT, ZfxError, filters, probe, run
from .effects import REGISTRY, ORDER
from .intents import INTENTS, make_plan
from . import engine, home


def doctor():
    ok = True

    def row(name, good, fix):
        nonlocal ok
        ok &= bool(good)
        print(f"  {'OK ' if good else 'FAIL'} {name}" + ("" if good else f"  ->  {fix}"))

    print(f"zfx {__version__}, Python {sys.version.split()[0]}")
    row("ffmpeg", shutil.which("ffmpeg"), "run install.sh, or on a Mac: brew install ffmpeg")
    if shutil.which("ffmpeg"):
        enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
        row("H.264 encoder (libx264)", "libx264" in enc, "install an ffmpeg build with libx264")
    row("Python 3.9 to 3.12", (3, 9) <= sys.version_info[:2] <= (3, 12), "run install.sh")
    for mod in ("numpy", "cv2", "PIL", "mediapipe", "uharfbuzz", "freetype"):
        try:
            __import__(mod)
            row(mod, True, "")
        except Exception:
            row(mod, False, "run install.sh" + (" (Linux also needs: sudo apt-get install libgl1 libegl1 libgles2 libglib2.0-0)" if sys.platform == "linux" else ""))
    for f in ("Anton-Regular.ttf", "NotoNastaliqUrdu-Bold.ttf", "NotoNaskhArabic-Bold.ttf", "RobotoSlab-Variable.ttf", "LuckiestGuy-Regular.ttf"):
        row(f"font {f}", (ROOT / "fonts" / f).is_file(), "reinstall the repo; the fonts folder is incomplete")
    free = shutil.disk_usage(".").free / 1e9
    row(f"free disk {free:.1f} GB", free > 1.0, "free at least 1 GB")
    try:
        import faster_whisper  # noqa: F401
        print("  OK  speech to text (the model downloads once, on first use)")
    except Exception:
        print("  --  speech to text is off: run install.sh again, or bring your own .srt")
    if shutil.which("ffmpeg"):
        have = filters()
        print("  OK  stabiliser (vidstab)" if "vidstabtransform" in have else "  --  this ffmpeg has no vidstab: a simpler stabiliser is used")
    print("READY" if ok else "NOT READY")
    return 0 if ok else 1


def selftest():
    """Draw a short test video with this installation and measure it. No internet, no footage needed."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        src, out = Path(d) / "in.mp4", Path(d) / "out.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=2", "-f", "lavfi", "-i", "sine=f=300:d=2",
             "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac", "-shortest", str(src)])
        engine.render({"input": str(src), "aspect": "9:16", "effects": [{"fx": "title", "start": 0, "duration": 2, "params": {"text": "ZFX"}}]}, out, quality="preview")
        i = probe(out)
        good = [i["w"], i["h"]] == [540, 960] and abs(i["dur"] - 2) < 0.2 and i["audio"]
    print(f"  {'OK ' if good else 'FAIL'} test video: {i['w']}x{i['h']}, {i['dur']:.1f} s, {'with' if i['audio'] else 'no'} sound")
    return 0 if good else 1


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
    p.add_argument("--lang", choices=LANG, help="default: your profile, else auto")
    p.add_argument("--model", help="speech model: tiny, base, small, turbo, medium")
    p.add_argument("--names", default="", help="names and brand words the speaker uses, to help spelling")
    p.add_argument("--words", help="your own .srt, .vtt or words.json instead of transcribing")
    p.add_argument("--aspect", choices=list(ASPECTS), help="default: the shape for your profile's platform, else 9:16")
    p.add_argument("--style", choices=list(STYLES))
    p.add_argument("--theme", choices=list(THEMES))
    for a, h in (("brand", "brand.json"), ("title", "opening title"), ("name", "speaker"), ("role", "speaker's role"), ("cta", "closing line"),
                 ("broll", "folder with your own clips and pictures"), ("music", "a song you may use")):
        p.add_argument("--" + a, help=h)
    p.add_argument("--retakes", action="store_true", help="also remove lines that are said again")
    p.add_argument("--no-cut", action="store_true")
    p.add_argument("--no-fix", action="store_true")
    p.add_argument("--seed", type=int, default=7)
    p = sub.add_parser("montage", help="clips and photos cut on the beat of a song, up to the storyboard")
    p.add_argument("clips", nargs="+", help="files or folders")
    p.add_argument("--music", required=True, help="a song you may use")
    p.add_argument("--out", help="working folder (default: montage-edit next to the clips)")
    p.add_argument("--length", type=float, default=30)
    p.add_argument("--pace", default="normal", choices=["calm", "normal", "fast"])
    p.add_argument("--start", type=float, help="second of the song to start at; left out, its strongest part")
    p.add_argument("--keep-sound", action="store_true", help="keep the clips' own sound quietly under the song")
    p.add_argument("--aspect", choices=list(ASPECTS))
    p.add_argument("--style", choices=list(STYLES))
    p.add_argument("--theme", choices=list(THEMES))
    for a in ("brand", "title", "cta"):
        p.add_argument("--" + a)
    p.add_argument("--seed", type=int, default=7)
    p = sub.add_parser("shorts", help="find the best passages of a long talk; --make takes them to storyboards")
    p.add_argument("video")
    p.add_argument("--make", metavar="WHICH", help="numbers from the list (1,3) or times (2:10-2:55)")
    p.add_argument("--out", help="working folder (default: <video name>-shorts next to the video)")
    p.add_argument("-n", type=int, default=5, help="how many to find")
    p.add_argument("--min", type=float, default=20)
    p.add_argument("--max", type=float, default=60)
    p.add_argument("--lang", choices=LANG)
    p.add_argument("--model")
    p.add_argument("--names", default="")
    p.add_argument("--words", help="your own .srt, .vtt or words.json")
    p.add_argument("--aspect", choices=list(ASPECTS), help="default 9:16")
    p.add_argument("--style", choices=list(STYLES))
    p.add_argument("--theme", choices=list(THEMES))
    for a in ("brand", "name", "role", "cta", "broll", "music"):
        p.add_argument("--" + a)
    p = sub.add_parser("beats", help="tempo, beat times and the strongest part of a song")
    p.add_argument("song")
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
    p = sub.add_parser("profile", help="who you are and where you post; kept on this computer")
    for a in home.FIELDS:
        p.add_argument("--" + a, choices={"language": home.LANGS, "platform": tuple(home.PLATFORMS)}.get(a))
    p = sub.add_parser("learn", help="remember a rule for every later video; without text, list the rules")
    p.add_argument("rule", nargs="*")
    p.add_argument("--forget", type=int, metavar="NUMBER")
    sub.add_parser("history", help="your last finished videos and their looks")
    p = sub.add_parser("tools", help="free add-ons: what each adds, and how to do without it")
    p.add_argument("--add", metavar="NAME", help="run that tool's own install command")
    p.add_argument("--markdown", action="store_true", help="the docs page")
    p = sub.add_parser("key", help="save a free stock-video key (type it in your own terminal)")
    p.add_argument("site", choices=["pexels", "pixabay"])
    p = sub.add_parser("stock", help="find free stock clips; --to downloads them, named so that edit --broll can place them")
    p.add_argument("words", help="what to look for, for example: mountain road")
    p.add_argument("--to", metavar="FOLDER")
    p.add_argument("-n", type=int, default=3)
    p.add_argument("--aspect", **shape)
    p = sub.add_parser("cover", help="a cover picture: the best frame with your words")
    p.add_argument("video", help="best taken from the clean video, before captions")
    p.add_argument("out")
    p.add_argument("--title", default="", help="two or three words; | starts a new line")
    p.add_argument("--at", type=float, help="second to use; left out, the sharpest frame with a face")
    p.add_argument("--aspect", **shape)
    p.add_argument("--theme", choices=list(THEMES))
    p.add_argument("--brand")
    p.add_argument("--style", default="blocks", choices=["rise", "outline", "blocks", "highlighter", "poster"])
    p.add_argument("--size", type=float, default=128)


def more(args):
    cmd = args.cmd
    if cmd == "edit":
        from .director import edit
        v, me = Path(args.video).expanduser(), home.profile()
        args.lang = args.lang or me.get("language", "auto")
        args.aspect = args.aspect or home.PLATFORMS.get(me.get("platform"), "9:16")
        args.brand = args.brand or me.get("brand")
        show(edit(v, args.out or v.parent / f"{v.stem}-edit", args.lang, args.model, args.names, args.words, args.aspect, args.style, args.theme, args.brand, args.title,
                  args.name, args.role, args.cta, args.broll, args.music, not args.no_cut, not args.no_fix, args.retakes, args.seed, log=lambda m: print(m, file=sys.stderr)))
    elif cmd == "montage":
        from .montage import montage
        me, first = home.profile(), Path(args.clips[0]).expanduser()
        show(montage(args.clips, args.music, args.out or (first if first.is_dir() else first.parent) / "montage-edit", args.length, args.pace, args.start,
                     args.aspect or home.PLATFORMS.get(me.get("platform"), "9:16"), args.style, args.theme, args.brand or me.get("brand"), args.title, args.cta, args.keep_sound, args.seed,
                     log=lambda m: print(m, file=sys.stderr)))
    elif cmd == "shorts":
        from .shorts import shorts
        v, me = Path(args.video).expanduser(), home.profile()
        show(shorts(v, args.out or v.parent / f"{v.stem}-shorts", args.make, args.n, args.min, args.max, args.lang or me.get("language", "auto"), args.model, args.names, args.words,
                    log=lambda m: print(m, file=sys.stderr), aspect=args.aspect or "9:16", style=args.style, theme=args.theme, brand=args.brand or me.get("brand"), name=args.name,
                    role=args.role, cta=args.cta, broll=args.broll, music=args.music))
    elif cmd == "beats":
        from .beats import best_part, listen
        song = listen(args.song)
        show({**{k: song[k] for k in ("tempo", "steady", "duration")}, "strongest_15s_from": song["beats"][best_part(song, 15)], "strongest_30s_from": song["beats"][best_part(song, 30)],
              "bars": [song["beats"][i] for i in song["bars"]], "beats": song["beats"]})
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
    elif cmd == "profile":
        given = {k: getattr(args, k) for k in home.FIELDS}
        show(home.set_profile(**given) if any(v is not None for v in given.values()) else home.profile())
    elif cmd == "learn":
        if args.forget is not None:
            print("Forgotten: " + home.forget(args.forget))
        elif args.rule:
            home.learn(" ".join(args.rule))
        print("\n".join(f"{i}. {x}" for i, x in enumerate(home.rules(), 1)) or "No rules yet")
    elif cmd == "history":
        for h in home.history():
            print(f"{h['date']}  {h['style'] or '-':12} {h['theme'] or '-':13} {h['captions'] or '-':11} {h['video']}")
    elif cmd == "tools":
        from . import tools
        print(tools.add(args.add, lambda c: subprocess.run(c)) if args.add else tools.markdown() if args.markdown else tools.table())
    elif cmd == "key":
        if not sys.stdin.isatty():
            raise ZfxError("Type this in your own terminal, so the key never passes through a chat")
        import getpass
        home.set_key(args.site, getpass.getpass(f"{args.site} key (not shown): "))
        print(f"Saved in {home.folder() / 'keys.json'}, readable only by you")
    elif cmd == "stock":
        from . import stock
        found = stock.search(args.words, args.aspect, max(1, args.n))
        for f in found:
            print(f"{f['site']:8} {f['dur']:>3}s {f['w']}x{f['h']}  {f['page']}  by {f['by']}")
        if not found:
            print("Nothing found. Try simpler English words")
        elif args.to:
            print("\n".join(stock.download(found, args.words, args.to)))
    elif cmd == "cover":
        from .cover import cover
        show(cover(args.video, args.out, args.title, args.at, args.aspect, args.theme, args.brand, args.style, args.size))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="zfx", description="ZFX Studio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="check the setup")
    sub.add_parser("selftest", help="render a 2 second test video and measure it")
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
        if args.cmd == "selftest":
            return selftest()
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
            done = engine.render(plan, args.out, quality=args.quality, stills=stills, log=lambda m: print(m, file=sys.stderr))
            if not stills and (args.quality or plan.get("quality", "final")) == "final":
                try:
                    home.remember(plan, args.out)
                except (OSError, ZfxError) as e:  # the video is finished; a memory problem must not look like a failed render
                    print(f"NOTE: not added to your history: {e}", file=sys.stderr)
            print(json.dumps(done, indent=1))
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
