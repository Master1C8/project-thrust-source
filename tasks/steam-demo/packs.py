"""Rebind the released translations and record every unresolved demo text field."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from source import INPUTS_SHA256, ROOT, STEAM_DEMO_VERSION

sys.path.insert(0, str(ROOT / "tasks/private-0.8.3d"))
from port import ARCHIVE, display_overlays, field, transfer_candidates, write_records
from extract import parse_pack
from inventory import create_inventory, preserve_markup, read_jsonl
from pack import assemble, fingerprint, tsv_escape

RELEASE_SHA256 = "caae0379da99892cc78a919925afe90a2a567f5bc760b7bcc63612eda580856b"
DISPLAY_SOURCE = Path(__file__).with_name("display-source.json")
PAYLOAD = "Resources/LocalizationPayload/"
EXTRA = "ThrustExtra-0.8.3d.tsv"
ESCAPES = {"\\": "\\", "r": "\r", "n": "\n", "t": "\t"}


def read_export(path, version, provenance_key, expected):
    assets, rows, projection = create_inventory(path, version=version)
    coverage = json.loads((path / "coverage.json").read_bytes())
    if coverage[provenance_key] != expected:
        raise ValueError(f"Unexpected source identity in {path}")
    return assets, rows, projection, coverage


def extra_table(pack):
    def unescape(value):
        return re.sub(r"\\([\\rnt])", lambda match: ESCAPES[match[1]], value)

    ui, choices = {}, {}
    for line in pack.read(EXTRA).decode("utf-8-sig").split("\n"):
        if not line or line.startswith("#"):
            continue
        kind, *parts = map(unescape, line.split("\t"))
        key, value = tuple(parts[:-1]), parts[-1]
        table = ui if kind == "ui" else choices
        if kind not in {"ui", "choice"} or key in table:
            raise ValueError(f"Unexpected or duplicate ExtraText key: {key}")
        table[key] = value
    return ui, choices


def private_value(row, assets, native, ui, choices):
    source = row["source"]
    binding = row["binding"] or {}
    if "pages" in binding and all(key in native[0] for key in binding["pages"]):
        values = iter(native[0][key] for key in binding["pages"])
        return "<page>".join(next(values) if part.strip() else part for part in source.split("<page>"))
    if "extension" in binding:
        node, name, index = binding["extension"]
        return choices.get((node, name, str(index), source))
    if "extension_ui" in binding:
        return ui.get((binding["extension_ui"], source))
    if "key" in binding:
        return native[2].get(binding["key"])
    if row["kind"] == "DialogueNode" and row.get("node_id"):
        prefix = {"dialogueText": "node.body", "speakerName": "node.speaker"}.get(field(row))
        if prefix:
            return ui.get((f"{prefix}/{row['node_id']}", source))
    if row["kind"] == "CharacterData" and field(row) in {"displayName", "fullname", "race"}:
        character = assets["CharacterData"][row["asset"], row["path_id"]]["m_Name"]
        return ui.get((f"character.{field(row)}/{character}", source))
    return None


def demo_targets(demo, old, transferred, native, ui, choices):
    targets, overlays, unresolved = {}, {}, {}
    previous = {
        row["id"]: private_value(row, old[0], native, ui, choices)
        for row in old[1] if row["status"] != "protected"
    }
    for row in demo[1]:
        if row["status"] == "protected":
            continue
        unit = row["id"]
        binding = row["binding"] or {}
        candidates = {previous.get(key) for key in transferred.get(unit, ("", []))[1]} - {None}
        # UI keys in the released pack are an exact global dictionary.
        if "key" in binding and row["source"] == binding["key"] and binding["key"] in native[2]:
            candidates.add(native[2][binding["key"]])
        value = None
        if len(candidates) == 1:
            candidate, = candidates
            try:
                preserve_markup(row["source"], candidate, unit)
                value = candidate
            except ValueError:
                unresolved[unit] = "incompatible source controls"
        if value is None:
            unresolved.setdefault(unit, "conflicting translations" if candidates else "no released translation with a proven source match")
        if row["status"] == "editable":
            targets[unit] = row["source"] if value is None else value
        elif value is not None:
            overlays[unit] = value
    extra, menus, claimed = display_overlays(demo, targets, overlays)
    for unit in overlays.keys() - claimed:
        unresolved[unit] = "translation available, display binding unverified"
    return targets, extra, menus, claimed, unresolved


def apply_authored_text(path, rows, targets, unresolved):
    """Fill previously unresolved display fields using source-bound authored text."""
    demo_rows = {row["id"]: row for row in rows}
    expected = targets.keys() & unresolved.keys()
    applied = set()
    for entry in read_jsonl(path):
        unit = entry["id"]
        if entry.keys() != {"id", "source_sha256", "translation"} or unit in applied or unit not in expected:
            raise ValueError(f"Unexpected or already covered demo translation: {path.name} / {unit}")
        source = demo_rows[unit]["source"]
        if not isinstance(entry["translation"], str) or not entry["translation"].strip() or entry["translation"] == source:
            raise ValueError(f"Demo translation still equals its source: {path.name} / {unit}")
        # assemble() checks the complete edited source projection and both pack readers.
        if sha256(source.encode("utf-8")).hexdigest() != entry["source_sha256"]:
            raise ValueError(f"Demo source changed: {path.name} / {unit}")
        targets[unit] = entry["translation"]
        applied.add(unit)
        del unresolved[unit]
    if applied != expected:
        raise ValueError(f"Missing authored demo translations in {path.name}: {sorted(expected - applied)}")
    return len(applied)


def display_text(code, native_ui, source, path):
    menu_sources = dict(source["menus"])
    if code == "sr":
        menu_sources["other"] = "Other"
    authored_sources = source["contacts"] | menu_sources
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, text = line.split("\t")
        if key in values or key not in authored_sources or not text.strip() or text == authored_sources[key]:
            raise ValueError(f"Unexpected display translation in {path.name}: {key}")
        if key == "music":
            by, collective_license, track_license = text.split("|")
            if not all(part.strip() for part in (by, collective_license, track_license)):
                raise ValueError(f"Incomplete music credits in {path.name}")
            text = (f"{by} Kevin MacLeod (incompetech.com)<br>{collective_license}<br>"
                    "http://creativecommons.org/licenses/by/4.0/<br><br>"
                    f"Calm Emtim Bell music.mp3 — ZHRØ — https://freesound.org/s/614096/ — {track_license}")
        values[key] = text
    if values.keys() != authored_sources.keys():
        raise ValueError(f"Incomplete display translations in {path.name}")
    donor = {key: native_ui[key] for key in source["reusedContacts"]}
    if any(key == value for key, value in donor.items()):
        raise ValueError(f"Unexpected source-identical contact text in {code}")
    authored = {original: values[key] for key, original in authored_sources.items()}
    if len(authored) != len(values) or donor.keys() & authored.keys():
        raise ValueError(f"Overlapping demo display keys in {code}")
    return donor | authored


def build_locale(code, old_pack, old, demo, transferred, template, patcher, output, translations, display_source, display):
    native = parse_pack(old_pack)
    with ZipFile(old_pack) as pack:
        manifest = dict(line.split("=", 1) for line in pack.read("manifest.txt").decode("utf-8-sig").splitlines() if "=" in line)
        if manifest["code"] != code or manifest["game_version"] != "0.8.3d":
            raise ValueError(f"Unexpected released LangPack manifest: {code}")
        ui, choices = extra_table(pack)
    targets, overlays, menus, claimed, unresolved = demo_targets(demo, old, transferred, native, ui, choices)
    authored = apply_authored_text(translations, demo[1], targets, unresolved)
    added_display = display_text(code, native[2], display_source, display)
    if menus.keys() & added_display.keys():
        raise ValueError(f"New demo display keys already translated in {code}")
    menus.update(added_display)
    with TemporaryDirectory(prefix=".locale-", dir=output) as temporary:
        stage = Path(temporary)
        fields = stage / "translated.jsonl"
        write_records(fields, targets, {row["id"]: row for row in demo[1]})
        extras = ["# kind\tkey\toriginal\ttranslation"]
        for line in template.splitlines():
            if line.startswith("ui\t"):
                _, key, original, _ = line.split("\t")
                original = re.sub(r"\\([\\rnt])", lambda match: ESCAPES[match[1]], original)
                translated = ui[key, original]
                extras.append("\t".join(map(tsv_escape, ("ui", key, original, translated))))
        (stage / "extra-ui.tsv").write_text("\n".join(extras) + "\n", encoding="utf-8")
        result = output / f"THRUST Steam Demo - {code}.zip"
        report = assemble(demo, stage, patcher, result, template=template, language=manifest["language"],
                          code=code, display_name=manifest["display_name"], draft_paths=[fields],
                          version=STEAM_DEMO_VERSION, extra_rows=overlays, menu_overrides=menus)
    report["output"] = result.name
    report["sha256"] = fingerprint(result)
    report["unresolved"] = unresolved
    report["bound_overlays"] = len(claimed)
    report["added_bound_translations"] = authored
    report["added_display_translations"] = len(added_display)
    report["display_translations_sha256"] = fingerprint(display)
    report["authored_demo_sha256"] = fingerprint(translations)
    report["source_identical_bound"] = [
        row["id"] for row in demo[1]
        if row["id"] in targets and row["id"] not in unresolved and targets[row["id"]] == row["source"]
    ]
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("private_source", "demo_source", "release", "patcher", "ui_template", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--translations", type=Path, default=Path(__file__).resolve().parent / "translations")
    parser.add_argument("--display-translations", type=Path, default=Path(__file__).with_name("display-translations"))
    args = parser.parse_args()
    if fingerprint(args.release) != RELEASE_SHA256:
        raise ValueError("Expected the verified 0.8.3d-r2 release")
    old = read_export(args.private_source, "0.8.3d", "archive_sha256", ARCHIVE)
    demo = read_export(args.demo_source, STEAM_DEMO_VERSION, "steam_inputs_sha256", INPUTS_SHA256)
    transferred = transfer_candidates(demo, old, {row["id"] for row in old[1]})
    template = args.ui_template.read_text(encoding="utf-8-sig")
    display_source = json.loads(DISPLAY_SOURCE.read_bytes())
    with TemporaryDirectory(prefix=".demo-packs-", dir=args.output.parent) as temporary:
        stage = Path(temporary)
        result = stage / "result"
        result.mkdir()
        reports = {}
        with ZipFile(args.release) as release:
            config = json.loads(release.read("Resources/PackageConfig.json"))
            expected = {language["runtimeCode"] + ".jsonl" for language in config["languages"]}
            if {path.name for path in args.translations.glob("*.jsonl")} != expected:
                raise ValueError("The authored demo text must cover the complete LangPack roster")
            if {path.stem for path in args.display_translations.glob("*.tsv")} != {Path(name).stem for name in expected}:
                raise ValueError("The demo display text must cover the complete LangPack roster")
            for language in config["languages"]:
                code = language["runtimeCode"]
                pack = stage / "current.zip"
                pack.write_bytes(release.read(PAYLOAD + language["file"]["payloadPath"]))
                if fingerprint(pack) != language["file"]["payloadSHA256"] or code in reports:
                    raise ValueError(f"Unexpected language payload: {code}")
                reports[code] = build_locale(code, pack, old, demo, transferred, template,
                                             ["dotnet", args.patcher], result, args.translations / f"{code}.jsonl",
                                             display_source, args.display_translations / f"{code}.tsv")
        if len(reports) != 30 or args.output.exists():
            raise ValueError("Expected 30 locales and a new output directory")
        summary = {
            "version": STEAM_DEMO_VERSION,
            "steam_inputs_sha256": INPUTS_SHA256,
            "source_release_sha256": RELEASE_SHA256,
            "inventory": dict(Counter(row["status"] for row in demo[1])),
            "locales": reports,
        }
        (result / "coverage.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        result.rename(args.output)
    print(json.dumps({"inventory": summary["inventory"], "locales": len(reports),
                      "unresolved_per_locale": {code: len(row["unresolved"]) for code, row in reports.items()}}))


if __name__ == "__main__":
    main()
