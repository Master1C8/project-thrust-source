"""Build script shaping and a font delta against the verified Steam demo asset."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from source import INPUTS_SHA256, ROOT, STEAM_DEMO_VERSION, verified_stock

sys.path.insert(0, str(ROOT / "tasks/private-0.8.3d"))
from prepare_fonts import ASSET, clone_font, pointer, reader
from shape_fonts import build_shaped_fonts, fingerprint, match

DEFAULT = 4903
FALLBACK = 4902
TEMPLATE = {"font": 373, "atlas": 361, "material": 2, "tmp": 4725}


def objects(asset):
    return {key: sha256(value.get_raw_data()).hexdigest() for key, value in asset.objects.items()}


def build_demo_asset(stock, shaped, target):
    build = json.loads((shaped / "shape-build.json").read_bytes())
    if build["steam_inputs_sha256"] != INPUTS_SHA256:
        raise ValueError("Font shaping used a different Steam build")
    _, asset = reader(stock)
    preserved = objects(asset)
    settings = asset.objects[DEFAULT]
    default = settings.read_typetree()
    if default["m_Name"] != "LiberationSans SDF" or default["m_FallbackFontAssetTable"] != [pointer(FALLBACK)]:
        raise ValueError("Unexpected demo TMP default font")
    if asset.objects[TEMPLATE["tmp"]].read_typetree()["m_Name"] != "DS-DIGII SDF":
        raise ValueError("Unexpected demo TMP font template")
    default["m_FallbackFontAssetTable"].append(pointer(TEMPLATE["tmp"]))
    additions = {}
    for name, info in build["fonts"].items():
        face = match(shaped / name, info["sha256"])
        new_ids = clone_font(asset, face, max(asset.objects) + 1, template=TEMPLATE)
        additions[name] = new_ids
        default["m_FallbackFontAssetTable"].append(pointer(new_ids["tmp"]))
    settings.save_typetree(default)
    with TemporaryDirectory(prefix=".font-asset-", dir=target.parent) as temp:
        stage = Path(temp)
        for path in stock.iterdir():
            if path.is_file() and path.name != ASSET:
                (stage / path.name).symlink_to(path.resolve())
        (stage / "Managed").mkdir()
        for assembly in (stock / "Managed").glob("*.dll"):
            (stage / "Managed" / assembly.name).symlink_to(assembly.resolve())
        changed = stage / ASSET
        changed.write_bytes(asset.save())
        _, reopened = reader(stage)
        preserved.pop(DEFAULT)
        verified = objects(reopened)
        if any(verified[key] != value for key, value in preserved.items()):
            raise ValueError("Font patch changed an unrelated Unity object")
        if reopened.objects[DEFAULT].read_typetree() != default:
            raise ValueError("Demo font fallbacks did not round-trip")
        for name, ids in additions.items():
            saved = reopened.objects[ids["font"]].read_typetree()
            tmp = reopened.objects[ids["tmp"]].read_typetree()
            if sha256(bytes(saved["m_FontData"])).hexdigest() != build["fonts"][name]["sha256"]:
                raise ValueError(f"Demo fallback font bytes changed: {name}")
            if tmp["m_SourceFontFile"] != pointer(ids["font"]) or tmp["m_AtlasTextures"] != [pointer(ids["atlas"])]:
                raise ValueError(f"Demo fallback references changed: {name}")
        target.mkdir()
        changed.rename(target / ASSET)
        shutil.copyfile(ROOT / "tasks/private-0.8.3d/fonts/OFL-1.1.txt", target / "OFL-1.1.txt")
        report = {"steam_inputs_sha256": INPUTS_SHA256, "stock_asset_sha256": fingerprint(stock / ASSET),
                  "asset_sha256": fingerprint(target / ASSET), "shaping_sha256": build["map_sha256"],
                  "preserved_objects": len(preserved), "fallback_fonts": additions}
        (target / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("stock", "packs", "shaped", "asset"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    verified_stock(args.stock)
    report = json.loads((args.packs / "coverage.json").read_bytes())
    if report["version"] != STEAM_DEMO_VERSION or report["steam_inputs_sha256"] != INPUTS_SHA256:
        raise ValueError("Unexpected Steam demo LangPack inventory")
    if args.shaped.exists():
        shaped = json.loads((args.shaped / "shape-build.json").read_bytes())
        if shaped["packs"] != {code: report["locales"][code]["sha256"] for code in ("ar", "fa", "he", "hi", "th")}:
            raise ValueError("Existing script-shaped fonts target different LangPacks")
        match(args.shaped / "shape-map.bin", shaped["map_sha256"])
    else:
        build_shaped_fonts(args.packs, args.shaped, report, {"steam_inputs_sha256": INPUTS_SHA256})
    build_demo_asset(args.stock, args.shaped, args.asset)


if __name__ == "__main__":
    main()
