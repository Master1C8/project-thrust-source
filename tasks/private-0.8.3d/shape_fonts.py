"""Compile OpenType-shaped display clusters without modifying the LangPacks."""

from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unicodedata import category
from zipfile import ZipFile
import json
import re
import struct

from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
import uharfbuzz as hb

from port import ARCHIVE, HERE, fingerprint, match, read_json

FACES = {
    "Hebr": ((0x0590, 0x05FF), "NotoSansHebrew-Regular.ttf", ("he",)),
    "Arab": ((0x0600, 0x08FF), "NotoSansArabicLatin-Regular.ttf", ("ar", "fa")),
    "Deva": ((0x0900, 0x097F), "NotoSansDevanagariLatin-Regular.ttf", ("hi",)),
    "Thai": ((0x0E00, 0x0E7F), "NotoSansThaiLatin-Regular.ttf", ("th",)),
}
JOINERS = "\u200c\u200d"
FILLER = 0xE200
END_PUA = 0xF000
# Independent witnesses for joining, bidi and marks. Used only by the renderer probe.
WITNESSES = {
    "ar": "العربية السَّلَامُ عليكم (Sonic 12/34) رقم 2026، اختبار السطر الطويل والنص المختلط. السطر الثاني أقصر.",
    "fa": "فارسی می‌روم و بررسی می‌کنم (Sonic 12/34) شماره 2026، آزمایش متن ترکیبی. خط دوم کوتاه است.",
    "he": "עִבְרִית שָׁלוֹם (Sonic 12/34) מספר 2026, בדיקה של סדר הקריאה ושל עטיפת השורות. שורה קצרה.",
    "hi": "हिन्दी — शक्ति, प्रार्थना, दृष्टि और क्षितिज।",
    "th": "ไทย — ผู้ที่รู้เรื่องนี้กำลังตั้งใจอ่านภาษาไทย",
}


def script_of(ch):
    if category(ch)[0] not in "LM":
        return None
    for script, (bounds, _, _) in FACES.items():
        if bounds[0] <= ord(ch) <= bounds[1]:
            return script
    return None


def collect_runs(text, scripts):
    spans = defaultdict(set)
    for span in re.split(r"<[^<>\n]*>|[\t\r\n]", text):
        start = 0
        while start < len(span):
            script = script_of(span[start])
            if script not in scripts:
                start += 1
                continue
            end = start + 1
            while end < len(span) and (script_of(span[end]) == script or span[end] in JOINERS):
                end += 1
            spans[script].add(span[start:end])
            start = end
    return spans


def shape_word(font, names, script, word):
    buf = hb.Buffer()
    buf.add_codepoints(list(map(ord, word)))
    buf.script = script
    buf.direction = "rtl" if script in ("Arab", "Hebr") else "ltr"
    buf.language = {"Arab": "ar", "Hebr": "he", "Deva": "hi", "Thai": "th"}[script]
    hb.shape(font, buf)
    clusters = {}
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions, strict=True):
        if info.codepoint == 0:
            raise ValueError(f"Missing source glyph for {script}: U+{ord(word[info.cluster]):04X}")
        clusters.setdefault(info.cluster, []).append(
            (names[info.codepoint], pos.x_advance, pos.x_offset, pos.y_offset)
        )
    return sorted(clusters.items())


def add_cluster(face, glyphs, name, shaped):
    pen = TTGlyphPen(glyphs)
    advance = 0
    for glyph, dx, x, y in shaped:
        if x or y or advance:
            glyphs[glyph].draw(TransformPen(pen, (1, 0, 0, 1, x + advance, y)))
        else:
            glyphs[glyph].draw(pen)
        advance += dx
    result = pen.glyph()
    result.recalcBounds(face["glyf"])
    face["glyf"][name] = result
    face["hmtx"][name] = (advance, getattr(result, "xMin", 0))


def compile_face(source, output, script, words, next_codepoint):
    face = TTFont(source, recalcTimestamp=False)
    names = face.getGlyphOrder().copy()
    font = hb.Font(hb.Face(source.read_bytes()))
    glyphs = face.getGlyphSet()
    cmap = face.getBestCmap()
    generated = {}
    encodings = {}
    roles = {}
    for word in sorted(words):
        codes = []
        for offset, shaped in shape_word(font, names, script, word):
            shape = tuple(shaped)
            if shape not in generated:
                code = next_codepoint + len(generated)
                name = f"thrust{code:X}"
                add_cluster(face, glyphs, name, shape)
                generated[shape] = (code, name)
                roles[code] = {"Arab": "ب", "Hebr": "א", "Deva": "क", "Thai": "ก"}[script]
            codes.append((generated[shape][0], offset))
        encodings[word] = codes
    added = {code: name for code, name in generated.values()}
    if next_codepoint + len(added) > END_PUA or any(code in cmap for code in range(FILLER, END_PUA)):
        raise ValueError("Display clusters collide with an existing private-use range")
    if script == "Hebr":
        add_cluster(face, glyphs, "thrustFiller", ())
        added[FILLER] = "thrustFiller"
    face.setGlyphOrder(names + list(added.values()))
    for table in face["cmap"].tables:
        if table.isUnicode() and table.format in (4, 12):
            table.cmap.update(added)
    family = f"THRUST {script} Display"
    for record in face["name"].names:
        replacements = {
            1: family, 2: "Regular", 3: family + " 1.0", 4: family + " Regular",
            6: family.replace(" ", "") + "-Regular", 16: family, 17: "Regular",
        }
        if record.nameID in replacements:
            record.string = replacements[record.nameID].encode(record.getEncoding())
    face.save(output)
    with TTFont(output) as saved:
        for code, name in added.items():
            if saved.getBestCmap().get(code) != name or saved["hmtx"][name] != face["hmtx"][name]:
                raise ValueError(f"Display cmap or advance failed read-back: {code:X}")
    return encodings, roles


def build_shaped_fonts(packs, output, report, provenance):
    if output.exists():
        raise FileExistsError(output)
    roster = {}
    words = defaultdict(set)
    weekday_source = HERE.parents[1] / "extra-text/Runtime/Weekdays.tsv"
    weekdays = dict(row.split("\t", 1) for row in weekday_source.read_text(encoding="utf-8").splitlines())
    for code in sorted(WITNESSES):
        record = report["locales"][code]
        pack = match(packs / record["output"], record["sha256"])
        roster[code] = record["sha256"]
        scripts = {script for script, (_, _, codes) in FACES.items() if code in codes}
        with ZipFile(pack) as zipped:
            for name in zipped.namelist():
                if name.endswith((".txt", ".tsv")):
                    for script, runs in collect_runs(zipped.read(name).decode("utf-8-sig"), scripts).items():
                        words[script].update(runs)
        for script, runs in collect_runs(WITNESSES[code] + "\n" + weekdays[code], scripts).items():
            words[script].update(runs)
    pins = read_json(HERE / "fonts/sources.json")["inputs"]
    pins.update(read_json(HERE / "fonts/hebrew-source.json")["inputs"])
    with TemporaryDirectory(prefix=".shape-", dir=output.parent) as temp:
        stage = Path(temp) / "generated"
        stage.mkdir()
        encodings, roles, fonts = {}, {}, {}
        for script, (_, name, _) in FACES.items():
            source = match(HERE / "fonts" / name, pins[name]["sha256"])
            face_path = stage / name
            encoded, mapped = compile_face(source, face_path, script, words[script], FILLER + 1 + len(roles))
            encodings.update(encoded)
            roles.update(mapped)
            fonts[name] = {"source_sha256": pins[name]["sha256"], "sha256": fingerprint(face_path),
                           "script": script, "runs": len(encoded), "clusters": len(mapped)}
        # Little-endian BinaryReader layout, UTF-16 logical keys and one scalar per shaped cluster.
        with (stage / "shape-map.bin").open("xb") as stream:
            stream.write(struct.pack("<II", len(roles), len(encodings)))
            for code, role in roles.items():
                stream.write(struct.pack("<IH", code, ord(role)))
            for word, encoded in encodings.items():
                key = word.encode("utf-16-le")
                stream.write(struct.pack("<HH", len(key) // 2, len(encoded)))
                stream.write(key)
                for code, offset in encoded:
                    stream.write(struct.pack("<IH", code, len(word[:offset].encode("utf-16-le")) // 2))
        (stage / "shape-build.json").write_text(json.dumps({
            **provenance, "packs": roster, "fonts": fonts,
            "map_sha256": fingerprint(stage / "shape-map.bin"),
        }, indent=2) + "\n", encoding="utf-8")
        stage.rename(output)
    print(f"Compiled {len(roles)} clusters for {len(encodings)} distinct script runs.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("packs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = read_json(args.packs / "build-report.json")
    if report["version"] != "0.8.3d" or report["archive_sha256"] != ARCHIVE:
        raise ValueError("Shaping requires the pinned 0.8.3d pack set")
    build_shaped_fonts(args.packs, args.output, report, {"archive_sha256": ARCHIVE})


if __name__ == "__main__":
    main()
