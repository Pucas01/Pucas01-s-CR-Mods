import struct
import sys
from pathlib import Path

HEADER_SIZE = 0x20
NODE_ENTRY = 16
FILE_ENTRY = 20
DIRECTORY_FLAG = 0x200
YAZ0_HEADER = 16


def yaz0(d):
    size = struct.unpack('>I', d[4:8])[0]
    out = bytearray()
    p = YAZ0_HEADER
    while len(out) < size:
        flags = d[p]
        p += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if flags & (0x80 >> bit):
                out.append(d[p])
                p += 1
                continue
            b1, b2 = d[p], d[p + 1]
            p += 2
            distance = ((b1 & 15) << 8 | b2) + 1
            length = b1 >> 4
            if length == 0:
                length = d[p] + 18
                p += 1
            else:
                length += 2
            for _ in range(length):
                out.append(out[-distance])
    return bytes(out)


def rarc(d):
    if d[:4] == b'Yaz0':
        d = yaz0(d)
    node_count, node_off, _, file_off, _, string_off = struct.unpack(
        '>IIIIII', d[HEADER_SIZE : HEADER_SIZE + 24]
    )
    data_base = HEADER_SIZE + struct.unpack('>I', d[12:16])[0]
    string_base = HEADER_SIZE + string_off

    def string(offset):
        end = d.index(b'\0', string_base + offset)
        return d[string_base + offset : end].decode('latin1')

    nodes = []
    for i in range(node_count):
        o = HEADER_SIZE + node_off + i * NODE_ENTRY
        _, name_off, _, count, first = struct.unpack('>4sIHHI', d[o : o + NODE_ENTRY])
        nodes.append((string(name_off), count, first))
    files = {}

    def walk(index, path):
        _, count, first = nodes[index]
        for k in range(count):
            o = HEADER_SIZE + file_off + (first + k) * FILE_ENTRY
            _, _, flags, name_off, start, size = struct.unpack('>HHHHII', d[o : o + 16])
            name = string(name_off)
            if name in ('.', '..'):
                continue
            if flags & DIRECTORY_FLAG:
                walk(start, path + name + '/')
            else:
                files[path + name] = d[data_base + start : data_base + start + size]

    walk(0, nodes[0][0] + '/')
    return files


def main(argv):
    files = rarc(Path(argv[1]).read_bytes())
    for name, data in files.items():
        print(name, len(data))
    if len(argv) > 2:
        for name, data in files.items():
            target = Path(argv[2]) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)


if __name__ == '__main__':
    main(sys.argv)
