"""Add independent dynamic TextMesh Pro fallbacks to the pinned Unity asset."""

from argparse import ArgumentParser
from contextlib import redirect_stdout
from copy import copy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

import UnityPy
from fontTools.ttLib import TTFont
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

from port import ARCHIVE, HERE, match, read_json
from extract import unpack_inputs
from inspect_fonts import print_coverage, read_font_data
from pack import fingerprint

ASSET = "sharedassets0.assets"
TEMPLATE = {"font": 437, "atlas": 421, "material": 2, "tmp": 5978}
DEFAULT = 6197


def pointer(path_id):
    return {"m_FileID": 0, "m_PathID": path_id}


def reader(directory):
    environment = UnityPy.load(str(directory))
    generator = TypeTreeGenerator(environment.objects[0].assets_file.unity_version, "AssetStudio")
    generator.load_local_dll_folder(str(directory / "Managed"))
    environment.typetree_generator = generator
    asset = next(o.assets_file for o in environment.objects if o.assets_file.name == ASSET)
    return environment, asset


def clone_font(asset, path, start, *, template=TEMPLATE):
    nodes = {kind: asset.objects[i] for kind, i in template.items()}
    trees = {kind: node.read_typetree() for kind, node in nodes.items()}
    new_ids = dict(zip(template, range(start, start + len(template)), strict=True))
    raw = path.read_bytes()
    with TTFont(BytesIO(raw)) as face:
        family = face["name"].getBestFamilyName()
        style = face["name"].getBestSubFamilyName()
        metrics = face["hhea"]
        os2 = face["OS/2"]
        units = face["head"].unitsPerEm
        face_info = trees["tmp"]["m_FaceInfo"]
        scale = face_info["m_PointSize"] / units
        face_info.update(m_FamilyName=family, m_StyleName=style, m_UnitsPerEM=units,
                         m_AscentLine=metrics.ascent * scale, m_DescentLine=metrics.descent * scale,
                         m_LineHeight=(metrics.ascent-metrics.descent+metrics.lineGap)*scale,
                         m_UnderlineOffset=face["post"].underlinePosition*scale,
                         m_UnderlineThickness=face["post"].underlineThickness*scale,
                         m_TabWidth=face["hmtx"].metrics[face.getBestCmap()[32]][0]*scale)
        if hasattr(os2, "sCapHeight"):
            face_info["m_CapLine"] = os2.sCapHeight * scale
        if hasattr(os2, "sxHeight"):
            face_info["m_MeanLine"] = os2.sxHeight * scale
    title = f"THRUST {family} {style}"
    font = trees["font"]
    font.update(m_Name=title, m_FontData=list(raw), m_FontNames=[family])
    material = trees["material"]
    material["m_Name"] = f"{title} Material"
    slot = next(v for k, v in material["m_SavedProperties"]["m_TexEnvs"] if k == "_MainTex")
    slot["m_Texture"] = pointer(new_ids["atlas"])
    trees["atlas"]["m_Name"] = f"{title} Atlas"
    tmp = trees["tmp"]
    tmp.update(m_Name=f"{title} SDF", m_SourceFontFile=pointer(new_ids["font"]),
               m_SourceFontFileGUID="", m_Material=pointer(new_ids["material"]),
               m_AtlasTextures=[pointer(new_ids["atlas"])], m_CharacterTable=[], m_GlyphTable=[],
               m_FallbackFontAssetTable=[])
    for items in tmp["m_FontFeatureTable"].values():
        if not isinstance(items, list):
            raise ValueError("Unexpected font feature schema")
        items.clear()
    for kind, node in nodes.items():
        duplicate = copy(node)
        duplicate.path_id = new_ids[kind]
        duplicate.save_typetree(trees[kind])
        asset.objects[duplicate.path_id] = duplicate
    return new_ids


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("original_archive", "requirements", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--shaped-fonts", type=Path,
                        help="Use the generated fonts and input pins from shape_fonts.py")
    args = parser.parse_args()
    match(args.original_archive, ARCHIVE)
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)
    fonts = HERE / "fonts"
    sources = read_json(fonts / "sources.json")
    if args.shaped_fonts:
        build = read_json(args.shaped_fonts / "shape-build.json")
        if build["archive_sha256"] != ARCHIVE:
            raise ValueError("Shaped fonts target a different archive")
        expected_sources = sources["inputs"] | read_json(fonts / "hebrew-source.json")["inputs"]
        if build["fonts"].keys() != expected_sources.keys() or any(
            info["source_sha256"] != expected_sources[name]["sha256"]
            for name, info in build["fonts"].items()
        ):
            raise ValueError("Shaped fonts were made from different source faces")
        fonts = args.shaped_fonts
        sources["inputs"] = build["fonts"]
    req = read_json(args.requirements)
    required = {code: set(row["glyph_requirements"]["required_codepoints"]) for code, row in req["locales"].items()}
    points = set().union(*required.values())
    with TemporaryDirectory(prefix=".font-patch-", dir=args.output.parent) as temporary:
        temp = Path(temporary)
        unpack_inputs(args.original_archive, temp)
        source_asset_sha = fingerprint(temp / ASSET)
        _, asset = reader(temp)
        previous = {i: sha256(o.get_raw_data()).hexdigest() for i, o in asset.objects.items()}
        expected = dict(previous)
        added = {}
        settings = asset.objects[DEFAULT]
        original_fallback = settings.read_typetree()
        default = settings.read_typetree()
        if default["m_Name"] != "LiberationSans SDF" or default["m_FallbackFontAssetTable"] != [pointer(6196)]:
            raise ValueError("Unexpected default font asset")
        default["m_FallbackFontAssetTable"].append(pointer(TEMPLATE["tmp"]))
        for name, pin in sources["inputs"].items():
            path = match(fonts / name, pin["sha256"])
            ids = clone_font(asset, path, max(asset.objects) + 1)
            added[name] = ids
            default["m_FallbackFontAssetTable"].append(pointer(ids["tmp"]))
        settings.save_typetree(default)
        expected.pop(DEFAULT)
        stage = temp / "verified"
        stage.mkdir()
        changed = stage / ASSET
        changed.write_bytes(asset.save())
        (temp / ASSET).write_bytes(changed.read_bytes())
        _, reopened = reader(temp)
        if any(sha256(reopened.objects[i].get_raw_data()).hexdigest() != sha for i, sha in expected.items()):
            raise ValueError("Font patch altered an unrelated Unity object")
        if reopened.objects[DEFAULT].read_typetree() != default:
            raise ValueError("Default font fallback failed serialization")
        for name, ids in added.items():
            saved = reopened.objects[ids["font"]].read_typetree()
            tmp = reopened.objects[ids["tmp"]].read_typetree()
            if (sha256(bytes(saved["m_FontData"])).hexdigest() != sources["inputs"][name]["sha256"]
                    or tmp["m_SourceFontFile"] != pointer(ids["font"])
                    or tmp["m_AtlasTextures"] != [pointer(ids["atlas"])]
                    or tmp["m_Material"] != pointer(ids["material"])):
                raise ValueError(f"Cloned font or its fallback references differ: {name}")
        with (stage / "font-coverage.txt").open("x", encoding="utf-8") as stream, redirect_stdout(stream):
            print_coverage(*read_font_data(temp, points, expected_version="0.8.3d"),
                           required=points, locales=required)
        report = dict(archive_sha256=ARCHIVE, source_asset_sha256=source_asset_sha,
            source_default_font_object_sha256=previous[DEFAULT], asset_sha256=fingerprint(changed),
            preserved_objects=len(expected), font_ids=added,
            original_fallback=original_fallback["m_FallbackFontAssetTable"], runtime="pending")
        (stage / "font-build.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (stage / "OFL-1.1.txt").write_bytes((HERE / "fonts/OFL-1.1.txt").read_bytes())
        if args.shaped_fonts:
            (stage / "shape-build.json").write_bytes((fonts / "shape-build.json").read_bytes())
        if args.output.exists():
            raise FileExistsError(args.output)
        stage.rename(args.output)
        print(f"Prepared and verified {len(added)} dynamic fallback fonts in {args.output}")


if __name__ == "__main__":
    main()
