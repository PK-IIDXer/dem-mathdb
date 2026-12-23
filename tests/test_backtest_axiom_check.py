"""公理依存クロスチェックのうち、Lean を起動せずに固定できる部分のテスト。

設計: `docs/design/ops/external-verification-backtest.md` §9

Lean を実際に走らせる部分は `tests/test_backtest_mutations.py` と同じく
`DEM_BACKTEST_LEAN=1` のときだけ走る。ここで固定するのは出力の読み取りと、
DB 側の再帰クエリが `ProofService` を使わずに同じ答えを出すことである。
"""

from __future__ import annotations

import os
import re
import shutil
from contextlib import contextmanager
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from dem.services.proof import ProofService
from scripts.backtest import check_axioms
from scripts.backtest.check_axioms import parse_lean_output, used_axioms_from_database
from scripts.backtest.dem_db import BacktestError, DemDatabase

SEED_PHASE = "public_core"


def _database_url(session: Session) -> str:
    return session.get_bind().engine.url.render_as_string(hide_password=False)


def test_wrapped_print_axioms_output_is_parsed() -> None:
    """`#print axioms` は依存が多いと 1 定理の出力を折り返す。

    折り返しを畳まずに読むと、大きい定理が黙って比較対象から落ちる。
    """
    text = "\n".join(
        [
            "'dem_p1' depends on axioms: [dem_ax1, dem_ax2]",
            "'dem_p40' depends on axioms: [dem_ax1,",
            " dem_ax10,",
            " dem_ax2,",
            " U,",
            " dem_s3]",
            "'dem_p7' does not depend on any axioms",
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
    text = "'dem_p1' depends on axioms: [Classical.choice, dem_ax1]"
    assert parse_lean_output(text) == {1: {1}}
    assert "Classical.choice" in text


def test_database_closure_matches_the_service(seeded_session: Session) -> None:
    """DB 側の再帰クエリが `ProofService.list_used_axioms()` と一致する。

    バックテスト本体はサービス層を使わないが、**独立に書いた再帰クエリが同じ答えを
    出すこと自体**は確かめておく価値がある。ここが食い違えば、突き合わせの
    「DB 側」がそもそも DEM の主張を表していない。
    """
    database = _database_url(seeded_session)
    with DemDatabase(database) as db:
        computed = used_axioms_from_database(db)
        proofs = db.verified_proofs()

    service = ProofService(seeded_session)
    assert computed == {}
    assert proofs == []
    for proof in proofs:
        expected = {axiom.id for axiom in service.list_used_axioms(proof.proof_id)}
        assert computed[proof.proof_id] == expected, f"proof {proof.proof_id}"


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
    database = os.environ.get("DEM_BACKTEST_DB") or os.environ.get("DEM_DATABASE_URL")
    if not database:
        pytest.skip("set DEM_BACKTEST_DB or DEM_DATABASE_URL for the Lean-backed check")
    with DemDatabase(database) as db:
        expected_checked = len(db.verified_proofs())
    result = check(database, project)
    assert result.mismatches == []
    assert result.forbidden == []
    assert result.missing_from_lean == []
    assert result.checked == expected_checked


@contextmanager
def _dependency_database(seed_snapshot_factory, cited: set[int], justification: set[int]):
    # Theorem 1 uses theorem 4 by citation. Definitions D and E have
    # existence-uniqueness proofs for theorems 2 and 3, respectively.
    with seed_snapshot_factory.empty_database_url() as url:
        engine = create_engine(url)
        try:
            with engine.begin() as connection:
                for ddl in (
                    "create table theorem(id integer, name text, conclusion_formula_id integer, status text)",
                    "create table theorem_premise(theorem_id integer, ord integer, formula_id integer)",
                    "create table proof(id integer, theorem_id integer, name text, status text)",
                    "create table proof_step(proof_id integer, applied_proof_id integer, axiom_id integer)",
                    "create table definition(id integer, name text, kind text, existence_uniqueness_proof_id integer)",
                    "create table axiom(id integer, name text, formula_id integer, origin_kind text, definition_id integer)",
                    "create table axiom_system(id integer, name text)",
                    "create table axiom_system_member(axiom_system_id integer, axiom_id integer)",
                    "insert into axiom_system values (1, 'test system')",
                    "insert into axiom_system_member values (1, 1)",
                    "insert into definition values (1, 'D', 'function_desc', 102), (2, 'E', 'function_desc', 103)",
                    "insert into axiom values (1, 'X', 1, 'given', null), (2, 'Y', 1, 'given', null), (3, 'Z', 1, 'given', null), (10, 'D axiom', 1, 'definition_derived', 1), (11, 'E axiom', 1, 'definition_derived', 2)",
                    "insert into proof_step values (101, 104, null)",
                ):
                    connection.exec_driver_sql(ddl)
                for theorem_id, axioms in enumerate((set(), justification, {2}, cited), start=1):
                    proof_id = 100 + theorem_id
                    connection.execute(
                        text("insert into theorem values (:id, :name, 1, 'proven')"),
                        {"id": theorem_id, "name": f"theorem {theorem_id}"},
                    )
                    connection.execute(
                        text("insert into proof (id, theorem_id, status) values (:id, :tid, 'verified')"),
                        {"id": proof_id, "tid": theorem_id},
                    )
                    for axiom_id in sorted(axioms):
                        connection.execute(
                            text("insert into proof_step values (:pid, null, :aid)"),
                            {"pid": proof_id, "aid": axiom_id},
                        )
        finally:
            engine.dispose()
        yield url


def _old_mismatches(database: str, output: str) -> set[int]:
    """Baseline direct dependency comparison, before justification expansion."""
    lean_dependencies = parse_lean_output(output)
    with DemDatabase(database) as db:
        expected = used_axioms_from_database(db)
    mismatches = set()
    for proof_id, axioms in sorted(expected.items()):
        reported = lean_dependencies.get(proof_id)
        if reported is None:
            continue
        if reported != axioms:
            mismatches.add(proof_id)
    return mismatches


def _report(proof_id: int, axioms: set[int]) -> str:
    if not axioms:
        return f"'dem_p{proof_id}' does not depend on any axioms"
    names = ", ".join(f"dem_ax{i}" for i in sorted(axioms))
    return f"'dem_p{proof_id}' depends on axioms: [{names}]"


def _extended(axioms: set[int], reports: dict[int, set[int]]) -> set[int]:
    """Expand D (theorem 2) and E (theorem 3) with what Lean reported for them."""
    justification = {10: 2, 11: 3}
    result = set(axioms)
    while True:
        extra = {
            axiom
            for defining, theorem_id in justification.items()
            if defining in result
            for axiom in reports.get(theorem_id, set())
        } - result
        if not extra:
            return result
        result |= extra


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
            ("missing Lean proof 102 (definition 'D')",), id="f-untranslated",
        ),
        pytest.param(
            {2, 10}, {2}, {1: {2, 10}}, set(), {1},
            ("missing Lean proof 102 (definition 'D')",), id="f-untranslated-overlap",
        ),
        pytest.param(
            {10}, {2}, {1: {10}, 2: {3}}, {1, 2}, {1, 2},
            ("proof 101: extended != full: lean only ['Z'], db only ['Y']",),
            id="g-mismatched-justification",
        ),
        pytest.param(
            {2, 10}, {2}, {1: {2, 10}, 2: set()}, {2}, {1, 2},
            ("proof 101: existence-uniqueness proof mismatch: [102]",),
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
            ("proof 101: extended != full",), id="h-nested-wrong-extension",
        ),
        pytest.param(
            {1}, {2}, {1: {1, 10}, 2: {2}}, {1}, {1},
            ("lean only ['D axiom']",), id="i-unused-definition",
        ),
    ],
)
def test_dependency_comparison_matrix(seed_snapshot_factory, cited, justification, reports, old, new, diagnostics):
    from scripts.backtest.check_axioms import check_output
    with _dependency_database(seed_snapshot_factory, cited, justification) as database:
        output = "\n".join(
            _report(100 + theorem_id, axioms) for theorem_id, axioms in reports.items()
        )

        result = check_output(database, output)
        assert result.checked == len(reports)
        assert result.checked_theorems == len(reports)
        assert _old_mismatches(database, output) == {100 + i for i in old}
        assert {int(message.split(":")[0].split()[1]) for message in result.mismatches} == {
            100 + i for i in new
        }
        for diagnostic in diagnostics:
            assert any(diagnostic in message for message in result.mismatches)
        if any(diagnostic.startswith("reported != own:") for diagnostic in diagnostics):
            assert all("extended != full" not in message for message in result.mismatches)
        # A system contains a theorem when its extended Lean closure, without
        # the defining axioms D (10) and E (11), stays inside the members {1}.
        valid = sum(_extended(axioms, reports) - {10, 11} <= {1} for axioms in reports.values())
        assert result.systems == [("[1] test system", valid)]
        assert result.primary_systems == [("[1] test system", valid)]


def test_per_system_counts_distinguish_primary_and_exists_proof(seed_snapshot_factory) -> None:
    """同じ theorem に強い主証明 (proof 101) と弱い別証明 (proof 105) があるとき、
    primary_systems は 0、systems (∃P) は 1 を返す。"""
    with _dependency_database(seed_snapshot_factory, {2}, {2}) as database:
        engine = create_engine(database)
        try:
            with engine.begin() as connection:
                # proof 101 は proof 104 の引用で Y に依存し、proof 105 は X だけを使う。
                connection.exec_driver_sql(
                    "insert into proof values (105, 1, 'alt proof', 'verified')"
                )
                connection.exec_driver_sql("insert into proof_step values (105, null, 1)")
        finally:
            engine.dispose()
        output = "\n".join([_report(101, {2}), _report(105, {1})])
        result = check_axioms.check_output(database, output)
        assert result.mismatches == []
        assert result.checked == 2
        assert result.checked_theorems == 1
        assert result.primary_systems == [("[1] test system", 0)]
        assert result.systems == [("[1] test system", 1)]


def test_stale_per_theorem_names_fail_the_check(
    seed_snapshot_factory, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`dem_t<id>` の古い出力は何も照合できないので、成功にしてはならない。"""
    stale = "'dem_t1' depends on axioms: [dem_ax1]"
    assert parse_lean_output(stale) == {}
    monkeypatch.setattr(check_axioms, "run_lean", lambda project: stale)
    with _dependency_database(seed_snapshot_factory, {1}, {2}) as database:
        arguments = ["--database-url", database, "--project", str(tmp_path)]
        assert check_axioms.main(arguments) == 1
        assert check_axioms.main([*arguments, "--allow-partial"]) == 0


def test_export_selection_requires_nested_justifications(seed_snapshot_factory) -> None:
    from scripts.backtest.export_lean import _check_definition_selection
    with _dependency_database(seed_snapshot_factory, {10}, {11}) as database:
        with DemDatabase(database) as db:
            proofs = {proof.theorem_id: proof for proof in db.verified_proofs()}
            selected = [proofs[1], proofs[4]]
            with pytest.raises(BacktestError, match=r"theorem 1 .* proof 102 .*definition 'D'"):
                _check_definition_selection(db, selected)
            selected.append(proofs[2])
            with pytest.raises(BacktestError, match=r"theorem 1 .* proof 103 .*definition 'E'"):
                _check_definition_selection(db, selected)
            selected.append(proofs[3])
            _check_definition_selection(db, selected)


def _execute(database: str, statement: str) -> None:
    engine = create_engine(database)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(statement)
    finally:
        engine.dispose()


def _verified_proof_readers(database: str, db: DemDatabase):
    return (db.verified_proofs, db.theorems, lambda: check_axioms.check_output(database, ""))


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        pytest.param(
            "update theorem set status = 'conjecture' where id = 4",
            "verified proof 104 belongs to theorem 4 with status 'conjecture', not 'proven'",
            id="conjecture",
        ),
        pytest.param(
            "update theorem set status = null where id = 4",
            "verified proof 104 belongs to theorem 4 with status None, not 'proven'",
            id="null-status",
        ),
        pytest.param(
            "delete from theorem where id = 4",
            "verified proof 104 names missing theorem 4",
            id="missing-theorem",
        ),
    ],
)
def test_verified_proof_of_an_unproven_theorem_is_rejected(
    seed_snapshot_factory, damage, message
) -> None:
    with _dependency_database(seed_snapshot_factory, {1}, {2}) as database:
        _execute(database, damage)
        with DemDatabase(database) as db:
            for read in _verified_proof_readers(database, db):
                with pytest.raises(BacktestError, match=re.escape(message)):
                    read()


def test_draft_proof_of_a_conjecture_is_accepted(seed_snapshot_factory) -> None:
    with _dependency_database(seed_snapshot_factory, {1}, {2}) as database:
        _execute(database, "insert into theorem values (5, 'open', 1, 'conjecture')")
        _execute(database, "insert into proof values (105, 5, null, 'draft')")
        with DemDatabase(database) as db:
            for read in _verified_proof_readers(database, db):
                read()
