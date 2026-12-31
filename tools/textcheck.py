"""Do texts that were moved (tools/assets.py) look the same in the game?

    python tools/textcheck.py               a twelfth of all texts: about a minute
    python tools/textcheck.py --part 3      another twelfth, 0 to 11

Builds the game a second time, with every text moved into the fourth megabyte but unchanged (build/moved), shows texts in
both, and compares the pictures.
"""
import argparse
import concurrent.futures
import filecmp
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explore  # noqa: E402
import regress  # noqa: E402
import rom  # noqa: E402
from editable import script  # noqa: E402

OUT = os.path.join(regress.ROOT, "build", "texts")
MOVED = os.path.join(regress.ROOT, "build", "moved")
START, EACH, GROUP = explore.START, 900, 6


def build():
    paths = os.environ["PATH"] + os.pathsep + r"C:\msys64\ucrt64\bin"
    env = dict(os.environ, PATH=paths)
    for command in (["cmake", "-B", MOVED, "-S", regress.ROOT, "-G", "Ninja", "-DWIN32_GUI=OFF", "-DTEXT_OPTIONS=--move-all"],
                    ["cmake", "--build", MOVED, "--target", "earthbound"]):
        p = subprocess.run([shutil.which(command[0], path=paths)] + command[1:], env=env, capture_output=True, text=True)
        if p.returncode:
            raise SystemExit(p.stdout[-2000:] + p.stderr[-2000:])


def start_state(exe, path):
    """a quiet moment in the hero's room"""
    replay = os.path.join(regress.ROOT, "tests", "replays", "room_ar.txt" if "earthbound-ar" in exe else "room.txt")
    subprocess.run([exe, "--headless", "--original", "--frames", str(START + 1), "--replay", replay, "--save-at", str(START), path], check=True)


def show(exe, state, addresses, folder, every, each=EACH, more=()):
    """the texts one after the other, with A pressed again and again"""
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    end = START + 30 + each * len(addresses)
    with open(folder + ".txt", "w", newline="\n") as f:
        f.write("%d .\n" % (START + 90) + "4 A\n56 .\n" * ((end - START) // 60))
    command = [exe, "--headless", "--original", "--load", state, "--frames", str(end), "--replay", folder + ".txt",
               "--shots", folder, str(every), "--shots-from", str(START)] + list(more)
    for i, a in enumerate(addresses):
        command += ["--text", "%d:@%06X" % (START + 20 + i * each, a)]
    p = subprocess.run(command, capture_output=True, text=True)
    return p.returncode, p.stderr.strip()[-300:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", type=int, default=0)
    ap.add_argument("--no-build", action="store_true")
    args = ap.parse_args()
    begin = time.time()
    os.makedirs(OUT, exist_ok=True)
    if not args.no_build:
        build()
    exes = [regress.EXE, os.path.join(MOVED, "earthbound.exe")]
    states = [os.path.join(OUT, "a.state"), os.path.join(OUT, "b.state")]
    with concurrent.futures.ThreadPoolExecutor(2) as two:
        list(two.map(start_state, exes, states))
    s = script.Script(rom.load())
    s.add_roots(s.outside().values())
    long = [a for a, b in s.messages() if a in s.labels and b - a > 24][args.part % 12::12]
    groups = [long[i:i + GROUP] for i in range(0, len(long), GROUP)]
    bad = pictures = 0

    def run(n):
        folders = [os.path.join(OUT, "%s%03d" % (x, n)) for x in "ab"]
        results = [show(e, st, [a | 0xC00000 for a in groups[n]], f, 50) for e, st, f in zip(exes, states, folders)]
        names = sorted(os.listdir(folders[0]))
        different = [x for x in names if not os.path.exists(os.path.join(folders[1], x))
                     or not filecmp.cmp(os.path.join(folders[0], x), os.path.join(folders[1], x), shallow=False)]
        if not different and results[0] == results[1]:
            for f in folders:
                shutil.rmtree(f)
        return n, results, len(names), different

    with concurrent.futures.ThreadPoolExecutor(max(1, regress.JOBS - 2)) as pool:
        for n, results, count, different in pool.map(run, range(len(groups))):
            pictures += count
            if different or results[0] != results[1]:
                bad += 1
                print("%03d (%s): %s, %d of %d pictures differ, the first is %s" % (
                    n, " ".join("%06X" % (a | 0xC00000) for a in groups[n]), results, len(different), count, different[:1]))
    print("%d texts in %d runs, %d pictures; %d runs with trouble; %d s" % (len(long), len(groups), pictures, bad, time.time() - begin))
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
