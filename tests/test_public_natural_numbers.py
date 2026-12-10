import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import SharedVariable, Symbol, Theorem
from dem.db.seeds import public_natural_numbers
from dem.db.seeds.public_natural_numbers import RECURSION_STATEMENTS, STATEMENTS, register_definitions
from dem.errors import ProofValidationError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.package import check_release_dependencies
from dem.services.proof import ProofService
from dem.services.symbol import symbol_shape
from dem.services.theorem import TheoremService

from test_public_relations_maps import assert_definition

SEED_PHASE = "public_natural_numbers"
SPEC = json.loads((Path(__file__).parent / "fixtures/public-natural-numbers-spec.json").read_text(encoding="utf-8"))


def test_definitions_and_notation(fresh_seeded_session):
    s = fresh_seeded_session
    for definition in SPEC["definitions"]:
        assert_definition(s, definition)
    formula = FormulaService(s)
    for dss in ("0 = ∅", "succ(n) ∈ ω", "ω ⊂ u", "rec(X, a, g) = f",
                "IsMap(rec(X, a, g), ω, X)",
                "ev(rec(X, a, g), succ(n)) = ev(g, ev(rec(X, a, g), n))"):
        tokens = formula.parse_text(dss)[0]
        assert formula.parse_text(formula.print_text(tokens))[0] == tokens
    shapes = {}
    for symbol in s.scalars(select(Symbol)):
        assert symbol_shape(symbol) not in shapes, (symbol.name, shapes.get(symbol_shape(symbol)))
        shapes[symbol_shape(symbol)] = symbol.name


def test_statements_proof_dependencies_and_systems(fresh_seeded_session):
    s = fresh_seeded_session
    fs, ps, ts = FormulaService(s), ProofService(s), TheoremService(s)
    axs = AxiomService(s)
    systems = {name: axs.get_system_by_name(name).id for name in SPEC["systems"]}
    statements = (*STATEMENTS.values(), *RECURSION_STATEMENTS.values())
    assert [row["name"] for row in SPEC["theorems"]] == [name for name, _, _ in statements]
    for expected, (_, premises, conclusion) in zip(SPEC["theorems"], statements, strict=True):
        theorem = ts.get_by_name(expected["name"])
        proof, = ps.list_for_theorem(theorem.id)
        assert (theorem.public_id, fs.get(theorem.conclusion_formula_id).hash) == (expected["id"], expected["hash"])
        tokens = fs.parse_text(expected["dss"])[0]
        assert tokens == ps._tokens_for_formula(theorem.conclusion_formula_id) == fs.parse_text(conclusion)[0]
        assert [(form.hash, ps._tokens_for_formula(form.id)) for _, form in ts.list_premises(theorem.id)] == [
            (p["hash"], fs.parse_text(p["dss"])[0]) for p in expected["premises"]
        ] == [(p["hash"], fs.parse_text(text)[0]) for p, text in zip(expected["premises"], premises, strict=True)]
        assert proof.status == "verified"
        assert len(ps.list_steps(proof.id)) == expected["steps"] <= 200
        assert [name for name, sid in systems.items() if ps.is_valid_in_system(proof.id, sid)] == expected["valid"]
        assert sorted(a.name for a in ps.list_used_axioms(proof.id)) == expected["axioms"]
        assert ("パース公理" in expected["axioms"]) == (expected["name"] == STATEMENTS[21][0])
        assert "ZF選択公理" not in expected["axioms"]
        if expected["name"] in {name for name, _, _ in RECURSION_STATEMENTS.values()}:
            assert expected["valid"] == ["ZF", "ZFC", "MK"]
            assert "ZF冪集合公理" not in expected["axioms"]


@pytest.mark.content_mutation
@pytest.mark.parametrize(("name", "old", "new"), [
    ("ω", "IsSet(u) → ", ""),
    ("succ", "w ∈ a ∨ w = a", "w ∈ a"),
])
def test_definition_mutations_break_the_identity_pin(seed_snapshot_factory, monkeypatch, name, old, new):
    definitions = tuple((symbol, args, body.replace(old, new) if symbol == name else body, latex)
                        for symbol, args, body, latex in public_natural_numbers.DEFINITIONS)
    monkeypatch.setattr(public_natural_numbers, "DEFINITIONS", definitions)
    with seed_snapshot_factory.session("public_algebra", "sqlite") as s:
        register_definitions(s)
        expected = next(row for row in SPEC["definitions"] if row["name"] == name)
        with pytest.raises(AssertionError):
            assert_definition(s, expected)
        if name == "succ":
            proofs = public_natural_numbers.NaturalProofs(s)
            with pytest.raises((ValidationError, ProofValidationError)):
                proofs.seed_successor()
            assert not s.scalar(select(Theorem.id).where(Theorem.name == STATEMENTS[3][0]))


def _register_dependency_probe(session, name, premises, conclusion):
    ts, fs = TheoremService(session), FormulaService(session)
    changed = ts.register(
        name + "（変異）",
        fs.register(fs.parse_text(conclusion)[0]).id,
        [fs.register(fs.parse_text(text)[0]).id for text in premises],
    )
    changed.release_id = ts.get_by_name(name).release_id
    assert changed.release_id is not None
    session.flush()
    return changed


def test_shared_algebra_variable_is_inside_every_dependency_closure(fresh_seeded_session):
    s = fresh_seeded_session
    shared = s.scalar(select(Symbol).where(Symbol.name == "m"))
    assert shared.release_id is None and s.get(SharedVariable, shared.id) is not None
    name, premises, conclusion = STATEMENTS[15]
    changed = _register_dependency_probe(s, name, [text.replace("k", shared.name) for text in premises],
                                         conclusion.replace("k", shared.name))
    assert check_release_dependencies(s, changed.release_id) == []


def test_existing_release_version_change_is_detected():
    from public_release_ledger import check_tree

    root = Path(__file__).resolve().parents[1]

    def read(path):
        text = (root / path).read_text(encoding="utf-8")
        if path == "dem/db/seeds/public_packages.py":
            original = "\"name\": 'dem.public.algebra', \"version\": '2.1.0'"
            assert original in text
            return text.replace(original, original.replace("2.1.0", "2.1.1"))
        return text

    with pytest.raises(ValueError, match="fixture"):
        check_tree(read)


@pytest.mark.parametrize("missing", ["ZF無限公理", "ZF置換公理図式"])
def test_recursion_requires_zf_axiom(fresh_seeded_session, missing):
    s = fresh_seeded_session
    axs, ps, ts = AxiomService(s), ProofService(s), TheoremService(s)
    proof, = ps.list_for_theorem(ts.get_by_name(RECURSION_STATEMENTS["R1"][0]).id)
    zf = axs.get_system_by_name("ZF")
    assert ps.is_valid_in_system(proof.id, zf.id)
    axs.remove_from_system(zf.id, axs.get_by_name(missing).id)
    assert not ps.is_valid_in_system(proof.id, zf.id)


@pytest.mark.content_mutation
@pytest.mark.parametrize(("removed", "blocks_zero_proof"), [
    ("ev(f, 0) = a ∧ ", True),
    ("n ∈ ω → ", False),
])
def test_recursion_definition_mutation(seed_snapshot_factory, monkeypatch, removed, blocks_zero_proof):
    definitions = []
    for definition in public_natural_numbers.DEFINITIONS:
        name, params, body, latex = definition
        if name == "rec":
            assert removed in body
            definition = (name, params, body.replace(removed, "", 1), latex)
        definitions.append(definition)
    monkeypatch.setattr(public_natural_numbers, "DEFINITIONS", tuple(definitions))
    with seed_snapshot_factory.session("public_algebra", "sqlite") as s:
        if blocks_zero_proof:
            with pytest.raises(ValidationError, match="Builder theorem premise mismatch"):
                public_natural_numbers.seed_public_natural_numbers(s)
            assert not s.scalar(select(Theorem.id).where(Theorem.name == RECURSION_STATEMENTS["R3"][0]))
        else:
            register_definitions(s)
        expected = next(row for row in SPEC["definitions"] if row["name"] == "rec")
        with pytest.raises(AssertionError):
            assert_definition(s, expected)
