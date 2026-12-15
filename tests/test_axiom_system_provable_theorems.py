"""Axiom-system-relative theorem queries on the public seed."""

from sqlalchemy.orm import Session

from dem.db.seed_labels import seed_axiom_system_name
from dem.services.axiom import AxiomService
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService
from dem.types import AxiomStepInput


def _prove_axiom(session: Session, axiom_name: str, theorem_name: str):
    axioms = AxiomService(session)
    theorems = TheoremService(session)
    proofs = ProofService(session)
    axiom = axioms.get_by_name(axiom_name)
    theorem = theorems.register(theorem_name, axiom.formula_id)
    proof = proofs.create_proof(theorem.id)
    proofs.add_step(proof.id, AxiomStepInput(axiom.id), axiom.formula_id)
    proofs.validate(proof.id)
    return theorem, proof


def test_public_systems_distinguish_core_from_classical_axioms(
    seeded_session: Session,
) -> None:
    axioms = AxiomService(seeded_session)
    proofs = ProofService(seeded_session)
    core = axioms.get_system_by_name(seed_axiom_system_name("hilbert_core"))
    classical = axioms.get_system_by_name(seed_axiom_system_name("hilbert_classical"))

    core_theorem, core_proof = _prove_axiom(
        seeded_session, "hilbert_k", "test_core_axiom_instance"
    )
    classical_theorem, classical_proof = _prove_axiom(
        seeded_session, "hilbert_peirce", "test_classical_axiom_instance"
    )

    assert proofs.is_valid_in_system(core_proof.id, core.id)
    assert proofs.is_valid_in_system(core_proof.id, classical.id)
    assert not proofs.is_valid_in_system(classical_proof.id, core.id)
    assert proofs.is_valid_in_system(classical_proof.id, classical.id)

    assert [row.id for row in axioms.list_theorems_provable_in_system(core.id)] == [
        core_theorem.id
    ]
    assert {
        row.id for row in axioms.list_theorems_provable_in_system(classical.id)
    } == {core_theorem.id, classical_theorem.id}


def test_matches_is_valid_in_system_for_every_system(ported_session: Session) -> None:
    service = AxiomService(ported_session)
    proofs = ProofService(ported_session)
    systems = service.list_systems()
    assert len(systems) >= 2

    verified = list(
        ported_session.execute(select(Proof.id, Proof.theorem_id).where(Proof.status == "verified"))
    )
    distinct_results = set()
    for system in systems:
        expected = sorted(
            {
                theorem_id
                for proof_id, theorem_id in verified
                if proofs.is_valid_in_system(proof_id, system.id)
            }
        )
        actual = [theorem.id for theorem in service.list_theorems_provable_in_system(system.id)]
        assert actual == expected, system.name
        distinct_results.add(tuple(actual))
    # The comparison is only meaningful if systems actually differ.
    assert len(distinct_results) >= 2


def test_lists_theorems_whose_proofs_cite_defining_axioms_outside_the_system(
    ported_session: Session,
) -> None:
    """The listed theorems really do rely on dropping defining axioms.

    Without this the agreement above could hold vacuously, on a snapshot where
    no proof cites a definition the system does not list.
    """
    service = AxiomService(ported_session)
    proofs = ProofService(ported_session)
    system = service.list_systems()[0]
    # Ensure the free-definition path is exercised even when a public package
    # has not used its abbreviations in any of its introductory proofs.
    from dem.api import DemServices
    from dem.types import LogicalDefinitionInput, Token
    dem = DemServices(ported_session)
    phi = dem.symbols.get_by_name("φ")
    implication = dem.symbols.get_by_role("implication")
    body = dem.formulas.register([Token(implication.id), Token(phi.id), Token(phi.id)])
    definition = dem.definitions.register(LogicalDefinitionInput(
        name="dependency_free_wrapper", param_symbol_ids=(phi.id,), body_formula_id=body.id,
    ))
    defining_axiom = dem.definitions.get_axiom(definition.id)
    theorem = dem.theorems.register("dependency_foreign_definition", defining_axiom.formula_id)
    proof = proofs.create_proof(theorem.id)
    proofs.add_step(proof.id, AxiomStepInput(defining_axiom.id))
    proofs.validate(proof.id)
    members = {axiom.id for axiom in service.list_system_members(system.id)}
    listed = {theorem.id for theorem in service.list_theorems_provable_in_system(system.id)}
    assert listed

    citing_a_foreign_definition = [
        theorem_id
        for proof_id, theorem_id in ported_session.execute(
            select(Proof.id, Proof.theorem_id).where(Proof.status == "verified")
        )
        if theorem_id in listed
        and any(
            axiom.definition_id is not None and axiom.id not in members
            for axiom in proofs.list_used_axioms(proof_id)
        )
    ]
    assert citing_a_foreign_definition


def test_query_count_does_not_grow_with_shared_lemmas(ported_session: Session) -> None:
    from dem.api import DemServices
    from dem.types import PremiseStepInput, TheoremStepInput, Token
    dem = DemServices(ported_session)
    phi = dem.symbols.get_by_name("φ")
    proposition = dem.formulas.register([Token(phi.id)])
    shared = []
    for index in range(10):
        theorem = dem.theorems.register(f"query_shared_{index}", proposition.id, [proposition.id])
        proof = dem.proofs.create_proof(theorem.id)
        dem.proofs.add_step(proof.id, PremiseStepInput(0))
        dem.proofs.validate(proof.id)
        shared.append(proof)
    # Cross the 500-parent selectin-load boundary as well as sharing ten lemmas.
    for index in range(510):
        theorem = dem.theorems.register(f"query_caller_{index}", proposition.id, [proposition.id])
        proof = dem.proofs.create_proof(theorem.id)
        dem.proofs.add_step(proof.id, PremiseStepInput(0))
        dem.proofs.add_step(proof.id, TheoremStepInput(shared[index % len(shared)].id, arg_step_ords=(0,)))
        dem.proofs.validate(proof.id)
    verified_ids = set(
        ported_session.scalars(select(Proof.id).where(Proof.status == "verified"))
    )
    citations = Counter(
        applied_proof_id
        for proof_id, applied_proof_id in ported_session.execute(
            select(ProofStep.proof_id, ProofStep.applied_proof_id)
            .where(ProofStep.step_kind == "theorem")
            .distinct()
        )
        if proof_id in verified_ids
    )
    shared_lemmas = [proof_id for proof_id, count in citations.items() if count >= 2]
    # Enough sharing that per-proof re-traversal would issue far more queries.
    assert len(shared_lemmas) >= 10

    service = AxiomService(ported_session)
    systems = service.list_systems()
    statements: list[tuple[str, int]] = []

    def record(conn, cursor, statement, parameters, context, executemany) -> None:  # noqa: ANN001
        statements.append((statement, len(parameters)))

    engine = ported_session.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        for system in systems:
            statements.clear()
            theorems = service.list_theorems_provable_in_system(system.id)
            # SQLAlchemy loads Theorem.tags in batches of 500 parent IDs.
            # Keep the original dependency-query budget, accounting for the
            # extra tag batches explicitly when the full corpus exceeds 500.
            tag_queries = [
                (statement, count) for statement, count in statements
                if "JOIN theorem_tag" in statement or "FROM theorem_tag" in statement
            ]
            expected_batches = [
                min(500, len(theorems) - offset)
                for offset in range(0, len(theorems), 500)
            ]
            assert [count for _, count in tag_queries] == expected_batches, statements
            assert len(statements) - len(tag_queries) <= 5, (system.name, statements)
            assert sum("FROM proof_step" in statement for statement, _ in statements) == 1
    finally:
        event.remove(engine, "before_cursor_execute", record)



from collections import Counter
from sqlalchemy import event, select
from dem.db.models.theorem import Proof, ProofStep
import pytest

@pytest.fixture
def ported_session(seed_snapshot_factory):
    import os
    with seed_snapshot_factory.session("public_zfc", os.environ.get("DEM_TEST_DATABASE", "sqlite")) as session:
        yield session

def test_counts_the_axioms_behind_a_descriptive_symbol(ported_session) -> None:
    """Definitional axioms are free; their checked justification's axioms are not."""
    from dem.api import DemServices
    from dem.types import DescriptiveFunctionDefinitionInput, Token
    dem = DemServices(ported_session)
    x, y = (dem.symbols.get_by_name(n) for n in ("x", "y"))
    equality = dem.symbols.get_by_role("equality")
    body = dem.formulas.register([Token(equality.id), Token(x.id), Token(x.id)])
    statement = dem.definitions.compute_existence_uniqueness_statement_tokens((), x.id, y.id, body.id)
    witnessed = dem.formulas.register(statement)
    witness_axiom = dem.axioms.register("dependency_witness_axiom", witnessed.id)
    existence_theorem = dem.theorems.register("dependency_witness_exists", witnessed.id)
    existence_proof = dem.proofs.create_proof(existence_theorem.id)
    dem.proofs.add_step(existence_proof.id, AxiomStepInput(witness_axiom.id))
    dem.proofs.validate(existence_proof.id)
    definition = dem.definitions.register(DescriptiveFunctionDefinitionInput(
        name="dependency_description", param_symbol_ids=(), value_symbol_id=x.id,
        uniqueness_witness_symbol_id=y.id, body_formula_id=body.id,
        existence_uniqueness_proof_id=existence_proof.id,
    ))
    defining_axiom = dem.definitions.get_axiom(definition.id)
    theorem = dem.theorems.register("dependency_uses_description", defining_axiom.formula_id)
    proof = dem.proofs.create_proof(theorem.id)
    dem.proofs.add_step(proof.id, AxiomStepInput(defining_axiom.id))
    dem.proofs.validate(proof.id)
    assert {a.id for a in dem.proofs.list_used_axioms(proof.id)} == {witness_axiom.id, defining_axiom.id}
    without_witness = dem.axioms.register_system("dependency_without_witness")
    dem.axioms.add_to_system(without_witness.id, defining_axiom.id)
    with_witness = dem.axioms.register_system("dependency_with_witness")
    dem.axioms.add_to_system(with_witness.id, witness_axiom.id)
    assert dem.proofs.is_valid_in_system(proof.id, without_witness.id) is False
    assert theorem.id not in {t.id for t in dem.axioms.list_theorems_provable_in_system(without_witness.id)}
    assert existence_theorem.id not in {t.id for t in dem.axioms.list_theorems_provable_in_system(without_witness.id)}
    assert dem.proofs.is_valid_in_system(proof.id, with_witness.id) is True
    listed = {t.id for t in dem.axioms.list_theorems_provable_in_system(with_witness.id)}
    assert {theorem.id, existence_theorem.id} <= listed
