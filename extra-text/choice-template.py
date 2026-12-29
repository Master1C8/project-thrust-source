"""Append the editable choice rows from the exact 0.8.3 extraction to the UI template."""
from argparse import ArgumentParser
import json
from pathlib import Path


def escape(text):
    return text.replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


parser = ArgumentParser(description=__doc__)
parser.add_argument("nodes", type=Path)
parser.add_argument("ui_template", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()

rows = []
keys = set()
with args.nodes.open(encoding="utf-8") as source:
    for line in source:
        node = json.loads(line)["data"]
        for index, choice in enumerate(node["choices"]):
            label = choice["choiceText"]
            if not label.strip():
                continue
            key = (node["id"], node["m_Name"], index)
            if key in keys:
                raise ValueError(f"Duplicate source choice key: {key!r}")
            keys.add(key)
            rows.append((*key, label))

ui = args.ui_template.read_text(encoding="utf-8").rstrip("\r\n")
with args.output.open("x", encoding="utf-8", newline="\n") as output:
    output.write(ui + "\n\n# kind\tnode ID\tnode name\tchoice index (zero-based)\toriginal\ttranslation\n")
    for node_id, name, index, label in sorted(rows, key=lambda row: (row[1], row[0], row[2])):
        output.write(f"choice\t{escape(node_id)}\t{escape(name)}\t{index}\t{escape(label)}\t\n")
print(f"{len(rows)} source choice rows")
