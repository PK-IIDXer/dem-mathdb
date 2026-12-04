import json
from pathlib import Path

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from beta_fixture import base_phase
from dem.db.engine import make_engine
from dem.db.models import AxiomSystem, Base, Package, PackageRelease, Proof, SharedVariable, Symbol, Theorem
from dem.db.seeds import public_rings, seed_all
from dem.db.seeds.public_rings_data import ADDL, DIST, MULL, STATEMENTS
from dem.errors import ProofValidationError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.package import check_release_dependencies, publish_release
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService
from scripts.workspace_import import import_workspace
from test_public_relations_maps import assert_definition
from test_public_shared_variables import assert_ownership
from webapi.workspace_export import WorkspaceExportMetadata, write_workspace_export

SEED_PHASE = "public_rings"
FIXTURES = Path(__file__).parent / "fixtures"
SPEC = json.loads((FIXTURES / "public-rings-spec.json").read_text(encoding="utf-8"))
SET_SYSTEMS = {"ZF", "ZFC", "MK"}


def test_definitions_formulas_and_proofs(fresh_seeded_session):
    session = fresh_seeded_session
    fs, ps, ts = FormulaService(session), ProofService(session), TheoremService(session)
    assert [row["name"] for row in SPEC["definitions"]] == [row[0] for row in public_rings.DEFINITIONS]
    for expected in SPEC["definitions"]:
        assert_definition(session, expected)
    variable = session.scalar(select(Symbol).where(Symbol.name == SPEC["variable"]["name"]))
    assert variable.public_id == SPEC["variable"]["id"]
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


def test_releases_and_quiet_seed(fresh_seeded_session):
    session = fresh_seeded_session
    assert_ownership(session, SEED_PHASE)
    expected = {}
    for name in ("relations-maps", "algebra", "zfc-mk", "natural-numbers", "arithmetic", "groups", "rings"):
        spec = json.loads((FIXTURES / f"public-{name}-spec.json").read_text(encoding="utf-8"))
        expected.update(spec.get("digests", {}))
        expected.update(spec.get("release_digests", {}))
    actual = {}
    for release in session.scalars(select(PackageRelease).order_by(PackageRelease.id)):
        assert not check_release_dependencies(session, release.id)
        package = session.get(Package, release.package_id)
        if package.name == "dem.public.rings":
            assert release.manifest["depends"] == {"dem.public.groups": "=1.0.0"}
        actual[f"{package.name}@{release.version}"] = publish_release(session, release.id).content_digest
    assert len(actual) == 14
    assert actual == expected
    session.flush()

    statements = []

    def record(_conn, _cursor, statement, _params, _context, _many):
        statements.append(statement.split()[0].upper())

    session.connection()
    event.listen(session.get_bind(), "before_cursor_execute", record)
    try:
        summary = seed_all(session)
    finally:
        event.remove(session.get_bind(), "before_cursor_execute", record)
    assert summary.theorem_names[-len(public_rings.THEOREM_NAMES):] == public_rings.THEOREM_NAMES
    assert set(statements) == {"SELECT"}


def test_beta_base_uses_rings():
    assert base_phase() == SEED_PHASE


def without_right_distributivity():
    left = DIST.split(" ∧ ", 1)[0]
    return left + ")" * (left.count("(") - left.count(")"))


@pytest.mark.parametrize(("symbol", "failure"), [
    ("IsAbelianGroup", "AG2"),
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
        "AG2": lambda body: body.split(" ∧ ", 1)[0],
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

        if failure in {"AG2", "R4", "CR2"}:
            # These earlier conclusions survive the mutation, with no conjunction to project.
            previous = {"AG2": "AG1", "R4": "R3", "CR2": "CR1"}[failure]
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
        order = list(STATEMENTS)
        expected_prefix = {STATEMENTS[key][0] for key in order[:order.index(failure)]}
        assert (set(public_rings.THEOREM_NAMES) & verified) == expected_prefix
        assert session.scalar(select(Theorem).where(Theorem.name == STATEMENTS[failure][0])) is None


def test_removing_extensionality_changes_validity(fresh_seeded_session):
    session = fresh_seeded_session
    axs, ts, ps = AxiomService(session), TheoremService(session), ProofService(session)
    zf = axs.get_system_by_name("ZF")
    axs.remove_from_system(zf.id, axs.get_by_name("ZF外延性公理").id)
    affected = []
    for row in SPEC["theorems"]:
        proof, = ps.list_for_theorem(ts.get_by_name(row["name"]).id)
        if not ps.is_valid_in_system(proof.id, zf.id):
            affected.append(row["key"])
    assert affected
    assert affected == [row["key"] for row in SPEC["theorems"] if "ZF外延性公理" in row["axioms"]]


def test_workspace_roundtrip_with_rings(fresh_seeded_session, tmp_path):
    archive = tmp_path / "rings.dem"
    restored = tmp_path / "rings-restored.dem"
    metadata = WorkspaceExportMetadata("test.seed", "public-rings")
    write_workspace_export(fresh_seeded_session, archive, metadata)
    engine = make_engine("sqlite:///" + (tmp_path / "restored.db").as_posix())
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as target:
            import_workspace(target, archive)
            assert TheoremService(target).get_by_name(STATEMENTS["RH11"][0]).public_id == SPEC["theorems"][-1]["id"]
            write_workspace_export(target, restored, metadata)
    finally:
        engine.dispose()
    assert restored.read_bytes() == archive.read_bytes()

