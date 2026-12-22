"""Pack plain-text VBA modules into a vbaProject.bin, without Excel.

Excel only lets other programs add macros when "Trust access to the VBA project object model" is
switched on. Writing the file directly avoids loosening that setting and keeps the macro as readable
text in git. Formats: [MS-OVBA] (VBA project, compression) and [MS-CFB] (OLE container).
"""
from __future__ import annotations

import struct

CODEPAGE = "cp1252"
PROJECT_ID = "{7B1C2F64-3D0A-4E55-9A61-5C2E8F90A1D3}"
WORKBOOK_BASE = "0{00020819-0000-0000-C000-000000000046}"
SHEET_BASE = "0{00020820-0000-0000-C000-000000000046}"


# ---------------------------------------------------------------- compression, MS-OVBA 2.4.1

def _token_bits(position: int) -> int:
    """Bits used for the copy offset at this position inside a 4096-byte chunk."""
    return max((position - 1).bit_length(), 4)


def compress(data: bytes) -> bytes:
    out = bytearray(b"\x01")
    for start in range(0, len(data), 4096):
        chunk = data[start:start + 4096]
        body = bytearray()
        pos = 0
        while pos < len(chunk):
            flags, group = 0, bytearray()
            for bit in range(8):
                if pos >= len(chunk):
                    break
                best_len = best_off = 0
                if pos:
                    bits = _token_bits(pos)
                    longest = min((0xFFFF >> bits) + 3, len(chunk) - pos)
                    size = 3
                    while size <= longest:
                        found = chunk.rfind(chunk[pos:pos + size], 0, pos + size - 1)
                        if found < 0:
                            break
                        best_len, best_off = size, pos - found
                        size += 1
                if best_len:
                    flags |= 1 << bit
                    group += struct.pack("<H", ((best_off - 1) << (16 - bits)) | (best_len - 3))
                    pos += best_len
                else:
                    group.append(chunk[pos])
                    pos += 1
            body.append(flags)
            body += group
        if len(body) > 4096:
            raise ValueError("Chunk does not compress")
        out += struct.pack("<H", 0xB000 | (len(body) - 1)) + body
    return bytes(out)


def decompress(data: bytes) -> bytes:
    if data[0] != 1:
        raise ValueError("Not an MS-OVBA compressed container")
    out, pos = bytearray(), 1
    while pos < len(data):
        header = struct.unpack_from("<H", data, pos)[0]
        end = min(pos + (header & 0x0FFF) + 3, len(data))
        pos += 2
        start = len(out)
        if not header & 0x8000:
            out += data[pos:end]
            pos = end
            continue
        while pos < end:
            flags = data[pos]
            pos += 1
            for bit in range(8):
                if pos >= end:
                    break
                if flags >> bit & 1:
                    token = struct.unpack_from("<H", data, pos)[0]
                    pos += 2
                    bits = _token_bits(len(out) - start)
                    offset = (token >> (16 - bits)) + 1
                    for _ in range((token & (0xFFFF >> bits)) + 3):
                        out.append(out[-offset])
                else:
                    out.append(data[pos])
                    pos += 1
    return bytes(out)


# ---------------------------------------------------------------- project streams

def _obfuscate(payload: bytes, seed: int) -> str:
    """MS-OVBA 2.4.3.2. Excel expects these fields even when the project has no password."""
    key = sum(PROJECT_ID.encode()) & 0xFF
    out = [seed, seed ^ 2, seed ^ key]
    plain, enc1, enc2 = key, out[2], out[1]
    for value in b"\x00" * ((seed & 6) // 2) + struct.pack("<I", len(payload)) + payload:
        enc = value ^ ((enc2 + plain) & 0xFF)
        out.append(enc)
        plain, enc2, enc1 = value, enc1, enc
    return bytes(out).hex().upper()


def _record(rec_id: int, payload: bytes) -> bytes:
    return struct.pack("<HI", rec_id, len(payload)) + payload


def _pair(rec_id: int, unicode_id: int, text: str) -> bytes:
    return _record(rec_id, text.encode(CODEPAGE)) + _record(unicode_id, text.encode("utf-16-le"))


def _dir_stream(modules: list[tuple[str, str, bool]]) -> bytes:
    libid = rb"*\G{00020430-0000-0000-C000-000000000046}#2.0#0#C:\Windows\System32\stdole2.tlb#OLE Automation"
    out = _record(0x01, struct.pack("<I", 1))                 # 32-bit Windows project, also read by 64-bit Excel
    out += _record(0x02, struct.pack("<I", 0x409)) + _record(0x14, struct.pack("<I", 0x409))
    out += _record(0x03, struct.pack("<H", 1252)) + _record(0x04, b"VBAProject")
    out += _pair(0x05, 0x40, "") + _record(0x06, b"") + _record(0x3D, b"")
    out += _record(0x07, bytes(4)) + _record(0x08, bytes(4))
    out += struct.pack("<HIIH", 0x09, 4, 1, 0) + _pair(0x0C, 0x3C, "")
    out += _pair(0x16, 0x3E, "stdole") + _record(0x0D, struct.pack("<I", len(libid)) + libid + bytes(6))
    out += _record(0x0F, struct.pack("<H", len(modules))) + _record(0x13, b"\xff\xff")
    for name, _, is_document in modules:
        out += _pair(0x19, 0x47, name) + _pair(0x1A, 0x32, name) + _pair(0x1C, 0x48, "")
        out += _record(0x31, bytes(4)) + _record(0x1E, bytes(4)) + _record(0x2C, b"\xff\xff")
        out += _record(0x22 if is_document else 0x21, b"") + _record(0x2B, b"")
    return out + _record(0x10, b"")


def _document_source(name: str, base: str) -> str:
    return (
        f'Attribute VB_Name = "{name}"\r\nAttribute VB_Base = "{base}"\r\n'
        "Attribute VB_GlobalNameSpace = False\r\nAttribute VB_Creatable = False\r\n"
        "Attribute VB_PredeclaredId = True\r\nAttribute VB_Exposed = True\r\n"
        "Attribute VB_TemplateDerived = False\r\nAttribute VB_Customizable = True\r\n"
    )


def build_vba_project(modules: dict[str, str], sheet_code_names: list[str]) -> bytes:
    """Return vbaProject.bin for the given standard modules plus the empty workbook/sheet modules."""
    mods = [("ThisWorkbook", _document_source("ThisWorkbook", WORKBOOK_BASE), True)]
    mods += [(n, _document_source(n, SHEET_BASE), True) for n in sheet_code_names]
    mods += [(n, "\r\n".join(src.splitlines()) + "\r\n", False) for n, src in modules.items()]

    project = [f'ID="{PROJECT_ID}"']
    project += [f"Document={n}/&H00000000" if doc else f"Module={n}" for n, _, doc in mods]
    project += [
        'Name="VBAProject"', 'HelpContextID="0"', 'VersionCompatible32="393222000"',
        f'CMG="{_obfuscate(bytes(4), 0x1C)}"', f'DPB="{_obfuscate(bytes(1), 0x38)}"',
        f'GC="{_obfuscate(bytes([0xFF]), 0x54)}"', "", "[Host Extender Info]",
        "&H00000001={3832D640-CF90-11CF-8E43-00A0C911005A};VBE;&H00000000", "", "[Workspace]",
    ]
    project += [f"{n}=0, 0, 0, 0, C" for n, _, _ in mods]
    name_map = b"".join(n.encode(CODEPAGE) + b"\0" + n.encode("utf-16-le") + b"\0\0" for n, _, _ in mods) + b"\0\0"

    vba = {"dir": compress(_dir_stream(mods)), "_VBA_PROJECT": bytes.fromhex("CC61FFFF000000")}
    vba |= {n: compress(src.encode(CODEPAGE)) for n, src, _ in mods}
    return _write_cfb({"VBA": vba, "PROJECT": "\r\n".join(project).encode(CODEPAGE) + b"\r\n", "PROJECTwm": name_map})


# ---------------------------------------------------------------- OLE container, MS-CFB

FREE, END, FAT_SECTOR = 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFD


def _write_cfb(tree: dict) -> bytes:
    entries: list[dict] = []

    def add(name: str, kind: int, data: bytes = b"") -> int:
        entries.append({"name": name, "kind": kind, "data": data, "left": FREE, "right": FREE, "child": FREE,
                        "start": END if kind != 1 else 0, "size": len(data)})
        return len(entries) - 1

    def add_children(parent: int, children: dict) -> None:
        ids = [add(n, 1) if isinstance(v, dict) else add(n, 2, v) for n, v in children.items()]
        for i, v in zip(ids, children.values()):
            if isinstance(v, dict):
                add_children(i, v)
        ids.sort(key=lambda i: (len(entries[i]["name"]), entries[i]["name"].upper()))

        def balance(part: list[int]) -> int:
            if not part:
                return FREE
            mid = len(part) // 2
            entries[part[mid]]["left"] = balance(part[:mid])
            entries[part[mid]]["right"] = balance(part[mid + 1:])
            return part[mid]

        entries[parent]["child"] = balance(ids)

    root = add("Root Entry", 5)
    add_children(root, tree)

    fat: list[int] = []
    sectors = bytearray()

    def store(data: bytes) -> int:
        count = -(-len(data) // 512)
        if not count:
            return END
        first = len(fat)
        fat.extend([*range(first + 1, first + count), END])
        sectors.extend(data.ljust(count * 512, b"\0"))
        return first

    mini, mini_fat = bytearray(), []
    for e in entries:
        if e["kind"] != 2 or not e["data"]:
            continue
        if e["size"] >= 4096:
            e["start"] = store(e["data"])
        else:                                                 # small streams share the 64-byte "mini" area
            count = -(-e["size"] // 64)
            e["start"] = len(mini_fat)
            mini_fat.extend([*range(e["start"] + 1, e["start"] + count), END])
            mini.extend(e["data"].ljust(count * 64, b"\0"))
    entries[root]["start"], entries[root]["size"] = store(bytes(mini)), len(mini)

    def pack_table(values: list[int]) -> bytes:
        size = -(-len(values) // 128) * 128
        return struct.pack(f"<{size}I", *values, *[FREE] * (size - len(values)))

    mini_table = pack_table(mini_fat)
    mini_start = store(mini_table)

    directory = bytearray()
    for e in entries:
        name = (e["name"] + "\0").encode("utf-16-le")
        directory += name.ljust(64, b"\0") + struct.pack("<HBB", len(name), e["kind"], 1)
        directory += struct.pack("<III", e["left"], e["right"], e["child"]) + bytes(36)
        directory += struct.pack("<IQ", e["start"], e["size"])
    while len(directory) % 512:
        directory += bytes(68) + struct.pack("<III", FREE, FREE, FREE) + bytes(48)
    dir_start = store(bytes(directory))

    fat_count = 1
    while fat_count * 128 < len(fat) + fat_count:
        fat_count += 1
    if fat_count > 109:
        raise ValueError("VBA project too large for this writer")
    fat_start = len(fat)
    fat.extend([FAT_SECTOR] * fat_count)
    sectors.extend(pack_table(fat))

    header = bytes.fromhex("D0CF11E0A1B11AE1") + bytes(16)
    header += struct.pack("<HHHHH6xIIIIIIIII", 0x3E, 3, 0xFFFE, 9, 6, 0, fat_count, dir_start, 0, 4096,
                          mini_start, len(mini_table) // 512, END, 0)
    difat = [*range(fat_start, fat_start + fat_count)]
    header += struct.pack("<109I", *difat, *[FREE] * (109 - fat_count))
    return header + bytes(sectors)


def read_cfb(blob: bytes) -> dict[str, bytes]:
    """Return every stream in an OLE file by name (names are unique in a VBA project)."""
    sector = 1 << struct.unpack_from("<H", blob, 30)[0]
    fat_count, dir_start = struct.unpack_from("<II", blob, 44)
    mini_start = struct.unpack_from("<I", blob, 60)[0]

    def at(i: int) -> bytes:
        return blob[(i + 1) * sector:(i + 2) * sector]

    fat: list[int] = []
    for i in struct.unpack_from("<109I", blob, 76)[:fat_count]:
        fat += struct.unpack(f"<{sector // 4}I", at(i))

    def chain(i: int) -> bytes:
        out = bytearray()
        while i < FAT_SECTOR - 1:
            out += at(i)
            i = fat[i]
        return bytes(out)

    directory = chain(dir_start)
    raw_mini = chain(mini_start)
    mini_fat = struct.unpack(f"<{len(raw_mini) // 4}I", raw_mini)
    streams: dict[str, bytes] = {}
    mini = b""
    for p in range(0, len(directory), 128):
        size_of_name, kind = struct.unpack_from("<HB", directory, p + 64)
        start, size = struct.unpack_from("<IQ", directory, p + 116)
        if kind == 5:
            mini = chain(start)
        elif kind == 2:
            name = directory[p:p + size_of_name - 2].decode("utf-16-le")
            if size >= 4096:
                streams[name] = chain(start)[:size]
            else:
                out = bytearray()
                while start < FAT_SECTOR - 1 and len(out) < size:
                    out += mini[start * 64:start * 64 + 64]
                    start = mini_fat[start]
                streams[name] = bytes(out[:size])
    return streams


def module_source(vba_project: bytes, name: str) -> str:
    """Read a module's source text back, including from a file that Excel has re-saved."""
    streams = read_cfb(vba_project)
    directory = decompress(streams["dir"])
    marker = _record(0x1A, name.encode(CODEPAGE))
    offset_at = directory.index(struct.pack("<HI", 0x31, 4), directory.index(marker)) + 6
    offset = struct.unpack_from("<I", directory, offset_at)[0]
    return decompress(streams[name][offset:]).decode(CODEPAGE)
