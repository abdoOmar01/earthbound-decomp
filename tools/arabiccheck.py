"""Compares translation/ar with the texts of the game: python tools/arabiccheck.py

Reports messages without a translation, {names} and numbers that got lost or do not belong there, English words that were
left, words that are wider than a line, names that are wider than the widest English one of their kind, and enemies in
feminine.txt that do not exist; menu texts that are wider than their window, names of towns that are written out in place of
{onett} and so on, and words in Mr. Saturn's lines that he does not use. That everything can be read and fits into the game is checked by the build.

Lines of translation/ar/checked.txt that begin with a report's address have been looked at and are left out."""
import os
import re
import sys

import yaml

import rom
from editable import arabic, fonts, names, towns, translation as T
from editable.script import ENGLISH, HERE, Script

VALUES = re.compile(r"\{((?:member|value|item|amount|attacker|target|number|psi|sign)[^{}]*)\}")
LATIN = re.compile(r"[A-Za-z]{2,}")
KNOWN = {"SMAAAASH", "PSI", "OK"}
LINE = 8 * 16                           # pixels in the smallest window for messages, without the bullet
# menu texts and the windows they stand in, whose sizes are at $C3:E250
MENUS = {0xC4C0E5: 0x18, 0xC4C0FE: 0x19, 0xC4C128: 0x32, 0xC4C2AC: 0x22, 0xC4C2BA: 0x23, 0xC4C2C8: 0x24, **{at: 0x1B for at in range(0xC4C194, 0xC4C285, 40)}}
# what one can do in a battle: tiles from a word to the next one
COLUMNS = {0xC49FE1: 5, 0xC49FF1: 5, 0xC4A001: 6, 0xC4A011: 5, 0xC4A021: 5, 0xC4A031: 5, 0xC4A041: 5, 0xC4A051: 5, 0xC4A061: 6, 0xC4A071: 4, 0xC4A081: 5}
ITEM_COMMANDS = 0xC43550, 0xC43556, 0xC4355C, 0xC43562                    # in window 3
# Mr. Saturn: his noises, or a verb in the third person behind "I", "you", "we". He speaks simple written Arabic, no dialect
SATURN = re.compile(r"بوينغ|زوم|دينغ")
DIALECT = re.compile(r"(?<![\u0621-\u0652])(شوي|بعدين|لما|مليح|خلص|عندنا|ما بقي|ما عاد|مبسوط|زمان زمان|قبل ما|هيك|كتير|شو|ليش|مش|عشان|بدي|بدك)(?![\u0621-\u0652])")
SAME = {"value 08": "member 01", "value 1E": "member 02", "value 34": "member 03", "value 4A": "member 04"}


class Widths:
    def __init__(self, data, saturn=False):
        self.letters = {k: len(v[0]) for k, v in arabic.letters(saturn).items()}
        self.latin = {}
        table = fonts.font(data, 0)[0]
        for code, c in ENGLISH.items():
            if len(c) == 1 and code >= 0x50:
                self.latin[c] = data[table + ((code - 0x50) & 0x7F)] + 1

    def __call__(self, text):
        width = 0
        pieces = arabic.shaped(text)
        for (what, form), gap in zip(pieces, arabic.gaps(pieces)):
            if (what, form) in self.letters:
                width += self.letters[what, form] + gap
            else:
                width += self.latin.get(what, 6)
        return width


def values(text):
    return sorted(SAME.get(v, v) for v in VALUES.findall(text))


def every_form(text):
    """the text with all its first words, with all its second ones..."""
    choices = [m[2].split("/") for m in T.CHOICE.finditer(text)]
    for i in range(max(map(len, choices), default=1)):
        yield T.CHOICE.sub(lambda m: m[2].split("/")[min(i, m[2].count("/"))], text)


def main():
    data = rom.load()
    s, width, saturn, reports = Script(data), Widths(data), Widths(data, True), []
    s.add_roots(s.outside().values())
    with open(os.path.join(HERE, "config", "texts.yaml"), encoding="utf-8") as f:
        config = yaml.safe_load(f)
    left_out = [(int(a, 16) & 0x3FFFFF, int(b, 16) & 0x3FFFFF) for a, b in config["not translated"]] + [(0x2FA464, 0x2FA66C)]
    known, given = dict(s.messages()), T.read_script()
    same = {s.text(at, known[at]): text for at, text in given.items() if at in known}
    report = lambda at, what: reports.append(("%06X" % (at | 0xC00000), what))

    for at, end in known.items():
        if any(a <= at < b for a, b in left_out):
            continue
        english = s.text(at, end)
        words = re.sub(r"\{[^{}]*\}", "", english)
        entry = given.get(at) or same.get(english)
        if entry is None:
            if re.search(r"[A-Za-z]", words):
                report(at, "no translation: " + T.show(english)[:100])
            continue
        if at not in given:
            continue
        text = T.lengthen(entry[0])
        for form in every_form(text):
            if values(form) != values(english):
                a, b = values(english), values(form)
                report(at, "in the original: %s, here: %s" % (", ".join(sorted(set(a) - set(b))) or "-", ", ".join(sorted(set(b) - set(a))) or "another number of them"))
                break
        for form in every_form(text):
            plain = T.without_marks(re.sub(r"\{[^{}]*\}", " ", form).replace("\\n", "\n"))
            for word in LATIN.findall(plain):
                if word not in KNOWN:
                    report(at, "English: " + word)
            is_saturn = SATURN.search(plain)
            for word in re.split(r"[\s~|/@]+", plain):
                if (saturn if is_saturn else width)(word) > LINE:
                    report(at, "too wide for a line: " + word)
            for word in DIALECT.findall(plain) if is_saturn else ():
                report(at, "Mr. Saturn does not say: " + word)

    # names: not wider than the widest one of the same kind in English
    arabic_names, widest = {k: T.without_marks(v) for k, v in names.read(T.read("names.txt"), "names.txt").items()}, {}
    for group, at, size, ends in names.places():
        text = data[at:at + size].split(b"\0")[0]
        english = "".join(ENGLISH.get(c, "") for c in text)
        if group != "texts":
            widest[group] = max(widest.get(group, 0), width(english))
        elif english.strip() and at not in arabic_names:
            report(at, "no translation: " + english)
    for group, at, size, ends in names.places():
        text = arabic_names.get(at)
        if text and group not in ("texts", "item commands") and width(text.replace("_", " ")) > widest[group]:
            report(at, "%s: %d pixels, the widest English one has %d: %s" % (group, width(text), widest[group], text))
        if text and LATIN.search(text) and not KNOWN & set(LATIN.findall(text)):
            report(at, "English: " + text)
    for at, window in MENUS.items():
        place = 0x3E250 + 8 * window
        inside = 8 * (T.WINDOWS[window][2] if window in T.WINDOWS else data[place + 4]) - 16
        text = arabic_names.get(at & 0x3FFFFF) or arabic_names.get(at)
        if text and width(text) > inside:
            report(at, "%d pixels, its window has %d: %s" % (width(text), inside, text))

    for at in ITEM_COMMANDS:
        text, inside = arabic_names[at & 0x3FFFFF], 8 * (T.WINDOWS[3][2] - 3)             # two tiles are the frame, one the hand
        if width(text) - 1 > inside:
            report(at, "%d pixels, its window has %d: %s" % (width(text) - 1, inside, text))
    for at, tiles in COLUMNS.items():
        text = arabic_names.get(at & 0x3FFFFF) or arabic_names.get(at)
        if text and width(text) - 1 > 8 * tiles:
            report(at, "%d pixels, its column has %d: %s" % (width(text) - 1, 8 * tiles, text))

    # names of towns stand in towns.txt alone
    town = re.compile("|".join(sorted({re.escape(n) for n in towns.names().values()}, key=len, reverse=True)))
    folder = os.path.join(T.FOLDER, "script")
    for path in [os.path.join(folder, f) for f in sorted(os.listdir(folder))] + [os.path.join(T.FOLDER, f) for f in ("names.txt", "story.txt")] \
            + [os.path.join(HERE, "config", f) for f in ("arabic_signs.txt", "arabic_pictures.txt")]:
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if line[0] != "#" and town.search(line):
                    reports.append((os.path.basename(path), "line %d: the name of a town is written out: %s" % (n, town.search(line)[0])))
    enemies = {arabic_names.get(at) for group, at, _, _ in names.places() if group == "enemies"}
    for line in T.read("feminine.txt").split("\n"):
        if line.strip() and line[0] != "#" and T.without_marks(line.strip()) not in enemies:
            reports.append(("feminine", "there is no enemy " + line))

    checked = {line.split()[0] for line in T.read("checked.txt").split("\n") if line.strip() and line[0] != "#"}
    reports = [r for r in reports if r[0] not in checked]
    for at, what in reports:
        print(at, what)
    print("%d texts, %d to look at" % (len(given), len(reports)))
    return bool(reports)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
