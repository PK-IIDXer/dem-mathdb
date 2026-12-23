"""Release and proof invariants over the final public seed."""

import json
from collections import defaultdict
from contextlib import contextmanager
from graphlib import TopologicalSorter
from importlib import import_module
from pathlib import Path

import pytest
from sqlalchemy import event, insert, literal, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from beta_fixture import base_phase
from dem.db.models import (
    Axiom, AxiomSystem, AxiomSystemMember, Package, PackageRelease, ProofStep,
    ProofStepArg, ProofStepSubstProp, ProofStepSubstPropParam, ProofStepSubstTerm,
    ReleaseDependency, ReleaseLockEntry, SharedVariable, Symbol, Theorem,
)
from dem.db.seeds import public_packages, seed_all
from dem.errors import ProofValidationError, ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.package import (
    DependencyViolation, _dependency_references, check_release_dependencies, publish_release,
)
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.services.used_axioms import is_defining_axiom
from dem.types import AxiomStepInput, PremiseStepInput, Token
import test_public_shared_variables as ownership
from test_soundness_invariants import _make_session, _prop_var


SEED_PHASE = base_phase()


def _load_specs():
    directory = Path(__file__).with_name("fixtures")
    paths = sorted(directory.glob("public-*-spec.json"))
    assert paths, f"no public package specs in {directory}"
    return {path.name: json.loads(path.read_text(encoding="utf-8")) for path in paths}


def _release_digests(specs):
    digests = {}
    for fixture, spec in specs.items():
        for field in ("digests", "release_digests"):
            for key, digest in spec.get(field, {}).items():
                assert digests.setdefault(key, digest) == digest, f"{fixture}: conflicting digest pin for {key}"
    return digests


def _theorem_rows(spec):
    rows = {
        row["name"]: row for key, section in spec.items()
        if isinstance(section, list) and (key == "theorems" or key.endswith("_theorems"))
        for row in section
    }
    rows.update((name, {"dss": dss}) for name, dss in spec.get("statements", {}).items() if name not in rows)
    for name, row in spec.get("proofs", {}).items():
        rows[name] = {**rows.get(name, {}), **row}
    return rows


def _removal_candidates(rows):
    for name in reversed(rows):
        row = rows[name]
        if "proofs" in row:
            for proof_row in row["proofs"]:
                for system in proof_row.get("valid", ()):
                    for axiom in proof_row.get("axioms", ()):
                        yield name, proof_row["proof_id"], system, axiom
        else:
            for system in row.get("valid", ()):
                for axiom in row.get("axioms", ()):
                    yield name, None, system, axiom


def _proof_candidates(rows, *, premises=False):
    return sorted(
        (name for name, row in rows.items() if not premises or row.get("premises")),
        key=lambda name: (rows[name].get("steps", float("inf")), name),
    )


@contextmanager
def _rolled_back(session):
    savepoint = session.begin_nested()
    try:
        yield
    finally:
        savepoint.rollback()


@contextmanager
def _draft_savepoint(session):
    # A draft and its steps can reuse rolled-back SQLite IDs. Give each replay
    # a fresh identity map and proof cache on the same savepoint connection.
    with _rolled_back(session), Session(bind=session.connection(), join_transaction_mode="rollback_only") as draft:
        yield draft


def _releases(session):
    catalog = {package["key"]: package for package in public_packages.PACKAGES}
    graph = {key: package["depends"] for key, package in catalog.items()}
    ordered = tuple(TopologicalSorter(graph).static_order())
    actual = {
        (name, release.version): release
        for name, release in session.execute(select(Package.name, PackageRelease).join(PackageRelease))
    }
    assert set(actual) == {(spec["name"], spec["version"]) for spec in catalog.values()}
    releases = {key: actual[catalog[key]["name"], catalog[key]["version"]] for key in ordered}
    for key, release in releases.items():
        assert release.manifest["depends"] == {
            catalog[dep]["name"]: f"={releases[dep].version}" for dep in graph[key]
        }, key
    return graph, releases


def _assert_ownership(session):
    # The shared-variable suite pins seed-specific names separately. Here the
    # same assertion checks ownership and canonical shape for all marked rows.
    names = set(session.scalars(select(Symbol.name).join(SharedVariable)))
    ownership.assert_ownership(session, SEED_PHASE, expected_names=names)


def _assert_frozen(session):
    for model in public_packages.MODELS:
        rows = session.execute(select(model.id, model.release_id)).all()
        for row_id, release_id in rows:
            message = "shared variable constraint" if release_id is None else "published release is immutable"
            with pytest.raises(IntegrityError, match=message):
                with session.begin_nested():
                    session.execute(update(model).where(model.id == row_id).values(name="freeze mutation"))


def _assert_seed_summary(summary, specs):
    names = summary.theorem_names
    assert {name for spec in specs.values() for name in _theorem_rows(spec)} <= set(names)
    for package in public_packages.PACKAGES:
        module_name, _, _ = package["seed"].partition(":")
        declared = tuple(getattr(import_module(module_name), "THEOREM_NAMES", ()))
        if declared:
            start = names.index(declared[0])
            end = start + len(declared)
            assert names[start:end] == declared, package["key"]
            if package["phase"] == SEED_PHASE:
                assert end == len(names), package["key"]


def test_all_release_digests_dependencies_ownership_and_quiet_seed(fresh_seeded_session):
    session = fresh_seeded_session
    specs = _load_specs()
    expected = _release_digests(specs)
    _, releases = _releases(session)
    _assert_ownership(session)
    actual = {}
    for release in releases.values():
        assert check_release_dependencies(session, release.id) == []
        key = f"{release.manifest['package']}@{release.version}"
        actual[key] = publish_release(session, release.id).content_digest
    assert actual == expected, "published release digests differ from spec pins"

    statements = []

    def record(_conn, _cursor, statement, _params, _context, _many):
        statements.append(statement.lstrip().split(maxsplit=1)[0].upper())

    connection = session.connection()
    event.listen(connection, "before_cursor_execute", record)
    try:
        summary = seed_all(session)
        session.flush()
    finally:
        event.remove(connection, "before_cursor_execute", record)
    assert set(statements) == {"SELECT"}, f"seed_all emitted non-SELECT SQL: {set(statements)}"
    _assert_seed_summary(summary, specs)
    _assert_frozen(session)


def _verified_proof(theorems, proofs, name, proof_id=None):
    theorem = theorems.get_by_name(name)
    verified = [proof for proof in proofs.list_for_theorem(theorem.id) if proof.status == "verified"]
    if proof_id is not None:
        proof, = (proof for proof in verified if proof.public_id == proof_id)
    else:
        proof, = verified
    return theorem, proof


def test_removing_used_axiom_changes_validity_per_spec(fresh_seeded_session):
    session = fresh_seeded_session
    theorems, proofs = TheoremService(session), ProofService(session)
    systems = {row.name: row.id for row in session.scalars(select(AxiomSystem))}
    axioms = {row.name: row.id for row in session.scalars(select(Axiom)) if not is_defining_axiom(row)}
    members = {
        (system_id, axiom_id)
        for system_id, axiom_id in session.execute(
            select(AxiomSystemMember.axiom_system_id, AxiomSystemMember.axiom_id)
        )
    }
    for fixture, spec in _load_specs().items():
        rows = _theorem_rows(spec)
        target = next(
            ((name, proof_id, system, axiom) for name, proof_id, system, axiom in _removal_candidates(rows)
             if (systems[system], axioms.get(axiom)) in members),
            None,
        )
        assert target is not None, f"{fixture}: no pinned theorem with a removable axiom"
        name, proof_id, system, axiom = target
        _, proof = _verified_proof(theorems, proofs, name, proof_id=proof_id)
        sid, aid = systems[system], axioms[axiom]
        assert proofs.is_valid_in_system(proof.id, sid), (fixture, target)
        with _rolled_back(session):
            session.delete(session.get(AxiomSystemMember, (sid, aid)))
            session.flush()
            assert not proofs.is_valid_in_system(proof.id, sid), f"used axiom removal missed: {fixture}, {target}"

        for sweep in spec.get("validity_sweeps", ()):
            system, axiom = sweep["system"], sweep["axiom"]
            sid, aid = systems[system], axioms[axiom]
            expected = {name for name, row in rows.items() if axiom in row["axioms"]}
            assert expected and all(system in row["valid"] for row in rows.values())
            proof_ids = {name: _verified_proof(theorems, proofs, name)[1].id for name in rows}
            with _rolled_back(session):
                session.delete(session.get(AxiomSystemMember, (sid, aid)))
                session.flush()
                affected = {name for name, pid in proof_ids.items() if not proofs.is_valid_in_system(pid, sid)}
                assert affected == expected, (fixture, system, axiom, affected ^ expected)


def _proof_with_step(theorems, proofs, rows, kind):
    for name in _proof_candidates(rows, premises=kind == "premise"):
        row = rows[name]
        candidate_ids = [p["proof_id"] for p in row["proofs"]] if "proofs" in row else [None]
        for proof_id in candidate_ids:
            theorem, proof = _verified_proof(theorems, proofs, name, proof_id=proof_id)
            steps = proofs.list_steps(proof.id)
            if step := next((step for step in reversed(steps) if step.step_kind == kind), None):
                return theorem, proof, step
    return None


def _copy_steps(session, original_id, draft_id):
    # The authoring APIs check premise ordinals on insert. Copy the stored
    # rows into a draft to exercise validation of the complete sequent.
    for model in (ProofStep, ProofStepArg, ProofStepSubstTerm, ProofStepSubstProp, ProofStepSubstPropParam):
        table = model.__table__
        columns = [column for column in table.c if column.key != "proof_id"]
        session.execute(insert(table).from_select(
            [table.c.proof_id, *columns],
            select(literal(draft_id), *columns).where(table.c.proof_id == original_id),
        ))


def _assert_rejected(proofs, draft, code, context):
    with pytest.raises(ProofValidationError) as error:
        proofs.validate(draft.id)
    assert error.value.code == code, (context, error.value.code)
    assert draft.status == "rejected", context


def _different_axiom(session, formula_id, *, exclude_id=None):
    statement = select(Axiom).where(Axiom.formula_id != formula_id)
    if exclude_id is not None:
        statement = statement.where(Axiom.id != exclude_id)
    return session.scalars(statement.order_by(Axiom.public_id).limit(1)).one()


def _replace_reference(session, theorem, original, step, fixture):
    replacement = _different_axiom(session, step.conclusion_formula_id, exclude_id=step.axiom_id)
    with _draft_savepoint(session) as replay_session:
        proofs = ProofService(replay_session)
        draft = proofs.create_proof(theorem.id)
        stored = proofs.list_steps(original.id)
        replay = [
            (AxiomStepInput(replacement.id) if row.ord == step.ord else spec, row.conclusion_formula_id)
            for row, (spec, _) in zip(stored, proofs.reconstruct_steps(original.id), strict=True)
        ]
        proofs.add_raw_steps(draft.id, replay)
        _assert_rejected(proofs, draft, "proof.step_conclusion_mismatch", (fixture, theorem.name, step.step_kind))


def _replay_changed_statement(session, original, conclusion, premises, label, code):
    name = f"{original.theorem.name} ({label})"
    with _draft_savepoint(session) as replay_session:
        proofs = ProofService(replay_session)
        mutant = TheoremService(replay_session).register(name, conclusion, premises)
        draft = proofs.create_proof(mutant.id)
        _copy_steps(replay_session, original.id, draft.id)
        _assert_rejected(proofs, draft, code, name)


def test_proof_tampering_is_rejected_per_spec(fresh_seeded_session):
    session = fresh_seeded_session
    theorems, proofs = TheoremService(session), ProofService(session)
    replaced_theorem_reference = False
    for fixture, spec in _load_specs().items():
        rows = _theorem_rows(spec)
        target = _proof_with_step(theorems, proofs, rows, "axiom")
        if target is None and any("proofs" in row for row in rows.values()):
            target = _proof_with_step(theorems, proofs, rows, "theorem")
        assert target is not None, f"{fixture}: no verified proof with an axiom or theorem step"
        theorem, original, _ = target
        _replace_reference(session, *target, fixture)

        premises = [formula.id for _, formula in theorems.list_premises(theorem.id)]
        conclusion = _different_axiom(session, theorem.conclusion_formula_id).formula_id
        _replay_changed_statement(
            session, original, conclusion, premises, "changed conclusion", "proof.final_mismatch",
        )

        if _proof_candidates(rows, premises=True):
            target = _proof_with_step(theorems, proofs, rows, "premise")
            assert target is not None, f"{fixture}: no verified proof referencing a pinned premise"
            theorem, original, step = target
            premises = [formula.id for _, formula in theorems.list_premises(theorem.id)]
            ordinal = step.premise_ord
            changed = premises[:ordinal] + premises[ordinal + 1:]
            used = [row.premise_ord for row in proofs.list_steps(original.id) if row.step_kind == "premise"]
            displaced = next(index for index in used if index >= len(changed) or changed[index] != premises[index])
            code = "proof.premise_ord_range" if displaced >= len(changed) else "proof.step_conclusion_mismatch"
            _replay_changed_statement(
                session, original, theorem.conclusion_formula_id, changed, "dropped premise", code,
            )
            premises[ordinal] = _different_axiom(session, premises[ordinal]).formula_id
            _replay_changed_statement(
                session, original, theorem.conclusion_formula_id,
                premises, "changed premise", "proof.step_conclusion_mismatch",
            )

        target = _proof_with_step(theorems, proofs, rows, "theorem")
        if target is not None:
            _replace_reference(session, *target, fixture)
            replaced_theorem_reference = True
    assert replaced_theorem_reference


@pytest.mark.parametrize("mutation", ["wrong axiom", "missing premise"])
def test_kernel_rejects_tampered_draft_without_public_seed(mutation):
    with _make_session() as session:
        symbols, formulas = SymbolService(session), FormulaService(session)
        axioms, theorems, proofs = AxiomService(session), TheoremService(session), ProofService(session)
        goal, other = (
            formulas.register([Token(symbol_id=_prop_var(symbols, name).id)]).id
            for name in ("mutation_goal", "mutation_other")
        )
        axiom = axioms.register("mutation axiom", goal)
        wrong = axioms.register("mutation alternate axiom", other)
        is_premise = mutation == "missing premise"
        source = theorems.register("mutation source", goal, [goal] if is_premise else [])
        original = proofs.create_proof(source.id)
        proofs.add_raw_steps(original.id, [(PremiseStepInput(0) if is_premise else AxiomStepInput(axiom.id), goal)])
        proofs.validate(original.id)
        assert original.status == "verified"

        target = theorems.register("mutation target", goal) if is_premise else source
        draft = proofs.create_proof(target.id)
        if is_premise:
            with pytest.raises(ValidationError, match="premise_ord out of range"):
                proofs.add_step(draft.id, PremiseStepInput(0), goal)
            _copy_steps(session, original.id, draft.id)
            _assert_rejected(proofs, draft, "proof.premise_ord_range", mutation)
        else:
            proofs.add_raw_steps(draft.id, [(AxiomStepInput(wrong.id), goal)])
            _assert_rejected(proofs, draft, "proof.step_conclusion_mismatch", mutation)


def _owned_cross_release_references(session):
    references = defaultdict(set)
    for reason, owner, source, target, predicate in _dependency_references():
        dest = target.alias("target")
        query = select(owner.c.release_id, owner.c.public_id, dest.c.public_id, dest.c.release_id).select_from(
            source.join(dest, predicate(dest))
        ).where(owner.c.release_id != dest.c.release_id).distinct()
        for release_id, src, dst, target_id in session.execute(query):
            references[release_id].add(DependencyViolation(owner.name, src, reason, target.name, dst, target_id))
    return references


def _reachable(graph, roots):
    result = set()
    pending = list(roots)
    while pending:
        key = pending.pop()
        if key not in result:
            result.add(key)
            pending.extend(graph[key])
    return result


def _assert_foreign_theorem_symbol_is_detected(session, release_id, references):
    # Use an existing proposition with a foreign owned symbol in both sequent positions.
    example = next(ref for ref in sorted(references)
                   if ref.reference == "theorem.conclusion_formula_id:symbol" and ref.target_release_id != release_id)
    formula_id = session.scalars(
        select(Theorem.conclusion_formula_id).where(Theorem.public_id == example.source_public_id)
    ).one()
    with _rolled_back(session):
        theorem = TheoremService(session).register("Foreign dependency probe", formula_id, [formula_id])
        theorem.release_id = release_id
        session.flush()
        violations = check_release_dependencies(session, release_id)
        assert {row.reference for row in violations} == {
            "theorem.conclusion_formula_id:symbol", "theorem_premise.formula_id:symbol",
        }
        assert {row.source_public_id for row in violations} == {theorem.public_id}
        assert {row.reference for row in violations if row.target_public_id == example.target_public_id} == {
            "theorem.conclusion_formula_id:symbol", "theorem_premise.formula_id:symbol",
        }


def test_removing_declared_dependency_is_detected(fresh_seeded_session):
    session = fresh_seeded_session
    graph, releases = _releases(session)
    references = _owned_cross_release_references(session)
    for key, deps in graph.items():
        if not deps:
            continue
        release_id = releases[key].id
        detected_reference = False
        for dep in deps:
            reachable = _reachable(graph, set(deps) - {dep})
            lost = _reachable(graph, deps) - reachable
            lost_ids = {releases[item].id for item in lost}
            lock_ids = lost_ids | {releases[dep].id}
            with _rolled_back(session):
                release = releases[key]
                manifest = dict(release.manifest)
                manifest["depends"] = {
                    name: pin for name, pin in manifest["depends"].items() if name != releases[dep].manifest["package"]
                }
                release.manifest = manifest
                declaration = session.get(ReleaseDependency, (release_id, releases[dep].package_id))
                session.delete(declaration)
                for lock_id in sorted(lock_ids):
                    session.delete(session.get(ReleaseLockEntry, (release_id, lock_id)))
                session.flush()
                if dep in reachable:
                    with pytest.raises(ValueError, match="missing exact dependency pin"):
                        check_release_dependencies(session, release_id)
                else:
                    expected = {ref for ref in references[release_id] if ref.target_release_id in lost_ids}
                    actual = check_release_dependencies(session, release_id)
                    assert set(actual) == expected, f"dependency removal missed: {key} -> {dep}"
                    detected_reference |= bool(expected)
        assert detected_reference, f"{key}: no declared dependency removal exposed a reference"
    root = next(releases[key] for key, deps in graph.items() if not deps)
    _assert_foreign_theorem_symbol_is_detected(session, root.id, set().union(*references.values()))


def test_unowned_catalog_entity_is_detected(fresh_seeded_session, monkeypatch):
    session = fresh_seeded_session
    _assert_ownership(session)
    phase, entry = next(
        (phase, entry) for phase, entry in public_packages.PACKAGE_ENTITIES.items() if entry["entities"]["symbol"]
    )
    public_id, *remaining = entry["entities"]["symbol"]
    catalog = {**public_packages.PACKAGE_ENTITIES, phase: {
        **entry, "entities": {**entry["entities"], "symbol": remaining},
    }}
    symbol = session.scalars(select(Symbol).where(Symbol.public_id == public_id)).one()
    with _rolled_back(session), monkeypatch.context() as patch:
        patch.setattr(public_packages, "PACKAGE_ENTITIES", catalog)
        patch.setattr(ownership, "PACKAGE_ENTITIES", catalog)
        symbol.release_id = None
        session.flush()
        public_packages.assign_public_releases(session)
        with pytest.raises(AssertionError):
            _assert_ownership(session)
