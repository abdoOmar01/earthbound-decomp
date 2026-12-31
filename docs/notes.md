# What is known about the game

Start `$00:8141`, which jumps to `$C0:8000`. Vertical blank `$00:8147` -> `$C0:8170`, timer `$00:814B` -> `$C0:814F`.
All of the game runs on the console's own processor; there is no chip in the cartridge.

The battery save (8 KB) is seen in every bank from `$30` to `$3F`. The game checks that, as a copier had more memory there, so
the runtime must repeat it as well.

## Finding the code

3,056 functions, 262 KB. Nearly every function was made by a C compiler and begins with `REP #$31`, so whatever begins like
that between known code in the banks C0-C4 and EF is taken for one. What cannot be followed from the code alone:

| Where | What |
|---|---|
| `$C0:9558`, 77 addresses | commands of the scripts that move people and things; `$C0:951E` reads them |
| `$C0:95E2`, 8 | the same for commands from `$80` on |
| `$C0:9ABD`, 4 | arithmetic in those scripts |
| commands `08` and `42` | call code, the address stands in the script (banks C3 and C4) |
| `$D5:7B68`, 318 of 12 bytes | actions in a battle; the code is at +8 |

## Texts

`$C1:86B1` shows a text. Letters are ASCII + `$30`. `15 nn`, `16 nn` and `17 nn` are common words, from the tables at
`$C8:CDED`, `$C8:D1ED` and `$C8:D5ED`. `1F 21 nn` goes to a place (232 of them, 8 bytes each from `$D5:EBAB`), `1F 23 nnnn`
begins a battle (482, from `$D0:C60D`).

`$C0:B7D8` is the main loop. At `$C0:B828` nothing else is going on; `runtime/testing.c` uses that moment for texts of its own.

A message is what stands between commands that do something else. There are 5,932. To change one, `tools/assets.py` puts it
into the fourth megabyte; `hook_text` at `$C1:87A7` looks up each address before a byte is read, and goes there and back. So no
address in the scripts has to change. Before a word is printed, `$C4:45E1` measures it, up to the next space or command.

The Japanese ROM has the same commands and nearly the same tables, so `tools/editable/pairs.py` can follow both from the tables
on: 4,667 messages find their partner that way.

## Letters and windows

Letters are drawn into a strip of 52 columns at `$7E:3492`, and each column that fills up gets two tiles in the picture's
memory (bits at `$1AD6`). Five fonts are described at `$C3:F054`: normal, Mr. Saturn's, battle, tiny, large. Up to 8 windows of
82 bytes are at `$8650`, their tile maps at `$5E7E`; `$C1:07AF` puts them into the picture's at `$7DFE`. `src/game.h` has the fields.

## The next picture

The vertical blank adds 1 to `$002B`; the game waits for that at `$C0:86FA`, `$8736`, `$874E`, `$875F` and `$885C`. `$000D` is the
brightness, `$001E` which interrupts are on, `$0031`-`$0038` where the layers begin.

## The map

The world has 256 x 320 blocks of 32 x 32 pixels. Areas of 8 x 4 blocks have a tileset (`$D7:A800`, the upper 5 bits; the lower 3
are the colours). `$436E` is the one that is loaded, and blocks of others are not shown. Block numbers have 10 bits: 8 in tables that
`$C4:2F64` points to, and 2 in `$D7:5000`/`$D7:8000`. `$7F:8000` has the 16 tiles of each block. The second layer has the same
tiles, but only those below `$180`; it is in front of people.

## The wide picture

`runtime/wide.c` computes the visible part of the map from these tables and compares it with the video memory. If they agree,
someone is walking on the map, and the sides are drawn from the tables, too. Houses lie next to each other on that map, with
nothing (block 0) between their rooms; only what is connected to the middle is shown. But outside, block 0 is the sky or the sea: it
counts as nothing only if its picture is black with the colors of the moment. Where the tileset ends the console shows block 0, and
so do the sides. In a scene that stands in a black corner of the map ("Later that night...") the sides stay black, too.

People appear when a new row or column of the map comes near (`$C0:255C`, `$C0:25CF`; enemies `$C0:2A6B`, `$C0:2B55`) and are
removed 64 pixels beyond the picture (`$C0:C6B6`). Hooks move these limits. Sprites at 256 or more have no number on the
console, so they are collected at `$C0:8D47`. The game knows walls only 64 tiles around, which is why the picture ends at 432 pixels.

Walls (`$7E:E000`, 64 x 64 tiles) are loaded column by column, `$C0:1558`. The hooks load them 6 columns further out. Blocks of 4
columns are looked up in a table with 16 places, so the first and the last of 64 columns share one, and up to 3 columns beside the
new one kept the walls of the place before: in Ness's living room one could not get to the door. Now the block is filled in from the ROM.

Moving backgrounds of battles and menus are repeated. The poster before the title, and the gas station, which is the same picture,
get sides that the build puts together from parts of it (`config/poster.txt`). All other pictures end where they did.

## Slowdown

`hold()` in `runtime/cpu.c` lets the end of the picture wait when the game does not wait for it yet, up to two pictures long. In one
busy place 1,495 of 1,500 pictures were late before, and none after that.
