"""Corrupt stored links must never silently remove a proof dependency."""

import pytest
from sqlalchemy import select, text

from dem.db.models import Axiom
from dem.db.seed import seed_inference_rules, seed_language
from dem.errors import DefinitionIntegrityError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.definition import DefinitionService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.services.used_axioms import used_axiom_ids_for_dependencies, used_axiom_ids_for_proof
from dem.types import (
    AxiomStepInput,
    PredicateDefinitionInput,
    SymbolTypeName,
    TheoremStepInput,
    Token,
)


@pytest.fixture
def session(pg_empty_session):
    seed_language(pg_empty_session)
    seed_inference_rules(pg_empty_session)
    return pg_empty_session


def _definition_rows(session):
    """Two defining axioms, only the first cited by a verified proof."""
    symbols = SymbolService(session)
    term = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value)
    x = symbols.register("integrity-x", term.id, 0)
    eq = symbols.get_by_role("equality")
    body = FormulaService(session).register(
        [Token(symbol_id=i) for i in (eq.id, x.id, x.id)]
    )

    def define(name):
        definition = DefinitionService(session).register(
            PredicateDefinitionInput(name, (x.id,), body.id)
        )
        return session.scalars(select(Axiom).where(Axiom.definition_id == definition.id)).one()

    cited = define("integrity-cited")
    unused = define("integrity-unused")
    proof = _verified_proof(session, "integrity-use", cited.formula_id, AxiomStepInput(cited.id))
    return cited, unused, proof


def _verified_proof(session, name, formula_id, step):
    theorem = TheoremService(session).register(name, formula_id)
    proofs = ProofService(session)
    proof = proofs.create_proof(theorem.id)
    proofs.add_step(proof.id, step)
    proofs.validate(proof.id)
    return proof


def _damage(session, case, axiom_id, definition_id, witness_id, used_proof_id):
    """Corrupt the rolled-back database, removing only what the case needs."""
    def execute(sql):
        session.execute(text(sql), {
            "a": axiom_id, "d": definition_id, "p": witness_id, "v": used_proof_id,
        })

    def drop_trigger(name, table):
        execute(f"DROP TRIGGER IF EXISTS {name} ON {table}")

    def drop_constraint(table, name):
        execute(f"ALTER TABLE {table} DROP CONSTRAINT {name}")

    # PostgreSQL refuses DDL while a deferred constraint trigger is pending.
    execute("SET CONSTRAINTS ALL IMMEDIATE")
    if case in ("U2", "U3", "U4", "U5", "U6", "U7-draft", "U7-rejected", "U9",
                "control-function_desc"):
        drop_trigger("definition_semantics_immutable_update", "definition")
    if case in ("U2", "U6", "U7-draft", "U7-rejected"):
        execute("UPDATE definition SET kind = 'function_desc', "
                "existence_uniqueness_proof_id = :p WHERE id = :d")
    if case in ("U2", "U3", "U9"):
        drop_trigger("definition_no_delete_referenced", "definition")
        drop_constraint("axiom", "fk_axiom_definition_id_definition")
        execute("DELETE FROM definition WHERE id = :d")
    elif case in ("U4", "U5"):
        drop_constraint("definition", "ck_definition_function_desc_requires_proof")
        if case == "U4":
            execute("UPDATE definition SET kind = 'function_desc' WHERE id = :d")
        else:
            execute("UPDATE definition SET existence_uniqueness_proof_id = :p WHERE id = :d")
    elif case == "U6":
        drop_constraint("definition", "fk_definition_existence_uniqueness_proof_id_proof")
        execute("DELETE FROM proof WHERE id = :p")
    elif case == "U7-rejected":
        execute("UPDATE proof SET status = 'rejected' WHERE id = :p")
    elif case == "U8":
        drop_trigger("axiom_definition_immutable_update", "axiom")
        drop_constraint("axiom", "ck_axiom_origin_definition_consistency")
        execute("UPDATE axiom SET origin_kind = 'primitive' WHERE id = :a")
    elif case == "control-function_desc":
        execute("UPDATE definition SET kind = 'function_desc', "
                "existence_uniqueness_proof_id = :v WHERE id = :d")


@pytest.mark.parametrize(("case", "diagnostic"), [
    ("U2", "which does not exist"),
    ("U3", "which does not exist"),
    ("U4", "has no existence/uniqueness proof"),
    ("U5", "of kind 'predicate'"),
    ("U6", "does not exist"),
    ("U7-draft", "is 'draft', not verified"),
    ("U7-rejected", "is 'rejected', not verified"),
    ("U8", "but origin_kind 'primitive'"),
    ("U9", "which does not exist"),
    ("control", None),
    ("control-function_desc", None),
])
def test_corrupt_definition_dependencies(session, case, diagnostic):
    cited, unused, proof = _definition_rows(session)
    system = AxiomService(session).register_system("reader")
    target = unused if case == "U9" else cited
    target_id, definition_id = target.id, target.definition_id
    theorem = TheoremService(session).register("justification", unused.formula_id)
    witness = ProofService(session).create_proof(theorem.id)
    independent = _verified_proof(
        session, "independent-justification", unused.formula_id, AxiomStepInput(unused.id)
    )
    session.flush()

    # Damage only this disposable database, after verifying the citing proof.
    _damage(session, case, target_id, definition_id, witness.id, independent.id)

    def check_error(error):
        assert not isinstance(error, ValidationError)
        assert error.code == "definition.integrity"
        assert error.details["axiom_id"] == target_id
        assert error.details["definition_id"] == definition_id
        assert diagnostic in str(error)

    proofs = ProofService(session)
    if diagnostic is None or case == "U9":
        # U9 damages a definition that this proof does not cite.
        expected = [cited.id, unused.id] if case == "control-function_desc" else [cited.id]
        assert [a.id for a in proofs.list_used_axioms(proof.id)] == expected
    else:
        with pytest.raises(DefinitionIntegrityError) as caught:
            proofs.list_used_axioms(proof.id)
        check_error(caught.value)

    axioms = AxiomService(session)
    if case in ("control", "control-function_desc"):
        provable = axioms.list_theorems_provable_in_system(system.id)
        assert proof.theorem_id in {item.id for item in provable}
    else:
        with pytest.raises(DefinitionIntegrityError) as caught:
            axioms.list_theorems_provable_in_system(system.id)
        check_error(caught.value)


def _link_justifications(session, links):
    """Make each defining axiom rest on the given proof, bypassing the services."""
    session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
    session.execute(text("DROP TRIGGER definition_semantics_immutable_update ON definition"))
    for axiom, justification in links:
        session.execute(
            text("UPDATE definition SET kind = 'function_desc', "
                 "existence_uniqueness_proof_id = :p WHERE id = :d"),
            {"p": justification.id, "d": axiom.definition_id},
        )


@pytest.mark.parametrize(
    "case", ["direct", "via-lemma", "via-definition", "unreached", "nested-control"]
)
def test_justification_cycles(session, case):
    # V cites `cited`, W cites `unused`, L applies V and X cites a primitive axiom.
    cited, unused, v = _definition_rows(session)
    w = _verified_proof(session, "cycle-w", unused.formula_id, AxiomStepInput(unused.id))
    lemma = _verified_proof(session, "cycle-l", cited.formula_id, TheoremStepInput(v.id))
    symbols = SymbolService(session)
    x = symbols.get_by_name("integrity-x")
    equality = symbols.get_by_role("equality")
    body = FormulaService(session).register(
        [Token(symbol_id=i) for i in (equality.id, x.id, x.id)]
    )
    axioms = AxiomService(session)
    primitive = axioms.register("integrity-primitive", body.id)
    x_proof = _verified_proof(session, "cycle-x", body.id, AxiomStepInput(primitive.id))
    empty = axioms.register_system("reader")
    with_primitive = axioms.register_system("reader-with-primitive")
    axioms.add_to_system(with_primitive.id, primitive.id)

    links, rejected_read, rejected_bulk = {
        "direct": ([(cited, v)], (cited, v), (cited, v)),
        "via-lemma": ([(cited, lemma)], (cited, lemma), (cited, lemma)),
        "via-definition": ([(cited, w), (unused, v)], (cited, w), (cited, w)),
        "unreached": ([(unused, w)], None, (unused, w)),
        "nested-control": ([(cited, w), (unused, x_proof)], None, None),
    }[case]
    _link_justifications(session, links)

    def check_rejected(call, axiom, justification):
        with pytest.raises(DefinitionIntegrityError) as caught:
            call()
        error = caught.value
        assert not isinstance(error, ValidationError)
        assert error.code == "definition.integrity"
        assert error.details["axiom_id"] == axiom.id
        assert error.details["definition_id"] == axiom.definition_id
        assert error.details["proof_id"] == justification.id
        assert "depends on that defining axiom" in str(error)

    proofs = ProofService(session)
    if rejected_read is None:
        used = [a.id for a in proofs.list_used_axioms(v.id)]
        if case == "unreached":
            assert used == [cited.id]
        else:
            assert set(used) == {cited.id, unused.id, primitive.id}
    else:
        def read():
            return proofs.list_used_axioms(v.id)

        check_rejected(read, *rejected_read)
        check_rejected(read, *rejected_read)  # a rejected closure is never cached
        check_rejected(
            lambda: used_axiom_ids_for_dependencies(
                session, direct_axiom_ids=[cited.id], applied_proof_ids=[]
            ),
            *rejected_read,
        )
    if case == "via-lemma":
        check_rejected(
            lambda: used_axiom_ids_for_proof(
                session, v.id, known={lemma.id: frozenset({cited.id})}
            ),
            *rejected_read,
        )

    def listed(system):
        return {item.id for item in axioms.list_theorems_provable_in_system(system.id)}

    if rejected_bulk is None:
        assert v.theorem_id not in listed(empty)
        assert v.theorem_id in listed(with_primitive)
    else:
        check_rejected(lambda: listed(empty), *rejected_bulk)
