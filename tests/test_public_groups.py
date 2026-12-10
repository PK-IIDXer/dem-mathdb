import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import AxiomSystem, Proof, Symbol, Theorem
from dem.db.seeds import public_groups
from dem.db.seeds.public_groups_data import ABELIAN_STATEMENTS, EVERY_INVERSE, EXISTS_INVERSE, HOM_MAP, STATEMENTS
from dem.db.seeds.public_set_tools import LOGIC
from dem.errors import ProofValidationError, ValidationError
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService

from test_public_relations_maps import assert_definition

SEED_PHASE = "public_groups"
FIXTURES = Path(__file__).parent / "fixtures"
SPEC = json.loads((FIXTURES / "public-groups-spec.json").read_text(encoding="utf-8"))
SET_SYSTEMS = {"ZF", "ZFC", "MK"}


def test_definitions_formulas_and_proofs(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    for expected in SPEC["definitions"]:
        assert_definition(session, expected)
    variable = session.scalar(select(Symbol).where(Symbol.name == SPEC["variable"]["name"]))
    assert variable.public_id == SPEC["variable"]["id"]
    normal_variable = session.scalar(select(Symbol).where(Symbol.name == SPEC["subgroup_variable"]["name"]))
    assert normal_variable.public_id == SPEC["subgroup_variable"]["id"]
    systems = {system.name: system.id for system in session.scalars(select(AxiomSystem).order_by(AxiomSystem.id))}
    assert list(systems) == SPEC["systems"]
    logic_hashes = {fs.register(fs.parse_text(text)[0]).hash for text in LOGIC.values()}
    statements = STATEMENTS | ABELIAN_STATEMENTS
    assert [row["key"] for row in SPEC["theorems"]] == list(statements)
    for expected in SPEC["theorems"]:
        key = expected["key"]
        name, premises, conclusion = statements[key]
        assert (name, premises, conclusion) == (expected["name"], tuple(row["dss"] for row in expected["premises"]),
                                                expected["dss"])
        theorem = ts.get_by_name(name)
        proof, = ps.list_for_theorem(theorem.id)
        formula = fs.get(theorem.conclusion_formula_id)
        assert (theorem.public_id, proof.public_id, formula.hash) == (expected["id"], expected["proof_id"], expected["hash"])
        source = zip(premises, (row for _, row in ts.list_premises(theorem.id)), strict=True)
        for text, row in [(conclusion, formula), *source]:
            tokens = fs.parse_text(text)[0]
            assert ps._tokens_for_formula(row.id) == tokens == fs.parse_text(fs.print_text(tokens))[0]
        assert [form.hash for _, form in ts.list_premises(theorem.id)] == [p["hash"] for p in expected["premises"]]
        assert proof.status == "verified"
        assert len(ps.list_steps(proof.id)) == expected["steps"] <= 200
        valid = [name for name, sid in systems.items() if ps.is_valid_in_system(proof.id, sid)]
        assert valid == expected["valid"]
        assert SET_SYSTEMS <= set(valid)
        axioms = ps.list_used_axioms(proof.id)
        names = sorted(axiom.name for axiom in axioms)
        assert names == expected["axioms"]
        assert not {"ZF選択公理", "ZF冪集合公理"} & set(names)
        # Values of carrier projections are set-valued even for untyped structures.
        assert ("パース公理" in names) == (key in {"H5", "H7", "H9"})
        nonlogical = [axiom for axiom in axioms if not axiom.name.endswith(" 定義公理")
                      and fs.get(axiom.formula_id).hash not in logic_hashes]
        if set(valid) - SET_SYSTEMS:
            assert nonlogical == []
        if any(axiom.name.startswith("ZF") for axiom in nonlogical):
            assert set(valid) == SET_SYSTEMS


DERIVATION_ORDER = (
    *list(STATEMENTS)[:19], 16, 19, 20, 21, 17, 18, "invertible_intro", *range(22, 28),
    *(f"H{i}" for i in range(1, 10)), "constant_map", "H10",
    "SG7", *(f"SG{i}" for i in (1, 2, 3, 4, 5, 6, 8, 9, 10)),
    *(f"NS{i}" for i in range(1, 6)),
    "K0", "K3", *(f"K{i}" for i in (1, 2, 4, 5, 6, 7, 8, 9, 10)),
)


@pytest.mark.content_mutation
def test_abelian_group_without_commutativity_rejects_its_proof(seed_snapshot_factory, monkeypatch):
    with seed_snapshot_factory.session("public_arithmetic", "sqlite") as session:
        public_groups.register_definitions(session)
        mutated = tuple(
            (name, kind, params, body.split(" ∧ ", 1)[0], latex)
            for name, kind, params, body, latex in public_groups.ABELIAN_DEFINITIONS
        )
        public_groups.register_definitions(session, mutated)
        expected, = (row for row in SPEC["definitions"] if row["name"] == "IsAbelianGroup")
        with pytest.raises(AssertionError):
            assert_definition(session, expected)
        builder = public_groups.GroupProofs(session, "groups")
        group_conclusion = builder.parse(ABELIAN_STATEMENTS["AG1"][2])
        project_left = builder.left
        monkeypatch.setattr(builder, "left", lambda line: (
            line if builder.tokens(line) == group_conclusion else project_left(line)
        ))
        with pytest.raises((ValidationError, ProofValidationError, ValueError)):
            builder.seed_abelian_groups()
        verified = set(session.scalars(select(Theorem.name).join(Proof).where(Proof.status == "verified")))
        assert {row[0] for row in ABELIAN_STATEMENTS.values()} & verified == {ABELIAN_STATEMENTS["AG1"][0]}


@pytest.mark.content_mutation
@pytest.mark.parametrize(("name", "old", "new", "failing"), [
    ("IsGroup", f" ∧ {EVERY_INVERSE}", "", 16),
    ("IsInvertible", EXISTS_INVERSE.replace("S", "G"), "(∃ h. (h ∈ Car(G) ∧ op(G, g, h) = unit(G)))", 2),
    ("IsGroup", EVERY_INVERSE, "(∀ g. (g ∈ Car(G) → inv(G, g) ∈ Car(G)))", 20),
    ("inv", "(op(G, y, x) = unit(G) ∧ q = ⟨,⟩(x, y))", "q = ⟨,⟩(x, y)", "relation_set"),
    ("inv", "q = ⟨,⟩(x, y)", "q = ⟨,⟩(y, x)", None),
    ("IsGroupHom", f"{HOM_MAP} ∧ ", "", "H1"),
    ("IsSubgroup", "(unit(G) ∈ S ∧ ", "",
     "SG2"),
    ("IsSubgroup", " ∧ (∀ x. (x ∈ S → inv(G, x) ∈ S))", "", "SG4"),
    ("IsNormalSubgroup", " ∧ " + STATEMENTS["NS3"][1][1], "", "NS2"),
    ("Ker", "x ∈ Car(G) ∧ ", "", "K0"),
    ("Ker", "unit(H)", "unit(G)", "K3"),
    ("IsSubgroup", "IsSet(S) ∧ (", "", "SG7"),
])
def test_definition_mutation(seed_snapshot_factory, monkeypatch, name, old, new, failing):
    mutated = []
    for symbol, kind, params, body, latex in public_groups.DEFINITIONS:
        if symbol == name:
            assert body.count(old) == 1
            body = body.replace(old, new)
            if failing in {"SG2", "SG4", "SG7"}:
                # Removing a clause also removes its enclosing conjunction.
                if failing == "SG4":
                    body = body.replace("((∀ x. ∀ y.", "(∀ x. ∀ y.")
                body = body[:-1]
        mutated.append((symbol, kind, params, body, latex))
    monkeypatch.setattr(public_groups, "DEFINITIONS", tuple(mutated))
    with seed_snapshot_factory.session("public_algebra", "sqlite") as session:
        public_groups.register_definitions(session)
        with pytest.raises(AssertionError):
            assert_definition(session, next(row for row in SPEC["definitions"] if row["name"] == name))
        builder = public_groups.GroupProofs(session, "groups")
        if failing == 20:
            # The weaker definition gives membership directly at theorem 19.
            # Pass that existing proof line through instead of projecting a conjunction.
            member = builder.parse(STATEMENTS[19][2])
            project_left = builder.left

            def left_or_membership(line):
                return line if builder.tokens(line) == member else project_left(line)

            monkeypatch.setattr(builder, "left", left_or_membership)
        if failing is None:
            builder.seed()
            end = len(STATEMENTS)
        else:
            with pytest.raises((ValidationError, ProofValidationError, ValueError)):
                builder.seed()
            end = DERIVATION_ORDER.index(failing)
        proved = set(session.scalars(select(Theorem.name).join(Proof, Proof.theorem_id == Theorem.id)
                                    .where(Proof.status == "verified")))
        assert {STATEMENTS[key][0] for key in DERIVATION_ORDER[:end]} <= proved
        if failing is not None:
            assert STATEMENTS[failing][0] not in proved
