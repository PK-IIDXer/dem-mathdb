from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import Event, current_thread
from uuid import uuid4

import pytest
from sqlalchemy import Connection
from sqlalchemy.orm import sessionmaker

import dem.services.proof as proof_module
from dem.api.context import DemServices
from dem.errors import ProofValidationError, ValidationError
from dem.services.proof import ProofService, validate_proof_steps
from dem.types import (
    AxiomStepInput, GenStepInput, MPStepInput, PremiseStepInput, PropSubst,
    Substitution, Token,
)


SEED_PHASE = "public_core"
WAIT = 10


@pytest.fixture
def draft(concurrent_sessions):
    factory = concurrent_sessions
    with factory.begin() as session:
        dem = DemServices(session)
        x, y = [dem.symbols.get_by_name(name).id for name in ("x", "y")]
        eq, imp, forall = [
            dem.symbols.get_by_role(role).id
            for role in ("equality", "implication", "universal_quantifier")
        ]

        def tokens(*ids):
            return [Token(symbol_id=id_) for id_ in ids]

        premise = dem.formulas.register(tokens(eq, x, x))
        other = dem.formulas.register(tokens(eq, y, y))
        goal = dem.formulas.register([
            *tokens(forall, imp, eq),
            Token(de_bruijn_index=0), Token(de_bruijn_index=0),
            *tokens(eq, x, x),
        ])
        theorem = dem.theorems.register(
            "concurrency-" + uuid4().hex, goal.id, [premise.id],
        )
        proof = dem.proofs.create_proof(theorem.id)
        dem.proofs.add_step(proof.id, PremiseStepInput(0))
        dem.proofs.add_step(proof.id, AxiomStepInput(
            dem.axioms.get_by_name("hilbert_k").id,
            Substitution(prop_substs=tuple(
                PropSubst(dem.symbols.get_by_name(name).id, formula.id)
                for name, formula in (("φ", premise), ("ψ", other))
            )),
        ))
        dem.proofs.add_step(proof.id, MPStepInput(0, 1))
        dem.proofs.add_step(proof.id, GenStepInput(2, y))
        return factory, proof.id, premise.id


@pytest.fixture(scope="module")
def concurrent_sessions(request, seed_snapshot_factory):
    postgres = seed_snapshot_factory.postgresql
    if postgres is None:
        seed_session = request.getfixturevalue("seeded_session")
        yield sessionmaker(seed_session.get_bind(), expire_on_commit=False)
        return

    # Ordinary PostgreSQL fixtures share a worker database and isolate writes
    # by rolling back. This module commits from independent connections.
    isolated = type(postgres)(
        fingerprint=postgres.fingerprint, admin_url=postgres.admin_url,
        run_id=uuid4().hex[:8],
    )
    try:
        with isolated.session(SEED_PHASE) as seed_session:
            bind = seed_session.get_bind()
            assert isinstance(bind, Connection)
            yield sessionmaker(bind.engine, expire_on_commit=False)
    finally:
        isolated.close()


def _error(exc):
    return type(exc), str(exc), getattr(exc, "code", None), getattr(exc, "details", None)


def _recheck(service, proof_id):
    theorem = service.get(proof_id).theorem
    goal = service._tokens_for_formula(theorem.conclusion_formula_id)
    premises = [
        service._tokens_for_formula(row.formula_id)
        for row in service._theorem_premise_rows(theorem.id)
    ]
    args, props, terms = service._prefetch_step_relations(proof_id)
    steps = [
        service._build_step_data(
            step, arg_step_ords=args.get(step.ord, []),
            prop_subst=props.get(step.ord, {}), term_subst=terms.get(step.ord, {}),
        )
        for step in service.list_steps(proof_id)
    ]
    symbols = DemServices(service._session).symbols
    validate_proof_steps(
        goal_tokens=goal, premise_tokens_list=premises, steps_data=steps,
        symbol_meta=service._symbol_meta_for_step_data(goal, premises, steps),
        implication_symbol_id=symbols.get_by_role("implication").id,
        forall_symbol_id=symbols.get_by_role("universal_quantifier").id,
    )


@pytest.mark.parametrize(("first_action", "second_action"), [
    pytest.param("validate", "add", id="C1"),
    pytest.param("add", "validate", id="C2"),
    pytest.param("validate", "validate", id="C3"),
    pytest.param("add", "add", id="C4"),
    pytest.param("validate", "raw", id="C5"),
    pytest.param("raw", "validate", id="C6"),
    pytest.param("add", "raw", id="mixed"),
])
def test_concurrent_writes(draft, monkeypatch, first_action, second_action):
    factory, proof_id, premise_id = draft
    paused, release, second_ready, start_second, second_checked, first_committed = [
        Event() for _ in range(6)
    ]
    first_name = "proof-first"
    second_validation_counts = []

    def pause_first_validation(**kwargs):
        if current_thread().name.startswith(first_name):
            paused.set()
            assert release.wait(WAIT)
        else:
            second_validation_counts.append(len(kwargs["steps_data"]))
            second_checked.set()
            if first_action != "validate":
                assert first_committed.wait(WAIT)
        return validate_proof_steps(**kwargs)

    monkeypatch.setattr(proof_module, "validate_proof_steps", pause_first_validation)
    if first_action != "validate" and second_action != "validate":
        next_ord = ProofService._next_step_ord

        def pause_first_ord(service, id_):
            ord_ = next_ord(service, id_)
            if current_thread().name.startswith(first_name):
                paused.set()
                assert release.wait(WAIT)
            return ord_

        monkeypatch.setattr(ProofService, "_next_step_ord", pause_first_ord)

    def operate(action, *, first):
        with factory() as session:
            service = ProofService(session)
            if not first:
                # Keep a strong reference to the pre-lock draft in the identity map.
                cached_proof = service.get(proof_id)
                assert cached_proof.status == "draft"
                second_ready.set()
                assert start_second.wait(WAIT)
            try:
                if action == "validate":
                    service.validate(proof_id)
                    result = None
                elif action == "add":
                    result = service.add_step(proof_id, PremiseStepInput(0)).ord
                else:
                    result = service.add_raw_steps(
                        proof_id, [(PremiseStepInput(0), premise_id)],
                    )[0].ord
                if first and second_action == "validate" and action != "validate":
                    paused.set()
                    assert release.wait(WAIT)
            except ProofValidationError as exc:
                session.commit()
                return _error(exc)
            except ValidationError as exc:
                session.rollback()
                return _error(exc)
            session.commit()
            if first:
                first_committed.set()
            return result

    with (
        ThreadPoolExecutor(1, thread_name_prefix=first_name) as first_pool,
        ThreadPoolExecutor(1, thread_name_prefix="proof-second") as second_pool,
    ):
        second = second_pool.submit(operate, second_action, first=False)
        try:
            assert second_ready.wait(WAIT)
            first = first_pool.submit(operate, first_action, first=True)
            assert paused.wait(WAIT)
            start_second.set()
            if first_action != "validate" and second_action == "validate":
                # If validation reads before the append commits, keep that
                # stale input until the writer has committed.
                second_checked.wait(1)
            else:
                try:
                    second.result(timeout=1)
                except TimeoutError:
                    pass
        finally:
            start_second.set()
            release.set()
        first_result = first.result(timeout=WAIT)
        second_result = second.result(timeout=WAIT)

    with factory() as session:
        service = ProofService(session)
        proof = service.get(proof_id)
        if proof.status == "verified":
            _recheck(service, proof_id)
        steps = service.list_steps(proof_id)
        if first_action == "validate":
            assert first_result is None
            assert proof.status == "verified"
            assert proof.theorem.status == "proven"
            assert len(steps) == 4
            assert second_validation_counts == []
            if second_action == "validate":
                assert second_result is None
            else:
                with pytest.raises(ValidationError) as rejected:
                    if second_action == "add":
                        service.add_step(proof_id, PremiseStepInput(0))
                    else:
                        service.add_raw_steps(proof_id, [(PremiseStepInput(0), premise_id)])
                assert second_result == _error(rejected.value)
        elif second_action == "validate":
            assert first_result == 4
            assert proof.status == "rejected"
            assert proof.theorem.status != "proven"
            assert len(steps) == 5
            assert second_validation_counts == [5]
            with pytest.raises(ProofValidationError) as rejected:
                _recheck(service, proof_id)
            assert second_result == _error(rejected.value)
        else:
            assert (first_result, second_result) == (4, 5)
            assert proof.status == "draft"
            assert [step.ord for step in steps] == list(range(6))
            assert [step.premise_ord for step in steps[-2:]] == [0, 0]
