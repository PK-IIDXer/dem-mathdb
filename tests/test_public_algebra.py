import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import Proof, Symbol, Theorem
from dem.db.seeds import public_algebra
from dem.db.seeds.public_algebra import AlgebraProofs, STATEMENTS, register_definitions
from dem.errors import ProofValidationError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import symbol_shape
from dem.services.theorem import TheoremService

from test_public_relations_maps import assert_definition

SEED_PHASE = "public_algebra"
SPEC = json.loads((Path(__file__).parent / "fixtures/public-algebra-spec.json").read_text(encoding="utf-8"))


def test_definitions_and_notation(fresh_seeded_session):
    s = fresh_seeded_session
    for definition in SPEC["definitions"]:
        assert_definition(s, definition)
    formula = FormulaService(s)
    for dss in ("op(G, op(G, x, y), z) = op(G, x, op(G, y, z))", "IsMonoid(G)"):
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
    assert [row["name"] for row in SPEC["theorems"]] == [name for name, _, _ in STATEMENTS]
    for expected, (_, premises, conclusion) in zip(SPEC["theorems"], STATEMENTS, strict=True):
        theorem = ts.get_by_name(expected["name"])
        proof, = ps.list_for_theorem(theorem.id)
        assert (theorem.public_id, proof.public_id, fs.get(theorem.conclusion_formula_id).hash) == (
            expected["id"], expected["proof_id"], expected["hash"],
        )
        tokens = fs.parse_text(expected["dss"])[0]
        assert tokens == ps._tokens_for_formula(theorem.conclusion_formula_id) == fs.parse_text(conclusion)[0]
        assert [(form.hash, ps._tokens_for_formula(form.id)) for _, form in ts.list_premises(theorem.id)] == [
            (p["hash"], fs.parse_text(p["dss"])[0]) for p in expected["premises"]
        ] == [(p["hash"], fs.parse_text(text)[0]) for p, text in zip(expected["premises"], premises, strict=True)]
        assert proof.status == "verified"
        assert len(ps.list_steps(proof.id)) == expected["steps"] <= 200
        assert [name for name, sid in systems.items() if ps.is_valid_in_system(proof.id, sid)] == expected["valid"]
        assert sorted(a.name for a in ps.list_used_axioms(proof.id)) == expected["axioms"]
        assert not {"パース公理", "ZF選択公理"} & set(expected["axioms"])


DERIVATION_ORDER = (21, 1, 2, *range(3, 10), 22, 10, 11, *range(12, 18), 23, 18, 19, 20)


@pytest.mark.content_mutation
@pytest.mark.parametrize(("name", "old", "new", "failing"), [
    ("IsSemigroup", "op(G, op(G, x, y), z) = op(G, x, op(G, y, z))",
     "op(G, x, y) = op(G, y, x)", 8),
    ("IsSemigroup", "IsSet(Car(G)) ∧ (", "(", 5),
    ("op", "⟨,⟩(x, y)", "⟨,⟩(y, x)", 3),
    ("Opr", "ℓop", "ℓcar", 2),
    ("ℓop", "{}(∅)", "∅", 21),
    ("IsMonoid", "(unit(G) ∈ Car(G) ∧ ", "(", 13),
    ("IsMonoid", "(op(G, x, unit(G)) = x ∧ op(G, unit(G), x) = x)",
     "op(G, unit(G), x) = x", 14),
    ("IsMonoid", "IsSemigroup(G) ∧ ", "", 12),
    ("IsMonoid", "x ∈ Car(G) → ", "", 14),
    ("unit", "∧ z ∈ e", "∧ ((∀ w. ((w ∈ Car(G) ∧ (∀ x. (x ∈ Car(G) → "
     "(op(G, w, x) = x ∧ op(G, x, w) = x)))) → w = e)) ∧ z ∈ e)", None),
])
def test_definition_mutation_is_rejected(seed_snapshot_factory, monkeypatch, name, old, new, failing):
    mutated = []
    for symbol, kind, params, body, latex in public_algebra.DEFINITIONS:
        if symbol == name:
            assert body.count(old) == 1
            body = body.replace(old, new)
        mutated.append((symbol, kind, params, body, latex))
    monkeypatch.setattr(public_algebra, "DEFINITIONS", tuple(mutated))
    with seed_snapshot_factory.session("public_class_relations", "sqlite") as s:
        register_definitions(s)
        expected = next(row for row in SPEC["definitions"] if row["name"] == name)
        with pytest.raises(AssertionError):
            assert_definition(s, expected)
        if failing is None:
            # This extra uniqueness clause changes the definition's pin.
            return
        proofs = AlgebraProofs(s, public_algebra.PACKAGE)
        with pytest.raises((ValidationError, ProofValidationError, ValueError)):
            proofs.seed_projections()
            proofs.seed_operations()
            proofs.seed_semigroups()
            proofs.seed_examples()
            proofs.seed_monoids()
        names = [STATEMENTS[index - 1][0] for index in DERIVATION_ORDER]
        index = DERIVATION_ORDER.index(failing)
        proved = set(s.scalars(select(Theorem.name).join(Proof, Proof.theorem_id == Theorem.id)
                               .where(Proof.status == "verified")))
        assert set(names[:index]) <= proved
        assert names[index] not in proved
