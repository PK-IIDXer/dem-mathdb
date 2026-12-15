"""N11-C M3 rebuilds imported conjectures through the unchanged DEM kernel."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dem.api import DemServices
from dem.db.models import (
    Axiom,
    AxiomSystem,
    AxiomSystemMember,
    ImportRecord,
    InferenceRule,
    Proof,
    ProofStep,
    Theorem,
)
from dem.db.seeds._lean_kit import LeanKit
from dem.errors import ProofValidationError, ValidationError
from dem.services.proof import ProofService, RAW_INFERENCE_RULE_KINDS
from dem.services.theorem import TheoremService
from scripts.leanimport import rebuild
from scripts.leanimport.rebuild import (
    AXIOM_COMPARISONS,
    EXPECTED_STATEMENTS,
    MANDATORY,
    STEP_LIMIT,
    rebuild_theorem,
)
from webapi.routers.theorems import get_theorem

SEED_PHASE = "lean_vocabulary"
SEED_DATABASE = "sqlite"


def _target(session: Session, declaration: str, statement: str | None = None) -> Theorem:
    kit = LeanKit(session)
    formula = kit.f(statement or EXPECTED_STATEMENTS[declaration])
    return TheoremService(session, authoring_via="manual").register(
        declaration,
        formula.id,
        namespace="dem.lean.mathlib",
    )


def _import_record(session: Session, theorem: Theorem, lean_axioms: list[str]) -> ImportRecord:
    now = datetime.now(timezone.utc)
    record = ImportRecord(
        theorem_id=theorem.id,
        source_system="lean4",
        source_system_version="v4.33.1",
        library="mathlib",
        library_version="v4.33.1",
        library_commit="0" * 40,
        declaration=theorem.name,
        module="Mathlib.Logic.Basic",
        file="Mathlib/Logic/Basic.lean",
        line=1,
        source_statement="-",
        source_statement_hash="0" * 64,
        universe_params=0,
        source_axioms=json.dumps(lean_axioms),
        translator_version="test",
        mapping_table_version="test",
        prop_encoding="[]",
        check_model="passed",
        check_roundtrip="passed",
        license="Apache-2.0",
        upstream_origin="human",
        retrieved_at=now,
    )
    session.add(record)
    session.flush()
    return record


def _foundation_counts(session: Session) -> tuple[int, dict[str, int]]:
    primitive = session.scalar(
        select(func.count()).select_from(Axiom).where(Axiom.origin_kind == "primitive")
    )
    systems = dict(
        session.execute(
            select(AxiomSystem.name, func.count(AxiomSystemMember.axiom_id))
            .join(AxiomSystemMember)
            .where(
                AxiomSystem.name.in_(
                    ("Leanの土台", "Leanの土台（選択なし）")
                )
            )
            .group_by(AxiomSystem.id)
        ).all()
    )
    return int(primitive or 0), systems


def test_mandatory_imports_rebuild_with_verified_raw_proofs(
    fresh_seeded_session: Session,
) -> None:
    session = fresh_seeded_session
    counts_before = _foundation_counts(session)
    targets = {name: _target(session, name) for name in MANDATORY}
    expected_steps = {
        "of_not_not": 13,
        "imp_iff_not_or": 67,  # Old 31; self-contained formula-resolved derivation without source-seed theorems.
        "Set.nontrivial_pair": 111,  # Old 49; explicit sethood and guarded witnesses, §12.9.
        "Set.subset_union_left": 51,  # Old 25; explicit sethood for carrier/subsets, §12.9.
    }

    results = {
        name: rebuild_theorem(session, targets[name], name) for name in MANDATORY
    }

    assert _foundation_counts(session) == counts_before == (
        35,
        {"Leanの土台（選択なし）": 33, "Leanの土台": 34},
    )
    for name, result in results.items():
        proof = session.get(Proof, result.proof_id)
        theorem = session.get(Theorem, result.theorem_id)
        assert proof is not None and proof.status == "verified"
        assert theorem is not None and theorem.status == "proven"
        assert result.own_steps == expected_steps[name]
        assert result.own_steps < STEP_LIMIT

        used_rule_kinds = set(
            session.scalars(
                select(InferenceRule.kind)
                .join(ProofStep, ProofStep.inference_rule_id == InferenceRule.id)
                .where(ProofStep.proof_id == proof.id)
            )
        )
        assert used_rule_kinds <= RAW_INFERENCE_RULE_KINDS

    showcase = results["of_not_not"]
    from dem.db.seeds._lean_kit import LeanKit
    logic = LeanKit(session).logic
    expected_showcase_axioms = {
        session.get(Axiom, logic[role]).name
        for role in ("peirce", "bottom_elim", "not_elim", "not_intro")
    }
    assert set(showcase.used_axioms) == expected_showcase_axioms
    assert "ZF選択公理" not in showcase.used_axioms
    assert showcase.valid_in_system["Leanの土台（選択なし）"]
    assert showcase.valid_in_system["Leanの土台"]
    assert not showcase.valid_in_system["ヒルベルト体系（コア）"]


LEAN_AXIOMS = ["propext", "Classical.choice", "Quot.sound"]


def test_rebuild_records_the_foundation_comparison_for_its_declarations_only(
    fresh_seeded_session: Session,
) -> None:
    session = fresh_seeded_session
    featured = _target(session, "of_not_not")
    plain = _target(session, "imp_iff_not_or")
    featured_record = _import_record(session, featured, LEAN_AXIOMS)
    plain_record = _import_record(session, plain, LEAN_AXIOMS)

    rebuild_theorem(session, featured, "of_not_not")
    rebuild_theorem(session, plain, "imp_iff_not_or")

    # The wording the panel showed when it was hard-coded, now foundation data.
    assert json.loads(featured_record.axiom_comparison) == {
        "lean": "選択公理に依存",
        "lean_axiom": "Classical.choice",
        "lean_axiom_note": "排中律を選択公理から導くため",
        "dem": "選択公理なし・排中律のみ",
        "dem_unused_axiom": "ZF選択公理",
    }
    assert plain_record.axiom_comparison is None
    response = get_theorem(featured.public_id, DemServices(session))
    assert response.external_checks[0].axiom_comparison == AXIOM_COMPARISONS["of_not_not"]
    assert get_theorem(plain.public_id, DemServices(session)).external_checks[0].axiom_comparison is None

    stored = featured_record.axiom_comparison
    rebuild_theorem(session, featured, "of_not_not")  # Reuses the verified proof.
    assert featured_record.axiom_comparison == stored


@pytest.mark.parametrize(
    ("lean_axioms", "change", "message"),
    [
        (["propext", "Quot.sound"], {}, "does not depend on Classical.choice"),
        (LEAN_AXIOMS, {"dem_unused_axiom": "パース公理"}, "uses パース公理"),
        (LEAN_AXIOMS, {"dem_unused_axiom": "存在しない公理"}, "is absent"),
    ],
    ids=["lean-axiom-unused", "dem-axiom-used", "dem-axiom-absent"],
)
def test_rebuild_refuses_a_comparison_the_data_does_not_bear_out(
    fresh_seeded_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    lean_axioms: list[str],
    change: dict[str, str],
    message: str,
) -> None:
    session = fresh_seeded_session
    target = _target(session, "of_not_not")
    record = _import_record(session, target, lean_axioms)
    monkeypatch.setitem(
        rebuild.AXIOM_COMPARISONS,
        "of_not_not",
        AXIOM_COMPARISONS["of_not_not"].model_copy(update=change),
    )

    with pytest.raises(ValidationError, match=message):
        rebuild_theorem(session, target, "of_not_not")
    assert record.axiom_comparison is None


def test_imported_conjecture_is_not_a_lemma_before_rebuild(
    fresh_seeded_session: Session,
) -> None:
    session = fresh_seeded_session
    target = _target(session, "of_not_not")
    probe = _target(session, "imp_iff_not_or")
    proof = ProofService(session).create_proof(probe.id)
    with pytest.raises(ValidationError) as error:
        ProofService(session).suggest_step(
            proof.id, kind="theorem", applied_theorem_id=target.id
        )
    assert error.value.code == "proof.unverified_citation"


@pytest.mark.parametrize(
    "mutation",
    [
        (
            "∀ x. ∀ y. (⊆[zf](y, x)) → (∀ z. (⊆[zf](z, x)) → "
            "(⊆[zf](y, ∩[zf](y, z))))"
        ),
        (
            "∀ x. ∀ y. (⊆[zf](y, x)) → (∀ z. (⊆[zf](z, x)) → "
            "(⊆[zf](∪[zf](y, z), y)))"
        ),
    ],
)
def test_subset_rebuild_cannot_prove_a_one_symbol_mutation(
    fresh_seeded_session: Session,
    mutation: str,
) -> None:
    target = _target(
        fresh_seeded_session,
        "Set.subset_union_left",
        mutation,
    )
    with pytest.raises(ProofValidationError, match="final step does not match"):
        rebuild_theorem(
            fresh_seeded_session,
            target,
            "Set.subset_union_left",
            enforce_statement=False,
        )


def test_double_negation_rebuild_cannot_prove_a_negated_conclusion(
    fresh_seeded_session: Session,
) -> None:
    target = _target(
        fresh_seeded_session,
        "of_not_not",
        "(¬(¬(φ))) → (¬(φ))",
    )
    with pytest.raises(ProofValidationError, match="final step does not match"):
        rebuild_theorem(
            fresh_seeded_session,
            target,
            "of_not_not",
            enforce_statement=False,
        )


def test_statement_gate_rejects_a_mutated_target_before_building(
    fresh_seeded_session: Session,
) -> None:
    target = _target(
        fresh_seeded_session,
        "Set.subset_union_left",
        (
            "∀ x. ∀ y. (⊆[zf](y, x)) → (∀ z. (⊆[zf](z, x)) → "
            "(⊆[zf](∪[zf](y, z), y)))"
        ),
    )
    before = fresh_seeded_session.scalar(
        select(func.count()).select_from(Proof)
    )
    with pytest.raises(ValidationError, match="statement gate rejected"):
        rebuild_theorem(
            fresh_seeded_session,
            target,
            "Set.subset_union_left",
        )
    assert fresh_seeded_session.scalar(
        select(func.count()).select_from(Proof)
    ) == before
