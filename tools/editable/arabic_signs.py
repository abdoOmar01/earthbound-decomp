"""config/arabic_signs.txt: the signs of the towns in the Arabic version.

The map has 1024 x 1280 tiles of 8 x 8 points. Sixteen of them are a block, and a set of pictures has up to 896 tiles and a list
of its blocks. The original writes its signs with one tile for each letter. Here each sign is drawn as a whole.

Tiles below $180 have a second picture $200 later, for the layer in front of the people. From $114 on that picture is empty in all
sets. So the Arabic version puts signs there; hook_front in src/arabic.c shows them in both layers (the first ones), and takes
nothing else from $114 on into the front one."""
import os

from . import arabic, graphics
from .arabic_pictures import get_tile, small, tile_bytes
from .script import Mistake

FILE = os.path.join(arabic.HERE, "config", "arabic_signs.txt")
TILES, BLOCKS, COLORS, SET_OF = 0xEF105B, 0xEF10AB, 0xEF10FB, 0xEF101B
SETS = 20
FRONT, FRONT_AT, END = 0x114, 0x200, 0x380
BEHIND = 0x356                          # signs from here on are never in front of people; the same number is in runtime/snes.h


class Map:
    def __init__(self, rom):
        self.rom = rom
        self.sets = {}

    def word(self, at):
        at &= 0x3FFFFF
        return self.rom[at] | self.rom[at + 1] << 8

    def pointer(self, at):
        return self.word(at) | self.word(at + 2) << 16

    def block(self, x, y):
        """-> tile set, colors, block at this place (32 x 32 points)"""
        kind = self.rom[(0xD7A800 + (y >> 2) * 32 + (x >> 3)) & 0x3FFFFF]
        at = (y >> 3) * 256 + x
        high = self.rom[((0xD78000 if y & 4 else 0xD75000) + at) & 0x3FFFFF] >> (y & 3) * 2 & 3
        return kind >> 3, kind & 7, high << 8 | self.rom[(self.pointer(0xC42F64 + (y & 7) * 4) + at) & 0x3FFFFF]

    def set(self, number):
        if number not in self.sets:
            self.sets[number] = [bytearray(graphics.unpack(self.rom, self.pointer(t + 4 * number))[0]) for t in (TILES, BLOCKS)]
        return self.sets[number]

    def color(self, kind, colors, palette, point):
        c = self.word(self.pointer(COLORS + 4 * kind) + 0xC0 * colors + 32 * (palette - 2) + 2 * point)
        return c & 31, c >> 5 & 31, c >> 10 & 31


class Cell:
    """one tile of a sign"""
    def __init__(self, map, x, y):
        self.kind, self.colors, block = map.block(x >> 2, y >> 2)
        self.number = map.word(SET_OF + 2 * self.kind)
        self.tiles, self.blocks = map.set(self.number)
        self.at = 32 * block + 2 * ((y & 3) * 4 + (x & 3))
        self.entry = self.blocks[self.at] | self.blocks[self.at + 1] << 8
        self.tile, self.palette = self.entry & 0x3FF, self.entry >> 10 & 7
        self.points = self.picture(self.tile)
        self.front = self.picture(self.tile + FRONT_AT) if self.tile < FRONT else None

    def picture(self, tile):
        rows = get_tile(self.tiles, 32 * tile, 4)
        if self.entry & 0x8000:
            rows = rows[::-1]
        return [r[::-1] if self.entry & 0x4000 else list(r) for r in rows]


def contrast(a, b):
    return sum(abs(p - q) * w for p, q, w in zip(a, b, (3, 5, 2)))


def look(map, cells, across, lines):
    """-> the color behind the letters and the one of the letters"""
    count, corners = {}, {}
    for c in cells:
        for y, r in enumerate(c.points):
            for x, p in enumerate(r if lines(c, y) else []):
                rgb = map.color(c.kind, c.colors, c.palette, p)
                count[rgb] = count.get(rgb, 0) + 1
                if x in (0, 7) and y in (0, 7) or not lines(c, 0):         # letters may have a line around, but it is not in the corners
                    corners[rgb] = corners.get(rgb, 0) + 1
    count_behind = corners if across else count         # one letter in each tile stands on a dark square
    behind = max(count_behind, key=count_behind.get)
    rest = {c: n for c, n in count.items() if c != behind}
    if not rest:
        raise Mistake("nothing is written there")
    if not lines(cells[0], 0):                      # between: what is most
        return behind, max(rest, key=rest.get)
    many = max(rest.values())
    return behind, max((c for c in rest if rest[c] * 3 >= many), key=lambda c: contrast(c, behind))


def draw(map, cells, columns, ink, edge=0, swap=False):
    """ink: rows of 0 and 1, as large as the sign; edge: lines that stay at the top and bottom"""
    row = {id(c): i // columns * 8 for i, c in enumerate(cells)}
    lines = lambda c, y: edge <= row[id(c)] + y < len(ink) - edge
    behind, letters = look(map, cells, columns > 1, lines)
    if swap:
        behind, letters = letters, behind
    find = lambda c, palette, rgb: min(range(1, 16), key=lambda p: contrast(map.color(c.kind, c.colors, palette, p), rgb))
    result = []
    for i, c in enumerate(cells):
        exact = lambda palette: sum(contrast(map.color(c.kind, c.colors, palette, find(c, palette, rgb)), rgb) for rgb in (behind, letters))
        palette = min(range(2, 8), key=lambda p: (exact(p), p != c.palette))
        paper, pen = find(c, palette, behind), find(c, palette, letters)
        if edge:
            palette, paper, pen = c.palette, find(c, c.palette, behind), find(c, c.palette, letters)
        clean = lambda p: paper if p == pen or not edge else p       # with an edge other colors stay
        points = [[pen if ink[row[id(c)] + y][i % columns * 8 + x] else clean(c.points[y][x]) for x in range(8)]
                  if lines(c, y) else c.points[y] for y in range(8)]
        front = bool(c.front and any(any(r) for r in c.front))
        result.append((c, palette, points, front))
    return result


def centered(rows, width, height):
    if len(rows[0]) > width or len(rows) > height:
        raise Mistake("%d x %d points are too many for %d x %d" % (len(rows[0]), len(rows), width, height))
    left, top = (width - len(rows[0])) // 2, (height - len(rows)) // 2
    out = [[0] * width for _ in range(height)]
    for y, r in enumerate(rows):
        out[top + y][left:left + len(r)] = r
    return out


def bold(rows):
    """strokes two points wide, but never a gap closed by that"""
    out = []
    for r in rows:
        r = r + [0, 0]
        out.append([p or (x > 0 and r[x - 1] and not r[min(x + 1, len(r) - 1)]) for x, p in enumerate(r)][:-1])
    return [[int(p) for p in r] for r in out]


def letter(c):
    """a letter that stands alone in its tile"""
    return centered(small(c), 8, 8)


def read(map):
    """-> [(line, tiles of the sign, columns, ink, edge, swap)]"""
    signs = []
    with open(FILE, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            line = line.split("#")[0].split()
            if not line:
                continue
            try:
                swap = line[0] == "swap"
                line = line[swap:]
                how = line.pop(0) if not line[0].isdigit() else "across"
                x, y, width, *words = line
                x, y = int(x), int(y)
                if how in ("across", "between"):
                    width, _, height = width.partition("x")
                    width, height = int(width), int(height or 1)
                    cells = [Cell(map, x + i, y + j) for j in range(height) for i in range(width)]
                    text = small(" ".join(words))
                    if len(text[0]) + 1 <= 8 * width:
                        text = bold(text)
                    signs.append((number, cells, width, centered(text, 8 * width, 8 * height), 4 if how == "between" else 0, swap))
                else:           # one letter below the other; the rest stays empty
                    step = {"down": 0, "right": 1, "left": -1}[how]
                    word = list("".join(words))
                    word += [None] * (int(width) - len(word))
                    if len(word) > int(width):
                        raise Mistake("too many letters")
                    cells = [Cell(map, x + step * i, y + i) for i in range(len(word))]
                    ink = [r for c in word for r in (letter(c) if c else [[0] * 8] * 8)]
                    signs.append((number, cells, 1, ink, 0, swap))
            except (ValueError, KeyError, Mistake) as e:
                raise Mistake("config/arabic_signs.txt, line %d: %s" % (number, e))
    return signs


def change(rom):
    """-> Map with the new signs, {numbers of changed sets}"""
    map = Map(rom)
    new = {}                                        # (set, place in the list of blocks): palette, points, front, tile, line
    for number, cells, columns, ink, edge, swap in read(map):
        try:
            for c, palette, points, front in draw(map, cells, columns, ink, edge, swap):
                what = palette, points, front, c.tile
                old = new.setdefault((c.number, c.at), (what, number))
                if old[0][:3] != what[:3]:
                    raise Mistake("the same block is also in line %d, with something else" % old[1])
        except Mistake as e:
            raise Mistake("config/arabic_signs.txt, line %d: %s" % (number, e))
    for number in sorted({s for s, _ in new}):
        tiles, blocks = map.set(number)
        mine = {at: what for (s, at), (what, _) in new.items() if s == number}
        used = {(blocks[i] | blocks[i + 1] << 8) & 0x3FF for i in range(0, len(blocks) - 1, 2) if i not in mine}
        letters = sorted({what[3] for what in mine.values()} - used)
        picture = lambda t: bytes(tiles[32 * t:32 * t + 32])
        unused = [t for t in range(FRONT_AT) if t not in used and t not in letters]
        pictures = [picture(t) for t in unused]
        unused = [t for t in unused if pictures.count(picture(t)) > 2]      # they have the same mark: really nothing
        free = unused + letters + list(range(FRONT_AT + FRONT, END))
        if used & set(free) or any(tiles[32 * (FRONT_AT + FRONT):]):
            raise Mistake("set %d has pictures where the signs should be" % number)
        tiles.extend(bytes(max(0, 32 * END - len(tiles))))
        have = {}
        for at, (palette, points, front, old) in sorted(mine.items()):
            key = str(points), front
            if key not in have:
                fits = [t for t in reversed(free) if (FRONT_AT <= t < BEHIND) == front] or [t for t in free if front and t < FRONT]
                if not fits:
                    raise Mistake("config/arabic_signs.txt: set %d has no more tiles, %d signs' tiles" % (number, len(mine)))
                tile = have[key] = fits[0]
                free.remove(tile)
                tiles[32 * tile:32 * tile + 32] = tile_bytes(points, 4)
                if tile < FRONT:
                    there = 32 * (tile + FRONT_AT)
                    tiles[there:there + 32] = tile_bytes(points if front else [[0] * 8] * 8, 4)
            blocks[at:at + 2] = (blocks[at + 1] << 8 & 0x2000 | palette << 10 | have[key]).to_bytes(2, "little")
    return map, {s for s, _ in new}


def pack(image):
    map, changed = change(image.original)
    for number in sorted(changed):
        for table, data in zip((TILES, BLOCKS), map.set(number)):
            image.moves.append((map.pointer(table + 4 * number), image.add(graphics.pack(bytes(data)))))
