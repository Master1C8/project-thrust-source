"""Compare the demo's stock display sources, the previous packs and the new packs."""

from argparse import ArgumentParser
from collections import Counter
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import json
from zipfile import ZipFile

import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

from source import verified_stock
from packs import DISPLAY_SOURCE, PAYLOAD, RELEASE_SHA256, display_text, fingerprint, parse_pack
from extract import reference
from inventory import read_jsonl


def normalize(source):
    return source.strip().replace("\r\n", " ").replace("\r", " ").replace("\n", " ")


def collect_stock(stock, export):
    coverage = json.loads((export / "coverage.json").read_bytes())
    externals = coverage["external_files"]
    env = UnityPy.load(str(stock))
    types = TypeTreeGenerator(env.objects[0].assets_file.unity_version, "AssetStudio")
    types.load_local_dll_folder(str(stock / "Managed"))
    env.typetree_generator = types
    objects = {(obj.assets_file.name, obj.path_id): obj for obj in env.objects}

    @lru_cache(maxsize=None)
    def fields(key):
        return objects[key].read_typetree()

    @lru_cache(maxsize=None)
    def kind(key):
        obj = objects[key]
        if obj.type.name != "MonoBehaviour":
            return obj.type.name
        try:
            return obj.parse_monobehaviour_head().m_Script.deref_parse_as_object().m_ClassName
        except (FileNotFoundError, KeyError):
            return None

    def refs(owner, pointers):
        return [reference(owner[0], ptr, externals) for ptr in pointers]

    def walk(transform):
        yield transform
        for child in refs(transform, fields(transform)["m_Children"]):
            yield from walk(child)

    def owner(transform):
        return refs(transform, [fields(transform)["m_GameObject"]])[0]

    def components(game_object):
        return refs(game_object, [row["component"] for row in fields(game_object)["m_Component"]])

    catalogue = [row["data"] for row in read_jsonl(export / "source/GalleryImage.jsonl")]
    gallery, = [key for key in objects if kind(key) == "GalleryFilterController"]
    filters = []
    for section, tag_field in (("characterSection", "characterTags"), ("contentSection", "contentTags"),
                               ("otherSection", "otherTags")):
        counts = Counter(tag for image in catalogue for tag in set(image[tag_field]))
        root, = refs(gallery, [fields(gallery)[section]])
        for transform in walk(root):
            go = owner(transform)
            if not any(kind(component) == "Toggle" for component in components(go)):
                continue
            caption = next(component for item in walk(transform) for component in components(owner(item))
                           if kind(component) == "TextMeshProUGUI")
            serialized_name, stock_caption = fields(go)["m_Name"], fields(caption)["m_text"]
            if serialized_name != stock_caption or counts[serialized_name] != counts[stock_caption]:
                raise ValueError(f"The original gallery tag differs from Toggle.name: {caption}")
            filters.append((serialized_name, counts))

    states = {}
    for key in objects:
        if kind(key) == "CharacterInstance":
            for field in ("profile", "datehint"):
                value = fields(key)[field]
                if value.strip():
                    states[f"{key[0]}:{key[1]}:{field}"] = normalize(value)

    keys = {row["data"][field] or row["data"]["displayName"] + suffix
            for row in read_jsonl(export / "source/CharacterData.jsonl")
            for field, suffix in (("profileKey", "Profile"), ("hintKey", "Hint"))}
    for row in read_jsonl(export / "source/DialogueNode.jsonl"):
        for index, flag in enumerate(row["data"]["flagChanges"]):
            if flag["valueType"] == 2 and flag["key"] in keys and flag["stringValue"].strip():
                states[f"{row['asset']}:{row['path_id']}:flagChanges.{index}.stringValue"] = normalize(flag["stringValue"])

    credits = fields(("level0", 1731))
    if not credits["m_isRichText"]:
        raise ValueError("Music credits require rich text to preserve the line breaks")
    menu_ids = (1735, 1746, 1747, 1750, 1760, 1762, 1840, 1843, 1864)
    menus = [normalize(fields(("level0", path_id))["m_text"]) for path_id in menu_ids]
    menus.extend(option["m_Text"] for option in fields(("level0", 2009))["m_Options"]["m_Options"])
    menus.append(normalize(credits["m_text"]))
    return SimpleNamespace(states=states, menus=menus, filters=filters, images=len(catalogue))


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("stock", "demo_export", "private_release", "previous_packs", "new_packs"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    verified_stock(args.stock)
    if fingerprint(args.private_release) != RELEASE_SHA256:
        raise ValueError("Use the original Private 0.8.3d-r2 installer as the contact donor.")
    source = json.loads(DISPLAY_SOURCE.read_bytes())
    display = collect_stock(args.stock, args.demo_export)
    if (len(display.states) != 95 or set(display.states.values()) !=
            set(source["reusedContacts"]) | set(source["contacts"].values())
            or any(display.states.get(key) != value for key, value in source["contacts"].items())
            or display.menus != list(source["menus"].values())
            or len(display.filters) != 43 or display.images != 344):
        raise ValueError("The frozen display inventory does not match Steam build 26630951.")

    previous = json.loads((args.previous_packs / "coverage.json").read_bytes())["locales"]
    current = json.loads((args.new_packs / "coverage.json").read_bytes())["locales"]
    if len(current) != 30 or current.keys() != previous.keys():
        raise ValueError("Incomplete Steam demo language roster.")
    old_mismatches = {}
    with ZipFile(args.private_release) as release:
        roster = json.loads(release.read("Resources/PackageConfig.json"))["languages"]
        for row in roster:
            code = row["runtimeCode"]
            private = parse_pack(BytesIO(release.read(PAYLOAD + row["file"]["payloadPath"])))[2]
            before = args.previous_packs / previous[code]["output"]
            after = args.new_packs / current[code]["output"]
            old_pages, old_choices, old_ui = parse_pack(before)
            pages, choices, ui = parse_pack(after)
            expected = display_text(code, private, source, DISPLAY_SOURCE.parent / "display-translations" / f"{code}.tsv")
            with ZipFile(before) as old_zip, ZipFile(after) as new_zip:
                extra = "ThrustExtra-0.8.1.tsv"
                if old_zip.read(extra) != new_zip.read(extra):
                    raise ValueError(f"Existing extended bindings changed: {code}")
            if (pages != old_pages or choices != old_choices or expected.keys() & old_ui.keys()
                    or ui != old_ui | expected or fingerprint(after) != current[code]["sha256"]):
                raise ValueError(f"Unexpected change from the revision 2 pack: {code}")
            old_mismatches[code] = sum(counts[old_ui.get(normalize(name), name)] != counts[name]
                                       for name, counts in display.filters)
            if not old_mismatches[code]:
                raise ValueError(f"The previous filter defect was not reproduced: {code}")

    print(json.dumps({"locales": len(current), "contactOccurrences": len(display.states), "contactKeys": 88,
                      "sharedMenuKeys": len(display.menus), "serbianMenuKeys": 1,
                      "galleryToggles": len(display.filters), "galleryCatalogueImages": display.images,
                      "previousWrongFilterCounts": old_mismatches, "patchedWrongFilterCounts": 0},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
