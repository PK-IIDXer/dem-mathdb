"""Negative controls of the two fixed MK formulas, in generated K0 sources."""
from pathlib import Path
import re


def build_mutations(source: Path, out: Path) -> list[dict]:
    original = source.read_text(encoding="utf-8")
    records = []
    for label, axiom, pattern, replacement in (
        ("mk_eligibility_removed", "MK類内包公理図式",
         r"\(\(∃ z1 : M, \(z0 ∈ z1\)\) ∧ \((v\d+) z0\)\)", r"(\1 z0)"),
        ("mk_extensionality_weakened", "MK類外延性公理",
         r"\(\(z2 ∈ z0\) ↔ \(z2 ∈ z1\)\)", "((z2 ∈ z0) → (z2 ∈ z1))"),
    ):
        match = re.search(rf"/-- K0 {axiom} -/.*?(?=\n/-- K0 |\nend )", original, re.DOTALL)
        if match is None:
            raise ValueError(f"MK mutation: missing generated axiom {axiom}")
        segment, count = re.subn(pattern, replacement, match.group(), count=1)
        if count != 1:
            raise ValueError(f"MK mutation: canonical shape changed for {axiom}")
        artifact = f"MutationMK{source.stem}{'Eligibility' if label == 'mk_eligibility_removed' else 'Extensionality'}.lean"
        (out / artifact).write_text(original.replace(match.group(), segment, 1), encoding="utf-8", newline="\n")
        records.append({"category": label, "artifact": artifact, "expected": "reject",
                        "expected_check": "generated MK K0 Lean proof", "expected_message": "Type mismatch"})
    return records
