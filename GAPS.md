# Gaps and progress

Work list, in order. To resume: start at the first row that is not `built`.
`built` = code written, imports, committed. It does **not** mean tested; see "Not tested yet" at the end.

| # | Gap | What was missing | Plan | Status |
|---|---|---|---|---|
| 1 | Chunk seams (new find) | Colour fix, text position and object tracking were measured again every 4 s chunk, so they could jump | Measure once per clip / per effect | built |
| 2 | Known issues in CLAUDE.md | led_board Urdu size, number_arc spacing, glass_widgets, editor_timeline, profile_grid, words over hair | Fix layout code | built |
| 3 | Transcription | None; captions needed an outside file | Local faster-whisper; English, Roman Urdu, Urdu; SRT in and out | built |
| 4 | Cutting | Silence and fillers only, separate script, no retakes | `zfx cut`: silence, fillers, repeated takes | built |
| 5 | Repair | No stabilise, denoise or HDR handling; weak voice cleanup | `zfx repair` | built |
| 6 | Reframe | Fixed crop | Crop that follows the face; 9:16, 1:1, 16:9 | built |
| 7 | Sound | One noise whoosh, no music | Synthesised sound pack, music mix with ducking | built |
| 8 | Colour | 6 simple looks, no LUT | 3D LUT looks, .cube import and export | built |
| 9 | Transitions | 8, mostly overlays | Real two-shot transitions; multi-clip input | built |
| 10 | Camera | No keyframes | Keyframes, snap zoom, handheld, roll, parallax, pull out | built |
| 11 | Titles, lower thirds, graphics | One lower third, one title | Style families, charts, quotes, prices, end card | built |
| 12 | B-roll and stickers | One still-picture split; user PNG only | Video B-roll layouts, drawn animated stickers | built |
| 13 | Themes and brand kit | Colours set per effect, one Latin font | Themes, `brand.json`, font choice | built |
| 14 | Director | Fixed rhythm presets, no storyboard file | `zfx edit`: understand, choose, storyboard, stop for approval | built |
| 15 | Self-check | Only for the old third-party cards | `zfx check` for finished videos | built |
| 16 | Install and docs | Manual folder copy; docs describe 42 effects | `install.sh`, SKILL.md, README, catalogue, licences | built |
| 17 | Tests for new parts | Designed effects not covered | Write tests (run later, on the owner's word) | written; one big test not run |
| 18 | Every effect on moving video | Only still pictures on one clip | `tests/render_all.py`, `tests/render_captions.py`; fix what looks wrong | done for one speaker |

## What has been checked (1 January 2027, MacBook M2 8 GB)
- All 23 automatic tests pass.
- **All 132 effects and 10 caption styles rendered as moving video in 9:16, 16:9 and 1:1**, on two 4 s shots of one person. Each was looked at as
  picture strips from the video, not played with sound. Transitions ran on a real cut.
- Fixed from that: cards and titles over the face in close shots (they now go beside it), arrows and labels changing side, words hidden behind the head,
  the stacked captions over the mouth, a price spilling out of its badge, weak name tag contrast, sticker size in small frames.
- One 30 s clip, 4K upright, Urdu mixed with English: `zfx edit` to the storyboard took 74 s in the first run (1.6 GB peak), about 47 s later.
- One 8 s final-quality render, 1080x1920, two shots, captions and five effects: 10.4 s, 0.8 GB peak; `zfx check` found nothing wrong.
- Found and fixed on real speech: lost speech after 11 s, mixed speech detected as English, speech cut out as silence, names leaking into the transcript.

## Second round (1 January 2027)
- **Voices:** four system voices reading a known English text (UK, US, Indian, South African accents): 98 to 100% of the words right, no word lost by cutting
  (`tests/voices.py`). Four real recordings: an interview, a stage host, a poem in Urdu, a stage talk.
- **Fixed: changing language.** An English question with an Urdu answer was all written down as English. Each stretch now gets its own language
  (words the model doubted: 39 of 73 before, 10 of 107 after).
- **Fixed: misheard titles.** Words the speech model doubted are no longer used for titles, stickers or cards, "offer of 50 crore" is no longer drawn
  as a discount of 50, and letters of other languages that it writes when it hears noise are dropped.
- **Fixed: stabiliser** failed with current vid.stab builds. Measured on added shake: 8.4 damaged, 0.15 to 0.29 repaired.
- **Fixed: picture noise** filter did almost nothing. Added grain 1.45, now 0.47 after repair, no measured loss of sharpness; HDR noise is cleaned before the colour change.
- **Fixed: voice clean-up** made hiss slightly worse. Speech now stands 13 dB further above the hiss (`tests/repair_measure.py`).
- **Fixed: quiet exports.** A finished mix more than 1.5 LU from -15 LUFS is corrected.
- **Fixed:** file names in a plan may be relative to the plan; `|` starts a new line in titles.
- **Install:** the one-line install ran from GitHub with nothing prepared (951 MB, READY) and the plugin installed from GitHub.
- **Other systems:** on every change GitHub installs from nothing and runs all tests on Linux (Python 3.9 and 3.12) and Mac (3.12).
  These draw every effect, caption style and shape, but need no real face or speech.
- 30 s final-quality demo, 1080x1920, nine shots: 136 s, 0.7 GB peak.
- Long render: 87 s of a stage talk at 1080x1920 in 260 s, 0.8 GB peak, -15.2 LUFS, nothing dropped (planning it took another 237 s and 1.9 GB).

## Version 0.7 (2 January 2027)
- **New:** `montage` (cuts on the beat), `shorts` (passages of a long talk), `beats`, `cover`, `stock`, `profile`, `learn`, `history`, `tools`, four more styles, guides in `docs/guide`.
- **Beat finder:** generated rhythms at 100, 120, 128 and 140 a minute: tempo within 2, beats within about 10 ms. At 72, 90 and 174 it counted double or half time.
  In a finished 14 s montage of nine real clips and photos every cut was within 10 ms of a beat found in the finished sound.
- **Shorts:** one real 7 minute stage talk, Urdu mixed with English: five passages, one taken to a storyboard. None was rendered to a final video.
- **Fixed: Urdu written down as English.** In hall recordings the speech model took Urdu for English and translated it, so captions showed words nobody said, or left it out. Each nine seconds are now
  judged by the model's own certainty and heard again as Urdu when it doubts. Three English accents still come out 98 to 100% right. Mixed talks take longer: 100 s took about 3.5 minutes with other work running.

## Version 0.7.1 (2 January 2027): the install
- **Two clean home folders on a MacBook M2**, both installing at the same time. With Python 3.12 and ffmpeg present: READY in 189 s. With no usable Python, no ffmpeg and no uv:
  it brought all three, READY in 173 s. A second run took 2 to 3 s and changed nothing. Uninstalling removed the link and both environments and left the program.
- **New:** `--dry-run`, `--prefix`, `--uninstall`, `--yes`, `--link`, `--no-link`; every package, uv and the speech model checked against a SHA-256; a failed install is undone;
  a 2 second test video at the end. Nothing is linked into `~/.claude` without a yes.
- **First download of a speech model** (the smallest one): downloaded, checked, ten spoken words written correctly; the second run did not go online for it.
- **Fixed: usage reports.** onnxruntime, which finds the speech, reports usage to Microsoft by default; 0.7.0 did not switch that off although our pages said nothing is sent.
  Now it is off: in a clean home folder its device number and report file are no longer made.
- `tests/test_install.py` checks the promises that need no download. GitHub also installs on a bare Ubuntu without Python, ffmpeg or git.

## Known limits
- The crop follows the largest face, even one on a screen behind the speaker.
- Montage and shorts use rules: they do not understand pictures or meaning. Claude should look and read before you approve.
- In a tight close-up a word behind the person loses its middle letters. Use a full-body shot or a short title in front.
- Person cut-outs are soft around hair and fast hands.

- "Um" is cut only when the speech model writes it down; it left out 2 of 4.
- Roman Urdu spelling of less common words is rule-made and often odd. `words.json` keeps the Urdu word next to it for correcting.

## Not tested yet
0. **Stock search with a real key:** only the reading of the answers was tested. The four new styles were not rendered as full videos. Montage with songs without a clear beat.
1. **By ear:** nobody has listened to the sounds, the ducking and the cut joints yet; they were only measured.
2. **Download of the larger speech models** from nothing; only the smallest was tried.
3. **Real retakes** in real speech (only spoken by system voices so far); a poem's repeated line is offered as a retake, so always look before agreeing.
4. **Object tracking and reframe** on people who walk about.
5. **Most title, sticker, look and theme variations.** Only the default of each effect was looked at.
6. **Linux by eye:** it passes the tests, but nobody has edited a real video there. Linux may need `libgl1 libegl1 libgles2`.
7. **Linux inside Windows (WSL).** Windows itself and Intel Macs are not supported.
8. **Other agents** than Claude Code.
