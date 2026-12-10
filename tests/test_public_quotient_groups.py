"""Public quotient group content and proof regressions."""

import pytest
from sqlalchemy import select

from dem.db.models import AxiomSystem, Proof, Theorem
from dem.db.seeds import public_groups
from dem.errors import ProofValidationError, ValidationError
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService

from test_public_groups import SET_SYSTEMS, SPEC
from test_public_relations_maps import assert_definition

SEED_PHASE = "public_groups"


def test_quotient_groups_statements_and_verification(fresh_seeded_session):
    from dem.db.seeds.public_quotient_groups import QuotientGroupProofs

    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
    for row in SPEC["quotient_definitions"]:
        assert_definition(session, row)
    assert list(QuotientGroupProofs.quotient_groups) == [row["key"] for row in SPEC["quotient_theorems"]]
    for row in SPEC["quotient_theorems"]:
        name, premise_texts, conclusion = QuotientGroupProofs.quotient_groups[row["key"]]
        assert (name, premise_texts, conclusion) == (row["name"], tuple(p["dss"] for p in row["premises"]), row["dss"])
        theorem = ts.get_by_name(name)
        proof, = ps.list_for_theorem(theorem.id)
        assert (theorem.public_id, proof.public_id, proof.status) == (row["id"], row["proof_id"], "verified")
        premises = [formula for _, formula in ts.list_premises(theorem.id)]
        assert [formula.hash for formula in premises] == [p["hash"] for p in row["premises"]]
        conclusion_formula = fs.get(theorem.conclusion_formula_id)
        assert conclusion_formula.hash == row["hash"]
        for dss, formula in zip((*premise_texts, conclusion), (*premises, conclusion_formula), strict=True):
            tokens = fs.parse_text(dss)[0]
            assert tokens == ps._tokens_for_formula(formula.id) == fs.parse_text(fs.print_text(tokens))[0]
        assert len(ps.list_steps(proof.id)) == row["steps"] <= 200
        valid = [system.name for system in systems if ps.is_valid_in_system(proof.id, system.id)]
        assert valid == row["valid"]
        assert SET_SYSTEMS <= set(valid)
        assert sorted(axiom.name for axiom in ps.list_used_axioms(proof.id)) == row["axioms"]


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "original", "replacement", "failing"), [
    ("Cos", "(x ∈ Car(G) ∧ (y ∈ Car(G) ∧ (", "(y ∈ Car(G) ∧ (", "CSa"),
    ("Cos", "op(G, inv(G, x), y)", "op(G, x, inv(G, y))", "CSa"),
    ("QuotGroup", "QuotOp(Opr(G), Car(G), Cos(N, G))", "Opr(G)", "QG1"),
    ("IsGroupIso", " ∧ IsBijection(f, Car(G), Car(H))", "", "GI1"),
    ("Res", None, "mag(S, Opr(G))", "RSa"),
])
def test_quotient_group_definition_mutation(seed_snapshot_factory, symbol, original, replacement, failing):
    from dem.db.seeds.public_quotient_groups import QuotientGroupProofs
    from dem.db.seeds.public_quotient_groups_data import DEFINITIONS_A, DEFINITIONS_B

    changed = []
    for name, kind, parameters, body, latex in DEFINITIONS_A + DEFINITIONS_B:
        if name == symbol:
            body = body.replace(original, replacement) if original is not None else replacement
            if symbol == "Cos" and failing == "CSa" and original.startswith("("):
                body = body[:-1]
        changed.append((name, kind, parameters, body, latex))
    with seed_snapshot_factory.session("public_arithmetic", "sqlite") as session:
        public_groups.register_definitions(session)
        public_groups.GroupProofs(session, "groups").seed()
        public_groups.register_definitions(session, changed)
        with pytest.raises(AssertionError):
            assert_definition(session, next(row for row in SPEC["quotient_definitions"] if row["name"] == symbol))
        builder = QuotientGroupProofs(session, "groups")
        attempted = []
        begin = builder.begin_qg

        def record(key):
            attempted.append(key)
            return begin(key)

        builder.begin_qg = record
        with pytest.raises((ValidationError, ProofValidationError, ValueError)):
            builder.seed()
        proved = set(session.scalars(select(Theorem.name).join(Proof, Proof.theorem_id == Theorem.id)
                                     .where(Proof.status == "verified")))
        assert builder.quotient_groups[failing][0] not in proved
        assert attempted[-1] == failing
        assert {builder.quotient_groups[key][0] for key in attempted[:-1]} <= proved



def test_subgroup_premise_does_not_validate_congruence_proof(fresh_seeded_session):
    from dem.db.seeds.public_quotient_groups_data import STATEMENTS_A

    session = fresh_seeded_session
    ts, fs, ps = TheoremService(session), FormulaService(session), ProofService(session)
    theorem = ts.get_by_name(STATEMENTS_A["CS4"][0])
    original, = ps.list_for_theorem(theorem.id)
    premises = [formula.id for _, formula in ts.list_premises(theorem.id)]
    premises[1] = fs.register(fs.parse_text("IsSubgroup(N, G)")[0]).id
    changed = ts.register(theorem.name + "（変異）", theorem.conclusion_formula_id, premises)
    proof = ps.create_proof(changed.id, name="Coset congruence under the subgroup premise")
    with pytest.raises((ValidationError, ProofValidationError)):
        for step, tokens in ps.reconstruct_steps(original.id):
            ps.add_step(proof.id, step, fs.register(tokens).id)
        ps.validate(proof.id)
    assert proof.status != "verified"
