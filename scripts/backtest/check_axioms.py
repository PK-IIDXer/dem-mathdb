r"""Lean の `#print axioms` と DB 側の再帰クエリを証明単位 (`dem_p<proof_id>`) で突き合わせる。

設計: `docs/design/ops/external-verification-backtest.md` §9

    .\.venv\Scripts\python.exe -m scripts.backtest.check_axioms --database-url $env:DEM_DATABASE_URL --project backtest\lean

型検査が通っただけでは「DEM が主張する公理系の中で証明されているか」は分からない。
そこで各検証済み証明 (`dem_p<proof_id>`) について、Lean が報告する依存公理と、
DB を辿って求めた使用公理を比べる。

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
PROOF_NAME = re.compile(r"^dem_p(?P<id>\d+)$")
AXIOM_NAME = re.compile(r"^dem_ax(?P<id>\d+)$")


@dataclass
class Result:
    checked: int = 0
    """照合した verified proof の件数。"""
    checked_theorems: int = 0
    """照合した proof がカバーする distinct theorem の件数。"""
    mismatches: list[str] = field(default_factory=list)
    forbidden: list[str] = field(default_factory=list)
    missing_from_lean: list[int] = field(default_factory=list)
    systems: list[tuple[str, int]] = field(default_factory=list)
    """(公理系名, その体系で ∃P が valid な定理数)。Lean の拡張済み依存から再計算する。"""
    primary_systems: list[tuple[str, int]] = field(default_factory=list)
    """(公理系名, 主証明 min(proof.id) が valid な定理数)。Lean の拡張済み依存から再計算する。"""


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
    """`#print axioms` の出力から、proof id → DEM 公理 id の対応を取り出す。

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
        proof = PROOF_NAME.match(match.group("name"))
        if proof is None:
            continue
        axioms: set[int] = set()
        for name in names:
            axiom = AXIOM_NAME.match(name)
            if axiom is not None:
                axioms.add(int(axiom.group("id")))
        dependencies[int(proof.group("id"))] = axioms
    return dependencies


def _records(text: str) -> list[str]:
    """1 証明ぶんの報告を 1 行に畳む。

    `#print axioms` は依存が多いと 1 証明の出力を複数行に折り返す。折り返し行は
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
    """存在一意性 proof も含め、DB だけで全 verified proof の使用公理を求める (key = proof_id)。"""
    return {
        proof_id: full
        for proof_id, (_, full) in _database_closures(db, db.definition_justifications()).items()
    }


def _database_closures(
    db: DemDatabase, justifications: dict[int, DefinitionJustification]
) -> dict[int, tuple[set[int], set[int]]]:
    return {
        proof.proof_id: db.axiom_closures(proof.proof_id, justifications)
        for proof in db.verified_proofs()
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
    missing: list[str] = []
    while pending:
        axiom_id = pending.pop()
        justification = justifications.get(axiom_id)
        if justification is None:
            continue
        proof_id = justification.proof_id
        dependencies = lean_dependencies.get(proof_id)
        if dependencies is None:
            missing.append(
                f"missing Lean proof {proof_id} (definition {justification.name!r})"
            )
            continue
        required.add(proof_id)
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
        verified = db.verified_proofs()
        justifications = db.definition_justifications()
        expected = {
            proof.proof_id: db.axiom_closures(proof.proof_id, justifications)
            for proof in verified
        }
        names = {axiom.id: axiom.name for axiom in db.axioms()}
        systems = db.axiom_systems()
        definition_derived = db.definition_derived_axiom_ids()

    proof_to_theorem = {proof.proof_id: proof.theorem_id for proof in verified}
    translated = {pid: axioms for pid, axioms in lean_dependencies.items() if pid in expected}
    comparisons: dict[int, tuple[list[str], set[int]]] = {}
    extended_by_proof: dict[int, set[int]] = {}
    for proof_id, reported in sorted(translated.items()):
        own, full = expected[proof_id]
        extended, required, parts = _extend_reported(reported, translated, justifications)
        extended_by_proof[proof_id] = extended
        if reported != own:
            parts.append(_difference("reported != own", reported, own, names))
        if extended != full:
            parts.append(_difference("extended != full", extended, full, names))
        comparisons[proof_id] = parts, required

    # 集合の和で根拠証明の差分が隠れる場合も、利用側を一致にしない。
    failed = {pid for pid, (parts, _) in comparisons.items() if parts}
    for proof_id, (parts, required) in comparisons.items():
        invalid = (required & failed) - {proof_id}
        if invalid:
            parts.append(f"existence-uniqueness proof mismatch: {sorted(invalid)}")
        if parts:
            result.mismatches.append(f"proof {proof_id}: " + "; ".join(parts))

    # Lean が報告し拡張した依存から axiom_system メンバーシップを組み直す。
    # 1) ∃P (bulk query 定義): 少なくとも 1 本の検証済み証明が体系内で妥当な定理数
    # 2) primary (min proof.id): 各定理の最小 proof.id が体系内で妥当な定理数
    proofs_by_theorem: dict[int, list[int]] = {}
    for proof_id in sorted(translated):
        proofs_by_theorem.setdefault(proof_to_theorem[proof_id], []).append(proof_id)

    for system_id, system_name, members in systems:
        bulk_valid = sum(
            1
            for pids in proofs_by_theorem.values()
            if any((extended_by_proof[pid] - definition_derived) <= members for pid in pids)
        )
        primary_valid = sum(
            1
            for pids in proofs_by_theorem.values()
            if (extended_by_proof[pids[0]] - definition_derived) <= members
        )
        label = f"[{system_id}] {system_name}"
        result.systems.append((label, bulk_valid))
        result.primary_systems.append((label, primary_valid))

    result.checked = len(comparisons)
    result.checked_theorems = len(proofs_by_theorem)
    result.missing_from_lean = sorted(set(expected) - set(lean_dependencies))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", "--db", dest="database_url", default=os.environ.get("DEM_DATABASE_URL"))
    parser.add_argument("--project", default="backtest/lean")
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="一部の証明が Lean 出力に含まれていなくても終了コード 0 を許す",
    )
    args = parser.parse_args(argv)
    if not args.database_url:
        raise BacktestError("set --database-url or DEM_DATABASE_URL")

    result = check(args.database_url, Path(args.project))
    print(f"checked        : {result.checked} proofs ({result.checked_theorems} theorems)")
    print(f"not translated : {len(result.missing_from_lean)}")
    print(f"mismatches     : {len(result.mismatches)}")
    for message in result.mismatches[:20]:
        print(f"  {message}")
    print(f"forbidden      : {len(result.forbidden)}")
    for message in result.forbidden[:20]:
        print(f"  {message}")
    print("valid in axiom system (Lean が報告した依存から再計算: primary / ∃P):")
    for (name, bulk_count), (_, primary_count) in zip(
        result.systems, result.primary_systems, strict=True
    ):
        print(
            f"  {primary_count:5d} / {bulk_count:5d} (of {result.checked_theorems})  {name}"
        )
    if result.mismatches or result.forbidden:
        return 1
    if not args.allow_partial and result.missing_from_lean:
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BacktestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
