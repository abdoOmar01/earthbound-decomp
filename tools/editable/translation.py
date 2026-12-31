"""The Arabic version: translation/ar/, laid over the game by tools/assets.py build --language ar.

script/*.txt    What people say. One line for each message:

                    C51BC0 عذرًا، لا يبدو أن معك ما يكفي من المال.

                The address is that of the English message. " / " stands between paragraphs; there must be as many as in the
                original, whose bullets, pauses and waits are put there again. Lines are broken by the game.
                  {1} to {4}, {0}   names of the heroes, and of the one the text is about
                  {i} {n} {N} {A} {T} {me}   an item, a number, the amount, attacker, target, the player's name
                  {boat 0}          any other command as in assets/script; a missing one is reported
                  {A:he/she}        depends on the attacker ({T: the target, {who: the hero {0})
                  {N:1/2/3-10/more} depends on the amount ({n: the number); a fifth word is for 100, 101, 200...
                  {$}               the number with the right word for dollars
                  ~                 the next pause of the original, | a new line
                A line "ADDRESS = text" is taken as it is written, with \\n for a new line.
credits.txt     the headings of the staff at the end; the names of people stay as they are
names.txt       as assets/names.txt, but it may leave out what never appears
story.txt       texts over the picture and on a wall, line by line; . is an empty line
towns.txt       the names of the towns, which all the other files write as {onett}, see towns.py
feminine.txt    names of enemies that are feminine, one in each line

All texts must be there, see tools/arabiccheck.py. Pictures are in config/arabic_*.txt. #  begins a comment."""
import os
import re

from . import arabic, arabic_pictures, arabic_signs, arabic_title, names, script, towns
from . import commands as C
from .script import ENGLISH, HERE, Mistake

FOLDER = os.path.join(HERE, "translation", "ar")
SHORT = {"0": "member 00", "1": "member 01", "2": "member 02", "3": "member 03", "4": "member 04", "i": "item 00", "n": "number 00 00 00 00",
         "N": "amount", "A": "attacker", "T": "target", "me": "value 08"}
LONG = {v: k for k, v in SHORT.items()}
WHO, COUNT = {"A": 0, "T": 1, "who": 2}, {"N": 0, "n": 1}
JUMP_CODE, WHO_CODE, COUNT_CODE = 0x23, 0x24, 0x25      # src/arabic.c
BREAKS = r"(?:\{(?:ask|wait|prompt|erase|newline|pause [0-9A-F]+)\}|\n *|@)"
STRONG = re.compile(r"\{(?:ask|wait|prompt|erase|newline)\}|@|\n\n")
TOKEN = re.compile(r"\{([^{}:]*)\}")
CHOICE = re.compile(r"\{(\w+):([^{}]*)\}")

# column, row, width, height of windows (at $C3:E250): two that need more room, and those for the names. The picture is mirrored, so these are
# moved to where they stand in the original: beside the people, not in front of them
WINDOWS = {0x00: (1, 1, 14, 8), 0x03: (0, 1, 8, 10), 0x1A: (19, 4, 8, 4), 0x1B: (2, 4, 17, 4), 0x1D: (18, 3, 7, 4), 0x1E: (18, 7, 7, 4), 0x1F: (18, 11, 7, 4),
           0x20: (18, 15, 7, 4), 0x21: (4, 3, 8, 4), 0x22: (4, 7, 13, 6), 0x23: (4, 13, 13, 6)}

LETTERS = {v: k for k, v in ENGLISH.items() if not v.isalpha() or v in "αβγΣΩ" or v.isascii()}
LETTERS.update(arabic.CODES)
LETTERS.update({"•": 0x2F, "“": 0x52, "”": 0x52, "«": 0x52, "»": 0x52, "…": None, "–": LETTERS["-"], "—": LETTERS["-"]})


def split(text):
    """-> (what stands before, [paragraph], [what stands behind each], [pauses inside of them])"""
    parts = re.split("(%s+)" % BREAKS, text)
    first, out, seps, pauses = "", [""], [], []
    for i, p in enumerate(parts):
        if i % 2 == 0:
            out[-1] += p
        elif not out[-1].strip() and len(out) == 1:
            first += p
        elif STRONG.search(p) or i == len(parts) - 2 and not parts[-1]:
            seps.append(p)
            out.append("")
        else:
            for q in re.findall(BREAKS, p):
                out[-1] += "~" if q[0] == "{" else " " if q[1:] else "|"
                if q[0] == "{":
                    pauses.append(q)
    if out[-1].strip() or not seps:
        seps.append("")
    else:
        out.pop()
    return first, [re.sub(" +", " ", p).strip() for p in out], seps, pauses


def shorten(text):
    return TOKEN.sub(lambda m: "{%s}" % LONG.get(m[1], m[1]), text)


def show(text):
    """a message in one line, as in the files here"""
    return shorten(" / ".join(split(text)[1]))


DOLLARS = "{n} {n:دولار/دولار/دولارات/دولارا/دولار}"


def lengthen(text):
    text = text.replace("{$}", DOLLARS)
    text = re.sub("([%s])(?=[0-9A-Za-z$]|\\{(?:[0-4inNAT]|me|item [0-9A-F]+)\\})" % "".join(sorted(arabic.JOINS_NEXT)), r"\1ـ", text)
    return TOKEN.sub(lambda m: "{%s}" % SHORT.get(m[1], m[1]), text)


def with_breaks(words, original, where):
    first, old, seps, pauses = split(original)
    new = [p.strip() for p in words.split(" / ")]
    if len(new) != len(old):
        raise Mistake("%s: %d paragraphs instead of %d: %s" % (where, len(new), len(old), " / ".join(old)[:300]))
    out, pauses = first, iter(pauses)
    for n, sep in zip(new, seps):
        out += re.sub("~", lambda m: next(pauses, "{pause 0F}"), n) + sep
    # some sentences are put together from several messages: the spaces between them stay
    if original.endswith(" ") and new[-1]:
        out += " "
    if original.startswith(" ") and new[0] and new[0][0] not in ".،!؟:؛":
        out = first + " " + out[len(first):]
    return lengthen(out).replace("|", "\n")


def without_marks(text):
    """vowel marks may stand in the files, but there are none in the game"""
    return re.sub("[\u064b-\u0652\u0670]", "", text)


def encode(text, image, where):
    """bytes; words to choose from are put elsewhere, and end with a jump back, which is filled in later: -> [(place of the choice, where in it the address belongs, words, end of the choice)]"""
    text = text.replace("…", "...")
    text = without_marks(text)
    m = CHOICE.search(text)
    if not m:
        try:
            return script.encode(text, LETTERS), []
        except (ValueError, KeyError) as e:
            raise Mistake("%s: %s" % (where, e))
    before, _ = encode(text[:m.start()], image, where)
    behind, later = encode(text[m.end():], image, where)
    forms = m[2].split("/")
    if m[1] in WHO and len(forms) == 2:
        code = bytes([WHO_CODE, WHO[m[1]]])
    elif m[1] in COUNT and len(forms) in (4, 5):
        code = bytes([COUNT_CODE, COUNT[m[1]] | (len(forms) == 5) << 7])
    else:
        raise Mistake("%s: cannot read %s" % (where, m[0]))
    at = len(before)
    size = at + 2 + 3 * len(forms)
    return before + code + bytes(3 * len(forms)) + behind, \
        [(at, 2 + 3 * i, form, size) for i, form in enumerate(forms)] + [(p + size, i, f, b + size) for p, i, f, b in later]


def put(image, begin, end, text, where):
    data, choices = encode(text, image, where)
    if not choices:
        image.move(begin, end, data)
        return
    data = bytearray(data)
    image.reserve(sum(len(encode(f, image, where)[0]) + 1 for _, _, f, _ in choices) + len(data) + 1)
    base = image.room | 0xC00000
    base += sum(len(encode(f, image, where)[0]) + 1 for _, _, f, _ in choices)        # the words stand before the text
    for place, i, form, back in choices:
        words, more = encode(form, image, where)
        if more:
            raise Mistake("%s: a choice inside of a choice" % where)
        at = image.add(words + b"\x02")
        image.moves.append((at + len(words), base + back))
        data[place + i:place + i + 3] = at.to_bytes(3, "little")
        if i == 2:
            image.choices.append(base + place)
    assert image.room | 0xC00000 == base
    image.move(begin, end, bytes(data))


def read_script(folder=FOLDER):
    """-> {offset: (text, as it is?, where)}"""
    out = {}
    folder = os.path.join(folder, "script")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                line = towns.fill(line.rstrip("\n"))
                if not line.strip() or line.startswith("#"):
                    continue
                m = re.fullmatch(r"([0-9A-F]{6})( =)?(?: (.*))?", line)
                where = "script/%s, line %d" % (name, n)
                if not m:
                    raise Mistake("%s: cannot read %r" % (where, line))
                at = int(m[1], 16) & 0x3FFFFF
                if at in out:
                    raise Mistake("%s: %s is there twice" % (where, m[1]))
                out[at] = (m[3] or "", bool(m[2]), where)
    return out


def read(name):
    path = os.path.join(FOLDER, name)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return towns.fill(f.read())


def keyboard():
    """{address: text} of the letters for a name; the last but one key is a space; the order is also in arabic_key() in src/arabic.c"""
    rows = ["ابتثجحخدذ", "رزسشصضطظع", "غفقكلمنهو", "يىةءأإآؤئ"]
    keys = "".join("{18 05 %02X %02X}•%s" % (3 * x, y, c) for y, r in enumerate(rows) for x, c in enumerate(r))
    keys += "".join("{18 05 %02X 04}•%s" % (x, c) for x, c in zip((1, 3, 5, 9, 11, 13, 15, 17, 19, 21, 23, 25), "1234567890ـ؟"))
    out = {}
    for page in (0xEFA464, 0xEFA4E7, 0xEFA56A, 0xEFA5ED):
        out[page] = keys
    return out


def pack_story(image):
    """== ADDRESS and the lines below it. In the game: 1 x = column, 8 n = a name, 9 = the end of a line, 2 n = first line, 0 = end"""
    texts, at = {}, None
    for n, line in enumerate(without_marks(read("story.txt")).split("\n"), 1):
        if line.startswith("== "):
            at = int(line[3:], 16) & 0x3FFFFF
            texts[at] = []
        elif line.strip() and line[0] != "#":
            if at is None:
                raise Mistake("story.txt, line %d: there is no address above it" % n)
            texts[at].append(line.strip())
    for at, lines in texts.items():
        data = bytearray(image.original[at:at + 2]) if image.original[at] == 2 else bytearray()
        wall = at == 0x048037
        for line in lines:
            if line != ".":
                data += b"" if wall else b"\x01\x0C"
                for i, part in enumerate(re.split(r"\{([1-4])\}", line.replace("…", "..."))):
                    try:
                        data += bytes([8, int(part)]) if i % 2 else script.encode(part, LETTERS)
                    except ValueError as e:
                        raise Mistake("story.txt, %06X: %s" % (at | 0xC00000, e))
            data += b"" if wall else b"\x09"
        image.moves.append((at | 0xC00000, image.add(bytes(data) + b"\0")))


def pack_credits(image):
    """credits.txt: ADDRESS words; 0 = end"""
    for n, line in enumerate(without_marks(read("credits.txt")).split("\n"), 1):
        if line.strip() and line[0] != "#":
            at, words = line.split(" ", 1)
            try:
                image.moves.append((int(at, 16), image.add(script.encode(words.strip(), LETTERS) + b"\0")))
            except ValueError as e:
                raise Mistake("credits.txt, line %d: %s" % (n, e))


def pack(rom):
    from assets import Image
    image, s = Image(rom), script.Script(rom)
    s.add_roots(s.outside().values())
    known, mistakes, same = dict(s.messages()), [], {}
    given = read_script()
    pages = keyboard()
    for at in known:
        if 0x2FA464 <= at < 0x2FA66C:           # the rest of the four pages stays empty
            given[at] = (pages.get(at | 0xC00000, ""), True, "keyboard")
    for at, (text, exactly, where) in given.items():
        if at not in known:
            raise Mistake("%s: no message begins at %06X" % (where, at | 0xC00000))
        if re.search(r"[A-Za-z]", re.sub(r"\{[^{}]*\}", "", s.text(at, known[at]))):          # not those that are only a name or a bullet
            same.setdefault(s.text(at, known[at]), (text, exactly, where))
    for at, end in known.items():
        original = s.text(at, end)
        text, exactly, where = given.get(at) or same.get(original) or (None, 0, 0)      # the same words need only one translation
        if text is None:
            continue
        try:
            put(image, at, end, lengthen(text).replace("\\n", "\n") if exactly else with_breaks(text, original, where), where)
        except Mistake as e:
            mistakes.append(str(e))
    if mistakes:
        raise Mistake("\n".join(mistakes[:40]))
    pack_story(image)
    pack_credits(image)
    arabic_pictures.pack(image)
    arabic_title.pack(image)
    arabic_signs.pack(image)
    names.pack(image, without_marks(read("names.txt")), "names.txt", LETTERS,
               lambda group, data: bytes([JUMP_CODE]) + image.add(data + b"\0").to_bytes(3, "little") if group == "item commands" else None)
    for i, sizes in WINDOWS.items():
        image.data[0x3E250 + 8 * i:0x3E258 + 8 * i] = b"".join(n.to_bytes(2, "little") for n in sizes)
    for i in range(231):
        image.data[0x159589 + 94 * i] = 0       # "The" before the names of enemies
    feminine = [w for w in read("feminine.txt").split("\n") if w.strip() and w[0] != "#"]
    image.extra = arabic.c_source() + "const uint8_t feminine_names[] = {%s0};\n" % "".join(
        "".join("%d, " % b for b in script.encode(without_marks(w.strip()), LETTERS)) + "0, " for w in feminine)
    return image
