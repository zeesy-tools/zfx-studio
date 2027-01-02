# Workflow coverage

What exists in the code. "Built" does not mean judged good: see "Not tested yet" in [GAPS.md](../GAPS.md).

| Workflow | Status | What there is | Gap |
|---|---|---|---|
| Speech to text | Built | Local Whisper: English, Roman Urdu, Urdu; SRT in and out | Roman Urdu spelling needs a read-through; no speaker labels |
| Captions | Built | 10 styles, key words, face-aware and graphic-aware placement | |
| Urdu / Arabic | Built | HarfBuzz shaping, right-to-left lines, mixed with English | |
| Silence, fillers, retakes | Built | `zfx cut` | Retakes need near-identical wording |
| Repair | Built | Stabilise, denoise, voice clean-up, HDR to normal | No deblur; no echo removal |
| Reframe | Built | Crop that follows the face, blurred bars | Follows one face, the largest |
| Transitions | Built | 15 need two shots, 6 work as overlays, ffmpeg joins | |
| Camera | Built | 12 moves, including keyframes and parallax | Parallax uses a person cut-out, not real depth |
| Colour | Built | Auto correct, 23 looks, .cube in and out | No scopes; no shot matching |
| Titles, name tags, graphics | Built | Style families, charts, cards, 60 designed scenes | Charts show simple data only |
| B-roll | Built | 6 layouts, grid, matched by file name | Does not look inside pictures to find a match |
| Stickers | Built | 35 drawn, 7 motions; your own PNG | |
| Sound | Built | 21 effects, music ducking, loudness | No music included; `montage` cuts to the beat of your song |
| Background, subject | Built | Blur, dim, replace, spotlight, outline, face blur | Segmentation, not studio matting |
| Tracking | Built | Face, and a chosen object | Fast or hidden objects can be lost |
| Speed and freeze | Built | 0.25x to 4x | No frame interpolation |
| Director | Built | `zfx edit` to storyboard, approval before render | Rules only; Claude should improve the plan |
| Montage | Built | `zfx montage`: beat, strongest part of the song, sharp moments, photos | Judges sharpness and movement, not meaning; tempo may be counted double or half |
| Shorts from a long talk | Built | `zfx shorts`: lists passages, then a storyboard for each chosen one | Rules only; Claude should read the passages |
| Cover, stock clips, memory | Built | `zfx cover`, `stock`, `profile`, `learn`, `history` | Stock search needs the user's free key |
| Multi-cam, rotoscoping, green screen, 3D | No | | Use another editor |
| Publishing | No | | Out of scope |
