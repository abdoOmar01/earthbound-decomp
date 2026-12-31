"""Is the wide picture right in every place of the game?

    python tools/widecheck.py [--wide N] [--all]

* the people in the middle must be those of the original picture: none missing because there was no room for them
* the middle of every picture must be the original picture
* nobody may appear suddenly in it, except where that happens in the original, too
* the sides may not be black where sky or sea is, nor show anything while all the middle is black
* the walls that the game knows must be those of the map, and one can walk through a house just as in the original

Uses the starting point of tools/explore.py, so that has to run first.
"""
import argparse
import collections
import concurrent.futures
import os
import random
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explore  # noqa: E402
import regress  # noqa: E402

OUT = os.path.join(regress.ROOT, "build", "widecheck")
START, ARRIVED, FRAMES = explore.START, 300, 900


def people(lines, margin=16):
    """numbers of the people in the middle of the picture on arrival"""
    return {int(v[5], 16): (int(v[7]), int(v[8])) for v in lines if v[0] == "there" and int(v[1]) == START + ARRIVED
            and int(v[5], 16) < 0x8000 and margin < int(v[7]) < 256 - margin and margin < int(v[8]) < 224 - margin}


def visit(place, wide):
    base = os.path.join(OUT, "%02X" % place)
    with open(base + ".txt", "w", newline="\n") as f:
        rng, t = random.Random(place), 0
        f.write("%d .\n" % (START + ARRIVED))
        while t < FRAMES - ARRIVED:
            n = rng.randrange(30, 120)
            f.write("%d %s\n" % (n, rng.choice(["U", "D", "L", "R", "L", "R", "UL", "UR", "DL", "DR"])))
            t += n
    common = [regress.EXE, "--headless", "--load", os.path.join(explore.OUT, "start.state"), "--text", "%d:1F21%02X" % (START + 5, place)]
    found, sudden, walls, middle, sides = [], [], [], 0, []
    for w in (256, wide):
        log = "%s.%d.log" % (base, w)
        subprocess.run(common + ["--wide", str(w), "--frames", str(START + FRAMES), "--replay", base + ".txt", "--check-wide", log],
                       check=True, capture_output=True)
        with open(log) as f:
            lines = [line.split() for line in f]
        found.append(people(lines))
        anywhere = people(lines, -80)               # someone may have walked on a little
        sudden.append([(int(v[5], 16), int(v[1]) - START, int(v[7]), int(v[8])) for v in lines if v[0] == "appears"
                       and v[5] != "FFFF"])        # sweat, dust and the like
        walls.append([v for v in lines if v[0] == "walls"])
        middle += sum(v[0] == "middle" for v in lines)
        beside = [v for v in lines if v[0] == "beside"]             # a single one: the last place goes out of the picture while it gets dark
        sides += [" ".join(v) for v in lines if v[0] == "holes"] + [" ".join(v) for v in beside if len(beside) > 1]
    return place, found, anywhere, sudden, walls, middle, sides


def night(wide):
    """to bed for the first time: the place where nothing is to be seen until someone knocks at the door -> lines of the log"""
    base = os.path.join(OUT, "night")
    with open(base + ".txt", "w", newline="\n") as f:
        f.write("%d .\n" % (START + 60) + "4 A\n26 .\n" * 60)
    subprocess.run([regress.EXE, "--headless", "--load", os.path.join(explore.OUT, "start.state"), "--wide", str(wide), "--replay", base + ".txt",
                    "--frames", str(START + 1500), "--text", "%d:18010108406EC600" % (START + 10), "--check-wide", base + ".log"], check=True, capture_output=True)
    with open(base + ".log") as f:
        return [line.strip() for line in f if line.startswith(("holes", "beside", "middle"))]


HOUSE = [(690, "L"), (30, "R"), (36, "D"), (380, "R")]         # from the bed down the stairs and to the door, at the other end of the living room


def house(wide):
    """-> where one stands in the end, in the original picture and in a wide one"""
    out = []
    for w in (256, wide):
        base = os.path.join(OUT, "house.%d" % w)
        with open(base + ".txt", "w", newline="\n") as f:
            f.write("%d .\n" % START + "".join("%d %s\n" % m for m in HOUSE))
        subprocess.run([regress.EXE, "--headless", "--load", os.path.join(explore.OUT, "start.state"), "--wide", str(w), "--replay", base + ".txt",
                        "--frames", str(START + sum(n for n, _ in HOUSE)), "--watch", "7E0BBE,7E0BFA", base + ".log"], check=True, capture_output=True)
        with open(base + ".log") as f:
            out.append([int(n) for n in list(f)[-1].split()[1:]])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wide", type=int, default=398)
    ap.add_argument("--all", action="store_true", help="all 232 places, not every fourth")
    args = ap.parse_args()
    places = range(1, 233, 1 if args.all else 4)
    os.makedirs(OUT, exist_ok=True)
    begin, total, bad = time.time(), collections.Counter(), 0
    with concurrent.futures.ThreadPoolExecutor(max(1, regress.JOBS - 2)) as pool:
        steps, bed = pool.submit(house, args.wide), pool.submit(night, args.wide)
        for place, (a, b), anywhere, (s, t), (u, v), middle, sides in pool.map(lambda p: visit(p, args.wide), places):
            missing = {n: a[n] for n in a if n not in anywhere}
            total.update(people=len(a), more=len([n for n in b if n not in a]), missing=len(missing), sudden=len(t), before=len(s), middle=middle, walls=len(v), sides=len(sides))
            if missing or middle or len(t) > len(s) or len(v) > len(u) or sides:
                bad += 1
                print("%02X:" % place, *(["missing %s" % missing] if missing else []), *(["%d wrong pictures" % middle] if middle else []),
                      *(["sudden (number, frame, x, y) %s, original %d" % (t[:4], len(s))] if len(t) > len(s) else []),
                      *(["wrong walls in %d pictures, original %d: %s" % (len(v), len(u), " ".join(v[0][1:]))] if len(v) > len(u) else []),
                      *(["wrong sides in %d pictures: %s" % (len(sides), sides[0])] if sides else []))
        steps, bed = steps.result(), bed.result()
        if bed:
            bad += 1
            print("to bed: wrong sides in %d pictures: %s" % (len(bed), bed[0]))
        if steps[0] != steps[1]:
            bad += 1
            print("the house: one gets to %s, and in the wide picture only to %s" % tuple(steps))
    print("%d people in the middle, %d of them missing in the wide picture; %d appear suddenly, %d in the original; "
          "%d wrong pictures; %d pictures with wrong walls, %d with wrong sides; %d places to look at, %d s" % (
              total["people"], total["missing"], total["sudden"], total["before"], total["middle"], total["walls"], total["sides"], bad, time.time() - begin))


if __name__ == "__main__":
    main()
