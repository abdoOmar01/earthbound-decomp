# The Arabic version

```sh
cmake -B build/arabic -G Ninja -DLANGUAGE=ar
cmake --build build/arabic              # build/arabic/earthbound-ar.exe, with saves and settings of its own
python tools/arabiccheck.py             # anything missing, lost {names}, English words, too wide lines and menus, dialect in Mr. Saturn's lines
```

The translated texts are not in this repository, because they retell the whole script of the game. They belong into
`translation/ar/`; [`tools/editable/translation.py`](../tools/editable/translation.py) explains the files. All tools, letters
and pictures are here. Texts, signs and maps write the names of towns as `{onett}` and so on; the names themselves stand in `translation/ar/towns.txt`
alone. The version is always played with the C in `src/`, as the original code cannot print Arabic: there is no
`--original` and no `--verify`.

## How the letters are drawn

Windows are drawn as in a mirror and then shown mirrored, so all of the game's own counting from the left still works.
Those beside people (naming, the summary) are moved, so that they stand where the original has them: `WINDOWS` in `translation.py`.
`src/arabic.c` chooses the form of each letter by its neighbours and turns numbers and Latin words around. Whatever stands
outside of windows (titles, names under the numbers, the prologue, coffee and tea, the wall in Lumine Hall, the staff) is laid
out as a whole line first.

An initial stays in one line with the name behind it, because some names only make a joke together (`break_line` in `src/text.c`).

Letters that do not join have one empty column between them, and two beside an alef or a lam (`gap_behind` in `src/arabic.c`, `gaps` in
`tools/editable/arabic.py`); the letters of 8 lines always have one. No letter may be wider than 16 points.

Arabic letters have the codes from `$B0` on. Commands `23`, `24` and `25`, which the original does not use, choose between
words: a jump, "he" or "she", and the forms after numbers (one, two, 3 to 10, more, hundreds).

## Pictures with words

| File | What |
|---|---|
| `config/arabic_font.txt`, `arabic_tiny.txt` | the letters |
| `config/arabic_saturn.txt` | Mr. Saturn's own ones, as in the original: spirals, canes, zigzags, and rings in place of dots |
| `config/arabic_title.txt` | the title and the poster before it |
| `config/arabic_pictures.txt` | words in battles, labels of the boxes, town maps, Sound Stone, cast, small signs that are sprites |
| `config/arabic_signs.txt` | signs on houses, in shops and at roads |

The game packs its pictures: `$C4:1A9E` unpacks them, `tools/editable/graphics.py` does both. A changed one goes into the fourth
megabyte, and `hook_unpack` finds it there.

- **Town maps**: table at `$E0:2190`; their labels are sprites, `$E1:F44C` and `$E1:F491`.
- **Title**: الأم 2, in the style of the Japanese version. The game has a background, `$E1:B211` (map `$E1:AF7D`), and nine
  sprites, `$E1:C6E5`, that fly in; small scripts from `$C4:22E9` on say from where, how fast and where to. The Earth is in the
  background, the letters are the sprites. The colors come in three steps: `$E1:AE7C` at once, `$E1:CDE1` within 165 pictures (the
  red, the depth of the letters, the 2), then `$E1:AEFD` (the small line). Everything is drawn from the shapes in
  `config/arabic_title.txt`; nothing is taken from the Japanese ROM.
- **Cast**: names are pictures in `$E1:D835` and `$E1:D6E1`; the table `$E1:2EFA` has their cells and widths.
- **Staff**: the list at `$E1:413F` has 1 for a small line, 2 for a large one, 3 for a gap, 4 for the player's name.
- **Map**: 20 sets of up to 896 tiles, tables at `$EF:105B` (tiles) and `$EF:10AB` (blocks). The original writes signs with one
  tile for each letter. Four sets have no tile to spare. But each tile below `$180` has a second picture for the layer in front of
  people, and from `$114` on that one is empty in all sets, so the signs are there.
- **Colors of signs**: in Onett, Twoson and the desert the original letters change their colors, and the Arabic ones take the same
  colors in the same order. Signs in shops (`large`) have the letters of the texts, with a dark line, over the original wall.
- **Sprites**: 463 groups, table at `$EF:133F`; not packed.
