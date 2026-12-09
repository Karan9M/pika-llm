"""Build a private, revision-pinned inventory of PikaKnowledge skill sources."""

import hashlib
import json
import subprocess
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent / "pika-knowledge-sources"
REPOS = ("emil", "transitions", "stageshow", "taste", "jakub")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def main():
    records = []
    for name in REPOS:
        repo = ROOT / name
        commit = git(repo, "rev-parse", "HEAD").decode().strip()
        origin = git(repo, "remote", "get-url", "origin").decode().strip()
        paths = (
            git(repo, "ls-tree", "-r", "--name-only", "-z", commit)
            .decode("utf-8")
            .split("\0")
        )
        licenses = [
            p
            for p in paths
            if PurePosixPath(p).name.upper().startswith(("LICENSE", "NOTICE"))
        ]
        count = 0
        for path in paths:
            if PurePosixPath(path).name != "SKILL.md":
                continue
            if name == "stageshow" and not path.startswith("stageshow/"):
                continue
            parents = PurePosixPath(path).parents
            record = {
                "source": name,
                "repository": origin,
                "commit": commit,
                "path": path,
                "license_candidates": [
                    p for p in licenses if PurePosixPath(p).parent in parents
                ],
                "review_status": "restricted_pending_review"
                if name == "transitions"
                else "pending_review",
            }
            if name != "transitions":
                raw = git(repo, "show", f"{commit}:{path}")
                record["sha256"] = hashlib.sha256(raw).hexdigest()
                record["text"] = raw.decode("utf-8-sig")
            records.append(record)
            count += 1
        print(f"{name}: {count} skill files")

    out = ROOT / "_extracted" / "skills.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"Total inventory: {len(records)}")
    print(f"Local review documents: {sum('text' in r for r in records)}")
    print(f"Metadata only: {sum('text' not in r for r in records)}")
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
