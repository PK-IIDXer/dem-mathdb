"""Display markers must never change theorem-step validation."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from dem.api import DemServices
from dem.db.models.tag import TheoremTag
from dem.db.models.theorem import Theorem
from dem.errors import ValidationError
from dem.types import PremiseStepInput, PropSubst, Substitution, TheoremStepInput, Token
from webapi.routers.theorems import add_theorem_tag, list_rule_theorems
from webapi.schemas import TagAttach

SEED_PHASE = "public_demo"
SEED_DATABASE = "sqlite"


def test_initial_rule_marking_is_idempotent_and_uses_verified_proofs(fresh_seeded_session):
    dem = DemServices(fresh_seeded_session)
    sources = list(fresh_seeded_session.scalars(select(Theorem).where(Theorem.status == "proven").order_by(Theorem.id)))
    assert len(sources) >= 4
    selected = sources[:4]
    marker = dem.tags.get_or_create("system:rule")
    for theorem in selected:
        add_theorem_tag(theorem.id, TagAttach(tag_id=marker.id), dem)
    count = fresh_seeded_session.scalar(select(func.count()).select_from(TheoremTag))
    for theorem in selected:
        add_theorem_tag(theorem.id, TagAttach(tag_id=marker.id), dem)
    assert fresh_seeded_session.scalar(select(func.count()).select_from(TheoremTag)) == count
    assert {item.id for item in list_rule_theorems(dem)} == {t.id for t in selected}
    onboarding = dem.tags.get_or_create("system:onboarding")
    dem.tags.attach("theorem", selected[0].id, onboarding.id)
    fresh_seeded_session.expire_all()
    assert {item.id for item in list_rule_theorems(dem)} == {t.id for t in selected[1:]}

    marker = dem.tags.get_or_create("system:rule")
    source = fresh_seeded_session.scalar(select(Theorem).where(Theorem.status == "proven").order_by(Theorem.id))
    conjecture = dem.theorems.register(
        "unproved_rule_candidate", source.conclusion_formula_id,
    )
    with pytest.raises(ValidationError, match="verified proof"):
        add_theorem_tag(conjecture.id, TagAttach(tag_id=marker.id), dem)
    # A marker inserted through an older client or existing DB is still hidden.
    dem.tags.attach("theorem", conjecture.id, marker.id)
    assert conjecture.id not in {item.id for item in list_rule_theorems(dem)}


def test_marker_does_not_change_theorem_step_validation(fresh_seeded_session):
    dem = DemServices(fresh_seeded_session)
    formula_id = fresh_seeded_session.scalar(select(Theorem).where(Theorem.status == "proven").order_by(Theorem.id)).conclusion_formula_id
    lemma = dem.theorems.register("marker_equivalence_lemma", formula_id, [formula_id])
    cited = dem.proofs.create_proof(lemma.id)
    dem.proofs.add_step(cited.id, PremiseStepInput(0), formula_id)
    dem.proofs.validate(cited.id)
    target = dem.theorems.register("marker_equivalence_target", formula_id, [formula_id])

    def apply():
        proof = dem.proofs.create_proof(target.id)
        dem.proofs.add_step(proof.id, PremiseStepInput(0), formula_id)
        result = dem.proofs.add_step(
            proof.id, TheoremStepInput(cited.id, arg_step_ords=(0,)), formula_id,
        )
        dem.proofs.validate(proof.id)
        return result.step_kind, result.conclusion_formula_id, result.applied_proof_id

    before = apply()
    marker = dem.tags.get_or_create("system:rule")
    add_theorem_tag(lemma.id, TagAttach(tag_id=marker.id), dem)
    after = apply()
    assert before == after == ("theorem", formula_id, cited.id)


def test_marker_preserves_rejection_matrix(fresh_seeded_session):
    dem = DemServices(fresh_seeded_session)
    phi = dem.symbols.get_by_name("φ")
    psi = dem.symbols.get_by_name("ψ")
    phi_formula = dem.formulas.register([Token(symbol_id=phi.id)])
    psi_formula = dem.formulas.register([Token(symbol_id=psi.id)])
    lemma = dem.theorems.register("marker_reject_lemma", phi_formula.id, [phi_formula.id])
    verified = dem.proofs.create_proof(lemma.id)
    dem.proofs.add_step(verified.id, PremiseStepInput(0), phi_formula.id)
    dem.proofs.validate(verified.id)
    draft = dem.proofs.create_proof(lemma.id)
    target = dem.theorems.register(
        "marker_reject_target", phi_formula.id, [phi_formula.id, psi_formula.id],
    )

    def rejected_inputs():
        failures = []
        inputs = (
            TheoremStepInput(draft.id, arg_step_ords=(0,)),
            TheoremStepInput(verified.id, arg_step_ords=(1,)),
            TheoremStepInput(
                verified.id,
                Substitution(prop_substs=(PropSubst(phi.id, psi_formula.id),)),
                arg_step_ords=(0,),
            ),
        )
        for item in inputs:
            proof = dem.proofs.create_proof(target.id)
            dem.proofs.add_step(proof.id, PremiseStepInput(0), phi_formula.id)
            dem.proofs.add_step(proof.id, PremiseStepInput(1), psi_formula.id)
            with pytest.raises(ValidationError) as caught:
                dem.proofs.add_step(proof.id, item, phi_formula.id)
            failures.append((type(caught.value).__name__, caught.value.code))
        return failures

    before = rejected_inputs()
    marker = dem.tags.get_or_create("system:rule")
    add_theorem_tag(lemma.id, TagAttach(tag_id=marker.id), dem)
    assert rejected_inputs() == before


def test_tag_attachment_accept_reject_matrix(fresh_seeded_session):
    dem = DemServices(fresh_seeded_session)
    source = fresh_seeded_session.scalar(select(Theorem).where(Theorem.status == "proven").order_by(Theorem.id))
    conjecture = dem.theorems.register("rule_marker_matrix_conjecture", source.conclusion_formula_id)
    ordinary = dem.tags.get_or_create("ordinary:matrix")
    marker = dem.tags.get_or_create("system:rule")

    # Ordinary tags retain the old accept path; the new reserved marker is gated.
    add_theorem_tag(conjecture.id, TagAttach(tag_id=ordinary.id), dem)
    with pytest.raises(ValidationError, match="verified proof"):
        add_theorem_tag(conjecture.id, TagAttach(tag_id=marker.id), dem)
    add_theorem_tag(source.id, TagAttach(tag_id=ordinary.id), dem)
    add_theorem_tag(source.id, TagAttach(tag_id=marker.id), dem)
    assert {tag.name for tag in dem.tags.list_for("theorem", source.id)} >= {
        "ordinary:matrix", "system:rule",
    }
