# What is known about the game

Start `$00:8141`, which jumps to `$C0:8000`. Vertical blank `$00:8147` -> `$C0:8170`, timer `$00:814B` -> `$C0:814F`.
All of the game runs on the console's own processor; there is no chip in the cartridge.

The battery save (8 KB) is seen in every bank from `$30` to `$3F`. The game checks that, as a copier had more memory there, so
the runtime must repeat it as well.
