"""The letters as pictures: assets/fonts/*.png, 16 letters in a row, in the order of ASCII from the space on.

White is the letter, black its place, blue is behind it: where the black ends is its width. In the game a letter is
followed by one more empty pixel."""
import io

from PIL import Image

NAMES = ["normal", "saturn", "battle", "tiny", "large"]
TABLE, COUNT, ROW = 0x3F054, 96, 16
COLORS = [(0, 0, 0), (255, 255, 255), (48, 64, 160)]


def font(rom, n):
    """-> offsets of widths and pictures, width of the room for a letter, height"""
    at = TABLE + 12 * n
    word = lambda a: rom[a] | rom[a + 1] << 8
    size, height = word(at + 8), word(at + 10)
    return word(at) | (rom[at + 2] & 0x3F) << 16, word(at + 4) | (rom[at + 6] & 0x3F) << 16, size * 8 // height, height


def unpack(rom, n):
    """-> a PNG file"""
    widths, pictures, w, h = font(rom, n)
    im = Image.new("P", (ROW * (w + 1), COUNT // ROW * (h + 1)), 2)
    im.putpalette([v for c in COLORS for v in c])
    for c in range(COUNT):
        x0, y0 = c % ROW * (w + 1), c // ROW * (h + 1)
        for y in range(h):
            for x in range(w):
                ink = rom[pictures + c * w * h // 8 + x // 8 * h + y] >> (7 - x % 8) & 1
                # some letters have ink behind their width
                im.putpixel((x0 + x, y0 + y), 1 if ink else 2 if x >= rom[widths + c] else 0)
    out = io.BytesIO()
    im.save(out, "PNG", optimize=True)
    return out.getvalue()


def pack(image, data, n, mistake):
    rom = image.original
    widths, pictures, w, h = font(rom, n)
    im = Image.open(io.BytesIO(data)).convert("RGB")
    if im.size != (ROW * (w + 1), COUNT // ROW * (h + 1)):
        raise mistake("fonts/%s.png has the wrong size" % NAMES[n])
    for c in range(COUNT):
        x0, y0 = c % ROW * (w + 1), c // ROW * (h + 1)
        cell = [[im.getpixel((x0 + x, y0 + y)) for x in range(w)] for y in range(h)]
        if any(p not in COLORS for row in cell for p in row):
            raise mistake("fonts/%s.png: letter %d has a color that is not white, black or blue" % (NAMES[n], c))
        for y in range(h):
            for b in range(w // 8):
                image.data[pictures + c * w * h // 8 + b * h + y] = sum((cell[y][8 * b + i] == COLORS[1]) << (7 - i) for i in range(8))
        columns = [x for x in range(w) if any(row[x] == COLORS[0] for row in cell)]
        width = columns[-1] + 1 if columns else 0
        if width != rom[widths + c] and unpack_cell(rom, n, c) != cell:         # a full column says nothing about the width
            image.data[widths + c] = width


def unpack_cell(rom, n, c):
    im = Image.open(io.BytesIO(unpack(rom, n))).convert("RGB")
    _, _, w, h = font(rom, n)
    x0, y0 = c % ROW * (w + 1), c // ROW * (h + 1)
    return [[im.getpixel((x0 + x, y0 + y)) for x in range(w)] for y in range(h)]
