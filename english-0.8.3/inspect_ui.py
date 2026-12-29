"""Resolve each extracted UI text object to its original Unity object hierarchy."""

import argparse
from collections import Counter
from functools import lru_cache
from hashlib import file_digest
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import UnityPy

from extract import reference, unpack_inputs
from inventory import read_jsonl, write_jsonl


PLACEHOLDERS = {
    "level0": {
        2257, 2266, 2278, 2279, 2280, 2288, 2299, 2304, 2358, 2364,
        2373, 2376, 2380, 2381, 2382, 2385, 2386, 2387, 2393, 2398,
    },
    "level1": {92, 94, 95, 97},
    "level2": {96, 99},
    "level3": {63},
    "sharedassets0.assets": {11034, 11035, 11036, 11039, 11052, 11059, 11060},
}
PRODUCT_LABELS = {
    2255, 2256, 2269, 2270, 2271, 2281, 2300, 2302, 2356, 2361, 2366, 2371, 2384, 2389, 2395,
}


def role(kind, asset, path_id, value, ancestry):
    if kind == "Text":
        if ancestry[0]["name"].startswith("DebugUI"):
            return "preserve", "Engine diagnostic UI prefab"
        return "needs-review", "Legacy text outside the diagnostic prefab roots"
    if kind == "TMP_Dropdown":
        if ancestry[-1]["name"] == "timeDropdown":
            return "translate", "Time format options require a dropdown display binding"
        if ancestry[-1]["name"] == "LanguageDropdown":
            return "preserve", "Runtime language list replaces these options"
        raise ValueError(f"Unknown dropdown at {asset}:{path_id}")
    if not value.strip():
        return "preserve", "Blank component"
    if path_id in PLACEHOLDERS.get(asset, ()):
        return "preserve", "Displayed value is populated separately from this serialized default"
    if (asset == "level0" and path_id in PRODUCT_LABELS) or (asset, path_id) in {
        ("sharedassets1.assets", 49), ("level1", 91), ("level1", 93),
    }:
        return "preserve", "Product name, credit names, or control symbol"
    lines = value.strip().splitlines()
    if len(lines) != 1:
        return "translate", "Multiline display text needs a lossless binding"
    if asset == "level0":
        return "translate", "Main scene TMP text; candidate for a normalized native UI key"
    return "translate", "Minigame scene TMP text; verify language application on scene load"


def inspect(archive, export):
    coverage = json.loads((export / "coverage.json").read_bytes())
    with archive.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != coverage["archive_sha256"]:
            raise ValueError("The archive differs from the original asset export")
    externals = coverage["external_files"]
    with TemporaryDirectory(prefix="thrust-ui-tree-") as temporary:
        unpack_inputs(archive, Path(temporary))
        environment = UnityPy.load(temporary)
        objects = {(obj.assets_file.name, obj.path_id): obj for obj in environment.objects}

        @lru_cache(maxsize=None)
        def data(key):
            return objects[key].read_typetree()

        @lru_cache(maxsize=None)
        def hierarchy(key):
            obj = data(key)
            components = [reference(key[0], item["component"], externals) for item in obj["m_Component"]]
            transforms = [
                part for part in components
                if part in objects and objects[part].type.name in {"Transform", "RectTransform"}
            ]
            entry = {"asset": key[0], "path_id": key[1], "name": obj["m_Name"], "active": obj["m_IsActive"]}
            if len(transforms) != 1:
                raise ValueError(f"Expected one transform at {key}: {transforms}")
            transform, = transforms
            parent = reference(transform[0], data(transform)["m_Father"], externals)
            if not parent[1]:
                return (entry,)
            parent_object = reference(parent[0], data(parent)["m_GameObject"], externals)
            return (*hierarchy(parent_object), entry)

        for kind, field in (("Text", "m_Text"), ("TextMeshProUGUI", "m_text"), ("TMP_Dropdown", "m_Options")):
            for row in read_jsonl(export / "source" / f"{kind}.jsonl"):
                asset, path_id, saved = row["asset"], row["path_id"], row["data"]
                key = (asset, path_id)
                if key not in objects or objects[key].type.name != "MonoBehaviour":
                    raise ValueError(f"Missing original UI object at {key}")
                game_object = reference(asset, saved["m_GameObject"], externals)
                ancestry = hierarchy(game_object)
                decision, evidence = role(kind, asset, path_id, saved[field], ancestry)
                yield {"kind": kind, "asset": asset, "path_id": path_id, "value": saved[field],
                       "hierarchy": ancestry, "role": decision, "binding": evidence}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("export", type=Path)
    parser.add_argument("output", type=Path, help="New JSONL file for UI paths")
    args = parser.parse_args()
    rows = list(inspect(args.archive, args.export))
    write_jsonl(args.output, rows)
    print(json.dumps(Counter(f"{row['kind']} {row['role']}" for row in rows), sort_keys=True))


if __name__ == "__main__":
    main()
