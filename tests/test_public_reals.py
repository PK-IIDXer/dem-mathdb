"""Standalone verification harness for public reals (M1-M2 onward)."""

from sqlalchemy import select

from dem.db.models import AxiomSystem
from dem.db.seeds.public_reals import seed_public_reals
from dem.db.seeds.public_reals_data import DEFINITIONS, STATEMENTS
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService


SEED_PHASE = "public_rationals"


def test_public_reals_m12_verified(fresh_seeded_session):
    session = fresh_seeded_session
    seed_public_reals(session)
    # Idempotency check
    seed_public_reals(session)

    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    assert len(DEFINITIONS) > 0

    max_steps = 0
    for key, (name, premises, conclusion) in STATEMENTS.items():
        theorem = ts.get_by_name(name)
        assert theorem is not None, f"missing theorem {key}: {name}"
        assert theorem.status == "proven", f"not proven: {key}: {name}"
        proof, = ps.list_for_theorem(theorem.id)
        assert proof.status == "verified", f"not verified: {key}: {name}"

        formula = fs.get(theorem.conclusion_formula_id)
        actual_premises = [f for _, f in ts.list_premises(theorem.id)]
        for formula_text, record in zip((conclusion, *premises), (formula, *actual_premises), strict=True):
            tokens = fs.parse_text(formula_text)[0]
            assert tokens == ps._tokens_for_formula(record.id) == fs.parse_text(fs.print_text(tokens))[0], (
                f"formula mismatch in {key}: {name}"
            )

        steps = len(ps.list_steps(proof.id))
        assert steps <= 200, f"{key} ({name}) has {steps} steps (> 200)"
        max_steps = max(max_steps, steps)

        valid = {s.name for s in systems if ps.is_valid_in_system(proof.id, s.id)}
        assert {"ZF", "ZFC", "MK"} <= valid, f"{key} ({name}) valid systems: {valid}"

        used = {ax.name for ax in ps.list_used_axioms(proof.id)}
        assert "ZF選択公理" not in used, f"{key} ({name}) unexpectedly used Axiom of Choice!"
