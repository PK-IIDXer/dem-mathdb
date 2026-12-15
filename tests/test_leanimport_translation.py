"""Canonical Expr translation and the deliberately isolated inverse path."""

from __future__ import annotations

import copy
import inspect
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from dem.services.formula import FormulaService
from scripts.leanimport import extract, reverse, translator
from scripts.leanimport.importer import _tokens
from scripts.leanimport.mapping import load

SEED_PHASE = "lean_vocabulary"
SEED_DATABASE = "sqlite"
ROOT = Path(__file__).resolve().parents[1]
MAPPING = ROOT / "leanimport" / "mapping" / "mathlib-v4.33.1.json"


def _level(kind: str, **items) -> dict:
    return {"kind": kind, **items}


PROP = {"kind": "sort", "level": _level("zero")}
TYPE = {"kind": "sort", "level": _level("succ", of=_level("zero"))}


def _const(name: str) -> dict:
    return {"kind": "const", "name": name, "levels": []}


def _bvar(index: int) -> dict:
    return {"kind": "bvar", "index": index}


def _app(head: str | dict, *args: dict) -> dict:
    result = _const(head) if isinstance(head, str) else head
    for arg in args:
        result = {"kind": "app", "fn": result, "arg": arg}
    return result


def _forall(name: str, type_: dict, body: dict, binder_info: str = "implicit") -> dict:
    return {
        "kind": "forall",
        "name": name,
        "binder_info": binder_info,
        "type": type_,
        "body": body,
    }


def _lambda(name: str, type_: dict, body: dict) -> dict:
    return {
        "kind": "lambda",
        "name": name,
        "binder_info": "explicit",
        "type": type_,
        "body": body,
    }


def _translate(expr: dict) -> dict:
    return translator.translate({"name": "test", "expr": expr, "axioms": []}, load(MAPPING))


def test_extractor_hashes_versioned_expr_json_not_pretty_printed_source() -> None:
    left = {"kind": "const", "name": "False", "levels": []}
    assert extract.expr_hash(left) == extract.expr_hash(
        {"levels": [], "name": "False", "kind": "const"}
    )
    assert translator.VERSION == "isset.expr-v1.canonical-v3.axioms-v1.numerals-v1"
    assert "delta" not in inspect.getsource(translator).lower()


def test_type_and_exists_guards_have_one_canonical_shape() -> None:
    equality = _app("Eq", _bvar(1), _bvar(0), _bvar(0))
    existential = _app("Exists", _bvar(0), _lambda("x", _bvar(0), equality))
    result = _translate(_forall("α", TYPE, existential))
    assert result["accepted"]
    outer = result["formula"]
    assert outer["kind"] == "forall"
    roles = load(MAPPING).translation_roles
    assert outer["body"]["public_id"] == roles["implies"]
    assert outer["body"]["children"][0] == {"kind": "symbol", "public_id": roles["is_set"], "children": [{"kind": "bound", "index": 0}]}
    exists = outer["body"]["children"][1]
    assert exists["kind"] == "exists"
    assert exists["body"]["public_id"] == load(MAPPING).translation_roles["and"]
    guard = exists["body"]["children"][0]
    assert guard["public_id"] == roles["is_set"]
    assert exists["body"]["children"][1]["children"][0]["public_id"] == roles["member"]


def test_leading_prop_binders_are_p1() -> None:
    # Leading Prop binders are the P1 schema prefix.
    expr = _forall(
        "a", PROP, _forall("b", PROP, _app("And", _bvar(1), _bvar(0)))
    )
    result = _translate(expr)
    assert result["accepted"]
    assert [row["encoding"] for row in result["prop_encoding"]] == ["P1", "P1"]

    inner = _translate(
        _app("And", _const("True"), _forall("b", PROP, _bvar(0)))
    )
    assert inner["accepted"]
    assert [row["encoding"] for row in inner["prop_encoding"]] == ["P2"]


def test_proof_argument_is_kept_as_implication_and_dependent_use_is_rejected() -> None:
    proposition = _const("False")
    independent = _forall("h", proposition, proposition, "explicit")
    result = _translate(independent)
    assert result["accepted"]
    assert result["formula"]["public_id"] == load(MAPPING).translation_roles["implies"]

    dependent = _forall("h", proposition, _bvar(0), "explicit")
    rejected = _translate(dependent)
    assert not rejected["accepted"]
    assert "proof" in rejected["rejection_reason"]


def test_universe_and_missing_constants_are_reasoned_rejections() -> None:
    universe = _translate(_app("Cardinal.lift", _const("x")))
    assert not universe["accepted"]
    assert universe["rejection_reason"] == "宇宙"
    assert universe["missing_constants"] == ["Cardinal.lift"]

    missing = _translate(_app("Nat.add", _const("x"), _const("y")))
    assert not missing["accepted"]
    assert missing["missing_constants"] == ["Nat.add"]


def test_exists_unique_heq_univ_and_numerals_have_rules() -> None:
    unique_predicate = _lambda(
        "x", _bvar(0), _app("Eq", _bvar(1), _bvar(0), _bvar(0))
    )
    unique = _translate(
        _forall("α", TYPE, _app("ExistsUnique", _bvar(0), unique_predicate))
    )
    assert unique["accepted"]
    assert unique["formula"]["body"]["children"][1]["kind"] == "exists"

    heq = _translate(
        _forall(
            "α",
            TYPE,
            _forall(
                "x",
                _bvar(0),
                _app("HEq", _bvar(1), _bvar(0), _bvar(1), _bvar(0)),
            ),
        )
    )
    assert heq["accepted"]

    univ = _translate(
        _forall(
            "α",
            TYPE,
            _app("Eq", _app("Set", _bvar(0)), _app("Set.univ", _bvar(0)), _app("Set.univ", _bvar(0))),
        )
    )
    assert univ["accepted"]

    numeral = {
        "kind": "literal",
        "literal": {"kind": "nat", "value": "3"},
    }
    of_nat = _app("OfNat.ofNat", _const("Nat"), numeral, _app("instOfNatNat", numeral))
    numeric = _translate(_app("Eq", _const("Nat"), of_nat, of_nat))
    assert numeric["accepted"]
    assert str(numeric["formula"]).count(load(MAPPING).translation_roles["succ"]) == 6


def test_inverse_module_is_isolated_from_sources_names_and_forward_ir(
    fresh_seeded_session: Session,
) -> None:
    source = inspect.getsource(reverse)
    assert "translator" not in source
    assert "extract" not in source
    assert "declaration" not in source
    assert "source_statement" not in source

    expr = _forall("α", TYPE, _app("Eq", _bvar(0), _app("Set.univ", _bvar(0)), _app("Set.univ", _bvar(0))))
    translated = _translate(expr)
    formula = FormulaService(fresh_seeded_session).register(
        _tokens(fresh_seeded_session, translated["formula"])
    )
    fresh_seeded_session.commit()
    database = Path(fresh_seeded_session.get_bind().url.database or "")
    rendered = reverse.render(database, MAPPING, formula.id)
    assert "∀ {α : Type}" in rendered


def test_inverse_rejects_noncanonical_universal_guard(
    fresh_seeded_session: Session,
) -> None:
    roles = load(MAPPING).translation_roles
    malformed = {
        "kind": "forall",
        "public_id": roles["forall"],
        "body": {
            "kind": "forall",
            "public_id": roles["forall"],
            "body": {"kind": "symbol", "public_id": roles["false"], "children": []},
        },
    }
    formula = FormulaService(fresh_seeded_session).register(
        _tokens(fresh_seeded_session, malformed)
    )
    fresh_seeded_session.commit()
    database = Path(fresh_seeded_session.get_bind().url.database or "")
    with pytest.raises(reverse.ReverseError, match="guard"):
        reverse.render(database, MAPPING, formula.id)


def test_inverse_rejects_exists_guard_with_implication(
    fresh_seeded_session: Session,
) -> None:
    equality = _app("Eq", _bvar(1), _bvar(0), _bvar(0))
    existential = _app("Exists", _bvar(0), _lambda("x", _bvar(0), equality))
    translated = _translate(_forall("α", TYPE, existential))
    assert translated["accepted"]
    weakened = copy.deepcopy(translated["formula"])
    weakened["body"]["children"][1]["body"]["public_id"] = load(MAPPING).translation_roles[
        "implies"
    ]
    formula = FormulaService(fresh_seeded_session).register(
        _tokens(fresh_seeded_session, weakened)
    )
    fresh_seeded_session.commit()
    database = Path(fresh_seeded_session.get_bind().url.database or "")
    with pytest.raises(reverse.ReverseError, match="guard"):
        reverse.render(database, MAPPING, formula.id)


@pytest.mark.parametrize("mutation", ["missing", "wrong_variable"])
def test_inverse_requires_the_bound_variables_own_sethood_guard(
    fresh_seeded_session: Session, mutation: str,
) -> None:
    expression = _forall("α", TYPE, _forall("x", _bvar(0),
        _app("Eq", _bvar(1), _bvar(0), _bvar(0))))
    translated = _translate(expression)
    assert translated["accepted"]
    malformed = copy.deepcopy(translated["formula"])
    inner = malformed["body"]["children"][1]
    if mutation == "missing":
        inner["body"] = inner["body"]["children"][1]
    else:
        inner["body"]["children"][0]["children"][0]["index"] = 1
    formula = FormulaService(fresh_seeded_session).register(_tokens(fresh_seeded_session, malformed))
    fresh_seeded_session.commit()
    database = Path(fresh_seeded_session.get_bind().url.database or "")
    with pytest.raises(reverse.ReverseError, match="guard"):
        reverse.render(database, MAPPING, formula.id)


def test_separation_continuation_roundtrips_and_weakened_arrow_is_rejected(
    fresh_seeded_session: Session,
) -> None:
    predicate = _lambda(
        "z", _bvar(0), _app("Eq", _bvar(1), _bvar(0), _bvar(0))
    )
    expression = _forall(
        "α",
        TYPE,
        _app(
            "Eq",
            _app("Set", _bvar(0)),
            predicate,
            _app("Set.univ", _bvar(0)),
        ),
    )
    translated = _translate(expression)
    assert translated["accepted"]
    roles = load(MAPPING).translation_roles
    continuation = translated["formula"]["body"]["children"][1]
    assert continuation["kind"] == "forall"
    characteristic = continuation["body"]["children"][1]["children"][0]["body"]
    assert characteristic["public_id"] == roles["iff"]

    formula = FormulaService(fresh_seeded_session).register(
        _tokens(fresh_seeded_session, translated["formula"])
    )
    fresh_seeded_session.commit()
    database = Path(fresh_seeded_session.get_bind().url.database or "")
    assert "{z" in reverse.render(database, MAPPING, formula.id)

    weakened = copy.deepcopy(translated["formula"])
    weakened["body"]["children"][1]["body"]["children"][1]["children"][0]["body"]["public_id"] = roles[
        "implies"
    ]
    weak_formula = FormulaService(fresh_seeded_session).register(
        _tokens(fresh_seeded_session, weakened)
    )
    fresh_seeded_session.commit()
    with pytest.raises(reverse.ReverseError, match="guard"):
        reverse.render(database, MAPPING, weak_formula.id)


def _group_statement(*, binder_info: str = "instance", operation: str = "Mul.mul") -> dict:
    group = _app("Group", _bvar(0))
    x = _bvar(0)
    applied = _app(operation, _bvar(2), _bvar(1), x, x)
    equality = _app("Eq", _bvar(2), applied, applied)
    return _forall(
        "α",
        TYPE,
        _forall(
            "inst",
            group,
            _forall("x", _bvar(1), equality),
            binder_info,
        ),
    )


def test_structure_instance_has_one_guarded_canonical_shape(
    fresh_seeded_session: Session,
) -> None:
    mapping = load(MAPPING)
    translated = _translate(_group_statement())
    assert translated["accepted"]
    group = next(item for item in mapping.structures.classes if item.lean_class == "Group")
    instance_quantifier = translated["formula"]["body"]["children"][1]
    assert instance_quantifier["body"]["children"][0]["public_id"] == mapping.translation_roles["is_set"]
    guard = instance_quantifier["body"]["children"][1]["children"][0]
    assert guard["public_id"] == group.predicate_public_id
    assert guard["children"][1] == {"kind": "bound", "index": 0}

    formula = FormulaService(fresh_seeded_session).register(
        _tokens(fresh_seeded_session, translated["formula"])
    )
    fresh_seeded_session.commit()
    database = Path(fresh_seeded_session.get_bind().url.database or "")
    rendered = reverse.render(database, MAPPING, formula.id)
    assert "[v1 : Group α]" in rendered
    assert "*" in rendered


def test_explicit_structure_instance_and_excluded_field_are_reasoned_rejections() -> None:
    explicit = _translate(_group_statement(binder_info="explicit"))
    assert not explicit["accepted"]
    assert explicit["rejection_reason"] == "明示 binder の instance 引数"

    excluded = _translate(_group_statement(operation="HDiv.hDiv"))
    assert not excluded["accepted"]
    assert excluded["rejection_reason"] == "除外 field div を文が使用"

# Real extracted Expr trees from Mathlib v4.33.1; no local Mathlib needed in CI.
def _accepted_sources() -> list[dict]:
    import json
    return json.loads((ROOT / 'tests/fixtures/leanimport_accepted.json').read_text(encoding='utf-8'))['rows']


@pytest.mark.parametrize('source', _accepted_sources(), ids=lambda row: row['name'])
def test_current_seven_standard_axiom_statements_are_accepted(source: dict) -> None:
    assert translator.translate(source, load(MAPPING))['accepted']


@pytest.mark.parametrize('axioms', [[], ['propext'], ['Classical.choice'], ['Quot.sound'],
    ['propext', 'Classical.choice'], ['propext', 'Quot.sound'],
    ['Classical.choice', 'Quot.sound'], ['propext', 'Classical.choice', 'Quot.sound']])
def test_standard_axiom_subsets_are_accepted(axioms: list[str]) -> None:
    row = copy.deepcopy(_accepted_sources()[0])
    row['axioms'] = axioms
    assert translator.translate(row, load(MAPPING))['accepted']


@pytest.mark.parametrize('axioms,missing', [
    (['propext', 'sorryAx'], ['sorryAx']),
    (['demLeakAx'], ['demLeakAx']),
    (['Lean.ofReduceBool'], ['Lean.ofReduceBool']),
    (['Lean.trustCompiler'], ['Lean.trustCompiler']),
    (['z.custom', 'sorryAx', 'z.custom'], ['sorryAx', 'z.custom']),
])
def test_untrusted_lean_axioms_are_rejected_and_reported(axioms, missing) -> None:
    from scripts.leanimport import dry_run
    mapping = load(MAPPING)
    source = copy.deepcopy(_accepted_sources()[0])
    source['axioms'] = axioms
    result = translator.translate(source, mapping)
    assert not result['accepted']
    assert result['formula'] is None
    assert result['rejection_reason'] == 'Lean の公理'
    assert result['missing_constants'] == missing
    report = dry_run.summarize({'rows': [{'source': source, 'translation': result}]}, mapping=mapping)
    assert report['rejection_reasons'] == [{'reason': 'Lean の公理', 'count': 1}]
    gates = report['all_gates']['statements'][0]['gates']
    assert set(missing) <= set(gates)
    assert 'mechanism:Lean の公理' in gates
    assert all(item['count'] == 0 for item in report['all_gates']['single_range_unlocks'])


def test_missing_lean_axioms_are_rejected_and_reported() -> None:
    from scripts.leanimport import dry_run
    source = copy.deepcopy(_accepted_sources()[0])
    del source['axioms']
    mapping = load(MAPPING)
    result = translator.translate(source, mapping)
    assert not result['accepted']
    assert result['rejection_reason'] == 'Lean の公理'
    assert result['missing_constants'] == []
    report = dry_run.summarize({'rows': [{'source': source, 'translation': result}]}, mapping=mapping)
    assert report['rejection_reasons'] == [{'reason': 'Lean の公理', 'count': 1}]
    assert report['all_gates']['statements'][0]['gates'] == ['mechanism:Lean の公理']


@pytest.mark.parametrize('axioms', [None, 'propext', {}, [None], ['']])
def test_malformed_lean_axiom_metadata_is_rejected(axioms) -> None:
    source = copy.deepcopy(_accepted_sources()[0])
    source['axioms'] = axioms
    result = translator.translate(source, load(MAPPING))
    assert not result['accepted']
    assert result['rejection_reason'] == 'Lean の公理'


def _nat_literal(value: str) -> dict:
    return {"kind": "literal", "literal": {"kind": "nat", "value": value}}


def _numeral_equality(value: str, type_name: str = "Nat", instance: dict | None = None) -> dict:
    literal = _nat_literal(value)
    inst = instance if instance is not None else _app("instOfNatNat", literal)
    term = _app("OfNat.ofNat", _const(type_name), literal, inst)
    return _app("Eq", _const(type_name), term, term)


@pytest.mark.parametrize("value", [0, 1, 5, translator.MAX_NAT_LITERAL])
def test_bounded_standard_nat_numeral(value: int) -> None:
    result = _translate(_numeral_equality(str(value)))
    assert result["accepted"]
    assert str(result["formula"]).count(load(MAPPING).translation_roles["succ"]) == 2 * value


def test_nat_numeral_above_limit_is_rejected() -> None:
    result = _translate(_numeral_equality(str(translator.MAX_NAT_LITERAL + 1)))
    assert not result["accepted"]
    assert result["rejection_reason"] == "数字が大きすぎる"


@pytest.mark.parametrize("type_name", ["Int", "Real"])
def test_non_nat_numeral_is_rejected(type_name: str) -> None:
    result = _translate(_numeral_equality("5", type_name))
    assert not result["accepted"]
    assert result["rejection_reason"] == "数字の型が Nat でない"
    assert result["missing_constants"] == [type_name]


@pytest.mark.parametrize("instance", [
    _const("myInst"), _const("instOfNatNat"),
    _app("instOfNatNat", _nat_literal("4")),
    _app("instOfNatNat", _nat_literal("5"), _nat_literal("5")),
])
def test_nonstandard_nat_numeral_instance_is_rejected(instance: dict) -> None:
    result = _translate(_numeral_equality("5", instance=instance))
    assert not result["accepted"]
    assert result["rejection_reason"] == "数字のインスタンスが標準でない"


@pytest.mark.parametrize("type_name", ["Nat", "Int", "Real"])
def test_scientific_numeral_is_rejected(type_name: str) -> None:
    term = _app("OfScientific.ofScientific", _const(type_name), _const("scientificInst"),
                _nat_literal("15"), _const("Bool.true"), _nat_literal("1"))
    result = _translate(_app("Eq", _const(type_name), term, term))
    assert not result["accepted"]
    assert result["rejection_reason"] == "小数の数字"


def test_5000_digit_nat_numeral_is_reasoned_rejection() -> None:
    result = _translate(_numeral_equality("9" * 5000))
    assert not result["accepted"]
    assert result["rejection_reason"] == "数字が大きすぎる"


@pytest.mark.parametrize("value", ["", "-1", "+5", "05", "5.0", "５", None, 5])
def test_malformed_nat_numeral_is_reasoned_rejection(value) -> None:
    result = _translate(_numeral_equality(value))
    assert not result["accepted"]
    assert result["rejection_reason"] in {"数字の値が不正", "数字が大きすぎる"}


@pytest.mark.parametrize("value", ["0", "1"])
def test_structure_bound_zero_one_numerals_keep_instance_path(value: str) -> None:
    term = _app("OfNat.ofNat", _bvar(1), _nat_literal(value), _bvar(0))
    expr = _forall("α", TYPE, _forall("inst", _app("Semiring", _bvar(0)),
                    _app("Eq", _bvar(1), term, term), "instance"))
    assert _translate(expr)["accepted"]
