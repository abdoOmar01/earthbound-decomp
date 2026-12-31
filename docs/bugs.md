# Mistakes in the original game

A mistake is corrected here only if it was found in the code **and** `tools/bugcheck.py` can show it. `fixes = no` in
`earthbound.ini` brings all of them back. The corrections are in `runtime/fixes.c`.

## Corrected

| What happens | Why | Now |
|---|---|---|
| Speed, guts, vitality, IQ or luck starts again near 0 when it passes 255 | added up in one byte, or only its lower byte is kept (`$C2:1D76`, `$1D8E`, `$1B86`, `$1C3F`, `$1D47`; capsules and food `$C1:7571`..., `$C2:B3EF`...; levels `$C1:D1DD`...). Only offense and defense had a limit | stops at 255 |
| The Soul Consuming Flame (262) has a defense of 6, the Heavily Armed Pokey (274) one of 18 | the table has 16 bits, `$C2:B7BB` copies 8 | 255. `fix_defense = no` leaves out just this one, as it makes them harder |
| The brain stone does nothing | its description promises that one can always concentrate, but `$C2:8D5A`, which takes that away, never looks for it | it works |
| If the last enemy and the last hero fall together, the battle counts as won, and then the picture is broken | `$C2:5F2E` replaces "lost" with "won" | the battle is lost |

## Left as they are

| What | Why |
|---|---|
| Food is not used up when a condiment stands in the right place (rock candy) | players use it on purpose. Values stop at 255 now, though |
| Checking places outside the map, as in the tent in Threed | players use it on purpose |
| Walking through walls after a message on a staircase | players use it on purpose |
| Giygas has a defense of 300 in the table, and 44 in the battle | the story needs him to be hit; nobody could say what a change would do |
| Another item is equipped in a battle if one before it is lost in the same round | not found in the code yet |
| Losing against a Shattered Man after the end of the story never ends | did not happen in a test |
| Everyone looks diamondized for a moment when a teleport ends at a wall; one person in the bus in Threed cannot be talked to | seen by players, not looked into yet |
