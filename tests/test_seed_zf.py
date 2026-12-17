"""The common ZF pool retains its mathematics and rejects conflicting data."""
import pytest
from sqlalchemy import select
from dem.db.models import Axiom, AxiomRecord, Definition, Formula, Namespace, Symbol, SymbolAlias
from dem.db.seed_labels import definition_axiom_name
from dem.db.seeds._lean_kit import LeanKit
from dem.db.seeds.zf import (
    COMMON_ZF_AXIOM_NAMES, ZF_NAMESPACE, ZF_BIRTH_NAMESPACE,
    _ensure_symbols, is_zf_complete, seed_zf,
)
from dem.identity import new_entity_public_id
from dem.services.formula import FormulaService
from dem.errors import ValidationError

SEED_PHASE = "lean_foundation"
OLD_INFINITY = '∃ u. (IsSet(u) ∧ ((({|} x. ⊥) ∈ u) ∧ (∀ z. (z ∈ u → ({|} w. (w ∈ z ∨ w = z)) ∈ u))))'
NEW_INFINITY = '∃ u. (IsSet(u) ∧ (∅ ∈ u ∧ (∀ z. (z ∈ u → ({|} w. (w ∈ z ∨ w = z)) ∈ u))))'


def test_public_zfc_axiom_identity_and_formula_pins_agree(seeded_session):
    from dem.db.seeds.public_zfc_data import AXIOMS
    from dem.db.seeds.lean_foundation import ZF_AXIOM_NAMES

    assert {row[0] for row in AXIOMS} == set(ZF_AXIOM_NAMES)
    formulas = FormulaService(seeded_session)
    for name, text, public_id, digest in AXIOMS:
        axiom = seeded_session.scalar(select(Axiom).where(Axiom.name == name))
        assert axiom.public_id == public_id
        assert formulas.get(axiom.formula_id).hash == digest
        assert formulas.register(formulas.parse_text(text)[0]).hash == digest


def test_shared_birth_keys_and_purity_ownership(seeded_session):
    birth_names = {"IsSet": "IsSet[zf]", "{|}": "{|}[zf]"}
    for model, names in ((Symbol, ('IsSet', '{|}')), (Axiom, COMMON_ZF_AXIOM_NAMES)):
        rows = list(seeded_session.scalars(select(model).join(Namespace).where(
            Namespace.name == ZF_NAMESPACE, model.name.in_(names))))
        assert len(rows) == len(names)
        for row in rows:
            assert row.public_id == new_entity_public_id(model.__tablename__, ZF_NAMESPACE,
                row.name, f'{ZF_BIRTH_NAMESPACE}::{birth_names.get(row.name, row.name)}')
    assert 'ZF純粋性公理' not in COMMON_ZF_AXIOM_NAMES
    assert is_zf_complete(seeded_session)


def test_shared_zf_surface_names_parse_without_legacy_aliases(seeded_session):
    formulas = FormulaService(seeded_session)
    for text in ("IsSet(x)", "{|} x. x = x", "∅", NEW_INFINITY):
        tokens, _ = formulas.parse_text(text)
        assert formulas.parse_text(formulas.print_text(tokens))[0] == tokens
    legacy = ("IsSet[zf](x)", "{|}[zf] x. x = x", "∅[zf]")
    for text in legacy:
        with pytest.raises(ValidationError):
            formulas.parse_text(text)
    assert not list(seeded_session.scalars(
        select(SymbolAlias.alias).where(SymbolAlias.alias.in_(("IsSet[zf]", "{|}[zf]", "∅[zf]")))
    ))


def test_empty_set_and_infinity_keep_their_birth_identity(seeded_session):
    s = seeded_session
    symbol, definition, axiom = s.execute(
        select(Symbol, Definition, Axiom)
        .join(Definition, Definition.new_symbol_id == Symbol.id)
        .join(Axiom, Axiom.definition_id == Definition.id)
        .where(Symbol.name == "∅")
    ).one()
    for row, birth in ((symbol, "∅[zf]"), (definition, "∅[zf]"), (axiom, "∅[zf] 定義公理")):
        assert row.namespace.name == ZF_NAMESPACE
        assert row.public_id == new_entity_public_id(
            row.__tablename__, ZF_NAMESPACE, row.name, f"{ZF_BIRTH_NAMESPACE}::{birth}"
        )
    assert symbol.latex_template == r"\emptyset"
    assert s.get(Formula, axiom.formula_id).hash == "2b2a725cd37866d477ac02935ddf2b7e4077d54853f97a6ff23dc7841d84cd00"
    infinity = s.scalar(select(Axiom).where(Axiom.name == 'ZF無限公理'))
    assert s.get(Formula, infinity.formula_id).hash == "59fdba467e4078028cefdb962c78c85bbc60a9d376b13895e58f4a862db19640"


@pytest.mark.parametrize('reverse,steps', [(False, 5), (True, 9)])
def test_infinity_forms_are_interderivable(fresh_seeded_session, reverse, steps):
    kit = LeanKit(fresh_seeded_session)
    kit.var('p')
    premise, conclusion = (OLD_INFINITY, NEW_INFINITY) if reverse else (NEW_INFINITY, OLD_INFINITY)
    pattern = NEW_INFINITY.replace('∅', 'p')
    empty, comprehension = '∅', '({|} x. ⊥)'

    def build(d):
        equation = d.ax(definition_axiom_name(empty))
        given = d.premise(0)
        if reverse:
            reflexive = d.ax('eq_refl', terms={'x': empty})
            equation = d.substitute_equal(equation, empty, comprehension, 'p = ∅', 'p', reflexive)
            d.substitute_equal(equation, comprehension, empty, pattern, 'p', given)
        else:
            d.substitute_equal(equation, empty, comprehension, pattern, 'p', given)
        assert len(d.records) == steps

    proof = kit.prove(f'infinity rewrite {reverse}', conclusion, build, premises=(premise,))
    assert proof.status == 'verified'
    expected = {kit.axioms.get_by_name(definition_axiom_name(empty)).id, kit.logic['eq_subst']}
    if reverse:
        expected.add(kit.logic['eq_refl'])
    assert {a.id for a in kit.proofs.list_used_axioms(proof.id)} == expected


def test_shared_zf_refuses_wrong_formula(fresh_seeded_session):
    s = fresh_seeded_session
    row = s.scalar(select(Axiom).join(Namespace).where(
        Namespace.name == ZF_NAMESPACE, Axiom.name == 'ZF対公理'))
    formulas = FormulaService(s)
    original = row.formula_id
    try:
        row.formula_id = formulas.register(formulas.parse_text('⊥')[0]).id
        # The DB forbids persisting this edit. Check the seed's defense too.
        with s.no_autoflush, pytest.raises(ValueError, match='different formula'):
            is_zf_complete(s)
    finally:
        row.formula_id = original


def test_shared_zf_refuses_wrong_record_version(fresh_seeded_session):
    s = fresh_seeded_session
    row = s.scalar(select(AxiomRecord).join(Axiom).join(Namespace).where(Namespace.name == ZF_NAMESPACE))
    row.foundation_version = 'dem.lean.foundation@2.0.0'
    s.flush()
    with pytest.raises(ValueError, match='different foundation version'):
        seed_zf(s)


def test_shared_zf_refuses_wrong_symbol_shape_before_flush(fresh_seeded_session):
    s = fresh_seeded_session
    row = s.scalar(select(Symbol).join(Namespace).where(
        Namespace.name == ZF_NAMESPACE, Symbol.name == 'IsSet'))
    original = row.arity
    try:
        row.arity = 2
        with s.no_autoflush, pytest.raises(ValueError, match='different shape'):
            _ensure_symbols(s)
    finally:
        row.arity = original


def test_missing_record_is_incomplete_and_repaired(fresh_seeded_session):
    s = fresh_seeded_session
    row = s.scalar(select(AxiomRecord).join(Axiom).join(Namespace).where(Namespace.name == ZF_NAMESPACE))
    s.delete(row)
    s.flush()
    assert not is_zf_complete(s)
    assert len(seed_zf(s)) == 11
    assert is_zf_complete(s)
