import json
from pathlib import Path

import pytest

from dem.db.seeds import public_arithmetic
from dem.errors import FormulaValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService

from test_public_relations_maps import assert_definition, replace_step

SEED_PHASE = "public_arithmetic"
FIXTURES = Path(__file__).parent / "fixtures"
SPEC = json.loads((FIXTURES / "public-arithmetic-spec.json").read_text(encoding="utf-8"))


def test_definitions_and_infix_syntax(fresh_seeded_session):
    for definition in SPEC["definitions"]:
        assert_definition(fresh_seeded_session, definition)
    fs = FormulaService(fresh_seeded_session)
    assert fs.parse_text("n · m + n · k")[0] == fs.parse_text("(n · m) + (n · k)")[0]
    for symbol in ("+", "·", "^"):
        with pytest.raises(FormulaValidationError) as error:
            fs.parse_text(f"n {symbol} m {symbol} k")
        assert error.value.code == "formula.same_precedence_infix"


def test_statements_proofs_and_axiom_systems(fresh_seeded_session):
    s = fresh_seeded_session
    fs, ps, ts, axs = FormulaService(s), ProofService(s), TheoremService(s), AxiomService(s)
    systems = {name: axs.get_system_by_name(name).id for name in SPEC["systems"]}
    assert [row["key"] for row in SPEC["theorems"]] == list(public_arithmetic.STATEMENTS)
    for expected in SPEC["theorems"]:
        name, premises, conclusion = public_arithmetic.STATEMENTS[expected["key"]]
        assert (name, premises, conclusion) == (
            expected["name"], tuple(p["dss"] for p in expected["premises"]), expected["dss"],
        )
        theorem = ts.get_by_name(name)
        proof, = ps.list_for_theorem(theorem.id)
        formula = fs.get(theorem.conclusion_formula_id)
        assert (theorem.public_id, proof.public_id, formula.hash) == (expected["id"], expected["proof_id"], expected["hash"])
        for text, row in [(conclusion, formula), *zip(premises, (row for _, row in ts.list_premises(theorem.id)), strict=True)]:
            tokens = fs.parse_text(text)[0]
            assert ps._tokens_for_formula(row.id) == tokens == fs.parse_text(fs.print_text(tokens))[0]
        assert [row.hash for _, row in ts.list_premises(theorem.id)] == [p["hash"] for p in expected["premises"]]
        assert proof.status == "verified"
        assert len(ps.list_steps(proof.id)) == expected["steps"] <= 200
        assert [name for name, sid in systems.items() if ps.is_valid_in_system(proof.id, sid)] == expected["valid"] == ["ZF", "ZFC", "MK"]
        assert sorted(a.name for a in ps.list_used_axioms(proof.id)) == expected["axioms"]
        assert not {"パース公理", "ZF選択公理"} & set(expected["axioms"])


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "old", "new", "key"), [
    ("+", "⟨,⟩(y, succ(y))", "⟨,⟩(y, y)", "D2"),
    ("·", "rec(ω, 0,", "rec(ω, 1,", "D3"),
])
def test_wrong_definition_breaks_pin_and_derivation(
    fresh_seeded_session, seed_snapshot_factory, monkeypatch, symbol, old, new, key,
):
    from dem.services.definition import DefinitionService

    defs = tuple((name, params, body.replace(old, new) if name == symbol else body, latex, precedence)
                 for name, params, body, latex, precedence in public_arithmetic.DEFINITIONS)
    monkeypatch.setattr(public_arithmetic, "DEFINITIONS", defs)
    with seed_snapshot_factory.session("public_natural_numbers", "sqlite") as s:
        public_arithmetic.register_definitions(s)
        expected = next(d for d in SPEC["definitions"] if d["name"] == symbol)
        with pytest.raises(AssertionError):
            assert_definition(s, expected)
        ds, fs = DefinitionService(s), FormulaService(s)
        wrong = ds.get_axiom(ds.get_by_name(symbol).id)
        wrong_dss = fs.print_text(ProofService(s)._tokens_for_formula(wrong.formula_id))

    s = fresh_seeded_session
    fs, axs = FormulaService(s), AxiomService(s)
    wrong_name = f"{symbol} 算術定義の変異公理"
    axs.register(wrong_name, fs.register(fs.parse_text(wrong_dss)[0]).id)
    replace_step(s, public_arithmetic.STATEMENTS[key][0], f"{symbol} 定義公理", wrong_name)
