"""Authoring suggestions through the unchanged proof write path."""

import pytest
from sqlalchemy import select

from dem.db.models.language import Symbol
from dem.db.models.theorem import Theorem
from dem.errors import ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService, assign_selected_arguments
from dem.types import (
    AxiomStepInput,
    FormulaTypeName,
    PremiseStepInput,
    PropSubst,
    Substitution,
    SymbolMeta,
    SymbolTypeName,
    TermSubst,
    TheoremStepInput,
    Token,
)

from demlang.match import MatchResult


SEED_PHASE = "public_core"


@pytest.fixture
def authoring(fresh_seeded_session):
    session = fresh_seeded_session
    symbols = SymbolService(session)
    names = set(session.scalars(select(Symbol.name)))
    term_type = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value)
    for name in ("a", "u", "v", "w", "z", "f"):
        if name not in names:
            symbols.register(name, term_type.id, 0)
    prop_type = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
    if "φ¹" not in names:
        symbols.register("φ¹", prop_type.id, 1)
    predicate_type = symbols.get_symbol_type_by_name(SymbolTypeName.PREDICATE.value)
    symbols.register("∈", predicate_type.id, 2, notation_kind="infix", precedence=50)
    formulas, theorems, proofs = FormulaService(session), TheoremService(session), ProofService(session)
    def fid(text):
        return formulas.register(formulas.parse_text(text)[0]).id
    # Derive the same two premise rules directly from the public Hilbert schemas.
    from dem.types import MPStepInput
    for name, goal, premises, axiom_name in (
        ("argument_transport", "φ¹(y)", ["x = y", "φ¹(x)"], "hilbert_eq_subst"),
        ("argument_specialize", "φ¹(f)", ["∀ x. φ¹(x)"], "hilbert_forall_elim"),
    ):
        theorem = theorems.register(name, fid(goal), [fid(p) for p in premises])
        proof = proofs.create_proof(theorem.id)
        for slot in range(len(premises)):
            proofs.add_step(proof.id, PremiseStepInput(slot))
        subst = Substitution(term_substs=(TermSubst(symbols.get_by_name("t").id, fid("f")),)) if len(premises) == 1 else Substitution()
        step = proofs.add_step(proof.id, AxiomStepInput(AxiomService(session).get_by_name(axiom_name).id, subst))
        for slot in range(len(premises)):
            step = proofs.add_step(proof.id, MPStepInput(slot, step.ord))
        proofs.validate(proof.id)
    binder_type = symbols.get_symbol_type_by_name(SymbolTypeName.QUANT_TERM.value)
    symbols.register("{|}", binder_type.id, 1)
    return (
        FormulaService(session),
        symbols,
        TheoremService(session),
        ProofService(session),
    )


def formula(formulas, text):
    return formulas.register(formulas.parse_text(text)[0])


def tokens_for(formulas, formula_id):
    return [
        Token(symbol_id=token.symbol_id, de_bruijn_index=token.de_bruijn_index)
        for token in formulas.get_tokens(formula_id)
    ]


def open_proof(authoring, name, goal, premises):
    formulas, _, theorems, proofs = authoring
    theorem = theorems.register(
        name, formula(formulas, goal).id,
        [formula(formulas, premise).id for premise in premises],
    )
    proof = proofs.create_proof(theorem.id)
    for slot in range(len(premises)):
        proofs.add_step(proof.id, PremiseStepInput(slot))
    return proof.id


def equality_proof(authoring, tag, variable="x"):
    return open_proof(
        authoring, tag, f"w ∈ {variable}",
        [f"({{|}} z. ⊥) ∈ {variable}", "({|} z. ⊥) = w"],
    )


def test_equality_substitution_assigns_steps_in_premise_order(authoring):
    _, _, theorems, proofs = authoring
    theorem = theorems.get_by_name("argument_transport")
    proof_id = equality_proof(authoring, "eqsubst_argument_order")
    applicable = theorems.list_applicable(proof_id=proof_id, arg_step_ords=(0, 1), limit=500)
    assert theorem.id in {item.id for item, _, _ in applicable}

    def suggest(ords):
        return proofs.suggest_step(
            proof_id, kind="theorem", applied_theorem_id=theorem.id, arg_step_ords=ords,
        )

    reversed_selection = suggest((0, 1))
    assert reversed_selection["arg_slots"] == (1, 0)
    assert reversed_selection["arg_candidates"] == [[1], []]
    ordered = suggest((1, 0))
    assert ordered == {**reversed_selection, "arg_slots": (0, 1)}
    assert suggest((0,))["arg_slots"] == (1,)
    assert suggest((1,))["arg_slots"] == (0,)
    # C: the predicate on a non-bound argument still needs manual input.
    assert [item["reason"] for item in ordered["undetermined"]] == ["higher_order_pattern"]
    assert not ordered["subst"].prop_substs
    with pytest.raises(ValidationError) as caught:
        suggest((0, 0))
    assert caught.value.code == "proof.suggestion_no_match"


def test_argument_probes_do_not_bind_other_candidate_pairs():
    predicate = SymbolMeta(
        1, SymbolTypeName.PREDICATE, FormulaTypeName.PROPOSITION, FormulaTypeName.TERM, False,
    )
    variable = SymbolMeta(0, SymbolTypeName.FREE_TERM_VAR, FormulaTypeName.TERM, None, False)
    p, q, x, y, a, b, prior = [Token(symbol_id=id_) for id_ in range(1, 8)]
    meta = {
        p.symbol_id: predicate,
        q.symbol_id: predicate,
        **{item.symbol_id: variable for item in (x, y, a, b, prior)},
    }
    result = MatchResult(term_substs={prior.symbol_id: (a,)})
    assignment = assign_selected_arguments(
        [[p, x], [q, x], [q, y], [p, y]], [p, x], [[q, a], [p, b]], None, meta, result,
    )
    assert assignment == (result, (1, 3))
    assert result.term_substs == {prior.symbol_id: (a,), x.symbol_id: (a,), y.symbol_id: (b,)}


def universal_elimination_id(seeded_session, formulas):
    premise = formula(formulas, "∀ x. φ¹(x)")
    conclusion = formula(formulas, "φ¹(f)")
    return seeded_session.scalars(
        select(Theorem.id).where(
            Theorem.status == "proven",
            Theorem.conclusion_formula_id == conclusion.id,
            Theorem.premises.any(formula_id=premise.id),
        ).order_by(Theorem.id)
    ).first()


@pytest.mark.parametrize(
    ("argument", "variable"),
    [("w", "f"), ("w", "a"), pytest.param("f", "f", id="identity")],
)
def test_universal_elimination_preserves_free_variables(
    authoring, fresh_seeded_session, argument, variable,
):
    formulas, symbols, _, proofs = authoring
    theorem_id = universal_elimination_id(fresh_seeded_session, formulas)
    assert theorem_id is not None
    goal_text = f"{argument} ∈ {variable}"
    goal = formula(formulas, goal_text)
    proof_id = open_proof(
        authoring, f"forall_elimination_{argument}_{variable}", goal_text,
        [f"∀ z. z ∈ {variable}"],
    )
    suggested = proofs.suggest_step(
        proof_id, kind="theorem", applied_theorem_id=theorem_id,
        arg_step_ords=(0,), goal_tokens=tokens_for(formulas, goal.id),
    )
    assert suggested["conclusion_tokens"] == tokens_for(formulas, goal.id)
    assert suggested["arg_slots"] == (0,)
    assert suggested["arg_candidates"] == [[0]]
    subst = suggested["subst"]
    f = symbols.get_by_name("f").id
    argument_id = symbols.get_by_name(argument).id
    assert subst.term_substs[0] == TermSubst(f, formula(formulas, argument).id)
    if variable == "f" and argument != "f":
        _, alias = subst.term_substs
        body = subst.prop_substs[0]
        assert alias.source_symbol_id not in {f, argument_id, *body.formal_param_symbol_ids}
        assert alias.target_formula_id == formula(formulas, "f").id
        assert tokens_for(formulas, body.body_formula_id)[-1] == Token(symbol_id=alias.source_symbol_id)
    else:
        assert len(subst.term_substs) == 1
        assert tokens_for(formulas, subst.prop_substs[0].body_formula_id)[-1] == Token(
            symbol_id=symbols.get_by_name(variable).id,
        )
    step = proofs.add_step(
        proof_id, TheoremStepInput(suggested["applied_proof_id"], subst, (0,)),
    )
    assert step.conclusion_formula_id == goal.id
    proofs.validate(proof_id)


def test_nullary_body_preserves_free_variable(authoring, fresh_seeded_session):
    formulas, _, _, proofs = authoring
    pattern = formula(formulas, "(φ → (x = x))")
    axiom = AxiomService(fresh_seeded_session).register("nullary_clash_test", pattern.id)
    goal = formula(formulas, "((x ∈ a) → (w = w))")
    proof_id = open_proof(authoring, "nullary_clash_goal", "((x ∈ a) → (w = w))", [])
    suggested = proofs.suggest_step(
        proof_id, kind="axiom", axiom_id=axiom.id, goal_tokens=tokens_for(formulas, goal.id),
    )
    assert suggested["conclusion_tokens"] == tokens_for(formulas, goal.id)
    assert len(suggested["subst"].term_substs) == 2
    step = proofs.add_step(proof_id, AxiomStepInput(axiom.id, suggested["subst"]))
    assert step.conclusion_formula_id == goal.id


@pytest.mark.parametrize(
    ("variable", "body", "extra", "accepted"),
    [("x", "u ∈ x", False, False), ("a", "u ∈ a", False, True), ("x", "u ∈ v", True, True)],
)
def test_explicit_equality_substitution_kernel_contract(authoring, variable, body, extra, accepted):
    formulas, symbols, theorems, proofs = authoring
    theorem = theorems.get_by_name("argument_transport")
    proof_id = equality_proof(authoring, f"eqsubst_kernel_{variable}_{extra}", variable)
    suggested = proofs.suggest_step(
        proof_id, kind="theorem", applied_theorem_id=theorem.id, arg_step_ords=(1, 0),
    )

    def sym(name):
        return symbols.get_by_name(name).id

    def term(source, target):
        return TermSubst(sym(source), formula(formulas, target).id)

    subst = Substitution(
        (PropSubst(sym("φ¹"), formula(formulas, body).id, (sym("u"),)),),
        (term("x", "({|} z. ⊥)"), term("y", "w")) + ((term("v", "x"),) if extra else ()),
    )
    step_input = TheoremStepInput(suggested["applied_proof_id"], subst, (1, 0))
    if accepted:
        step = proofs.add_step(proof_id, step_input)
        assert step.conclusion_formula_id == formula(formulas, f"w ∈ {variable}").id
        proofs.validate(proof_id)
    else:
        with pytest.raises(ValidationError) as caught:
            proofs.add_step(proof_id, step_input)
        assert caught.value.code == "proof.arg_mismatch"
        expected = formula(formulas, "({|} z. ⊥) ∈ ({|} z. ⊥)")
        assert caught.value.details["expected"] == tokens_for(formulas, expected.id)
