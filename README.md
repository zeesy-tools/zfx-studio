# ZFX Studio

[![tests](https://github.com/zeesy-tools/zfx-studio/actions/workflows/test.yml/badge.svg)](https://github.com/zeesy-tools/zfx-studio/actions/workflows/test.yml)

A video editor for Claude Code that runs on your own computer. Say "edit my video": it repairs the footage, writes the
captions, cuts the pauses, chooses the effects and shows you a storyboard. It renders only after you say yes.

Speaks English, Roman Urdu and Urdu. No API key, no paid service. MIT.

<p align="center"><img src="docs/demos/hero.gif" width="270" alt="A snowy mountain walk edited with ZFX Studio: title, word behind the person, captions, before and after"></p>

[Watch the 30 second demo with sound](docs/demos/zfx-demo-30s.mp4). The graphics, sounds and music were all made by code from this project; the footage is the owner's own.

| Words behind you | Captions | Transitions | Graphics |
|---|---|---|---|
| ![](docs/demos/behind-you.gif) | ![](docs/demos/captions.gif) | ![](docs/demos/transitions.gif) | ![](docs/demos/graphics.gif) |

> **Early version (0.7).** Every effect was rendered on a moving video in 9:16, 16:9 and 1:1 and looked at frame by frame.
> [GAPS.md](GAPS.md) lists what is still untested.

## Install
One line in Terminal:

    curl -fsSL https://raw.githubusercontent.com/zeesy-tools/zfx-studio/main/install.sh | bash

Or as a plugin, inside Claude Code:

    /plugin install zfx-studio --marketplace zeesy-tools/zfx-studio

Or by hand: `git clone https://github.com/zeesy-tools/zfx-studio && bash zfx-studio/install.sh`

The first line puts the program in `~/zfx-studio` and links it into `~/.claude/skills`. Setup makes a private Python environment
(about 950 MB) and ends with `READY`; with the plugin it runs on your first video. It is tested on Mac (Apple chip) and Linux, not on Windows, and needs Python 3.9 to 3.12, or [uv](https://docs.astral.sh/uv). If ffmpeg is missing, a private copy
is added. The speech model (480 MB) downloads on first use; after that it works offline.

Then open Claude Code and say: `edit my video ~/Desktop/clip.mp4`, `make a montage of this folder with song.mp3` or `make shorts from podcast.mp4`

## Without Claude

    ./zfx.sh edit clip.mp4 --name "Your Name" --role "Founder" --cta "Comment RING"   # makes plan.json and a storyboard, then stops
    ./zfx.sh render clip-edit/plan.json clip-edit/final.mp4                           # after you approve it
    ./zfx.sh check clip-edit/final.mp4
    ./zfx.sh montage my-clips/ --music song.mp3 --length 30                           # clips and photos on the beat
    ./zfx.sh shorts podcast.mp4                                                       # lists the best passages; then --make 1,3

## What is inside

| | |
|---|---|
| Montage | Clips and photos cut on the beat of your song; picks sharp moments and never the same one twice |
| Shorts | Finds passages of a long talk that stand on their own, and takes the ones you choose to a storyboard each |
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
| Story | Guides Claude follows: hook, arc, script, 10 styles, review, cover, post text and posting time |
| Memory | Your language, platform, brand and corrections, kept on your computer; new videos avoid the last colour themes |
| Cover, stock clips | Cover from the sharpest face frame; free Pexels and Pixabay clips with your own free key |
| Brand | 12 themes, or your colours, font and logo in `brand.json` |

`./zfx.sh list` shows all 132 effects; `./zfx.sh --help` shows every command. Details: [catalogue](docs/CATALOGUE.md).

## Limits
- No music is included. Use songs you have the right to use.
- Roman Urdu has no fixed spelling: read the captions before you post. Names can be added with `--names`.
- Person cut-outs can look soft around hair. Background effects are the slowest part.
- It does not post to social media, generate video or remove objects.

## More
[Free add-ons](docs/TOOLS.md) · [Coverage](docs/COVERAGE.md) · [Benchmarks](docs/BENCHMARKS.md) · [Other projects](docs/COMPARISON.md) · [Third-party licences](THIRD_PARTY.md) · [Contributing](CONTRIBUTING.md)

[More from ZeeSy Tools](https://github.com/zeesy-tools)
