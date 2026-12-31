"""Which Japanese message belongs to which English one.

Both ROMs have the same people, doors and battle actions in tables that point to texts, and the texts jump to each other
with the same commands. So pairs begin at the tables, and follow the jumps from there. Nothing is guessed: what cannot be
reached this way stays without a partner.
"""
import collections
import difflib

from . import commands as C


def tables(us, jp, places_us, places_jp):
    """[(English address, Japanese one)] of the tables outside of the script. places: Script.outside()"""
    p, q = sorted(places_us), sorted(places_jp)
    gap = lambda row: [b - a for a, b in zip([0] + row, row)]
    out, used = [], set()
    # the tables have the same distances between their addresses
    for i, j, n in difflib.SequenceMatcher(None, gap(p), gap(q), autojunk=False).get_matching_blocks():
        if n >= 6:
            out += [(places_us[a], places_jp[b]) for a, b in zip(p[i:i + n], q[j:j + n])]
            used |= set(p[i:i + n])
    return out


def fill(us, jp, seen):
    """Labels between two that have partners, when there are as many on both sides and what follows them is alike"""
    a, b = sorted(us.labels), sorted(jp.labels)
    place = {x: i for i, x in enumerate(b)}
    new, last = [], None
    for i, x in enumerate(a):
        j = place.get(seen.get(x))
        if j is None:
            continue
        if last and 1 < i - last[0] == j - last[1]:
            for k in range(1, i - last[0]):
                u, v = a[last[0] + k], b[last[1] + k]
                if u not in seen and [_key(t) for t in units(us, u)] == [_key(t) for t in units(jp, v)]:
                    new.append((u, v))
        last = i, j
    return new


def units(script, at):
    """a text from there to its end: [(kind, offset, addresses)]; a message is one unit"""
    out = []
    while at in script.next:
        c = script.rom[at]
        if at in script.message_at:
            out.append(("text", at, ()))
            at = script.message_at[at]
            continue
        end = script.next[at]
        if c == C.CHOICE and script.rom[at + 1] == 2:
            out.append(("choice", at + 2, script.links[at]))
        elif c >= 0x20 or c in (0, 1, 3, 0x10, 0x13, 0x14):
            pass
        elif script.links[at]:
            out.append((bytes((c,)) if c < 0x18 else script.rom[at:at + 2], at, script.links[at]))
        else:
            out.append((script.rom[at:end], at, ()))
        at = end
        if c in (C.END, 0x0A):
            break
    return out


def match(us, jp, roots):
    """-> {offset of an English message: offset of the Japanese one}, {label: label}"""
    for s in (us, jp):
        s.message_at = dict(s.messages())
    pairs, seen, todo = {}, {}, collections.deque(roots)
    votes = collections.defaultdict(collections.Counter)
    while True:
        if not todo:
            todo.extend(fill(us, jp, seen))
            if not todo:
                break
        a, b = (x & 0x3FFFFF for x in todo.popleft())
        if a in seen or a not in us.next or b not in jp.next:
            continue
        seen[a] = b
        p, q = units(us, a), units(jp, b)
        m = difflib.SequenceMatcher(None, [_key(x) for x in p], [_key(x) for x in q], autojunk=False)
        for tag, i, i2, j, j2 in m.get_opcodes():
            if tag == "equal" or tag == "replace" and i2 - i == j2 - j:
                for x, y in zip(p[i:i2], q[j:j2]):
                    if x[0] in ("text", "choice") and x[0] == y[0]:
                        votes[x[1]][y[1]] += 1
                    if len(x[2]) == len(y[2]) and x[0] == y[0]:
                        todo.extend(zip(x[2], y[2]))
    for a, v in votes.items():
        pairs[a] = v.most_common(1)[0][0]
    return pairs, seen


def _key(unit):
    return unit[0], len(unit[2])
