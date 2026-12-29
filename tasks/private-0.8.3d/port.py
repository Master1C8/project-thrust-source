"""Build versioned 0.8.3d LangPacks by carrying forward proven 0.8.3 text."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory
import json
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "english-0.8.3"), str(ROOT / "tasks/private-0.8.3-text-batch-3")]
from build_packs import EARLIER, EXPORT, LANGUAGES, earlier_inputs, inputs, match, read_json
from extract import has_line_break, reference
from inventory import check_edit, create_inventory, preserve_markup
from pack import assemble, fingerprint, load_source, read_jsonl

VERSION = "0.8.3d"
ARCHIVE = "69a44d481de394527f04b2e977d6def38f0aa7361ec6d5771995e5be6e59b614"
ASSEMBLY = "a54c9921e39e54a9b93d19367d1c5d11e625106fcf5e6a417b1235cbe9c4525f"


def field(row):
    return row["id"].split(":", 2)[2]


def canonical_id(key):
    if key.startswith("level0:2738:m_Options["):
        return key.replace(":m_Options[", ":m_Options.m_Options[", 1)
    return key


def identity(row, assets, externals):
    kind = row["kind"]
    item = assets[kind][row["asset"], row["path_id"]]
    if kind == "DialogueNode":
        if not row.get("node_id"):
            return None
        if row["selectors"][0] == "choices":
            choice = item["choices"][row["selectors"][1]]
            destination = reference(row["asset"], choice["nextNode"], externals)
            target = assets[kind].get(destination)
            return kind, row["node_id"], "choice", target["id"] if target else None, row["source"]
        return kind, row["node_id"], field(row)
    name = item.get("m_Name")
    if name:
        return kind, name, field(row), row["source"]
    return None


def lookup_key(row):
    binding = row["binding"] or {}
    if "key" in binding:
        return row["kind"], binding["path"], binding["key"]
    return None


def raw_ui_key(row):
    binding = row["binding"] or {}
    if "key" in binding:
        return binding["key"]
    return None


def named_dialogue(row, assets, externals):
    if row["kind"] != "DialogueNode":
        return None
    item = assets["DialogueNode"][row["asset"], row["path_id"]]
    speaker = assets["CharacterData"].get(reference(row["asset"], item["speakerCharacter"], externals))
    speaker_key = speaker["m_Name"] if speaker else None
    return row["graph"], row["node"], field(row), item["speakerName"], speaker_key, row["source"]


def transfer_candidates(new, old, prior_ids):
    new_assets, new_rows, _, new_receipt = new
    old_assets, old_rows, _, old_receipt = old
    prior = {r["id"]: r for r in old_rows if r["id"] in prior_ids}
    stable_before, stable_after, lookup_before = defaultdict(list), defaultdict(list), defaultdict(list)
    named_before, named_after = defaultdict(list), Counter()
    for row in prior.values():
        ident = identity(row, old_assets, old_receipt["external_files"])
        if ident is not None:
            stable_before[ident].append(row)
        if lookup := lookup_key(row):
            lookup_before[lookup].append(row)
        if name := named_dialogue(row, old_assets, old_receipt["external_files"]):
            named_before[name].append(row)
    for row in new_rows:
        ident = identity(row, new_assets, new_receipt["external_files"])
        if ident is not None:
            stable_after[ident].append(row)
        if name := named_dialogue(row, new_assets, new_receipt["external_files"]):
            named_after[name] += 1

    mapped = {}
    for row in new_rows:
        ident = identity(row, new_assets, new_receipt["external_files"])
        candidates = stable_before.get(ident, [])
        if len(candidates) == len(stable_after.get(ident, [])) == 1:
            candidate = candidates[0]
            if candidate["source"] == row["source"]:
                mapped[row["id"]] = ("identity", [candidate["id"]])
                continue
        name = named_dialogue(row, new_assets, new_receipt["external_files"])
        if name and named_after[name] == 1 and len(named_before[name]) == 1:
            mapped[row["id"]] = ("graph, node and speaker", [named_before[name][0]["id"]])
            continue
        before = prior.get(row["id"])
        if (row["kind"] != "DialogueNode" and before and before["kind"] == row["kind"]
                and before["source"] == row["source"] and before["binding"] == row["binding"]):
            mapped[row["id"]] = ("same field", [row["id"]])
        elif (lookup := lookup_key(row)) is not None and lookup in lookup_before:
            mapped[row["id"]] = ("native key", [r["id"] for r in lookup_before[lookup] if r["source"] == row["source"]])
    return mapped


def locale_inputs(code, old_units, roster):
    locale = ROOT / f"{code}-0.8.3"
    if code in roster:
        drafts, _, pending = inputs(code, locale, roster[code], old_units)
        paths = {locale / name for name in roster[code]["text"]["final_artifact_sha256"]}
        pins = {path: fingerprint(path) for path in paths}
    else:
        drafts, _, pending, pins = earlier_inputs(locale, EARLIER[code][2], old_units)
    translations = {}
    for path in (*drafts, *pending):
        for row in read_jsonl(path):
            key = canonical_id(row["id"])
            if key in translations:
                raise ValueError(f"Duplicate authored translation {code}: {key}")
            translations[key] = row["translation"]
    if len(translations) != 11634:
        raise ValueError(f"Unexpected source text count for {code}: {len(translations)}")
    return translations, locale / "extra-ui.tsv", pins


def destination_draft(new, mapped, previous):
    assets, units, _, _ = new
    targets = {}
    missing = {}
    carried = {}
    pending = {}
    for row in units:
        key, source = row["id"], row["source"]
        if row["status"] == "protected" or "extension_ui" in (row["binding"] or {}):
            continue
        route, ids = mapped.get(key, ("unmapped", []))
        values = {previous[i] for i in ids if i in previous}
        if len(values) == 1:
            value = next(iter(values))
            try:
                if row["status"] == "editable":
                    check_edit(row, value, assets[row["kind"]][row["asset"], row["path_id"]])
                else:
                    preserve_markup(source, value, key)
            except ValueError:
                values.clear()
                route = "new display syntax"
        if values and len(values) == 1:
            carried[key] = route
            if row["status"] != "editable":
                pending[key] = value
        elif row["status"] == "editable":
            value = source
            missing[key] = "conflicting target text" if len(values) > 1 else route
        if row["status"] == "editable":
            targets[key] = value

    # The native UI dictionary is global. Reuse an exact saved replacement
    # for a newly indexed occurrence of the same active UI key.
    by_key = defaultdict(list)
    for row in units:
        if row["id"] in targets and (key := raw_ui_key(row)) is not None:
            by_key[key].append(row["id"])
    for ids in by_key.values():
        values = {targets[key] for key in ids if key in carried}
        if len(values) > 1:
            raise ValueError(f"Conflicting inherited values for shared native UI key: {ids}")
        if values:
            for key in ids:
                if key not in carried:
                    targets[key] = next(iter(values))
                    carried[key] = "existing global native key"
                    missing.pop(key, None)
    return targets, carried, pending, missing


def display_overlays(new, targets, pending):
    assets, units, _, _ = new
    extra, claimed, menus = {}, set(), defaultdict(list)
    occupied = {raw_ui_key(row) for row in units if row["id"] in targets}
    display_fields = {"displayName", "fullname", "race"}
    for row in units:
        unit_id = row["id"]
        if unit_id not in pending:
            continue
        source, value = row["source"], pending[unit_id]
        if row["kind"] == "DialogueNode" and row.get("node_id") and field(row) in {"dialogueText", "speakerName"}:
            kind = "body" if field(row) == "dialogueText" else "speaker"
            key = f"node.{kind}/{row['node_id']}"
        elif row["kind"] == "CharacterData" and field(row) in display_fields:
            character = assets["CharacterData"][row["asset"], row["path_id"]]["m_Name"]
            if not character:
                continue
            key = f"character.{field(row)}/{character}"
        elif (row["kind"] == "TextMeshProUGUI" and row["status"] == "candidate"
              and raw_ui_key(row) == source and source not in occupied and source == source.strip()
              and value == value.strip() and not has_line_break(source) and not has_line_break(value)
              and "=" not in source and not source.startswith("#")):
            menus[source].append((unit_id, value))
            continue
        else:
            continue
        if extra.setdefault((key, source), value) != value:
            raise ValueError(f"Conflicting exact-source display replacements for {key}")
        claimed.add(unit_id)
    overrides = {}
    for source, rows in menus.items():
        values = {value for _, value in rows}
        if len(values) == 1:
            overrides[source] = next(iter(values))
            claimed.update(unit for unit, _ in rows)
    return [("ui", key, source, value) for (key, source), value in sorted(extra.items())], overrides, claimed


def write_records(path, values, units):
    with path.open("x", encoding="utf-8") as stream:
        for key, value in sorted(values.items()):
            entry = dict(id=key, source_sha256=sha256(units[key]["source"].encode("utf-8")).hexdigest(),
                         translation=value)
            stream.write(json.dumps(entry, ensure_ascii=False) + "\n")


def build(args):
    output = args.output.resolve()
    if args.output.is_symlink() or output.exists():
        raise FileExistsError(args.output)
    match(args.original_dll, ASSEMBLY)
    patcher = ["dotnet", args.patcher.resolve(strict=True)]
    template = check_output([*patcher, "ui-template", args.original_dll], encoding="utf-8")
    old = load_source(EXPORT)
    old_units = {r["id"]: r for r in old[1]}
    manifest = read_json(ROOT / "tasks/private-0.8.3-text-batch-3/final-text.json")["locales"]
    new_receipt = read_json(args.export / "coverage.json")
    if new_receipt["archive_sha256"] != ARCHIVE:
        raise ValueError("Unexpected Private 0.8.3d archive.")
    new = (*create_inventory(args.export, version=VERSION), new_receipt)
    new_units = {r["id"]: r for r in new[1]}
    languages = {**LANGUAGES, **{code: values[:2] for code, values in EARLIER.items()}}
    report = dict(version=VERSION, archive_sha256=ARCHIVE, assembly_sha256=ASSEMBLY,
                  patcher_sha256=fingerprint(patcher[1]), original_source_index_sha256=fingerprint(
                      EXPORT / "translation-index/units.jsonl"), locales={})
    with TemporaryDirectory(prefix=".migration-", dir=output.parent) as temp:
        stage = Path(temp) / "result"
        stage.mkdir()
        (stage / "migration").mkdir()
        mapped = None
        baseline_ids = None
        for code, (language, name) in languages.items():
            previous, ui, pins = locale_inputs(code, old_units, manifest)
            if baseline_ids is None:
                baseline_ids = previous.keys()
                mapped = transfer_candidates(new, old, baseline_ids)
            elif baseline_ids != previous.keys():
                raise ValueError(f"Source scope differs from other locales: {code}")
            targets, carried, pending, missing = destination_draft(new, mapped, previous)
            extra_rows, menus, claimed = display_overlays(new, targets, pending)
            with TemporaryDirectory(prefix=".locale-", dir=temp) as tmp:
                locale = Path(tmp)
                (locale / "extra-ui.tsv").write_bytes(ui.read_bytes())
                draft = locale / "draft.jsonl"
                write_records(draft, targets, new_units)
                package = stage / f"Project THRUST - {code.upper()} {VERSION} LangPack.zip"
                row = assemble(new, locale, patcher, package, template=template, language=language,
                               code=code.lower(), display_name=name, draft_paths=[draft], version=VERSION,
                               extra_rows=extra_rows, menu_overrides=menus)
            for path, pin in pins.items():
                match(path, pin)
            row.update(output=package.name, sha256=fingerprint(package),
                       carried=dict(Counter(carried.values())), english_fallback=len(missing),
                       pending_display=len(pending.keys()-claimed), display_overlays=len(claimed),
                       extension_ui_with_overlays=len(extra_rows)+row["extra_text_ui"])
            report["locales"][code] = row
            (stage / "migration" / f"{code}.json").write_text(
                json.dumps({"english_fallback": missing, "display_overlays": sorted(claimed),
                            "carried_pending_ids": sorted(pending.keys()-claimed)},
                           ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(code, "reused", len(carried), "English fallback", len(missing), "linked display", len(claimed),
                  "pending display", len(pending.keys()-claimed), flush=True)
        (stage / "build-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if output.exists():
            raise FileExistsError(output)
        stage.rename(output)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for name in ("export", "patcher", "original_dll", "output"):
        parser.add_argument(name, type=Path)
    build(parser.parse_args())
