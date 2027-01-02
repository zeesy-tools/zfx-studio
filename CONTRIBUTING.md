# Contributing

Bug reports, wrong captions and ideas are welcome: [open an issue](https://github.com/zeesy-tools/zfx-studio/issues/new/choose).

## Change the code
1. Fork, then `bash install.sh --no-link`.
2. Make one change per pull request.
3. Run `.venv/bin/python -m unittest tests.test_install tests.test_engine tests.test_parts` (about 5 minutes).
4. Look at the result by eye: `tests/render_all.py` draws every effect, `tests/render_captions.py` every caption style.

## A new effect
Register it with `@effect(...)` in the module that fits and draw with the helpers in `zfx/kit.py`. Take colours from `c.theme` and scale sizes with `unit(c)`.
Anything measured must come out the same in every 4 second chunk. A variation is a parameter, not a new effect.

## Roman Urdu spelling
Common words live in `WORDS` in `zfx/roman.py`, as `Urdu Roman` pairs. Corrections from native speakers help most.

## Rules
- Your own code and designs only. Nothing copied from projects with a non-commercial or unclear licence.
- No footage, music, fonts or logos you have no right to share.
- A claim in the README or GAPS.md needs a test that shows it.
- Contributions are published under the MIT licence.
