"""Report static glyph coverage in the original Windows 0.8.3 assets."""

import argparse
from collections import Counter
import json
from hashlib import file_digest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import UnityPy
from fontTools.ttLib import TTCollection, TTFont
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

from extract import VERSION, reference, unpack_inputs


RUSSIAN = frozenset(map(ord, "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя"))
BINDING_SCRIPTS = {"DialogueUI", "SpokenLogController"}
FONT_SCRIPTS = {"TMP_FontAsset", "TMP_Settings", "TextMeshProUGUI", "Text"}
ARCHIVE_SHA256 = "ab1765ff7468e8e2079cd7d466de8d58f6cb82ab891809ddbe36a8ca1bbe36e1"


def embedded_cmap(data, required):
    if not data:
        return set()
    if data.startswith(b"ttcf"):
        # Unity's selected face is outside this check. Count shared codepoints only.
        with TTCollection(BytesIO(data), lazy=True) as collection:
            return set.intersection(*(set(face.getBestCmap() or {}) for face in collection.fonts)) & required
    with TTFont(BytesIO(data), lazy=True) as face:
        return (face.getBestCmap() or {}).keys() & required


def read_font_data(directory, required=RUSSIAN, *, expected_version=VERSION):
    environment = UnityPy.load(str(directory))
    generator = TypeTreeGenerator(environment.objects[0].assets_file.unity_version, "AssetStudio")
    generator.load_local_dll_folder(str(directory / "Managed"))
    environment.typetree_generator = generator
    font_data = {}
    scripts = {name: {} for name in FONT_SCRIPTS | BINDING_SCRIPTS}
    externals = {}
    version = None
    for obj in environment.objects:
        asset = obj.assets_file.name
        key = asset, obj.path_id
        externals.setdefault(asset, [dependency.name for dependency in obj.assets_file.externals])
        if obj.type.name == "Font":
            font = obj.read_typetree()
            font_data[key] = (
                font["m_Name"], embedded_cmap(bytes(font["m_FontData"]), required), len(font["m_FallbackFonts"])
            )
        elif obj.type.name == "PlayerSettings":
            version = obj.read_typetree(check_read=False)["bundleVersion"]
        elif obj.type.name == "MonoBehaviour":
            kind = obj.parse_monobehaviour_head().m_Script.deref_parse_as_object().m_ClassName
            if kind in scripts:
                scripts[kind][key] = obj.read_typetree()
    if version != f"Private {expected_version}":
        raise ValueError(f"Unexpected build version: {version!r}")
    return font_data, scripts, externals


def print_coverage(font_data, scripts, externals, required=RUSSIAN, locales=None):
    tmp_fonts = scripts["TMP_FontAsset"]
    (settings_key, settings), = scripts["TMP_Settings"].items()
    default = reference(settings_key[0], settings["m_defaultFontAsset"], externals)
    global_fallbacks = [
        reference(settings_key[0], pointer, externals) for pointer in settings["m_fallbackFontAssets"]
    ]

    def tmp_coverage(key, visited):
        if key in visited:
            return set()
        visited.add(key)
        font = tmp_fonts[key]
        available = {item["m_Unicode"] for item in font["m_CharacterTable"]} & required
        if font["m_AtlasPopulationMode"] == 1:
            source = reference(key[0], font["m_SourceFontFile"], externals)
            available.update(font_data[source][1])
        for pointer in font["m_FallbackFontAssetTable"]:
            if pointer["m_PathID"]:
                available.update(tmp_coverage(reference(key[0], pointer, externals), visited))
        return available

    def locate(key):
        return f"{key[0]}:{key[1]}"

    def fraction(units):
        return f"{len(units)}/{len(required)}"

    print(f"TMP default {locate(default)}. Global fallback count {len(global_fallbacks)}.")
    for key, (name, units, _) in sorted(font_data.items()):
        print(f"Font {locate(key)} {name!r} | embedded cmap {fraction(units)}")
    for key, font in sorted(tmp_fonts.items()):
        direct = {row["m_Unicode"] for row in font["m_CharacterTable"]} & required
        own_chain = tmp_coverage(key, set())
        all_fonts = own_chain | tmp_coverage(default, set())
        for fallback in global_fallbacks:
            all_fonts.update(tmp_coverage(fallback, set()))
        print(f"TMP {locate(key)} {font['m_Name']!r} | atlas {fraction(direct)}"
              f" | own chain {fraction(own_chain)} | with TMP settings {fraction(all_fonts)}")
        if locales:
            for locale, points in locales.items():
                missing = points - all_fonts
                examples = ", ".join(f"U+{point:04X}" for point in sorted(missing)[:12])
                print(f"  {locale} | {len(points) - len(missing)}/{len(points)}"
                      + (f" | missing examples {examples}" if missing else ""))

    bindings = (
        ("DialogueUI", "dialogueBodyText"),
        ("DialogueUI", "speakerNameText"),
        ("SpokenLogController", "logTextBox"),
    )
    for kind, field in bindings:
        for script_key, script in sorted(scripts[kind].items()):
            text_key = reference(script_key[0], script[field], externals)
            text = scripts["TextMeshProUGUI"][text_key]
            font_key = reference(text_key[0], text["m_fontAsset"], externals)
            print(f"{kind}.{field} {locate(text_key)} | {locate(font_key)} {tmp_fonts[font_key]['m_Name']!r}")

    legacy_fonts = Counter(
        reference(key[0], text["m_FontData"]["m_Font"], externals)
        for key, text in scripts["Text"].items() if text["m_FontData"]["m_Font"]["m_PathID"]
    )
    for key, count in sorted(legacy_fonts.items()):
        name, units, fallback_count = font_data[key]
        print(f"Unity UI Text {locate(key)} {name!r} | {count} components"
              f" | embedded cmap {fraction(units)} | {fallback_count} serialized fallbacks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Original Private 0.8.3 Windows ZIP")
    parser.add_argument("--requirements", type=Path, help="LangPack build-report.json with per-locale glyph sets")
    args = parser.parse_args()
    with args.archive.open("rb") as archive:
        if file_digest(archive, "sha256").hexdigest() != ARCHIVE_SHA256:
            parser.error("Expected the exact original Private 0.8.3 Windows ZIP.")
    locales = None
    required = RUSSIAN
    if args.requirements:
        report = json.loads(args.requirements.read_bytes())
        if report["source_archive_sha256"] != ARCHIVE_SHA256:
            parser.error("Glyph requirements are for another source archive.")
        locales = {
            code: set(locale["glyph_requirements"]["required_codepoints"])
            for code, locale in report["locales"].items()
        }
        if not locales or any(not points or any(type(p) is not int or not 0 <= p <= 0x10FFFF
                                               for p in points) for points in locales.values()):
            parser.error("Glyph requirements must contain nonempty locale codepoint sets.")
        required = set().union(*locales.values())
    with TemporaryDirectory(prefix="thrust-fonts-") as directory:
        directory = Path(directory)
        unpack_inputs(args.archive, directory)
        print_coverage(*read_font_data(directory, required), required=required, locales=locales)


if __name__ == "__main__":
    main()
