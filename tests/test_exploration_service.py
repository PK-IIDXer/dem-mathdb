from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dem.api import DemServices
from dem.db.models.language import Formula, FormulaType
from dem.db.models.theorem import Proof, ProofStep, Theorem, TheoremPremise
from dem.errors import ValidationError
from dem.types import (
    AssumptionStepInput,
    AxiomStepInput,
    GenStepInput,
    MPStepInput,
    PropSubst,
    Substitution,
    ImplicationIntroStepInput,
    PremiseStepInput,
    SymbolTypeName,
    TheoremStepInput,
    Token,
)
from webapi.workspace_export import WorkspaceExportMetadata, write_workspace_export


SEED_PHASE = "public_demo"
SEED_DATABASE = "sqlite"


def _propositions(session: Session, count: int = 2) -> list[Formula]:
    return list(
        session.scalars(
            select(Formula)
            .join(FormulaType)
            .where(FormulaType.name == "命題")
            .order_by(Formula.id)
            .limit(count)
        )
    )


@pytest.mark.parametrize(
    ("case", "expected_code"),
    [
        ("premise_valid", None),
        ("premise_wrong_conclusion", "proof.step_conclusion_mismatch"),
        ("axiom_substitution_valid", None),
        ("axiom_substitution_wrong_conclusion", "proof.step_conclusion_mismatch"),
        ("mp_valid", None),
        ("mp_wrong_antecedent", "proof.mp_antecedent_mismatch"),
        ("mp_not_implication", "proof.mp_not_implication"),
        ("gen_valid", None),
        ("gen_variable_in_premise", "proof.gen_variable_in_premise"),
        ("gen_variable_in_assumption", "proof.gen_variable_in_assumption"),
        ("assumption_valid", None),
        ("intro_valid", None),
        ("intro_not_assumption", "proof.intro_not_assumption"),
        ("theorem_verified", None),
        ("theorem_wrong_argument", "proof.arg_mismatch"),
        ("theorem_conjecture", "proof.unverified_citation"),
        ("exploration_citation", "proof.unverified_citation"),
        ("promoted_citation", None),
    ],
    ids=lambda value: value if isinstance(value, str) else "accept",
)
def test_exploration_step_accept_reject_matrix_matches_ordinary_draft(
    fresh_seeded_session: Session, case: str, expected_code: str | None
) -> None:
    dem = DemServices(fresh_seeded_session)

    # Own vocabulary makes the matrix independent of a foundation's seed names.
    prop_type = dem.symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
    term_type = dem.symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value)
    p = dem.symbols.register("matrix_p", prop_type.id, 0)
    q = dem.symbols.register("matrix_q", prop_type.id, 0)
    x = dem.symbols.register("matrix_x", term_type.id, 0)
    implication = dem.symbols.get_by_role("implication")
    equality = dem.symbols.get_by_role("equality")

    def formula(*symbols):
        return dem.formulas.register([Token(symbol_id=symbol.id) for symbol in symbols])

    premise = formula(p)
    wrong = formula(q)
    p_to_q = formula(implication, p, q)
    p_to_p = formula(implication, p, p)
    q_to_q = formula(implication, q, q)
    free_x = formula(equality, x, x)
    axiom = dem.axioms.register("matrix_identity_axiom", p_to_p.id)
    substituted_axiom = AxiomStepInput(
        axiom.id, Substitution(prop_substs=(PropSubst(p.id, wrong.id),))
    )

    # Cite real proofs, validated by the ordinary service, never status overrides.
    cited_theorem = dem.theorems.register("matrix-verified", premise.id, [premise.id])
    cited_proof = dem.proofs.create_proof(cited_theorem.id)
    dem.proofs.add_step(cited_proof.id, PremiseStepInput(0), premise.id)
    dem.proofs.validate(cited_proof.id)
    conjecture = dem.theorems.register("matrix-conjecture", premise.id, [premise.id])
    conjecture_proof = dem.proofs.create_proof(conjecture.id)
    source_note = dem.explorations.create("matrix-source-note", [premise.id])
    selected = dem.proofs.add_step(source_note.proof.id, PremiseStepInput(0), premise.id)
    assert source_note.theorem.status == "conjecture"
    if case == "promoted_citation":
        promoted = dem.explorations.promote(source_note.theorem.id, selected.ord, "matrix-promoted")
        assert promoted.theorem.status == "proven"
        assert promoted.proof.status == "verified"
        cited_proof = promoted.proof

    inputs = {
        "premise_valid": (PremiseStepInput(0), premise.id),
        "premise_wrong_conclusion": (PremiseStepInput(0), wrong.id),
        "axiom_substitution_valid": (substituted_axiom, q_to_q.id),
        "axiom_substitution_wrong_conclusion": (substituted_axiom, p_to_p.id),
        "mp_valid": (MPStepInput(0, 2), wrong.id),
        "mp_wrong_antecedent": (MPStepInput(1, 2), wrong.id),
        "mp_not_implication": (MPStepInput(0, 1), wrong.id),
        "gen_valid": (GenStepInput(0, x.id), None),
        "gen_variable_in_premise": (GenStepInput(3, x.id), None),
        "gen_variable_in_assumption": (GenStepInput(4, x.id), None),
        "assumption_valid": (AssumptionStepInput(), premise.id),
        "intro_valid": (ImplicationIntroStepInput(4, 4), None),
        "intro_not_assumption": (ImplicationIntroStepInput(0, 0), p_to_p.id),
        "theorem_verified": (TheoremStepInput(cited_proof.id, arg_step_ords=(0,)), premise.id),
        "theorem_wrong_argument": (TheoremStepInput(cited_proof.id, arg_step_ords=(1,)), premise.id),
        "theorem_conjecture": (TheoremStepInput(conjecture_proof.id, arg_step_ords=(0,)), premise.id),
        "exploration_citation": (TheoremStepInput(source_note.proof.id, arg_step_ords=(0,)), None),
        "promoted_citation": (TheoremStepInput(cited_proof.id, arg_step_ords=(0,)), premise.id),
    }
    premises = [premise.id, wrong.id, p_to_q.id, free_x.id]
    note = dem.explorations.create(f"matrix-note-{case}", premises)
    ordinary = dem.theorems.register(
        f"matrix-theorem-{case}", note.theorem.conclusion_formula_id, premises
    )
    ordinary_proof = dem.proofs.create_proof(ordinary.id)
    step_input, supplied = inputs[case]

    def outcome(proof_id: int) -> tuple[str, str | None]:
        for ordinal, formula_id in enumerate(premises):
            dem.proofs.add_step(proof_id, PremiseStepInput(ordinal), formula_id)
        dem.proofs.add_step(proof_id, AssumptionStepInput(), free_x.id)
        try:
            dem.proofs.add_step(proof_id, step_input, supplied)
        except ValidationError as exc:
            return "reject", exc.code
        return "accept", None

    note_outcome = outcome(note.proof.id)
    ordinary_outcome = outcome(ordinary_proof.id)
    assert note_outcome == ordinary_outcome
    expected = ("accept", None) if expected_code is None else ("reject", expected_code)
    assert note_outcome == expected
    assert ordinary_outcome == expected


def test_create_list_and_promote_keep_only_ancestors_and_used_premises(
    fresh_seeded_session: Session,
) -> None:
    dem = DemServices(fresh_seeded_session)
    first, unused = _propositions(fresh_seeded_session)
    note = dem.explorations.create("ancestor-note", [first.id, unused.id])
    selected = dem.proofs.add_step(note.proof.id, PremiseStepInput(0), first.id)
    dem.proofs.add_step(note.proof.id, PremiseStepInput(1), unused.id)

    listed = dem.explorations.list_all()
    assert [(item.theorem.id, item.step_count) for item in listed if item.theorem.id == note.theorem.id] == [
        (note.theorem.id, 2)
    ]
    assert note.theorem not in dem.theorems.list_all(search="ancestor-note")

    promoted = dem.explorations.promote(
        note.theorem.id, selected.ord, "ancestor-promoted"
    )
    assert promoted.theorem.status == "proven"
    assert promoted.proof.status == "verified"
    assert [formula.id for _, formula in dem.theorems.list_premises(promoted.theorem.id)] == [
        first.id
    ]
    promoted_steps = dem.proofs.list_steps(promoted.proof.id)
    assert [(step.ord, step.step_kind, step.premise_ord) for step in promoted_steps] == [
        (0, "premise", 0)
    ]
    assert [item.id for item in dem.theorems.list_all(search="ancestor-promoted")] == [
        promoted.theorem.id
    ]


def test_promotion_rejects_open_assumption_without_creating_rows(
    fresh_seeded_session: Session,
) -> None:
    dem = DemServices(fresh_seeded_session)
    formula = _propositions(fresh_seeded_session, 1)[0]
    note = dem.explorations.create("open-assumption-note", [])
    step = dem.proofs.add_step(
        note.proof.id, AssumptionStepInput(), formula.id
    )
    before = (
        fresh_seeded_session.scalar(select(func.count()).select_from(Theorem)),
        fresh_seeded_session.scalar(select(func.count()).select_from(Proof)),
    )

    with pytest.raises(ValidationError) as caught:
        dem.explorations.promote(note.theorem.id, step.ord, "must-not-exist")

    assert caught.value.code == "exploration.open_assumption"
    assert before == (
        fresh_seeded_session.scalar(select(func.count()).select_from(Theorem)),
        fresh_seeded_session.scalar(select(func.count()).select_from(Proof)),
    )
    assert not list(
        fresh_seeded_session.scalars(
            select(Theorem).where(Theorem.name == "must-not-exist")
        )
    )


def test_promotion_accepts_an_assumption_discharged_by_implication_intro(
    fresh_seeded_session: Session,
) -> None:
    dem = DemServices(fresh_seeded_session)
    formula = _propositions(fresh_seeded_session, 1)[0]
    note = dem.explorations.create("discharged-assumption-note", [])
    dem.proofs.add_step(note.proof.id, AssumptionStepInput(), formula.id)
    discharged = dem.proofs.add_step(
        note.proof.id, ImplicationIntroStepInput(0, 0)
    )

    promoted = dem.explorations.promote(
        note.theorem.id, discharged.ord, "discharged-assumption-promoted"
    )

    assert promoted.theorem.status == "proven"
    assert promoted.proof.status == "verified"
    assert dem.theorems.list_premises(promoted.theorem.id) == []


def test_promotion_validation_failure_rolls_back_every_created_row(
    fresh_seeded_session: Session
) -> None:
    dem = DemServices(fresh_seeded_session)
    formula = _propositions(fresh_seeded_session, 1)[0]
    note = dem.explorations.create("rollback-note", [formula.id])
    step = dem.proofs.add_step(note.proof.id, PremiseStepInput(0), formula.id)
    before = (
        fresh_seeded_session.scalar(select(func.count()).select_from(Theorem)),
        fresh_seeded_session.scalar(select(func.count()).select_from(Proof)),
        fresh_seeded_session.scalar(select(func.count()).select_from(ProofStep)),
    )

    # Inject a real inconsistent draft goal at the persistence boundary. The
    # real validator must reject it; no validation method or guard is replaced.
    from sqlalchemy import event
    wrong = _propositions(fresh_seeded_session, 2)[1]

    def change_promoted_goal(session, flush_context, instances):
        for row in list(session.new):
            if isinstance(row, Theorem) and row.name == "rolled-back":
                row.conclusion_formula_id = wrong.id

    event.listen(fresh_seeded_session, "before_flush", change_promoted_goal)
    try:
        with pytest.raises(ValidationError) as caught:
            dem.explorations.promote(note.theorem.id, step.ord, "rolled-back")
    finally:
        event.remove(fresh_seeded_session, "before_flush", change_promoted_goal)

    assert caught.value.code == "exploration.promotion_validation_failed"
    assert caught.value.details["proof_code"] == "proof.final_mismatch"
    assert before == (
        fresh_seeded_session.scalar(select(func.count()).select_from(Theorem)),
        fresh_seeded_session.scalar(select(func.count()).select_from(Proof)),
        fresh_seeded_session.scalar(select(func.count()).select_from(ProofStep)),
    )


def test_line_dependencies_follow_cited_theorem_axioms(
    fresh_seeded_session: Session,
) -> None:
    dem = DemServices(fresh_seeded_session)
    candidates = list(
        fresh_seeded_session.scalars(
            select(Proof)
            .join(Theorem, Theorem.id == Proof.theorem_id)
            .where(
                Proof.status == "verified",
                ~select(TheoremPremise.theorem_id)
                .where(TheoremPremise.theorem_id == Theorem.id)
                .exists(),
            )
            .order_by(Proof.id)
        )
    )
    cited = next(proof for proof in candidates if dem.proofs.list_used_axioms(proof.id))
    expected_axiom_ids = {axiom.id for axiom in dem.proofs.list_used_axioms(cited.id)}
    note = dem.explorations.create("dependency-note", [])
    step = dem.proofs.add_step(
        note.proof.id, TheoremStepInput(cited.id), cited.theorem.conclusion_formula_id
    )

    dependencies = dem.explorations.list_line_dependencies(note.theorem.id, step.ord)
    assert {axiom.id for axiom in dependencies.axioms} == expected_axiom_ids
    assert [theorem.id for theorem in dependencies.theorems] == [cited.theorem_id]


def test_export_hides_note_graph_and_exploration_only_formulas(
    fresh_seeded_session: Session, tmp_path: Path
) -> None:
    dem = DemServices(fresh_seeded_session)
    prop_type = dem.symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
    symbol = dem.symbols.register("exploration_export_only", prop_type.id, 0)
    formula = dem.formulas.register([Token(symbol_id=symbol.id)])
    shared_symbol = dem.symbols.register("exploration_export_shared", prop_type.id, 0)
    shared_formula = dem.formulas.register([Token(symbol_id=shared_symbol.id)])
    ordinary = dem.theorems.register("export-visible-theorem", shared_formula.id)
    note = dem.explorations.create(
        "export-hidden-note", [formula.id, shared_formula.id]
    )
    dem.proofs.add_step(note.proof.id, PremiseStepInput(0), formula.id)
    destination = tmp_path / "workspace.dempkg"
    result = write_workspace_export(
        fresh_seeded_session,
        destination,
        WorkspaceExportMetadata("workspace.test", "test"),
    )

    with ZipFile(result.path) as archive:
        assert note.theorem.public_id.encode() not in archive.read("theorems.jsonl")
        assert note.proof.public_id.encode() not in archive.read("proofs.jsonl")
        assert note.proof.public_id.encode() not in archive.read("proof_steps.jsonl")
        assert formula.public_id.encode() not in archive.read("formulas.jsonl")
        assert formula.public_id.encode() not in archive.read("formula_tokens.jsonl")
        assert ordinary.public_id.encode() in archive.read("theorems.jsonl")
        assert shared_formula.public_id.encode() in archive.read("formulas.jsonl")
        assert b"system:exploration" not in archive.read("tags.jsonl")
