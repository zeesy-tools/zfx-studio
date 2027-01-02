# ZFX Studio: every feature

The full list for version 0.7. ZFX Studio is a free, open-source (MIT) video editor that Claude Code runs on your own computer.
Everything here is in the code today. What was tested, and what was not, is in [GAPS.md](../GAPS.md).

**In numbers:** 132 effects · 60 designed scenes · 21 transitions · 23 colour looks · 10 caption styles · 12 themes · 35 animated stickers · 21 sound effects · 10 editing styles · 3 caption languages · 3 video shapes

**On this page:** [Start to finish](#start-to-finish) · [Speech and captions](#speech-to-text-and-captions) · [Cutting](#cutting) · [Repair](#repair) · [Shape](#shape) · [Colour](#colour) · [Sound](#sound) · [B-roll and stickers](#b-roll-and-stickers) · [Brand and memory](#brand-and-memory) · [All 132 effects](#all-132-effects) · [What it does not do](#what-it-does-not-do)

You can ask Claude for any of these in plain words. The commands are for working without Claude.

## Start to finish

| Feature | What you get | Ask Claude | Command |
|---|---|---|---|
| Edit one video | Repair, captions, cuts, effects and a storyboard; it renders after you say yes | "edit my video clip.mp4" | `zfx.sh edit clip.mp4` |
| Beat-synced montage | Clips and photos cut on the beat of your song. It picks the strongest part of the song and sharp, steady moments | "make a montage of this folder with song.mp3" | `zfx.sh montage folder/ --music song.mp3` |
| Shorts from a long video | Up to the number you ask for of passages that stand on their own, 20 to 60 seconds each by default, then a storyboard for each one you choose | "make shorts from podcast.mp4" | `zfx.sh shorts podcast.mp4` |
| Storyboard | A picture sheet and a table of what happens when, before any rendering | included | `zfx.sh storyboard plan.json folder/` |
| Render | Quick preview or final quality. A stopped render goes on where it was | "render it" | `zfx.sh render plan.json out.mp4` |
| Check | Looks over the finished file and names anything to look at again | included | `zfx.sh check out.mp4` |
| Cover picture | The sharpest frame with a face, with your title on it | "make a cover" | `zfx.sh cover clip.mp4 cover.png --title "Two words"` |
| Story and posting guides | Hook, arc, script, review, post text and posting time; Claude reads them while it works | included | [guides](guide) |

Editing styles: premium, energetic, product, travel, explainer, story, launch, editorial, documentary, app ad.

## Speech to text and captions

- Local speech to text with Whisper, timed word by word. No upload to a transcription service and no API key.
- Captions in **English, Roman Urdu** (Urdu in Latin letters) and **Urdu script**, also when one video mixes them.
- Urdu letters are joined and ordered correctly, right to left, next to English words.
- Bring your own `.srt` or `.vtt`, or take the `.srt` that is made.
- Names and brand words can be given in advance to help the spelling.
- Words the model doubted are marked for you to check.
- Placement keeps captions away from the face, the graphics and the buttons of social apps.

| Caption style | How it looks |
|---|---|
| karaoke | Three words at a time, the spoken word lights up |
| boxed | Dark rounded box, the spoken word on a colour block |
| pop | Words pop in one by one |
| clean | Small, quiet line for interviews |
| tile | The spoken word jumps onto a solid colour tile |
| underline | A marker line draws itself under the spoken word |
| stack | Words stack in lines that fill the width |
| duo | The key word large and coloured, the rest small around it |
| typewriter | Words appear behind a cursor |
| glow | The spoken word gets a soft coloured glow |

## Cutting

- Silence and long pauses, with an adjustable length.
- "Um" and "uh", when the speech model writes them down.
- Lines that were said twice. They are shown first and removed only when you agree.
- Speed from 0.25x to 4x, and freeze frames.
- Several clips on one timeline.

## Repair

- Stabilise shaky footage.
- Remove picture noise.
- Clean the voice: less hiss, even loudness.
- Turn HDR phone video into normal video.
- White balance and exposure.

`zfx.sh repair clip.mp4 out.mp4 --auto --voice` measures the clip and chooses.

## Shape

- 9:16 for Reels, TikTok and Shorts, 1:1 square, 16:9 for YouTube.
- The crop follows the face, or blurred bars keep the full picture.

## Colour

- Basic looks: warm, cool, cinema, vivid, soft, black and white.
- 3D looks: teal orange, golden hour, moody, film fade, pastel, noir, silver, bleach, vintage, rose, jewel, emerald, alpine, desert, night, clean pop, cream.
- Use your own `.cube` LUT, or export these looks as `.cube` files for another editor.

## Sound

- 21 sound effects made by this project's own code: whoosh, soft whoosh, whip, riser, boom, impact, pop, low pop, click, ding, success, error, sparkle, coin, typing, shutter, glitch, marker, page, heartbeat, tape stop.
- Your music, lowered by itself while someone speaks.
- Finished videos are brought to the usual loudness of social media (-15 LUFS).
- Tempo, beats and the strongest part of a song: `zfx.sh beats song.mp3`.
- No music is included.

## B-roll and stickers

- Your clips or pictures in 6 layouts: full, top, bottom, picture in picture, card, circle. They are placed by matching file names to spoken words.
- Free stock clips from Pexels and Pixabay with your own free key.
- 35 drawn stickers in 7 motions: heart, star, fire, check, cross, question, exclaim, arrow, sparkle, diamond, ring, crown, bell, pin, cart, bag, phone, camera, mic, play, bulb, clock, money, trophy, rocket, sun, mountain, plane, cup, smile, laugh, wow, sad, love, hundred.
- Your own PNG as a sticker.

## Brand and memory

- `brand.json`: your colours, font, logo, name and button text.
- 12 themes: violet lime, ivory ink, rose gold, coral night, mint studio, terracotta, glacier, mono red, classroom, newsroom, festive, typewriter.
- Your language, platform, brand and corrections are remembered on your computer, in `~/.zfx`. Delete the folder and they are gone.
- New videos avoid the colour themes of your last ones.

## All 132 effects

Each one works in 9:16, 1:1 and 16:9. Settings for every effect are in the [catalogue](CATALOGUE.md); `zfx.sh preview clip.mp4 EFFECT test.mp4` tries one on your clip.

### Colour and finish (5)

| Effect | What it does |
|---|---|
| `auto_correct` | Gentle white balance and exposure fix |
| `look` | Colour grade with protected skin tones; 6 basic and 17 three-dimensional looks (zfx looks) |
| `lut` | Applies your own .cube LUT file |
| `vignette` | Darkens the edges to pull the eye to the middle |
| `film_grain` | Fine moving grain (seeded) |

### Background (3)

| Effect | What it does |
|---|---|
| `bg_blur` | Blurs everything behind the person |
| `bg_dim` | Darkens and desaturates the background, person stays in colour |
| `bg_replace` | Puts the person on a gradient or your own picture |

### Person and object (4)

| Effect | What it does |
|---|---|
| `spotlight` | Soft light on the subject, rest of the frame falls dark |
| `outline` | Coloured sticker outline around the person |
| `face_blur` | Blurs the tracked face |
| `pixelate` | Mosaic over a fixed or tracked area |

### Camera moves (12)

| Effect | What it does |
|---|---|
| `punch_in` | Quick zoom toward the face and back |
| `slow_push` | Slow steady zoom in |
| `drift` | Ken Burns pan with slight zoom |
| `shake` | Short handheld impact shake (seeded) |
| `beat_zoom` | Tiny zoom that follows the loudness of your audio |
| `keyframes` | Your own camera path: zoom and position at chosen times |
| `snap_zoom` | Zooms in sharp steps, one per beat |
| `handheld` | Gentle breathing movement, as if filmed by hand |
| `roll` | Camera tilts to an angle and comes back |
| `parallax` | You move toward the viewer faster than the background: a 3D feel |
| `hold_zoom` | Stays a little closer for one stretch, with no movement |
| `pull_out` | Starts close and pulls back to the full picture |

### Transitions (21)

| Effect | What it does |
|---|---|
| `flash` | White flash |
| `dip` | Dip to black and back |
| `whip` | Fast horizontal whip blur |
| `zoom_blur` | Radial zoom smear |
| `glitch` | RGB split with shifted slices (seeded) |
| `wipe` | Previous frame wipes away to the next shot |
| `iris` | Next shot opens from a circle over the previous frame |
| `light_sweep` | Warm light band crosses the frame |
| `push` | New shot pushes the old one off screen, with motion blur |
| `slide_over` | New shot slides over the old one like a card, with a shadow |
| `zoom_through` | Camera flies into the old shot and lands in the new one |
| `spin_cut` | Both shots spin through the cut |
| `cloud_melt` | Old shot dissolves away in soft cloud shapes |
| `ink_bloom` | New shot blooms from the middle with a ragged ink edge |
| `blinds` | New shot opens in slats |
| `clock_wipe` | New shot sweeps round like a clock hand |
| `film_burn` | Old shot burns out in warm light, the new one cools down from it |
| `split_open` | Old shot splits in half and slides apart |
| `pixel_melt` | Shots swap through growing and shrinking blocks |
| `shape_open` | New shot opens inside a growing diamond, heart or star |
| `stretch_cut` | Old shot stretches like rubber and snaps into the new one |

### B-roll (2)

| Effect | What it does |
|---|---|
| `broll` | Your clip or picture: full, top, bottom, pip, card or circle; the voice keeps going |
| `broll_grid` | Two to four clips or pictures share the screen |

### Designed scenes (60)

| Effect | What it does |
|---|---|
| `word_strike` | A huge word behind you, then a red line crosses it out |
| `marker_write` | Your word is written behind you and underlined with a marker |
| `fire_word` | A big word slams in behind you with a flickering flame |
| `knockout_word` | A colour block behind you with your word cut out of it |
| `led_board` | The room dims and a dot-matrix sign lights up behind you |
| `news_print` | A wall of newsprint behind you with your word boxed in red |
| `headline_box` | Two-line headline, the second line on a white box |
| `split_headline` | A headline panel takes the top, you move to the lower part |
| `headline_wall` | Headline cards stack up behind you, then your total pops in front |
| `poster_collage` | Black and white poster: giant red word behind you, three lines slam in |
| `magazine_cover` | You become a magazine cover with the title behind your head |
| `tape_label` | A strip of tape with your line lands on your chest |
| `todo_card` | A to-do card beside your head that ticks itself off |
| `task_steps` | A task list where each step spins, then turns green |
| `toggle_card` | A settings card behind your head flips its switches on |
| `message_stack` | Chat notifications pop in and stack up |
| `comment_bar` | A comment box types your word and posts it |
| `follow_tap` | A follow button pops up, gets tapped and turns to Following |
| `glass_graph` | A frosted card where a line climbs and the number counts up |
| `corner_zoom` | Camera leans into a top corner and a glass graph appears there |
| `glass_widgets` | Small frosted widgets float around your head |
| `tier_list` | A tier list drops in and your item flies to the top tier |
| `receipt` | A receipt prints out above your head |
| `flip_countdown` | A flip clock counts down |
| `stamp` | A big stamp slams onto the screen |
| `confetti_slam` | A word slams in and confetti bursts, some behind you |
| `key_rain` | Keyboard keys rain down behind you |
| `orbit_cards` | Your pictures circle your head, behind at the back and in front below |
| `carousel_ring` | Your pictures spin around you in a 3D ring and slow to a stop |
| `phone_fan` | Your pictures fan out like phones under a headline |
| `card_fan` | Covers are dealt into a fan behind your head, one by one |
| `card_storm` | Pictures pile up behind your head, one after another |
| `number_arc` | Numbered tiles fan out in an arc above your head |
| `profile_grid` | Your profile grid fills the wall behind you while a counter ticks |
| `grid_place` | You shrink into the middle of a 3x3 grid of your pictures |
| `broll_split` | A picture on top with a tag, you below |
| `logo_orbit` | Your logos pop onto white tiles and circle your head |
| `phone_frame` | Your video shrinks into a reel card with icons |
| `before_after` | A slider sweeps across showing your footage before and after grading |
| `editor_timeline` | A cinematic red grade with an editing timeline and moving playhead |
| `focus_lock` | Corner brackets snap onto your face and the camera follows |
| `point_out` | A pause badge and a hand drawn arrow point to you |
| `doodle` | Marker doodles draw themselves around you |
| `select_resize` | An editor selection box grabs your number and drags it bigger |
| `wave_trim` | Your voice waveform: silent ends collapse until only words remain |
| `progress_glitch` | A progress bar runs while the picture breaks apart |
| `tunnel` | The frame repeats into itself and spins |
| `dot_reveal` | Your shot builds out of glowing dots, then snaps sharp |
| `studio_backdrop` | A soft colour studio behind you, giant word and a profile card |
| `pill_clicks` | A cursor clicks your points one by one as pills light up |
| `ramp_panel` | The camera surges in with blur while a speed curve draws above you |
| `bar_chart` | Bars grow to your real numbers, the biggest one in colour |
| `donut` | A ring fills to your percentage |
| `versus` | Two sides compared, line by line |
| `process_line` | A line runs through your steps and lights each one |
| `quote_card` | Frosted card with a big quote mark, lines fade in |
| `review_card` | Stars fill up over a customer's words |
| `poll_card` | A question with answers people can pick in the comments |
| `chapter_card` | Short full-screen card with a chapter number and title |
| `end_card` | Closing card: logo, name, handle and one button, from the brand kit |

### Overlays (8)

| Effect | What it does |
|---|---|
| `progress_bar` | Thin bar that fills over the whole video |
| `letterbox` | Cinema bars slide in |
| `watermark` | Your logo or handle in a corner |
| `lower_third` | Name and role strip that slides in |
| `particles` | Floating dust, snow or confetti (seeded) |
| `sticker_rain` | The same sticker falls or rises all over the frame (seeded) |
| `name_tag` | Name and role in five styles: bar, line, tab, card, split |
| `place_tag` | A pin drops and the place name slides out of it |

### Callouts, stickers and prices (8)

| Effect | What it does |
|---|---|
| `circle` | Hand-drawn circle around a spot |
| `arrow` | Animated arrow pointing at a spot |
| `label` | Text label with a leader line, can follow an object |
| `loupe` | Magnifier circle showing a detail larger |
| `sticker` | Your PNG follows the face |
| `sticker_pop` | Drawn animated sticker: heart, fire, diamond, ring, tick, laugh and more (zfx stickers) |
| `emphasis_lines` | Comic lines burst around a point |
| `price_burst` | Starburst with your price, the old price struck through |

### Sound you can see (2)

| Effect | What it does |
|---|---|
| `waveform` | Bars that dance with your audio |
| `pulse_ring` | Ring around the face that pulses with your voice |

### Titles and text (7)

| Effect | What it does |
|---|---|
| `title` | Big hook title that pops in, clear of the face |
| `typewriter` | Text types itself out |
| `keyword_behind` | One giant word sitting behind the person |
| `checklist` | Points appear one by one with ticks |
| `counter` | Number counts up |
| `cta` | Call-to-action pill that bounces in |
| `hook_title` | Opening title in six styles: rise, outline, blocks, one_word, highlighter, poster |

## What it does not do

- It does not generate video, clone voices or remove objects.
- It does not post to social media.
- No multi-camera editing, green screen, 3D or manual rotoscoping.
- No speaker labels in the transcript.
- It is not tested on Windows or Intel Macs.

Questions: [FAQ](FAQ.md). Install: [README](../README.md#install).
