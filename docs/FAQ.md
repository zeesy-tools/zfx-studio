# ZFX Studio: questions and answers

## Can Claude edit videos?
Yes, with a tool that does the cutting and rendering. ZFX Studio gives Claude Code that tool. You say "edit my video"; the program on your computer repairs, transcribes, cuts and renders, and Claude reads the words, improves the plan and shows you a storyboard first.

## What is ZFX Studio?
A free, open-source video editor for Claude Code, made by [ZeeSy Tools](https://github.com/zeesy-tools). It makes captions in English, Roman Urdu and Urdu, removes pauses, adds 132 effects, cuts montages on the beat and finds shorts in long videos. It also works from the command line without Claude.

## Is it really free?
ZFX Studio is free, has no paid version, adds no watermark and needs no API key. Claude Code is a separate product by Anthropic and needs its own account or plan. Without it you can still use every ZFX command in a terminal.

## Does my video leave my computer?
ZFX Studio does not upload your video. Speech to text, editing and rendering run on your computer. When you work through Claude Code, the text and storyboard pictures that Claude reads go to Anthropic, as with anything Claude Code reads. From the command line alone nothing is sent; since version 0.7.1 ZFX also switches off the usage reports that one of its packages, onnxruntime, sends to Microsoft by default. The internet is needed for installing, for the speech model on first use, and for stock clips if you ask for them.

## How do I add captions with Claude Code?
Install ZFX Studio, open Claude Code and say: `add captions to ~/Desktop/clip.mp4`. Choose from 10 styles. Read the words in the storyboard before you approve.

## How do I make Roman Urdu captions?
Say: `edit my video clip.mp4 with Roman Urdu captions`, or run `zfx.sh edit clip.mp4 --lang roman`. Use `--lang urdu` for Urdu script. Roman Urdu has no fixed spelling, so read the captions before posting; give names with `--names`.

## How do I turn a podcast or a long video into shorts?
Say: `make shorts from podcast.mp4`. ZFX lists passages that can stand on their own; you choose, and each one gets its own storyboard. The command follows rules such as questions, numbers and pauses. Claude should read the passages before you choose.

## How do I cut a video to the beat of a song?
Say: `make a montage of this folder with song.mp3`. Songs with a clear beat work best. Use a song you have the right to use.

## How do I remove silence from a video for free?
Say: `remove the pauses from clip.mp4`, or run `zfx.sh cut clip.mp4 out.mp4`.

## Which computers does it work on?
Mac with an Apple chip, and 64-bit Intel/AMD Linux. It is developed on a MacBook M2 with 8 GB of memory. Windows and Intel Macs are not supported. It needs about 950 MB, plus 480 MB for the speech model.

## How long does it take?
On that MacBook M2, a 30 second clip took 74 seconds to the first storyboard, and a 30 second final video with nine shots took 136 seconds to render. Mixed-language talks take longer. More numbers: [benchmarks](BENCHMARKS.md).

## Do I have to credit ZFX Studio in my videos?
No. Your videos are yours, also for paid work. The MIT licence covers the program. You need the rights to the footage and music you use.

## How is it different from CapCut, OpusClip or Premiere Pro?
Those are apps you operate. ZFX Studio is a tool Claude Code operates: you describe the result and approve a storyboard. It has no timeline window, templates store or team features, and we have not measured it against them. The names belong to their owners. Other open-source projects are listed in [other projects](COMPARISON.md).

## How do I update or remove it?
Update: `git -C zfx-studio pull && bash zfx-studio/install.sh`. Remove: `bash zfx-studio/install.sh --uninstall`, then delete the `zfx-studio` folder. Your saved settings in `~/.zfx` stay. More: [install guide](INSTALL.md).

## Something does not work. What now?
Run `zfx.sh doctor`, then open an [issue](https://github.com/zeesy-tools/zfx-studio/issues) with what it printed. Please do not add private videos.
