"""The game's texts as files, and back.

    python tools/assets.py unpack           writes assets/ (nothing that is there already is replaced)
    python tools/assets.py check            the unchanged files must give the same ROM, byte for byte
    python tools/assets.py build FOLDER [--language ar]
                                            writes FOLDER/game.sfc and FOLDER/texts.c; CMake does this

assets/script/C5.txt ... what people say, see tools/editable/script.py
assets/fonts/*.png       the letters, see tools/editable/fonts.py
assets/names.txt         names of things, menus and other short texts, see tools/editable/names.py

Without assets/ the game is built from the ROM alone. A changed text goes into the fourth megabyte of the ROM, which
the original does not have, so it may be longer. Names stay in their place: their length is limited.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rom as roms  # noqa: E402
from editable import names, script  # noqa: E402

ASSETS = os.path.join(roms.ROOT, "assets")
FREE = 0x300000, 0x3F0000                       # the last 64 KB are for runtime/testing.c


class Image:
    """the ROM that is being made"""
    def __init__(self, rom):
        self.original, self.data, self.room, self.moves, self.choices = rom, bytearray(rom), FREE[0], [], []
        self.extra = ""                         # more C source

    def reserve(self, size):
        """what is added next must not go over the end of a bank: the game counts with 16 bits"""
        if (self.room & 0xFFFF) + size > 0x10000:
            self.room = (self.room | 0xFFFF) + 1

    def add(self, data):
        """-> address in the fourth megabyte"""
        self.reserve(len(data))
        if self.room + len(data) > FREE[1]:
            raise SystemExit("The changed texts do not fit into the fourth megabyte")
        if len(self.data) < 0x400000:
            self.data += self.original[0x200000:]
        at = self.room
        self.data[at:at + len(data)] = data
        self.room += len(data)
        return at | 0xC00000

    def move(self, begin, end, data):
        """data is read in place of what stands from begin to end (offsets)"""
        at = self.add(data + b"\x02")           # never read, but a text should end
        self.moves += [(begin | 0xC00000, at), (at + len(data), end | 0xC00000)]

    def table(self):
        moves, choices = sorted(self.moves), sorted(self.choices)
        return ('/* Made by tools/assets.py: where changed texts are, and where the script goes on behind them */\n#include "texts.h"\n'
                "const text_move_t text_moves[] = {\n%s    {0, 0}\n};\nconst int text_move_count = %d;\n"
                "const uint32_t text_choices[] = {%s0};\nconst int text_choice_count = %d;\n"
                % ("".join("    {0x%06X, 0x%06X},\n" % m for m in moves), len(moves), "".join("0x%06X, " % c for c in choices), len(choices)))


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        print("kept:", os.path.relpath(path, roms.ROOT))
        return
    with open(path, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode())


def read(path):
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        data = f.read()
    return data if path.endswith(".png") else data.decode().replace("\r\n", "\n")


def files(rom):
    """{path below assets/: text, or a picture as bytes}"""
    from editable import fonts
    s = script.Script(rom)
    out = {os.path.join("script", n + ".txt"): t for n, t in script.unpack(s).items()}
    out["names.txt"] = names.unpack(rom)
    for i, n in enumerate(fonts.NAMES):
        out[os.path.join("fonts", n + ".png")] = fonts.unpack(rom, i)
    return out


def pack(rom, texts):
    """texts: as from files(), some may be missing"""
    image = Image(rom)
    s = script.Script(rom)
    for path, text in sorted(texts.items()):
        if path == "names.txt":
            names.pack(image, text, path)
        elif path.endswith(".png"):
            from editable import fonts          # needs Pillow, which building without assets/ does not
            fonts.pack(image, text, fonts.NAMES.index(os.path.basename(path)[:-4]), script.Mistake)
        else:
            script.pack(image, s, text, path)
    return image


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["unpack", "check", "build"])
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--move-all", action="store_true", help="for a test: every text goes into the fourth megabyte, unchanged")
    ap.add_argument("--language", default="en", choices=["en", "ar"])
    args = ap.parse_args()
    rom = roms.load()
    if args.what == "unpack":
        for path, text in files(rom).items():
            write(os.path.join(ASSETS, path), text)
        return
    if args.what == "check":
        image = pack(rom, files(rom))
        if image.data != rom or image.moves:
            raise SystemExit("DIFFERENT: %d texts moved" % (len(image.moves) // 2))
        print("the same ROM")
        return
    if args.language == "ar":
        from editable import translation
        image = translation.pack(rom)
    else:
        texts = {}
        for folder, _, found in os.walk(ASSETS):
            for name in found:
                if name.endswith((".txt", ".png")):
                    path = os.path.join(folder, name)
                    texts[os.path.relpath(path, ASSETS)] = read(path)
        image = pack(rom, texts)
        if args.move_all:
            s = script.Script(rom)
            for a, b in s.messages():
                image.move(a, b, script.plain(s, a, b))
    from editable import poster
    image.extra += poster.c_source(image)
    os.makedirs(args.folder, exist_ok=True)
    for name, data in (("game.sfc", bytes(image.data)), ("texts.c", (image.table() + image.extra).encode())):
        path = os.path.join(args.folder, name)
        if not os.path.exists(path) or open(path, "rb").read() != data:
            with open(path, "wb") as f:
                f.write(data)
    if image.moves:
        print("%d changed texts, %d KB" % (sum(m[0] < 0xF00000 for m in image.moves), (image.room - FREE[0]) // 1024))


if __name__ == "__main__":
    try:
        main()
    except script.Mistake as e:
        raise SystemExit(str(e))
