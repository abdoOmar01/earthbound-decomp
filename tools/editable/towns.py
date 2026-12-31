"""translation/ar/towns.txt: the names of the towns, which texts, menus, signs and maps of the Arabic version write as {onett}, or {onett-} for the
short form. After the preposition li- the article loses its first letter."""
import functools
import os
import re

from .script import HERE, Mistake

FILE = os.path.join(HERE, "translation", "ar", "towns.txt")
LAM, ARTICLE = "\u0644", "\u0627\u0644"


@functools.lru_cache(None)
def names():
    """-> {onett: name, onett-: short name}"""
    out = {}
    if not os.path.exists(FILE):
        return out
    with open(FILE, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if line.strip() and line[0] != "#":
                m = re.fullmatch(r"(\w+)\s+([^|]*?)\s*\|\s*([^|]*?)\s*", line)
                if not m:
                    raise Mistake("towns.txt, line %d: cannot read %r" % (n, line))
                out[m[1]], out[m[1] + "-"] = m[2], m[3]
    return out


def fill(text):
    known = names()

    def name(m):
        if m[2] not in known:
            return m[0]
        word = known[m[2]]
        return m[1] and LAM + (LAM + word[2:] if word.startswith(ARTICLE) else word) or word
    # li- only where it begins the word, maybe behind "and"
    return re.sub(r"((?<![\u0621-\u0652])(?:[\u0648\u0641])?\u0644)?\{(\w+-?)\}", lambda m: (m[1][:-1] if m[1] else "") + name(m), text) if known else text
