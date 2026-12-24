"""Small distribution tests; never require the final seed cascade."""
import json
from zipfile import ZipFile

import pytest
from alembic import command
from alembic.config import Config
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import event, select, text, update
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models import (
    Base, Symbol, Axiom, Theorem, Proof, Package, PackageRelease,
    ReleaseDependency, ReleaseLockEntry,
)
from dem.db.seed import seed_language, seed_inference_rules
from dem.db.seeds import seed_public_demos
from dem.db.seeds.public_packages import assign_public_releases
from dem.services.package import check_release_dependencies
from dem.services.symbol import SymbolService
from dem.services.formula import FormulaService
from dem.services.axiom import AxiomService
from dem.services.theorem import TheoremService
from dem.services.proof import ProofService
from dem.types import SymbolTypeName, Token, AxiomStepInput, TheoremStepInput
from webapi.package_export import write_package_export
from webapi.workspace_export import write_workspace_export, WorkspaceExportMetadata
from scripts.workspace_import import import_workspace

SEED_PHASE = "public_demo"


@pytest.fixture
def small(seed_snapshot_factory):
    with seed_snapshot_factory.empty_database_url() as url:
        engine = make_engine(url)
        Base.metadata.create_all(engine)
        try:
            with Session(engine) as session:
                seed_language(session)
                seed_inference_rules(session)
                for name in ("base", "middle", "leaf", "unrelated"):
                    package = Package(name=f"example.{name}", owner="example", visibility="private")
                    session.add(package)
                    session.flush()
                    session.add(PackageRelease(package_id=package.id, version="1.0.0", dem_runtime_range=">=0.1.0,<0.2.0", manifest={}))
                session.flush()
                releases = list(session.scalars(select(PackageRelease).order_by(PackageRelease.id)))
                base, middle, leaf, _ = releases
                for src, dst in ((middle, base), (leaf, middle)):
                    session.add(ReleaseDependency(release_id=src.id, depends_package_id=dst.package_id, range="=1.0.0"))
                for src, dst in ((middle, base), (leaf, middle), (leaf, base)):
                    session.add(ReleaseLockEntry(release_id=src.id, locked_release_id=dst.id))
                ss = SymbolService(session)
                x = ss.register("x", ss.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value).id, 0)
                eq = ss.get_by_role("equality")
                formula = FormulaService(session).register([Token(symbol_id=eq.id), Token(symbol_id=x.id), Token(symbol_id=x.id)])
                axiom = AxiomService(session).register("a", formula.id)
                ps = ProofService(session)
                theorem = TheoremService(session).register("base", formula.id)
                proof = ps.create_proof(theorem.id)
                ps.add_step(proof.id, AxiomStepInput(axiom.id))
                ps.validate(proof.id)
                leaf_theorem = TheoremService(session).register("leaf", formula.id)
                leaf_proof = ps.create_proof(leaf_theorem.id)
                ps.add_step(leaf_proof.id, TheoremStepInput(proof.id))
                ps.validate(leaf_proof.id)
                session.execute(update(Symbol).values(release_id=base.id))
                axiom.release_id = theorem.release_id = proof.release_id = base.id
                leaf_theorem.release_id = leaf_proof.release_id = leaf.id
                session.commit()
                yield session, releases, x, proof, leaf_proof
        finally:
            engine.dispose()


def test_export_uses_exact_transitive_pins_without_bundling(small, seed_snapshot_factory, tmp_path):
    session, releases, _, _, _ = small
    leaf = releases[2]
    assert check_release_dependencies(session, leaf.id) == []
    first, second = tmp_path / "one.dempkg", tmp_path / "two.dempkg"
    result = write_package_export(session, first, leaf.id)
    write_package_export(session, second, leaf.id)
    assert first.read_bytes() == second.read_bytes()
    assert result.row_counts["theorems.jsonl"] == result.row_counts["proof_steps.jsonl"] == 1
    assert result.row_counts["symbols.jsonl"] == result.row_counts["axioms.jsonl"] == 0
    assert result.row_counts["formulas.jsonl"] == 1
    with ZipFile(first) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["depends"] == {"example.middle": "=1.0.0"}
        assert json.loads(archive.read("dem.lock"))["packages"] == {"example.base": "1.0.0", "example.middle": "1.0.0"}
    # Existing complete workspace archive remains a valid roundtrip.
    whole = tmp_path / "whole.dempkg"
    write_workspace_export(session, whole, WorkspaceExportMetadata("example.workspace", "test"))
    with seed_snapshot_factory.empty_schema_url() as target_url:
        engine = make_engine(target_url)
        try:
            with Session(engine) as target:
                imported = import_workspace(target, whole)
                write_workspace_export(target, second, imported.metadata)
        finally:
            engine.dispose()
    assert whole.read_bytes() == second.read_bytes()


@pytest.mark.parametrize("entity", ["symbol", "proof", "axiom", "local"])
def test_undeclared_reference_matrix(small, tmp_path, entity):
    session, releases, symbol, proof, _ = small
    base, _, leaf, unrelated = releases
    if entity == "symbol":
        symbol.release_id = unrelated.id
    elif entity == "proof":
        proof.release_id = unrelated.id
    elif entity == "axiom":
        session.scalar(select(Axiom)).release_id = unrelated.id
        leaf = base
    else:
        symbol.release_id = None
    session.flush()
    assert check_release_dependencies(session, leaf.id)
    with pytest.raises(ValueError, match="undeclared release references"):
        write_package_export(session, tmp_path / "invalid.dempkg", leaf.id)


def test_removed_guard_mutation_fails_rejection_assertion(small, tmp_path, monkeypatch):
    import webapi.package_export as exporter
    session, releases, symbol, _, _ = small
    symbol.release_id = releases[3].id
    session.flush()
    monkeypatch.setattr(exporter, "check_release_dependencies", lambda *args: [])
    # The ordinary refusal assertion must fail when the export guard is removed.
    with pytest.raises(pytest.fail.Exception, match="DID NOT RAISE"):
        with pytest.raises(ValueError, match="undeclared release references"):
            exporter.write_package_export(session, tmp_path / "mutant.dempkg", releases[2].id)


def test_adding_one_undeclared_system_member_is_detected(small):
    session, releases, _, _, _ = small
    service = AxiomService(session)
    axiom = session.scalar(select(Axiom))
    system = service.register_system("leaf-system")
    system.release_id = releases[2].id
    service.add_to_system(system.id, axiom.id)
    session.flush()
    assert check_release_dependencies(session, releases[2].id) == []
    alien = service.register("unrelated-axiom", axiom.formula_id)
    alien.release_id = releases[3].id
    # One new cross-package reference; no proof or validation guard is altered.
    service.add_to_system(system.id, alien.id)
    session.flush()
    violations = check_release_dependencies(session, releases[2].id)
    assert len(violations) == 1
    assert violations[0].reference == "axiom_system_member.axiom_id"
    assert violations[0].target_public_id == alien.public_id


def test_missing_pin_and_extra_pin_rejected(small):
    session, releases, _, _, _ = small
    base, _, leaf, unrelated = releases
    pin = session.get(ReleaseLockEntry, (leaf.id, base.id))
    session.delete(pin)
    session.flush()
    with pytest.raises(ValueError, match="missing exact"):
        check_release_dependencies(session, leaf.id)
    session.add(ReleaseLockEntry(release_id=leaf.id, locked_release_id=base.id))
    session.add(ReleaseLockEntry(release_id=leaf.id, locked_release_id=unrelated.id))
    session.flush()
    with pytest.raises(ValueError, match="undeclared dependencies"):
        check_release_dependencies(session, leaf.id)


def test_seed_backfill_is_idempotent_and_does_not_claim_users(fresh_seeded_session):
    session = fresh_seeded_session
    ss = SymbolService(session)
    user = ss.register("user-variable", ss.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value).id, 0)
    assert user.release_id is None
    session.execute(update(Symbol).values(release_id=None))
    session.execute(update(Axiom).values(release_id=None))
    seed_public_demos(session)
    assert session.scalar(
        select(Symbol.id).where(Symbol.id != user.id, Symbol.release_id.is_not(None)).limit(1)
    ) is not None
    assert session.scalar(select(Axiom.id).where(Axiom.release_id.is_not(None)).limit(1)) is not None
    assert user.release_id is None
    writes = []
    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().split()[0].upper() in {"INSERT", "UPDATE", "DELETE"}:
            writes.append(statement)
    connection = session.connection()
    event.listen(connection, "before_cursor_execute", record)
    try:
        seed_public_demos(session)
        assign_public_releases(session)
    finally:
        event.remove(connection, "before_cursor_execute", record)
    assert writes == []


def test_migration_matches_create_all_and_restores_triggers(seed_snapshot_factory):
    with seed_snapshot_factory.empty_database_url() as url:
        config = Config("alembic.ini")
        config.attributes["database_url"] = url
        command.upgrade(config, "20261016_0002")
        engine = make_engine(url)
        try:
            trigger_sql = text(
                "SELECT t.tgname, pg_get_triggerdef(t.oid) "
                "FROM pg_trigger t "
                "JOIN pg_class c ON c.oid = t.tgrelid "
                "JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = 'public' AND NOT t.tgisinternal"
            )
            with engine.connect() as conn:
                before = dict(conn.execute(trigger_sql).all())
            command.upgrade(config, "head")
            with engine.connect() as conn:
                after = dict(conn.execute(trigger_sql).all())
                from dem.db.package_triggers import PUBLISHED_GUARDS
                from dem.db.shared_variable_triggers import SHARED_VARIABLE_GUARDS
                from dem.db.triggers import (
                    DEFINITION_DELETE_TIER_A_TRIGGER_SPECS,
                    DEFINITION_METADATA_TIER_A_TRIGGER_SPECS,
                )
                assert {name: after[name] for name in before} == before
                assert set(after) - set(before) == {
                    guard.name
                    for guard in (
                        *PUBLISHED_GUARDS,
                        *SHARED_VARIABLE_GUARDS,
                        *DEFINITION_METADATA_TIER_A_TRIGGER_SPECS,
                        *DEFINITION_DELETE_TIER_A_TRIGGER_SPECS,
                    )
                }
                assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []
            command.downgrade(config, "20261016_0002")
            command.upgrade(config, "head")
        finally:
            engine.dispose()
