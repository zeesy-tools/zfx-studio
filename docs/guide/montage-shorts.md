# Montage and shorts

## Montage: clips and photos on a song
`ZFX montage FOLDER --music song.mp3 [--length 30] [--pace calm|normal|fast] [--title "TWO|WORDS"] [--start SECOND] [--keep-sound]`

For travel, shows, events, products and behind the scenes. If someone explains something, use `zfx edit`.
It finds the beat, picks the strongest part of the song, chooses sharp and steady moments, and cuts on the beat. It knows nothing about meaning, so you do this:
1. Open `storyboard/storyboard.png`. Take out shots that are ugly, private, alike or with closed eyes. In `plan.json`, give that clip another `file` or `start`, and move `end` by the same amount:
   **the length of a shot must stay the same**, or every later cut leaves the beat.
2. Order the shots as a small story: place, people, detail, best moment, quiet end. Put the strongest picture first. Shots of equal length can simply change places.
3. Text: a title and at most two more short lines. Let the pictures speak.
4. `ZFX beats song.mp3` prints beats and bar starts. Put titles and other effects on a bar start (beat time minus the song's start in the plan).
5. The song starts inside a long intro or in the middle of a word? Use `--start`. You cannot hear it: ask the user to listen.
6. `notes` says when there was too little footage. Tell the user; never repeat a moment to fill time.

## Shorts: one long talk to several videos
1. `ZFX shorts talk.mp4 -n 5 [--min 20 --max 60]`. Listening to a long video is slow, but happens once. Result: `shorts.md` with the text of each passage.
2. **Read the passages yourself, and the rest of `words.json`.** The command counts questions, numbers, loudness and pauses; it does not understand the point. For each passage ask: does a stranger understand
   it without the talk? Is the first line worth stopping for? Does the thought end? Move the edges, or choose a better passage by time.
3. Show the user a table: number, time, first line, why someone would share it. **Wait for their choice.**
4. `ZFX shorts talk.mp4 --make 1,3` or `--make 2:10-2:55,7:01-7:48`. Each one gets its own folder, plan and storyboard, and goes on like any edit (`story.md`, `craft.md`).
5. Keep one look for a series (`--theme`, `--style`). Different hooks, one closing line that leads to the next part.

Never cut a sentence so that it says something else than the speaker meant. Old talks: check that numbers and claims are still true.
