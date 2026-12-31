"""config/arabic_title.txt: the title screen of the Arabic version, "Mother 2" as the Japanese one shows it.

The game has a background ($E1:B211, 256 colors, tile map $E1:AF7D) and nine letters as sprites ($E1:C6E5, 24 x 48 points). Small
scripts from $C4:22E9 on let them fly in. First only the colors from $80 on are there ($E1:AE7C): the Earth in the background, and
the sprites. Then the others ($E1:CDE1) appear within 165 pictures: here the red, the depth of the letters, and the number. At last
the colors $70 to $7F change step by step ($E1:AEFD): the small line."""
import os

import numpy

from . import arabic, arabic_pictures, graphics
from .arabic_pictures import get_tile, normal, tile_bytes
from .script import Mistake

FILE = os.path.join(arabic.HERE, "config", "arabic_title.txt")
BACKGROUND, MAP, SPRITES = 0xE1B211, 0xE1AF7D, 0xE1C6E5
SPRITE_TILES = [0x000, 0x003, 0x006, 0x009, 0x00C, 0x00F, 0x102, 0x105, 0x108]
FLIGHTS, FLIGHT_SIZE, FLIGHT_TIME = 0xC422E9, 27, 150       # in a script: line at +6, start +14, speed +17, end +24
FIRST_COLORS, SWEEP, LAST_COLORS, COLORS = 0xE1AE7C, 0xE1AE83, 0xE1AEFD, 0xE1CDE1
WIDTH, HEIGHT, FINE = 256, 224, 4       # FINE: shapes are drawn so many times larger
VANISH, DEPTH = (129, 195), 0.69        # the letters reach back towards this point, so far

# what the colors are for, red, green, blue from 0 to 255
PAPER = (206, 48, 49)
BANDS = [(165, 10, 22), (180, 26, 24), (198, 24, 24)]       # at the top and bottom, 8 lines each
FACES = [(24, 24, 24), (33, 38, 38), (41, 47, 47), (52, 60, 60)]    # from those that look down to those that look to a side
CREASE = (6, 6, 14)
GOLD = [(255, 189, 66), (247, 181, 66), (239, 173, 66), (231, 165, 60), (222, 156, 57), (214, 148, 57), (206, 140, 57), (198, 134, 57), (189, 126, 57), (181, 120, 57)]
GOLD_EDGE, GOLD_LINE = (250, 214, 198), (40, 20, 24)
WHITE, SHADE = (236, 236, 240), (32, 20, 20)
LETTER_EDGE = (82, 82, 92)
SILVER = [(250, 250, 252), (236, 236, 238), (222, 222, 224), (208, 208, 212), (194, 194, 198), (180, 180, 184), (166, 166, 172), (152, 152, 158), (140, 140, 148)]
EARTH = [(20, 20, 24), (80, 82, 90), (132, 134, 142), (190, 192, 198), (244, 244, 248)]
SMALL, LETTERS = 0x70, 0x80             # the first of 16 colors each

# the poster: 256 colors too
POSTER, POSTER_MAP = 0xE15B33, 0xE155D3
POSTER_LEFT, POSTER_TOP, POSTER_WIDTH, POSTER_HEIGHT = 7, 33, 239, 34
SKY, EDGE, BLACK = 0x0F, 0x3C, 0x3F
RED = [0x14, 0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F]
RED_STEPS = [35, 36, 38, 42, 46, 50, 54]
TWO = 3, [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#....", "#####"]       # its first line, as in arabic_font.txt


def points(words):
    return [tuple(float(n) for n in w.split(",")) for w in words]


def read():
    """-> {what stands in the file}"""
    t = {"shape": [], "piece": [], "earth": [], "poster": []}
    rows = t["earth"]
    with open(FILE, encoding="utf-8") as f:
        for line in f:
            what, *words = line.split() or [""]
            if set(what) and set(what) <= set(".01234#") and len(what) > 9:
                rows.append(what)
            elif what == "shape":
                t[what].append(points(words[1:]))
            elif what == "piece":
                t[what].append((int(words[0]), int(words[1]), float(words[2])))
            elif what in ("two", "foot"):
                t[what] = points(words)
            elif what == "globe":
                t[what] = int(words[0]), int(words[1])
            elif what == "under":
                t[what] = " ".join(words)
            elif what == "poster":
                rows, t["above"] = t[what], " ".join(words)
    if len(t["poster"]) != POSTER_HEIGHT or any(len(r) != POSTER_WIDTH for r in t["poster"]):
        raise Mistake("config/arabic_title.txt: the poster must have %d x %d points" % (POSTER_WIDTH, POSTER_HEIGHT))
    if len(t["earth"]) != 48 or any(len(r) != 48 for r in t["earth"]) or len(t["piece"]) > len(SPRITE_TILES):
        raise Mistake("config/arabic_title.txt: the Earth must have 48 x 48 points, and there are at most 9 pieces")
    t["poster"] = [[c == "#" for c in r] for r in t["poster"]]
    return t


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
    rows = [[0] * 5] * TWO[0] + [[int(c == "#") for c in r] for r in TWO[1]]
    small = arabic_pictures.small(above, {**arabic.letters(), ("2", "alone"): rows + [[0] * 5] * (16 - len(rows))}, more=1)
    left, top = (256 - len(small[0])) // 2, 13
    for y, r in enumerate(small):
        for x, p in enumerate(r):
            if p:                                       # two points wide, to be as heavy as the original
                picture[top + y][left + x] = picture[top + y][left + x + 1] = 0x33 if y < 8 else 0x35
    return pack_screen(picture, len(graphics.unpack(rom, POSTER)[0]))


# ---- shapes, FINE times as large as the screen ----
Y, X = (numpy.mgrid[0:HEIGHT * FINE, 0:WIDTH * FINE] + 0.5) / FINE


def polygon(corners):
    inside = numpy.zeros(X.shape, bool)
    for (x1, y1), (x2, y2) in zip(corners, corners[1:] + corners[:1]):
        if y1 != y2:
            inside ^= ((y1 > Y) != (y2 > Y)) & (X < (x2 - x1) * (Y - y1) / (y2 - y1) + x1)
    return inside


def curve(p):
    """three points and then always two more: curves that go on from each other"""
    for i in range(0, len(p) - 2, 2):
        a, b, c = p[i:i + 3]
        for t in numpy.linspace(0, 1, 25):
            yield tuple((1 - t) ** 2 * u + 2 * t * (1 - t) * v + t * t * w for u, v, w in zip(a, b, c))


def number(two, foot):
    line = list(curve(two))
    inside = polygon(foot)
    for (x1, y1), (x2, y2) in zip(line, line[1:]):          # all that is near the line, but not beyond its beginning
        dx, dy = x2 - x1, y2 - y1
        length = dx * dx + dy * dy
        if length:
            t = numpy.clip(((X - x1) * dx + (Y - y1) * dy) / length, 0, 1)
            inside |= (X - x1 - t * dx) ** 2 + (Y - y1 - t * dy) ** 2 < 7 ** 2
    (x1, y1), (x2, y2) = line[0], line[1]
    beyond = ((X - x1) * (x2 - x1) + (Y - y1) * (y2 - y1) < 0) & ((X - x1) ** 2 + (Y - y1) ** 2 < 8 ** 2)
    return inside & ~beyond & (Y < max(y for _, y in foot))


def on_screen(fine):
    return fine.reshape(HEIGHT, FINE, WIDTH, FINE).mean((1, 3)) >= 0.5


def grown(m):
    out = m.copy()
    out[1:] |= m[:-1]
    out[:-1] |= m[1:]
    out[:, 1:] |= m[:, :-1]
    out[:, :-1] |= m[:, 1:]
    return out


def depth(front):
    """What the letters look like from the front, if they reach back: which face is at a point, 0 = none, 1 = one that looks down, up to 4
    = one that looks to a side; 5 between two of them"""
    ys, xs = numpy.mgrid[0:HEIGHT, 0:WIDTH] + 0.5
    face, where = numpy.zeros((HEIGHT, WIDTH), int), numpy.zeros((HEIGHT, WIDTH, 2))
    soft = front.astype(float)
    for _ in range(5):                          # the direction of an edge: where it becomes empty
        soft[1:-1, 1:-1] = (soft[:-2, 1:-1] + soft[2:, 1:-1] + soft[1:-1, :-2] + soft[1:-1, 2:] + soft[1:-1, 1:-1]) / 5
    down, side = numpy.gradient(soft)
    looks = numpy.abs(side) / (numpy.hypot(down, side) + 1e-9)
    for t in numpy.arange(0, DEPTH, 0.0015):
        x, y = (xs - VANISH[0] * t) / (1 - t), (ys - VANISH[1] * t) / (1 - t)
        i, j = (y * FINE).astype(int), (x * FINE).astype(int)
        fits = (face == 0) & (i >= 0) & (j >= 0) & (i < HEIGHT * FINE) & (j < WIDTH * FINE)
        hit = numpy.zeros(face.shape, bool)
        hit[fits] = front[i[fits], j[fits]]
        face[hit] = 1 + numpy.round(3 * looks[i[hit], j[hit]]).astype(int)
        where[hit] = numpy.stack([x[hit], y[hit]], 1)
    out = face.copy()
    for a, b in (((slice(None), slice(1, None)), (slice(None), slice(None, -1))), ((slice(1, None),), (slice(None, -1),))):
        both = (face[a] > 0) & (face[b] > 0)
        jump = numpy.abs(where[a] - where[b]).max(-1) > 6
        out[a][both & (jump | (numpy.abs(face[a] - face[b]) > 1))] = 5
    out[(face > 0) & grown(face == 0)] = 5
    return out


def color_bytes(colors):
    return b"".join((r >> 3 | g >> 3 << 5 | b >> 3 << 10).to_bytes(2, "little") for r, g, b in colors)


def pack(image):
    rom, t = image.original, read()
    silver = numpy.zeros(X.shape, bool)
    for shape in t["shape"]:
        silver |= polygon(shape)
    left, top = t["globe"]
    earth = numpy.zeros((HEIGHT, WIDTH), int)                   # 1 to 5
    earth[top:top + 48, left:left + 48] = [[0 if c == "." else int(c) + 1 for c in r] for r in t["earth"]]
    letters = on_screen(silver) & (earth == 0)
    first = min(numpy.nonzero(letters.any(1))[0])

    # the background
    table, picture = [PAPER], numpy.zeros((HEIGHT, WIDTH), int)

    def color(rgb):
        if rgb not in table:
            table.append(rgb)
        return table.index(rgb)
    for n, rgb in enumerate(BANDS):
        picture[8 * n:8 * n + 8] = picture[HEIGHT - 8 * n - 8:HEIGHT - 8 * n] = color(rgb)
    faces = depth(silver | ((X - left - 24) ** 2 + (Y - top - 24) ** 2 < 23.5 ** 2))
    for n, rgb in enumerate(FACES + [CREASE], 1):
        picture[faces == n] = color(rgb)
    two = on_screen(number(t["two"], t["foot"]))
    edge = two & grown(grown(~two))
    picture[grown(two) & ~two] = color(GOLD_LINE)
    lines = numpy.nonzero(two.any(1))[0]
    for y in lines:
        picture[y][two[y]] = color(GOLD[(y - lines[0]) * len(GOLD) // len(lines)])
    picture[edge] = color(GOLD_EDGE)
    # who made it: two lines of the original picture, from light to white
    old = numpy.array(unpack_screen(rom, BACKGROUND, MAP))[:HEIGHT]
    old = numpy.where((old > 0) & (old < 16), old, 0)
    old[:140] = 0
    lines = numpy.nonzero(old.any(1))[0]
    begin = HEIGHT - 26 - (lines[-1] - lines[0])
    for y in lines:
        for x in numpy.nonzero(old[y] > 1)[0]:
            part = min(1, old[y][x] / 11)
            picture[begin + y - lines[0]][x] = color(tuple(int(a + (b - a) * part) for a, b in zip(PAPER, WHITE)))
    if len(table) > SMALL:
        raise Mistake("the title has too many colors")
    # the small line, beside the foot of the number
    small = numpy.array(normal(t["under"], more=1)) > 0
    small = numpy.pad(small, 1)
    x, y = int(max(p[0] for p in t["foot"])) + 4, int(max(p[1] for p in t["foot"])) - len(small) + 3
    place = picture[y:y + len(small), x:x + len(small[0])]
    place[grown(small) & ~small] = SMALL + 2
    place[small] = SMALL + 1
    picture[earth > 0] = LETTERS + 10 + earth[earth > 0]
    whole = numpy.zeros((256, WIDTH), int)
    whole[:HEIGHT], whole[HEIGHT] = picture, picture[-1]        # the screen begins at the second line
    data, places = pack_screen(whole.tolist(), 0xB000)

    # the letters
    line = letters & grown(~letters)
    ink = numpy.where(letters, 2, 0)
    for y in range(HEIGHT):
        ink[y][letters[y]] = 2 + min(len(SILVER) - 1, max(0, y - first - 9) * len(SILVER) // 37)
    ink[line] = 1
    sprites = bytearray(graphics.unpack(rom, SPRITES)[0])
    pieces = t["piece"] + [(0, 0, 0)] * (len(SPRITE_TILES) - len(t["piece"]))
    for n, (tile, (x0, y0, speed)) in enumerate(zip(SPRITE_TILES, pieces)):
        for v in range(6):
            for u in range(3):
                at = tile + u + 16 * v
                if tile == 0x00F and u:                 # its first column is at the end of a row
                    at = 0x100 + u - 1 + 16 * v
                part = numpy.zeros((8, 8), int)
                if n < len(t["piece"]):
                    place = slice(y0 + 8 * v, y0 + 8 * v + 8), slice(x0 + 8 * u, x0 + 8 * u + 8)
                    part += ink[place]
                    ink[place] = 0
                sprites[32 * at:32 * at + 32] = tile_bytes(part.tolist(), 4)
        script = (FLIGHTS & 0x3FFFFF) + FLIGHT_SIZE * n
        end = x0 + 12
        start = end - round(speed * 256) * FLIGHT_TIME // 256       # so that it ends exactly there
        for offset, value in ((6, y0 + 24), (16 - 1, start), (18, round(speed * 256)), (24, end)):
            image.data[script + offset:script + offset + 2] = (value & 0xFFFF).to_bytes(2, "little")
    if ink.any():
        raise Mistake("config/arabic_title.txt: a part of the letters is in no piece, at %s" % numpy.argwhere(ink)[0][::-1])

    letter_colors = [(0, 0, 0), LETTER_EDGE] + SILVER + EARTH
    small_colors = lambda part: [PAPER] + [tuple(int(a + (b - a) * part) for a, b in zip(PAPER, rgb)) for rgb in (WHITE, SHADE)] + [PAPER] * 13
    table += [PAPER] * (SMALL - len(table)) + small_colors(0)
    for at, new in ((BACKGROUND, data), (MAP, places), (SPRITES, sprites), (COLORS, color_bytes(table)), (FIRST_COLORS, color_bytes(letter_colors)),
                    (SWEEP, color_bytes(letter_colors) * 14), (LAST_COLORS, b"".join(color_bytes(small_colors(min(1, n / 14))) for n in range(20))),
                    *zip((POSTER, POSTER_MAP), pack_poster(rom, t["poster"], t["above"]))):
        image.moves.append((at, image.add(graphics.pack(bytes(new)))))
