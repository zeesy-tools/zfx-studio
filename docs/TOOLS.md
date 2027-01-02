# Free add-ons

<!-- Written by `zfx tools --markdown`. Change zfx/tools.py, not this page. -->

Everything here is free, and ZFX Studio works without it. Checked on 1 January 2027.

| Add-on | What it adds | Cost | Without it | Connect |
|---|---|---|---|---|
| [Pexels](https://www.pexels.com/api/) | Stock video clips for B-roll | Free key | Film your own, or use Pixabay | `zfx.sh key pexels` in your own terminal<br>`zfx stock` uses it. Pexels asks for a credit where possible; ZFX writes credits.txt. |
| [Pixabay](https://pixabay.com/api/docs/) | Stock video clips for B-roll | Free key | Film your own, or use Pexels | `zfx.sh key pixabay` in your own terminal<br>`zfx stock` uses it. Music from its website is separate: read the licence of each song. |
| [YouTube Audio Library](https://www.youtube.com/audiolibrary) | Free music and sound effects | Free with a Google account | Your own music | Nothing to install<br>Some songs need a credit line. Download by hand, then use `--music`. |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | Custom motion graphics written in HTML | Free, Apache 2.0 | ZFX's own 51 designed scenes | `npx -y hyperframes skills update`<br>Needs Node. |
| [Urdu, not Hindi](https://github.com/zeesy-tools/urdu-not-hindi) | Keeps Claude's own Urdu from turning into Hindi | Free, MIT | ZFX captions already do this | `npx -y skills add zeesy-tools/urdu-not-hindi -g -y -a claude-code`<br>Made by the same people as ZFX. Needs Node. |

Or tell Claude: `connect hyperframes for ZFX`. Never type a key or password into the chat.
All names belong to their owners. None of them sponsors or checks ZFX Studio.

