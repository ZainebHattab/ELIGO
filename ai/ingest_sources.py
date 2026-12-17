import json
from pathlib import Path

import yaml
from pypdf import PdfReader

SRC = Path("ai/data/sources")
OUT = SRC / "clean"
OUT.mkdir(exist_ok=True)
for old in OUT.glob("*.json"):
    old.unlink()

def pages_of(path):
    if path.suffix == ".pdf":
        return [(i + 1, (p.extract_text() or "").strip()) for i, p in enumerate(PdfReader(path).pages)]
    return [(1, path.read_text(encoding="utf-8").strip())]


entries = yaml.safe_load((SRC / "manifest.yaml").read_text(encoding="utf-8"))
on_disk = {p.name for p in SRC.iterdir() if p.is_file() and p.name != "manifest.yaml"}
print("In manifest, not on disk:", sorted({e["file"] for e in entries} - on_disk))
print("On disk, not in manifest:", sorted(on_disk - {e["file"] for e in entries}))

for entry in entries:
    if entry["file"] not in on_disk:
        continue
    pages = pages_of(SRC / entry["file"])
    empty = [n for n, t in pages if len(t) < 50]
    data = {**entry, "pages": [{"page": n, "text": t} for n, t in pages]}
    (OUT / f'{entry["id"]}.json').write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(entry["id"], len(pages), "pages | nearly empty:", empty)

