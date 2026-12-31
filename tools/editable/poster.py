"""config/poster.txt: the sides of the poster before the title, for the wide picture. The game has it as a picture of 256 colors with
256 x 224 points; both versions of the game get the sides, as a table for runtime/wide.c."""
import os

import rom as roms

from . import graphics
from .script import Mistake

FILE = os.path.join(roms.ROOT, "config", "poster.txt")
POSTER, POSTER_MAP = 0xE15B33, 0xE155D3
SIDE, WIDTH, HEIGHT = 88, 256, 226              # two more lines: the screen begins at the second one
SKY, EDGE, BLACK = 0x0F, 0x3C, 0x3F
MIDDLE = (WIDTH - 1) / 2


def upper_edge(x):
    """the round edge of the sky"""
    return 51 - 11 * ((x - MIDDLE) / MIDDLE) ** 2


def lower_edge(x):
    return 197.5 + 11 * ((x - MIDDLE) / MIDDLE) ** 2


def sides(rom):
    """-> HEIGHT rows of the colors at the left, then those at the right"""
    from .arabic_title import unpack_screen
    picture = unpack_screen(rom, POSTER, POSTER_MAP)
    out = [{x: SKY for x in (*range(-SIDE, 0), *range(WIDTH, WIDTH + SIDE))} for _ in range(HEIGHT)]

    def put(x, y, color):
        if color != SKY and 0 <= y < HEIGHT and x in out[y]:
            out[y][x] = color

    with open(FILE, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            words = line.split()
            if not words or words[0] == "#":
                continue
            try:
                x, y, w, h, to_x, to_y, *size = map(int, words[1:])
                width, height = size or (w, h)
                if x < 0 or y < 0 or x + w > WIDTH or y + h > HEIGHT:
                    raise ValueError("outside the picture")
                for v in range(height):
                    for u in range(width):
                        if words[0] == "again":
                            put(to_x + u, to_y + v, picture[y + v % h][x + u % w])
                        elif words[0] == "copy":
                            put(to_x + u, to_y + v, picture[y + v * h // height][x + u * w // width])
                        else:
                            raise ValueError("copy or again")
            except ValueError as e:
                raise Mistake("config/poster.txt, line %d: %s" % (number, e))
    for y, row in enumerate(out):
        for x in row:
            upper, lower = round(upper_edge(x)), round(lower_edge(x))
            if y < upper or y > lower:
                row[x] = BLACK
            elif y == upper:
                row[x] = EDGE
    return [[row[x] for x in sorted(row)] for row in out]


def c_source(image):
    data = graphics.unpack(image.data, dict(image.moves).get(POSTER_MAP, POSTER_MAP))[0]        # as this version of the game has it
    numbers = lambda values: ",".join(map(str, values))
    return ("/* config/poster.txt */\n#include \"wide.h\"\nconst uint16_t poster_map[1024] = {%s};\nconst uint8_t poster_sides[%d][2 * POSTER_SIDE] = {\n%s};\n"
            % (numbers(data[i] | data[i + 1] << 8 for i in range(0, 2048, 2)), HEIGHT, "".join("{%s},\n" % numbers(r) for r in sides(image.original))))
