"""Icon of the exe: Ness, from the ROM.  icon.py OUT.ico ROM

Like the ROM, the icon must not be shared or committed. The pictures of people are described in docs/notes.md.
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from editable.arabic_pictures import get_tile  # noqa: E402

GROUPS, NESS, HEADER = 0xEF133F, 1, 9           # a group: 9 bytes, then the places of its pictures; the last bit = mirrored
FROM_FRONT = 5
PALETTES = 0xC30000                             # 32 bytes each
SIDE = 16                                       # pixels; his head and shoulders
SIZES = 16, 20, 24, 32, 40, 48, 64, 128, 256
AS_PNG = 256                                    # Windows wants bitmaps for the smaller ones


def word(rom, at):
    return rom[at & 0x3FFFFF] | rom[(at & 0x3FFFFF) + 1] << 8


def ness(rom):
    """-> SIDE rows of SIDE colors, None = transparent"""
    group = word(rom, GROUPS + 4 * NESS) | rom[(GROUPS + 4 * NESS + 2) & 0x3FFFFF] << 16
    header = rom[group & 0x3FFFFF:(group & 0x3FFFFF) + HEADER]
    colors = PALETTES + 32 * (header[3] >> 1 & 7)
    at = word(rom, group + HEADER + 2 * FROM_FRONT)
    tiles, mirrored = (header[8] << 16 | at & 0xFFF0) & 0x3FFFFF, at & 1
    out = [[None] * SIDE for _ in range(SIDE)]
    for n in range(4):
        for y, row in enumerate(get_tile(rom, tiles + 32 * n, 4)):
            for x, c in enumerate(row):
                if c:
                    rgb = word(rom, colors + 2 * c)
                    x0 = n % 2 * 8 + x
                    out[n // 2 * 8 + y][SIDE - 1 - x0 if mirrored else x0] = tuple((rgb >> s & 31) * 255 // 31 for s in (0, 5, 10))
    return out


def shares(size):
    """for each new pixel: which old ones it covers, and how much of them"""
    out = []
    for i in range(size):
        a, b = i * SIDE / size, (i + 1) * SIDE / size
        out.append([(n, min(b, n + 1) - max(a, n)) for n in range(SIDE) if min(b, n + 1) - max(a, n) > 1e-9])
    return out


def scale(picture, size):
    """-> rows of (red, green, blue, alpha)"""
    parts = shares(size)
    whole = (SIDE / size) ** 2
    out = []
    for rows in parts:
        line = []
        for columns in parts:
            seen, total = 0, [0, 0, 0]
            for y, h in rows:
                for x, w in columns:
                    if picture[y][x]:
                        seen += w * h
                        total = [t + c * w * h for t, c in zip(total, picture[y][x])]
            line.append(tuple(round(t / seen) for t in total) + (round(255 * seen / whole),) if seen else (0, 0, 0, 0))
        out.append(line)
    return out


def png(rows):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    n = len(rows)
    data = b"".join(b"\0" + b"".join(map(bytes, row)) for row in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(data, 9)) + chunk(b"IEND", b""))


def bitmap(rows):
    """from the bottom up, then a mask with 1 bit per pixel for programs that don't know alpha"""
    n = len(rows)
    colors = b"".join(bytes((b, g, r, a)) for row in reversed(rows) for r, g, b, a in row)
    width = (n + 31) // 32 * 32
    mask = b"".join(int("".join("0" if p[3] >= 128 else "1" for p in row).ljust(width, "0"), 2).to_bytes(width // 8, "big")
                    for row in reversed(rows))
    return struct.pack("<IiiHHIIiiII", 40, n, 2 * n, 1, 32, 0, len(colors) + len(mask), 0, 0, 0, 0) + colors + mask


def icon(picture):
    images = [(png if n == AS_PNG else bitmap)(scale(picture, n)) for n in SIZES]
    out, at = struct.pack("<HHH", 0, 1, len(SIZES)), 6 + 16 * len(SIZES)
    for n, image in zip(SIZES, images):
        out += struct.pack("<BBBBHHII", n & 255, n & 255, 0, 0, 1, 32, len(image), at)     # 0 = 256
        at += len(image)
    return out + b"".join(images)


def main(args):
    if len(args) != 2:
        raise SystemExit(__doc__)
    with open(args[1], "rb") as f:
        rom = f.read()
    with open(args[0], "wb") as f:
        f.write(icon(ness(rom)))


if __name__ == "__main__":
    main(sys.argv[1:])
