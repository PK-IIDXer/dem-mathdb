import copy
import json
from pathlib import Path

import pytest
from sqlalchemy import event, select

from dem.db.models import AxiomSystem, Package, PackageRelease, Proof, ReleaseDependency, ReleaseLockEntry, Symbol, Theorem
from dem.db.seeds import public_groups, seed_public_groups_layer
from dem.db.seeds.public_algebra import STATEMENTS as ALGEBRA
from dem.db.seeds.public_groups_data import EVERY_INVERSE, EXISTS_INVERSE, HOM_MAP, STATEMENTS
from dem.db.seeds.public_packages import package_name
from dem.db.seeds.public_set_tools import LOGIC
from dem.errors import ProofValidationError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.package import check_release_dependencies, publish_release
from dem.services.proof import ProofService
from dem.services.theorem import TheoremService
from dem.types import AxiomStepInput, TheoremStepInput

from test_public_relations_maps import assert_definition
from test_public_shared_variables import assert_ownership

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
    assert [row["key"] for row in SPEC["theorems"]] == list(STATEMENTS)
    for expected in SPEC["theorems"]:
        key = expected["key"]
        name, premises, conclusion = STATEMENTS[key]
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


def test_releases_and_quiet_seed(fresh_seeded_session):
    session = fresh_seeded_session
    assert_ownership(session, SEED_PHASE)
    expected = {}
    for name in ("relations-maps", "algebra", "zfc-mk", "natural-numbers", "arithmetic", "groups"):
        spec = json.loads((FIXTURES / f"public-{name}-spec.json").read_text(encoding="utf-8"))
        expected.update(spec.get("digests", {}))
        expected.update(spec.get("release_digests", {}))
    actual = {}
    for release in session.scalars(select(PackageRelease).order_by(PackageRelease.id)):
        assert not check_release_dependencies(session, release.id)
        name = session.get(Package, release.package_id).name
        actual[f"{name}@{release.version}"] = publish_release(session, release.id).content_digest
        if name == package_name("public-groups"):
            assert release.manifest["depends"] == {package_name("public-algebra"): "=2.0.0"}
    assert len(expected) == 13
    assert actual == expected

    statements = []

    def record(_conn, _cursor, statement, _params, _context, _many):
        statements.append(statement.split()[0].upper())

    session.connection()
    event.listen(session.get_bind(), "before_cursor_execute", record)
    try:
        summary = seed_public_groups_layer(session)
    finally:
        event.remove(session.get_bind(), "before_cursor_execute", record)
    assert summary.theorem_names[-len(public_groups.THEOREM_NAMES):] == public_groups.THEOREM_NAMES
    assert set(statements) == {"SELECT"}


DERIVATION_ORDER = (
    *list(STATEMENTS)[:19], 16, 19, 20, 21, 17, 18, "invertible_intro", *range(22, 28),
    *(f"H{i}" for i in range(1, 10)), "constant_map", "H10",
    "SG7", *(f"SG{i}" for i in (1, 2, 3, 4, 5, 6, 8, 9, 10)),
    *(f"NS{i}" for i in range(1, 6)),
    "K0", "K3", *(f"K{i}" for i in (1, 2, 4, 5, 6, 7, 8, 9, 10)),
)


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


@pytest.mark.parametrize(("key", "drop", "replacement"), [
    (4, 5, None),
    (6, 0, None),
    (15, None, "inv(S, op(S, g, h)) = op(S, inv(S, g), inv(S, h))"),
    ("K8", 2, None),
])
def test_changed_statement_rejects_original_proof(fresh_seeded_session, key, drop, replacement):
    session = fresh_seeded_session
    ts, fs, ps = TheoremService(session), FormulaService(session), ProofService(session)
    theorem = ts.get_by_name(STATEMENTS[key][0])
    original, = ps.list_for_theorem(theorem.id)
    premises = [row.id for _, row in ts.list_premises(theorem.id)]
    if drop is not None:
        premises.pop(drop)
    conclusion = fs.register(fs.parse_text(replacement)[0]).id if replacement else theorem.conclusion_formula_id
    changed = ts.register(theorem.name + "（変異）", conclusion, premises)
    proof = ps.create_proof(changed.id, name="Changed groups statement")
    with pytest.raises((ValidationError, ProofValidationError)):
        for step, tokens in ps.reconstruct_steps(original.id):
            ps.add_step(proof.id, step, fs.register(tokens).id)
        ps.validate(proof.id)
    assert proof.status != "verified"


def test_wrong_associativity_reference_is_rejected(fresh_seeded_session):
    session = fresh_seeded_session
    ts, fs, ps = TheoremService(session), FormulaService(session), ProofService(session)

    def get_proof(name):
        proof, = ps.list_for_theorem(ts.get_by_name(name).id)
        return proof

    original = get_proof(STATEMENTS[4][0])
    associativity = get_proof(ALGEBRA[7][0])
    reflexivity = public_groups.GroupProofs(session, "groups").logic["refl"]
    proof = ps.create_proof(original.theorem_id, name="Wrong reference in inverse uniqueness")
    steps = ps.reconstruct_steps(original.id)
    assert sum(isinstance(step, TheoremStepInput) and step.applied_proof_id == associativity.id for step, _ in steps) == 1
    with pytest.raises((ValidationError, ProofValidationError)):
        for step, tokens in steps:
            if isinstance(step, TheoremStepInput) and step.applied_proof_id == associativity.id:
                step = AxiomStepInput(reflexivity.id)
            ps.add_step(proof.id, step, fs.register(tokens).id)
        ps.validate(proof.id)
    assert proof.status != "verified"


@pytest.mark.parametrize("key", [5, "K7"])
def test_removing_extensionality_changes_validity(fresh_seeded_session, key):
    session = fresh_seeded_session
    axs, ts, ps = AxiomService(session), TheoremService(session), ProofService(session)
    proof, = ps.list_for_theorem(ts.get_by_name(STATEMENTS[key][0]).id)
    zf = axs.get_system_by_name("ZF")
    assert ps.is_valid_in_system(proof.id, zf.id)
    axs.remove_from_system(zf.id, axs.get_by_name("ZF外延性公理").id)
    assert not ps.is_valid_in_system(proof.id, zf.id)


def test_removing_algebra_dependency_is_detected(fresh_seeded_session):
    session = fresh_seeded_session
    ids = dict(session.execute(select(Package.name, PackageRelease.id).join(PackageRelease)).all())
    groups, algebra = (ids[package_name(key)] for key in ("public-groups", "public-algebra"))
    release = session.get(PackageRelease, groups)
    manifest = copy.deepcopy(release.manifest)
    del manifest["depends"][package_name("public-algebra")]
    release.manifest = manifest
    dep = session.scalar(select(ReleaseDependency).join(Package, Package.id == ReleaseDependency.depends_package_id)
                         .where(ReleaseDependency.release_id == groups, Package.name == package_name("public-algebra")))
    locks = list(session.scalars(select(ReleaseLockEntry).where(ReleaseLockEntry.release_id == groups)))
    assert any(lock.locked_release_id == algebra for lock in locks)
    session.delete(dep)
    for lock in locks:
        session.delete(lock)
    session.flush()
    assert check_release_dependencies(session, groups)


def test_workspace_roundtrip_with_groups(fresh_seeded_session, tmp_path):
    from sqlalchemy.orm import Session
    from dem.db.engine import make_engine
    from dem.db.models import Base
    from scripts.workspace_import import import_workspace
    from webapi.workspace_export import WorkspaceExportMetadata, write_workspace_export

    archive, restored = (tmp_path / name for name in ("groups.dempkg", "restored.dempkg"))
    write_workspace_export(fresh_seeded_session, archive, WorkspaceExportMetadata("test.seed", "public-groups"))
    engine = make_engine("sqlite:///" + (tmp_path / "restored.db").as_posix())
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as target:
            result = import_workspace(target, archive)
            write_workspace_export(target, restored, result.metadata)
    finally:
        engine.dispose()
    assert restored.read_bytes() == archive.read_bytes()
