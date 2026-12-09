"""Merge PikaKnowledge drafts and queue overlap/context reviews. No training or publication."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import re
import unicodedata


# Human-readable seed candidates identified by comparing the current draft principles.
# These are suggestions, not confirmed equivalences or contradictions.
OVERLAPS = [
    (2, 265),
    (4, 272),
    (5, 255),
    (6, 231),
    (7, 242),
    (8, 267),
    (9, 270),
    (10, 184),
    (12, 273),
    (13, 268),
    (14, 269),
    (15, 274),
    (20, 76),
    (21, 271),
    (24, 52),
    (31, 28),
    (32, 336),
    (34, 34),
    (35, 33),
    (36, 40),
    (37, 39),
    (42, 89),
    (48, 143),
    (50, 142),
    (54, 205),
    (55, 218),
    (56, 231),
    (58, 190),
    (61, 169),
    (62, 181),
    (63, 180),
    (64, 179),
    (76, 19),
    (80, 262),
    (87, 181),
    (93, 224),
    (98, 170),
    (108, 251),
    (1, 264),
    (1, 246),
]
CONTEXT_PAIRS = [
    (
        44,
        256,
        "Hover feedback can be useful; essential actions must also work with keyboard and touch.",
    ),
    (
        54,
        206,
        "Prefer undo for low-risk reversible actions; protect high-impact or irreversible deletion.",
    ),
    (
        41,
        54,
        "Concentric radii can improve nested surfaces without requiring rounded containers everywhere.",
    ),
    (
        58,
        166,
        "Purposeful entrance motion is compatible with avoiding repetitive decorative animation.",
    ),
    (
        76,
        7,
        "Translucency can communicate layering, but must not compromise readability.",
    ),
    (
        121,
        149,
        "A clearly marked conceptual demo is not a license to misrepresent a real product.",
    ),
]
STOP = set(
    "a an the to of and or in on for with by is are be that this it their its as when where from at only use using choose make keep provide avoid appropriate meaningful actual according rather than can should".split()
)


def read_jsonl(path):
    records = []
    with path.open(encoding="utf-8-sig") as file:
        for n, line in enumerate(file, 1):
            if line.strip():
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"{path}:{n}: {exc}") from exc
                if not isinstance(record, dict):
                    raise ValueError(f"{path}:{n}: expected a JSON object")
                records.append(record)
    return records


def write_jsonl(path, records):
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


def norm(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def tokens(text):
    return set(norm(text).split()) - STOP


def validate(records, prefix, expected_count):
    expected = {f"{prefix}-{i:03}" for i in range(1, expected_count + 1)}
    ids = [r.get("id") for r in records]
    if len(ids) != expected_count or set(ids) != expected:
        raise ValueError(f"{prefix}: missing, duplicate or unexpected IDs")
    for r in records:
        for key in (
            "category",
            "principle",
            "exception",
            "scope",
            "evaluation_method",
            "review_status",
        ):
            if not isinstance(r.get(key), str) or not r[key].strip():
                raise ValueError(f"{r['id']}: invalid {key}")
        if (
            not isinstance(r.get("source"), dict)
            or r.get("training_approved") is not False
        ):
            raise ValueError(f"{r['id']}: expected provenance and an unapproved draft")
        if prefix == "expert" and r["source"].get("source_id") not in {
            "emil",
            "jakub",
            "taste",
            "stageshow",
        }:
            raise ValueError(f"{r['id']}: unexpected or restricted source")


def main():
    root = Path(__file__).resolve().parent
    private = root.parent / "pika-knowledge-sources" / "_extracted"
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--anti", type=Path, default=root / "knowledge" / "anti-slop-knowledge.jsonl"
    )
    p.add_argument(
        "--expert", type=Path, default=private / "expert-design-knowledge.jsonl"
    )
    p.add_argument("--out", type=Path, default=private)
    a = p.parse_args()
    out = a.out.resolve()
    if out == root or root in out.parents:
        p.error(
            "Merged expert content must stay outside the project repository during review."
        )

    anti = read_jsonl(a.anti)
    expert = read_jsonl(a.expert)
    validate(anti, "anti-slop", 400)
    validate(expert, "expert", 125)
    records = anti + expert
    by_id = {r["id"]: r for r in records}
    pairs = {}

    def add(left, right, kind, reason, score=None):
        key = tuple(sorted((left, right)))
        if key not in pairs:
            pairs[key] = {
                "left": key[0],
                "right": key[1],
                "signals": [],
                "status": "pending_review",
                "decision": None,
            }
        signal = {"type": kind, "reason": reason}
        if score is not None:
            signal["similarity"] = round(score, 3)
        pairs[key]["signals"].append(signal)

    for e, s in OVERLAPS:
        add(
            f"expert-{e:03}",
            f"anti-slop-{s:03}",
            "curated_overlap",
            "Related guidance; compare scope, wording, exceptions and provenance before consolidation.",
        )
    for e, s, reason in CONTEXT_PAIRS:
        add(f"expert-{e:03}", f"anti-slop-{s:03}", "context_check", reason)

    normalized = {r["id"]: norm(r["principle"]) for r in records}
    words = {r["id"]: tokens(r["principle"]) for r in records}
    for x, y in combinations(records, 2):
        left, right = x["id"], y["id"]
        if normalized[left] == normalized[right]:
            add(
                left,
                right,
                "exact_normalized",
                "Identical normalized principle text; metadata may still differ.",
                1.0,
            )
            continue
        w1, w2 = words[left], words[right]
        shared = w1 & w2
        if len(shared) >= 3:
            score = len(shared) / len(w1 | w2)
            if score >= 0.40:
                add(
                    left,
                    right,
                    "lexical_overlap",
                    "Shared informative words: " + ", ".join(sorted(shared)),
                    score,
                )

    queue = []
    links = defaultdict(list)
    for i, (key, pair) in enumerate(sorted(pairs.items()), 1):
        pair["review_id"] = f"review-{i:03}"
        for side, ident in zip(("left", "right"), key):
            r = by_id[ident]
            pair[side + "_context"] = {
                k: r[k]
                for k in ("principle", "exception", "scope", "category", "source")
            }
            links[ident].append(pair["review_id"])
        queue.append(pair)

    merged = [{**r, "overlap_review_ids": links.get(r["id"], [])} for r in records]
    counts = Counter(s["type"] for p in queue for s in p["signals"])
    summary = {
        "anti_slop_records": len(anti),
        "expert_records": len(expert),
        "total_records": len(merged),
        "review_pairs": len(queue),
        "review_signals": dict(sorted(counts.items())),
        "records_flagged_for_pair_review": len(links),
        "records_removed": 0,
        "training_approved": sum(r["training_approved"] for r in merged),
        "category_counts": dict(sorted(Counter(r["category"] for r in merged).items())),
        "method": "Curated candidate pairs plus normalized exact and lexical overlap; not exhaustive semantic or contradiction detection.",
    }
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "merged-knowledge.jsonl", merged)
    write_jsonl(out / "knowledge-review.jsonl", queue)
    (out / "merge-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    print(f"Saved to: {out}")


if __name__ == "__main__":
    main()
