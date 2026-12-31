"""Compares the C functions in src/ with the original code, call by call.

    python tools/verify.py                  the start of the game, and an eighth of all places and battles
    python tools/verify.py --part 3         another eighth, 0 to 7
    python tools/verify.py --all            everything
    python tools/verify.py --only f_C44E61  only this function (more, with commas)

The game plays with --verify (runtime/decomp.c), and a second time without it: the memory must be the same in
every frame, or a caller needs a register that the C function does not give. Tells which functions were never called.
"""
import argparse
import collections
import concurrent.futures
import glob
import os
import random
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explore  # noqa: E402
import regress  # noqa: E402

OUT = os.path.join(regress.ROOT, "build", "verify")
REPLAYS = os.path.join(regress.ROOT, "tests", "replays")


def tasks(args):
    """-> name, options"""
    if not args.places:
        for name, frames, replay in (("new_game", 18000, "new_game.txt"), ("intro", 5000, None)):
            yield name, ["--frames", str(frames)] + (["--replay", os.path.join(REPLAYS, replay)] if replay else [])
    jobs = list(explore.tasks(args.places or ["places", "battles"]))
    for name, options, frames, kind in jobs if args.all or args.places else jobs[args.part % 8::8]:
        path = os.path.join(OUT, name + ".txt")
        with open(path, "w", newline="\n") as f:
            f.write(explore.presses(random.Random(name), explore.START + 60, explore.START + frames, kind))
        yield name, ["--load", os.path.join(explore.OUT, "start.state"), "--frames", str(explore.START + frames), "--replay", path] + options


def play(job, only):
    name, options = job
    base = os.path.join(OUT, name)
    common = [regress.EXE, "--headless", "--original", "--no-stack"] + options
    with concurrent.futures.ThreadPoolExecutor(2) as two:
        a, b = two.map(lambda more: subprocess.run(common + more, capture_output=True, text=True), (
            ["--ramlog", base + ".c"] + (["--verify-only", only] if only else ["--verify"]), ["--ramlog", base + ".o"]))
    trouble = [line for line in a.stderr.splitlines() if line.startswith(("MISMATCH", "fatal"))]
    if b.returncode or a.returncode not in (0, 3):
        trouble.append("exit codes %d and %d" % (a.returncode, b.returncode))
    d = regress.differences(base + ".c", base + ".o")
    if d:
        trouble.append("REGISTERS memory differs from " + d)
    else:
        os.remove(base + ".c")
        os.remove(base + ".o")
    stats = [(m[1], [int(v) for v in m.groups()[1:]]) for m in
             re.finditer(r"^verify (\w+): (\d+) calls, (\d+) checked, (\d+) skipped, (\d+) failed", a.stderr, re.M)]
    return name, trouble, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("places", nargs="*", help="places:1-20, battles:5-9")
    ap.add_argument("--part", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    begin, shown, bad = time.time(), collections.Counter(), 0
    total = collections.defaultdict(lambda: [0, 0, 0, 0])
    with concurrent.futures.ThreadPoolExecutor(max(1, (regress.JOBS - 1) // 2 + 1)) as pool:
        for name, trouble, stats in pool.map(lambda j: play(j, args.only), tasks(args)):
            bad += bool(trouble)
            for t in trouble:
                key = " ".join(t.split()[:2])
                shown[key] += 1
                if shown[key] <= 3:
                    print("%s: %s" % (name, t[:400]))
            for f, values in stats:
                total[f] = [p + q for p, q in zip(total[f], values)]
    known = set()
    for path in glob.glob(os.path.join(regress.ROOT, "src", "*.c")):
        with open(path, encoding="utf-8") as f:
            known |= set(re.findall(r"^ENTRY\((f_[0-9A-F]{6})", f.read(), re.M))
    failed = [f for f, v in total.items() if v[3]]
    skipped = ["%s %d of %d" % (f, v[2], v[0]) for f, v in sorted(total.items()) if v[2]]
    print("%d functions in C, %d compared (%d calls), %d differ; %d runs, %d with trouble; %d s" % (
        len(known), sum(v[1] > 0 for v in total.values()), sum(v[1] for v in total.values()), len(failed), sum(1 for _ in tasks(args)), bad, time.time() - begin))
    if skipped:
        print("could not be compared:", ", ".join(skipped))
    if not args.only and known - set(total):
        print("never called:", " ".join(sorted(known - set(total))))
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
