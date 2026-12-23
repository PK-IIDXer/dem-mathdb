"""Pinned spec and proof-pinning mathematical probe for dem.public.proof-pinning."""

import json
from pathlib import Path

from sqlalchemy import select

from dem.db.models import AxiomSystem
from dem.db.seeds.public_proof_pinning import (
    QUADRUPLE_PROOF_NAMES,
    THEOREM_NAMES,
    TRIPLE_PROOF_NAMES,
)
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService
from test_public_shared_variables import assert_ownership

SEED_PHASE = "public_proof_pinning"
SPEC = json.loads(
    (Path(__file__).parent / "fixtures" / "public-proof-pinning-spec.json").read_text(encoding="utf-8")
)


def test_proof_pinning_spec(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    assert_ownership(session, SEED_PHASE)

    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    assert [row.name for row in systems] == SPEC["systems"]
    assert [row["name"] for row in SPEC["theorems"]] == list(THEOREM_NAMES)

    for row in SPEC["theorems"]:
        theorem = ts.get_by_name(row["name"])
        assert (theorem.public_id, theorem.status) == (row["id"], "proven")
        assert ts.list_premises(theorem.id) == []

        formula = fs.get(theorem.conclusion_formula_id)
        assert formula.hash == row["hash"]
        tokens = fs.parse_text(row["dss"])[0]
        assert tokens == ps._tokens_for_formula(formula.id) == fs.parse_text(fs.print_text(tokens))[0]

        proofs = {p.name: p for p in ps.list_for_theorem(theorem.id)}
        assert len(proofs) == len(row["proofs"]) == 2
        for proof_row in row["proofs"]:
            proof = proofs[proof_row["name"]]
            assert (proof.public_id, proof.status) == (proof_row["proof_id"], "verified")
            assert len(ps.list_steps(proof.id)) == proof_row["steps"]
            used = sorted(ax.name for ax in ps.list_used_axioms(proof.id))
            assert used == proof_row["axioms"]
            valid = [s.name for s in systems if ps.is_valid_in_system(proof.id, s.id)]
            assert valid == proof_row["valid"]


def test_same_theorem_citation_changes_system_membership_by_pinned_proof(fresh_seeded_session):
    """Mathematical probe: pinning different verified proofs of ¬¬¬φ → ¬φ changes
    whether a 1-step citing proof of ¬¬¬¬φ → ¬¬φ is valid in intuitionistic logic."""
    session = fresh_seeded_session
    ps, ts, axs = ProofService(session), TheoremService(session), AxiomService(session)

    triple = ts.get_by_name(THEOREM_NAMES[0])
    triple_proofs = {p.name: p for p in ps.list_for_theorem(triple.id)}
    p_cl = triple_proofs[TRIPLE_PROOF_NAMES[0]]
    p_int = triple_proofs[TRIPLE_PROOF_NAMES[1]]

    quad = ts.get_by_name(THEOREM_NAMES[1])
    quad_proofs = {p.name: p for p in ps.list_for_theorem(quad.id)}
    q_cl = quad_proofs[QUADRUPLE_PROOF_NAMES[0]]
    q_int = quad_proofs[QUADRUPLE_PROOF_NAMES[1]]

    # Strict ordering of footprints: Ax(P_int) ⊊ Ax(P_cl), with classical proof shorter.
    ax_p_cl = {ax.name for ax in ps.list_used_axioms(p_cl.id)}
    ax_p_int = {ax.name for ax in ps.list_used_axioms(p_int.id)}
    assert ax_p_int < ax_p_cl
    assert "パース公理" in ax_p_cl and "パース公理" not in ax_p_int
    assert len(ps.list_steps(p_cl.id)) < len(ps.list_steps(p_int.id))

    # Both citing proofs apply the exact same theorem under the exact same substitution,
    # differing only in applied_proof_id.
    (step_cl,) = ps.list_steps(q_cl.id)
    (step_int,) = ps.list_steps(q_int.id)
    assert step_cl.step_kind == step_int.step_kind == "theorem"
    assert step_cl.applied_proof_id == p_cl.id
    assert step_int.applied_proof_id == p_int.id
    assert p_cl.theorem_id == p_int.theorem_id == triple.id
    assert step_cl.conclusion_formula_id == step_int.conclusion_formula_id == quad.conclusion_formula_id

    # Footprint inheritance and system validity switch with the pinned proof.
    assert {ax.name for ax in ps.list_used_axioms(q_cl.id)} == ax_p_cl
    assert {ax.name for ax in ps.list_used_axioms(q_int.id)} == ax_p_int

    intuitionistic = axs.get_system_by_name("直観主義論理")
    classical = axs.get_system_by_name("古典論理")
    assert not ps.is_valid_in_system(p_cl.id, intuitionistic.id)
    assert ps.is_valid_in_system(p_int.id, intuitionistic.id)
    assert not ps.is_valid_in_system(q_cl.id, intuitionistic.id)
    assert ps.is_valid_in_system(q_int.id, intuitionistic.id)
    assert all(ps.is_valid_in_system(p.id, classical.id) for p in (p_cl, p_int, q_cl, q_int))

    # Bulk system query agrees: both theorems are provable in intuitionistic logic
    # because each has an intuitionistic verified proof.
    provable_int = {t.name for t in axs.list_theorems_provable_in_system(intuitionistic.id)}
    assert set(THEOREM_NAMES) <= provable_int
