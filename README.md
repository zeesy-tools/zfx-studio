# ZFX Studio

[![tests](https://github.com/zeesy-tools/zfx-studio/actions/workflows/test.yml/badge.svg)](https://github.com/zeesy-tools/zfx-studio/actions/workflows/test.yml)

**ZFX Studio is a free, open-source video editor for Claude Code.** Say "edit my video" and it repairs the footage, writes the
captions, cuts the pauses, chooses the effects and shows you a storyboard. It renders only after you say yes.

It runs on your own computer: no API key, no watermark, no paid version. Captions in English, Roman Urdu and Urdu.

[Install](#install) · [Features](#features) · [Questions](#questions) · [Every feature](docs/FEATURES.md) · [Roman Urdu mein parhein](docs/ROMAN-URDU.md)

<p align="center"><img src="docs/demos/hero.gif" width="270" alt="A snowy mountain walk edited with ZFX Studio: title, word behind the person, captions, before and after"></p>

[Watch the 30 second demo with sound](docs/demos/zfx-demo-30s.mp4). The graphics, sounds and music were all made by code from this project; the footage is the owner's own.

| Words behind you | Captions | Transitions | Graphics |
|---|---|---|---|
| ![](docs/demos/behind-you.gif) | ![](docs/demos/captions.gif) | ![](docs/demos/transitions.gif) | ![](docs/demos/graphics.gif) |

> **Version 0.7.** Tested: installing from nothing and the whole test suite on Mac and Linux on every change; every effect rendered
> in 9:16, 16:9 and 1:1 and looked at frame by frame; captions on real English and Urdu speech. Not everything is: [what is still untested](GAPS.md).

## Install
**Mac with an Apple chip, or 64-bit Linux. Windows and Intel Macs are not supported.** One line in Terminal:

    git clone https://github.com/zeesy-tools/zfx-studio && bash zfx-studio/install.sh

It shows what it will do, asks before it links itself into Claude Code, and ends with a small test video and `READY`.
Everything stays in the `zfx-studio` folder (about 950 MB) plus that one link. No administrator rights, no account.
Every package is an exact version checked against its SHA-256. Missing Python or ffmpeg? It adds private copies.

| | |
|---|---|
| Look first, change nothing | `bash zfx-studio/install.sh --dry-run` |
| Another folder | `bash zfx-studio/install.sh --prefix ~/tools/zfx` |
| No questions, for scripts and agents | add `--yes`, or `--yes --no-link` to leave `~/.claude` alone |
| Update | `git -C zfx-studio pull && bash zfx-studio/install.sh` |
| Remove | `bash zfx-studio/install.sh --uninstall` |

Or as a plugin, inside Claude Code: `/plugin install zfx-studio --marketplace zeesy-tools/zfx-studio` (setup runs on your first video).

What is downloaded, from where, other agents, and help when it stops: **[install guide](docs/INSTALL.md)**

Then open Claude Code and say: `edit my video ~/Desktop/clip.mp4`, `make a montage of this folder with song.mp3` or `make shorts from podcast.mp4`

## Without Claude

    ./zfx.sh edit clip.mp4 --name "Your Name" --role "Founder" --cta "Comment RING"   # makes plan.json and a storyboard, then stops
    ./zfx.sh render clip-edit/plan.json clip-edit/final.mp4                           # after you approve it
    ./zfx.sh check clip-edit/final.mp4
    ./zfx.sh montage my-clips/ --music song.mp3 --length 30                           # clips and photos on the beat
    ./zfx.sh shorts podcast.mp4                                                       # lists the best passages; then --make 1,3

## Features

**132 effects · 60 designed scenes · 21 transitions · 23 colour looks · 10 caption styles · 12 themes · 35 stickers · 21 sound effects**

| | |
|---|---|
| **Edit a whole video** | From a raw clip to a storyboard in one sentence, in 10 editing styles |
| **Auto captions** | Local Whisper speech to text, word by word, in English, Urdu and Roman Urdu; or bring an .srt. 10 styles, kept away from the face, graphics and app buttons |
| **Long video to shorts** | Finds passages of a podcast or talk that stand on their own, and takes the ones you choose to a storyboard each |
| **Montage on the beat** | Clips and photos cut to your song; picks sharp moments and never the same one twice |
| **Silence remover** | Pauses, um/uh, and lines said twice (shown first, removed when you agree) |
| **Repair** | Stabilise, picture noise, voice clean-up, HDR phone video to normal |
| **Reframe** | 9:16, 1:1, 16:9, with a crop that follows the face |
| **Colour** | 23 looks, your own .cube LUTs, looks exported as .cube |
| **Transitions and camera** | Push, zoom through, film burn, ink, shapes and more; keyframes, parallax, snap zoom |
| **Titles and motion graphics** | Words behind the person, title and name-tag styles, charts, quotes, prices, steps, polls, end card |
| **B-roll and stickers** | Your clips in 6 layouts, matched to spoken words by file name; drawn animated stickers; free Pexels and Pixabay clips with your own free key |
| **Sound** | Sound effects made by this project's own code; your music, lowered under the voice |
| **Cover picture** | The sharpest face frame with your title |
| **Brand and memory** | Your colours, font and logo; your language, platform and corrections, kept on your computer |
| **Guides** | What Claude follows for hook, arc, script, review, post text and posting time |

The full list, with commands and all 132 effects by name: **[every feature](docs/FEATURES.md)**. Settings of each effect: [catalogue](docs/CATALOGUE.md).

## Questions

**Can Claude edit videos?** Yes, with a tool that does the cutting and rendering. ZFX Studio is that tool: Claude plans, your computer does the work.

**Is it free?** Yes. Claude Code is a separate product and needs its own account; ZFX also works from a terminal without it.

**Is my video uploaded?** ZFX does not upload it. With Claude Code, the text and storyboard pictures that Claude reads go to Anthropic.

**Do I have to credit ZFX in my videos?** No.

**Mac, Windows, Linux?** Macs with an Apple chip, and 64-bit Linux. Not Windows, not Intel Macs.

More answers: [FAQ](docs/FAQ.md)

## Limits
- No music is included. Use songs you have the right to use.
- Roman Urdu has no fixed spelling: read the captions before you post. Names can be added with `--names`.
- Person cut-outs can look soft around hair. Background effects are the slowest part.
- It does not post to social media, generate video or remove objects.

## More
If ZFX Studio helped you, a star helps other people find it. Ideas and problems: [issues](https://github.com/zeesy-tools/zfx-studio/issues).

[Free add-ons](docs/TOOLS.md) · [Coverage](docs/COVERAGE.md) · [Benchmarks](docs/BENCHMARKS.md) · [Other projects](docs/COMPARISON.md) · [Third-party licences](THIRD_PARTY.md) · [Contributing](CONTRIBUTING.md)

[More from ZeeSy Tools](https://github.com/zeesy-tools)
