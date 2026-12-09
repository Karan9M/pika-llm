import json, pathlib, random

root = pathlib.Path(__file__).parent
system = "You are Pika-01, a UI engineer. Return only a complete, responsive, standalone HTML document with inline CSS, semantic markup and accessible controls. Use original visual direction appropriate to the brief, realistic content, clear hierarchy and no unnecessary decoration."
rows = []
for f in sorted((root / "examples").glob("*.html")):
    prompt = f.with_suffix(".txt")
    if not prompt.exists():
        continue
    rows.append(
        {
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt.read_text(encoding="utf-8").strip()},
                {"role": "assistant", "content": f.read_text(encoding="utf-8").strip()},
            ]
        }
    )
if not rows:
    raise SystemExit("No HTML + TXT pairs")
random.Random(42).shuffle(rows)
(root / "datasets").mkdir(exist_ok=True)
(root / "datasets" / "train.jsonl").write_text(
    "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
)
print(
    f"Exported {len(rows)} examples. Keep independent held-out briefs elsewhere; do not train on them."
)
