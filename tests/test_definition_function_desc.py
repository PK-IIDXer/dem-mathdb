from __future__ import annotations

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from dem.db.models import Base
from dem.db.models.definition import Definition, DefinitionFormalParam
from dem.db.models.inference import Axiom
from dem.db.models.language import Formula, Symbol
from dem.db.seed import seed_inference_rules, seed_language
from dem.db.seeds.hilbert import seed_hilbert_core
from dem.errors import ValidationError
from dem.identity import DEFAULT_NAMESPACE_NAME
from dem.services.axiom import AxiomService
from dem.services.definition import DefinitionService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.types import (
    AxiomStepInput,
    DescriptiveFunctionDefinitionInput,
    PremiseStepInput,
    SymbolTypeName,
    Token,
)


def make_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = Session(engine)
    seed_language(session)
    seed_inference_rules(session)
    seed_hilbert_core(session)
    return session


def register_term_var(symbols: SymbolService, name: str):
    term_type = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value)
    return symbols.register(name, term_type.id, 0)


def formula_tokens(formulas: FormulaService, formula_id: int) -> list[Token]:
    return [
        Token(symbol_id=row.symbol_id, de_bruijn_index=row.de_bruijn_index)
        for row in formulas.get_tokens(formula_id)
    ]


def test_register_explicit_function_with_params_closes_over_each_one() -> None:
    """A 1-arity explicit function id(x) := x, exercising the Gen-over-params
    loop (the zero-arity test in test_phase4_definition_service.py doesn't
    reach it)."""
    with make_session() as session:
        symbols = SymbolService(session)
        formulas = FormulaService(session)
        definitions = DefinitionService(session)

        x = register_term_var(symbols, "identity_param")
        body = formulas.register([Token(symbol_id=x.id)])

        definition = definitions.register_explicit_function(
            name="identity_like",
            param_symbol_ids=(x.id,),
            body_term_formula_id=body.id,
        )

        new_symbol = definitions.get_symbol(definition.id)
        assert new_symbol.arity == 1
        assert [s.id for s in definitions.list_formal_params(definition.id)] == [x.id]
        assert definition.display_formula is not None
        assert formula_tokens(formulas, definition.display_formula.id) == [
            Token(symbol_id=symbols.get_by_role("universal_quantifier").id),
            Token(symbol_id=symbols.get_by_role("equality").id),
            Token(symbol_id=new_symbol.id),
            Token(de_bruijn_index=0),
            Token(de_bruijn_index=0),
        ]

        assert definition.kind == "function"
        assert definition.existence_uniqueness_proof_id is None


def test_register_explicit_function_rejects_duplicate_name() -> None:
    with make_session() as session:
        symbols = SymbolService(session)
        formulas = FormulaService(session)
        definitions = DefinitionService(session)

        x = symbols.register(
            "const_x_witness", symbols.get_symbol_type_by_name(SymbolTypeName.FUNCTION.value).id, 0,
        )
        body = formulas.register([Token(symbol_id=x.id)])
        first = definitions.register_explicit_function(
            name="const_x_like",
            param_symbol_ids=(),
            body_term_formula_id=body.id,
        )
        assert first.kind == "function"
        assert first.existence_uniqueness_proof_id is None

        with pytest.raises(Exception):
            definitions.register_explicit_function(
                name="const_x_like",
                param_symbol_ids=(),
                body_term_formula_id=body.id,
            )


def test_function_desc_rejects_unverified_existence_uniqueness_proof() -> None:
    with make_session() as session:
        symbols = SymbolService(session)
        formulas = FormulaService(session)
        definitions = DefinitionService(session)
        theorems = TheoremService(session)
        proofs = ProofService(session)

        value = register_term_var(symbols, "y_scratch")
        witness = register_term_var(symbols, "z_scratch")
        x = register_term_var(symbols, "x_target")
        eq = symbols.get_by_role("equality")

        phi = formulas.register(
            [Token(symbol_id=eq.id), Token(symbol_id=value.id), Token(symbol_id=x.id)]
        )
        statement_tokens = definitions.compute_existence_uniqueness_statement_tokens(
            (x.id,), value.id, witness.id, phi.id
        )
        statement = formulas.register(statement_tokens)
        theorem = theorems.register(name="unverified existence-uniqueness", conclusion_formula_id=statement.id)
        draft_proof = proofs.create_proof(theorem.id)
        # No steps added -> draft, never validated -> status stays "draft".

        with pytest.raises(ValidationError, match="must be verified"):
            definitions.register(
                DescriptiveFunctionDefinitionInput(
                    name="bad_function_desc",
                    param_symbol_ids=(x.id,),
                    value_symbol_id=value.id,
                    uniqueness_witness_symbol_id=witness.id,
                    body_formula_id=phi.id,
                    existence_uniqueness_proof_id=draft_proof.id,
                )
            )


def test_existence_uniqueness_uses_foundation_connectives_when_names_collide() -> None:
    with make_session() as session:
        symbols = SymbolService(session)
        formulas = FormulaService(session)
        definitions = DefinitionService(session)

        foundation_and = symbols.get_by_name("∧", namespace=DEFAULT_NAMESPACE_NAME)
        foundation_exists = symbols.get_by_name("∃", namespace=DEFAULT_NAMESPACE_NAME)
        local_and = symbols.register(
            "∧",
            foundation_and.symbol_type_id,
            foundation_and.arity,
            namespace="local.workspace",
        )
        local_exists = symbols.register(
            "∃",
            foundation_exists.symbol_type_id,
            foundation_exists.arity,
            namespace="local.workspace",
        )
        value = register_term_var(symbols, "y_namespace_collision")
        witness = register_term_var(symbols, "z_namespace_collision")
        target = register_term_var(symbols, "x_namespace_collision")
        eq = symbols.get_by_role("equality")
        body = formulas.register(
            [
                Token(symbol_id=eq.id),
                Token(symbol_id=value.id),
                Token(symbol_id=target.id),
            ]
        )

        tokens = definitions.compute_existence_uniqueness_statement_tokens(
            (), value.id, witness.id, body.id
        )
        symbol_ids = {token.symbol_id for token in tokens if token.symbol_id is not None}
        assert {foundation_and.id, foundation_exists.id} <= symbol_ids
        assert local_and.id not in symbol_ids
        assert local_exists.id not in symbol_ids


def test_function_desc_rejects_existence_uniqueness_proof_with_premises() -> None:
    """Conservativity requires the existence-uniqueness statement to hold
    unconditionally. A theorem that only proves it *given a premise* (even a
    trivially self-entailing one, as built here) must be rejected."""
    with make_session() as session:
        symbols = SymbolService(session)
        formulas = FormulaService(session)
        definitions = DefinitionService(session)
        theorems = TheoremService(session)
        proofs = ProofService(session)

        value = register_term_var(symbols, "y_premised")
        witness = register_term_var(symbols, "z_premised")
        x = register_term_var(symbols, "x_premised")
        eq = symbols.get_by_role("equality")

        phi = formulas.register(
            [Token(symbol_id=eq.id), Token(symbol_id=value.id), Token(symbol_id=x.id)]
        )
        statement_tokens = definitions.compute_existence_uniqueness_statement_tokens(
            (x.id,), value.id, witness.id, phi.id
        )
        statement = formulas.register(statement_tokens)

        theorem = theorems.register(
            name="premised existence-uniqueness",
            conclusion_formula_id=statement.id,
            premise_formula_ids=[statement.id],
        )
        proof = proofs.create_proof(theorem.id)
        proofs.add_step(proof.id, PremiseStepInput(0), statement.id)
        proofs.validate(proof.id)
        assert proofs.get(proof.id).status == "verified"

        with pytest.raises(ValidationError, match="no premises"):
            definitions.register(
                DescriptiveFunctionDefinitionInput(
                    name="bad_premised_function_desc",
                    param_symbol_ids=(x.id,),
                    value_symbol_id=value.id,
                    uniqueness_witness_symbol_id=witness.id,
                    body_formula_id=phi.id,
                    existence_uniqueness_proof_id=proof.id,
                )
            )


@pytest.mark.parametrize(("case", "proof_state"), [
    ("R13", "verified"),
    ("R13", "draft"),
    ("R13", "premised"),
    ("R14", "verified"),
    ("R15", "verified"),
    ("A5", "verified"),
])
def test_function_desc_checks_body_before_proof(case: str, proof_state: str) -> None:
    with make_session() as session:
        symbols = SymbolService(session)
        formulas = FormulaService(session)
        definitions = DefinitionService(session)
        proofs = ProofService(session)
        y, z, x = (register_term_var(symbols, name).id for name in ("Value", "Witness", "Extra"))
        q = symbols.register(
            "FreeCondition",
            symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value).id, 0,
        ).id
        eq = symbols.get_by_role("equality").id
        imp = symbols.get_by_role("implication").id
        params = (x,) if case == "A5" else ()
        body_ids, extra = {
            "R13": ([eq, y, x], [x]),
            "R14": ([imp, q, eq, y, y], [q]),
            "R15": ([eq, y, z], [z]),
            "A5": ([eq, y, x], []),
        }[case]
        body = formulas.register([Token(symbol_id=sid) for sid in body_ids])
        statement = formulas.register(definitions.compute_existence_uniqueness_statement_tokens(
            params, y, z, body.id,
        ))
        theorem = TheoremService(session).register(
            name="Description existence and uniqueness",
            conclusion_formula_id=statement.id,
            premise_formula_ids=[statement.id] if proof_state == "premised" else [],
        )
        proof = proofs.create_proof(theorem.id)
        if proof_state == "verified":
            # Supply the exact statement as an axiom of this local test foundation.
            # ProofService still checks the proof, including the absence of premises.
            axiom = AxiomService(session).register("Local description existence", statement.id)
            proofs.add_step(proof.id, AxiomStepInput(axiom.id))
        elif proof_state == "premised":
            proofs.add_step(proof.id, PremiseStepInput(0), statement.id)
        if proof_state != "draft":
            proofs.validate(proof.id)
            assert proofs.get(proof.id).status == "verified"

        definition_input = DescriptiveFunctionDefinitionInput(
            name="TestDescription", param_symbol_ids=params, value_symbol_id=y,
            uniqueness_witness_symbol_id=z, body_formula_id=body.id,
            existence_uniqueness_proof_id=proof.id,
        )
        if case == "A5":
            definition = definitions.register(definition_input)
            assert definition.existence_uniqueness_proof_id == proof.id
            assert [s.id for s in definitions.list_formal_params(definition.id)] == [x]
            return

        models = (Symbol, Definition, Axiom, DefinitionFormalParam, Formula)
        before = [session.scalar(select(func.count()).select_from(model)) for model in models]
        with pytest.raises(ValidationError) as error:
            definitions.register(definition_input)
        assert error.value.code == "definition.body_free_variable"
        assert error.value.details == {"symbol_ids": extra}
        assert before == [
            session.scalar(select(func.count()).select_from(model)) for model in models
        ]
