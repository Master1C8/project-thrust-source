"""Index the extracted Unity text and verify exact preservation in edited exports."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from extract import ASSET_CLASSES, STEAM_DEMO_VERSION, TAG, VERSION, dialogue_issue, dump, has_line_break, native_entries, reference


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def write_jsonl(path, rows):
    with path.open("xb") as stream:
        for row in rows:
            stream.write(json_bytes(row) + b"\n")


def read_assets(directory, *, expected_families=ASSET_CLASSES):
    files = {path.stem: path for path in directory.glob("*.jsonl")}
    if files.keys() != expected_families:
        raise ValueError(f"Unexpected asset families: {sorted(files.keys() ^ expected_families)}")
    assets = {}
    for kind, path in sorted(files.items()):
        rows = {}
        for row in read_jsonl(path):
            key = row["asset"], row["path_id"]
            if key in rows or row.keys() != {"asset", "path_id", "data"}:
                raise ValueError(f"Duplicate ID or unexpected record fields in {kind}: {key}")
            rows[key] = row["data"]
        assets[kind] = rows
    return assets


def index_units(assets, externals, gaps, candidates):
    excluded_nodes = {(row["asset"], row["path_id"]): row["reason"] for row in gaps["dialogue"]}
    excluded_choices = {
        (row["asset"], row["path_id"], row["index"]): row["reason"] for row in gaps["choices"]
    }
    excluded_ui = {
        (row["asset"], row["path_id"], row["field"]): row["reason"] for row in gaps["ui"]
    }
    keys_to_kind = {key: kind for kind, rows in assets.items() for key in rows}
    if len(keys_to_kind) != sum(map(len, assets.values())):
        raise ValueError("An asset object ID belongs to multiple serialized families")

    def unit(key, field, selectors, source, status, binding, **context):
        return {
            "id": f"{key[0]}:{key[1]}:{field}", "kind": keys_to_kind[key],
            "asset": key[0], "path_id": key[1], "selectors": selectors, "source": source,
            "status": status, "binding": binding, **context,
        }

    for key, node in assets["DialogueNode"].items():
        graph_key = reference(key[0], node["parentGraph"], externals)
        graph = assets["DialogueGraph"].get(graph_key, {}).get("m_Name", "_Unassigned")
        name, node_id = node["m_Name"], node["id"]
        context = dict(graph=graph, node=name, node_id=node_id)
        body = node["dialogueText"]
        if body.strip():
            issue = excluded_nodes.get(key)
            status = "editable"
            if issue:
                status = "protected" if issue == "tag_only_auto_advance" else "unbound"
            pages = [page for page in body.split("<page>") if page.strip()]
            page_keys = [f"{name}.{index}" for index in range(len(pages))]
            yield unit(
                key, "dialogueText", ["dialogueText"], body, status,
                None if issue else {"path": f"graphs/{graph}.txt", "pages": page_keys},
                reason=issue, **context,
            )
        if node["speakerName"].strip():
            player_token = node["speakerName"].lower() == "(you)"
            yield unit(key, "speakerName", ["speakerName"], node["speakerName"],
                       "protected" if player_token else "unbound", None,
                       reason="player_name_token" if player_token else "no_confirmed_display_overlay", **context)
        for index, choice in enumerate(node["choices"]):
            label = choice["choiceText"]
            if label.strip():
                destination = reference(key[0], choice["nextNode"], externals)
                destination_name = assets["DialogueNode"].get(destination, {}).get("m_Name")
                issue = excluded_choices.get((*key, index))
                binding = {"extension": [node_id, name, index]}
                if not issue:
                    binding["native_key"] = f"{name}.{destination_name}"
                yield unit(key, f"choices[{index}].choiceText", ["choices", index, "choiceText"],
                           label, "editable", binding, reason=issue,
                           destination=destination, seconds=choice["timeLimit"], **context)

    for item in candidates:
        key = item["asset"], item["path_id"]
        field = item["field"]
        selectors = [int(token) if token.isdecimal() else token for token in re.findall(r"\w+", field)]
        reason = excluded_ui.get((*key, field))
        status = "editable"
        if reason:
            status = "unbound"
        elif keys_to_kind[key] == "TextMeshProUGUI":
            status = "candidate"
        binding = None if reason else {"path": item["native_file"], "key": item["text"]}
        if keys_to_kind[key] == "GeneRepairMinigame" and field == "autoWinText":
            status, binding, reason = "editable", {"extension_ui": "gene.bypassed"}, None
        if keys_to_kind[key] == "TMP_Dropdown":
            field = f"m_Options.{field}"
            selectors.insert(0, "m_Options")
        yield unit(key, field, selectors, item["text"], status, binding, reason=reason)


CONTROL = re.compile(rf"{TAG.pattern}|\^")
PLACEHOLDER = re.compile(r"\(you\)|\{\d+(?:,-?\d+)?(?::[^{}]+)?\}", re.IGNORECASE)
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")


def preserve_markup(source, target, unit_id):
    if CONTROL.findall(source) != CONTROL.findall(target):
        raise ValueError(f"Changed markup, page breaks or control tags at {unit_id}")
    source_slots = [Counter(PLACEHOLDER.findall(page)) for page in source.split("<page>")]
    target_slots = [Counter(PLACEHOLDER.findall(page)) for page in target.split("<page>")]
    if source_slots != target_slots:
        raise ValueError(f"Changed or moved a placeholder across pages at {unit_id}")


def check_edit(row, value, original):
    unit_id = row["id"]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Empty or non-string edited value at {unit_id}")
    preserve_markup(row["source"], value, unit_id)
    binding = row["binding"]
    if "pages" in binding:
        pages = [page.strip() for page in value.split("<page>") if page.strip()]
        issue = dialogue_issue({**original, "dialogueText": value}, pages, 1)
        if issue or len(pages) != len(binding["pages"]):
            raise ValueError(f"Edited dialogue is not representable in the native pack at {unit_id}: {issue or 'page count'}")
    elif "key" in binding and (has_line_break(value) or value != value.strip()):
        raise ValueError(f"Edited UI replacement loses whitespace in the native pack at {unit_id}")


def project_assets(assets, units, edited=False):
    projection = deepcopy(assets)
    seen = set()
    for row in units:
        unit_id = row["id"]
        if unit_id in seen:
            raise ValueError(f"Duplicate text unit: {unit_id}")
        seen.add(unit_id)
        key = (row["asset"], row["path_id"])
        original = projection[row["kind"]][key]
        parent = original
        *parents, field = row["selectors"]
        for part in parents:
            parent = parent[part]
        value = parent[field]
        if edited and row["status"] == "editable":
            if value != row["source"]:
                check_edit(row, value, original)
        elif value != row["source"]:
            raise ValueError(f"Unexpected original or edited value at {unit_id}")
        if row["status"] == "editable":
            parent[field] = None
    return projection


def create_inventory(export, *, version=VERSION):
    expected = ASSET_CLASSES - {"ImageIndex"} if version == STEAM_DEMO_VERSION else ASSET_CLASSES
    assets = read_assets(export / "source", expected_families=expected)
    coverage = json.loads((export / "coverage.json").read_bytes())
    if coverage["game_version"] != version:
        raise ValueError(f"Unexpected source version: {coverage['game_version']!r}")
    externals = coverage["external_files"]
    files, _, gaps, counts, candidates = native_entries(assets, externals, version=version)
    # Reopening JSONL visits families in filename order, unlike Unity's object walk.
    if coverage["coverage"] != counts or coverage["gaps"].keys() != gaps.keys() or any(
        Counter(map(json_bytes, rows)) != Counter(map(json_bytes, coverage["gaps"][kind]))
        for kind, rows in gaps.items()
    ):
        raise ValueError("Recomputed source mappings differ from the extraction receipt")
    if Counter(map(json_bytes, candidates)) != Counter(map(json_bytes, read_jsonl(export / "ui-candidates.jsonl"))):
        raise ValueError("Recomputed source UI candidates differ from the extraction")
    with ZipFile(export / f"Project THRUST - EN {version} preview LangPack.zip") as archive:
        if len(archive.infolist()) != len(files) or set(archive.namelist()) != files.keys() or any(
            archive.read(name) != text.encode("utf-8") for name, text in files.items()
        ):
            raise ValueError("Recomputed native pack differs from the extracted preview")
    units = list(index_units(assets, externals, gaps, candidates))
    projection = project_assets(assets, units)
    return assets, units, projection


def projected_records(projection):
    for kind, rows in projection.items():
        for key, value in sorted(rows.items()):
            yield {"kind": kind, "asset": key[0], "path_id": key[1], "data": value}


def summarize(units):
    buckets = defaultdict(list)
    for row in units:
        buckets[row["status"]].append(row["source"])
    return {
        status: {
            "occurrences": len(values),
            "distinct_original_strings": len(set(values)),
            "words_excluding_known_controls": sum(
                len(WORD.findall(PLACEHOLDER.sub("", TAG.sub("", value)))) for value in values
            ),
        }
        for status, values in sorted(buckets.items())
    }


def bind_cases(path, assets, units):
    registry = json.loads(path.read_bytes())
    if registry["build"] != f"Private {VERSION}":
        raise ValueError(f"Unexpected case registry build: {registry['build']!r}")
    source_objects = {key: row["m_Name"] for family in assets.values() for key, row in family.items()}
    ids = defaultdict(list)
    for row in units:
        ids[row["asset"], row["path_id"]].append(row["id"])
    cases = {}
    for case in registry["cases"]:
        case_id = case["case"]
        if case_id in cases:
            raise ValueError(f"Duplicate case: {case_id}")
        sources = []
        for locator in case["sourceNodes"]:
            key = locator["asset"], locator["pathId"]
            if source_objects.get(key) != locator["name"]:
                raise ValueError(f"Case {case_id} points to a different source object at {key}")
            sources.append({"asset": key[0], "path_id": key[1], "unit_ids": ids[key]})
        cases[case_id] = sources
    return cases


def verify(export, edited):
    _, units, original = create_inventory(export)
    candidate = project_assets(read_assets(edited), units, edited=True)
    for kind, expected in original.items():
        actual = candidate[kind]
        if actual.keys() != expected.keys():
            raise ValueError(f"Asset IDs changed in {kind}")
        for key, value in expected.items():
            if json_bytes(actual[key]) != json_bytes(value):
                raise ValueError(f"Protected serialized values changed at {kind} {key}")
    print(f"Verified exact protected values across {sum(map(len, original.values()))} serialized objects")


def verify_draft(export, draft):
    assets, units, _ = create_inventory(export)
    editable = {row["id"]: row for row in units if row["status"] == "editable"}
    checked = set()
    for translation in read_jsonl(draft):
        if translation.keys() != {"id", "source_sha256", "translation"}:
            raise ValueError("Draft records require id, source_sha256 and translation")
        unit_id = translation["id"]
        if unit_id in checked or unit_id not in editable:
            raise ValueError(f"Duplicate ID or no verified display binding: {unit_id}")
        row = editable[unit_id]
        if sha256(row["source"].encode("utf-8")).hexdigest() != translation["source_sha256"]:
            raise ValueError(f"The source text changed at {unit_id}")
        original = assets[row["kind"]][row["asset"], row["path_id"]]
        check_edit(row, translation["translation"], original)
        checked.add(unit_id)
    if not checked:
        raise ValueError("The draft has no translation records")
    print(f"Verified source identity and protected syntax in {len(checked)} draft units")


def write_inventory(export, output, case_registry):
    if output.exists() or output.is_symlink():
        raise ValueError(f"Output already exists: {output}")
    assets, units, projection = create_inventory(export)
    with TemporaryDirectory(prefix=".inventory-", dir=output.parent) as directory:
        staging = Path(directory) / "result"
        staging.mkdir()
        write_jsonl(staging / "units.jsonl", units)
        write_jsonl(staging / "preserve-exactly.jsonl", projected_records(projection))
        summary = {"game_version": VERSION, "coverage": summarize(units), "sha256": {}}
        evidence = [export / "coverage.json", staging / "units.jsonl", staging / "preserve-exactly.jsonl"]
        if case_registry:
            cases = bind_cases(case_registry, assets, units)
            case_output = staging / "case-units.json"
            dump(case_output, cases)
            summary["case_registry"] = {
                "cases": len(cases), "object_references": sum(map(len, cases.values()))
            }
            evidence.extend([case_registry, case_output])
        for path in evidence:
            with path.open("rb") as stream:
                summary["sha256"][path.name] = file_digest(stream, "sha256").hexdigest()
        for path in sorted((export / "source").glob("*.jsonl")):
            with path.open("rb") as stream:
                summary["sha256"][f"source/{path.name}"] = file_digest(stream, "sha256").hexdigest()
        dump(staging / "summary.json", summary)
        staging.rename(output)
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path, help="Existing unmodified 0.8.3 export")
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--output", type=Path, help="New source-index output directory")
    destination.add_argument("--verify", type=Path, help="Check edited serialized JSONL for protected changes")
    destination.add_argument("--verify-draft", type=Path, help="Check authored JSONL for source identity and syntax")
    parser.add_argument("--case-registry", type=Path, help="Bind existing special cases when creating an index")
    args = parser.parse_args()
    if args.output:
        write_inventory(args.export, args.output, args.case_registry)
    else:
        if args.case_registry:
            parser.error("--case-registry requires --output")
        if args.verify_draft:
            verify_draft(args.export, args.verify_draft)
        else:
            verify(args.export, args.verify)


if __name__ == "__main__":
    main()
