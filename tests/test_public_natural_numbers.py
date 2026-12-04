import copy
import json
from pathlib import Path

import pytest
from sqlalchemy import event, select

from dem.db.models import Package, PackageRelease, Proof, SharedVariable, Symbol, Theorem
from dem.db.seeds import seed_public_natural_numbers_layer
from dem.db.seeds import public_natural_numbers
from dem.db.seeds.public_packages import package_name
from dem.db.seeds.public_natural_numbers import RECURSION_STATEMENTS, STATEMENTS, register_definitions
from dem.errors import ProofValidationError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.package import check_release_dependencies, publish_release
from dem.services.proof import ProofService
from dem.services.symbol import symbol_shape
from dem.services.theorem import TheoremService
from dem.types import SymbolTypeName

from test_public_relations_maps import assert_definition, replace_step

SEED_PHASE = "public_natural_numbers"
SPEC = json.loads((Path(__file__).parent / "fixtures/public-natural-numbers-spec.json").read_text(encoding="utf-8"))
EXISTING_DIGESTS = {}
for fixture in ("public-relations-maps-spec.json", "public-algebra-spec.json", "public-zfc-mk-spec.json"):
    data = json.loads((Path(__file__).parent / "fixtures" / fixture).read_text(encoding="utf-8"))
    EXISTING_DIGESTS.update(data.get("digests", {}))
    EXISTING_DIGESTS.update(data.get("release_digests", {}))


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


def test_frozen_releases(fresh_seeded_session):
    s = fresh_seeded_session
    from test_public_shared_variables import assert_ownership
    assert_ownership(s, SEED_PHASE)
    actual = {}
    for release in s.scalars(select(PackageRelease).order_by(PackageRelease.id)):
        assert not check_release_dependencies(s, release.id)
        name = s.get(Package, release.package_id).name
        actual[f"{name}@{release.version}"] = publish_release(s, release.id).content_digest
    assert actual == {**EXISTING_DIGESTS, **SPEC["digests"]}
    assert len(actual) == len(EXISTING_DIGESTS) + 1
    from dem.db.seeds.public_packages import VERSIONS, package_name

    natural = s.scalar(select(PackageRelease).join(Package).where(Package.name == "dem.public.natural-numbers"))
    assert natural.manifest["depends"] == {
        package_name(key): f"={VERSIONS[key]}" for key in ("public-zfc", "public-relations")
    }
    owned = set(s.scalars(select(Theorem.name).where(Theorem.release_id == natural.id)))
    assert owned == set(public_natural_numbers.THEOREM_NAMES)


def test_seed_natural_number_layer_returns_with_selects(fresh_seeded_session):
    s = fresh_seeded_session
    s.connection()
    statements = []

    def record(_conn, _cursor, statement, _params, _context, _many):
        statements.append(statement.lstrip().split()[0].upper())

    event.listen(s.get_bind(), "before_cursor_execute", record)
    try:
        summary = seed_public_natural_numbers_layer(s)
    finally:
        event.remove(s.get_bind(), "before_cursor_execute", record)
    assert {row["name"] for row in SPEC["theorems"]} <= set(summary.theorem_names)
    assert set(statements) == {"SELECT"}


def test_replacing_an_axiom_rejects_natural_number_proof(fresh_seeded_session):
    replace_step(fresh_seeded_session, STATEMENTS[11][0], "0 定義公理", "ω 定義公理")


@pytest.mark.parametrize(("index", "axiom"), [(4, "ZF無限公理"), (10, "ZF分出公理図式")])
def test_removing_zf_axiom_changes_validity(fresh_seeded_session, index, axiom):
    s = fresh_seeded_session
    axs, ps = AxiomService(s), ProofService(s)
    proof, = ps.list_for_theorem(TheoremService(s).get_by_name(STATEMENTS[index][0]).id)
    system = axs.get_system_by_name("ZF")
    assert ps.is_valid_in_system(proof.id, system.id)
    axs.remove_from_system(system.id, axs.get_by_name(axiom).id)
    assert not ps.is_valid_in_system(proof.id, system.id)


def test_missing_symbol_ownership_is_detected(fresh_seeded_session, monkeypatch):
    from dem.db.seeds import public_packages
    from test_public_shared_variables import assert_ownership

    s = fresh_seeded_session
    catalog = copy.deepcopy(public_packages.PACKAGE_ENTITIES)
    pid = next(row["symbol_id"] for row in SPEC["definitions"] if row["name"] == "succ")
    catalog[SEED_PHASE]["entities"]["symbol"].remove(pid)
    monkeypatch.setattr(public_packages, "PACKAGE_ENTITIES", catalog)
    s.scalar(select(Symbol).where(Symbol.public_id == pid)).release_id = None
    s.flush()
    public_packages.assign_public_releases(s)
    with pytest.raises(AssertionError):
        assert_ownership(s, SEED_PHASE)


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


@pytest.mark.parametrize(("index", "replacement"), [
    (8, ()),
    (10, ("φ¹(0)", "∀ n. (φ¹(n) → φ¹(succ(n)))")),
])
def test_changing_premises_rejects_original_proof(fresh_seeded_session, index, replacement):
    s = fresh_seeded_session
    ts, fs, ps = TheoremService(s), FormulaService(s), ProofService(s)
    original = ts.get_by_name(STATEMENTS[index][0])
    proof, = ps.list_for_theorem(original.id)
    steps = ps.reconstruct_steps(proof.id)
    changed = ts.register(original.name + "（変異）", original.conclusion_formula_id,
                          [fs.register(fs.parse_text(text)[0]).id for text in replacement])
    mutant = ps.create_proof(changed.id, name="Changed natural-number premises")
    # Removing the only premise invalidates the step's ordinal before proof validation.
    rejection = (pytest.raises(ProofValidationError) if replacement
                 else pytest.raises(ValidationError, match="premise_ord out of range"))
    with rejection:
        for spec, tokens in steps:
            ps.add_step(mutant.id, spec, fs.register(tokens).id)
        ps.validate(mutant.id)
    assert mutant.status != "verified"


def _algebra_operation(session):
    algebra_id = session.scalar(select(PackageRelease.id).join(Package)
                                .where(Package.name == package_name("public-algebra")))
    operation = session.scalar(select(Symbol).where(Symbol.name == "op"))
    assert algebra_id is not None and operation.release_id == algebra_id
    assert operation.symbol_type.name == SymbolTypeName.FUNCTION.value
    assert session.get(SharedVariable, operation.id) is None
    return operation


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


def _assert_algebra_symbol_dependency_violation(session, changed, foreign):
    violations = check_release_dependencies(session, changed.release_id)
    assert {row.reference for row in violations} == {
        "theorem.conclusion_formula_id:symbol", "theorem_premise.formula_id:symbol"
    }
    assert all(row.source_public_id == changed.public_id and row.target_public_id == foreign.public_id
               for row in violations)


def test_algebra_operation_is_outside_dependency_closure(fresh_seeded_session):
    s = fresh_seeded_session
    operation = _algebra_operation(s)
    name, premises, conclusion = STATEMENTS[15]
    replacement = f"{operation.name}(k, k, k)"
    changed = _register_dependency_probe(s, name, [text.replace("k", replacement) for text in premises],
                                         conclusion.replace("k", replacement))
    _assert_algebra_symbol_dependency_violation(s, changed, operation)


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
            original = "\"name\": 'dem.public.algebra', \"version\": '2.0.0'"
            assert original in text
            return text.replace(original, original.replace("2.0.0", "2.0.1"))
        return text

    with pytest.raises(ValueError, match="fixture"):
        check_tree(read)


def test_workspace_roundtrip_with_natural_numbers(fresh_seeded_session, tmp_path):
    from sqlalchemy.orm import Session
    from dem.db.engine import make_engine
    from dem.db.models import Base
    from scripts.workspace_import import import_workspace
    from webapi.workspace_export import WorkspaceExportMetadata, write_workspace_export

    archive = tmp_path / "natural-numbers.dempkg"
    restored = tmp_path / "restored.dempkg"
    write_workspace_export(fresh_seeded_session, archive, WorkspaceExportMetadata("test.seed", "public-natural-numbers"))
    engine = make_engine("sqlite:///" + (tmp_path / "restored.db").as_posix())
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as target:
            result = import_workspace(target, archive)
            write_workspace_export(target, restored, result.metadata)
    finally:
        engine.dispose()
    assert restored.read_bytes() == archive.read_bytes()


def test_replacing_recursion_axiom_rejects_proof(fresh_seeded_session):
    replace_step(fresh_seeded_session, RECURSION_STATEMENTS["set"][0],
                 "ZF分出公理図式", "ZF対公理")


@pytest.mark.parametrize("missing", ["ZF無限公理", "ZF置換公理図式"])
def test_recursion_requires_zf_axiom(fresh_seeded_session, missing):
    s = fresh_seeded_session
    axs, ps, ts = AxiomService(s), ProofService(s), TheoremService(s)
    proof, = ps.list_for_theorem(ts.get_by_name(RECURSION_STATEMENTS["R1"][0]).id)
    zf = axs.get_system_by_name("ZF")
    assert ps.is_valid_in_system(proof.id, zf.id)
    axs.remove_from_system(zf.id, axs.get_by_name(missing).id)
    assert not ps.is_valid_in_system(proof.id, zf.id)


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


@pytest.mark.parametrize(("key", "dropped", "old", "new"), [
    ("R1", 2, "", ""),
    ("R4", None, "ev(g, ev(rec(X, a, g), n))", "ev(rec(X, a, g), n)"),
    ("step", 4, "", ""),
    ("R5", None, "ev(g, ev(f, n))", "ev(f, n)"),
])
def test_changed_recursion_sequent_rejects_original_proof(fresh_seeded_session, key, dropped, old, new):
    s = fresh_seeded_session
    ts, fs, ps = TheoremService(s), FormulaService(s), ProofService(s)
    name, premises, conclusion = RECURSION_STATEMENTS[key]
    original = ts.get_by_name(name)
    proof, = ps.list_for_theorem(original.id)
    if dropped is not None:
        premises = (*premises[:dropped], *premises[dropped + 1:])
    elif key == "R5":
        assert old in premises[-1]
        premises = (*premises[:-1], premises[-1].replace(old, new))
    else:
        assert old in conclusion
        conclusion = conclusion.replace(old, new)
    changed = ts.register(name + "（変異）", fs.register(fs.parse_text(conclusion)[0]).id,
                          [fs.register(fs.parse_text(text)[0]).id for text in premises])
    mutant = ps.create_proof(changed.id, name="Changed recursion sequent")
    rejection = (pytest.raises(ProofValidationError) if dropped is None
                 else pytest.raises(ValidationError, match="step conclusion mismatch" if key == "step" else "premise_ord out of range"))
    with rejection:
        for spec, tokens in ps.reconstruct_steps(proof.id):
            ps.add_step(mutant.id, spec, fs.register(tokens).id)
        ps.validate(mutant.id)
    assert mutant.status != "verified"


def test_recursion_rejects_algebra_operation_outside_dependency_closure(fresh_seeded_session):
    s = fresh_seeded_session
    operation = _algebra_operation(s)
    name, premises, conclusion = RECURSION_STATEMENTS["R4"]
    replacement = f"{operation.name}(n, n, n)"
    changed = _register_dependency_probe(
        s, name, (*premises[:-1], f"{replacement} ∈ ω"),
        conclusion.replace("(n)", "(probe_term)").replace(", n)", ", probe_term)").replace("probe_term", replacement),
    )
    _assert_algebra_symbol_dependency_violation(s, changed, operation)
