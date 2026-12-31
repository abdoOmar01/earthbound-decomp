# Checks

The tools use the console version of the program, in `build/cmake`. Some of them also need the package
`mingw-w64-ucrt-x86_64-python-pillow`.

```sh
cmake -B build/cmake -G Ninja -DWIN32_GUI=OFF
cmake --build build/cmake
python tools/cputest.py         # processor cores and recompiled instructions against SingleStepTests
python tools/regress.py         # recompiled against interpreted, every frame of tests/cases.yaml
python tools/regress.py --coverage      # the same, and adds what ran to tests/coverage.txt
python tools/explore.py         # recompiled against interpreted in a sixth of all places and battles, a minute
python tools/explore.py --all   # in all of them, five minutes
python tools/widecheck.py       # is the wide picture right, is anybody missing? A quarter of all places; --all: all
python tools/bugcheck.py        # shows each mistake of the original game, and that it is corrected
python tools/verify.py          # the C functions in src/ against the original ones, call by call; an eighth, --all: all
python tools/assets.py check    # texts, names and letters as files and back: the same ROM
python tools/textcheck.py       # do moved texts look the same? Builds a second version; a twelfth, --part 0 to 11
python tools/arabiccheck.py     # the Arabic texts against the original ones; needs translation/ar
python tools/reference.py       # memory and pictures against Mesen 2
```

`--original` plays exactly as on the console. Replays fit only the way they were recorded.

## Mesen 2

`tools/reference.py` plays a replay in this program and in Mesen 2. Mesen is not part of the project: unpack `Mesen.exe`
(2.1.1, Windows) into `build/ext/mesen/` and put this `settings.json` beside it. With that file there, Mesen keeps
everything in its own folder:

```json
{ "Version": "2.1.1",
  "Debug": { "ScriptWindow": { "AllowIoOsAccess": true, "ScriptTimeout": 60 } },
  "Snes": { "RamPowerOnState": "AllZeros", "EnableRandomPowerOnState": false, "DisableFrameSkipping": true,
            "Port1": { "Type": "SnesController" } } }
```

The two do not take exactly the same time for everything, so a picture is compared with those up to 4 frames around it.
In the intro 49 of 50 pictures are the same; the other one is a moment of the static, which changes in every frame.

In a new game up to the first house it is 139 of 140.

## The explorer

`tools/explore.py` goes to every place and into every battle and presses buttons without much sense, always the same ones. All
219 runs gave the same memory, time and picture in every frame, recompiled and interpreted.

## C in place of the original functions

`ENTRY(f_C44E4D) { ... }` in `src/` replaces the function at `$C4:4E4D`; `tools/recomp.py` finds these lines. With `--verify`
each call is played twice from the same moment, first the C, then the original. Memory, picture, sounds and the registers
that the C promises (`.keeps`) must be the same, apart from the dead part of the stack and some scratch variables. All other
registers are filled with rubbish, and the whole run is compared with one without `--verify`: so it shows when a caller needs
a register that nobody promised. A function that waits for the next picture is compared as if the screen were dark.
