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

## Known limits
- In a tight close-up a word behind the person loses its middle letters. Use a full-body shot or a short title in front.
- Person cut-outs are soft around hair and fast hands.

## Not tested yet
1. **More voices and clips.** One speaker, one room. The transcript still needed hand corrections.
2. **Motion and sound by eye and ear.** Timing, the 21 sounds and the ducking level have not been judged by a person watching.
3. **Model download** on first use, and speech in pure English or Urdu script.
4. **Cutting by ear:** clipped words at the joints; retakes found wrongly.
5. **Repair:** stabilise, denoise, voice clean-up and HDR results have not been judged.
6. **Object tracking and reframe** on people who walk about.
7. **Most title, sticker, look and theme variations.** Only the default of each effect was looked at.
8. **Long final renders** (over a minute) on 8 GB.
9. **Another computer.** A fresh copy installed and rendered on the same Mac (114 s), but not on a different one. Also open: Python 3.9 to 3.11; the built-in ffmpeg fallback; Intel Mac, Linux, Windows.
