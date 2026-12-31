"""config/arabic_pictures.txt: words that the game shows as pictures, in Arabic."""
import os

from . import arabic, graphics, towns
from .script import Mistake

FILE = os.path.join(arabic.HERE, "config", "arabic_pictures.txt")
SIGNS = {".": 0, ":": 1, "o": 2, "#": 3}


# ---- words from the small letters ----
def small(text, letters=None, numbered=False, more=0):
    """-> 8 rows of 0 and 1; numbered: of 0 and the number of the letter, from 1 on as they are read; more: columns between letters that
    are not joined, for strokes that will become wider"""
    letters = letters or arabic.read_tiny()
    number = sum(len(arabic.shaped(word)) for word in text.split())
    rows = [[] for _ in next(iter(letters.values()))]
    for word in reversed(text.split()):
        if rows[0]:
            rows = [r + [0, 0, 0] for r in rows]
        pieces = arabic.shaped(word)
        for (what, form), gap in reversed(list(zip(pieces, arabic.gaps(pieces, len(rows) == 8)))):
            rows = [r + [0] * (gap and gap + more) + [p and (number if numbered else p) for p in l] for r, l in zip(rows, letters[what, form])]
            number -= 1
    ink = [x for x in range(len(rows[0])) if any(r[x] for r in rows)]
    return [r[ink[0]:ink[-1] + 1] for r in rows]


def normal(text, numbered=False, more=0):
    """16 rows, the letters of the texts"""
    return small(text, arabic.letters(), numbered, more)


def saturn(text):
    """Mr. Saturn's handwriting"""
    return small(text, arabic.letters(True))


def low(text):
    """the same with 7 rows: the first two become one"""
    first, second, *rest = small(text)
    return [[a | b for a, b in zip(first, second)]] + rest


def large(text, most):
    """twice as large, with the corners made round. If it is wider than `most`, columns with little ink get one point only"""
    g = small(text)
    out = [[0] * (2 * len(g[0])) for _ in range(16)]
    at = lambda y, x: g[y][x] if 0 <= y < 8 and 0 <= x < len(g[0]) else 0
    for y in range(8):
        for x in range(len(g[0])):
            up, left, right, down, here = at(y - 1, x), at(y, x - 1), at(y, x + 1), at(y + 1, x), g[y][x]
            four = [here] * 4
            if up != down and left != right:
                four = [left if left == up else here, right if up == right else here,
                        left if left == down else here, right if down == right else here]
            out[2 * y][2 * x:2 * x + 2], out[2 * y + 1][2 * x:2 * x + 2] = four[:2], four[2:]
    order = sorted(range(1, len(g[0]) - 1), key=lambda x: (sum(r[x] for r in g), x * 7 % 5))
    narrow = {2 * x for x in order[:max(0, len(out[0]) - most)]}
    return [[p for x, p in enumerate(r) if x not in narrow] for r in out]


# ---- commands that change points; picture: rows of colors ----
def color(s):
    return SIGNS[s] if s in SIGNS else int(s, 16)


def room(place):
    return int(place) if "-" not in place else int(place.split("-")[1]) - int(place.split("-")[0])


def write(picture, rows, place, y, ink, line=None, shadow=None):
    """place: "LEFT-RIGHT" = in the middle between them, or where the word ends at the right.
    If there is no room between them, long strokes become shorter: columns that are like the one before go"""
    width = len(rows[0])
    if "-" in place:
        a, b = map(int, place.split("-"))
        columns = list(zip(*rows))
        same = [x for x in range(1, width) if columns[x] == columns[x - 1] and any(columns[x])]
        if 0 < width - (b - a) <= len(same):
            gone = same[::2] + same[1::2]
            rows = [[p for x, p in enumerate(r) if x not in gone[:width - (b - a)]] for r in rows]
            width = b - a
        x = a + (b - a - width) // 2
        fits = x >= a
    else:
        x = int(place) - width
        fits = x >= 0
    if not fits:
        raise ValueError("the word is %d points wide" % width)
    points = [(y + v, x + u) for v, r in enumerate(rows) for u, p in enumerate(r) if p]
    if line is not None:
        for v, u in points:
            for a in range(max(0, v - 1), min(len(picture), v + 2)):
                for b in range(max(0, u - 1), min(len(picture[0]), u + 2)):
                    picture[a][b] = line
    if shadow is not None:
        for v, u in points:
            picture[v + 1][u + 1] = shadow
    for v, u in points:
        picture[v][u] = ink


def command(picture, words):
    name, w = words[0], words[1:]
    if name == "fill":
        x, y, width, height = map(int, w[:4])
        for r in picture[y:y + height]:
            r[x:x + width] = [color(w[4])] * width
    elif name == "erase":                       # points of these colors become like the nearest other ones
        x0, y0, width, height = map(int, w[:4])
        gone, old = [color(c) for c in w[4:]], [list(r) for r in picture]
        for y in range(y0, y0 + height):
            for x in range(x0, x0 + width):
                if old[y][x] in gone:
                    picture[y][x] = min(((v - y) ** 2 + (u - x) ** 2, c) for v, r in enumerate(old) for u, c in enumerate(r) if c not in gone)[1]
    elif name == "small":
        write(picture, small(" ".join(w[3:])), w[0], int(w[1]), color(w[2]))
    elif name in ("low", "text", "saturn"):
        rows = {"low": low, "text": normal, "saturn": saturn}[name](" ".join(w[3:]))
        write(picture, rows, w[0], int(w[1]), color(w[2]))
    elif name == "lined":
        write(picture, small(" ".join(w[4:])), w[0], int(w[1]), color(w[2]), line=color(w[3]))
    elif name == "large":
        write(picture, large(" ".join(w[4:]), room(w[0])), w[0], int(w[1]), color(w[2]), shadow=color(w[3]))
    else:
        return False
    return True


# ---- tiles ----
def get_tile(data, at, bits):
    return [[sum((data[at + 2 * y + (b & 1) + 16 * (b >> 1)] >> (7 - x) & 1) << b for b in range(bits)) for x in range(8)] for y in range(8)]


def tile_bytes(rows, bits):
    out = bytearray(8 * bits)
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            for b in range(bits):
                out[2 * y + (b & 1) + 16 * (b >> 1)] |= (c >> b & 1) << (7 - x)
    return out


class Block:
    """a packed picture whose tiles are shown one beside the other, 16 in a row"""
    def __init__(self, rom, words):
        self.at, self.bits = int(words[0], 16), int(words[1])
        self.data = bytearray(graphics.unpack(rom, self.at)[0])

    def begin(self, words):
        self.mirrored = "mirrored" in words
        if words[0] == "cells":                 # two tiles high; behind the last one of a row comes the first one of the next
            cells = range(int(words[1], 16), int(words[1], 16) + int(words[2]))
            tiles = [[(c & ~15) * 2 + (c & 15) + 16 * y for c in cells] for y in range(2)]
        else:
            tile, columns, rows = int(words[0], 16), int(words[1]), int(words[2])
            tiles = [[tile + 16 * y + x for x in range(columns)] for y in range(rows)]
        self.places = [[t * 8 * self.bits for t in row] for row in tiles]
        return self.lines()

    def lines(self):
        lines = []
        for row in self.places:
            tiles = [get_tile(self.data, at, self.bits) for at in row]
            lines += [sum((t[y] for t in tiles), []) for y in range(8)]
        return [r[::-1] for r in lines] if self.mirrored else lines

    def end(self, picture):
        for v, row in enumerate(self.places):
            for u, at in enumerate(row):
                rows = [(r[::-1] if self.mirrored else r)[8 * u:8 * u + 8] for r in picture[8 * v:8 * v + 8]]
                self.data[at:at + 8 * self.bits] = tile_bytes(rows, self.bits)


class Sprite(Block):
    """a sprite: not packed, 16 colors, its tiles stand in the ROM row by row"""
    def __init__(self, rom, words):
        self.at, self.bits = int(words[0], 16), 4
        self.columns, self.rows = int(words[1]), int(words[2])
        begin = self.at & 0x3FFFFF
        self.data = bytearray(rom[begin:begin + 32 * self.columns * self.rows])

    def begin(self, words):
        self.mirrored = False
        self.places = [[32 * (self.columns * y + x) for x in range(self.columns)] for y in range(self.rows)]
        return self.lines()


class Screen(Block):
    """a packed picture with a tile map: 32 x 32 tiles. Tiles that nothing else shows are used again"""
    def __init__(self, rom, words):
        super().__init__(rom, words)
        self.map, self.tiles = int(words[2], 16), int(words[3], 16)

    def entry(self, x, y):
        at = self.map + 2 * (32 * y + x)
        return self.data[at] | self.data[at + 1] << 8

    def begin(self, words):
        self.x, self.y, self.w, self.h = map(int, words)
        lines = [[0] * (8 * self.w) for _ in range(8 * self.h)]
        for v in range(8 * self.h):
            for u in range(8 * self.w):
                e = self.entry(self.x + u // 8, self.y + v // 8)
                t = get_tile(self.data, self.tiles + (e & 0x3FF) * 8 * self.bits, self.bits)
                lines[v][u] = t[7 - v % 8 if e & 0x8000 else v % 8][7 - u % 8 if e & 0x4000 else u % 8]
        return lines

    def end(self, picture):
        size = 8 * self.bits
        inside = {(x, y) for x in range(self.x, self.x + self.w) for y in range(self.y, self.y + self.h)}
        used = {self.entry(x, y) & 0x3FF for y in range(32) for x in range(32) if (x, y) not in inside}
        known = {bytes(self.data[self.tiles + t * size:self.tiles + (t + 1) * size]): t for t in used}
        free = [t for t in range((len(self.data) - self.tiles) // size) if t not in used]
        for x, y in sorted(inside):
            u, v = 8 * (x - self.x), 8 * (y - self.y)
            tile = bytes(tile_bytes([r[u:u + 8] for r in picture[v:v + 8]], self.bits))
            if tile not in known:
                if not free:
                    raise ValueError("there are not enough tiles")
                known[tile] = free.pop(0)
                self.data[self.tiles + known[tile] * size:self.tiles + (known[tile] + 1) * size] = tile
            at = self.map + 2 * (32 * y + x)
            self.data[at:at + 2] = (self.entry(x, y) & 0x3C00 | known[tile]).to_bytes(2, "little")


KINDS = {"block": Block, "sprite": Sprite, "screen": Screen}


def pack(image):
    block, picture, blocks, row = None, None, [], 0

    def finish():
        if picture:
            if 0 < row != len(picture):
                raise ValueError("%d lines of points in place of %d above here" % (row, len(picture)))
            block.end(picture)

    with open(FILE, encoding="utf-8") as f:
        for number, line in enumerate(list(f) + ["end"], 1):
            line = towns.fill(line.rstrip("\n"))
            words = line.split()
            if not words or line.startswith("# ") or line == "#":
                continue
            try:
                if words[0] in ("block", "screen", "sprite", "==", "byte", "end"):
                    finish()
                    picture, row = None, 0
                if words[0] in KINDS:
                    block = KINDS[words[0]](image.original, words[1:])
                    blocks.append(block)
                    if words[0] == "sprite":
                        picture = block.begin([])
                elif words[0] == "byte":
                    at, values = int(words[1], 16) & 0x3FFFFF, bytes.fromhex("".join(words[2:]))
                    image.data[at:at + len(values)] = values
                elif words[0] == "==":
                    picture = block.begin(words[1:])
                elif words[0] != "end" and not command(picture, words):
                    if len(line) != len(picture[0]):
                        raise ValueError("%d points in place of %d" % (len(line), len(picture[0])))
                    picture[row] = [color(c) for c in line]
                    row += 1
            except (ValueError, IndexError, KeyError, TypeError, AttributeError) as e:
                raise Mistake("%s, line %d: %s" % (os.path.relpath(FILE, arabic.HERE), number, e))
    for b in blocks:
        if isinstance(b, Sprite):
            image.data[b.at & 0x3FFFFF:(b.at & 0x3FFFFF) + len(b.data)] = b.data
            continue
        image.moves.append((b.at, image.add(graphics.pack(bytes(b.data)))))
