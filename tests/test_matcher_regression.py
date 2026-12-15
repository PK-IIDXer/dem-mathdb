from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models.inference import Axiom
from dem.db.models.language import FormulaToken
from dem.db.models.theorem import (
    Proof,
    ProofStep,
    ProofStepArg,
    ProofStepSubstProp,
    ProofStepSubstPropParam,
    ProofStepSubstTerm,
    TheoremPremise,
)
from dem.services.formula import FormulaService
from dem.services.proof import _materialize_miller_body
from dem.types import Token
from demlang.match import match_formulas


SEED_PHASE = "public_rationals"


def test_matcher_recovers_recorded_substitutions(
    seeded_session: Session,
) -> None:
    formula_tokens: dict[int, list[Token]] = defaultdict(list)
    symbol_ids: set[int] = set()
    rows = seeded_session.execute(
        select(
            FormulaToken.formula_id,
            FormulaToken.symbol_id,
            FormulaToken.de_bruijn_index,
        )
        .order_by(FormulaToken.formula_id, FormulaToken.position)
        .execution_options(yield_per=10_000)
    )
    for formula_id, symbol_id, de_bruijn_index in rows:
        formula_tokens[formula_id].append(
            Token(symbol_id=symbol_id)
            if symbol_id is not None
            else Token(de_bruijn_index=de_bruijn_index)
        )
        if symbol_id is not None:
            symbol_ids.add(symbol_id)
    formula_service = FormulaService(seeded_session)
    symbol_meta = formula_service._load_symbol_meta(
        [Token(symbol_id=symbol_id) for symbol_id in symbol_ids]
    )
    proofs = {row.id: row for row in seeded_session.scalars(select(Proof))}
    axioms = {row.id: row for row in seeded_session.scalars(select(Axiom))}
    steps = {
        (row.proof_id, row.ord): row
        for row in seeded_session.scalars(select(ProofStep))
    }

    premises: dict[int, list[int]] = defaultdict(list)
    for row in seeded_session.scalars(
        select(TheoremPremise).order_by(
            TheoremPremise.theorem_id, TheoremPremise.ord
        )
    ):
        premises[row.theorem_id].append(row.formula_id)
    arguments: dict[tuple[int, int], list[int]] = defaultdict(list)
    for row in seeded_session.scalars(
        select(ProofStepArg).order_by(
            ProofStepArg.proof_id, ProofStepArg.step_ord, ProofStepArg.arg_ord
        )
    ):
        arguments[(row.proof_id, row.step_ord)].append(row.referenced_step_ord)

    recorded_terms: dict[tuple[int, int], dict[int, list[Token]]] = defaultdict(dict)
    for row in seeded_session.scalars(select(ProofStepSubstTerm)):
        recorded_terms[(row.proof_id, row.step_ord)][row.source_symbol_id] = (
            formula_tokens[row.target_formula_id]
        )
    recorded_props: dict[tuple[int, int], dict[int, int]] = defaultdict(dict)
    for row in seeded_session.scalars(select(ProofStepSubstProp)):
        recorded_props[(row.proof_id, row.step_ord)][row.source_symbol_id] = (
            row.body_formula_id
        )
    formal_params: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    for row in seeded_session.scalars(
        select(ProofStepSubstPropParam).order_by(ProofStepSubstPropParam.ord)
    ):
        formal_params[(row.proof_id, row.step_ord, row.source_symbol_id)].append(
            row.formal_param_symbol_id
        )

    totals = defaultdict(int)
    recovered = defaultdict(int)
    miller_axiom_total = 0
    miller_axiom_recovered = 0
    goal_free_totals = defaultdict(int)
    goal_free_recovered = defaultdict(int)
    matched_steps = 0
    for key, step in steps.items():
        if step.step_kind not in {"axiom", "theorem"}:
            continue
        if step.step_kind == "axiom":
            premise_patterns: list[list[Token]] = []
            conclusion_pattern = formula_tokens[axioms[step.axiom_id].formula_id]
        else:
            applied = proofs[step.applied_proof_id]
            premise_patterns = [
                formula_tokens[formula_id]
                for formula_id in premises[applied.theorem_id]
            ]
            conclusion_pattern = formula_tokens[
                applied.theorem.conclusion_formula_id
            ]
        constraints = [
            (
                pattern,
                formula_tokens[
                    steps[(step.proof_id, argument_ord)].conclusion_formula_id
                ],
            )
            for pattern, argument_ord in zip(premise_patterns, arguments[key])
        ]
        goal_free_result = match_formulas(constraints, symbol_meta)
        if step.step_kind == "theorem" and goal_free_result is not None:
            goal_free_totals["theorem"] += len(recorded_terms[key]) + len(recorded_props[key])
            for source_id, expected in recorded_terms[key].items():
                goal_free_recovered["theorem"] += (
                    list(goal_free_result.term_substs.get(source_id, ())) == expected
                )
            for source_id, formula_id in recorded_props[key].items():
                binding = goal_free_result.prop_substs.get(source_id)
                params = formal_params[(step.proof_id, step.ord, source_id)]
                if binding is None:
                    continue
                try:
                    actual = (
                        _materialize_miller_body(binding, params[0], symbol_meta)
                        if params
                        else list(binding.body_tokens)
                    )
                except ValueError:
                    continue
                goal_free_recovered["theorem"] += actual == formula_tokens[formula_id]

        constraints.append(
            (conclusion_pattern, formula_tokens[step.conclusion_formula_id])
        )
        result = match_formulas(constraints, symbol_meta)
        assert result is not None, key
        matched_steps += 1

        kind = step.step_kind
        is_eq_subst_axiom = (
            kind == "axiom" and axioms[step.axiom_id].name == "等号代入公理"
        )
        step_total = len(recorded_terms[key]) + len(recorded_props[key])
        step_recovered = 0
        totals[kind] += step_total
        for source_id, expected in recorded_terms[key].items():
            matched = int(list(result.term_substs.get(source_id, ())) == expected)
            recovered[kind] += matched
            step_recovered += matched
        for source_id, formula_id in recorded_props[key].items():
            binding = result.prop_substs.get(source_id)
            params = formal_params[(step.proof_id, step.ord, source_id)]
            if binding is None:
                continue
            try:
                actual = (
                    _materialize_miller_body(binding, params[0], symbol_meta)
                    if params
                    else list(binding.body_tokens)
                )
            except ValueError:
                continue
            matched = int(actual == formula_tokens[formula_id])
            recovered[kind] += matched
            step_recovered += matched
        if kind == "axiom" and not is_eq_subst_axiom:
            miller_axiom_total += step_total
            miller_axiom_recovered += step_recovered

    assert matched_steps > 5_000
    # public_rationals rewrites heavily via direct 等号代入公理 applications on compound
    # terms where higher-order φ¹(compound_term) is legitimately non-Miller; pin both
    # the overall rate (~80.7%) and the non-eq_subst Miller axiom rate (~99.55%).
    assert recovered["axiom"] / totals["axiom"] >= 0.80
    assert miller_axiom_total > 10_000
    assert miller_axiom_recovered / miller_axiom_total >= 0.99
    assert recovered["theorem"] / totals["theorem"] >= 0.94
    assert goal_free_totals["theorem"] > 0
    goal_free_rate = goal_free_recovered["theorem"] / goal_free_totals["theorem"]
    print(f"goal-free theorem substitution recovery: {goal_free_rate:.4%}")
    assert goal_free_rate >= 0.85
