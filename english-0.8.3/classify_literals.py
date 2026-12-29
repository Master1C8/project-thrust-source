"""Apply the reviewed display roles to the original 0.8.3 IL literal index."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from inventory import write_jsonl


SOURCE_SHA256 = "d7db647e93a07f288866a16d0983144be717a20448683515786452b4d9708872"

# Line numbers are selectors in the byte-exact source inventory. Output IDs are method plus IL offset.
DISPLAY = {
    303: "ui:name.too-long",
    317: "native:TooltipManager.Show",
    390: "ui:contact.height",
    391: "ui:contact.weight",
    398: "native:TooltipManager.Show",
    399: "native:TooltipManager.Show",
    400: "ui:gallery.unlocks-version",
    401: "ui:gallery.page",
    402: "ui:gallery.unlocked",
    431: "ui:save.new",
    439: "ui:save.overwrite-prefix",
    441: "ui:save.load-prefix",
    442: "ui:save.load-suffix",
    450: "ui:log.you",
    458: "ui:cardio.target",
    460: "ui:cardio.steps-per-minute",
    467: "ui:gene.remaining-pairs",
    468: "ui:gene.required-stability",
    469: "ui:gene.sequence-stability",
    472: "ui:gene.bypassed",
    474: "ui:gene.success",
    476: "ui:gene.failed",
    520: "ui:save.notice-saved-prefix",
    529: "ui:save.notice-loaded-prefix",
    543: "ui:language.version-warning-start",
    544: "ui:language.version-warning-current",
    545: "ui:language.version-warning-end",
    561: "ui:clock.am",
    562: "ui:clock.pm",
    568: "ui:clock.day-prefix",
}

PROTECTED_DISPLAY = {
    275: "Default language self-name",
    300: "Default language self-name",
    414: "Planner separator",
    416: "Planner overflow indicator",
    420: "Initial slot label overwritten by save.new",
    426: "Filename separator consumed by slot label formatting",
    427: "Line separator in the slot label",
    429: "Initial slot label overwritten by save.new",
    440: "Confirmation punctuation",
    451: "Speaker separator",
    452: "Log paragraph separator",
    453: "Log narration markup",
    454: "Log narration markup",
    461: "DNA base symbol",
    462: "DNA base symbol",
    463: "DNA base symbol",
    464: "DNA base symbol",
    470: "DNA validation symbol",
    471: "DNA validation symbol",
    475: "DNA minigame reward amount and currency",
    477: "DNA minigame reward amount and currency",
    484: "Surfing timer format",
    512: "Autosave filename prefix used in deletion checks",
    513: "Autosave filename prefix used in detection",
    514: "Quick-save filename prefix used in detection",
    528: "Line separator in the slot label",
    540: "Default language self-name",
    564: "Clock format",
    565: "Clock format",
    569: "Clock format",
}

SAVE_CAPTION_INPUT = {433, 436, 501, 503}


def classify(path):
    content = path.read_bytes()
    if sha256(content).hexdigest() != SOURCE_SHA256:
        raise ValueError("The original IL string index has changed; recheck the classification selectors")
    rows = [json.loads(line) for line in content.splitlines()]
    selectors = [*DISPLAY, *PROTECTED_DISPLAY, *SAVE_CAPTION_INPUT]
    if len(set(selectors)) != len(selectors) or not all(0 < index <= len(rows) for index in selectors):
        raise ValueError("The display and preservation selectors overlap or are outside the inventory")

    seen = set()
    for index, row in enumerate(rows, start=1):
        location = row["method"], row["offset"]
        if location in seen:
            raise ValueError(f"Duplicate IL source location: {location}")
        seen.add(location)
        if index in DISPLAY:
            role, binding = "translate", DISPLAY[index]
        elif index in PROTECTED_DISPLAY:
            role, binding = "preserve", PROTECTED_DISPLAY[index]
        elif index in SAVE_CAPTION_INPUT:
            role, binding = "preserve", "Filename format; localize the derived save caption"
        else:
            role, binding = "preserve", None
        yield {**row, "id": f"{row['method']}@{row['offset']:04X}", "role": role, "binding": binding}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("literals", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    records = list(classify(args.literals))
    write_jsonl(args.output, records)
    print(json.dumps(Counter(row["role"] for row in records), sort_keys=True))
