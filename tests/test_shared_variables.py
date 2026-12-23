"""Shared variable archive and database contracts, using only runtime catalog rows."""
import json
from zipfile import ZipFile

import pytest
from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models import (
    Base, Definition, Package, PackageRelease, SharedVariable,
    Symbol, SymbolAlias, SymbolRole,
)
from dem.db.seed import seed_inference_rules, seed_language, seed_language_catalog
from dem.db.shared_variable_triggers import SHARED_VARIABLE_GUARDS
from dem.identity import ImportedPublicId, new_public_id
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.package import check_release_dependencies
from dem.services.proof import ProofService
from dem.services.shared_variable import (
    canonical_shared_variable, ensure_shared_variable, mark_shared_variable,
)
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.types import AxiomStepInput, SymbolTypeName, TheoremStepInput, Token
from scripts import package_import
from scripts.package_import import import_release
from scripts.workspace_import import WorkspaceImportError, import_workspace
from test_package_import import tamper
from test_workspace_import import engines
from webapi.package_export import write_package_export
from webapi.workspace_export import (
    SHARED_VARIABLE_MEMBER, WorkspaceExportMetadata, write_workspace_export,
)

PROP = SymbolTypeName.FREE_PROP_VAR.value
TERM = SymbolTypeName.FREE_TERM_VAR.value
VARIABLE = "sv-phi"
METADATA = WorkspaceExportMetadata("example.workspace", "Shared variable test")


def seed_runtime(session):
    seed_language_catalog(session)
    seed_inference_rules(session)


def add_release(session, name, schema=None):
    package = Package(name=f"example.{name}", owner="example", visibility="private")
    session.add(package)
    session.flush()
    release = PackageRelease(
        package_id=package.id, version="1.0.0", dem_runtime_range=">=0.1.0,<0.2.0",
        manifest={} if schema is None else {"schema_version": schema},
    )
    session.add(release)
    session.flush()
    return release


def add_symbol(session, *, name=VARIABLE, kind=PROP, arity=0, **fields):
    symbols = SymbolService(session)
    return symbols.register(name, symbols.get_symbol_type_by_name(kind).id, arity, **fields)


def add_axiom(session, symbol, release, name="statement"):
    formula = FormulaService(session).register([Token(symbol_id=symbol.id)])
    axiom = AxiomService(session).register(name, formula.id)
    axiom.release_id = release.id
    session.flush()
    return axiom


def release_with_variable(session, name, schema=3, *, shared=True):
    release = add_release(session, name, schema)
    if shared:
        symbol = ensure_shared_variable(session, VARIABLE, PROP, 0)
    else:
        symbol = add_symbol(session)
        symbol.release_id = release.id
        session.flush()
    add_axiom(session, symbol, release, name)
    return release


def jsonl(archive, name):
    return [json.loads(line) for line in archive.read(name).splitlines()]


@pytest.fixture(scope="module")
def sources(tmp_path_factory, seed_snapshot_factory):
    directory = tmp_path_factory.mktemp("archives")
    first, second, legacy = (directory / f"{name}.dempkg" for name in ("first", "second", "legacy"))
    with seed_snapshot_factory.empty_schema_url() as url:
        engine = make_engine(url)
        try:
            with Session(engine) as session:
                seed_runtime(session)
                ensure_shared_variable(session, "sv-unused", PROP, 0)
                for path in (first, second):
                    release = release_with_variable(session, path.stem)
                    assert not check_release_dependencies(session, release.id)
                    write_package_export(session, path, release.id)
                session.rollback()
            with Session(engine) as session:
                seed_runtime(session)
                release = release_with_variable(session, "legacy", None, shared=False)
                write_package_export(session, legacy, release.id)
        finally:
            engine.dispose()
    return first, second, legacy


def test_release_shared_variable_export_and_install(sources, engines, tmp_path):
    first, second, _ = sources
    expected = canonical_shared_variable(VARIABLE, PROP, 0)
    for source in (first, second):
        with ZipFile(source) as archive:
            assert json.loads(archive.read("manifest.json"))["schema_version"] == 3
            assert jsonl(archive, SHARED_VARIABLE_MEMBER) == [expected]
            assert jsonl(archive, "symbols.jsonl") == []
    with Session(engines()) as session:
        first_result = import_release(session, first)
        second_result = import_release(session, second)
        rows = session.scalars(select(Symbol).join(SharedVariable)).all()
        assert len(rows) == 1 and rows[0].public_id == expected["public_id"]
        assert session.scalar(select(func.count()).select_from(Symbol)) == 1
        assert rows[0].release_id is None
        for source, result in ((first, first_result), (second, second_result)):
            again = tmp_path / f"again-{source.name}"
            write_package_export(session, again, result.release_id)
            assert again.read_bytes() == source.read_bytes()


@pytest.mark.parametrize(("case", "error"), [
    ("remarks", "invalid canonical shared variable"),
    ("omitted", "external reference is not owned by a locked release"),
    ("unused", "archive contains unused shared variables"),
    ("arity", "existing symbol is not the same marked shared variable"),
    ("type", "existing symbol is not the same marked shared variable"),
    ("alias", "shared variable cannot have an alias, role or definition"),
    ("duplicate", "duplicate shared variable public ID"),
])
def test_invalid_shared_release_is_rejected(sources, tmp_path, engines, case, error):
    first, second, _ = sources

    def edit(rows):
        shared = rows[SHARED_VARIABLE_MEMBER]
        if case == "remarks":
            shared[0]["remarks"] = "different"
        elif case == "omitted":
            shared.clear()
        elif case == "unused":
            shared.append(canonical_shared_variable("sv-extra", PROP, 0))
        elif case == "arity":
            shared[0]["arity"] = 1
        elif case == "type":
            shared[0]["symbol_type"] = TERM
        elif case == "alias":
            rows["symbol_aliases.jsonl"].append(
                {"symbol_public_id": shared[0]["public_id"], "alias": "sv-alias", "source": "user"}
            )
        elif case == "duplicate":
            shared.append(shared[0].copy())

    invalid = tamper(second, tmp_path / "invalid.dempkg", edit)
    with Session(engines()) as session:
        import_release(session, first)
        with pytest.raises(WorkspaceImportError, match=error):
            import_release(session, invalid)
        assert session.scalar(select(func.count()).select_from(PackageRelease)) == 1
        assert session.scalar(select(func.count()).select_from(SharedVariable)) == 1


@pytest.mark.parametrize("collision", ["owned", "unmarked", "reverse"])
def test_shared_and_owned_symbols_cannot_replace_each_other(sources, engines, collision):
    first, _, legacy = sources
    with Session(engines()) as session:
        if collision == "unmarked":
            seed_runtime(session)
            add_symbol(session)
            session.commit()
        else:
            import_release(session, first if collision == "reverse" else legacy)
        incoming = legacy if collision == "reverse" else first
        reason = "replace an existing entity" if collision == "reverse" else "not the same marked shared variable"
        with pytest.raises(WorkspaceImportError, match=reason):
            import_release(session, incoming)


def test_schema_3_owned_canonical_keys_are_rejected(sources, tmp_path, engines, monkeypatch):
    _, _, legacy = sources

    def edit(rows):
        rows["manifest.json"]["schema_version"] = 3
        rows[SHARED_VARIABLE_MEMBER] = []

    invalid = tamper(legacy, tmp_path / "invalid.dempkg", edit)
    def unexpected_write(*args):
        raise AssertionError("invalid ownership passed archive preflight")

    monkeypatch.setattr(package_import, "reconstruct_rows", unexpected_write)
    with Session(engines()) as session:
        with pytest.raises(WorkspaceImportError, match="cannot own a canonical shared variable key"):
            import_release(session, invalid)
        seed_runtime(session)
        release = release_with_variable(session, "owned", shared=False)
        with pytest.raises(ValueError, match="cannot own a canonical shared variable key"):
            write_package_export(session, tmp_path / "owned.dempkg", release.id)


@pytest.mark.parametrize("case", ["V1", "V2", "V3", "V4", "V5", "V6", "unmarked", "schema2"])
def test_closure_requires_a_marker_and_every_canonical_condition(engines, tmp_path, case):
    with Session(engines()) as session:
        seed_runtime(session)
        release = add_release(session, "root", None if case == "schema2" else 3)
        if case == "schema2":
            symbol = ensure_shared_variable(session, VARIABLE, PROP, 0)
        else:
            fields = {
                "V1": {"kind": SymbolTypeName.PREDICATE.value},
                "V2": {"namespace": "example.other",
                       "public_id_key": ImportedPublicId(canonical_shared_variable(VARIABLE, PROP, 0)["public_id"])},
                "V3": {"public_id_key": ImportedPublicId(new_public_id())},
                "V5": {"remarks": "different"},
            }
            symbol = add_symbol(session, **fields.get(case, {}))
            if case == "V4":
                symbol.release_id = add_release(session, "outside").id
            elif case == "V6":
                SymbolService(session).add_alias(symbol.id, "sv-alias", "user")
            session.flush()
            if case != "unmarked":
                with pytest.raises(ValueError, match="not a canonical"):
                    mark_shared_variable(session, symbol)
            # SQL cannot validate the UUID5 relation. The dependency check must
            # independently reject a marked symbol whose UUID does not match.
            if case == "V3":
                session.execute(insert(SharedVariable).values(symbol_id=symbol.id))
        add_axiom(session, symbol, release)
        assert {v.target_public_id for v in check_release_dependencies(session, release.id)} == {symbol.public_id}
        with pytest.raises(ValueError, match="undeclared release references"):
            write_package_export(session, tmp_path / "outside.dempkg", release.id)


def test_schema_3_closure_still_rejects_external_axiom_proof_and_theorem(engines):
    with Session(engines()) as session:
        seed_language(session)
        seed_inference_rules(session)
        source = add_release(session, "source", 3)
        target = add_release(session, "target", 3)
        symbol = ensure_shared_variable(session, VARIABLE, PROP, 0)
        axiom = add_axiom(session, symbol, source)
        theorems = TheoremService(session)
        proofs = ProofService(session)
        shared_theorem = theorems.register("referenced", axiom.formula_id)
        previous = proofs.create_proof(shared_theorem.id)
        proofs.add_step(previous.id, AxiomStepInput(axiom.id))
        proofs.validate(previous.id)
        shared_theorem.release_id = source.id
        previous.release_id = source.id
        theorem = theorems.register("dependent", axiom.formula_id)
        proof = proofs.create_proof(theorem.id)
        proofs.add_step(proof.id, AxiomStepInput(axiom.id))
        proofs.add_step(proof.id, TheoremStepInput(previous.id))
        proofs.validate(proof.id)
        proof.release_id = target.id
        theorem.release_id = source.id
        session.flush()
        assert {v.target_kind for v in check_release_dependencies(session, target.id)} == {
            "axiom", "proof", "theorem",
        }


@pytest.mark.parametrize("version", [0, 4, "3", 2.0, True, None])
def test_invalid_schema_is_rejected_on_export_and_import(sources, engines, tmp_path, version):
    first, _, _ = sources
    invalid = tamper(first, tmp_path / "invalid.dempkg",
                     lambda rows: rows["manifest.json"].update(schema_version=version))
    with Session(engines()) as session:
        with pytest.raises(WorkspaceImportError, match="unsupported schema_version"):
            import_release(session, invalid)
        seed_runtime(session)
        release = add_release(session, "invalid")
        release.manifest = {"schema_version": version}
        with pytest.raises(ValueError, match="unsupported schema_version"):
            write_package_export(session, tmp_path / "invalid-out.dempkg", release.id)


def test_workspace_schema_is_selected_by_markers_and_round_trips(tmp_path, engines):
    with Session(engines()) as session:
        seed_runtime(session)
        symbol = add_symbol(session)
        FormulaService(session).register([Token(symbol_id=symbol.id)])
        legacy = tmp_path / "workspace-v2.dempkg"
        write_workspace_export(session, legacy, METADATA)
        with ZipFile(legacy) as archive:
            assert json.loads(archive.read("manifest.json"))["schema_version"] == 2
            assert SHARED_VARIABLE_MEMBER not in archive.namelist()
        mark_shared_variable(session, symbol)
        ensure_shared_variable(session, "sv-unused", TERM, 0)
        shared = tmp_path / "workspace-v3.dempkg"
        write_workspace_export(session, shared, METADATA)
    for schema, path in ((2, legacy), (3, shared)):
        with Session(engines()) as session:
            imported = import_workspace(session, path)
            markers = session.scalar(select(func.count()).select_from(SharedVariable))
            assert markers == (2 if schema == 3 else 0)
            output = tmp_path / f"workspace-v{schema}-again.dempkg"
            write_workspace_export(session, output, imported.metadata)
            assert output.read_bytes() == path.read_bytes()


def test_creation_and_marker_roll_back_together(engines):
    with Session(engines()) as session:
        seed_runtime(session)
        session.commit()
        ensure_shared_variable(session, VARIABLE, PROP, 0)
        session.rollback()
        assert session.scalar(select(func.count()).select_from(Symbol)) == 0
        assert session.scalar(select(func.count()).select_from(SharedVariable)) == 0


def test_shared_usage_is_counted_from_actual_formulas(engines):
    with Session(engines()) as session:
        seed_runtime(session)
        symbol = ensure_shared_variable(session, VARIABLE, PROP, 0)
        FormulaService(session).register([Token(symbol_id=symbol.id)])
        symbols = SymbolService(session)
        symbols.recalculate_usage_counts()
        assert session.scalar(select(Symbol.usage_count).where(Symbol.id == symbol.id)) == 0
        session.execute(update(Symbol).where(Symbol.id == symbol.id).values(usage_count=99))
        assert {row.id: count for row, count in symbols.list_with_usage()}[symbol.id] == 1


def guard_statements(session, symbol, other, release):
    marker, symbols = SharedVariable.__table__, Symbol.__table__
    aliases, roles, definitions = (model.__table__ for model in (SymbolAlias, SymbolRole, Definition))
    other.remarks = "not canonical"
    session.execute(insert(aliases).values(symbol_id=other.id, alias="sv-local-alias", source="user"))
    session.execute(insert(roles).values(symbol_id=other.id, role="implication"))
    definition_id = new_public_id()
    session.execute(insert(definitions).values(
        public_id=definition_id, namespace_id=other.namespace_id, name=other.name,
        new_symbol_id=other.id, kind="logical",
    ))
    session.flush()
    return {
        "share_guard_shared_variable_insert": [insert(marker).values(symbol_id=other.id)],
        "share_guard_shared_variable_update": [update(marker).values(symbol_id=symbol.id)],
        "share_guard_shared_variable_delete": [delete(marker)],
        "share_guard_symbol_insert": [insert(symbols).values(
            id=symbol.id, public_id=symbol.public_id, name=symbol.name,
            namespace_id=symbol.namespace_id, symbol_type_id=symbol.symbol_type_id,
            arity=symbol.arity, remarks="replacement",
        )],
        "share_guard_symbol_update": [
            update(symbols).where(symbols.c.id == symbol.id).values(**values)
            for values in ({"name": "sv-renamed"}, {"latex_template": "sv-rendering"},
                           {"symbol_type_id": other.symbol_type_id}, {"release_id": release.id})
        ],
        "share_guard_symbol_delete": [delete(symbols).where(symbols.c.id == symbol.id)],
        "share_guard_symbol_alias_insert": [insert(aliases).values(symbol_id=symbol.id, alias="sv-alias", source="user")],
        "share_guard_symbol_alias_update": [update(aliases).values(symbol_id=symbol.id)],
        "share_guard_symbol_role_insert": [insert(roles).values(symbol_id=symbol.id, role="equality")],
        "share_guard_symbol_role_update": [update(roles).values(symbol_id=symbol.id)],
        "share_guard_definition_insert": [insert(definitions).values(
            public_id=new_public_id(), namespace_id=symbol.namespace_id, name=symbol.name,
            new_symbol_id=symbol.id, kind="logical",
        )],
        "share_guard_definition_update": [update(definitions).where(definitions.c.public_id == definition_id).values(
            namespace_id=symbol.namespace_id, name=symbol.name, new_symbol_id=symbol.id,
        )],
    }


@pytest.mark.parametrize("guard", SHARED_VARIABLE_GUARDS, ids=lambda spec: spec.name)
def test_shared_database_guards(engines, guard):
    with Session(engines()) as session:
        seed_runtime(session)
        release = add_release(session, "guard")
        symbol = ensure_shared_variable(session, VARIABLE, PROP, 0)
        other = add_symbol(session, name="sv-other", kind=TERM)
        statements = guard_statements(session, symbol, other, release)[guard.name]
        if guard.name == "share_guard_definition_update":
            # definition_semantics_immutable_update subsumes new_symbol_id updates
            # and fires first alphabetically. Assert rejection with every guard
            # active, then drop the Tier A guard inside this rolled-back
            # transaction to isolate the shared-variable guard behind it.
            for statement in statements:
                with pytest.raises(IntegrityError), session.begin_nested():
                    session.execute(statement)
            session.execute(text("DROP TRIGGER definition_semantics_immutable_update ON definition"))
        for statement in statements:
            with pytest.raises(IntegrityError, match=guard.name), session.begin_nested():
                session.execute(statement)
        # Verify that the exact-error assertion detects omission of this guard,
        # even when a separate existing constraint still rejects the write.
        suffix = f" ON {guard.table}" if session.bind.dialect.name == "postgresql" else ""
        with pytest.raises((AssertionError, pytest.fail.Exception)), session.begin_nested():
            session.execute(text(f"DROP TRIGGER {guard.name}{suffix}"))
            with pytest.raises(IntegrityError, match=guard.name), session.begin_nested():
                session.execute(statements[0])
