"""The Lean foundation's first vocabulary (N11-C stage B-1, §3.2, §12).

The layer adds only definitions and theorems, so the two things that must not
move are pinned first: the branch's count of non-definitional axioms (30) and
the membership of its two axiom systems (29 / 30).  The rest holds the design's
own constraints in place -- every function symbol is a definition with a
verified existence-and-uniqueness proof, no proof of the layer cites ε
(``§2.4``: a function defined with ε would put choice in every footprint), and
every step is one of the three raw rule kinds.
"""

from __future__ import annotations

from lean_logic_fixture import ALTERNATE_NAMESPACE
from lean_namespace_fixture import assert_lean_namespaces

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dem.db.models import (
    Axiom,
    Definition,
    ImportRecord,
    InferenceRule,
    Namespace,
    Proof,
    ProofStep,
    Symbol,
    Theorem,
    TheoremPremise,
)
from dem.db.seed_labels import definition_axiom_name
from dem.db.seeds.lean_foundation import (
    LEAN_FOUNDATION,
    LEAN_FOUNDATION_WITHOUT_CHOICE,
    ZF_AXIOM_NAMES,
)
from dem.db.seeds.lean_vocabulary import (
    EMPTY,
    EXPLICIT_FUNCTIONS,
    LEMMAS,
    PAIR_IN_DOUBLE_POWER,
    PREDICATES,
    PRODUCT,
    SET_FUNCTIONS,
    TERM_FUNCTIONS,
    TUPLE_HEAD,
    STRUCTURE_SPECS,
    LeanVocabularySummary,
    _LeanVocabularySeeder,
    existence_theorem_name,
    membership_theorem_name,
    sethood_name,
    seed_lean_vocabulary,
)
from dem.db.seeds.zf import ZF_NAMESPACE
from dem.services.axiom import AxiomService
from dem.services.proof import RAW_INFERENCE_RULE_KINDS, ProofService


SEED_PHASE = "lean_vocabulary"
LOGIC = "dem.foundation.logic"
LEAN = "dem.lean.foundation"
EPSILON_AXIOM = "ε導入橋渡し公理"

SUMMARY = LeanVocabularySummary()
EXPECTED_SYMBOL_COUNT = 126
EXPECTED_THEOREM_COUNT = 50  # 46 basic statements + 4 shared helpers


def _verified_proof(session: Session, name: str) -> Proof:
    theorem = session.scalar(select(Theorem).where(Theorem.name == name))
    assert theorem is not None, name
    proof = session.scalar(
        select(Proof).where(Proof.theorem_id == theorem.id, Proof.status == "verified")
    )
    assert proof is not None, name
    return proof


# ---------------------------------------------------------------------------
# The acceptance conditions of stage B-1.


def test_the_layer_adds_no_non_definitional_axiom(seeded_session: Session) -> None:
    primitive = list(
        seeded_session.scalars(select(Axiom).where(Axiom.origin_kind == "primitive"))
    )
    assert len(primitive) == 35
    assert {row.name for row in primitive} >= set(ZF_AXIOM_NAMES)
    service = AxiomService(seeded_session)
    for name, expected in ((LEAN_FOUNDATION_WITHOUT_CHOICE, 33), (LEAN_FOUNDATION, 34)):
        members = service.list_system_members(service.get_system_by_name(name).id)
        assert len(members) == expected, name
        assert {row.origin_kind for row in members} == {"primitive"}


def test_every_symbol_of_the_layer_is_a_definition(seeded_session: Session) -> None:
    definitions = {
        row.name: row for row in seeded_session.scalars(select(Definition))
    }
    assert set(definitions) == set(SUMMARY.symbol_names) | {"∃!"}
    logical_unique = definitions.pop("∃!")
    assert logical_unique.namespace.name == ALTERNATE_NAMESPACE
    assert len(definitions) == EXPECTED_SYMBOL_COUNT
    assert len(SUMMARY.theorem_names) == EXPECTED_THEOREM_COUNT
    expected_kinds = {
        **{spec.name: "function" for spec in SET_FUNCTIONS},
        **{spec.name: "function" for spec in EXPLICIT_FUNCTIONS},
        **{spec.name: "function" for spec in TERM_FUNCTIONS},
        **{spec.name: "predicate" for spec in PREDICATES},
    }
    assert {name: row.kind for name, row in definitions.items()} == expected_kinds
    for name, row in definitions.items():
        axiom = seeded_session.scalar(
            select(Axiom).where(Axiom.definition_id == row.id)
        )
        assert axiom is not None and axiom.origin_kind == "definition_derived", name
        assert axiom.name == definition_axiom_name(name)
        assert row.new_symbol.namespace.name == (ZF_NAMESPACE if name == EMPTY else LEAN)


def test_every_set_valued_symbol_has_a_verified_sethood_proof(seeded_session: Session) -> None:
    for spec in (*SET_FUNCTIONS, *EXPLICIT_FUNCTIONS):
        definition = seeded_session.scalar(select(Definition).where(Definition.name == spec.name))
        assert definition.kind == "function"
        assert not definition.requires_existence_proof
        assert not definition.requires_uniqueness_proof
        assert definition.existence_uniqueness_proof_id is None
        assert _verified_proof(seeded_session, sethood_name(spec.name)).status == "verified"
        assert seeded_session.scalar(select(Theorem.id).where(Theorem.name == existence_theorem_name(spec.name))) is None


def test_no_proof_of_the_layer_depends_on_the_epsilon_axiom(
    seeded_session: Session,
) -> None:
    """§2.4: a function defined with ε would put choice in every footprint."""
    proofs = ProofService(seeded_session)
    systems = AxiomService(seeded_session)
    without_choice = systems.get_system_by_name(LEAN_FOUNDATION_WITHOUT_CHOICE).id
    for name in SUMMARY.theorem_names:
        proof = _verified_proof(seeded_session, name)
        used = {axiom.name for axiom in proofs.list_used_axioms(proof.id)}
        assert EPSILON_AXIOM not in used, name
        assert proofs.is_valid_in_system(proof.id, without_choice), name


def test_every_step_uses_a_raw_inference_rule(seeded_session: Session) -> None:
    kinds = set(
        seeded_session.scalars(
            select(InferenceRule.kind)
            .join(ProofStep, ProofStep.inference_rule_id == InferenceRule.id)
            .distinct()
        )
    )
    assert kinds <= RAW_INFERENCE_RULE_KINDS
    assert kinds == {"modus_ponens", "generalization", "implication_intro"}


def test_branch_namespaces(seeded_session: Session) -> None:
    assert_lean_namespaces(seeded_session)
    assert seeded_session.scalar(select(func.count(ImportRecord.id))) == 0


# ---------------------------------------------------------------------------
# The vocabulary is usable: each symbol has its membership characterisation.


def test_membership_characterisations_are_proven(seeded_session: Session) -> None:
    for spec in (*SET_FUNCTIONS, *EXPLICIT_FUNCTIONS):
        name = membership_theorem_name(spec.name)
        proof = _verified_proof(seeded_session, name)
        assert proof.theorem.status == "proven"


def test_the_reusable_lemmas_are_proven(seeded_session: Session) -> None:
    for name in LEMMAS:
        assert _verified_proof(seeded_session, name).theorem.status == "proven"


def test_the_seed_is_idempotent(fresh_seeded_session: Session) -> None:
    def counts() -> tuple[int, ...]:
        return tuple(
            fresh_seeded_session.scalar(select(func.count()).select_from(model))
            for model in (Axiom, Definition, Symbol, Theorem, Proof, ProofStep)
        )

    before = counts()
    seed_lean_vocabulary(fresh_seeded_session)
    assert counts() == before


def test_completion_check_covers_the_new_product_theorem(
    fresh_seeded_session: Session,
) -> None:
    seeder = _LeanVocabularySeeder(fresh_seeded_session)
    assert seeder._is_complete(SUMMARY)
    theorem = fresh_seeded_session.scalar(
        select(Theorem).where(Theorem.name == sethood_name(PRODUCT))
    )
    assert theorem is not None
    nested = fresh_seeded_session.begin_nested()
    theorem.status = "conjecture"
    fresh_seeded_session.flush()
    assert not seeder._is_complete(SUMMARY)
    nested.rollback()
    fresh_seeded_session.expire_all()


def test_completion_check_covers_range_two_theorems(
    fresh_seeded_session: Session,
) -> None:
    seeder = _LeanVocabularySeeder(fresh_seeded_session)
    assert seeder._is_complete(SUMMARY)
    theorem = fresh_seeded_session.scalar(
        select(Theorem).where(Theorem.name == membership_theorem_name(TUPLE_HEAD))
    )
    assert theorem is not None
    nested = fresh_seeded_session.begin_nested()
    theorem.status = "conjecture"
    fresh_seeded_session.flush()
    assert not seeder._is_complete(SUMMARY)
    nested.rollback()
    fresh_seeded_session.expire_all()


def test_range_two_contains_exactly_the_approved_structure_groups() -> None:
    assert [spec.lean_class for spec in STRUCTURE_SPECS] == [
        "Zero",
        "AddMonoid",
        "Monoid",
        "CommMonoid",
        "NonAssocSemiring",
        "Semiring",
        "CommSemiring",
        "CommMonoidWithZero",
        "AddCommGroup",
        "Group",
        "CommGroup",
        "NonAssocRing",
        "Ring",
        "CommRing",
        "GroupWithZero",
    ]


def test_product_uses_the_approved_bound_without_replacement(
    seeded_session: Session,
) -> None:
    proof = _verified_proof(seeded_session, sethood_name(PRODUCT))
    assert seeded_session.scalar(
        select(func.count()).select_from(ProofStep).where(ProofStep.proof_id == proof.id)
    ) == 97  # Previously 76 for existence/uniqueness; now IsSet, guarded membership (§12.8).
    used = {row.name for row in ProofService(seeded_session).list_used_axioms(proof.id)}
    assert "ZF置換公理図式" not in used
    assert "ε導入橋渡し公理" not in used
    assert _verified_proof(seeded_session, PAIR_IN_DOUBLE_POWER).theorem.status == "proven"


def test_all_theorem_steps_cite_only_lean_namespace(seeded_session: Session) -> None:
    from lean_logic_fixture import assert_only_lean_theorem_citations

    assert_only_lean_theorem_citations(seeded_session)


def test_basic_and_helper_counts_and_step_budget(seeded_session: Session) -> None:
    helpers = {"Lean:冪集合への所属導入", "Lean:関数集合への所属導入", "Lean:集合の内包項表示", "Lean:後続者の内包項表示"}
    assert len(set(SUMMARY.theorem_names) - helpers) == 46
    counts = [seeded_session.scalar(select(func.count()).select_from(ProofStep).where(ProofStep.proof_id == _verified_proof(seeded_session, n).id)) for n in SUMMARY.theorem_names]
    assert max(counts) <= 200
    assert sum(counts) <= 3000
    assert _verified_proof(seeded_session, "Lean:ラッセルの内包項は集合でない")


def test_powerset_and_product_bounds_need_no_purity_or_replacement(seeded_session: Session) -> None:
    service = ProofService(seeded_session)
    for name in (sethood_name("𝒫[zf]"), membership_theorem_name("𝒫[zf]"), PAIR_IN_DOUBLE_POWER):
        used = {a.name for a in service.list_used_axioms(_verified_proof(seeded_session, name).id)}
        assert {"ZF純粋性公理", "ZF置換公理図式"}.isdisjoint(used)
    helper = _verified_proof(seeded_session, "Lean:冪集合への所属導入")
    consumers = set(seeded_session.scalars(select(ProofStep.proof_id).where(ProofStep.applied_proof_id == helper.id)))
    assert _verified_proof(seeded_session, PAIR_IN_DOUBLE_POWER).id in consumers
    assert _verified_proof(seeded_session, "Lean:関数集合への所属導入").id in consumers
