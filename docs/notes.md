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

## The next picture

The vertical blank adds 1 to `$002B`; the game waits for that at `$C0:86FA`, `$8736`, `$874E`, `$875F` and `$885C`. `$000D` is the
brightness, `$001E` which interrupts are on, `$0031`-`$0038` where the layers begin.

## The map

The world has 256 x 320 blocks of 32 x 32 pixels. Areas of 8 x 4 blocks have a tileset (`$D7:A800`, the upper 5 bits; the lower 3
are the colours). `$436E` is the one that is loaded, and blocks of others are not shown. Block numbers have 10 bits: 8 in tables that
`$C4:2F64` points to, and 2 in `$D7:5000`/`$D7:8000`. `$7F:8000` has the 16 tiles of each block. The second layer has the same
tiles, but only those below `$180`; it is in front of people.
