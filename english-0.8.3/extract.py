"""Read the Windows 0.8.3 build without launching it and verify the native pack subset."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ASSET_CLASSES = {
    "DialogueNode", "DialogueGraph", "DialogueNodeGroup", "CharacterData",
    "InventoryItem", "LocationData", "LocationButtonData", "TooltipTarget",
    "TextMeshProUGUI", "Text", "TMP_Dropdown",
    "GalleryImage", "GalleryTagRegistry", "GeneRepairMinigame", "ImageIndex",
}
MEDIA_CLASSES = {"AudioClip", "RenderTexture", "Sprite", "SpriteAtlas", "Texture2D", "VideoClip"}
UI_FILES = {
    "Menus.txt", "Hints.txt", "Inventory.txt", "Locations.txt",
    "CustomReplacements.txt", "UIReplacements.txt",
}
HEADER = re.compile(r"translate\s+(\S+)\s+(\S+)\s*:")
CHOICE = re.compile(r"choice\s+(\S+)\s*:\s*(.+)")
# Keep fused source forms such as <vslow<i> as one exact token.
TAG = re.compile(r"<[^>\r\n]*>")
VERSION = "0.8.3"
STEAM_DEMO_VERSION = "0.8.1"
STEAM_DEMO_BUNDLE_VERSION = f"Demo {STEAM_DEMO_VERSION}"


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def unpack_inputs(archive, directory):
    files = []
    with ZipFile(archive) as package:
        for entry in package.infolist():
            _, marker, relative = entry.filename.partition("_Data/")
            source = PurePosixPath(relative)
            if not marker or entry.is_dir():
                continue
            if source.is_absolute() or ".." in source.parts:
                raise ValueError(entry.filename)
            managed = source.parent == PurePosixPath("Managed") and source.suffix == ".dll"
            asset = len(source.parts) == 1 and (
                source.suffix == ".assets" or source.name == "globalgamemanagers"
                or re.fullmatch(r"level\d+", source.name)
            )
            if managed or asset:
                target = directory.joinpath(*source.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with package.open(entry) as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
                with target.open("rb") as saved:
                    digest = hashlib.file_digest(saved, "sha256").hexdigest()
                files.append({"entry": entry.filename, "sha256": digest})
    return files


def read_assets(directory, *, version=VERSION, bundle_version=None):
    import UnityPy
    from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

    environment = UnityPy.load(str(directory))
    unity_version = environment.objects[0].assets_file.unity_version
    generator = TypeTreeGenerator(unity_version, "AssetStudio")
    generator.load_local_dll_folder(str(directory / "Managed"))
    environment.typetree_generator = generator
    assets = defaultdict(dict)
    externals = {}
    text_assets = []
    media_assets = []
    actual_version = None
    for obj in environment.objects:
        asset_file = obj.assets_file.name
        externals.setdefault(asset_file, [dependency.name for dependency in obj.assets_file.externals])
        if obj.type.name == "PlayerSettings":
            # The bundled PlayerSettings schema leaves four unrelated trailing bytes.
            actual_version = obj.read_typetree(check_read=False)["bundleVersion"]
        elif obj.type.name == "TextAsset":
            value = obj.read()
            text_assets.append({"asset": asset_file, "path_id": obj.path_id,
                                "name": value.m_Name, "size": len(value.m_Script)})
        elif obj.type.name in MEDIA_CLASSES:
            media_assets.append({"kind": obj.type.name, "asset": asset_file,
                                 "path_id": obj.path_id, "name": obj.peek_name()})
        elif obj.type.name == "MonoBehaviour":
            script = obj.parse_monobehaviour_head().m_Script.deref_parse_as_object()
            kind = script.m_ClassName
            if kind in ASSET_CLASSES:
                value = obj.read_typetree()
                assets[kind][(asset_file, obj.path_id)] = value
    if actual_version != (bundle_version if bundle_version is not None else f"Private {version}"):
        raise ValueError(f"Unexpected build version: {actual_version!r}")
    return unity_version, assets, externals, text_assets, media_assets


def reference(asset_file, pointer, externals):
    external_index = pointer["m_FileID"]
    if external_index:
        asset_file = externals[asset_file][external_index - 1]
    return asset_file, pointer["m_PathID"]


def ui_candidates(assets, *, version=VERSION):
    def record(key, field, value, category):
        if isinstance(value, str) and value.strip():
            return {"asset": key[0], "path_id": key[1], "field": field,
                    "text": value, "native_file": category}
        return None

    fields = {
        "TextMeshProUGUI": {"m_text": "Menus.txt"},
        "Text": {"m_Text": None},
        "LocationData": {"displayName": "Locations.txt"},
        "LocationButtonData": {"label": "Locations.txt", "alternateLabel": "Locations.txt"},
        "InventoryItem": {"itemName": "Inventory.txt"},
        "TooltipTarget": {"tooltip": "CustomReplacements.txt"},
        "CharacterData": {"displayName": None, "fullname": None, "race": None},
        "GalleryImage": {"hint": "Hints.txt"},
        "GeneRepairMinigame": {"autoWinText": None},
    }
    for kind, records in assets.items():
        for key, asset in records.items():
            for field, category in fields.get(kind, {}).items():
                if version == STEAM_DEMO_VERSION and field in {"alternateLabel", "autoWinText"} and field not in asset:
                    continue
                if item := record(key, field, asset[field], category):
                    yield item
            if kind == "CharacterData" and version != STEAM_DEMO_VERSION:
                hint_field = "hintEntries" if asset["hintEntries"] else "hints"
                for field in ("profiles", hint_field):
                    entries = asset[field]
                    for index, entry in enumerate(entries):
                        value = entry["text"] if field == "hintEntries" else entry
                        suffix = ".text" if field == "hintEntries" else ""
                        if item := record(key, f"{field}[{index}]{suffix}", value, "Hints.txt"):
                            yield item
            if kind == "TMP_Dropdown":
                for index, option in enumerate(asset["m_Options"]["m_Options"]):
                    if item := record(key, f"m_Options[{index}].m_Text", option["m_Text"], None):
                        yield item


def has_line_break(text):
    return "\r" in text or "\n" in text


def dialogue_issue(node, pages, name_count):
    if not pages:
        return None
    if name_count > 1:
        return "duplicate_node_name"
    if not TAG.sub("", node["dialogueText"]).replace("^", "").strip():
        return "tag_only_auto_advance"
    if any(has_line_break(page) for page in pages):
        return "embedded_line_break"
    for page in pages:
        if page.startswith(("#", "choice ", "translate ")):
            return "reserved_prefix"
        prefix, delimiter, _ = page.partition(":")
        if delimiter and prefix and (" " not in prefix or (node["showSpeakerName"] and "<" not in prefix)):
            return "colon_consumed_by_loader_or_speaker_parser"
    return None


def native_entries(assets, externals, *, translations=None, language="english", version=VERSION):
    def translated(key, field, source):
        if translations is None:
            return source
        return translations[f"{key[0]}:{key[1]}:{field}"]

    nodes = assets["DialogueNode"]
    graphs = assets["DialogueGraph"]
    name_counts = Counter(node["m_Name"] for node in nodes.values())
    node_choices = defaultdict(list)
    for key, node in nodes.items():
        for index, choice in enumerate(node["choices"]):
            label = choice["choiceText"]
            if not label.strip():
                continue
            target = nodes.get(reference(key[0], choice["nextNode"], externals))
            target_name = target["m_Name"] if target else None
            node_choices[key].append((index, target_name, label))

    graph_output = defaultdict(list)
    expected_lines = {}
    expected_choices = {}
    report = {"dialogue": [], "choices": [], "ui": [], "timed_choices": [], "control_text": []}
    for key, node in sorted(nodes.items(), key=lambda pair: (pair[1]["m_Name"], pair[0])):
        location = {"asset": key[0], "path_id": key[1], "node": node["m_Name"]}
        name = node["m_Name"]
        graph = graphs.get(reference(key[0], node["parentGraph"], externals))
        graph_name = graph["m_Name"] if graph else "_Unassigned"
        raw = node["dialogueText"]
        # The renderer trims each explicit page before wrapping and discards empty pages.
        pages = [part.strip() for part in raw.split("<page>") if part.strip()]
        issue = dialogue_issue(node, pages, name_counts[name])
        if issue:
            report["dialogue"].append({**location, "reason": issue})
            pages = []
        elif pages and translations is not None:
            value = translated(key, "dialogueText", raw)
            pages = [part.strip() for part in value.split("<page>") if part.strip()]
        controls = [match.group() for match in TAG.finditer(raw)]
        if controls or re.search(r"\(you\)|\^", raw, re.IGNORECASE):
            report["control_text"].append({**location, "tags": controls,
                                           "player_name_tokens": re.findall(r"\(you\)", raw, re.IGNORECASE),
                                           "pause_mark_count": raw.count("^")})
        labels = defaultdict(set)
        for _, target, label in node_choices[key]:
            labels[target].add(label)
        rendered_choices = {}
        for index, target, label in node_choices[key]:
            occurrence = {**location, "index": index, "destination": target}
            time_limit = node["choices"][index]["timeLimit"]
            if time_limit > 0:
                report["timed_choices"].append({**occurrence, "seconds": time_limit})
            reason = None
            if not target:
                reason = "no_destination"
            elif name_counts[name] > 1:
                reason = "duplicate_node_name"
            elif len(labels[target]) > 1:
                reason = "same_destination_different_labels"
            elif has_line_break(label) or label != label.strip():
                reason = "multiline_or_edge_whitespace"
            if reason:
                report["choices"].append({**occurrence, "reason": reason})
            else:
                value = translated(key, f"choices[{index}].choiceText", label)
                if target in rendered_choices and rendered_choices[target] != value:
                    raise ValueError(f"Conflicting native choice at {name}.{target}")
                rendered_choices[target] = value

        if pages or rendered_choices:
            blocks = graph_output[graph_name]
            for page_number, page in enumerate(pages or [""]):
                page_key = f"{name}.{page_number}"
                block = [f"translate {language} {page_key}:"]
                if page:
                    block.append(f"    {page}")
                    expected_lines[page_key] = page
                if page_number == 0:
                    for target, label in rendered_choices.items():
                        block.append(f"    choice {target}: {label}")
                        expected_choices[f"{name}.{target}"] = label
                blocks.append("\n".join(block))

    candidates = list(ui_candidates(assets, version=version))
    ui = {filename: {} for filename in UI_FILES}
    mapped_ui = 0
    for item in candidates:
        text, category = item["text"], item["native_file"]
        if not category or text != text.strip() or has_line_break(text) or "=" in text or text.startswith("#"):
            report["ui"].append({"asset": item["asset"], "path_id": item["path_id"], "field": item["field"],
                                 "reason": "no_confirmed_native_hook" if not category else "lossy_key_value_syntax"})
            continue
        unit_id = f"{item['asset']}:{item['path_id']}:{item['field']}"
        if translations is not None and unit_id not in translations:
            continue
        value = text if translations is None else translations[unit_id]
        if text in ui[category] and ui[category][text] != value:
            raise ValueError(f"Conflicting native UI replacement in {category}: {text!r}")
        ui[category][text] = value
        mapped_ui += 1

    files = {}
    manifest = [
        "language=english", "code=en", "display_name=English (0.8.3 extraction preview)",
        "author=Source extraction from Pinebrook Games build", "version=1.0",
        f"game_version={version}", "fallback=en", "", "graphs:",
    ]
    for graph_name, blocks in sorted(graph_output.items()):
        if any(char in graph_name for char in ("/", "\\", "\r", "\n")):
            raise ValueError(f"Invalid graph filename: {graph_name!r}")
        files[f"graphs/{graph_name}.txt"] = "\n\n".join(blocks) + "\n"
        manifest.append(f"    {graph_name}={version}")
    files["manifest.txt"] = "\n".join(manifest) + "\n"
    for filename, mapping in ui.items():
        if mapping:
            files[filename] = "".join(f"{key}={value}\n" for key, value in sorted(mapping.items()))
    union_ui = {key: value for mapping in ui.values() for key, value in mapping.items()}
    counts = {
        "serialized_nodes": len(nodes), "serialized_graphs": len(graphs),
        "serialized_nodes_with_text": sum(bool(node["dialogueText"].strip()) for node in nodes.values()),
        "serialized_visible_choice_occurrences": sum(map(len, node_choices.values())),
        "pack_graph_files": len(graph_output), "pack_dialogue_entries": len(expected_lines),
        "pack_dialogue_nodes": len({key.rsplit(".", 1)[0] for key in expected_lines}),
        "pack_choice_keys": len(expected_choices), "ui_candidate_occurrences": len(candidates),
        "pack_ui_occurrences": mapped_ui, "pack_ui_keys": len(union_ui),
    }
    return files, (expected_lines, expected_choices, union_ui), report, counts, candidates


def parse_pack(path):
    """Model LoadPack's dictionaries, independent of the exporter."""
    lines, choices, ui = {}, {}, {}
    with ZipFile(path) as package:
        if "manifest.txt" not in package.namelist() or package.testzip():
            raise ValueError("Invalid native ZIP")
        for entry in package.infolist():
            name = PurePosixPath(entry.filename).name
            if name in {"manifest.txt", "README.txt"} or not name.endswith(".txt"):
                continue
            content = package.read(entry).decode("utf-8-sig")
            physical_lines = re.split(r"\r\n|\n|\r", content)
            if name in UI_FILES:
                for raw in physical_lines:
                    stripped = raw.strip()
                    if stripped.startswith("#"):
                        continue
                    key, delimiter, value = stripped.partition("=")
                    if delimiter and key.strip() and value.strip():
                        ui[key.strip()] = value.strip()
                continue
            active = None
            for raw in physical_lines:
                text = raw.strip()
                if not text or text.startswith("#"):
                    active = None
                elif text.startswith("translate "):
                    match = HEADER.fullmatch(text)
                    active = match[2] if match else None
                elif not raw.startswith(("    ", "\t")):
                    active = None
                elif active and text.startswith("choice "):
                    if match := CHOICE.fullmatch(text):
                        choices[f"{active.rsplit('.', 1)[0]}.{match[1]}"] = match[2].strip()
                elif active:
                    prefix, delimiter, tail = text.partition(":")
                    value = tail.strip() if delimiter and prefix and " " not in prefix else text
                    if value:
                        lines[active] = value
    return lines, choices, ui


def write_source(directory, assets):
    for kind, records in sorted(assets.items()):
        with (directory / f"{kind}.jsonl").open("w", encoding="utf-8") as file:
            for (asset_file, path_id), value in sorted(records.items()):
                # Keep the complete serialized record, including non-text values and references.
                file.write(json.dumps({"asset": asset_file, "path_id": path_id, "data": value},
                                      ensure_ascii=False, separators=(",", ":")) + "\n")


def verify_source(directory, assets):
    for kind, records in assets.items():
        path = directory / f"{kind}.jsonl"
        with path.open(encoding="utf-8") as file:
            reread = [json.loads(line) for line in file]
        expected = [{"asset": key[0], "path_id": key[1], "data": value}
                    for key, value in sorted(records.items())]
        if reread != expected:
            raise ValueError(f"Source round trip changed data: {path.name}")


def write_export(output, version, unity_version, assets, externals, text_assets, media_assets, provenance):
    files, expected, report, counts, candidates = native_entries(assets, externals, version=version)
    with TemporaryDirectory(prefix=".export-", dir=output.parent) as destination:
        staging = Path(destination) / "result"
        source = staging / "source"
        source.mkdir(parents=True)
        write_source(source, assets)
        verify_source(source, assets)
        pack = staging / f"Project THRUST - EN {version} preview LangPack.zip"
        with ZipFile(pack, "x", compression=ZIP_DEFLATED) as package:
            for name, content in sorted(files.items()):
                package.writestr(ZipInfo(name), content.encode("utf-8"), compress_type=ZIP_DEFLATED)
        if parse_pack(pack) != expected:
            raise ValueError("ZIP parser round trip changed the expected mappings")
        dump(staging / "coverage.json", {
            "game_version": version, "unity_version": unity_version,
            **provenance, "external_files": externals, "text_assets": text_assets,
            "asset_counts": {kind: len(records) for kind, records in sorted(assets.items())},
            "coverage": counts, "gaps": report,
            "limitations": [
                "Different labels at the same choice key require a more specific loader key.",
                "UI candidates are serialized fields, not proof that a screen is reachable.",
                "Compiled, dynamic, image and audio text has no exhaustive inventory here.",
                "Windows import and visual checks were not run.",
            ],
        })
        with (staging / "ui-candidates.jsonl").open("w", encoding="utf-8") as file:
            for item in candidates:
                file.write(json.dumps(item, ensure_ascii=False) + "\n")
        with (staging / "media-candidates.jsonl").open("w", encoding="utf-8") as file:
            for item in sorted(media_assets, key=lambda row: (row["kind"], row["asset"], row["path_id"])):
                file.write(json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
        staging.rename(output)
    print(json.dumps(counts, indent=2))
    for group in ("dialogue", "choices", "ui"):
        print(group, dict(Counter(item["reason"] for item in report[group])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path, help="New output directory")
    parser.add_argument("--version", choices=(VERSION, "0.8.3d"), default=VERSION)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error(f"Output already exists: {args.output}")
    with args.archive.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    with TemporaryDirectory(prefix="thrust-assets-") as temporary:
        directory = Path(temporary)
        inputs = unpack_inputs(args.archive, directory)
        unity_version, assets, externals, text_assets, media_assets = read_assets(directory, version=args.version)
        write_export(args.output, args.version, unity_version, assets, externals, text_assets, media_assets,
                     {"archive_sha256": digest, "archive_inputs": inputs})


if __name__ == "__main__":
    main()
