"""The commands of the game's text scripts. Both ROMs have the same ones.

A text is a row of bytes: from $50 on letters, below that commands. $18 to $1F have a second byte that says which.
The lengths were read from the code that carries the commands out ($C1:86B1 and the functions it chooses).
"""

# bytes that follow the command
LENGTHS = {0x04: 2, 0x05: 2, 0x06: 6, 0x07: 2, 0x08: 4, 0x0A: 4, 0x0B: 1, 0x0C: 1, 0x0D: 1, 0x0E: 1, 0x10: 1, 0x15: 1, 0x16: 1, 0x17: 1}
_SECOND = {      # behind the second byte: "number:length"
    0x18: "01:1 03:1 05:2 07:1 08:1 09:1 0D:2",
    0x19: "05:3 10:1 11:1 16:2 18:1 19:2 1A:1 1B:1 1C:2 1D:2 21:1 22:4 23:5 24:5 25:1 26:1 27:1 28:1",
    0x1A: "00:17 01:17 05:2 06:1",
    0x1B: "02:4 03:4",
    0x1C: "00:1 01:1 02:1 03:1 05:1 06:1 07:1 08:1 09:1 0A:4 0B:4 0C:1 11:1 12:1 13:2 14:1 15:1",
    0x1D: "00:2 01:2 02:1 03:1 04:2 05:2 06:4 07:4 08:2 09:2 0A:1 0B:1 0C:2 0D:3 0E:2 0F:2 10:2 11:2 12:2 13:2 14:4 15:2 17:4 18:1 19:1 "
          "21:1 23:1 24:1",
    0x1E: "00:2 01:2 02:2 03:2 04:2 05:2 06:2 07:2 08:2 09:5 0A:2 0B:2 0C:2 0D:2 0E:2",
    0x1F: "00:2 01:1 02:1 04:1 07:1 11:1 12:1 13:2 14:1 15:5 16:3 17:5 18:7 19:7 1A:3 1B:2 1C:2 1D:1 1E:3 1F:3 20:2 21:1 23:2 40:2 41:1 "
          "52:1 60:1 62:1 63:4 66:6 67:1 71:2 81:2 83:2 D0:1 D2:1 D3:1 E1:3 E4:3 E5:1 E6:2 E7:2 E8:1 E9:2 EA:2 EB:2 EC:2 EE:2 EF:2 F1:4 F2:4 "
          "F3:3 F4:2",
}
SECOND = {c: {int(p[:2], 16): int(p[3:]) for p in v.split()} for c, v in _SECOND.items()}
POINTERS = {0x06: 3, 0x08: 1, 0x0A: 1, (0x1B, 2): 2, (0x1B, 3): 2, (0x1F, 0x63): 2, (0x1F, 0x66): 4}      # where one stands

END, LINE, NEW_LINE, ASK, CHOICE = 0x02, 0x00, 0x01, 0x03, 0x19
DICTIONARY = (0x15, 0x16, 0x17)

# Commands that belong to a message: what they print or how it appears. All others end it.
NAMES = {
    (0x01,): "newline", (0x03,): "ask", (0x13,): "wait", (0x14,): "prompt", (0x10,): "pause", (0x12,): "erase", (0x1F, 0x02): "sound",
    (0x1C, 0x00): "color", (0x1C, 0x01): "value", (0x1C, 0x02): "member", (0x1C, 0x03): "sign", (0x1C, 0x05): "item", (0x1C, 0x06): "place",
    (0x1C, 0x08): "picture", (0x1C, 0x09): "digits", (0x1C, 0x0A): "number", (0x1C, 0x0B): "money", (0x1C, 0x0D): "attacker",
    (0x1C, 0x0E): "target", (0x1C, 0x0F): "amount", (0x1C, 0x12): "psi",
}
PRINTS = {"value", "member", "sign", "item", "place", "picture", "number", "money", "attacker", "target", "amount", "psi"}
CODES = {n: k for k, n in NAMES.items()}


def pointer(rom, at):
    return rom[at] | rom[at + 1] << 8 | rom[at + 2] << 16


def step(rom, at):
    """the command or letter at an offset -> offset behind it, [(place of a pointer, address)]"""
    c = rom[at]
    if c >= 0x20:
        return at + 1, []
    if c == 0x09:                                       # as many addresses as its first byte says
        n = rom[at + 1]
        return at + 2 + 4 * n, [(at + 2 + 4 * i, pointer(rom, at + 2 + 4 * i)) for i in range(n)]
    if c < 0x18:
        end, key = at + 1 + LENGTHS.get(c, 0), c
    else:
        s = rom[at + 1]
        if (c, s) == (0x1F, 0xC0):
            n = rom[at + 2]
            return at + 3 + 4 * n, [(at + 3 + 4 * i, pointer(rom, at + 3 + 4 * i)) for i in range(n)]
        if (c, s) == (0x19, 0x02):                      # a choice: its text up to 2, or up to 1 and an address
            end = at + 2
            while rom[end] not in (1, 2):
                end += 1
            return (end + 1, []) if rom[end] == 2 else (end + 6, [(end + 1, pointer(rom, end + 1))])
        end, key = at + 2 + SECOND.get(c, {}).get(s, 0), (c, s)
        if c == 0x1A and s < 2:
            return end, [(at + 2 + 4 * i, pointer(rom, at + 2 + 4 * i)) for i in range(4)]
    return end, [(at + POINTERS[key], pointer(rom, at + POINTERS[key]))] if key in POINTERS else []


def name_of(rom, at):
    """name of a command that belongs to a message, or None"""
    c = rom[at]
    return NAMES.get((c,)) if c < 0x18 else NAMES.get((c, rom[at + 1]))
