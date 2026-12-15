"""Summarize every accepted and reasoned-rejected B-2 translation."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from scripts.leanimport.gate_analysis import analyze
from scripts.leanimport.mapping import load


def summarize(document: dict, *, mapping=None) -> dict:
    accepted = []
    rejected = []
    reasons: Counter[str] = Counter()
    missing: Counter[str] = Counter()
    excluded_fields: Counter[str] = Counter()
    explicit_instance_binders = 0
    for row in document["rows"]:
        source, result = row["source"], row["translation"]
        identity = {
            "sample_id": source["sample_id"],
            "declaration": source.get("name"),
        }
        if result["accepted"]:
            accepted.append(identity)
            continue
        reason = str(result["rejection_reason"])
        reasons[reason] += 1
        if reason == "明示 binder の instance 引数":
            explicit_instance_binders += 1
        if reason.startswith("除外 field ") and reason.endswith(" を文が使用"):
            excluded_fields[reason.removeprefix("除外 field ").removesuffix(" を文が使用")] += 1
        missing.update(result["missing_constants"])
        rejected.append(
            {
                **identity,
                "reason": reason,
                "missing_constants": result["missing_constants"],
            }
        )
    report = {
        "total": len(document["rows"]),
        "accepted_count": len(accepted),
        "rejected_count": len(rejected),
        "accepted": accepted,
        "rejected": rejected,
        "rejection_reasons": [
            {"reason": reason, "count": count}
            for reason, count in reasons.most_common()
        ],
        "missing_constants": [
            {"constant": constant, "count": count}
            for constant, count in missing.most_common()
        ],
        "explicit_instance_binder_rejections": explicit_instance_binders,
        "excluded_field_rejections": [
            {"field": field, "count": count}
            for field, count in excluded_fields.most_common()
        ],
    }
    report["all_gates"] = analyze(document, mapping)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--translations", required=True, type=Path)
    parser.add_argument("--mapping", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    mapping = load(args.mapping)
    report = summarize(
        json.loads(args.translations.read_text(encoding="utf-8")),
        mapping=mapping,
    )
    args.out.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{report['accepted_count']} accepted; {report['rejected_count']} rejected")
    for row in report["missing_constants"][:20]:
        print(f"{row['count']:3} {row['constant']}")
    print("single-range unlocks")
    for row in report["all_gates"]["single_range_unlocks"]:
        print(f"{row['count']:3} {row['range']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
