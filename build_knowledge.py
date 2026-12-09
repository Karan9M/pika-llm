"""Build a private, structured review corpus from PikaKnowledge sources.

No third-party content is approved for publication or training by this script.
"""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "pika-knowledge-sources"
NUMBER = re.compile(r"(?:\A|(?<=\n)|(?<=,))\s*(\d{1,3})\.\s+")
TAGS = {
    "typography": r"\b(fonts?|typograph\w*|headings?|letter.spacing|line.height|text.size|type.scale|serif|orphans?)\b",
    "colors": r"\b(colou?r\w*|palettes?|gradients?|contrast|neon|opacity|saturation)\b",
    "layout": r"\b(layout\w*|spacing|padding|margins?|grids?|composition|alignment|whitespace|hierarchy|symmetr\w*)\b",
    "motion": r"\b(animat\w*|transitions?|easing|spring|motion|choreograph\w*|bounce)\b",
    "interactions": r"\b(gestures?|hover|click\w*|buttons?|modals?|dropdowns?|focus|drag\w*|micro.interactions?|states?)\b",
    "accessibility": r"\b(accessib\w*|aria|keyboard|contrast|screen.reader|reduced.motion|touch.targets?)\b",
    "art-direction": r"\b(brand\w*|aesthet\w*|visual.identity|art.direction|taste|decorat\w*|shadows?|glassmorphism|icons?|emojis?)\b",
    "product-illustrations": r"\b(illustrat\w*|imagery|images?|photograph\w*|graphics?|showcase|stageshow|demos?)\b",
    "copywriting": r"\b(copywriting|writing|copy|buzzwords?|wording|taglines?|language|tone|content)\b",
    "responsiveness": r"\b(responsiv\w*|mobile|viewport\w*|breakpoints?|screen.size|desktop|tablet)\b",
    "engineering": r"\b(performance|html|css|javascript|components?|semantic\w*|render\w*|layout.shift|loading|framework\w*|state.machine)\b",
    "product-ux": r"\b(usability|navigation|onboarding|forms?|errors?|feedback|empty.states?|workflows?|product|checkout|search|filters?)\b",
}


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalized(text):
    return " ".join(text.casefold().split())


def categories(text):
    return [tag for tag, pattern in TAGS.items() if re.search(pattern, text, re.I)] or [
        "uncategorized"
    ]


def read_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]


def parse_checklist(text):
    matches = list(NUMBER.finditer(text))
    numbers = [int(match.group(1)) for match in matches]
    if numbers != list(range(1, 401)):
        missing = sorted(set(range(1, 401)) - set(numbers))
        duplicates = sorted(n for n, count in Counter(numbers).items() if count > 1)
        unexpected = sorted(set(numbers) - set(range(1, 401)))
        raise ValueError(
            f"Checklist must contain items 1–400 in order. Found {len(numbers)} markers. "
            f"Missing: {missing}; repeated: {duplicates}; unexpected: {unexpected}. "
            "If those lists are empty, check the numbering order."
        )
    if text[: matches[0].start()].strip():
        raise ValueError(
            "Unexpected text before item 1; remove the checklist preamble."
        )
    items = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        item = text[match.end() : end].strip().rstrip(",").strip()
        if not item:
            raise ValueError(f"Empty checklist item {i + 1}")
        items.append(item)
    return items


def build(root):
    skills = read_jsonl(root / "_extracted" / "skills.jsonl")
    checklist_file = root / "anti-slop.txt"
    raw_checklist = checklist_file.read_text(encoding="utf-8-sig")
    checklist = parse_checklist(raw_checklist)
    records = []
    for skill in skills:
        source = skill["source"]
        status = skill["review_status"]
        provenance = {
            key: skill[key]
            for key in (
                "source",
                "repository",
                "commit",
                "path",
                "license_candidates",
                "review_status",
            )
        }
        record = {
            "id": "skill-" + digest(f"{source}:{skill['commit']}:{skill['path']}")[:16],
            "kind": "skill_document",
            "provenance": provenance,
            "categories": categories(skill["path"].replace("-", " ")),
            "review_status": status,
            "training_approved": False,
        }
        if source != "transitions" and status == "pending_review" and "text" in skill:
            text = skill["text"]
            record.update(
                text=text,
                source_sha256=skill.get("sha256"),
                categories=categories(skill["path"].replace("-", " ") + "\n" + text),
            )
        records.append(record)
    for i, text in enumerate(checklist, 1):
        records.append(
            {
                "id": f"anti-slop-{i:03d}",
                "kind": "anti_slop_signal",
                "text": text,
                "categories": categories(text),
                "provenance": {
                    "source": "project_checklist",
                    "path": "anti-slop.txt",
                    "item": i,
                    "sha256": digest(raw_checklist),
                },
                "review_status": "pending_context_review",
                "training_approved": False,
            }
        )
    seen = {}
    duplicate_count = 0
    for record in records:
        if "text" not in record:
            continue
        key = digest(normalized(record["text"]))
        if key in seen:
            record["duplicate_of"] = seen[key]
            duplicate_count += 1
        else:
            seen[key] = record["id"]
    out = root / "_extracted" / "knowledge.jsonl"
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    counts = Counter(tag for record in records for tag in record["categories"])
    summary = {
        "skill_documents": len(skills),
        "skill_documents_with_text": sum(
            r["kind"] == "skill_document" and "text" in r for r in records
        ),
        "metadata_only": sum("text" not in r for r in records),
        "checklist_items": len(checklist),
        "total_records": len(records),
        "exact_duplicates_flagged": duplicate_count,
        "training_approved": 0,
        "category_counts": dict(sorted(counts.items())),
    }
    summary_path = out.with_name("knowledge_summary.json")
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"Saved: {out}")
    print(f"Saved: {summary_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    args = parser.parse_args()
    build(args.source_root)
