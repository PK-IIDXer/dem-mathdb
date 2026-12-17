"""The pure MK branch extends, but never changes, the Lean vocabulary branch."""
import json
from pathlib import Path

import pytest
from sqlalchemy import func, select
from dem.db.models import Axiom, AxiomRecord, AxiomSystem, AxiomSystemMember, Formula, Namespace, Proof, ProofStep, Symbol, Theorem
from dem.db.seeds.lean_mk import B_AXIOMS, CLASS_EXISTENCES, MK_AXIOMS, MK_NAMESPACE, MKKit, MK_VERSION, _is_complete, seed_lean_mk
from dem.services.axiom import AxiomService
from dem.services.proof import ProofService
from dem.identity import new_entity_public_id

SEED_PHASE = "lean_mk"


def _proofs(session, namespace):
    return list(session.execute(select(Theorem, Proof).join(Proof, Proof.theorem_id == Theorem.id)
        .join(Namespace, Theorem.namespace_id == Namespace.id).where(Namespace.name == namespace)))


def test_frozen_mk_texts_match_the_spec_character_for_character():
    path = Path(__file__).parent / "fixtures/lean-mk-spec.json"
    expected = json.loads(path.read_text(encoding="utf-8"))["axioms"]
    assert dict(MK_AXIOMS) == expected


def test_mk_contains_exactly_the_lean_system_plus_two_axioms(seeded_session):
    service = AxiomService(seeded_session)
    members = lambda name: {a.id for a in service.list_system_members(service.get_system_by_name(name).id)}
    mk, lean, no_choice = (members(name) for name in ("MK", "Leanの土台", "Leanの土台（選択なし）"))
    extra = set(seeded_session.scalars(select(Axiom.id).join(Namespace).where(Namespace.name == MK_NAMESPACE)))
    assert (len(mk), len(lean), len(no_choice)) == (36, 34, 33)
    assert mk == lean | extra and len(extra) == 2
    assert {a.name for a in service.list_system_members(service.get_system_by_name('MK').id)} >= {'ZF純粋性公理', 'ZF選択公理'}
    assert service.get_system_by_name('MK').comparison_rank is None
    assert seeded_session.scalar(select(func.count()).select_from(Symbol).join(Namespace).where(Namespace.name == MK_NAMESPACE)) == 0
    for axiom_id in extra:
        record = seeded_session.get(AxiomRecord, axiom_id)
        assert record.foundation_version == MK_VERSION and json.loads(record.theory) == ['MK']


def test_b1_to_b7_revalidate_and_need_mk_comprehension(seeded_session):
    service = ProofService(seeded_session)
    axioms = AxiomService(seeded_session)
    systems = {n: axioms.get_system_by_name(n).id for n in ('MK', 'Leanの土台', 'Leanの土台（選択なし）')}
    rows = _proofs(seeded_session, MK_NAMESPACE)
    assert len(rows) == 12
    total = 0
    for theorem, proof in rows:
        assert theorem.status == 'proven' and proof.status == 'verified'
        service.validate(proof.id)
        count = seeded_session.scalar(select(func.count()).select_from(ProofStep).where(ProofStep.proof_id == proof.id))
        total += count
        assert count <= 200
        assert service.is_valid_in_system(proof.id, systems['MK'])
        if theorem.name in {s.name for s in CLASS_EXISTENCES}:
            assert 'MK類内包公理図式' in {a.name for a in service.list_used_axioms(proof.id)}
            assert all(not service.is_valid_in_system(proof.id, systems[n]) for n in ('Leanの土台', 'Leanの土台（選択なし）'))
    assert total == 759 <= 1500


def test_base_fifty_remain_valid_without_mk_dependencies(seeded_session):
    service = ProofService(seeded_session)
    mk = AxiomService(seeded_session).get_system_by_name('MK')
    rows = _proofs(seeded_session, 'dem.lean.foundation')
    assert len(rows) == 50
    for _, proof in rows:
        assert service.is_valid_in_system(proof.id, mk.id)
        assert all(a.namespace.name != MK_NAMESPACE for a in service.list_used_axioms(proof.id))


def test_helpers_have_multiple_actual_consumers_and_no_foreign_theorems(seeded_session):
    rows = _proofs(seeded_session, MK_NAMESPACE)
    consumers = {p.id: set() for _, p in rows}
    for theorem, proof in rows:
        for cited_id in seeded_session.scalars(select(ProofStep.applied_proof_id).where(
                ProofStep.proof_id == proof.id, ProofStep.step_kind == 'theorem')):
            cited = seeded_session.get(Proof, cited_id)
            assert cited.theorem.namespace.name in (MK_NAMESPACE, 'dem.lean.foundation')
            if cited_id in consumers: consumers[cited_id].add(theorem.name)
    for theorem, proof in rows:
        if theorem.name not in {s.name for s in CLASS_EXISTENCES}: assert len(consumers[proof.id]) >= 2


def test_mendelson_numbering_and_transposition_statement(seeded_session):
    assert len(B_AXIOMS) == 7
    assert [s.kind for s in B_AXIOMS] == ['membership', 'intersection', 'complement', 'domain', 'product', 'cycle', 'transpose']
    b7 = B_AXIOMS[6]
    assert b7.statement == '∀ g. (∃ Z. (∀ a. IsSet(a) → (∀ b. IsSet(b) → (∀ c. IsSet(c) → (⟨,⟩[zf](⟨,⟩[zf](a, b), c) ∈ Z ↔ ⟨,⟩[zf](⟨,⟩[zf](a, c), b) ∈ g)))))'
    rows = {t.name: t for t, _ in _proofs(seeded_session, MK_NAMESPACE)}
    assert 'Exercise 4.5(a)' in rows['MK:逆関係の類'].remarks
    assert not {'MK:B6 逆関係の類', 'MK:B7 三つ組の巡回置換の類'} & rows.keys()
    old_ids = {new_entity_public_id('theorem', MK_NAMESPACE, name, f'{MK_NAMESPACE}::{name}')
               for name in ('MK:B6 逆関係の類', 'MK:B7 三つ組の巡回置換の類')}
    for spec in (*B_AXIOMS[5:], CLASS_EXISTENCES[-1]):
        theorem = rows[spec.name]
        assert theorem.public_id not in old_ids
        assert theorem.public_id == new_entity_public_id('theorem', MK_NAMESPACE, spec.name, f'{MK_NAMESPACE}::{spec.name}')


def test_mk_is_idempotent_and_preserves_proof_identities(fresh_seeded_session):
    s = fresh_seeded_session
    before = tuple(s.scalar(select(func.count()).select_from(m)) for m in (Symbol, Axiom, Formula, Theorem, Proof, ProofStep))
    proof_ids = [p.id for _, p in _proofs(s, MK_NAMESPACE)]
    seed_lean_mk(s)
    assert _is_complete(MKKit(s))
    assert tuple(s.scalar(select(func.count()).select_from(m)) for m in (Symbol, Axiom, Formula, Theorem, Proof, ProofStep)) == before
    assert [p.id for _, p in _proofs(s, MK_NAMESPACE)] == proof_ids


def test_mk_refuses_legacy_record_and_extra_members(fresh_seeded_session):
    s = fresh_seeded_session
    with s.begin_nested() as nested:
        record = s.scalar(select(AxiomRecord).join(Axiom).join(Namespace).where(Namespace.name == MK_NAMESPACE))
        record.foundation_version = 'dem.lean.mk@0.9.0'
        with pytest.raises(ValueError, match='different foundation version'): seed_lean_mk(s)
        nested.rollback()
    s.expire_all()
    with s.begin_nested() as nested:
        service = AxiomService(s)
        formula_id = s.scalar(select(Axiom.formula_id))
        extra = service.register("extra-member", formula_id, namespace="example.foreign")
        service.add_to_system(service.get_system_by_name('MK').id, extra.id)
        with pytest.raises(ValueError, match='unexpected members'): seed_lean_mk(s)
        nested.rollback()


def test_completion_refuses_proven_without_verified_proof(fresh_seeded_session):
    s = fresh_seeded_session
    theorem, proof = _proofs(s, MK_NAMESPACE)[0]
    # The database also forbids persisting this state. Test the seed's own
    # defense before flush, without disabling any database or proof guard.
    original = proof.status
    try:
        proof.status = 'draft'
        with s.no_autoflush, pytest.raises(ValueError, match='no verified proof'):
            _is_complete(MKKit(s))
    finally:
        proof.status = original
