"""Visits every place and every battle of the game, and compares recompiled with interpreted code in all of them.

    python tools/explore.py                 a sixth of it, spread evenly: about a minute
    python tools/explore.py --part 2        another sixth, 0 to 5
    python tools/explore.py --all           all of it: some minutes
    python tools/explore.py places          only these, or battles; also places:10-20
    python tools/explore.py --coverage ...  and add what ran to tests/coverage.txt, for tools/disasm.py
    python tools/explore.py --shots ...     and make pictures, in build/explore

A text script (runtime/testing.c) brings the hero there; then someone presses buttons without much sense, always the same.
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
import regress  # noqa: E402

OUT = os.path.join(regress.ROOT, "build", "explore")
START = 14200                                   # frame of the saved state
PARTY = "1F1102 1F1103 1F1104".split()          # the three friends come along


def presses(rng, first, last, kind):
    """a replay: lines "FRAMES BUTTONS" """
    out, t = ["%d ." % first], first
    while t < last:
        if kind == "walk":
            way = rng.choice("UDLR")
            steps = [(rng.randrange(15, 70), way), (4, rng.choice("lllAAX")), (14, "."), (4, "A"), (12, "."), (4, "B"), (12, ".")]
        else:
            steps = [(4, rng.choice("AAAAAADDRLUB")), (rng.randrange(8, 14), ".")]
        for n, b in steps:
            out.append("%d %s" % (n, b))
            t += n
    return "\n".join(out) + "\n"


def tasks(what):
    """-> (name, options, frames, kind of presses)"""
    for w in what:
        kind, _, part = w.partition(":")
        numbers = {"places": range(1, 233), "battles": range(1, 483)}[kind]
        if part:
            a, _, b = part.partition("-")
            numbers = [n for n in numbers if int(a) <= n <= int(b or a)]
        each, length = (4, 700) if kind == "places" else (3, 1100)
        for i in range(0, len(numbers), each):
            group = numbers[i:i + each]
            options = ["--text", "%d:%s" % (START + 5, "".join(PARTY) if i // each % 2 else "0A02")] if i // each % 2 else []
            for k, n in enumerate(group):
                script = "1F21%02X" % n if kind == "places" else "1F23%02X%02X" % (n & 255, n >> 8)
                options += ["--text", "%d:%s" % (START + 30 + k * length, script)]
            yield "%s_%03d" % (kind, group[0]), options, len(group) * length + 30, "walk" if kind == "places" else "fight"


def play(job, args, state):
    name, options, frames, kind = job
    base = os.path.join(OUT, name)
    with open(base + ".txt", "w", newline="\n") as f:
        f.write(presses(random.Random(name), START + 60, START + frames, kind))
    common = [regress.EXE, "--headless", "--original", "--load", state, "--frames", str(START + frames), "--replay", base + ".txt"] + options
    runs = [["--ramlog", base + ".c", "--misses", base + ".misses"], ["--interp", "--ramlog", base + ".i", "--coverage", base + ".coverage"]]
    if args.shots:
        os.makedirs(base, exist_ok=True)
        runs[0] += ["--shots", base, "150", "--shots-from", str(START)]
    trouble = []
    for r in runs:
        p = subprocess.run(common + r, capture_output=True, text=True)
        if p.returncode:
            trouble.append("exit code %d: %s" % (p.returncode, p.stderr.strip()[-300:]))
    if not trouble:
        d = regress.differences(base + ".c", base + ".i")
        trouble += ["different from " + d] if d else []
    misses = collections.Counter()
    if os.path.exists(base + ".misses"):
        with open(base + ".misses") as f:
            for line in list(f)[1:]:
                a, w, n = line.split()
                misses[a + "/" + w] += int(n)
    for end in (".c", ".i"):
        if not trouble and os.path.exists(base + end):
            os.remove(base + end)
    return name, trouble, misses


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", nargs="*", default=["places", "battles"])
    ap.add_argument("--coverage", action="store_true")
    ap.add_argument("--shots", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--part", type=int, default=0)
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    begin = time.time()
    state = os.path.join(OUT, "start.state")
    replays = os.path.join(regress.ROOT, "tests", "replays")
    subprocess.run([regress.EXE, "--headless", "--original", "--frames", str(START + 1), "--replay", os.path.join(replays, "room.txt"),
                    "--save-at", str(START), state], check=True)
    jobs, bad, misses = list(tasks(args.what)), 0, collections.Counter()
    if not args.all and not any(":" in w for w in args.what):
        jobs = jobs[args.part % 6::6]
    with concurrent.futures.ThreadPoolExecutor(max(1, regress.JOBS - 2)) as pool:
        for name, trouble, m in pool.map(lambda j: play(j, args, state), jobs):
            misses += m
            bad += bool(trouble)
            for t in trouble:
                print(name, t)
    print("%d runs, %d with trouble, %d s" % (len(jobs), bad, time.time() - begin))
    print("interpreted:", " ".join("%s:%d" % m for m in misses.most_common(20)) or "nothing")
    if args.coverage:
        print("%d new entries, %d new instructions" % regress.merge(
            [p for p in (os.path.join(OUT, j[0] + ".coverage") for j in jobs) if os.path.exists(p)]))
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
