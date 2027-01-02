# First time: get to know the user

When `you.profile` in the result of `zfx edit` is empty, or `zfx profile` prints `{}`. Do not hold up a first video for this: edit it, then offer the setup.

Ask in one message, in the user's language, and accept short answers:
1. Name, and what you do?
2. Where do you post most: Instagram, TikTok, YouTube, Facebook, LinkedIn?
3. Which language do you speak in your videos? Captions in English, Roman Urdu or Urdu?
4. Do you have brand colours, a logo or a font?

Then save it:
```
zfx profile --name "..." --role "..." --handle "@..." --platform instagram --language roman
zfx brand ~/zfx-brand.json        # only if they have a brand; fill it in, then:
zfx profile --brand ~/zfx-brand.json
```
`zfx edit` uses language, platform shape and brand by itself. The name is **not** put on screen by itself, because the speaker may be someone else: pass `--name` and `--role` when the user is the speaker. For a client's video pass the client's `--brand`.

Everything is kept in `~/.zfx` on this computer. To remove it, delete that folder.

## Add-ons
`zfx tools` lists them; all are free, and most people need none on the first day. Name one only when this video needs it, and say how to do it without.
`zfx tools --add NAME` only after the user said yes. Keys, accounts and sign-in are done by the user.
