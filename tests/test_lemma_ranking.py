from __future__ import annotations

from collections import defaultdict, deque
from hashlib import sha256
from statistics import median

from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from beta_fixture import base_phase
from dem.db.models.language import FormulaToken
from dem.db.models.theorem import Proof, ProofStep, ProofStepArg, Theorem, TheoremPremise
from dem.db.seeds.public_catalog import PACKAGE_ENTITIES
from dem.services.formula import FormulaService
from dem.services.theorem import LemmaCandidate, TheoremService, rank_lemma_candidates
from dem.types import FormulaTypeName, SymbolMeta, SymbolTypeName, Token


SEED_PHASE = base_phase()
_SAMPLE_MODULUS = 1_000_000
# 35% of the public corpus's theorem steps yields >2,000 stably sampled steps.
_SAMPLE_CUTOFF = 350_000


def _stable_sample_key(theorem_public_id: str, step_ord: int) -> str:
    return f"{theorem_public_id}:{step_ord}"


def _is_stably_sampled(theorem_public_id: str, step_ord: int) -> bool:
    digest = sha256(
        _stable_sample_key(theorem_public_id, step_ord).encode("utf-8")
    ).hexdigest()
    return int(digest, 16) % _SAMPLE_MODULUS < _SAMPLE_CUTOFF


def _tokens_by_formula(session) -> dict[int, tuple[Token, ...]]:
    result: dict[int, list[Token]] = defaultdict(list)
    for formula_id, symbol_id, de_bruijn_index in session.execute(
        select(
            FormulaToken.formula_id,
            FormulaToken.symbol_id,
            FormulaToken.de_bruijn_index,
        ).order_by(FormulaToken.formula_id, FormulaToken.position)
    ):
        result[formula_id].append(
            Token(symbol_id=symbol_id)
            if symbol_id is not None
            else Token(de_bruijn_index=de_bruijn_index)
        )
    return {formula_id: tuple(tokens) for formula_id, tokens in result.items()}


def _lemma_candidates(session, tokens_by_formula):
    verified = select(Proof.id).where(
        Proof.theorem_id == Theorem.id, Proof.status == "verified"
    ).exists()
    theorems = list(
        session.scalars(
            select(Theorem)
            .where(Theorem.status == "proven", verified)
            .order_by(Theorem.id)
        )
    )
    theorem_ids = [theorem.id for theorem in theorems]
    premise_ids: dict[int, list[int]] = defaultdict(list)
    for theorem_id, formula_id in session.execute(
        select(TheoremPremise.theorem_id, TheoremPremise.formula_id)
        .where(TheoremPremise.theorem_id.in_(theorem_ids))
        .order_by(TheoremPremise.theorem_id, TheoremPremise.ord)
    ):
        premise_ids[theorem_id].append(formula_id)
    usage = dict(
        session.execute(
            select(Proof.theorem_id, func.count())
            .join(ProofStep, ProofStep.applied_proof_id == Proof.id)
            .where(Proof.theorem_id.in_(theorem_ids))
            .group_by(Proof.theorem_id)
        ).all()
    )
    symbol_ids = {
        token.symbol_id
        for tokens in tokens_by_formula.values()
        for token in tokens
        if token.symbol_id is not None
    }
    symbol_meta = FormulaService(session)._load_symbol_meta(
        [Token(symbol_id=symbol_id) for symbol_id in symbol_ids]
    )
    candidates = []
    for theorem in theorems:
        conclusion = tokens_by_formula[theorem.conclusion_formula_id]
        head = conclusion[0]
        candidates.append(
            LemmaCandidate(
                theorem_id=theorem.id,
                conclusion_tokens=conclusion,
                premise_tokens=tuple(
                    tokens_by_formula[formula_id]
                    for formula_id in premise_ids.get(theorem.id, [])
                ),
                usage_count=usage.get(theorem.id, 0),
                namespace_id=theorem.namespace_id,
                is_schematic=bool(
                    head.symbol_id is not None
                    and symbol_meta[head.symbol_id].symbol_type_name
                    == SymbolTypeName.FREE_PROP_VAR
                ),
            )
        )
    return candidates, symbol_meta


def _metrics(ranks: list[int | None], candidate_counts: list[int]) -> dict[str, float | int]:
    total = len(ranks)
    return {
        "steps": total,
        "top1": sum(rank is not None and rank <= 1 for rank in ranks) / total,
        "top5": sum(rank is not None and rank <= 5 for rank in ranks) / total,
        "top20": sum(rank is not None and rank <= 20 for rank in ranks) / total,
        "median_candidates": median(candidate_counts),
        "miss_rate": sum(rank is None for rank in ranks) / total,
    }


def _measure_lemma_ranking(session):
    """Measure the stable hash sample after one corpus load."""
    tokens_by_formula = _tokens_by_formula(session)
    candidates, symbol_meta = _lemma_candidates(session, tokens_by_formula)
    proof_namespaces = dict(
        session.execute(
            select(Proof.id, Theorem.namespace_id).join(
                Theorem, Theorem.id == Proof.theorem_id
            )
        ).all()
    )
    shared_namespace_ids = TheoremService(session)._shared_namespace_ids()
    assert shared_namespace_ids, "the logical layer must be a shared namespace"
    generic = tuple(candidate for candidate in candidates if candidate.is_schematic)
    by_head: dict[int | None, list[LemmaCandidate]] = defaultdict(list)
    for candidate in candidates:
        if not candidate.is_schematic:
            by_head[candidate.conclusion_tokens[0].symbol_id].append(candidate)

    owner_proof = aliased(Proof)
    owner_theorem = aliased(Theorem)
    applied_proof = aliased(Proof)
    step_rows = session.execute(
        select(
            ProofStep.proof_id,
            ProofStep.ord,
            ProofStep.conclusion_formula_id,
            ProofStep.step_kind,
            owner_theorem.public_id.label("owner_theorem_public_id"),
            applied_proof.theorem_id,
        )
        .join(owner_proof, owner_proof.id == ProofStep.proof_id)
        .join(owner_theorem, owner_theorem.id == owner_proof.theorem_id)
        .outerjoin(applied_proof, applied_proof.id == ProofStep.applied_proof_id)
        .order_by(ProofStep.proof_id, ProofStep.ord)
    ).all()
    step_formula_ids = {
        (row.proof_id, row.ord): row.conclusion_formula_id for row in step_rows
    }
    theorem_step_keys = {
        (row.proof_id, row.ord) for row in step_rows if row.step_kind == "theorem"
    }
    sampled_keys = {
        (row.proof_id, row.ord)
        for row in step_rows
        if row.step_kind == "theorem"
        and _is_stably_sampled(row.owner_theorem_public_id, row.ord)
    }
    sample_size = len(sampled_keys)
    assert sample_size >= 2_000
    args_by_step: dict[tuple[int, int], list[int]] = defaultdict(list)
    for row in session.scalars(
        select(ProofStepArg).order_by(
            ProofStepArg.proof_id, ProofStepArg.step_ord, ProofStepArg.arg_ord
        )
    ):
        args_by_step[(row.proof_id, row.step_ord)].append(row.referenced_step_ord)

    ranks_without_args: list[int | None] = []
    ranks_with_args: list[int | None] = []
    counts_without_args: list[int] = []
    counts_with_args: list[int] = []
    recent: deque[int | None] = deque(maxlen=20)
    previous_proof_id: int | None = None
    for row in step_rows:
        if row.proof_id != previous_proof_id:
            recent.clear()
            previous_proof_id = row.proof_id
        if (row.proof_id, row.ord) in sampled_keys:
            goal_tokens = tokens_by_formula[row.conclusion_formula_id]
            pool = [*by_head[goal_tokens[0].symbol_id], *generic]
            recent_ids = frozenset(item for item in recent if item is not None)
            argument_tokens = [
                tokens_by_formula[step_formula_ids[(row.proof_id, referenced_ord)]]
                for referenced_ord in args_by_step[(row.proof_id, row.ord)]
            ]
            without_args = rank_lemma_candidates(
                pool,
                goal_tokens=goal_tokens,
                symbol_meta=symbol_meta,
                recent_theorem_ids=recent_ids,
                current_namespace_id=proof_namespaces[row.proof_id],
                shared_namespace_ids=shared_namespace_ids,
            )
            with_args = rank_lemma_candidates(
                pool,
                goal_tokens=goal_tokens,
                arg_tokens=argument_tokens,
                symbol_meta=symbol_meta,
                recent_theorem_ids=recent_ids,
                current_namespace_id=proof_namespaces[row.proof_id],
                shared_namespace_ids=shared_namespace_ids,
            )
            ranks_without_args.append(
                next(
                    (index for index, item in enumerate(without_args, 1) if item.theorem_id == row.theorem_id),
                    None,
                )
            )
            ranks_with_args.append(
                next(
                    (index for index, item in enumerate(with_args, 1) if item.theorem_id == row.theorem_id),
                    None,
                )
            )
            counts_without_args.append(len(without_args))
            counts_with_args.append(len(with_args))
        recent.append(row.theorem_id)

    return (
        _metrics(ranks_without_args, counts_without_args),
        _metrics(ranks_with_args, counts_with_args),
        sample_size,
        len(theorem_step_keys),
    )


def test_lemma_ranking_hit_rates(seeded_session, capsys):
    """Backtest a theorem-keyed stable hash sample of all theorem steps."""
    (
        without_args_metrics,
        with_args_metrics,
        sample_size,
        theorem_step_count,
    ) = _measure_lemma_ranking(seeded_session)
    with capsys.disabled():
        print(
            f"\nlemma ranking sample: {sample_size} theorem steps selected from "
            f"{theorem_step_count} by sha256(theorem.public_id:ord) modulo "
            f"{_SAMPLE_MODULUS} < {_SAMPLE_CUTOFF}"
        )
        print("\nlemma ranking without args:", without_args_metrics)
        print("lemma ranking with args:", with_args_metrics)

    assert without_args_metrics["steps"] == sample_size >= 2_000
    assert with_args_metrics["steps"] == without_args_metrics["steps"]
    assert without_args_metrics["top1"] >= 0.30
    assert without_args_metrics["top5"] >= 0.55
    assert without_args_metrics["top20"] >= 0.80
    assert without_args_metrics["median_candidates"] <= 50
    assert without_args_metrics["miss_rate"] == 0
    assert with_args_metrics["top1"] >= 0.86
    assert with_args_metrics["top5"] >= 0.90
    assert with_args_metrics["top20"] >= 0.92
    # Baseline corpus median with args is 3.0 (top1=96.3%, top20=100%).
    assert with_args_metrics["median_candidates"] <= 4
    assert with_args_metrics["miss_rate"] == 0


def test_seed_theorem_public_ids_match_frozen_public_catalog(
    seeded_session,
) -> None:
    expected = {
        public_id
        for phase in PACKAGE_ENTITIES.values()
        for public_id in phase["entities"]["theorem"]
    }
    actual = set(seeded_session.scalars(select(Theorem.public_id)))
    assert actual == expected
    assert len(actual) >= 800


def test_namespace_match_changes_synthetic_candidate_order():
    symbol_meta = {
        1: SymbolMeta(
            arity=0,
            symbol_type_name=SymbolTypeName.LOGICAL,
            output_formula_type=FormulaTypeName.PROPOSITION,
            input_formula_type=None,
            is_quantifier=False,
        )
    }
    candidates = [
        LemmaCandidate(
            theorem_id=1,
            conclusion_tokens=(Token(symbol_id=1),),
            premise_tokens=(),
            usage_count=0,
            is_schematic=False,
            namespace_id=1,
        ),
        LemmaCandidate(
            theorem_id=2,
            conclusion_tokens=(Token(symbol_id=1),),
            premise_tokens=(),
            usage_count=0,
            is_schematic=False,
            namespace_id=2,
        ),
    ]

    without_namespace = rank_lemma_candidates(
        candidates,
        goal_tokens=(Token(symbol_id=1),),
        symbol_meta=symbol_meta,
    )
    in_namespace_two = rank_lemma_candidates(
        candidates,
        goal_tokens=(Token(symbol_id=1),),
        symbol_meta=symbol_meta,
        current_namespace_id=2,
    )

    assert [item.theorem_id for item in without_namespace] == [1, 2]
    assert [item.theorem_id for item in in_namespace_two] == [2, 1]
    assert in_namespace_two[0].score == without_namespace[1].score + 1.0

    # A shared namespace (the logical layer) scores as if it were the current
    # one, so the theorems every foundation may cite are not demoted.
    in_shared_namespace = rank_lemma_candidates(
        candidates,
        goal_tokens=(Token(symbol_id=1),),
        symbol_meta=symbol_meta,
        current_namespace_id=2,
        shared_namespace_ids=frozenset({1}),
    )
    assert [item.theorem_id for item in in_shared_namespace] == [1, 2]
    assert in_shared_namespace[0].score == without_namespace[0].score + 1.0


def test_positional_lemma_match_ranks_above_reordered_match():
    atom = SymbolMeta(
        arity=0,
        symbol_type_name=SymbolTypeName.LOGICAL,
        output_formula_type=FormulaTypeName.PROPOSITION,
        input_formula_type=None,
        is_quantifier=False,
    )
    selected = (Token(symbol_id=1),)
    other = (Token(symbol_id=2),)
    candidates = [
        LemmaCandidate(
            theorem_id=theorem_id,
            conclusion_tokens=selected,
            premise_tokens=premises,
            usage_count=usage,
            is_schematic=False,
            namespace_id=1,
        )
        for theorem_id, premises, usage in (
            (4, (selected, other), 0),
            (3, (selected, other), 0),
            (2, (other, selected), 1_000_000),
            (1, (other, selected), 1_000_000),
        )
    ]
    symbol_meta = {1: atom, 2: atom}

    without_args = rank_lemma_candidates(
        candidates, goal_tokens=selected, symbol_meta=symbol_meta,
    )
    with_args = rank_lemma_candidates(
        candidates, goal_tokens=selected, arg_tokens=(selected,), symbol_meta=symbol_meta,
    )

    assert [item.theorem_id for item in without_args] == [1, 2, 3, 4]
    assert [item.theorem_id for item in with_args] == [3, 4, 1, 2]
    assert with_args[0].score < with_args[-1].score
