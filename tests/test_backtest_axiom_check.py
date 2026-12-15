"""公理依存クロスチェックのうち、Lean を起動せずに固定できる部分のテスト。

設計: `docs/design/ops/external-verification-backtest.md` §9

Lean を実際に走らせる部分は `tests/test_backtest_mutations.py` と同じく
`DEM_BACKTEST_LEAN=1` のときだけ走る。ここで固定するのは出力の読み取りと、
DB 側の再帰クエリが `ProofService` を使わずに同じ答えを出すことである。
"""

from __future__ import annotations

import os
import shutil

import pytest
from sqlalchemy.orm import Session

from dem.services.proof import ProofService
from scripts.backtest.check_axioms import parse_lean_output, used_axioms_from_database
from scripts.backtest.dem_db import DemDatabase

SEED_PHASE = "public_core"
SEED_DATABASE = "sqlite"


def _database_path(session: Session) -> str:
    url = session.get_bind().url
    assert url.database is not None
    return url.database


def test_wrapped_print_axioms_output_is_parsed() -> None:
    """`#print axioms` は依存が多いと 1 定理の出力を折り返す。

    折り返しを畳まずに読むと、大きい定理が黙って比較対象から落ちる。
    """
    text = "\n".join(
        [
            "'dem_t1' depends on axioms: [dem_ax1, dem_ax2]",
            "'dem_t40' depends on axioms: [dem_ax1,",
            " dem_ax10,",
            " dem_ax2,",
            " U,",
            " dem_s3]",
            "'dem_t7' does not depend on any axioms",
            "'someOther' depends on axioms: [dem_ax99]",
        ]
    )
    assert parse_lean_output(text) == {
        1: {1, 2},
        40: {1, 10, 2},
        7: set(),
    }


def test_forbidden_axioms_are_visible_in_the_output() -> None:
    """Lean 自身の論理に依存したら報告に現れる、という前提そのものを固定する。"""
    text = "'dem_t1' depends on axioms: [Classical.choice, dem_ax1]"
    assert parse_lean_output(text) == {1: {1}}
    assert "Classical.choice" in text


def test_database_closure_matches_the_service(seeded_session: Session) -> None:
    """DB 側の再帰クエリが `ProofService.list_used_axioms()` と一致する。

    バックテスト本体はサービス層を使わないが、**独立に書いた再帰クエリが同じ答えを
    出すこと自体**は確かめておく価値がある。ここが食い違えば、突き合わせの
    「DB 側」がそもそも DEM の主張を表していない。
    """
    database = _database_path(seeded_session)
    with DemDatabase(database) as db:
        computed = used_axioms_from_database(db)
        theorems = {theorem.id: theorem.proof_id for theorem in db.theorems()}

    service = ProofService(seeded_session)
    assert computed == {}
    assert theorems == {}
    for theorem_id, proof_id in theorems.items():
        expected = {axiom.id for axiom in service.list_used_axioms(proof_id)}
        assert computed[theorem_id] == expected, f"theorem {theorem_id}"


@pytest.mark.skipif(shutil.which("lake") is None, reason="Lean toolchain (lake) not on PATH")
@pytest.mark.skipif(
    not os.environ.get("DEM_BACKTEST_LEAN"),
    reason="set DEM_BACKTEST_LEAN=1 to run the Lean-backed check",
)
def test_axiom_cross_check_passes_for_the_generated_project() -> None:
    """生成済みの `backtest/lean` に対して突き合わせが通ることを確認する。

    先に `export_lean` と `lake build` を済ませておく必要がある。
    """
    from pathlib import Path

    from scripts.backtest.check_axioms import check

    project = Path("backtest/lean")
    if not (project / "AxiomCheck.lean").exists():
        pytest.skip("backtest/lean が生成されていない")
    database = Path(os.environ.get("DEM_BACKTEST_DB") or "dem_dev.db")
    if not database.exists():
        pytest.skip(f"backtest database not found: {database}")
    with DemDatabase(database) as db:
        expected_checked = len(db.theorems())
    result = check(str(database), project)
    assert result.mismatches == []
    assert result.forbidden == []
    assert result.checked == expected_checked


import sqlite3
from contextlib import closing
from pathlib import Path
from scripts.backtest.dem_db import BacktestError


def _make_dependency_database(path: Path, cited: set[int], justification: set[int]) -> str:
    # Theorem 1 uses theorem 4 by citation. Definitions D and E have
    # existence-uniqueness proofs for theorems 2 and 3, respectively.
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript(
            """
            create table theorem(id, name, conclusion_formula_id, status);
            create table theorem_premise(theorem_id, ord, formula_id);
            create table proof(id, theorem_id, status);
            create table proof_step(proof_id, applied_proof_id, axiom_id);
            create table definition(id, name, existence_uniqueness_proof_id);
            create table axiom(id, name, formula_id, origin_kind, definition_id);
            create table axiom_system(id, name);
            create table axiom_system_member(axiom_system_id, axiom_id);
            insert into axiom_system values (1, 'test system');
            insert into axiom_system_member values (1, 1);
            insert into definition values (1, 'D', 102), (2, 'E', 103);
            insert into axiom values
                (1, 'X', 1, 'given', null), (2, 'Y', 1, 'given', null),
                (3, 'Z', 1, 'given', null),
                (10, 'D axiom', 1, 'definition_derived', 1),
                (11, 'E axiom', 1, 'definition_derived', 2);
            insert into proof_step values (101, 104, null);
            """
        )
        for theorem_id, axioms in enumerate((set(), justification, {2}, cited), start=1):
            proof_id = 100 + theorem_id
            connection.execute(
                "insert into theorem values (?, ?, 1, 'proven')",
                (theorem_id, f"theorem {theorem_id}"),
            )
            connection.execute(
                "insert into proof values (?, ?, 'verified')", (proof_id, theorem_id)
            )
            connection.executemany(
                "insert into proof_step values (?, null, ?)",
                [(proof_id, axiom_id) for axiom_id in sorted(axioms)],
            )
        connection.commit()
    return str(path)


def _old_mismatches(database: str, output: str) -> set[int]:
    """Baseline direct dependency comparison, before justification expansion."""
    lean_dependencies = parse_lean_output(output)
    with DemDatabase(database) as db:
        expected = used_axioms_from_database(db)
    mismatches = set()
    for theorem_id, axioms in sorted(expected.items()):
        reported = lean_dependencies.get(theorem_id)
        if reported is None:
            continue
        if reported != axioms:
            mismatches.add(theorem_id)
    return mismatches


@pytest.mark.parametrize(
    ("cited", "justification", "reports", "old", "new", "diagnostics"),
    [
        pytest.param({1}, {2}, {1: {1}}, set(), set(), (), id="a-match"),
        pytest.param({1}, {2}, {1: set()}, {1}, {1}, ("db only ['X']",), id="b-missing"),
        pytest.param({1}, {2}, {1: {1, 3}}, {1}, {1}, ("lean only ['Z']",), id="c-extra"),
        pytest.param({10}, {2}, {1: {10}, 2: {2}}, {1}, set(), (), id="d-definition"),
        pytest.param(
            {2, 10}, {2}, {1: {10}, 2: {2}}, {1}, {1},
            ("reported != own: db only ['Y']",), id="e-masked-own",
        ),
        pytest.param(
            {10}, {2}, {1: {10}}, {1}, {1},
            ("missing Lean theorem 2 (definition 'D')",), id="f-untranslated",
        ),
        pytest.param(
            {2, 10}, {2}, {1: {2, 10}}, set(), {1},
            ("missing Lean theorem 2 (definition 'D')",), id="f-untranslated-overlap",
        ),
        pytest.param(
            {10}, {2}, {1: {10}, 2: {3}}, {1, 2}, {1, 2},
            ("theorem 1: extended != full: lean only ['Z'], db only ['Y']",),
            id="g-mismatched-justification",
        ),
        pytest.param(
            {2, 10}, {2}, {1: {2, 10}, 2: set()}, {2}, {1, 2},
            ("theorem 1: existence-uniqueness theorem mismatch: [2]",),
            id="g-mismatched-justification-overlap",
        ),
        pytest.param(
            {10}, {11}, {1: {10}, 2: {11}, 3: {2}}, {1, 2}, set(), (), id="h-nested",
        ),
        pytest.param(
            {2, 10}, {11}, {1: {10}, 2: {11}, 3: {2}}, {1, 2}, {1},
            ("reported != own: db only ['Y']",), id="h-nested-masked-own",
        ),
        pytest.param(
            {10}, {11}, {1: {10}, 2: {11}, 3: {3}}, {1, 2, 3}, {1, 2, 3},
            ("theorem 1: extended != full",), id="h-nested-wrong-extension",
        ),
        pytest.param(
            {1}, {2}, {1: {1, 10}, 2: {2}}, {1}, {1},
            ("lean only ['D axiom']",), id="i-unused-definition",
        ),
    ],
)
def test_dependency_comparison_matrix(tmp_path, cited, justification, reports, old, new, diagnostics):
    from scripts.backtest.check_axioms import check_output
    database = _make_dependency_database(tmp_path / "dependencies.db", cited, justification)
    lines = []
    for theorem_id, axioms in reports.items():
        if axioms:
            names = ", ".join(f"dem_ax{i}" for i in sorted(axioms))
            lines.append(f"'dem_t{theorem_id}' depends on axioms: [{names}]")
        else:
            lines.append(f"'dem_t{theorem_id}' does not depend on any axioms")
    output = "\n".join(lines)

    result = check_output(database, output)
    assert result.checked == len(reports)
    assert _old_mismatches(database, output) == old
    assert {int(message.split(":")[0].split()[1]) for message in result.mismatches} == new
    for diagnostic in diagnostics:
        assert any(diagnostic in message for message in result.mismatches)
    if any(diagnostic.startswith("reported != own:") for diagnostic in diagnostics):
        assert all("extended != full" not in message for message in result.mismatches)
    assert result.systems == [("[1] test system", sum(axioms <= {1, 10, 11} for axioms in reports.values()))]


def test_export_selection_requires_nested_justifications(tmp_path: Path) -> None:
    from scripts.backtest.export_lean import _check_definition_selection
    database = _make_dependency_database(tmp_path / "dependencies.db", {10}, {11})
    with DemDatabase(database) as db:
        theorems = {theorem.id: theorem for theorem in db.theorems()}
        selected = [theorems[1], theorems[4]]
        with pytest.raises(BacktestError, match=r"theorem 1 .* theorem 2 .*definition 'D'"):
            _check_definition_selection(db, selected)
        selected.append(theorems[2])
        with pytest.raises(BacktestError, match=r"theorem 1 .* theorem 3 .*definition 'E'"):
            _check_definition_selection(db, selected)
        selected.append(theorems[3])
        _check_definition_selection(db, selected)
