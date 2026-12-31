"""config/arabic_pictures.txt: words that the game shows as pictures, in Arabic."""
import os

from . import graphics
from .arabic import HERE
from .script import Mistake

FILE = os.path.join(HERE, "config", "arabic_pictures.txt")
SIGNS = {".": 0, ":": 1, "o": 2, "#": 3}


def read():
    """-> {address: (bits, [(tile, columns, rows, mirrored, lines)])}, [(address, bytes)]"""
    blocks, single, bits, pictures = {}, [], 0, None
    with open(FILE, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            line = line.rstrip("\n")
            words = line.split()
            try:
                if not words or (line.startswith("# ") or line == "#"):
                    continue
                if words[0] == "block":
                    bits, pictures = int(words[2]), []
                    blocks[int(words[1], 16)] = bits, pictures
                elif words[0] == "byte":
                    single.append((int(words[1], 16) & 0x3FFFFF, bytes.fromhex("".join(words[2:]))))
                elif words[0] == "==":
                    pictures.append((int(words[1], 16), int(words[2]), int(words[3]), "mirrored" in words[4:], []))
                else:
                    pictures[-1][4].append([None if c == " " else SIGNS[c] if c in SIGNS and bits == 2 else int(c, 16) for c in line])
            except (ValueError, IndexError, KeyError, TypeError, AttributeError):
                raise Mistake("%s, line %d: cannot read %r" % (FILE, number, line))
    for at, (_, pictures) in blocks.items():
        for tile, columns, rows, _, lines in pictures:
            if len(lines) != 8 * rows or any(len(r) != 8 * columns for r in lines):
                raise Mistake("%s: the picture at %X in block %06X is not %d x %d points large" % (FILE, tile, at, 8 * columns, 8 * rows))
    return blocks, single


def put(data, bits, tile, columns, rows, mirrored, lines):
    """data: a block; the points go into it"""
    for y, line in enumerate(lines):
        for x, color in enumerate(reversed(line) if mirrored else line):
            if color is None:
                continue
            at = (tile + y // 8 * 16 + x // 8) * 8 * bits + 2 * (y % 8)
            for b in range(bits):
                place, bit = at + (b & 1) + 16 * (b >> 1), 0x80 >> x % 8
                data[place] = data[place] & ~bit | (bit if color >> b & 1 else 0)


def pack(image):
    blocks, single = read()
    for at, (bits, pictures) in blocks.items():
        data = bytearray(graphics.unpack(image.original, at)[0])
        for p in pictures:
            put(data, bits, *p)
        image.moves.append((at, image.add(graphics.pack(bytes(data)))))
    for at, values in single:
        image.data[at:at + len(values)] = values
