# Install guide

    git clone https://github.com/zeesy-tools/zfx-studio && bash zfx-studio/install.sh

No git? Download the [zip](https://github.com/zeesy-tools/zfx-studio/archive/refs/heads/main.zip), open it and run `bash install.sh` in that folder.

## Which computers
| | |
|---|---|
| Mac with an Apple chip | yes |
| Linux, 64-bit Intel or AMD | yes; may need `sudo apt-get install libgl1 libegl1 libgles2 libglib2.0-0` |
| Intel Mac, Linux on ARM | no: packages it needs do not exist for them |
| Windows | no. Linux inside WSL may work, nobody has tested it |

2.5 GB free space while installing, about 950 MB afterwards, 480 MB more for the speech model.

## What it writes
| Where | What |
|---|---|
| the `zfx-studio` folder | the program, `.venv` with the packages, and `.venv-python` if it had to bring its own Python |
| `~/.claude/skills/zfx-studio` | one link, only if you say yes |
| `~/.cache/huggingface` | the speech model, at the first speech |
| pip's or uv's own cache folder | copies of the downloads, as with any Python program; delete it whenever you like |
| `~/.zfx` | your settings, when you save some |

It never uses administrator rights, changes your shell settings or touches other Python installations.
If the install fails, what it made is removed again. Running it again is safe and takes seconds.

## What it downloads
| What | From | Checked by |
|---|---|---|
| Python packages, about 950 MB unpacked | PyPI | exact version and SHA-256 in [requirements.lock](../requirements.lock); ready-made packages only, so no package code runs while installing |
| ffmpeg, only if you have none | PyPI, package `imageio-ffmpeg` | SHA-256 in [requirements-ffmpeg.lock](../requirements-ffmpeg.lock) |
| uv, only if you have no Python 3.9 to 3.12 | github.com/astral-sh/uv | SHA-256 in [scripts/setup.sh](../scripts/setup.sh), before it runs |
| Python 3.12, only in that case | github.com/astral-sh/python-build-standalone | SHA-256 built into uv |
| Speech model, at the first speech | huggingface.co | fixed version; SHA-256 of the model file in [zfx/transcribe.py](../zfx/transcribe.py) |

## Options
| | |
|---|---|
| `--dry-run` | shows the plan, changes nothing |
| `--prefix DIR` | puts the program in another folder |
| `--link`, `--no-link` | add it to Claude Code without asking, or not at all |
| `--yes` | yes to every question. Without it and without a terminal, it installs but adds no link |
| `--uninstall` | removes the link and the packages; asks first |

## Usage reports
ZFX Studio sends none. One package it uses, onnxruntime, reports usage to Microsoft by default since its newer versions; ZFX switches that off (since 0.7.1).
Versions 0.7.0 and older did not. What they left behind can be deleted: on a Mac `~/Library/Application Support/Microsoft/DeveloperTools/.onnxruntime`.

## Other agents
ZFX Studio is a normal command line program with an instruction file, [SKILL.md](../SKILL.md). For an agent that reads skill folders:

    git clone https://github.com/zeesy-tools/zfx-studio && bash zfx-studio/install.sh --yes --no-link

Then put or link the `zfx-studio` folder where that agent looks for skills, or tell it to read `SKILL.md`.
Only Claude Code has been tested. An agent whose own safety rules forbid running downloaded code will refuse, and that is its decision: run the line yourself in a terminal.

## Read before you run
The installer is two short files: [install.sh](../install.sh) and [scripts/setup.sh](../scripts/setup.sh).
The program starts other programs (ffmpeg), and goes online only for the speech model, for stock clips if you ask, and for add-ons you choose.

## When it stops
| It says | Do this |
|---|---|
| `STOP: ... already exists` | something else has that name: `--prefix` for the folder, `--no-link` for the link |
| `FAILED: the Python packages were not installed` | check the connection, run it again |
| `FAIL cv2` or `mediapipe` on Linux | the apt-get line above |
| `git pull` says local changes would be overwritten (installed before 0.7.1) | `git -C zfx-studio config core.fileMode false`, then pull again |
| `does not have the expected SHA-256` | the download was changed or cut off; try another connection, and [tell us](https://github.com/zeesy-tools/zfx-studio/issues) if it stays |

`zfx-studio/zfx.sh doctor` checks every part, `zfx-studio/zfx.sh selftest` renders a 2 second video.
