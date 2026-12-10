import json
from pathlib import Path

import pytest
from sqlalchemy import event, select

from dem.db.models import AxiomSystem, Package, PackageRelease, Proof, SharedVariable, Symbol, Theorem
from dem.db.seeds import public_rings, seed_public_rings_layer
from dem.db.seeds.public_rings_data import ADDL, DIST, MULL, STATEMENTS as BASE_STATEMENTS
from dem.errors import ProofValidationError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.package import check_release_dependencies, publish_release
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService
from test_public_relations_maps import assert_definition
from test_public_shared_variables import assert_ownership

SEED_PHASE = "public_rings"
FIXTURES = Path(__file__).parent / "fixtures"
SPEC = json.loads((FIXTURES / "public-rings-spec.json").read_text(encoding="utf-8"))
SET_SYSTEMS = {"ZF", "ZFC", "MK"}
STATEMENTS = BASE_STATEMENTS | {
    key: row for section in public_rings.EXTENSION_DATA for key, row in section.STATEMENTS.items()
}
DEFINITIONS = (*public_rings.DEFINITIONS,
               *(row for section in public_rings.EXTENSION_DATA for row in section.DEFINITIONS))


def test_definitions_formulas_and_proofs(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    assert [row["name"] for row in SPEC["definitions"]] == [row[0] for row in DEFINITIONS]
    for expected in SPEC["definitions"]:
        assert_definition(session, expected)
    for expected in (SPEC["variable"], *SPEC["new_variables"]):
        variable = session.scalar(select(Symbol).where(Symbol.name == expected["name"]))
        assert variable.public_id == expected["id"]
        assert variable.release_id is None
        assert session.get(SharedVariable, variable.id) is not None
    systems = {system.name: system.id for system in session.scalars(select(AxiomSystem).order_by(AxiomSystem.id))}
    assert list(systems) == SPEC["systems"]
    assert [row["key"] for row in SPEC["theorems"]] == list(STATEMENTS)

    for expected in SPEC["theorems"]:
        name, premises, conclusion = STATEMENTS[expected["key"]]
        assert (name, premises, conclusion) == (
            expected["name"], tuple(row["dss"] for row in expected["premises"]), expected["dss"],
        )
        theorem = ts.get_by_name(name)
        proof, = ps.list_for_theorem(theorem.id)
        formula = fs.get(theorem.conclusion_formula_id)
        assert (theorem.public_id, proof.public_id, formula.hash) == (expected["id"], expected["proof_id"], expected["hash"])
        premise_rows = [row for _, row in ts.list_premises(theorem.id)]
        for text, row in zip((conclusion, *premises), (formula, *premise_rows), strict=True):
            tokens = fs.parse_text(text)[0]
            assert ps._tokens_for_formula(row.id) == tokens == fs.parse_text(fs.print_text(tokens))[0]
        assert [row.hash for row in premise_rows] == [row["hash"] for row in expected["premises"]]
        assert proof.status == "verified"
        assert len(ps.list_steps(proof.id)) == expected["steps"] <= 200
        valid = [label for label, system_id in systems.items() if ps.is_valid_in_system(proof.id, system_id)]
        assert valid == expected["valid"] and SET_SYSTEMS <= set(valid)
        used = sorted(axiom.name for axiom in ps.list_used_axioms(proof.id))
        assert used == expected["axioms"]
        assert not {"ZF選択公理", "ZF冪集合公理"} & set(used)




def without_right_distributivity():
    left = DIST.split(" ∧ ", 1)[0]
    return left + ")" * (left.count("(") - left.count(")"))


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "failure"), [
    ("IsRing", "R4"),
    ("IsRingHom", "RH2"),
    ("IsRingHom", "RH1"),
    ("ℓadd", "RS0b"),
    ("zero", "R10"),
    ("IsRing", "R2"),
    ("IsCommRing", "CR2"),
])
def test_definition_mutation(seed_snapshot_factory, monkeypatch, symbol, failure):
    hom_map, identity = STATEMENTS["RH5"][1][:2]
    mutations = {
        "R4": lambda body: body.replace(DIST, without_right_distributivity()),
        "RH2": lambda _body: f"{hom_map} ∧ ({ADDL} ∧ {MULL})",
        "RH1": lambda _body: f"{identity} ∧ ({ADDL} ∧ {MULL})",
        "RS0b": lambda _body: "{}(∅)",
        "R10": lambda _body: "unit(R)",
        "R2": lambda body: body.replace(f"(IsMonoid(R) ∧ {DIST})", DIST),
        "CR2": lambda body: body.split(" ∧ ", 1)[0],
    }
    mutated = tuple((name, kind, params, mutations[failure](body) if name == symbol else body, latex)
                    for name, kind, params, body, latex in public_rings.DEFINITIONS)
    assert mutated != public_rings.DEFINITIONS
    monkeypatch.setattr(public_rings, "DEFINITIONS", mutated)
    with seed_snapshot_factory.session("public_groups", "sqlite") as session:
        public_rings.register_definitions(session)
        with pytest.raises(AssertionError):
            assert_definition(session, next(row for row in SPEC["definitions"] if row["name"] == symbol))
        builder = public_rings.RingProofs(session, "rings")

        if failure in {"R4", "CR2"}:
            # These earlier conclusions survive the mutation, with no conjunction to project.
            previous = {"R4": "R3", "CR2": "CR1"}[failure]
            conclusion = builder.parse(STATEMENTS[previous][2])
            project_left = builder.left

            def project_or_direct(line):
                return line if builder.tokens(line) == conclusion else project_left(line)

            monkeypatch.setattr(builder, "left", project_or_direct)
        elif failure == "R10":
            # Multiplicative identity also belongs to the carrier. Prove R9 from
            # the surviving multiplicative-monoid condition with the mutated zero.
            def multiplicative_identity_membership(ring, _reduct, _monoid, _same_carrier):
                monoid = builder.ring("R2", 0)
                unit = builder.algebra(13, monoid, G=ring)
                equality = builder.sym(builder.definition("zero", ring))
                return builder.replace_equal(equality, unit, lambda t: builder.member(t, builder.carrier(ring)))

            monkeypatch.setattr(builder, "zero_membership", multiplicative_identity_membership)

        with pytest.raises((ValidationError, ProofValidationError, ValueError)):
            builder.seed()
        verified = set(session.scalars(select(Theorem.name).join(Proof, Proof.theorem_id == Theorem.id)
                                       .where(Proof.status == "verified")))
        order = list(BASE_STATEMENTS)
        expected_prefix = {STATEMENTS[key][0] for key in order[:order.index(failure)]}
        assert (set(public_rings.RING_THEOREM_NAMES) & verified) == expected_prefix
        assert session.scalar(select(Theorem).where(Theorem.name == STATEMENTS[failure][0])) is None


