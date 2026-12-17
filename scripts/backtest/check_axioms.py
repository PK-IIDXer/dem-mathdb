r"""Lean の `#print axioms` と DB 側の再帰クエリを突き合わせる。

設計: `docs/design/ops/external-verification-backtest.md` §9

    .\.venv\Scripts\python.exe -m scripts.backtest.check_axioms --db dem_dev.db --project backtest\lean

型検査が通っただけでは「DEM が主張する公理系の中で証明されているか」は分からない。
そこで各定理について、Lean が報告する依存公理と、DB を辿って求めた使用公理を比べる。

DB 側は **`ProofService.list_used_axioms()` を使わず**、`proof_step` と
`applied_proof_id` の再帰クエリで独立に求める。
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from scripts.backtest.dem_db import BacktestError, DefinitionJustification, DemDatabase

# Lean 自身の論理に依存した何かが混入していないか。DEM の公理だけで導かれているなら
# これらは 1 件も現れない。
FORBIDDEN = ("Classical.choice", "propext", "Quot.sound", "sorryAx")

DEPENDS = re.compile(r"^'(?P<name>[^']+)' depends on axioms: \[(?P<axioms>[^\]]*)\]")
DEPENDS_NONE = re.compile(r"^'(?P<name>[^']+)' does not depend on any axioms")
THEOREM_NAME = re.compile(r"^dem_t(?P<id>\d+)$")
AXIOM_NAME = re.compile(r"^dem_ax(?P<id>\d+)$")


@dataclass
class Result:
    checked: int = 0
    mismatches: list[str] = field(default_factory=list)
    forbidden: list[str] = field(default_factory=list)
    missing_from_lean: list[int] = field(default_factory=list)
    systems: list[tuple[str, int]] = field(default_factory=list)
    """(公理系名, その体系で valid な定理数)。Lean が報告した依存だけから再計算する。"""


def run_lean(project: Path) -> str:
    lake = shutil.which("lake")
    if lake is None:
        raise BacktestError("lake is not on PATH")
    script = project / "AxiomCheck.lean"
    if not script.exists():
        raise BacktestError(f"{script} not found; run export_lean first")
    completed = subprocess.run(
        [lake, "env", "lean", script.name],
        cwd=project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode != 0:
        raise BacktestError(
            "lean failed while printing axioms:\n" + completed.stdout + completed.stderr
        )
    return completed.stdout


def parse_lean_output(text: str) -> dict[int, set[int]]:
    """`#print axioms` の出力から、定理 id → DEM 公理 id の対応を取り出す。

    出力には語彙の `axiom` (`U` / `dem_s<id>`) も並ぶので `dem_ax<数字>` だけを拾う。
    """
    dependencies: dict[int, set[int]] = {}
    for record in _records(text):
        match = DEPENDS.match(record)
        names: list[str] = []
        if match is not None:
            names = [item.strip() for item in match.group("axioms").split(",")]
        else:
            match = DEPENDS_NONE.match(record)
            if match is None:
                continue
        theorem = THEOREM_NAME.match(match.group("name"))
        if theorem is None:
            continue
        axioms: set[int] = set()
        for name in names:
            axiom = AXIOM_NAME.match(name)
            if axiom is not None:
                axioms.add(int(axiom.group("id")))
        dependencies[int(theorem.group("id"))] = axioms
    return dependencies


def _records(text: str) -> list[str]:
    """1 定理ぶんの報告を 1 行に畳む。

    `#print axioms` は依存が多いと 1 定理の出力を複数行に折り返す。折り返し行は
    `'` で始まらないので、それを目印につなぐ。
    """
    records: list[str] = []
    current = ""
    for line in text.splitlines():
        if line.startswith("'"):
            if current:
                records.append(current)
            current = line.rstrip()
        elif current:
            current += " " + line.strip()
    if current:
        records.append(current)
    return records


def used_axioms_from_database(db: DemDatabase) -> dict[int, set[int]]:
    """存在一意性 proof も含め、DB だけで使用公理を求める。"""
    return {
        theorem_id: full
        for theorem_id, (_, full) in _database_closures(db, db.definition_justifications()).items()
    }


def _database_closures(
    db: DemDatabase, justifications: dict[int, DefinitionJustification]
) -> dict[int, tuple[set[int], set[int]]]:
    return {
        theorem.id: db.axiom_closures(theorem.proof_id, justifications)
        for theorem in db.theorems()
    }


def _extend_reported(
    reported: set[int],
    lean_dependencies: dict[int, set[int]],
    justifications: dict[int, DefinitionJustification],
) -> tuple[set[int], set[int], list[str]]:
    """Lean の報告だけで定義公理の依存を不動点まで展開する。"""
    extended = set(reported)
    pending = sorted(reported)
    required: set[int] = set()
    missing = []
    while pending:
        axiom_id = pending.pop()
        justification = justifications.get(axiom_id)
        if justification is None:
            continue
        theorem_id = justification.theorem_id
        if theorem_id is None:
            missing.append(
                f"missing Lean theorem for existence-uniqueness proof {justification.proof_id}"
                f" (definition {justification.name!r})"
            )
            continue
        dependencies = lean_dependencies.get(theorem_id)
        if dependencies is None:
            missing.append(
                f"missing Lean theorem {theorem_id} (definition {justification.name!r})"
            )
            continue
        required.add(theorem_id)
        pending.extend(sorted(dependencies - extended))
        extended.update(dependencies)
    return extended, required, missing


def _difference(
    equality: str, lean: set[int], database: set[int], names: dict[int, str]
) -> str:
    parts = []
    if lean - database:
        parts.append(f"lean only {[names.get(i, i) for i in sorted(lean - database)]}")
    if database - lean:
        parts.append(f"db only {[names.get(i, i) for i in sorted(database - lean)]}")
    return f"{equality}: " + ", ".join(parts)


def check(database: str, project: Path) -> Result:
    return check_output(database, run_lean(project))


def check_output(database: str, output: str) -> Result:
    """保存済みの Lean 出力にも、CI と同じ照合を適用する。"""
    result = Result()
    for line in output.splitlines():
        for name in FORBIDDEN:
            if name in line:
                result.forbidden.append(line.strip())
    lean_dependencies = parse_lean_output(output)

    with DemDatabase(database) as db:
        justifications = db.definition_justifications()
        expected = _database_closures(db, justifications)
        names = {axiom.id: axiom.name for axiom in db.axioms()}
        systems = db.axiom_systems()
        definition_derived = db.definition_derived_axiom_ids()

    # Lean が報告した依存だけから axiom_system メンバーシップを組み直す。
    # `is_valid_in_system()` の主張を DEM のコードに触れずに再計算していることになる。
    for system_id, system_name, members in systems:
        valid = sum(
            1
            for theorem_id, reported in lean_dependencies.items()
            if theorem_id in expected and (reported - definition_derived) <= members
        )
        result.systems.append((f"[{system_id}] {system_name}", valid))

    translated = {tid: axioms for tid, axioms in lean_dependencies.items() if tid in expected}
    comparisons: dict[int, tuple[list[str], set[int]]] = {}
    for theorem_id, reported in sorted(translated.items()):
        own, full = expected[theorem_id]
        extended, required, parts = _extend_reported(reported, translated, justifications)
        if reported != own:
            parts.append(_difference("reported != own", reported, own, names))
        if extended != full:
            parts.append(_difference("extended != full", extended, full, names))
        comparisons[theorem_id] = parts, required

    # 集合の和で根拠定理の差分が隠れる場合も、利用側を一致にしない。
    failed = {tid for tid, (parts, _) in comparisons.items() if parts}
    for theorem_id, (parts, required) in comparisons.items():
        invalid = (required & failed) - {theorem_id}
        if invalid:
            parts.append(f"existence-uniqueness theorem mismatch: {sorted(invalid)}")
        if parts:
            result.mismatches.append(f"theorem {theorem_id}: " + "; ".join(parts))
    result.checked = len(comparisons)
    result.missing_from_lean = sorted(set(expected) - set(lean_dependencies))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", "--db", dest="database_url", default=os.environ.get("DEM_DATABASE_URL"))
    parser.add_argument("--project", default="backtest/lean")
    args = parser.parse_args(argv)
    if not args.database_url:
        raise BacktestError("set --database-url or DEM_DATABASE_URL")

    result = check(args.database_url, Path(args.project))
    print(f"checked        : {result.checked} theorems")
    print(f"not translated : {len(result.missing_from_lean)}")
    print(f"mismatches     : {len(result.mismatches)}")
    for message in result.mismatches[:20]:
        print(f"  {message}")
    print(f"forbidden      : {len(result.forbidden)}")
    for message in result.forbidden[:20]:
        print(f"  {message}")
    print("valid in axiom system (Lean が報告した依存から再計算):")
    for name, count in result.systems:
        print(f"  {count:5d} / {result.checked}  {name}")
    if result.mismatches or result.forbidden:
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BacktestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
