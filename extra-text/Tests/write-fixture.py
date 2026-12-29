from pathlib import Path
import json
import sys

nodes_path, template_path, tsv_path, json_path = map(Path, sys.argv[1:])
with nodes_path.open(encoding="utf-8") as file:
    node = next(node for line in file if (node := json.loads(line)["data"])["m_Name"] == "CarlaStudy_Node_17")
choice_settings = [
    {"index": index, "text": choice["choiceText"], "replacement": f"Проверка {index}"}
    for index, choice in enumerate(node["choices"])
]
assert len({choice["nextNode"]["m_PathID"] for choice in node["choices"]}) == 1
assert len({choice["text"] for choice in choice_settings}) == len(choice_settings) == 3
translations = {
    ("ui", "gene.remaining-pairs"): "Пар осталось: ",
    ("ui", "gallery.page"): "{1} : {0}",
}
for choice in choice_settings:
    translations[("choice", node["id"], node["m_Name"], str(choice["index"]))] = choice["replacement"]
with tsv_path.open("x", encoding="utf-8") as output:
    for line in template_path.read_text(encoding="utf-8").splitlines():
        cells = line.split("\t")
        key = tuple(cells[:4] if cells[0] == "choice" else cells[:2])
        output.write(line + translations.pop(key, "") + "\n")
assert not translations
json_path.write_text(json.dumps({"id": node["id"], "name": node["m_Name"], "choices": choice_settings},
                                ensure_ascii=False), encoding="utf-8")
