"""Mutation checks for ideals, subrings, and the kernel and image of ring maps."""

import shutil

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models import Proof, Theorem
from dem.db.seeds import public_ring_ideals_data, public_rings
from dem.db.seeds._variable_pool import ensure_variable
from dem.db.seeds.public_ring_ideals import RingIdealProofs
from dem.db.seeds.public_ring_ideals_data import ADDITIVE_R, ADDITIVE_S, IDEAL_GROUP, MULTIPLICATION
from dem.db.seeds.public_rings_data import ADDL, MULL
from dem.errors import ProofValidationError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService
from test_public_relations_maps import assert_definition
from test_public_rings import SPEC, STATEMENTS

SEED_PHASE = "public_rings"
PART_A = (public_ring_ideals_data, RingIdealProofs, "begin_ideal")


def fixture_engine(path):
    return make_engine("sqlite:///" + path.as_posix())


@pytest.fixture(scope="session")
def ring_mutation_snapshot(seed_snapshot_factory, tmp_path_factory):
    paths = tmp_path_factory.mktemp("ring-mutations")

    def snapshot(previous):
        destination = paths / f"before-{len(previous)}.db"
        if not destination.exists():
            source = snapshot(previous[:-1]) if previous else seed_snapshot_factory.sqlite.get("public_groups")
            shutil.copy2(source, destination)
            engine = fixture_engine(destination)
            try:
                with Session(engine) as session, session.begin():
                    if previous:
                        data, builder, _ = previous[-1]
                        public_rings.register_definitions(session, data.DEFINITIONS)
                        builder(session, "rings").seed()
                    else:
                        public_rings.register_definitions(session)
                        public_rings.RingProofs(session, "rings").seed()
                        ensure_variable(session, "I")
            finally:
                engine.dispose()
        return destination

    return snapshot


def assert_definition_mutation(session, monkeypatch, section, symbol, change, first_failure):
    data, builder_type, method = section
    altered = tuple((name, kind, params, change(body) if name == symbol else body, latex)
                    for name, kind, params, body, latex in data.DEFINITIONS)
    assert altered != data.DEFINITIONS
    public_rings.register_definitions(session, altered)
    with pytest.raises(AssertionError):
        assert_definition(session, next(row for row in SPEC["definitions"] if row["name"] == symbol))
    builder = builder_type(session, "rings")
    attempted = []
    begin = getattr(builder, method)

    def record(key):
        attempted.append(key)
        return begin(key)

    monkeypatch.setattr(builder, method, record)
    with pytest.raises((ProofValidationError, ValidationError, ValueError)):
        builder.seed()
    verified = set(session.scalars(select(Theorem.name).join(Proof).where(Proof.status == "verified")))
    assert attempted[-1] == first_failure
    assert {STATEMENTS[key][0] for key in attempted[:-1]} <= verified
    assert STATEMENTS[first_failure][0] not in verified


def run_definition_mutation(snapshot, tmp_path, monkeypatch, previous, section, symbol, change, first_failure):
    database = tmp_path/"mutation.db"
    shutil.copy2(snapshot(previous), database)
    engine = fixture_engine(database)
    try:
        with Session(engine) as session:
            assert_definition_mutation(session, monkeypatch, section, symbol, change, first_failure)
    finally:
        engine.dispose()


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "change", "first_failure"), [
    ("IsIdeal", lambda body: body.replace("(op(R, x, y) ∈ I ∧ op(R, y, x) ∈ I)", "op(R, x, y) ∈ I"), "ID2"),
    ("IsIdeal", lambda body: body.removeprefix(f"{IDEAL_GROUP} ∧ "), "ID1"),
    ("IsIdeal", lambda body: body.replace(IDEAL_GROUP, "IsSubgroup(I, R)"), "ID1"),
    ("IsSubring", lambda body: body.replace(ADDITIVE_R, "R"), "SR1"),
    ("IsSubring", lambda body: body.replace(f"(unit(R) ∈ S ∧ ({MULTIPLICATION}))", f"({MULTIPLICATION})"), "SR2"),
    ("IsSubring", lambda body: body.replace(f"(unit(R) ∈ S ∧ ({MULTIPLICATION}))", "unit(R) ∈ S"), "SR2"),
])
def test_definition_mutation(ring_mutation_snapshot, tmp_path, monkeypatch, symbol, change, first_failure):
    run_definition_mutation(ring_mutation_snapshot, tmp_path, monkeypatch, (), PART_A, symbol, change, first_failure)


def assert_replaying_changed_statement_fails(session, key, premise, replacement):
    ts, fs, ps = TheoremService(session), FormulaService(session), ProofService(session)
    theorem = ts.get_by_name(STATEMENTS[key][0])
    original, = ps.list_for_theorem(theorem.id)
    premises = [row.id for _, row in ts.list_premises(theorem.id)]
    conclusion = theorem.conclusion_formula_id
    changed_formula = fs.register(fs.parse_text(replacement)[0]).id
    if premise is None:
        conclusion = changed_formula
    else:
        premises[premise] = changed_formula
    changed = ts.register(theorem.name + "（変異）", conclusion, premises)
    proof = ps.create_proof(changed.id, name=changed.name)
    with pytest.raises((ValidationError, ProofValidationError)):
        for step, tokens in ps.reconstruct_steps(original.id):
            ps.add_step(proof.id, step, fs.register(tokens).id)
        ps.validate(proof.id)
    assert proof.status != "verified"


@pytest.mark.parametrize(("key", "replacement"), [
    ("RK2", f"IsGroupHom(f, {ADDITIVE_R}, {ADDITIVE_S})"),
    ("RK6", f"IsMap(f, Car(R), Car(S)) ∧ ({ADDL} ∧ {MULL})"),
])
def test_replaying_changed_statement_fails(fresh_seeded_session, key, replacement):
    assert_replaying_changed_statement_fails(fresh_seeded_session, key, 2, replacement)


def test_ideal_needs_extensionality(fresh_seeded_session):
    session = fresh_seeded_session
    axs, ts, ps = AxiomService(session), TheoremService(session), ProofService(session)
    proof, = ps.list_for_theorem(ts.get_by_name(STATEMENTS["ID11"][0]).id)
    zf = axs.get_system_by_name("ZF")
    assert ps.is_valid_in_system(proof.id, zf.id)
    axs.remove_from_system(zf.id, axs.get_by_name("ZF外延性公理").id)
    assert not ps.is_valid_in_system(proof.id, zf.id)
