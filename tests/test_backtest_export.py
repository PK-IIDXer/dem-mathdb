"""外部検証バックテストの Lean 生成器 (B0 の範囲) のテスト。

設計: `docs/design/ops/external-verification-backtest.md`

翻訳器は `dem` を import してはならない (設計 §1)。**このテストは import してよい** ——
検査されるのは翻訳器であって、テストではない。
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models.language import Symbol
from dem.db.seeds._variable_pool import variable_name
from scripts.backtest import export_lean
from scripts.backtest.dem_db import BacktestError, DemDatabase

# 論理コアだけで足りる。記号・公理の翻訳は上位層に依存しない。
SEED_PHASE = "public_core"

BACKTEST_SOURCES = sorted(Path("scripts/backtest").glob("*.py"))


def _database_url(session: Session) -> str:
    return session.get_bind().engine.url.render_as_string(hide_password=False)


def _symbol_ids(session: Session) -> dict[str, int]:
    return {row.name: row.id for row in session.scalars(select(Symbol))}


def test_backtest_sources_do_not_import_dem() -> None:
    """独立性の第一原則 (設計 §1) を静的に固定する。"""
    assert BACKTEST_SOURCES, "scripts/backtest に翻訳器が無い"
    for path in BACKTEST_SOURCES:
        text = path.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            assert not stripped.startswith("import dem"), f"{path}:{lineno} imports dem"
            assert not stripped.startswith("from dem"), f"{path}:{lineno} imports dem"


def test_export_accounts_for_every_symbol_and_axiom(
    seeded_session: Session, tmp_path: Path
) -> None:
    export_lean.main(["--database-url", _database_url(seeded_session), "--out", str(tmp_path)])

    assert (tmp_path / "Dem.lean").exists()
    assert (tmp_path / "Dem" / "Vocabulary.lean").exists()
    assert (tmp_path / "Dem" / "Axioms.lean").exists()

    with DemDatabase(_database_url(seeded_session)) as db:
        symbols = db.symbols()
        axioms = db.axioms()
        # native の 2 記号は symbol_role から取る (テストも記号名では同定しない)
        native = {db.role_symbol_id("implication"), db.role_symbol_id("universal_quantifier")}

    vocabulary = (tmp_path / "Dem" / "Vocabulary.lean").read_text(encoding="utf-8")
    declared = {
        line.split()[1] for line in vocabulary.splitlines() if line.startswith("axiom ")
    }
    free_variables = {s.id for s in symbols.values() if s.is_free_variable}

    expected = {
        f"dem_s{s.id}"
        for s in symbols.values()
        if not s.is_free_variable and s.id not in native
    }
    assert declared == expected
    # 自由変数記号と native の 2 つ以外がすべて宣言されている
    assert len(declared) + len(free_variables) + len(native) == len(symbols)

    statements = (tmp_path / "Dem" / "Axioms.lean").read_text(encoding="utf-8")
    for axiom in axioms:
        assert f"axiom dem_ax{axiom.id} :" in statements


def test_logical_core_axioms_translate_faithfully(
    seeded_session: Session, tmp_path: Path
) -> None:
    """信頼できるのは Lean の型検査だけなので、翻訳そのものは golden で固定する。"""
    export_lean.main(["--database-url", _database_url(seeded_session), "--out", str(tmp_path)])
    statements = {
        line.split(" : ", 1)[0].removeprefix("axiom "): line.split(" : ", 1)[1]
        for line in (tmp_path / "Dem" / "Axioms.lean").read_text(encoding="utf-8").splitlines()
        if line.startswith("axiom dem_ax")
    }

    ids = _symbol_ids(seeded_session)
    phi, psi, chi = (f"v{ids[name]}" for name in ("φ", "ψ", "χ"))
    phi1 = f"v{ids['φ¹']}"
    x, y, t = (f"v{ids[variable_name(name)]}" for name in ("x", "y", "t"))
    eq = f"dem_s{ids['=']}"

    def statement(axiom_name: str) -> str:
        with DemDatabase(_database_url(seeded_session)) as db:
            for axiom in db.axioms():
                if axiom.name == axiom_name:
                    return statements[f"dem_ax{axiom.id}"]
        raise AssertionError(f"axiom {axiom_name!r} not found")

    # K: φ → (ψ → φ)
    assert statement("ヒルベルト公理K") == (
        f"∀ ({phi} : Prop) ({psi} : Prop), ({phi} → ({psi} → {phi}))"
    )
    # S: (φ → (ψ → χ)) → ((φ → ψ) → (φ → χ))
    assert statement("ヒルベルト公理S") == (
        f"∀ ({phi} : Prop) ({psi} : Prop) ({chi} : Prop), "
        f"(({phi} → ({psi} → {chi})) → (({phi} → {psi}) → ({phi} → {chi})))"
    )
    # ∀除去: (∀ z, φ¹ z) → φ¹ t
    assert statement("全称除去公理") == (
        f"∀ ({phi1} : U → Prop) ({t} : U), "
        f"((∀ z0 : U, ({phi1} z0)) → ({phi1} {t}))"
    )
    # Leibniz: x = y → (φ¹ x → φ¹ y)
    assert statement("等号代入公理") == (
        f"∀ ({phi1} : U → Prop) ({x} : U) ({y} : U), "
        f"(({eq} {x} {y}) → (({phi1} {x}) → ({phi1} {y})))"
    )
    # 定数命題の全称導入: φ → ∀ _z, φ  (束縛子が本体で使われない)
    assert statement("定数命題の全称導入公理") == (
        f"∀ ({phi} : Prop), ({phi} → (∀ _z0 : U, {phi}))"
    )


@pytest.fixture
def public_substitution_session(seed_snapshot_factory):
    # This case commits a new theorem so the read-only exporter connection sees it.
    with seed_snapshot_factory.writable_clone_url("public_zfc") as url:
        engine = make_engine(url)
        try:
            with Session(engine) as session:
                yield session
        finally:
            engine.dispose()


def test_export_substitutes_free_terms_in_a_proposition_body(
    public_substitution_session: Session, tmp_path: Path
) -> None:
    from dem.services.axiom import AxiomService
    from dem.services.formula import FormulaService
    from dem.services.proof import ProofService
    from dem.services.theorem import TheoremService
    from dem.types import AxiomStepInput, PropSubst, Substitution, TermSubst

    session = public_substitution_session
    ids = _symbol_ids(session)
    formulas = FormulaService(session)
    proofs = ProofService(session)
    axiom = AxiomService(session).get_by_name("存在導入公理")

    def formula(text: str) -> int:
        return formulas.register(formulas.parse_text(text)[0]).id

    # Public vocabulary only. The target of t is the formal name x;
    # y maps to t, which must not be replaced a second time. The formal x
    # itself must stay bound even though x also has a term substitution.
    targets = {"t": "x", "x": "y", "y": "t"}
    substitution = Substitution(
        term_substs=tuple(TermSubst(ids[src], formula(dst)) for src, dst in targets.items()),
        prop_substs=(PropSubst(ids["φ¹"], formula("∀ z. y = t → x ∈ z"), (ids["x"],)),),
    )
    expected = formula("(∀ z. t = x → x ∈ z) → (∃ w. ∀ z. t = x → w ∈ z)")
    theorem = TheoremService(session).register("backtest substitution under binders", expected)
    proof = proofs.create_proof(theorem.id)
    step = proofs.add_step(proof.id, AxiomStepInput(axiom.id, substitution))
    assert step.conclusion_formula_id == expected
    proofs.validate(proof.id)
    session.commit()

    export_lean.main(["--database-url", _database_url(session), "--out", str(tmp_path)])

    def lean_var(name: str) -> str:
        return f"v{ids[name]}"

    x, y, t = (lean_var(name) for name in ("x", "y", "t"))
    eq, mem = (f"dem_s{ids[name]}" for name in ("=", "∈"))
    sources = sorted(("t", "y"), key=ids.__getitem__)
    binders = " ".join(f"({lean_var(src)} : U)" for src in sources)
    arguments = " ".join(lean_var(targets[src]) for src in sources)
    expected_body = f"(∀ z0 : U, (({eq} {y} {t}) → ({mem} {x} z0)))"
    expected_arg = f"((fun {binders} => (fun ({x} : U) => {expected_body})) {arguments})"
    generated = "\n".join(
        path.read_text(encoding="utf-8") for path in (tmp_path / "Dem" / "Theorems").glob("*.lean")
    )
    assert f"theorem dem_p{proof.id} " in generated
    axiom_args = " ".join(arg for _, arg in sorted(((ids["t"], x), (ids["φ¹"], expected_arg))))
    assert f"(dem_ax{axiom.id} {axiom_args})" in generated


def test_export_emits_one_declaration_per_verified_proof(
    seed_snapshot_factory, tmp_path: Path
) -> None:
    """主証明だけを書き出すと、別証明の欠陥は Lean に届かない。"""
    with seed_snapshot_factory.writable_clone_url("public_demo") as url:
        export_lean.main(["--database-url", url, "--out", str(tmp_path)])
        with DemDatabase(url) as db:
            verified = db.verified_proofs()

    by_theorem: dict[int, list[int]] = {}
    for proof in verified:
        by_theorem.setdefault(proof.theorem_id, []).append(proof.proof_id)
    multiple = [proof_ids for proof_ids in by_theorem.values() if len(proof_ids) > 1]
    assert multiple, "public_demo に複数の証明を持つ定理が無い"

    generated = "\n".join(
        path.read_text(encoding="utf-8") for path in (tmp_path / "Dem" / "Theorems").glob("*.lean")
    )
    checked = (tmp_path / "AxiomCheck.lean").read_text(encoding="utf-8").splitlines()
    for proof in verified:
        assert generated.count(f"theorem dem_p{proof.proof_id} ") == 1
        assert f"#print axioms dem_p{proof.proof_id}" in checked


def test_export_aborts_without_symbol_role(seed_snapshot_factory, tmp_path: Path) -> None:
    """native 化する 2 記号を同定できないなら、生成してはならない (設計 §4.1)。"""
    with seed_snapshot_factory.writable_clone_url(SEED_PHASE) as tampered_url:
        engine = make_engine(tampered_url)
        try:
            with engine.begin() as connection:
                connection.execute(text("delete from symbol_role where role = 'implication'"))
        finally:
            engine.dispose()

        with pytest.raises(BacktestError, match="implication"):
            export_lean.main(["--database-url", tampered_url, "--out", str(tmp_path / "out")])


def test_export_aborts_when_role_symbol_has_unexpected_shape(
    seed_snapshot_factory, tmp_path: Path
) -> None:
    with seed_snapshot_factory.writable_clone_url(SEED_PHASE) as tampered_url:
        engine = make_engine(tampered_url)
        try:
            with engine.begin() as connection:
                # implication の役割を ¬ (論理記号だが arity 1) に付け替える
                connection.execute(
                    text(
                        "update symbol_role set symbol_id = (select id from symbol where name = '¬')"
                        " where role = 'implication'"
                    )
                )
        finally:
            engine.dispose()

        with pytest.raises(BacktestError, match="arity"):
            export_lean.main(["--database-url", tampered_url, "--out", str(tmp_path / "out")])


def test_export_aborts_when_role_symbol_has_wrong_type(
    seed_snapshot_factory, tmp_path: Path
) -> None:
    with seed_snapshot_factory.writable_clone_url(SEED_PHASE) as tampered_url:
        engine = make_engine(tampered_url)
        try:
            with engine.begin() as connection:
                # universal_quantifier の役割を ∃ ではなく ¬ (論理記号) に付け替える
                connection.execute(
                    text(
                        "update symbol_role set symbol_id = (select id from symbol where name = '¬')"
                        " where role = 'universal_quantifier'"
                    )
                )
        finally:
            engine.dispose()

        with pytest.raises(BacktestError, match="expected"):
            export_lean.main(["--database-url", tampered_url, "--out", str(tmp_path / "out")])
