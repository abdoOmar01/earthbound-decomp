"""Shows every mistake of docs/bugs.md with --no-fixes, and that it is gone otherwise.

    python tools/bugcheck.py [--shots]

Uses the starting point of tools/explore.py, so that has to run first.
"""
import concurrent.futures
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explore  # noqa: E402
import regress  # noqa: E402

OUT = os.path.join(regress.ROOT, "build", "bugcheck")
T = explore.START
NESS, ENEMY = 0x9FAC, 0x9FAC + 8 * 78                   # people in a battle


def full(address):
    return address + 0x7E0000 if address < 0x10000 else address


def always(address, *values, first=T, last=99999):
    return [("%06X=%02X@%d-%d" % (full(address) + i, v, first, last)) for i, v in enumerate(values)]


def press(path):
    with open(path, "w", newline="\n") as f:
        f.write("%d .\n" % (T + 300) + "4 A\n12 .\n" * 200)


def run(name, script, frames, pokes=(), watch=(), shots=False):
    """-> [with the mistake, without]: the values at `watch` in every frame"""
    out = []
    for fixed in (False, True):
        base = os.path.join(OUT, "%s.%s" % (name, "fixed" if fixed else "original"))
        args = [regress.EXE, "--headless", "--load", os.path.join(explore.OUT, "start.state"), "--frames", str(T + frames),
                "--replay", os.path.join(OUT, "press.txt"), "--text", "%d:%s" % (T + 10, script),
                "--watch", ",".join("%06X" % full(w) for w in watch), base + ".txt"] + ([] if fixed else ["--no-fixes"])
        for p in pokes:
            args += ["--poke", p]
        if shots:
            os.makedirs(base, exist_ok=True)
            args += ["--shots", base, "60", "--shots-from", str(T)]
        subprocess.run(args, check=True, capture_output=True, text=True)
        with open(base + ".txt") as f:
            out.append([[int(v) for v in line.split()[1:]] for line in f])
    return out


def stat(name, command, base, now):
    """a base value of 250 and a capsule that gives 10"""
    a, b = run(name, "1E%02X010A" % command, 80, always(base, 250, last=T + 5), [now])
    return "%s 250 + 10" % name, a[-1][0] & 255, b[-1][0] & 255, lambda a, b: a < 20 and b == 255


def capsules():
    """a bonus of 250 from capsules, and another 10"""
    a, b = run("bonus", "1E0C010A", 80, always(0x9A25, 250, last=T + 5), [0x9A25])
    return "speed from capsules 250 + 10", a[-1][0] & 255, b[-1][0] & 255, lambda a, b: a == 4 and b == 255


def defense():
    a, b = run("defense", "1F238501", 300, watch=[ENEMY + 0x28])
    return "defense of the Soul Consuming Flame", a[-1][0], b[-1][0], lambda a, b: a == 6 and b == 255


def brain_stone():
    crow = 0xD59589 + 94 * 159
    pokes = always(0x99F1, 201) + always(crow + 0x46, 85, 0, 85, 0, 85, 0, 85, 0) + always(NESS + 0x13, 90)
    a, b = run("brain_stone", "1F230100", 2500, pokes, [NESS + 0x21])
    return "with a brain stone: concentration lost", *[max(v[0] & 255 for v in x) for x in (a, b)], lambda a, b: a > 0 and b == 0


def nobody_left():
    dead = T + 700
    pokes = always(NESS + 0x1D, 1, first=dead, last=dead + 500) + always(ENEMY + 0x1D, 1, first=dead, last=dead + 500)
    a, b = run("nobody", "1F230100", 3200, pokes, [0xADB6, 0x4DC2], shots=True)
    return "nobody left: won", *[max(v[0] for v in x) for x in (a, b)], lambda a, b: a == 1 and b == 0


def main():
    os.makedirs(OUT, exist_ok=True)
    press(os.path.join(OUT, "press.txt"))
    tests = [lambda: stat("IQ", 0x0A, 0x99F0, 0x99E9), lambda: stat("guts", 0x0B, 0x99ED, 0x99E6), lambda: stat("speed", 0x0C, 0x99EC, 0x99E5),
             lambda: stat("vitality", 0x0D, 0x99EF, 0x99E8), lambda: stat("luck", 0x0E, 0x99EE, 0x99E7),
             capsules, defense, brain_stone, nobody_left]
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(max(1, regress.JOBS - 4)) as pool:
        for what, a, b, good in pool.map(lambda t: t(), tests):
            ok = good(a, b)
            bad += not ok
            print("%-42s original %3d, corrected %3d  %s" % (what, a, b, "ok" if ok else "NOT AS EXPECTED"))
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
