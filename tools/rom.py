"""Loads the ROM. As a program: prints the path of the right one."""
import glob
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGLISH = "d67a8ef36ef616bc39306aa1b486e1bd3047815a"         # EarthBound (USA): the game is built from this one
JAPANESE = "8738cff9e38a8b86ae30bfe0e5fbcb2828c2b16e"        # MOTHER 2 (Japan): only to compare texts


def find_rom(sha1=ENGLISH, name="EarthBound (USA)"):
    """the right ROM in the project folder, whatever its name"""
    seen = []
    for p in sorted(glob.glob(os.path.join(glob.escape(ROOT), "*.s[fm]c"))):
        with open(p, "rb") as f:
            data = f.read()
        found = hashlib.sha1(data).hexdigest()
        if found == sha1:
            return p
        seen.append("%s has SHA-1 %s%s" % (os.path.basename(p), found, ", and a copier header of 512 bytes" if len(data) % 1024 == 512 else ""))
    raise SystemExit("Put the ROM of %s into %s\nIts SHA-1 must be %s: all addresses belong to it.\n%s"
                     % (name, ROOT, sha1, "\n".join(seen) or "There is no .sfc or .smc file."))


def offset(address):
    """place in the ROM of what the processor sees at a 24-bit address; None = no ROM there"""
    bank, a = address >> 16, address & 0xFFFF
    if bank in (0x7E, 0x7F) or not (bank & 0x40 or a >= 0x8000) or address & 0x3FFFFF >= 0x300000:
        return None
    return address & 0x3FFFFF


def load(sha1=ENGLISH, name="EarthBound (USA)"):
    with open(find_rom(sha1, name), "rb") as f:
        return f.read()


if __name__ == "__main__":
    sys.stdout.write(find_rom())
