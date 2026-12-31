"""Write a replay from a list of key presses.

    python tools/replay.py OUT.txt FRAME:BUTTONS[*LENGTH] ...

Buttons as in --replay (BYsSUDLRAXlr), pressed for 5 frames unless LENGTH says otherwise.
"talk:FROM-TO" presses A again and again, "walk:FROM-TO" walks about and tries doors and people.
"""
import sys


PATTERNS = {
    "talk": ((4, "A"), (12, "")),
    "walk": ((40, "R"), (4, "l"), (10, ""), (40, "D"), (4, "l"), (10, ""), (60, "L"), (4, "l"), (10, ""), (50, "U"), (4, "l"), (10, "")),
}


def presses(words):
    for w in words:
        at, what = w.split(":")
        if at in PATTERNS:
            t, end = map(int, what.split("-"))
            while t < end:
                for n, b in PATTERNS[at]:
                    if b:
                        yield t, n, b
                    t += n
        else:
            b, _, n = what.partition("*")
            yield int(at), int(n or 5), b


def main():
    now, lines = 0, []
    for at, n, b in presses(sys.argv[2:]):
        if at < now:
            sys.exit("%d:%s begins before the one before it ends" % (at, b))
        if at > now:
            lines.append("%d ." % (at - now))
        lines.append("%d %s" % (n, b))
        now = at + n
    with open(sys.argv[1], "w", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


main()
