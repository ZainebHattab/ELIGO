import json
from pathlib import Path

import yaml

DATA = Path(__file__).parent / "data"
docs = {}
for path in (DATA / "sources" / "clean").glob("*.json"):
    doc = json.loads(path.read_text(encoding="utf-8"))
    docs[doc["id"]] = doc

for item in yaml.safe_load((DATA / "rag_questions.yaml").read_text(encoding="utf-8")):
    if not item["sources"]:
        continue
    print(f"\n=== {item['id']}: {item['q']}")
    for source_id in item["sources"]:
        for page in docs[source_id]["pages"]:
            text = " ".join(page["text"].split())
            for keyword in item["keywords"]:
                position = text.lower().find(keyword.lower())
                if position >= 0:
                    snippet = text[max(0, position - 80): position + 120]
                    print(f"  {source_id} p.{page['page']} [{keyword}] {snippet}")