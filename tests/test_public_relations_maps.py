import json
from pathlib import Path

import pytest

from dem.db.models import Symbol
from dem.db.seeds.public_relation_definitions import DEFINITIONS, register_definitions

from dem.errors import FormulaValidationError, ProofValidationError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.definition import DefinitionService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService
from dem.types import AxiomStepInput, Substitution

SEED_PHASE = "public_class_relations"
SPEC = json.loads((Path(__file__).parent / "fixtures/public-relations-maps-spec.json").read_text(encoding="utf-8"))


def assert_definition(session, expected):
    ds, fs, ps = DefinitionService(session), FormulaService(session), ProofService(session)
    row = ds.get_by_name(expected["name"])
    axiom = ds.get_axiom(row.id)
    symbol = session.get(Symbol, row.new_symbol_id)
    assert (row.public_id, symbol.public_id, axiom.public_id, row.kind) == tuple(
        expected[key] for key in ("id", "symbol_id", "axiom_id", "kind")
    )
    assert (symbol.notation_kind, symbol.precedence, symbol.latex_template) == tuple(
        expected[key] for key in ("notation", "precedence", "latex")
    )
    tokens = ps._tokens_for_formula(axiom.formula_id)
    assert fs.get(axiom.formula_id).hash == expected["hash"]
    assert fs.print_text(tokens) == expected["dss"]
    assert fs.parse_text(expected["dss"])[0] == tokens


def test_definitions_and_notation(fresh_seeded_session):
    s = fresh_seeded_session
    for definition in SPEC["definitions"]:
        assert_definition(s, definition)
    formula = FormulaService(s)
    assert formula.parse_text("R ⊂ X × Y")[0] == formula.parse_text("R ⊂ (X × Y)")[0]
    for dss in ("a × b × c", "a ⊂ b ⊂ c"):
        with pytest.raises(FormulaValidationError):
            formula.parse_text(dss)


def test_statements_proof_dependencies_and_systems(fresh_seeded_session):
    s = fresh_seeded_session
    fs, ps, ts = FormulaService(s), ProofService(s), TheoremService(s)
    axs = AxiomService(s)
    systems = {name: axs.get_system_by_name(name).id for name in SPEC["systems"]}
    for expected in SPEC["theorems"]:
        theorem = ts.get_by_name(expected["name"])
        proof, = ps.list_for_theorem(theorem.id)
        assert (theorem.public_id, fs.get(theorem.conclusion_formula_id).hash) == (expected["id"], expected["hash"])
        tokens = fs.parse_text(expected["dss"])[0]
        assert tokens == ps._tokens_for_formula(theorem.conclusion_formula_id)
        assert fs.parse_text(fs.print_text(tokens))[0] == tokens
        assert [(form.hash, ps._tokens_for_formula(form.id)) for _, form in ts.list_premises(theorem.id)] == [
            (p["hash"], fs.parse_text(p["dss"])[0]) for p in expected["premises"]
        ]
        assert proof.status == "verified"
        assert len(ps.list_steps(proof.id)) == expected["steps"] <= 200
        assert [name for name, sid in systems.items() if ps.is_valid_in_system(proof.id, sid)] == expected["valid"]
        assert sorted(a.name for a in ps.list_used_axioms(proof.id)) == expected["axioms"]


def replace_step(session, theorem_name, old_axiom, new_axiom):
    ps, fs, axs = ProofService(session), FormulaService(session), AxiomService(session)
    theorem = TheoremService(session).get_by_name(theorem_name)
    original, = ps.list_for_theorem(theorem.id)
    steps = ps.reconstruct_steps(original.id)
    old_id = axs.get_by_name(old_axiom).id
    replacement = axs.get_by_name(new_axiom)
    index = next(i for i, (step, _) in enumerate(steps) if isinstance(step, AxiomStepInput) and step.axiom_id == old_id)
    steps[index] = (AxiomStepInput(replacement.id), ps.compute_substituted_tokens(replacement.formula_id, Substitution()))
    proof = ps.create_proof(theorem.id, name="R1 proof mutation")
    with pytest.raises(ProofValidationError):
        for step, tokens in steps:
            ps.add_step(proof.id, step, fs.register(tokens).id)
        ps.validate(proof.id)
    assert proof.status != "verified"


@pytest.mark.content_mutation
@pytest.mark.parametrize(("name","guard"), [
    ("IsRelation", "IsSet(R) ∧ "), ("IsMap", "y ∈ Y ∧ "), ("ev", "IsSet(w) ∧ "),
    ("Preimage", "IsSet(x) ∧ "), ("∘", "IsSet(y) ∧ "), ("id", "x ∈ X ∧ "),
])
def test_definition_guard_mutation_changes_hash(seed_snapshot_factory, monkeypatch, name, guard):
    with seed_snapshot_factory.session("public_mk", "sqlite") as s:
        from dem.db.seeds.public_unique_existence import seed_public_unique_existence
        from dem.db.seeds.public_relations import SetRelationProofs

        seed_public_unique_existence(s)
        mutated = tuple(
            (symbol, kind, params, body.replace(guard, ""), latex, precedence)
            if symbol == name else (symbol, kind, params, body, latex, precedence)
            for symbol, kind, params, body, latex, precedence in DEFINITIONS["relations"]
        )
        monkeypatch.setitem(DEFINITIONS, "relations", mutated)
        register_definitions(s, "relations")
        expected = next(row for row in SPEC["definitions"] if row["name"] == name)
        with pytest.raises(AssertionError):
            assert_definition(s, expected)
        if name == "IsRelation":
            builder = SetRelationProofs(s, "relations")
            builder.seed_subset()
            builder.seed_product()
            with pytest.raises(ValidationError, match="proposition substitution body must be a proposition"):
                builder.seed_set_relations()
        if name == "ev":
            # Without the guard, a proper class would satisfy the uniqueness clause.
            with pytest.raises(ValidationError, match="Builder MP mismatch"):
                SetRelationProofs(s, "relations").seed_values()
