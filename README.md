# ZFX Studio

A video editor for Claude Code that runs on your own computer. Say "edit my video": it repairs the footage, writes the
captions, cuts the pauses, chooses the effects and shows you a storyboard. It renders only after you say yes.

Speaks English, Roman Urdu and Urdu. No API key, no paid service. MIT.

> **Early version (0.5).** Every effect was rendered on a moving video in 9:16, 16:9 and 1:1 and looked at frame by frame, with one speaker.
> [GAPS.md](GAPS.md) lists what is still untested.

## Install

    git clone https://github.com/zeesy-tools/zfx-studio
    cd zfx-studio
    bash install.sh

This links the folder into `~/.claude/skills`, creates a private Python environment here (about 850 MB) and ends with
`READY`. It needs Python 3.9 to 3.12, or [uv](https://docs.astral.sh/uv). If ffmpeg is missing, a copy is added inside
this folder. The speech model (480 MB) downloads on first use; after that it works offline.

Then open Claude Code and say: `edit my video ~/Desktop/clip.mp4`

## Without Claude

    ./zfx.sh edit clip.mp4 --name "Your Name" --role "Founder" --cta "Comment RING"   # makes plan.json and a storyboard, then stops
    ./zfx.sh render clip-edit/plan.json clip-edit/final.mp4                           # after you approve it
    ./zfx.sh check clip-edit/final.mp4

## What is inside

| | |
|---|---|
| Speech to text | Local Whisper, word by word. English, Urdu, Roman Urdu; or bring an .srt |
| Captions | 10 styles, kept away from the face, graphics and app buttons. Urdu shaping built in |
| Cutting | Silence, um/uh, lines said twice (shown first, removed when you agree) |
| Repair | Stabilise, picture noise, voice clean-up, HDR phone video to normal |
| Shape | 9:16, 1:1, 16:9, with a crop that follows the face |
| Colour | 23 looks, your own .cube LUTs, looks exported as .cube |
| Transitions, camera | Push, zoom through, film burn, ink, shapes and more; keyframes, parallax, snap zoom |
| Titles and graphics | Title and name-tag styles, charts, quotes, prices, steps, polls, end card, 51 designed scenes |
| B-roll, stickers | Your clips in 6 layouts, matched to spoken words by file name; 35 drawn animated stickers |
| Sound | 21 sound effects made by this project's own code; your music, lowered under the voice |
| Brand | 12 themes, or your colours, font and logo in `brand.json` |

`./zfx.sh list` shows all 132 effects; `./zfx.sh --help` shows every command. Details: [catalogue](docs/CATALOGUE.md).

## Limits
- No music is included. Use songs you have the right to use.
- Roman Urdu has no fixed spelling: read the captions before you post. Names can be added with `--names`.
- Person cut-outs can look soft around hair. Background effects are the slowest part.
- It does not post to social media, generate video or remove objects.

## More
[Coverage](docs/COVERAGE.md) · [Benchmarks](docs/BENCHMARKS.md) · [Other projects](docs/COMPARISON.md) · [Third-party licences](THIRD_PARTY.md)

A [ZeeSy Tools](https://github.com/zeesy-tools) project.
