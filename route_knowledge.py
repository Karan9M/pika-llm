"""Route PikaKnowledge drafts to candidate uses; never approve training automatically."""

import argparse
from collections import Counter
import json
from pathlib import Path

STATIC = {"visual_ui", "web_html", "responsive_ui", "marketing_page", "data_ui"}
INTERACTIVE = {"interactive_ui", "web_interactive"}
PRODUCTION = {"production_web", "production_system", "production_product", "ai_product"}
SPECIAL = {
    "native_app",
    "framework_specific",
    "cross_platform",
    "reference",
    "evaluation_workflow",
}
STATIC_CHECKS = {
    "dom_review",
    "css_review",
    "static_analysis",
    "contrast_test",
    "viewport_test",
    "responsive_test",
    "accessibility_tree",
}
INTERACTION_CHECKS = {
    "accessibility_test",
    "interaction_test",
    "interaction_review",
    "keyboard_and_dom",
    "dom_and_keyboard",
    "keyboard_test",
    "keyboard_and_visual",
    "copy_and_interaction",
    "data_and_interaction_review",
    "reduced_motion_test",
    "rtl_test",
    "device_test",
    "motion_review",
    "regression_test",
    "fixture_test",
}
HUMAN_CHECKS = {
    "visual_review",
    "content_review",
    "human_review",
    "copy_review",
    "brief_review",
    "visual_and_copy_review",
    "visual_and_code_review",
    "visual_and_dom",
    "dom_and_visual",
    "asset_review",
    "evidence_review",
    "story_review",
    "policy_and_claim_review",
    "engineering_review",
    "code_review",
}
SYSTEM_CHECKS = {
    "ai_workflow_test",
    "deployment_test",
    "performance_test",
    "performance_trace",
    "device_performance",
}


def classify(record):
    scopes = set(record["scopes"])
    methods = set(record["evaluation_methods"])
    known_scopes = STATIC | INTERACTIVE | PRODUCTION | SPECIAL
    if not scopes or scopes - known_scopes:
        raise ValueError(f"{record['id']}: unknown scopes {scopes - known_scopes}")
    if not methods or methods - (
        STATIC_CHECKS | INTERACTION_CHECKS | HUMAN_CHECKS | SYSTEM_CHECKS
    ):
        raise ValueError(f"{record['id']}: unknown evaluation methods {methods}")

    routes = set()
    # Mixed scopes remain separate until a reviewer can isolate the web-specific rule.
    if scopes <= STATIC:
        track = "static_html"
        routes.update({"sft_html_candidate", "skill_injection_candidate"})
        if record["severity"] == "contextual":
            routes.add("dpo_visual_candidate")
    elif scopes <= STATIC | INTERACTIVE:
        track = "interactive_web"
        routes.update({"sft_interactive_future", "skill_injection_candidate"})
        if record["severity"] == "contextual":
            routes.add("dpo_interactive_future")
    elif scopes & PRODUCTION:
        track = "production_or_ai_product"
        routes.add("production_guidance_review")
    else:
        track = "specialized_or_workflow"
        routes.add("specialized_guidance_review")

    if methods & STATIC_CHECKS and track == "static_html":
        routes.add("pikajudge_static_check_candidate")
    if methods & HUMAN_CHECKS and track in {"static_html", "interactive_web"}:
        routes.add("pikajudge_human_review_candidate")
    if methods & INTERACTION_CHECKS and track in {"static_html", "interactive_web"}:
        routes.add("pikajudge_interaction_future")
    if methods & SYSTEM_CHECKS:
        routes.add("system_evaluation_review")
    if methods & STATIC_CHECKS and track != "static_html":
        routes.add("scope_specific_check_review")

    needs_license = (
        record.get("license_review_required", True) is not False
        or any(
            src.get("type") != "project_checklist" for src in record.get("sources", [])
        )
        or not record.get("sources")
    )
    gates = ["human_design_review", "applicability_review"]
    if needs_license:
        gates.append("source_license_review")
    return {
        **record,
        "routing_track": track,
        "candidate_routes": sorted(routes),
        "review_gates": gates,
        "training_approved": False,
        "redistribution_approved": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = (
        Path(__file__).resolve().parent.parent / "pika-knowledge-sources" / "_extracted"
    )
    parser.add_argument("--directory", type=Path, default=default)
    args = parser.parse_args()
    root = args.directory
    with (root / "consolidated-knowledge.jsonl").open(encoding="utf-8-sig") as f:
        records = [json.loads(line) for line in f if line.strip()]
    if not records:
        raise ValueError("No knowledge records")
    ids = [r["id"] for r in records]
    originals = [i for r in records for i in r["original_ids"]]
    if len(ids) != len(set(ids)) or len(originals) != len(set(originals)):
        raise ValueError("Duplicate record IDs or original source IDs")
    routed = [classify(r) for r in records]
    summary = {
        "total_records": len(routed),
        "original_ids_preserved": len(originals),
        "tracks": dict(sorted(Counter(r["routing_track"] for r in routed).items())),
        "candidate_routes": dict(
            sorted(Counter(x for r in routed for x in r["candidate_routes"]).items())
        ),
        "source_license_review_pending": sum(
            "source_license_review" in r["review_gates"] for r in routed
        ),
        "training_approved": 0,
        "redistribution_approved": 0,
        "note": "Routes are draft, overlapping candidates, not training examples or implemented evaluator checks.",
    }
    with (root / "routed-knowledge.jsonl").open(
        "w", encoding="utf-8", newline="\n"
    ) as f:
        for record in routed:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    with (root / "routing-summary.json").open("w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps(summary, indent=2))
    print(f"Saved to: {root}")


if __name__ == "__main__":
    main()
