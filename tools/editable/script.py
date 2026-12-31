"""The script of the game: what people say, as text.

A message is what stands between two commands that do something else (jump, set a flag, move people...). In the files it
looks like this; the address is where it stands in the ROM:

    [C5B2A7]
    @Hello, {member 01}.
    @How are you?{ask}

A new line is the command $00, @ is the bullet. The other commands in braces are those of commands.py, with their bytes.
"""
import bisect
import collections
import os
import re

import yaml

from . import commands as C

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BANKS = (0xC5, 0xC6, 0xC7, 0xC8, 0xC9)
ENGLISH_NOT = [(0xC8BC2D, 0xC8D9ED)]                    # the dictionary
class Mistake(Exception):
    """in one of the files"""


DICTIONARY = {0x15: 0x08CDED, 0x16: 0x08D1ED, 0x17: 0x08D5ED}

_ROWS = {
    0x20: " ▶©$⁰ー～/！？αβγΣΩ□", 0x30: "0123456789()「」♪○", 0x40: "@ABCDEFGHIJKLMNO", 0x50: "PQRSTUVWXYZ:・‥.。",
    0x60: "あぁかがさざただなはばぱまやゃら", 0x70: "いぃきぎしじちぢにひびぴみわっり", 0x80: "うぅくぐすずつづぬふぶぷむゆゅる",
    0x90: "えぇけげせぜてでねへべぺめんをれ", 0xA0: "おぉこごそぞとどのほぼぽもよょろ", 0xB0: "アァカガサザタダナハバパマヤャラ",
    0xC0: "イィキギシジチヂニヒビピミワッリ", 0xD0: "ウゥクグスズツヅヌフブプムユュル", 0xE0: "エェケゲセゼテデネヘベペメンヲレ",
    0xF0: "オォコゴソゾトドノホボポモヨョロ"}
JAPANESE = {r + i: c for r, s in _ROWS.items() for i, c in enumerate(s)}
ENGLISH = {c: chr(c - 0x30) for c in range(0x50, 0xAF)}
ENGLISH.update({0x20: "{blank}", 0x21: "▶", 0x22: "{E}", 0x2F: "•", 0x52: "“", 0x8B: "α", 0x8C: "β", 0x8D: "γ", 0x8E: "Σ", 0xAC: "Ω", 0xAE: "♪"})


class Script:
    def __init__(self, rom, japanese=False):
        self.rom, self.japanese = rom, japanese
        self.letters = JAPANESE if japanese else ENGLISH
        self.next, self.links = {}, collections.defaultdict(list)       # offset -> offset behind; command -> [address]
        self.labels = set()
        ranges = [(b << 16, (b + 1) << 16) for b in BANKS]
        if not japanese:
            for a, b in ENGLISH_NOT:
                ranges = [r for lo, hi in ranges for r in ([(lo, a), (b, hi)] if lo <= a < hi else [(lo, hi)])]
            with open(os.path.join(HERE, "config", "texts.yaml"), encoding="utf-8") as f:
                ranges += [[int(a, 16) for a in r] for r in yaml.safe_load(f)["scripts"]]
        self.ranges = [(a & 0x3FFFFF, (b - 1 & 0x3FFFFF) + 1) for a, b in ranges]
        for lo, hi in self.ranges:
            at = lo
            while at < hi:
                end, links = C.step(rom, at)
                self.next[at] = end
                self.links[at] = [a for _, a in links]
                self.labels |= {a & 0x3FFFFF for _, a in links if a >= 0xC00000}
                at = end
        self.labels &= set(self.next)
        self.order = sorted(self.next)

    def add_roots(self, addresses):
        self.labels |= {a & 0x3FFFFF for a in addresses} & set(self.next)

    def starts(self):
        """offsets where a text may begin: behind an end or a jump"""
        last, out = None, {lo for lo, _ in self.ranges}
        for at in self.order:
            if last is not None and self.rom[last] in (C.END, 0x0A):
                out.add(at)
            last = at
        return out

    def outside(self):
        """addresses of texts in the tables and the code: {place in the ROM: address}"""
        starts, out = self.starts() | self.labels, {}
        rom = self.rom
        inside = sorted(self.ranges)
        at = 0
        while at < len(rom) - 3:
            r = next((r for r in inside if r[0] <= at < r[1]), None)
            if r:
                at = r[1]
                continue
            if rom[at + 2] in BANKS or not self.japanese and rom[at + 2] == 0xEF:
                a = C.pointer(rom, at)
                if a & 0x3FFFFF in starts:
                    out[at] = a
            at += 1
        return out

    def is_text(self, at):
        c = self.rom[at]
        return c >= 0x20 or c in C.DICTIONARY and not self.japanese or C.name_of(self.rom, at) in C.PRINTS

    def messages(self):
        """-> [(offset, offset behind it)], choices as well"""
        rom, out, begin, end, last = self.rom, [], None, None, None
        for at in self.order:
            if begin is not None and (at in self.labels or last != at):
                out.append((begin, end))
                begin = None
            c = rom[at]
            if (c, rom[at + 1]) == (0x19, 0x02):
                if begin is not None:
                    out.append((begin, end))
                    begin = None
                stop = at + 2
                while rom[stop] not in (1, 2):
                    stop += 1
                if stop > at + 2:
                    out.append((at + 2, stop))
            elif self.is_text(at):
                begin, end = at if begin is None else begin, self.next[at]
            elif c == C.LINE or C.name_of(rom, at):
                if begin is not None and (c in (0x00, 0x03, 0x13, 0x14)):
                    end = self.next[at]
            elif begin is not None:
                out.append((begin, end))
                begin = None
            last = self.next[at]
        if begin is not None:
            out.append((begin, end))
        return out

    def words(self, at):
        """what an entry of the dictionary says"""
        p = C.pointer(self.rom, DICTIONARY[self.rom[at]] + 4 * self.rom[at + 1]) & 0x3FFFFF
        return self.rom[p:self.rom.index(0, p)]

    def text(self, begin, end):
        out, at = "", begin
        while at < end:
            c = self.rom[at]
            if c in C.DICTIONARY and not self.japanese:
                out += "".join(self.letters.get(b, "{%02X}" % b) for b in self.words(at))
            elif c >= 0x20:
                out += self.letters.get(c, "{%02X}" % c)
            elif c == C.LINE:
                out += "\n"
            else:
                k = 1 if c < 0x18 else 2
                n = C.name_of(self.rom, at) or self.rom[at:at + k].hex().upper()
                out += "{%s}" % " ".join([n] + ["%02X" % b for b in self.rom[at + k:C.step(self.rom, at)[0]]])
            at = C.step(self.rom, at)[0] if not (c >= 0x20 or c in C.DICTIONARY) else at + (2 if c in C.DICTIONARY else 1)
        return out

    def dictionary(self):
        """[(bytes, code)], the longest first"""
        out = []
        for c in DICTIONARY:
            for i in range(256):
                p = C.pointer(self.rom, DICTIONARY[c] + 4 * i) & 0x3FFFFF
                out.append((self.rom[p:self.rom.index(0, p)], bytes((c, i))))
        return sorted(out, key=lambda e: (-len(e[0]), e[1]))


def encode(text, letters):
    """-> bytes, without the dictionary. letters: {letter: byte}"""
    out = bytearray()
    for part in re.findall(r"\{[^{}]*\}|[^{}]", text):
        if part == "\n":
            out.append(C.LINE)
        elif part in letters:
            out.append(letters[part])
        elif part[0] == "{":
            n, *rest = part[1:-1].split()
            if n in C.CODES:
                out += bytes(C.CODES[n])
            else:
                out += bytes.fromhex(n)
            out += bytes(int(b, 16) for b in rest)
        else:
            raise ValueError("the letter %r is not in the font" % part)
    return bytes(out)


def plain(s, begin, end):
    """a message with the entries of the dictionary written out"""
    out, at = b"", begin
    while at < end:
        if s.rom[at] in DICTIONARY:
            out, at = out + s.words(at), at + 2
        else:
            n = at + 1 if s.rom[at] >= 0x20 else C.step(s.rom, at)[0]
            out, at = out + s.rom[at:n], n
    return out


def unpack(s):
    """-> {bank: text of the file}"""
    out = collections.defaultdict(list)
    for a, b in s.messages():
        out["%02X" % (a >> 16 | 0xC0)].append("[%06X]\n%s\n" % (a | 0xC00000, s.text(a, b)))
    return {bank: "\n".join(m) for bank, m in out.items()}


def read(text, path):
    """-> {offset: text}"""
    parts = re.split(r"^\[([0-9A-F]{6})\]\n", text, flags=re.M)
    if parts[0].strip():
        raise Mistake("%s: begins without an address" % path)
    out = {}
    for k in range(1, len(parts), 2):
        at, t = int(parts[k], 16) & 0x3FFFFF, parts[k + 1]
        if at in out:
            raise Mistake("%s: %s is there twice" % (path, parts[k]))
        t = re.sub(r"\n?\n\Z" if k + 2 < len(parts) else r"\n\Z", "", t)
        out[at] = t
    return out


def pack(image, s, text, path, letters=None):
    codes = letters or {v: k for k, v in ENGLISH.items()}
    known = dict(s.messages())
    for at, t in read(text, path).items():
        if at not in known:
            raise Mistake("%s: no message begins at %06X" % (path, at | 0xC00000))
        try:
            data = encode(t, codes)
        except ValueError as e:
            raise Mistake("%s, %06X: %s" % (path, at | 0xC00000, e))
        if data != plain(s, at, known[at]):
            image.move(at, known[at], data)
