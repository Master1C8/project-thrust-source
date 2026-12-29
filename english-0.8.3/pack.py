"""Assemble a native LangPack and ExtraText from authored 0.8.3 text drafts."""

from argparse import ArgumentParser
from copy import deepcopy
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
from subprocess import DEVNULL, check_output, run
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from extract import VERSION, native_entries, parse_pack
from inventory import check_edit, create_inventory, json_bytes, project_assets, projected_records, read_jsonl


def check_snapshot(path, rows):
    if path.read_bytes() != b"".join(json_bytes(row) + b"\n" for row in rows):
        raise ValueError(f"Recomputed source differs from {path}")


def tsv_escape(text):
    return text.replace("\\", "\\\\").replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")


def read_translation(locale, assets, units, projection, *, draft_paths=None):
    editable = {row["id"]: row for row in units if row["status"] == "editable"}
    ui_text = {}
    for line in (locale / "extra-ui.tsv").read_text(encoding="utf-8").split("\n"):
        if not line or line.startswith("#"):
            continue
        kind, key, original, value = line.split("\t")
        if kind != "ui" or not key or not original or not value.strip() or (key, original) in ui_text:
            raise ValueError(f"Invalid or duplicate ExtraText UI row: {key!r}")
        ui_text[key, original] = value

    draft = {}
    if draft_paths is None:
        draft_paths = sorted((locale / "special-scenes").glob("*.jsonl"))
    for path in draft_paths:
        for entry in read_jsonl(path):
            key = entry["id"]
            if entry.keys() != {"id", "source_sha256", "translation"} or key not in editable or key in draft:
                raise ValueError(f"Unexpected or duplicate draft record: {key}")
            source = editable[key]
            if sha256(source["source"].encode("utf-8")).hexdigest() != entry["source_sha256"]:
                raise ValueError(f"Source text changed: {key}")
            draft[key] = entry["translation"]

    modified = deepcopy(assets)
    for key, row in editable.items():
        binding = row["binding"]
        target = modified[row["kind"]][row["asset"], row["path_id"]]
        if "extension_ui" in binding:
            if key in draft or (binding["extension_ui"], tsv_escape(row["source"])) not in ui_text:
                raise ValueError(f"Expected one ExtraText UI translation for {key}")
            continue
        if key not in draft:
            raise ValueError(f"Missing draft translation: {key}")
        value = draft[key]
        check_edit(row, value, target)
        *parents, field = row["selectors"]
        for part in parents:
            target = target[part]
        target[field] = value
    if project_assets(modified, units, edited=True) != projection:
        raise ValueError("Applying the draft changed protected serialized fields")
    return editable, draft, ui_text


def expected_bindings(editable, draft):
    native = ({}, {}, {})
    extension_choices = []
    for key, text in draft.items():
        row = editable[key]
        binding = row["binding"]
        if "pages" in binding:
            pages = [part.strip() for part in text.split("<page>") if part.strip()]
            entries = list(zip(binding["pages"], pages, strict=True))
            mapping = native[0]
        elif "extension" in binding:
            node_id, node_name, index = binding["extension"]
            extension_choices.append((node_name, node_id, index, row["source"], text))
            entries = [(binding["native_key"], text)] if "native_key" in binding else []
            mapping = native[1]
        else:
            entries = [(binding["key"], text)]
            mapping = native[2]
        for display_key, value in entries:
            if mapping.setdefault(display_key, value) != value:
                raise ValueError(f"Conflicting translations for native key {display_key!r}")
    return native, sorted(extension_choices, key=lambda row: row[:3])


def render_extra_tsv(template, ui_text, choices):
    lines = ["# kind\tkey\toriginal\ttranslation"]
    pending = ui_text.copy()
    for line in template.splitlines():
        if not line or line.startswith("#"):
            continue
        kind, key, original, empty = line.split("\t")
        if kind != "ui" or empty or (key, original) not in pending:
            raise ValueError(f"Missing or invalid UI template row: {key}")
        lines.append(line + pending.pop((key, original)))
    if pending:
        raise ValueError(f"ExtraText UI inputs were not used: {sorted(pending)}")
    lines.append("# kind\tnode ID\tnode name\tchoice index (zero-based)\toriginal\ttranslation")
    for name, node_id, index, original, translation in choices:
        fields = ("choice", node_id, name, str(index), original, translation)
        lines.append("\t".join(map(tsv_escape, fields)))
    return ("\n".join(lines) + "\n").encode("utf-8")


def fingerprint(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def load_source(export):
    assets, units, projection = create_inventory(export)
    index = export / "translation-index"
    check_snapshot(index / "units.jsonl", units)
    check_snapshot(index / "preserve-exactly.jsonl", projected_records(projection))
    coverage = json.loads((export / "coverage.json").read_bytes())
    return assets, units, projection, coverage


def assemble(source, locale, patcher, output, *, template, language, code, display_name, draft_paths=None,
             version=VERSION, extra_rows=(), menu_overrides=None):
    if not all(re.fullmatch(r"[a-z][a-z0-9-]*", value) for value in (language, code)):
        raise ValueError("Use explicit native language and locale identifiers.")
    if not display_name.strip() or any(char in display_name for char in "\r\n=\0"):
        raise ValueError("Invalid language display name.")
    if output.exists() or output.is_symlink():
        raise ValueError(f"Output already exists: {output}")

    assets, units, projection, coverage = source
    editable, draft, ui_text = read_translation(locale, assets, units, projection, draft_paths=draft_paths)
    expected, choices = expected_bindings(editable, draft)
    files, _, _, _, _ = native_entries(
        assets, coverage["external_files"], translations=draft, language=language, version=version
    )
    if menu_overrides:
        if expected[2].keys() & menu_overrides.keys():
            raise ValueError("Menu overrides overlap existing native bindings")
        expected[2].update(menu_overrides)
        files["Menus.txt"] = files.get("Menus.txt", "") + "".join(
            f"{key}={value}\n" for key, value in sorted(menu_overrides.items())
        )
    manifest = [
        f"language={language}", f"code={code}", f"display_name={display_name}",
        "author=VN Revival", "version=1.0", f"game_version={version}", "fallback=en",
        "", "graphs:",
    ]
    manifest.extend(line for line in files["manifest.txt"].splitlines() if line.startswith("    "))
    files["manifest.txt"] = "\n".join(manifest) + "\n"

    tsv = render_extra_tsv(template, ui_text, choices)
    if extra_rows:
        tsv += "".join("\t".join(map(tsv_escape, row)) + "\n" for row in extra_rows).encode("utf-8")
    with TemporaryDirectory(prefix=".langpack-", dir=output.parent) as temporary:
        staging = Path(temporary)
        native = staging / "native.zip"
        translations = staging / "translations.tsv"
        extended = staging / "extended.zip"
        with ZipFile(native, "x", compression=ZIP_DEFLATED) as package:
            for name, content in sorted(files.items()):
                package.writestr(ZipInfo(name), content.encode("utf-8"), compress_type=ZIP_DEFLATED)
        translations.write_bytes(tsv)
        run([*patcher, "pack", native, translations, extended], check=True, stdout=DEVNULL)
        entry_name = f"ThrustExtra-{version}.tsv"
        with ZipFile(extended) as package:
            members = package.namelist()
            if len(members) != len(files) + 1 or set(members) != files.keys() | {entry_name}:
                raise ValueError("Unexpected member set in the assembled ZIP")
            if package.read(entry_name) != tsv or any(
                package.read(name) != text.encode("utf-8") for name, text in files.items()
            ):
                raise ValueError("Pack assembly changed an archive member")
        if parse_pack(extended) != expected:
            raise ValueError("Native ZIP parser round trip changed the expected bindings")
        os.link(extended, output)
    return {
        "output": str(output), "editable_fields": len(editable),
        "native_dialogue_pages": len(expected[0]), "native_choice_keys": len(expected[1]),
        "native_ui_keys": len(expected[2]), "extra_text_choices": len(choices),
        "extra_text_ui": len(ui_text), "protected_objects": sum(map(len, projection.values())),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("locale", type=Path)
    parser.add_argument("original_dll", type=Path)
    parser.add_argument("patcher", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--language", required=True)
    parser.add_argument("--code", required=True)
    parser.add_argument("--display-name", required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        parser.error(f"Output already exists: {args.output}")
    patcher = ["dotnet", args.patcher]
    template = check_output([*patcher, "ui-template", args.original_dll], encoding="utf-8")
    receipt = assemble(load_source(args.export), args.locale, patcher, args.output,
                       template=template, language=args.language, code=args.code,
                       display_name=args.display_name)
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    main()
