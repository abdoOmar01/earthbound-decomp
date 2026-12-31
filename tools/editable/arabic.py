"""The Arabic version: letters.

A text holds plain letters, one byte each: Latin letters, digits and signs as in the English font ($50-$AF), Arabic ones
from $B0 on. src/arabic.c joins them and prints from right to left, with the pictures made here from
config/arabic_font.txt.
"""
import functools
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONT = os.path.join(HERE, "config", "arabic_font.txt")
SATURN_FONT = os.path.join(HERE, "config", "arabic_saturn.txt")
TINY_FONT = os.path.join(HERE, "config", "arabic_tiny.txt")
FORMS = ["alone", "last", "first", "middle"]
HEIGHT = 16
FIRST = 0xB0

# letter: shape alone and last, shape first and middle (None: it never joins the next one), mark, line of the mark, below?
LETTERS = [
    ("ا", "alef", None, None), ("أ", "alef", None, ("hamza", -4)), ("إ", "alef", None, ("hamza", 12)), ("آ", "alef", None, ("madda", -3)),
    ("ء", "hamza", None, None), ("ؤ", "waw", None, ("hamza", -4)), ("ئ", "yeh", "tooth", ("hamza", -4)),
    ("ب", "beh", "tooth", ("one", 12)), ("ة", "heh", None, ("two", -2)), ("ت", "beh", "tooth", ("two", -2)), ("ث", "beh", "tooth", ("three", -3)),
    ("ج", "jeem", "jeem", ("one", "inside")), ("ح", "jeem", "jeem", None), ("خ", "jeem", "jeem", ("one", -2)),
    ("د", "dal", None, None), ("ذ", "dal", None, ("one", -2)), ("ر", "reh", None, None), ("ز", "reh", None, ("one", -2)),
    ("س", "seen", "seen", None), ("ش", "seen", "seen", ("three", -3)), ("ص", "sad", "sad", None), ("ض", "sad", "sad", ("one", -2)),
    ("ط", "tah", "tah", None), ("ظ", "tah", "tah", ("one", "loop")), ("ع", "ain", "ain", None), ("غ", "ain", "ain", ("one", -2)),
    ("ف", "feh", "feh", ("one", -2)), ("ق", "qaf", "feh", ("two", -2)), ("ك", "kaf", "kaf", None), ("ل", "lam", "lam", None),
    ("م", "meem", "meem", None), ("ن", "noon", "tooth", ("one", "noon")), ("ه", "heh", "heh", None), ("و", "waw", None, None),
    ("ى", "yeh", None, None), ("ي", "yeh", "tooth", ("two", "yeh"))]
SIGNS = {"،": "comma", "؛": "semicolon", "؟": "question", "ـ": "line"}
CODES = {l[0]: FIRST + i for i, l in enumerate(LETTERS)}
CODES.update({s: FIRST + len(LETTERS) + i for i, s in enumerate(SIGNS)})
LAM_ALEFS = ["ا", "أ", "إ", "آ"]                # behind a lam they have one picture together


def read_shapes(font=FONT, places=None):
    """-> {name: (first line, rows of text)}; places gets {name: [column of the marks, their line]}, if there is something"""
    out, name = {}, None
    with open(font, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            line = line.rstrip("\n")
            if name and re.fullmatch(r"[.#]+", line):
                out[name][1].append(line)
            elif line.strip("# ") and not line.startswith("# "):
                m = re.fullmatch(r"([a-z-]+) (\d+)((?: \d+){0,2})" if places is not None else r"([a-z-]+) (\d+)()", line)
                if not m:
                    if line == "#":
                        continue
                    raise ValueError("%s, line %d: cannot read %r" % (font, number, line))
                name = m[1]
                out[name] = (int(m[2]), [])
                if m[3]:
                    places[name] = [int(n) for n in m[3].split()]
    for n, (top, rows) in out.items():
        if len({len(r) for r in rows}) != 1 or top + len(rows) > HEIGHT:
            raise ValueError("%s: the lines of %s do not fit" % (font, n))
    return out


def picture(shapes, name, mark=None):
    """-> HEIGHT rows of 0 and 1, all as wide"""
    top, rows = shapes[name]
    width = len(rows[0])
    g = [[0] * width for _ in range(HEIGHT)]
    for y, r in enumerate(rows):
        g[top + y] = [int(c == "#") for c in r]
    if mark:
        kind, where = mark
        dots = shapes[kind][1]
        w = len(dots[0])
        shape, form = name.rsplit("-", 1)
        ink = [x for x in range(width) if any(g[y][x] for y in range(HEIGHT))]
        joined = form in ("last", "middle")
        middle = (ink[0] + ink[-1] - joined + 1) / 2
        line = where
        if shape == "tooth":                            # above or below the tooth
            middle = 2.5
        if where == "inside":
            line, middle = (11, 4.5) if form in ("alone", "last") else (12, 3.5)
        elif where == "loop":
            line, middle = 5, ink[-1] - joined - 1.5
        elif where == "noon":
            line, middle = (8, 3.5) if form in ("alone", "last") else (6, 2.5)
        elif where == "yeh":
            line, middle = (14, 3.5) if form in ("alone", "last") else (12, 2.5)
        elif where < 0:
            if shape in ("sad", "feh", "qaf"):
                middle = ink[-1] - joined - 1 + (shape == "sad") * -0.5
            if shape == "seen":
                middle = ink[-1] - joined - 1.5
            if shape == "lamalef":
                middle = ink[0] + 1
            if shape == "alef":
                middle = 0.5
            column = range(max(0, int(middle - w / 2)), min(width, int(middle - w / 2) + w))
            first = min((y for y in range(HEIGHT) for x in column if g[y][x]), default=top)
            if shape in ("reh", "dal"):                 # these lean to the side: the dot stands above the whole letter
                first, middle = top, middle + (shape == "reh")
            line = max(0, first + where)
        elif shape in ("alef", "lamalef"):
            line, middle = 12, (1 if shape == "alef" else 2)
        left = round(middle - w / 2)
        before, behind = max(0, -left), max(0, left + w - width)
        if before or behind:                            # the letter becomes wider; where it joins, the line goes on
            for y, r in enumerate(g):
                g[y] = [r[0] if form in ("first", "middle") else 0] * before + r + [r[-1] if joined and y == 10 else 0] * behind
        left += before
        for y, r in enumerate(dots):
            for x, c in enumerate(r):
                if c == "#":
                    g[line + y][left + x] = 1
    return g


def saturn_picture(places, shapes, name, mark=None):
    """the same for Mr. Saturn: his rings are larger, and the file says where they are"""
    if mark and mark[0] in ("hamza", "madda") and mark[1] < 0:
        name = re.sub("^(alef|lamalef)-", r"\1short-", name)
    top, rows = shapes[name]
    g = [[0] * len(rows[0]) for _ in range(top)] + [[int(c == "#") for c in r] for r in rows]
    g += [[0] * len(rows[0]) for _ in range(HEIGHT - len(g))]
    if not mark:
        return g
    kind, where = mark
    dots = shapes[kind][1]
    column, *line = places[name]
    above = where in ("inside", "noon", "loop") or where != "yeh" and where < 0
    if name.startswith("jeem") and where == "inside" and not line:
        above = False
    if line and (where in ("inside", "noon", "loop") or "short" in name):
        line = line[0]
    elif above:
        line = max(0, top - 1 - len(dots))
    else:
        line = min(HEIGHT - len(dots), max(12, top + len(rows) + 1))
    left = column - len(dots[0]) // 2
    before, behind = max(0, -left), max(0, left + len(dots[0]) - len(g[0]))
    form = name.rsplit("-", 1)[1]
    g = [r[:1] * before * (form in ("first", "middle")) + [0] * before * (form not in ("first", "middle")) + r
         + [r[-1] if form in ("last", "middle") and y == 10 else 0] * behind for y, r in enumerate(g)]
    for y, r in enumerate(dots):
        for x, c in enumerate(r):
            if c == "#":
                g[line + y][left + before + x] = 1
    return g


def letters(saturn=False):
    """-> {(letter, form): picture}; the lam-alefs are called "لا" and so on"""
    places, out = {}, {}
    shapes = read_shapes(SATURN_FONT, places) if saturn else read_shapes()
    picture = functools.partial(saturn_picture, places) if saturn else globals()["picture"]
    for letter, end, begin, mark in LETTERS:
        for form in FORMS:
            shape = end if form in ("alone", "last") else begin
            if shape and (letter != "ء" or form == "alone"):
                out[letter, form] = picture(shapes, "%s-%s" % (shape, form), mark)
        if letter in LAM_ALEFS:
            for form in ("alone", "last"):
                out["ل" + letter, form] = picture(shapes, "lamalef-" + form, mark)
    for sign, shape in SIGNS.items():
        for form in FORMS if sign == "ـ" else FORMS[:1]:
            out[sign, form] = picture(shapes, shape)
    return out




def read_tiny():
    """-> {(letter, form): 8 rows}"""
    out, name = {}, None
    with open(TINY_FONT, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if re.fullmatch(r"[.#]+", line) and name:
                out[name].append([int(c == "#") for c in line])
            elif line and not line.startswith("# "):
                name = tuple(line.split("-"))
                out[name] = []
    return out


def c_source():
    """the letters for src/arabic.c. A row has its leftmost pixel in the highest bit"""
    out = ['/* Made by tools/editable/arabic.py from config/arabic_font.txt, arabic_saturn.txt and arabic_tiny.txt */\n#include "texts.h"\n']
    for name, pictures, height in (("arabic_pictures", letters(), HEIGHT), ("arabic_saturn", letters(True), HEIGHT), ("arabic_tiny", read_tiny(), 8)):
        numbers = {k: i + 1 for i, k in enumerate(pictures)}
        out.append("const arabic_picture_t %s[] = {\n    {0},\n" % name)
        for (letter, form), rows in pictures.items():
            bits = ["0x%04X" % (int("".join(map(str, r)), 2) << (16 - len(r))) for r in rows[:height]]
            out.append("    {%d, {%s}},\n" % (len(rows[0]), ", ".join(bits)))
        out.append("};\nconst uint8_t %s_forms[][4] = {\n" % name)
        rows = [c for c, *_ in LETTERS] + list(SIGNS) + ["ل" + a for a in LAM_ALEFS]
        for letter in rows:
            out.append("    {%s},\n" % ", ".join(str(numbers.get((letter, f), 0)) for f in FORMS))
        out.append("};\n")
    return "".join(out)


JOINS_NEXT = {l[0] for l in LETTERS if l[2]} | {"ـ"}


def gaps(pieces, small=False):
    """empty columns behind each piece of shaped(), as in src/arabic.c: none where it joins the next, and one where it does not;
    but two beside an alef or a lam, uprights that look crowded otherwise. small: the letters of 8 lines, without room for that"""
    out = []
    for i, (what, form) in enumerate(pieces):
        after = pieces[i + 1][0][0] if i + 1 < len(pieces) else " "
        upright = not small and after in CODES and (what[-1] in LAM_ALEFS or after in LAM_ALEFS + ["ل"])
        out.append(0 if form in ("first", "middle") else 1 + upright)
    return out


def shaped(text):
    """[(what, form)] of a text, as src/arabic.c does it, for tests and pictures"""
    out, k = [], 0
    joined = lambda c: c in CODES and c not in "،؛؟ء"
    while k < len(text):
        c = text[k]
        before = k > 0 and text[k - 1] in JOINS_NEXT and joined(c)
        if c == "ل" and text[k + 1:k + 2] in LAM_ALEFS:
            out.append((text[k:k + 2], "last" if before else "alone"))
            k += 2
            continue
        behind = c in JOINS_NEXT and k + 1 < len(text) and joined(text[k + 1])
        out.append((c, FORMS[before + 2 * behind]))
        k += 1
    return out
