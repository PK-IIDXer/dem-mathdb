import copy
import json
from pathlib import Path

import pytest
from sqlalchemy import event, select

from dem.db.models import Package, PackageRelease, ReleaseDependency, ReleaseLockEntry, SharedVariable, Symbol
from dem.db.seeds import public_arithmetic, seed_public_arithmetic_layer
from dem.db.seeds.public_packages import VERSIONS, package_name
from dem.errors import FormulaValidationError, ProofValidationError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.package import check_release_dependencies, publish_release
from dem.services.proof import ProofService
from dem.types import SymbolTypeName
from dem.services.theorem import TheoremService

from test_public_relations_maps import assert_definition, replace_step
from test_public_shared_variables import assert_ownership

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


def test_release_dependencies_digests_and_quiet_seed(fresh_seeded_session):
    s = fresh_seeded_session
    assert_ownership(s, SEED_PHASE)
    expected_digests = dict(SPEC["digests"])
    for name in ("relations-maps", "algebra", "zfc-mk", "natural-numbers"):
        spec = json.loads((FIXTURES / f"public-{name}-spec.json").read_text(encoding="utf-8"))
        expected_digests.update(spec.get("digests", {}))
        expected_digests.update(spec.get("release_digests", {}))
    actual_digests = {}
    for release in s.scalars(select(PackageRelease).order_by(PackageRelease.id)):
        assert not check_release_dependencies(s, release.id)
        name = s.get(Package, release.package_id).name
        actual_digests[f"{name}@{release.version}"] = publish_release(s, release.id).content_digest
    assert actual_digests == expected_digests
    releases = s.scalar(select(PackageRelease).join(Package).where(Package.name == package_name("public-arithmetic")))
    assert releases.manifest["depends"] == {
        package_name(key): f"={VERSIONS[key]}" for key in ("public-natural-numbers", "public-algebra")
    }

    emitted = []
    def record(_conn, _cursor, statement, _params, _context, _many):
        emitted.append(statement.split()[0].upper())

    s.connection()
    event.listen(s.get_bind(), "before_cursor_execute", record)
    try:
        summary = seed_public_arithmetic_layer(s)
    finally:
        event.remove(s.get_bind(), "before_cursor_execute", record)
    assert set(public_arithmetic.THEOREM_NAMES) <= set(summary.theorem_names)
    assert set(emitted) == {"SELECT"}


def test_wrong_axiom_step_rejected(fresh_seeded_session):
    replace_step(fresh_seeded_session, public_arithmetic.STATEMENTS["C0"][0], "1 定義公理", "0 定義公理")


def test_without_infinity_addition_closure_is_invalid(fresh_seeded_session):
    s = fresh_seeded_session
    axs, ps, ts = AxiomService(s), ProofService(s), TheoremService(s)
    theorem = ts.get_by_name(public_arithmetic.STATEMENTS["C1"][0])
    proof, = ps.list_for_theorem(theorem.id)
    zf = axs.get_system_by_name("ZF")
    assert ps.is_valid_in_system(proof.id, zf.id)
    axs.remove_from_system(zf.id, axs.get_by_name("ZF無限公理").id)
    assert not ps.is_valid_in_system(proof.id, zf.id)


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


@pytest.mark.parametrize(("key", "replacement", "lose_premise"), [
    ("A5", "n + m = n", False),
    ("A6", None, True),
    ("M8", "n = 0", False),
    ("G7", "unit(mag(ω, Add)) = 1", False),
])
def test_changed_statement_rejects_original_proof(fresh_seeded_session, key, replacement, lose_premise):
    s = fresh_seeded_session
    ts, fs, ps = TheoremService(s), FormulaService(s), ProofService(s)
    name, _, _ = public_arithmetic.STATEMENTS[key]
    original = ts.get_by_name(name)
    original_proof, = ps.list_for_theorem(original.id)
    premises = [p.id for _, p in ts.list_premises(original.id)]
    conclusion = fs.register(fs.parse_text(replacement)[0]).id if replacement else original.conclusion_formula_id
    mutant = ts.register(name + "（変異）", conclusion, premises[:-1] if lose_premise else premises)
    proof = ps.create_proof(mutant.id, name="Arithmetic statement mutation")
    steps = ps.reconstruct_steps(original_proof.id)
    rejection = (pytest.raises(ValidationError, match="premise_ord out of range") if lose_premise
                 else pytest.raises(ProofValidationError))
    with rejection:
        for spec, tokens in steps:
            ps.add_step(proof.id, spec, fs.register(tokens).id)
        ps.validate(proof.id)
    assert proof.status != "verified"


def test_removing_algebra_dependency_is_detected(fresh_seeded_session):
    s = fresh_seeded_session
    ids = dict(s.execute(select(Package.name, PackageRelease.id).join(PackageRelease)).all())
    arithmetic, algebra = (ids[package_name(key)] for key in ("public-arithmetic", "public-algebra"))
    release = s.get(PackageRelease, arithmetic)
    manifest = copy.deepcopy(release.manifest)
    del manifest["depends"][package_name("public-algebra")]
    release.manifest = manifest
    dep = s.scalar(select(ReleaseDependency).join(Package, Package.id == ReleaseDependency.depends_package_id)
                   .where(ReleaseDependency.release_id == arithmetic, Package.name == package_name("public-algebra")))
    lock = s.scalar(select(ReleaseLockEntry).where(ReleaseLockEntry.release_id == arithmetic,
                                                   ReleaseLockEntry.locked_release_id == algebra))
    s.delete(dep)
    s.delete(lock)
    s.flush()
    violations = check_release_dependencies(s, arithmetic)
    assert violations
    operation = s.scalar(select(Symbol).where(Symbol.name == "op"))
    assert operation.release_id == algebra
    assert operation.symbol_type.name == SymbolTypeName.FUNCTION.value
    assert s.get(SharedVariable, operation.id) is None
    assert any(v.target_public_id == operation.public_id for v in violations)


def test_workspace_roundtrip(fresh_seeded_session, tmp_path):
    from sqlalchemy.orm import Session
    from dem.db.engine import make_engine
    from dem.db.models import Base
    from scripts.workspace_import import import_workspace
    from webapi.workspace_export import WorkspaceExportMetadata, write_workspace_export

    archive, restored = (tmp_path / name for name in ("arithmetic.dempkg", "restored.dempkg"))
    write_workspace_export(fresh_seeded_session, archive, WorkspaceExportMetadata("test.seed", "public-arithmetic"))
    engine = make_engine("sqlite:///" + (tmp_path / "restored.db").as_posix())
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as target:
            result = import_workspace(target, archive)
            write_workspace_export(target, restored, result.metadata)
    finally:
        engine.dispose()
    assert restored.read_bytes() == archive.read_bytes()
