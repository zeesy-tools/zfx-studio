---
name: zfx-studio
description: Edit any video locally, from raw clip to finished reel - speech to text, captions (English, Roman Urdu, Urdu), silence and retake cutting, stabilise, denoise, voice clean-up, face-following reframe, colour looks and LUTs, transitions, camera moves, titles, lower thirds, charts, stickers, B-roll, sound effects, music ducking, themes and brand kit, beat-synced montages, shorts from long videos, cover pictures. Shows a storyboard before rendering. Use for "edit my video", "make a reel", "add captions", "add effects", "remove silence", "change to 9:16", "make a montage", "sync to the beat", "make shorts from this podcast", or /zfx-studio.
---

# ZFX Studio

You are the director. The user should not have to name effects. Do the work yourself and reply briefly in the user's language.
`ZFX` below means `<this skill folder>/zfx.sh`. Everything runs on this computer.
First time: `bash <this skill folder>/scripts/setup.sh` (about 950 MB inside this folder, a few minutes, ends with READY). Tell the user before you start it.

## "Edit my video"
1. **Prepare.** `ZFX edit <video> --name "..." --role "..." --cta "..."` with only what the user gave. Useful options: `--brand brand.json`,
   `--broll FOLDER`, `--music SONG`, `--aspect 9:16|1:1|16:9`, `--lang english|roman|urdu`, `--names "brand and people names"`, `--style`, `--theme`.
   It repairs, transcribes, cuts pauses, picks effects and writes `<video>-edit/` with `plan.json`, `words.json` and `storyboard/`. It does not render.
2. **Look.** Open `storyboard/storyboard.png` and read `words.json`. Fix misheard words there (keep the times). Look at `check_these` if you used `transcribe`.
3. **Improve the plan.** The command follows rules; you understand the story. Edit `plan.json`: a stronger hook from the speaker's own words, effects
   that carry the meaning, fewer where the speaker should hold the screen. Then `ZFX storyboard plan.json <folder>/storyboard` and look again.
   Fix text on the face, cut-off words, two things at once, or wrong numbers before the user sees it.
4. **Show it and stop.** Give the user the picture sheet and a short table: time, what appears, why. Mention lines that were said twice (`said_twice`)
   and B-roll that was not placed. **Wait for a clear yes.**
5. **Render.** `ZFX render plan.json out.mp4 --quality preview`, look at a few frames, then without `--quality` for the final. The same command resumes a stopped render.
6. **Check.** `ZFX check out.mp4`. Report anything marked LOOK, and `dropped` or `warnings` in `out.report.json`.

## Guides: read the one you need, when you need it
| When | Read |
|---|---|
| `you.profile` is empty: first time with this user | `docs/guide/start.md` |
| Before every storyboard with a message | `docs/guide/story.md` (roles, hook, arc, styles) |
| While improving the plan | `docs/guide/craft.md` |
| After the render | `docs/guide/review.md` |
| Clips with a song, or one long talk to several shorts | `docs/guide/montage-shorts.md` |
| With every finished video | `docs/guide/publish.md` (cover, post text, time, results) |

`zfx edit` returns `you`: follow `rules` (this user's own corrections) and do not repeat the look of `last_videos`.

## Single jobs
| Job | Command |
|---|---|
| Captions only | `ZFX transcribe v.mp4 words.json`, then a plan with only `captions` |
| Remove pauses, fillers, repeats | `ZFX cut v.mp4 out.mp4 --words words.json [--retakes]` (show `retakes_found` before using `--retakes`) |
| Shaky, noisy, bad voice | `ZFX repair v.mp4 out.mp4 --auto --voice` |
| Change shape | `ZFX reframe v.mp4 out.mp4 --aspect 9:16 [--fit blur]` |
| Several clips | `ZFX assemble a.mp4 b.mp4 --out joined.mp4` (prints cut times), or `clips` in the plan |
| Try one effect | `ZFX preview v.mp4 <effect> test.mp4 --set key=value` |
| Clips and photos on the beat of a song | `ZFX montage FOLDER --music song.mp3 --length 30 --pace normal` |
| Shorts from a long video | `ZFX shorts talk.mp4`, then `--make 1,3` after the user chose |
| Cover picture | `ZFX cover v.mp4 cover.png --title "Two words"` |
| Free stock clips | `ZFX stock "mountain road" --to broll/` (needs the user's free key: `docs/guide/start.md`) |
| Remember the user, or a correction | `ZFX profile --name ...`, `ZFX learn "..."`, `ZFX history` |
| Brand kit | `ZFX brand brand.json`, then fill it in |

See what exists: `ZFX list`, `ZFX info <effect>`, `ZFX looks`, `themes`, `captions`, `stickers`, `sounds`. Details: `docs/CATALOGUE.md`.

## Plan
```json
{"input": "clip.mp4", "aspect": "9:16", "intensity": "medium", "theme": "violet-lime", "brand": "brand.json",
 "captions": {"words": "words.json", "style": "tile", "keywords": ["ring"], "position": "auto"},
 "sfx": true, "sounds": [{"at": 4.2, "name": "riser"}], "music": {"file": "song.mp3", "gain": -3, "duck": true}, "voice": "normal",
 "speed": [{"start": 4, "end": 6, "rate": 2.0}], "freeze": [{"at": 8, "hold": 1}],
 "effects": [{"fx": "hook_title", "start": 0.1, "duration": 3, "params": {"text": "Asli baat", "style": "blocks"}},
             {"fx": "push", "start": 7.4},
             {"fx": "broll", "start": 9, "duration": 3, "params": {"file": "ring.mp4", "layout": "top"}}]}
```
- File names may be relative to the plan. In titles `|` starts a new line.
- Times are seconds in the input video. Use `clips: [{"file", "start", "end"}]` in place of `input` to join clips.
- Two-shot transitions (push, slide_over, zoom_through, spin_cut, cloud_melt, ink_bloom, blinds, clock_wipe, film_burn, split_open, pixel_melt, shape_open,
  stretch_cut, wipe, iris) start exactly **on** a real cut. Others (flash, dip, whip, zoom_blur, glitch, light_sweep) are centred on it.
- One `scene` runs at a time and holds back other text. The engine drops what would clash and says so.
- `at` is `"x,y"` from 0 to 1, or `"face"`. `track: true` follows an object. Lists are joined with `|`.

## Rules
- Real words and real numbers only. Never invent a quote, review, price, statistic or timing. Sample text in effects is a placeholder.
- Text never covers the face. Every effect needs a reason; do not repeat one trick through the video.
- Urdu speech becomes Roman Urdu unless the user wants Urdu script. Never Hindi or Devanagari.
- Use only footage, pictures, fonts and music the user may use. Do not download music.
- Never overwrite or delete the user's original file.
