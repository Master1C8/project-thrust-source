"""Apply reviewed UI wording and extend the existing font cluster table."""

from io import BytesIO
from itertools import groupby
import struct
import unicodedata
from zipfile import ZipFile


def script_role(char):
    if unicodedata.category(char)[0] not in "LM":
        return None
    for start, end, sample in ((0x600, 0x8FF, "ب"), (0x900, 0x97F, "क"), (0xE00, 0xE7F, "ก")):
        if start <= ord(char) <= end:
            return ord(sample)
    return None


def extend_shape_map(shape_map, additions, values):
    with shape_map.open("rb") as source:
        role_count, run_count = struct.unpack("<II", source.read(8))
        roles = dict(struct.unpack("<IH", source.read(6)) for _ in range(role_count))
        words = set()
        for _ in range(run_count):
            length, clusters = struct.unpack("<HH", source.read(4))
            words.add(source.read(length * 2).decode("utf-16le"))
            source.seek(clusters * 6, 1)
        if source.tell() != shape_map.stat().st_size:
            raise ValueError("Unexpected data after the font cluster table")

    encoded = bytearray()
    for word, entries in additions.items():
        role = script_role(word[0]) if word else None
        if word in words or not entries or role is None or any(
            roles.get(code) != role or not 0 <= offset < len(word) for code, offset in entries
        ) or sorted({offset for _, offset in entries}) != [offset for _, offset in entries]:
            raise ValueError(f"Invalid font cluster extension: {word}")
        utf16 = word.encode("utf-16le")
        encoded.extend(struct.pack("<HH", len(utf16) // 2, len(entries)))
        encoded.extend(utf16)
        for code, offset in entries:
            encoded.extend(struct.pack("<IH", code, offset))
        words.add(word)

    for value in values:
        for role, run in groupby(value, script_role):
            if role is not None and (word := "".join(run)) not in words:
                raise ValueError(f"No shaped font coverage for {word}")
    with shape_map.open("r+b") as target:
        target.seek(4)
        target.write(struct.pack("<I", run_count + len(additions)))
        target.seek(0, 2)
        target.write(encoded)


def read_menu_entries(pack, keys, names=("Menus.txt", "UIReplacements.txt", "CustomReplacements.txt")):
    existing = {}
    for name in names:
        if name not in pack.namelist():
            continue
        for line in pack.read(name).decode("utf-8-sig").splitlines():
            key, marker, value = line.partition("=")
            key = key.strip()
            if marker and key in keys:
                existing.setdefault(key, set()).add(value.strip())
    return existing


def approved_menus(path, keys):
    with ZipFile(path) as pack:
        entries = read_menu_entries(pack, keys)
    if any(len(entries.get(key, ())) != 1 for key in keys):
        raise ValueError(f"Missing or conflicting approved menu wording in {path.name}")
    return {key: next(iter(entries[key])) for key in keys}


def update_interface_pack(path, menus, extra_name, height=None, *, hints=None):
    edits = {}
    with ZipFile(path) as pack:
        entries = pack.infolist()
        if len(entries) != len({entry.filename for entry in entries}):
            raise ValueError(f"Duplicate member in {path.name}")
        for filename, additions in (("Menus.txt", menus), ("Hints.txt", hints)):
            if not additions:
                continue
            native = pack.read(filename)
            existing = read_menu_entries(pack, additions, (
                "Menus.txt", "Hints.txt", "Inventory.txt", "Locations.txt", "UIReplacements.txt", "CustomReplacements.txt"))
            new_lines = []
            for key, value in additions.items():
                if key in existing and existing[key] != {value}:
                    raise ValueError(f"Native entry conflicts at {key} in {path.name}")
                if key not in existing:
                    new_lines.append(f"{key}={value}")
            if new_lines:
                separator = b"\r\n" if b"\r\n" in native else b"\n"
                suffix = b"" if native.endswith((b"\r", b"\n")) else separator
                edits[filename] = native + suffix + separator.join(
                    line.encode("utf-8") for line in new_lines) + separator

        if height is not None:
            before = "\t".join(("ui", "contact.height", height["source"], height["before"])).encode()
            after = "\t".join(("ui", "contact.height", height["source"], height["after"])).encode()
            extra = pack.read(extra_name)
            if extra.splitlines().count(before) != 1:
                raise ValueError(f"Missing approved contact height entry in {path.name}")
            edits[extra_name] = extra.replace(before, after, 1)

        patched = BytesIO()
        with ZipFile(patched, "w") as output:
            for entry in entries:
                output.writestr(entry, edits.get(entry.filename, pack.read(entry)))
    path.write_bytes(patched.getvalue())
