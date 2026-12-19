"""Read-only indexer for Shark's pinned Unity 2022.3 IL2CPP v31 WebGL build."""
import argparse
import csv
import gzip
import hashlib
import struct
from collections import defaultdict
from pathlib import Path
from fetch_build import DEST, HASHES

ROOT = Path(__file__).resolve().parents[1]
MODULE = DEST / "ShrekNeighbor.wasm"
ASSEMBLY = b"Assembly-CSharp.dll"


def u32(data, pos):
    return struct.unpack_from("<I", data, pos)[0]


def leb(data, pos):
    value = shift = 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, pos
        shift += 7


def web_files(data):
    if data.startswith(b"\x1f\x8b"):
        data = gzip.decompress(data)
    assert data[:16] == b"UnityWebData1.0\0"
    pos = 20
    while pos < u32(data, 16):
        start, size, length = struct.unpack_from("<III", data, pos)
        pos += 12
        yield data[pos:pos+length].decode(), data[start:start+size]
        pos += length


def wasm(data):
    # This build has only function imports, a single active element segment,
    # and active data segments with constant positive i32 offsets.
    if hashlib.sha256(data).hexdigest() != HASHES["wasm"]:
        raise ValueError("WASM does not match the pinned build")
    sections = {}
    pos = 8
    while pos < len(data):
        kind = data[pos]
        size, pos = leb(data, pos+1)
        sections[kind] = pos
        pos += size
    imports, _ = leb(data, sections[2])
    count, pos = leb(data, sections[10])
    bodies = {}
    for index in range(imports, imports+count):
        size, pos = leb(data, pos)
        bodies[index] = (pos, size)
        pos += size
    pos = sections[9]
    assert data[pos:pos+5] == b"\x01\x00\x41\x01\x0b"
    count, pos = leb(data, pos+5)
    table = [None]
    for _ in range(count):
        index, pos = leb(data, pos)
        table.append(index)
    memory = bytearray(32 << 20)
    count, pos = leb(data, sections[11])
    for _ in range(count):
        assert data[pos:pos+2] == b"\0\x41"
        addr, pos = leb(data, pos+2)
        assert data[pos] == 11
        size, pos = leb(data, pos+1)
        memory[addr:addr+size] = data[pos:pos+size]
        pos += size
    return memory, table, bodies


def find_all(data, value):
    pos = data.find(value)
    while pos >= 0:
        yield pos
        pos = data.find(value, pos+1)


def encode(n):
    return bytes([128 | (n & 127)]) + encode(n >> 7) if n >= 128 else bytes([n])


def sized(data):
    return encode(len(data)) + data


def named_module(path, aliases):
    # Append a standard WASM name section. Existing body offsets stay valid.
    names = bytearray(encode(len(aliases)))
    for index, labels in sorted(aliases.items()):
        label = labels[0] if len(labels) == 1 else f"shared_{len(labels)}_{labels[0]}"
        names.extend(encode(index) + sized(f"{label}__{index}".encode()))
    section = sized(b"name") + b"\x01" + sized(bytes(names))
    path.write_bytes(MODULE.read_bytes() + b"\0" + sized(section))


def scene_index(folder, bundle):
    import UnityPy
    env = UnityPy.load(bundle)
    with (folder/"components.tsv").open("w", newline="") as out:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(["file", "component_id", "script", "object_id", "object_name", "enabled"])
        for obj in env.objects:
            if obj.type.name != "MonoBehaviour":
                continue
            # The WebGL build omits custom type trees. Read only the common header.
            component = obj.read(check_read=False)
            if not component.m_Script:
                continue
            script = component.m_Script.read()
            if script.m_AssemblyName not in ("Assembly-CSharp", "Assembly-CSharp.dll"):
                continue
            go = component.m_GameObject
            writer.writerow([obj.assets_file.name, obj.path_id, script.m_ClassName, go.m_PathID,
                             go.read().m_Name if go else component.m_Name, component.m_Enabled])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, nargs="*", default=[DEST / "ShrekNeighbor.data"],
                        help="Unity web data file or ordered parts")
    parser.add_argument("-o", type=Path, default=ROOT / "build/index")
    parser.add_argument("--named", action="store_true", help="write a separate WASM with debug names")
    parser.add_argument("--scenes", action="store_true", help="index scene components (requires UnityPy)")
    args = parser.parse_args()
    files = dict(web_files(b"".join(p.read_bytes() for p in args.data)))
    meta = files["Il2CppData/Metadata/global-metadata.dat"]
    if hashlib.sha256(meta).hexdigest() != "97322c5ed0f3eedff9863fa13483a6d7ff2369b7aabd9cdcf918089d49d2b72c":
        parser.error("metadata does not match the pinned build")
    assert struct.unpack_from("<III", meta) == (0xFAB11BAF, 31, 256)
    mem, table, bodies = wasm(MODULE.read_bytes())

    def block(index):
        start, size = struct.unpack_from("<II", meta, 8+index*8)
        return meta[start:start+size]

    def records(index, fmt):
        return list(struct.iter_unpack("<"+fmt, block(index)))

    strings = block(2)

    def text(i):
        return strings[i:strings.index(0, i)].decode()

    types = records(19, "16i8HII")
    methods = records(5, "7i4H")
    params = records(10, "3i")
    fields = records(11, "3i")
    images = records(20, "10i")
    image, = [r for r in images if text(r[0]) == ASSEMBLY.decode()]
    first, count = image[2:4]
    indices = range(first, first+count)
    total = sum(types[i][16] for i in indices)
    # Il2CppMetadataRegistration has consecutive field-offset and size tables.
    matches = [p for p in find_all(mem, struct.pack("<I", len(types)))
               if u32(mem, p+8) == len(types) and p % 4 == 0]
    reg, = matches
    offsets = u32(mem, reg+4)
    type_table = u32(mem, reg-12)

    def typename(i):
        t = types[i]
        if t[3] >= 0:
            return resolve(t[3])+"+"+text(t[0])
        return ".".join(filter(None, [text(t[1]), text(t[0])]))

    def type_info(i):
        addr = u32(mem, type_table+4*i)
        return u32(mem, addr), u32(mem, addr+4)

    def resolve(i):
        value, flags = type_info(i)
        kind = flags >> 16 & 255
        if kind == 0x1d:
            return describe(value)+"[]"
        if kind == 0x15:
            return describe(u32(mem, value))
        if kind in (0x13, 0x1e, 0x0f, 0x14):
            return "type#"+str(i)
        return typename(value)

    def describe(addr):
        return resolve(by_addr[addr]) if addr in by_addr else "?"

    by_addr = {u32(mem, type_table+4*i): i for i in range(u32(mem, reg-16))}
    args.o.mkdir(parents=True, exist_ok=True)
    aliases = defaultdict(list)
    slots = {}
    with (args.o/"symbols.tsv").open("w", newline="") as out:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(["assembly", "type", "method", "token", "table", "function", "body_offset", "bytes"])
        for img in images:
            assembly = text(img[0])
            ids = range(img[2], img[2]+img[3])
            n = sum(types[i][16] for i in ids)
            # Il2CppCodeGenModule starts with (name pointer, method count, table pointer).
            module, = [m for addr in find_all(mem, assembly.encode()+b"\0")
                       for m in find_all(mem, struct.pack("<II", addr, n))]
            pointers = u32(mem, module+8)
            for i in ids:
                t = types[i]
                for j in range(t[9], t[9]+t[16]):
                    r = methods[j]
                    rid = r[6] & 0xffffff
                    assert r[1] == i and 1 <= rid <= n
                    slot = slots[j] = u32(mem, pointers+4*(rid-1))
                    fn = table[slot]
                    owner, method = typename(i), text(r[0])
                    if fn in bodies:
                        aliases[fn].append(owner+"::"+method)
                    writer.writerow([assembly, owner, method, hex(r[6]), slot, fn, *bodies.get(fn, ("", ""))])
    assert len(slots) == len(methods)
    if args.named:
        named_module(args.o/"debug.wasm", aliases)
    if args.scenes:
        scene_index(args.o, files["data.unity3d"])
    print(f"{len(images)} assemblies, {len(methods)} methods, {len(aliases)} named WASM functions")
    with (args.o/"methods.tsv").open("w", newline="") as m, (args.o/"fields.tsv").open("w", newline="") as f:
        mw, fw = [csv.writer(file, delimiter="\t", lineterminator="\n") for file in (m, f)]
        mw.writerow(["type", "method", "parameters", "returns", "static", "token", "table", "function", "body_offset", "bytes", "shared_by"])
        fw.writerow(["type", "field", "field_type", "storage", "offset"])
        mapped = set()
        for i in indices:
            t = types[i]
            owner = typename(i)
            assert resolve(t[2]) == owner
            for j in range(t[9], t[9]+t[16]):
                r = methods[j]
                slot = slots[j]
                fn = table[slot]
                if fn in bodies:
                    mapped.add(j)
                arguments = ", ".join(resolve(p[2])+" "+text(p[0]) for p in params[r[4]:r[4]+r[10]])
                mw.writerow([owner, text(r[0]), arguments, resolve(r[2]), bool(r[7] & 16),
                             hex(r[6]), slot, fn, *bodies.get(fn, ("", "")), len(aliases.get(fn, []))])
            base = u32(mem, offsets+4*i)
            for j in range(t[18]):
                field, type_id, _ = fields[t[8]+j]
                flags = type_info(type_id)[1]
                storage = "literal" if flags & 64 else "static" if flags & 16 else "instance"
                offset = u32(mem, base+4*j) if base and storage != "literal" else None
                fw.writerow([owner, text(field), resolve(type_id), storage, offset])
    print(f"{count} types, {len(mapped)}/{total} methods with WASM bodies. Output: {args.o}")


if __name__ == "__main__":
    main()
