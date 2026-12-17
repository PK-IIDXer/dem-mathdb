"""Lean foundation rooted on the public logical core."""

from __future__ import annotations

import asyncio
import json

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dem.db.models import (
    Axiom,
    AxiomRecord,
    AxiomSystem,
    Definition,
    ImportRecord,
    Namespace,
    Symbol,
    SymbolAlias,
    Theorem,
)
from dem.db.seeds.hilbert import seed_hilbert_core
from dem.db.seeds.lean_foundation import (
    LEAN_CHOICE_COUNTERPART,
    LEAN_FOUNDATION,
    LEAN_FOUNDATION_NAMESPACE,
    LEAN_FOUNDATION_VERSION,
    LEAN_FOUNDATION_WITHOUT_CHOICE,
    ZF_AXIOM_NAMES,
)
from dem.db.seeds.zf import ZF_CONTENT_VERSION, ZF_NAMESPACE
from dem.errors import ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.types import AxiomStepInput, GenStepInput, PropSubst, Substitution, Token
from scripts import public_api_data
from lean_namespace_fixture import assert_lean_namespaces
from lean_logic_fixture import seed_alternate_lean_foundation as seed_lean_foundation


SEED_PHASE = "lean_foundation"
LOGIC = "dem.foundation.logic"

# The DSS printer's rendering pins each axiom's token structure.
EXPECTED_AXIOMS = {'ZF集合元性公理': '∀ a. IsSet(a) → (∃ b. a ∈ b)',
 'ZF外延性公理': '∀ x. ∀ y. IsSet(x) → IsSet(y) → (∀ z. (z ∈ x ↔ z ∈ y)) → x = y',
 'ZF内包項所属公理図式': 'IsSet(({|} x. φ¹(x))) → (∀ a. (a ∈ ({|} x. φ¹(x)) ↔ ((∃ b. a ∈ b) ∧ φ¹(a))))',
 'ZF内包項外延性公理図式': '(∀ x. (φ¹(x) ↔ ψ¹(x))) → ({|} x. φ¹(x)) = ({|} x. ψ¹(x))',
 'ZF分出公理図式': '∀ a. IsSet(a) → IsSet(({|} x. (x ∈ a ∧ φ¹(x))))',
 'ZF対公理': '∀ a. ∀ b. IsSet(({|} x. (x = a ∨ x = b)))',
 'ZF和集合公理': '∀ a. IsSet(a) → IsSet(({|} x. (∃ w. (w ∈ a ∧ x ∈ w))))',
 'ZF冪集合公理': '∀ a. IsSet(a) → IsSet(({|} x. (IsSet(x) ∧ (∀ w. (w ∈ x → w ∈ a)))))',
 'ZF無限公理': '∃ u. (IsSet(u) ∧ (∅ ∈ u ∧ (∀ z. (z ∈ u → ({|} w. (w ∈ z ∨ w = z)) ∈ u))))',
 'ZF置換公理図式': '∀ a. IsSet(a) → (∀ x. (x ∈ a → (∃ y. ((∃ c. y ∈ c) ∧ (φ²(x, y) ∧ (∀ w. ((∃ c. w ∈ c) → '
             'φ²(x, w) → w = y))))))) → IsSet(({|} y. (∃ x. (x ∈ a ∧ φ²(x, y)))))',
 'ZF選択公理': '∀ a. IsSet(a) → (∀ x. (x ∈ a → (IsSet(x) ∧ (∃ y. y ∈ x)))) → (∀ x. ∀ y. (x ∈ a → y ∈ a → '
           '¬(x = y) → ¬(∃ z. (z ∈ x ∧ z ∈ y)))) → (∃ c. (IsSet(c) ∧ (∀ x. (x ∈ a → (∃ z. (z ∈ x ∧ (z ∈ '
           'c ∧ (∀ w. (w ∈ x → w ∈ c → w = z)))))))))',
 'ZF純粋性公理': '∀ a. ∀ b. a ∈ b → IsSet(a)'}


def _namespace_counts(session: Session, model) -> dict[str, int]:
    return dict(
        session.execute(
            select(Namespace.name, func.count(model.id))
            .join(model, model.namespace_id == Namespace.id)
            .group_by(Namespace.name)
        ).all()
    )


def _print(session: Session, formula_id: int) -> str:
    formulas = FormulaService(session)
    tokens = [
        Token(symbol_id=row.symbol_id)
        if row.symbol_id is not None
        else Token(de_bruijn_index=row.de_bruijn_index)
        for row in formulas.get_tokens(formula_id)
    ]
    return formulas.print_text(tokens)


def test_branch_namespaces(seeded_session: Session) -> None:
    assert_lean_namespaces(seeded_session)


@pytest.mark.parametrize("as_member", [False, True])
def test_namespace_allowlist_rejects_foreign_axiom(fresh_seeded_session, as_member):
    from lean_namespace_fixture import assert_lean_system_members

    session = fresh_seeded_session
    assert_lean_namespaces(session)
    service = AxiomService(session)
    formula_id = session.scalar(select(Axiom.formula_id))
    foreign = service.register("foreign-test-axiom", formula_id, namespace="example.foreign")
    if as_member:
        system = service.get_system_by_name(LEAN_FOUNDATION)
        service.add_to_system(system.id, foreign.id)
        with pytest.raises(AssertionError):
            assert_lean_system_members(session)
    with pytest.raises(AssertionError):
        assert_lean_namespaces(session)



def test_zf_axioms_are_written_with_the_primitive_membership(seeded_session: Session) -> None:
    axioms = {
        row.name: row
        for row in seeded_session.scalars(select(Axiom).where(Axiom.name.in_(ZF_AXIOM_NAMES)))
    }
    formulas = FormulaService(seeded_session)
    expected = {name: formulas.print_text(formulas.parse_text(text)[0]) for name, text in EXPECTED_AXIOMS.items()}
    assert {name: _print(seeded_session, row.formula_id) for name, row in axioms.items()} == expected
    assert {row.origin_kind for row in axioms.values()} == {"primitive"}
    assert {row.namespace.name for row in axioms.values()} == {LEAN_FOUNDATION_NAMESPACE, ZF_NAMESPACE}
    assert axioms['ZF純粋性公理'].namespace.name == LEAN_FOUNDATION_NAMESPACE
    assert all(row.namespace.name == ZF_NAMESPACE for name,row in axioms.items() if name != 'ZF純粋性公理')


def test_lean_membership_aliases_resolve_to_the_primitive_membership(
    seeded_session: Session,
) -> None:
    symbols = SymbolService(seeded_session)
    membership = symbols.get_by_name("∈")
    x = symbols.get_by_name("x")
    y = symbols.get_by_name("y")

    for text in ("x in y", r"x \in y"):
        tokens, _ = FormulaService(seeded_session).parse_text(text)
        assert tokens == [
            Token(symbol_id=membership.id),
            Token(symbol_id=x.id),
            Token(symbol_id=y.id),
        ]

    aliases = {
        row.alias: row.symbol_id
        for row in seeded_session.scalars(select(SymbolAlias))
    }
    assert aliases["in"] == membership.id
    assert aliases[r"\in"] == membership.id


def test_axiom_systems_include_as_designed(seeded_session: Session) -> None:
    service = AxiomService(seeded_session)

    def members(name: str) -> set[int]:
        return {row.id for row in service.list_system_members(service.get_system_by_name(name).id)}

    from dem.db.seeds._lean_logic_interface import resolve_logic_axioms
    classical = set(resolve_logic_axioms(seeded_session, seeded_session.scalars(select(Axiom))).values())
    without_choice = members(LEAN_FOUNDATION_WITHOUT_CHOICE)
    lean = members(LEAN_FOUNDATION)
    zf = set(seeded_session.scalars(select(Axiom.id).where(Axiom.name.in_(ZF_AXIOM_NAMES))))

    assert (len(classical), len(without_choice), len(lean)) == (22, 33, 34)
    choice = service.get_by_name(LEAN_CHOICE_COUNTERPART).id
    assert without_choice == classical | (zf - {choice})
    assert lean == without_choice | {choice}
    assert classical < without_choice < lean


def test_every_new_axiom_has_an_introduction_record(seeded_session: Session) -> None:
    records = {
        row.axiom_id: row for row in seeded_session.scalars(select(AxiomRecord))
    }
    zf = set(seeded_session.scalars(select(Axiom.id).where(Axiom.name.in_(ZF_AXIOM_NAMES))))
    assert set(records) == zf
    for record in records.values():
        axiom = seeded_session.get(Axiom, record.axiom_id)
        assert json.loads(record.theory) == ([LEAN_FOUNDATION] if axiom.name == LEAN_CHOICE_COUNTERPART else [LEAN_FOUNDATION_WITHOUT_CHOICE, LEAN_FOUNDATION])
        assert record.introduced_by == "seed-maintainers"
        assert record.reviewed_by == "Claude"
        expected_version = ZF_CONTENT_VERSION if axiom.namespace.name == ZF_NAMESPACE else LEAN_FOUNDATION_VERSION
        assert record.foundation_version == expected_version
        assert all(
            text.strip()
            for text in (record.reason, record.source, record.relation, record.strength)
        )
    assert seeded_session.scalar(select(func.count(ImportRecord.id))) == 0


def test_the_seed_is_idempotent(fresh_seeded_session: Session) -> None:
    def counts() -> tuple[int, ...]:
        return tuple(
            fresh_seeded_session.scalar(select(func.count()).select_from(model))
            for model in (Axiom, AxiomSystem, AxiomRecord, Symbol, SymbolAlias, Theorem)
        )

    before = counts()
    seed_lean_foundation(fresh_seeded_session)
    assert counts() == before


def test_completion_refuses_legacy_foundation_version(fresh_seeded_session: Session) -> None:
    session = fresh_seeded_session
    record = session.scalar(select(AxiomRecord))
    assert record is not None
    with session.begin_nested() as nested:
        record.foundation_version = "dem.lean.foundation@1.0.0"
        session.flush()
        from dem.db.seeds.lean_foundation import _is_complete
        with pytest.raises(ValueError, match="different foundation version"):
            _is_complete(session, set())
        with pytest.raises(ValueError, match="different foundation version"):
            seed_lean_foundation(session)
        nested.rollback()


# ---------------------------------------------------------------------------
# The theorem panel's default comparison is seed data (public-phase1 §14).

DISPLAYED_COMPARISON = [LEAN_FOUNDATION_WITHOUT_CHOICE]


def _comparison_names(session: Session) -> list[str]:
    # The live /axiom-systems body and the rule the panel and the static
    # generator share, so this pins exactly what the page shows and captures.
    with public_api_data.public_api(session) as application:
        body = asyncio.run(public_api_data.get_body(application, "/axiom-systems"))
    return [s["name"] for s in public_api_data.initial_comparison_systems(json.loads(body))]


def test_default_comparison_keeps_the_displayed_systems_and_order(
    seeded_session: Session,
) -> None:
    assert _comparison_names(seeded_session) == DISPLAYED_COMPARISON
    ranked = seeded_session.scalar(
        select(func.count()).select_from(AxiomSystem).where(AxiomSystem.comparison_rank.is_not(None))
    )
    total = seeded_session.scalar(select(func.count()).select_from(AxiomSystem))
    assert ranked == 1 < total


def test_completed_seeds_restore_cleared_comparison_ranks(
    fresh_seeded_session: Session,
) -> None:
    # A workspace migrated after its layers were built has no ranks yet.
    session = fresh_seeded_session
    session.execute(update(AxiomSystem).values(comparison_rank=None))
    session.expire_all()
    assert _comparison_names(session) == []
    seed_hilbert_core(session)
    seed_lean_foundation(session)
    assert _comparison_names(session) == DISPLAYED_COMPARISON
    seed_hilbert_core(session)
    seed_lean_foundation(session)
    assert _comparison_names(session) == DISPLAYED_COMPARISON


def test_comparison_rank_is_unique(fresh_seeded_session: Session) -> None:
    session = fresh_seeded_session
    lean = AxiomService(session).get_system_by_name(LEAN_FOUNDATION)
    lean.comparison_rank = 20
    with pytest.raises(IntegrityError):
        session.flush()


# ---------------------------------------------------------------------------
# lean-import-design §9 fix 2: the schemas take parameters.


def _proposition(session: Session, text: str) -> int:
    formulas = FormulaService(session)
    tokens, _ = formulas.parse_text(text)
    return formulas.register(tokens).id


def _prove_with_separation(session: Session, goal: str, body: str) -> tuple[int, int]:
    """Instantiate separation with φ¹(x) := <body> (which mentions the free
    variable y) and generalize over y."""
    symbols = SymbolService(session)
    separation = AxiomService(session).get_by_name("ZF分出公理図式")
    phi = symbols.get_by_name("φ¹")
    x, y = symbols.get_by_name("x"), symbols.get_by_name("y")
    theorem = TheoremService(session).register("分出のパラメータの確認", _proposition(session, goal))
    proofs = ProofService(session)
    proof = proofs.create_proof(theorem.id)
    substitution = Substitution(
        prop_substs=(PropSubst(phi.id, _proposition(session, body), (x.id,)),)
    )
    proofs.add_step(proof.id, AxiomStepInput(separation.id, substitution))
    proofs.add_step(proof.id, GenStepInput(0, y.id), _proposition(session, goal))
    proofs.validate(proof.id)
    return theorem.id, proof.id


def test_separation_takes_a_parameter_so_an_intersection_exists(
    fresh_seeded_session: Session,
) -> None:
    theorem_id, proof_id = _prove_with_separation(
        fresh_seeded_session,
        "∀ b. ∀ a. IsSet(a) → IsSet(({|} z. (z ∈ a ∧ z ∈ b)))",
        "x ∈ y",
    )
    assert fresh_seeded_session.get(Theorem, theorem_id).status == "proven"
    proofs = ProofService(fresh_seeded_session)
    assert [axiom.name for axiom in proofs.list_used_axioms(proof_id)] == ["ZF分出公理図式"]
    systems = AxiomService(fresh_seeded_session)
    assert proofs.is_valid_in_system(
        proof_id, systems.get_system_by_name(LEAN_FOUNDATION_WITHOUT_CHOICE).id
    )
    assert not proofs.is_valid_in_system(proof_id, systems.get_system_by_name("hilbert_classical").id)


@pytest.mark.parametrize(
    "goal",
    [
        # The union is not what separation from a gives.
        "∀ b. ∀ a. ∃ c. ∀ z. (z ∈ c ↔ (z ∈ a ∨ z ∈ b))",
        # The parameter is generalized, so it cannot stay free.
        "∀ a. ∃ c. ∀ z. (z ∈ c ↔ (z ∈ a ∧ z ∈ y))",
    ],
)
def test_separation_does_not_prove_a_different_statement(
    fresh_seeded_session: Session, goal: str
) -> None:
    with pytest.raises(ValidationError):
        _prove_with_separation(fresh_seeded_session, goal, "x ∈ y")


def test_replacement_takes_a_parameter(fresh_seeded_session: Session) -> None:
    """φ²(x, y) := y = p (the constant family p) instantiates and generalizes over p."""
    session = fresh_seeded_session
    symbols = SymbolService(session)
    replacement = AxiomService(session).get_by_name("ZF置換公理図式")
    phi2 = symbols.get_by_name("φ²")
    x, y, f = (symbols.get_by_name(name) for name in ("x", "y", "f"))
    body = _proposition(session, "y = f")
    goal = (
        "∀ p. ∀ a. IsSet(a) → (∀ x. (x ∈ a → (∃ y. ((∃ c. y ∈ c) ∧ "
        "(y = p ∧ (∀ w. ((∃ c. w ∈ c) → w = p → w = y))))))) → "
        "IsSet(({|} y. (∃ x. (x ∈ a ∧ y = p))))"
    )
    theorem = TheoremService(session).register("置換のパラメータの確認", _proposition(session, goal))
    proofs = ProofService(session)
    proof = proofs.create_proof(theorem.id)
    substitution = Substitution(prop_substs=(PropSubst(phi2.id, body, (x.id, y.id)),))
    proofs.add_step(proof.id, AxiomStepInput(replacement.id, substitution))
    proofs.add_step(proof.id, GenStepInput(0, f.id), _proposition(session, goal))
    proofs.validate(proof.id)
    assert session.get(Theorem, theorem.id).status == "proven"
