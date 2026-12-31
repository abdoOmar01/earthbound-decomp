# EarthBound, native

*EarthBound* (SNES, USA) as a native Windows program, built from your own ROM. The game's machine code is translated to
C automatically. Step by step that is replaced by C that people can read: the letters and windows are done.

**You need your own copy of the ROM.** There is no ROM in this repository, and the game cannot be built without it. The
finished exe and the folder `gen/` contain data from your ROM, so please don't share them.

Better than on the console:

- Full screen and a truly wide picture, up to about 2:1. The sides show what is there on the map, with the people in it.
- No slowdown when much happens at once, and no sprites that flicker or vanish.
- Quick saves, gamepads, and keys of your choice.
- An [Arabic version](docs/arabic.md), with everything from right to left, up to the signs on the houses.
- Real mistakes of the game are corrected, tricks that players like are not: [`docs/bugs.md`](docs/bugs.md).

> **State of the project:** the game runs, and every place and battle was visited by the tests, but nobody has played it
> from beginning to end yet, neither in English nor in Arabic.

## Building

You need [MSYS2](https://www.msys2.org/) with these packages, in its UCRT64 shell:

```sh
pacman -S mingw-w64-ucrt-x86_64-{gcc,cmake,ninja,pkgconf,sdl2-compat,python,python-yaml,python-numpy}
```

Put the ROM into this folder, under any name that ends in `.sfc` or `.smc`. Only this version works, because every
address in the code belongs to it:

| | |
|---|---|
| Version | *EarthBound (USA)* |
| Size | 3,145,728 bytes, without a copier header |
| SHA-1 | `d67a8ef36ef616bc39306aa1b486e1bd3047815a` |

```sh
cmake -B build/release -G Ninja
cmake --build build/release
```

The game is `build/release/earthbound.exe`, a single file that needs nothing else.

## Playing

| | Keyboard | Gamepad (Xbox names) |
|---|---|---|
| Move | Arrow keys | D-pad, left stick |
| A | S | B |
| B | X | A |
| X (map) | A | Y |
| Y | Z | X |
| L, R | Q, W | Shoulder buttons |
| Start | Enter | Start |
| Select | Right Shift, Backspace | Back |
| Full screen | F11, Alt+Enter | |
| Quick save, load | F5, F7 | |
| Quit | Esc | |

The first start writes `earthbound.ini` next to the exe, with all settings explained. The game's own saves are in `earthbound.srm`.

## Changing the texts

```sh
pacman -S mingw-w64-ucrt-x86_64-python-pillow
python tools/assets.py unpack
```

writes everything people say, all names and menus, and the letters into `assets/`. Change what you like and build again. A text
may become as long as you want; a name has only as much room as the file says. [`tools/editable/script.py`](tools/editable/script.py)
explains the commands in braces.

## How it works

1. `tools/disasm.py` finds the code in the ROM. `config/earthbound.yaml` tells it what it cannot find out by itself, and
   `tests/coverage.txt` lists what only turned up while the game was running.
2. `tools/recomp.py` translates that code into C (`gen/`, never committed). It takes exactly as long as on the console,
   so it can be compared with an interpreter, frame by frame.
3. `src/` has readable C in place of some of those functions. `--verify` runs both and compares what they do, call by call.
4. `runtime/` is the machine around it: picture, sound, input, saving, and an interpreter for code that was not found.

[`docs/notes.md`](docs/notes.md) has what was found out about the game, and [`docs/checks.md`](docs/checks.md) how it is tested.

There are similar projects for [Kirby Super Star](https://github.com/abdoOmar01/super-star-decomp),
[MOTHER](https://github.com/abdoOmar01/maternal-decomp), [MetaFight](https://github.com/abdoOmar01/meta-fight-decomp),
[Kirby's Adventure](https://github.com/abdoOmar01/star-rod-decomp) and [Mega Man](https://github.com/abdoOmar01/mega-man-decomp).

## Legal

This is a fan project for study and for playing a game you own. It is not connected with Nintendo, Ape, HAL Laboratory or
Shigesato Itoi. *EarthBound* and everything in it belong to them. The sound processor and DSP in `runtime/apu` come from
LakeSnes (MIT, see [`LICENSE.txt`](runtime/apu/LICENSE.txt) there).
