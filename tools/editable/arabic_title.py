"""config/arabic_title.txt: the title screen of the Arabic version.

The original has "B" in the background ($E1:B211, 256 colors, tile map $E1:AF7D), with the light that later shines around the
whole name, and the other nine letters as sprites ($E1:C6E5). All of them end in places that do not change, so here each
sprite shows the part of the new name that is in its place then."""
import os

from . import arabic, graphics
from .arabic_pictures import get_tile, normal, tile_bytes
from .script import Mistake

FILE = os.path.join(arabic.HERE, "config", "arabic_title.txt")
BACKGROUND, MAP, SPRITES = 0xE1B211, 0xE1AF7D, 0xE1C6E5
LEFT, TOP, WIDTH, HEIGHT = 22, 76, 212, 48
LETTERS = [(22, 0x000), (42, 0x003), (64, 0x006), (82, 0x009), (100, 0x00C), (148, 0x00F), (168, 0x102), (189, 0x105), (210, 0x108)]       # column, tile
LETTER_TILES = 3, 6
LINE, FIRST = 0x81, 0x82                # colors: the line around, and from there on from line to line:
STEPS = [76, 82, 87, 91, 95, 98, 101, 104, 107, 111, 115, 120, 126]
LIGHT, DARK, REACH = 0x80, 0x70, 17     # the nearer, the brighter

# the poster: 256 colors too
POSTER, POSTER_MAP = 0xE15B33, 0xE155D3
POSTER_LEFT, POSTER_TOP, POSTER_WIDTH, POSTER_HEIGHT = 10, 33, 236, 34
SKY, EDGE, BLACK = 0x0F, 0x3C, 0x3F
RED = [0x14, 0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F]
RED_STEPS = [35, 36, 38, 42, 46, 50, 54]


def read():
    """-> rows of the name, [first, last column] of its middle, rows of the poster, the small line above them"""
    name, poster, middle, above = [], [], [], ""
    rows = name
    with open(FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("middle"):
                middle = [int(w) for w in line.split()[1:]]
            elif line.startswith("poster"):
                rows, above = poster, line[6:].strip()
            elif line and set(line) <= {".", "#"} and line != "#":
                rows.append([c == "#" for c in line])
    for rows, width, height in ((name, WIDTH, HEIGHT), (poster, POSTER_WIDTH, POSTER_HEIGHT)):
        if len(rows) != height or any(len(r) != width for r in rows) or not middle:
            raise Mistake("config/arabic_title.txt: the picture must have %d x %d points" % (width, height))
    return name, middle, poster, above


def unpack_screen(rom, block, places):
    """-> the lines of a screen, colors"""
    old, tiles = graphics.unpack(rom, block)[0], graphics.unpack(rom, places)[0]
    picture = []
    for y in range(256):
        line = []
        for x in range(0, 256, 8):
            at = 2 * (y // 8 * 32 + x // 8)
            e = tiles[at] | tiles[at + 1] << 8
            row = get_tile(old, (e & 0x3FF) * 64, 8)[7 - y % 8 if e & 0x8000 else y % 8]
            line += row[::-1] if e & 0x4000 else row
        picture.append(line)
    return picture


def pack_screen(picture, most):
    """-> tiles, tile map"""
    known, data, places = {}, bytearray(), bytearray()
    for y in range(0, 256, 8):
        for x in range(0, 256, 8):
            tile = bytes(tile_bytes([r[x:x + 8] for r in picture[y:y + 8]], 8))
            if tile not in known:
                known[tile] = len(known)
                data += tile
            places += known[tile].to_bytes(2, "little")
    if len(data) > most:
        raise Mistake("config/arabic_title.txt: too many different tiles")
    return data, places


def pack_poster(rom, rows, above):
    """The letters stand in front of the round edge of the sky, which is filled in again first."""
    picture = unpack_screen(rom, POSTER, POSTER_MAP)
    height = lambda x: 51 - 11 * ((x - 127.5) / 127.5) ** 2
    for y in range(16, 30):
        picture[y] = [BLACK] * 256
    for y in range(POSTER_TOP, POSTER_TOP + POSTER_HEIGHT):
        for x in range(256):
            if picture[y][x] in RED or picture[y][x] == BLACK:
                edge = round(height(x))
                picture[y][x] = BLACK if y < edge else EDGE if y == edge else SKY
    ink = {(x + POSTER_LEFT, y + POSTER_TOP) for y, r in enumerate(rows) for x, p in enumerate(r) if p}
    for x, y in ink:
        picture[y + 1][x + 1] = BLACK
    for x, y in ink:
        picture[y][x] = RED[sum(y >= s for s in RED_STEPS)]
    small = normal(above)
    left, top = (256 - len(small[0])) // 2, 13
    for y, r in enumerate(small):
        for x, p in enumerate(r):
            if p:                                       # two points wide, to be as heavy as the original
                picture[top + y][left + x] = picture[top + y][left + x + 1] = 0x33 if y < 8 else 0x35
    return pack_screen(picture, len(graphics.unpack(rom, POSTER)[0]))


def colors(rows):
    """-> {(column, line) of the screen: color}"""
    ink = {(x + LEFT, y + TOP) for y, r in enumerate(rows) for x, p in enumerate(r) if p}
    inside = lambda x, y: all((x + a, y + b) in ink for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    return {(x, y): FIRST + sum(y >= s for s in STEPS) if inside(x, y) else LINE for x, y in ink}


def pack(image):
    rom = image.original
    rows, (left, right), poster, above = read()
    name = colors(rows)
    middle = {p for p in name if left <= p[0] - LEFT < right}

    # the background: what is there now without "B" and its light, then the new ones
    picture = [[0 if c >= DARK else c for c in line] for line in unpack_screen(rom, BACKGROUND, MAP)]
    for y in range(TOP - REACH, TOP + HEIGHT + REACH):
        for x in range(256):
            if (x, y) in middle:
                picture[y][x] = name[x, y]
                continue
            near = min(((x - a) ** 2 + (y - b) ** 2 for b in range(max(TOP, y - REACH), min(TOP + HEIGHT, y + REACH + 1))
                        for a in range(max(LEFT, x - REACH), min(LEFT + WIDTH, x + REACH + 1)) if (a, b) in name), default=999)
            if near <= REACH * REACH:
                picture[y][x] = max(DARK, LIGHT - max(1, round(near ** 0.5)))
    data, places = pack_screen(picture, 0xB000)

    # the sprites: each point is in one of them only
    sprites = bytearray(graphics.unpack(rom, SPRITES)[0])
    left_over = set(name) - middle
    for column, tile in LETTERS:
        for v in range(LETTER_TILES[1]):
            for u in range(LETTER_TILES[0]):
                x0, y0 = column + 8 * u, TOP + 8 * v
                points = [[0] * 8 for _ in range(8)]
                for y in range(8):
                    for x in range(8):
                        p = x0 + x, y0 + y
                        if p in left_over:
                            left_over.discard(p)
                            points[y][x] = name[p] & 15
                at = tile + u + 16 * v
                if tile == 0x00F and u:                 # the letter whose first column is at the end of a row
                    at = 0x100 + u - 1 + 16 * v
                sprites[32 * at:32 * at + 32] = tile_bytes(points, 4)
    if left_over:
        raise Mistake("config/arabic_title.txt: %d points are where no sprite is, as at %d %d" % (
            len(left_over), min(left_over)[0] - LEFT, min(left_over)[1] - TOP))
    for at, new in ((BACKGROUND, data), (MAP, places), (SPRITES, sprites),
                    *zip((POSTER, POSTER_MAP), pack_poster(rom, poster, above))):
        image.moves.append((at, image.add(graphics.pack(bytes(new)))))
