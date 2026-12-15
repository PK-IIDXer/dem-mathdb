"""Bulk step display preserves detail and bounds queries on the full corpus."""

from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from dem.api import DemServices
from dem.db.models.theorem import ProofStep
from webapi.routers.proofs import _step_detail, list_proof_steps

SEED_PHASE = "public_rationals"


def test_largest_proof_matches_single_reads_with_bounded_queries(seeded_session):
    proof_id = seeded_session.scalar(
        select(ProofStep.proof_id).group_by(ProofStep.proof_id)
        .order_by(func.count().desc()).limit(1)
    )
    engine = seeded_session.get_bind()
    statements = []

    def count_query(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    # A fresh session prevents an identity-map cache from hiding lazy queries.
    with Session(engine) as session:
        dem = DemServices(session)
        event.listen(engine, "before_cursor_execute", count_query)
        try:
            actual = list_proof_steps(proof_id, dem)
        finally:
            event.remove(engine, "before_cursor_execute", count_query)
        assert len(statements) <= 10, len(statements)
        assert actual
        expected = [_step_detail(dem, step) for step in dem.proofs.list_steps(proof_id)]
        assert actual == expected
        assert any(step.arg_step_ords for step in actual)
        assert any(step.term_substs for step in actual)
        assert any(sub.formal_param_symbol_ids for step in actual for sub in step.prop_substs)
        for step in actual:
            assert [item.source_symbol_id for item in step.term_substs] == sorted(
                item.source_symbol_id for item in step.term_substs
            )
            assert [item.source_symbol_id for item in step.prop_substs] == sorted(
                item.source_symbol_id for item in step.prop_substs
            )
        print(f"Largest proof: {len(actual)} steps, {len(statements)} queries")
