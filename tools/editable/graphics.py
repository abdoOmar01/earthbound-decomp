"""Packed pictures. A block is a row of commands; the highest 3 bits say what to do, the others how many bytes, less one:

    0 the bytes that follow     1 one byte again and again      2 two bytes again and again     3 a byte that grows by one
    4 to 6 a copy of what was unpacked before, from the place in the next two bytes: as it is, with the bits of each byte in
    the other order, or backwards           7 a longer command: 3 bits what, 10 bits how many       $FF the end"""

REVERSED = [int("{:08b}".format(i)[::-1], 2) for i in range(256)]


def unpack(rom, at):
    """-> the bytes, and where the block ends"""
    at &= 0x3FFFFF
    out = bytearray()
    while rom[at] != 0xFF:
        what, count = rom[at] >> 5, (rom[at] & 0x1F) + 1
        if what == 7:
            what, count = rom[at] >> 2 & 7, ((rom[at] & 3) << 8 | rom[at + 1]) + 1
            at += 1
        at += 1
        if what == 0:
            out += rom[at:at + count]
            at += count
        elif what == 1:
            out += rom[at:at + 1] * count
            at += 1
        elif what == 2:
            out += rom[at:at + 2] * count
            at += 2
        elif what == 3:
            out += bytes((rom[at] + i) & 0xFF for i in range(count))
            at += 1
        else:
            place = rom[at] << 8 | rom[at + 1]
            at += 2
            for i in range(count):
                if what == 6:
                    out.append(out[place - i])
                else:
                    out.append(out[place + i] if what == 4 else REVERSED[out[place + i]])
    return bytes(out), at + 1


def pack(data):
    """-> a block; only repeated bytes and copies of what came before are made shorter"""
    out, plain, i, seen = bytearray(), bytearray(), 0, {}

    def command(what, count):
        count -= 1
        out.extend([what << 5 | count] if count < 32 else [0xE0 | what << 2 | count >> 8, count & 0xFF])

    def rest():
        for k in range(0, len(plain), 1024):
            part = plain[k:k + 1024]
            command(0, len(part))
            out.extend(part)
        plain.clear()

    while i < len(data):
        same = 1
        while same < 1024 and i + same < len(data) and data[i + same] == data[i]:
            same += 1
        best, place = 0, 0
        for p in seen.get(data[i:i + 4], [])[-32:]:
            n = 4
            while n < 1024 and i + n < len(data) and data[p + n] == data[i + n]:
                n += 1
            if n > best and p < 0x10000:
                best, place = n, p
        n = max(same if same > 2 else 0, best)
        if n > 3 or same > 2:
            rest()
            if same >= best:
                command(1, same)
                out.append(data[i])
                n = same
            else:
                command(4, best)
                out.extend(place.to_bytes(2, "big"))
        else:
            n = 1
            plain.append(data[i])
        for k in range(i, i + n):
            seen.setdefault(data[k:k + 4], []).append(k)
        i += n
    rest()
    return bytes(out) + b"\xFF"
