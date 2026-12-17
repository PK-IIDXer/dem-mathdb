"""`GET /proofs/{id}/formulas` -- the bulk read a proof view needs.

A proof view renders one formula per step, and `ProofStepOut.conclusion_formula`
carries no tokens, so rendering used to cost one request per distinct formula.
This endpoint answers the same question once. The route function is exercised
directly, like the rest of the suite: the HTTP layer adds nothing here beyond
serialisation that FastAPI already validates against `FormulaDetailOut`.
"""

from __future__ import annotations

from pydantic import TypeAdapter
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from dem.api import DemServices
from dem.db.models.language import Formula, FormulaToken
from dem.db.models.theorem import ProofStep
from webapi.routers.formulas import formula_detail
from webapi.routers.proofs import list_proof_formulas, list_proof_steps
from webapi.schemas import FormulaDetailOut

SEED_PHASE = "public_rationals"


def _busiest_proof_id(session: Session) -> int:
    return session.scalar(
        select(ProofStep.proof_id)
        .group_by(ProofStep.proof_id)
        .order_by(func.count().desc())
        .limit(1)
    )


def test_bulk_read_covers_every_step_formula_exactly_once(
    seeded_session: Session,
) -> None:
    dem = DemServices(seeded_session)
    proof_id = _busiest_proof_id(seeded_session)

    formulas = list_proof_formulas(proof_id, dem)
    returned = [formula.id for formula in formulas]
    wanted = {
        step.conclusion_formula.id for step in list_proof_steps(proof_id, dem)
    }

    # every formula the view will ask for, and nothing else
    assert set(returned) == wanted
    # deduplicated: proofs reuse a conclusion formula across steps
    assert len(returned) == len(set(returned))
    assert len(returned) < len(list_proof_steps(proof_id, dem))


def test_bulk_read_returns_the_same_tokens_as_the_single_read(
    seeded_session: Session,
) -> None:
    dem = DemServices(seeded_session)
    proof_id = _busiest_proof_id(seeded_session)

    for formula in list_proof_formulas(proof_id, dem):
        expected = dem.formulas.get_tokens(formula.id)
        assert [token.position for token in formula.tokens] == [
            row.position for row in expected
        ]
        assert [token.symbol_id for token in formula.tokens] == [
            row.symbol_id for row in expected
        ]
        assert [token.de_bruijn_index for token in formula.tokens] == [
            row.de_bruijn_index for row in expected
        ]
        assert formula.token_count == len(expected)


def test_busiest_proof_response_is_byte_identical_to_orm_reference(
    seeded_session: Session,
) -> None:
    """The row fast path must not change even JSON field order or formatting."""
    dem = DemServices(seeded_session)
    proof_id = _busiest_proof_id(seeded_session)
    formula_ids = list(
        seeded_session.scalars(
            select(ProofStep.conclusion_formula_id)
            .where(ProofStep.proof_id == proof_id)
            .distinct()
        )
    )
    formulas = seeded_session.scalars(
        select(Formula).where(Formula.id.in_(formula_ids)).order_by(Formula.id)
    ).all()
    tokens_by_formula: dict[int, list[FormulaToken]] = {}
    for token in seeded_session.scalars(
        select(FormulaToken)
        .where(FormulaToken.formula_id.in_(formula_ids))
        .order_by(FormulaToken.formula_id, FormulaToken.position)
    ):
        tokens_by_formula.setdefault(token.formula_id, []).append(token)
    reference = [
        formula_detail(formula, tokens_by_formula.get(formula.id, []))
        for formula in formulas
    ]

    actual = list_proof_formulas(proof_id, dem)
    adapter = TypeAdapter(list[FormulaDetailOut])
    assert adapter.dump_json(actual) == adapter.dump_json(reference)


def test_bulk_read_keeps_the_existing_query_budget(
    seeded_session: Session,
) -> None:
    dem = DemServices(seeded_session)
    proof_id = _busiest_proof_id(seeded_session)
    statements: list[str] = []
    engine = seeded_session.get_bind()

    def record_statement(*args: object) -> None:
        statements.append(str(args[2]))

    event.listen(engine, "before_cursor_execute", record_statement)
    try:
        list_proof_formulas(proof_id, dem)
    finally:
        event.remove(engine, "before_cursor_execute", record_statement)

    # The proof service's existence read loads its theorem relationship in a
    # second statement; the formula payload itself keeps its established two.
    assert len(statements) == 4
    assert sum("FROM formula " in statement for statement in statements) == 1
    assert sum("FROM formula_token" in statement for statement in statements) == 1
