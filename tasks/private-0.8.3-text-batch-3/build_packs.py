"""Build the 0.8.3 language batches using the shared LangPack builder."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
from subprocess import check_output, run
from tempfile import TemporaryDirectory
import json
import re
import sys
from unicodedata import category

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "english-0.8.3"))
from pack import assemble, fingerprint, load_source, read_jsonl
from inventory import CONTROL, PLACEHOLDER, preserve_markup

EXPORT = ROOT / "english-0.8.3/export/source-current"
TEMPLATE = ROOT / "english-0.8.3/export/source-revision/translation-index/ui-template.tsv"
LANGUAGES = {
    "fa": ("persian", "فارسی"), "ro": ("romanian", "română"),
    "hi": ("hindi", "हिन्दी"), "fil": ("filipino", "Filipino"),
    "el": ("greek", "ελληνικά"), "bg": ("bulgarian", "български"),
    "sr": ("serbian", "српски"), "sw": ("swahili", "Kiswahili"),
    "he": ("hebrew", "עברית"),
}
EARLIER = {
    "ar": ("arabic", "العربية", ("special-scenes", "game-text")),
    "cs": ("czech", "Čeština", ("special-scenes",)),
    "de": ("german", "Deutsch", ("special-scenes", "drafts")),
    "es": ("spanish", "Español", ("special-scenes",)),
    "es-419": ("spanish-latin-american", "Español latinoamericano", ("draft.jsonl",)),
    "fr": ("french", "Français", ("draft.jsonl",)),
    "hu": ("hungarian", "Magyar", ("special-scenes",)),
    "id": ("indonesian", "Bahasa Indonesia", ("special-scenes", "gameplay")),
    "it": ("italian", "Italiano", ("special-scenes",)),
    "ja": ("japanese", "日本語", ("special-scenes",)),
    "ko": ("korean", "한국어", ("draft",)),
    "nl": ("dutch", "Nederlands", ("draft.jsonl",)),
    "pl": ("polish", "Polski", ("special-scenes",)),
    "pt-BR": ("portuguese-brazilian", "Português (Brasil)", ("special-scenes",)),
    "ru": ("russian", "Русский", ("special-scenes",)),
    "th": ("thai", "ไทย", ("special-scenes",)),
    "tr": ("turkish", "Türkçe", ("special-scenes", "bound-drafts")),
    "uk": ("ukrainian", "Українська", ("special-scenes", "drafts")),
    "vi": ("vietnamese", "Tiếng Việt", ("draft.jsonl",)),
    "zh": ("chinese", "中文（简体）", ("special-scenes",)),
    "zh-TW": ("chinese-traditional", "中文（繁體）", ("completion-eligible.jsonl",)),
}


def read_json(path):
    return json.loads(path.read_bytes())


def match(path, pin):
    if fingerprint(path) != pin:
        raise ValueError(f"Saved fingerprint differs: {path}")
    return path


def pending_rows(path, units, pending):
    for row in read_jsonl(path):
        unit_id = row["id"]
        if unit_id.startswith("level0:2738:m_Options["):
            unit_id = unit_id.replace(":m_Options[", ":m_Options.m_Options[", 1)
        unit = units[unit_id]
        if unit["status"] not in ("candidate", "unbound") or unit_id in pending:
            raise ValueError(f"Unexpected or duplicate pending binding: {path} / {unit_id}")
        if sha256(unit["source"].encode("utf-8")).hexdigest() != row["source_sha256"]:
            raise ValueError(f"Source changed for pending binding: {path} / {unit_id}")
        preserve_markup(unit["source"], row["translation"], unit_id)
        pending[unit_id] = unit["kind"]


def glyph_requirements(locale, draft_paths, pending_paths):
    points = set()
    format_controls = set()

    def collect(text):
        text = PLACEHOLDER.sub("", CONTROL.sub("", text))
        for char in text:
            kind = category(char)
            if kind == "Cf":
                format_controls.add(ord(char))
            elif kind not in ("Cc", "Zl", "Zp"):
                points.add(ord(char))

    for path in (*draft_paths, *pending_paths):
        for row in read_jsonl(path):
            collect(row["translation"])
    for line in (locale / "extra-ui.tsv").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            cell = line.split("\t")[-1]
            escapes = {r"\t": "\t", r"\n": "\n", r"\r": "\r", r"\\": "\\"}
            collect(re.sub(r"\\[tnr\\]", lambda m: escapes[m[0]], cell))
    return {"required_codepoints": sorted(points), "format_controls": sorted(format_controls)}


def inputs(code, locale, record, units):
    locale = locale.resolve(strict=True)
    text = record["text"]
    if text["locale"] != code or text["source_index_sha256"] != fingerprint(
            EXPORT / "translation-index/units.jsonl"):
        raise ValueError(f"Final text is from the wrong locale or source: {code}")
    receipt = match(locale / "text-final.json", record["receipt_sha256"])
    if read_json(receipt)["text"] != text:
        raise ValueError(f"Final text receipts disagree: {code}")
    paths = text["final_artifact_sha256"]
    drafts, pending, pending_paths = [], {}, []
    if "extra-ui.tsv" not in paths:
        raise ValueError(f"Missing final UI table: {code}")
    for name, pin in paths.items():
        path = locale / name
        if not path.resolve().is_relative_to(locale):
            raise ValueError(f"Input escapes the locale directory: {name}")
        match(path, pin)
        if name == "draft.jsonl" or (path.parent == locale / "drafts" and path.suffix == ".jsonl"):
            drafts.append(path)
        elif name == "pending-bindings.jsonl" or (path.parent == locale / "pending-bindings" and
                                                  path.suffix == ".jsonl"):
            pending_rows(path, units, pending)
            pending_paths.append(path)
        elif name != "extra-ui.tsv":
            raise ValueError(f"Unexpected final artifact: {name}")
    if not drafts or len(pending) != text["pending_bindings"]:
        raise ValueError(f"Wrong draft or pending-binding coverage: {code}")
    return sorted(drafts), pending, pending_paths


def earlier_inputs(locale, relative_drafts, units):
    def files(name):
        path = locale / name
        selected = sorted(path.glob("*.jsonl")) if path.is_dir() else [path]
        if not selected or any(not p.is_file() or not p.resolve().is_relative_to(locale) for p in selected):
            raise ValueError(f"Missing or invalid authored inputs: {path}")
        return selected

    drafts = [path for name in relative_drafts for path in files(name)]
    if locale.name == "zh-TW-0.8.3":
        pending_source = "completion-pending.jsonl"
    elif (locale / "pending-bindings.jsonl").is_file():
        pending_source = "pending-bindings.jsonl"
    else:
        pending_source = "pending-bindings"
    pending_paths = files(pending_source)
    paths = {*drafts, *pending_paths, locale / "extra-ui.tsv"}
    pins = {path: fingerprint(path) for path in paths}
    pending = {}
    for path in pending_paths:
        pending_rows(path, units, pending)
    if len(pending) != 276:
        raise ValueError(f"Unexpected pending-binding coverage: {locale}")
    return drafts, pending, pending_paths, pins


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("patcher", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--original-dll", type=Path)
    parser.add_argument("--all-locales", action="store_true",
                        help="Include the 21 earlier authored locales as well as the closed batch")
    args = parser.parse_args()
    output = args.output.resolve()
    if args.output.is_symlink() or output.exists():
        parser.error(f"Output already exists: {args.output}")
    patcher = ["dotnet", args.patcher.resolve(strict=True)]
    pins = read_json(HERE / "inputs.json")["sourceFiles"]
    source_paths = [EXPORT / "coverage.json", EXPORT / "translation-index/units.jsonl",
                    EXPORT / "translation-index/preserve-exactly.jsonl", TEMPLATE]
    for path in source_paths:
        match(path, pins[str(path.relative_to(ROOT))])
    template = TEMPLATE.read_text(encoding="utf-8")
    source = load_source(EXPORT)
    units = {row["id"]: row for row in source[1]}
    roster = read_json(HERE / "final-text.json")["locales"]
    if set(roster) != set(LANGUAGES):
        raise ValueError("Final text roster differs from the requested languages")

    languages = dict(LANGUAGES)
    if args.all_locales:
        languages.update({code: (language, name) for code, (language, name, _) in EARLIER.items()})
    report = {
        "source_archive_sha256": source[3]["archive_sha256"],
        "source_inputs_sha256": {str(path.relative_to(ROOT)): fingerprint(path) for path in source_paths},
        "original_assembly_validated": bool(args.original_dll),
        "patcher_sha256": fingerprint(patcher[1]),
        "runtime": "pending",
        "visual": "pending",
        "locales": {},
    }
    with TemporaryDirectory(prefix=".final-packs-", dir=output.parent) as directory:
        built = Path(directory) / "output"
        built.mkdir()
        if args.original_dll:
            live_template = check_output([*patcher, "ui-template", args.original_dll], encoding="utf-8")
            if live_template != template:
                raise ValueError("Source assembly UI template differs from the pinned snapshot")
            run([*patcher, "check-bindings", args.original_dll], check=True)
            run([*patcher, "patch", args.original_dll, built / "ExtraText"], check=True)

        for code, (language, display_name) in languages.items():
            locale = ROOT / f"{code}-0.8.3"
            if code in roster:
                draft_paths, pending, pending_paths = inputs(code, locale, roster[code], units)
            else:
                draft_paths, pending, pending_paths, earlier_pins = earlier_inputs(locale, EARLIER[code][2], units)
            package = built / f"Project THRUST - {code.upper()} 0.8.3 LangPack.zip"
            result = assemble(source, locale, patcher, package, template=template,
                              language=language, code=code.lower(), display_name=display_name,
                              draft_paths=draft_paths)
            result["glyph_requirements"] = glyph_requirements(locale, draft_paths, pending_paths)
            if code in roster:
                _, confirmed, _ = inputs(code, locale, roster[code], units)
                if confirmed != pending:
                    raise ValueError(f"Pending binding inputs changed during the build: {code}")
                result["text_receipt_sha256"] = roster[code]["receipt_sha256"]
            else:
                for path, pin in earlier_pins.items():
                    match(path, pin)
                result["authored_input_sha256"] = {
                    str(path.relative_to(locale)): pin for path, pin in sorted(earlier_pins.items())
                }
            result.update(output=package.name, sha256=fingerprint(package), bytes=package.stat().st_size)
            if "pending_binding_ids" not in report:
                report["pending_binding_ids"] = sorted(pending)
                report["pending_bindings"] = dict(sorted(Counter(pending.values()).items()))
            elif sorted(pending) != report["pending_binding_ids"]:
                raise ValueError(f"Pending binding inventory differs across locales: {code}")
            report["locales"][code] = result
            print(f"{code}: {result['native_dialogue_pages']} pages, {len(pending)} pending bindings",
                  flush=True)
        (built / "build-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
        if output.exists():
            raise FileExistsError(output)
        built.rename(output)


if __name__ == "__main__":
    main()
