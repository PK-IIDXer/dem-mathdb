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
from dem.types import AxiomStepInput, PredicateDefinitionInput, SymbolTypeName, Token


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
    theorem = TheoremService(session).register("integrity-use", cited.formula_id)
    proofs = ProofService(session)
    proof = proofs.create_proof(theorem.id)
    proofs.add_step(proof.id, AxiomStepInput(cited.id))
    proofs.validate(proof.id)
    return cited, unused, proof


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
    session.flush()

    # Damage only this disposable database, after verifying the citing proof.
    _damage(session, case, target_id, definition_id, witness.id, proof.id)

    def check_error(error):
        assert not isinstance(error, ValidationError)
        assert error.code == "definition.integrity"
        assert error.details["axiom_id"] == target_id
        assert error.details["definition_id"] == definition_id
        assert diagnostic in str(error)

    proofs = ProofService(session)
    if diagnostic is None or case == "U9":
        # U9 damages a definition that this proof does not cite.
        assert [a.id for a in proofs.list_used_axioms(proof.id)] == [cited.id]
    else:
        with pytest.raises(DefinitionIntegrityError) as caught:
            proofs.list_used_axioms(proof.id)
        check_error(caught.value)

    axioms = AxiomService(session)
    if case == "control":
        provable = axioms.list_theorems_provable_in_system(system.id)
        assert proof.theorem_id in {item.id for item in provable}
    elif case == "control-function_desc":
        # The verified witness is this proof itself, so it is accepted as a link.
        axioms.list_theorems_provable_in_system(system.id)
    else:
        with pytest.raises(DefinitionIntegrityError) as caught:
            axioms.list_theorems_provable_in_system(system.id)
        check_error(caught.value)
