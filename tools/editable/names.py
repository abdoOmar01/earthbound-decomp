"""Names and short texts that stand in tables: config/texts.yaml says where.

    == items
    D55027/24 Franklin badge

The number behind the address is the room for letters. In "texts", an empty place at the end is filled up."""
import os
import re

import yaml

from .script import ENGLISH, HERE, Mistake, encode


def places():
    """-> [(group, offset, size, ends with a 0)]"""
    with open(os.path.join(HERE, "config", "texts.yaml"), encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    out = [(n, (int(t["at"], 16) & 0x3FFFFF) + i * t["step"], t["size"], not t.get("full")) for n, t in cfg["names"].items() for i in range(t["count"])]
    for at, sizes in cfg["texts"].items():
        at = int(at, 16) & 0x3FFFFF
        for size in sizes:
            out.append(("texts", at, size, False))
            at += size
    return out


def shown(data, letters):
    return "".join(letters.get(c, "{%02X}" % c) for c in data).replace(" ", "_" if data[-1:] == b"\x50" or data[:1] == b"\x50" else " ")


def unpack(rom, letters=ENGLISH):
    out, last = [], None
    for group, at, size, ends in places():
        if group != last:
            out.append("%s== %s" % ("\n" if out else "", group))
            last = group
        data = rom[at:at + size]
        text = data[:data.index(0)] if 0 in data else data
        out.append(("%06X/%d %s" % (at | 0xC00000, size - ends, shown(text, letters))).rstrip())
    return "\n".join(out) + "\n"


def read(text, path):
    """-> {offset: text}"""
    out = {}
    for n, line in enumerate(text.split("\n"), 1):
        if not line.strip() or line[0] in "=#":
            continue
        m = re.fullmatch(r"([0-9A-F]{6})(?:/\d+)?(?: (.*))?", line)
        if not m:
            raise Mistake("%s, line %d: cannot read %r" % (path, n, line))
        out[int(m[1], 16) & 0x3FFFFF] = m[2] or ""
    return out


def pack(image, text, path, letters=None, longer=None):
    """longer(data) -> the bytes for a word that is too long for its place, or None"""
    codes = letters or {v: k for k, v in ENGLISH.items()}
    known = {at: (size, ends) for _, at, size, ends in places()}
    group = {at: name for name, at, _, _ in places()}
    for at, words in read(text, path).items():
        if at not in known:
            raise Mistake("%s: nothing stands at %06X" % (path, at | 0xC00000))
        size, ends = known[at]
        try:
            data = encode(words.replace("_", " "), codes)
        except ValueError as e:
            raise Mistake("%s, %06X: %s" % (path, at | 0xC00000, e))
        if len(data) > size - ends and longer:
            data = longer(group[at], data) or data
        if len(data) > size - ends:
            raise Mistake("%s, %06X: %r has %d letters, there is room for %d" % (path, at | 0xC00000, words, len(data), size - ends))
        old = image.original[at:at + size]
        if group[at] == "texts" and len(data) == size and 0 in old:      # the code does not count these letters, so it would go on with the next text
            raise Mistake("%s, %06X: %r has %d letters, there is room for %d and a 0 behind them" % (path, at | 0xC00000, words, len(data), size - 1))
        if data != (old[:old.index(0)] if 0 in old else old):
            image.data[at:at + size] = data + bytes(size - len(data))
