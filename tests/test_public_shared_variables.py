"""Check the actual public seed and each package archive independently."""
import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from beta_fixture import base_phase
from dem.db.models import Axiom, AxiomSystem, Base, Definition, Package, PackageRelease, Proof, SharedVariable, Symbol, Theorem
from dem.db.models.language import SymbolAlias, SymbolRole
from dem.db.seed import seed_language
from dem.db.seeds import public_packages, seed_public_demos
from dem.db.seeds.public_catalog import PACKAGE_ENTITIES
from dem.db.seeds.public_packages import package_name
from dem.identity import DEFAULT_NAMESPACE_NAME, public_id_from_key
from dem.services.symbol import SymbolService
from dem.types import SymbolTypeName
from public_release_ledger import check_archive_schema
from test_workspace_import import engines
from webapi.package_export import write_package_export


SEED_PHASE = base_phase()
LOGIC_VARIABLES = frozenset("t x y φ ψ χ φ¹ ψ¹".split())
MK_VARIABLES = LOGIC_VARIABLES | frozenset("Z a b c d g h k q r s u v w z φ² φ³".split())
CLASS_RELATIONS_VARIABLES = MK_VARIABLES | frozenset("i j l R S W X Y f".split())
ALGEBRA_VARIABLES = CLASS_RELATIONS_VARIABLES | {"G", "e", "m", "H", "K", "f′"}
NATURAL_NUMBERS_VARIABLES = ALGEBRA_VARIABLES | {"n"}
GROUP_VARIABLES = NATURAL_NUMBERS_VARIABLES | {"N", "M"}
RINGS_VARIABLES = GROUP_VARIABLES | {"T", "I"}
FIELDS_VARIABLES = RINGS_VARIABLES | {"F"}
ORDERS_VARIABLES = FIELDS_VARIABLES | {"P", "A"}
ORDERED_RINGS_VARIABLES = ORDERS_VARIABLES | {"O"}
SEED_VARIABLES = ORDERED_RINGS_VARIABLES | {"p"}
PHASE_VARIABLES = {
    "public_demo": LOGIC_VARIABLES,
    "public_natural_deduction": LOGIC_VARIABLES,
    "public_mk": MK_VARIABLES,
    "public_class_relations": CLASS_RELATIONS_VARIABLES,
    "public_algebra": ALGEBRA_VARIABLES,
    "public_natural_numbers": NATURAL_NUMBERS_VARIABLES,
    "public_arithmetic": NATURAL_NUMBERS_VARIABLES,
    "public_groups": GROUP_VARIABLES,
    "public_rings": RINGS_VARIABLES,
    "public_fields": FIELDS_VARIABLES,
    "public_orders": ORDERS_VARIABLES,
    "public_ordered_rings": ORDERED_RINGS_VARIABLES,
    "public_integers": ORDERED_RINGS_VARIABLES,
    "public_rationals": SEED_VARIABLES,
    "public_reals": SEED_VARIABLES,
    "public_real_constructions": SEED_VARIABLES,
    "public_proof_pinning": SEED_VARIABLES,
}
FREE_TYPES = {SymbolTypeName.FREE_TERM_VAR.value, SymbolTypeName.FREE_PROP_VAR.value}

# Public release references via a formula or directly via a symbol ID.
# Detail rows inherit ownership from their parent. A cited item carries its
# own references in the archive of the release that owns it.
REFERENCES = (
    ("definition", None, ("display_formula_id",), ("new_symbol_id",)),
    ("axiom", None, ("formula_id",), ()),
    ("theorem", None, ("conclusion_formula_id",), ()),
    ("definition_formal_param", "definition", (), ("param_symbol_id",)),
    ("theorem_premise", "theorem", ("formula_id",), ()),
    ("proof_step", "proof", ("conclusion_formula_id",), ("gen_variable_symbol_id",)),
    ("proof_step_subst_term", "proof", ("target_formula_id",), ("source_symbol_id",)),
    ("proof_step_subst_prop", "proof", ("body_formula_id",), ("source_symbol_id",)),
    ("proof_step_subst_prop_param", "proof", (), ("formal_param_symbol_id",)),
)


def assert_ownership(session, phase, *, expected_names=None):
    if expected_names is None:
        expected_names = PHASE_VARIABLES[phase]
    releases = dict(session.execute(select(Package.name, PackageRelease.id).join(PackageRelease)).all())
    marked = set(session.scalars(select(SharedVariable.symbol_id)))
    for model in (Symbol, Definition, Axiom, AxiomSystem, Theorem, Proof):
        rows = list(session.scalars(select(model)))
        assert rows
        expected = {}
        for entry in PACKAGE_ENTITIES.values():
            release_id = releases.get(package_name(entry["package"]))
            if release_id is not None:
                expected.update(dict.fromkeys(entry["entities"][model.__tablename__], release_id))
        if model is Symbol:
            shared = [row for row in rows if row.id in marked]
            assert {row.id for row in shared} == marked
            assert {row.name for row in shared} == expected_names
            assert len(shared) == len(expected_names)
            assert set(expected).isdisjoint(row.public_id for row in shared)
            for row in shared:
                assert row.symbol_type.name in FREE_TYPES
                assert row.namespace.name == DEFAULT_NAMESPACE_NAME
                assert row.public_id == public_id_from_key("symbol", f"{DEFAULT_NAMESPACE_NAME}::{row.name}")
                assert type(row.arity) is int and row.arity >= 0
                assert row.arity == 0 or row.symbol_type.name == SymbolTypeName.FREE_PROP_VAR.value
                assert row.release_id is None and row.is_primitive is False
                assert (row.notation_kind, row.precedence, row.latex_template, row.remarks) == ("prefix", None, None, None)
            for field in (SymbolAlias.symbol_id, SymbolRole.symbol_id, Definition.new_symbol_id):
                assert session.scalar(select(field).where(field.in_(marked)).limit(1)) is None
            rows = [row for row in rows if row.id not in marked]
            assert all(row.symbol_type.name not in FREE_TYPES for row in rows)
        assert {row.public_id for row in rows} == set(expected)
        assert all(row.release_id == expected[row.public_id] for row in rows)


def _free_variables(session):
    return [row for row in session.scalars(select(Symbol)) if row.symbol_type.name in FREE_TYPES]


def _releases(session):
    return session.scalars(select(PackageRelease).join(Package)
                           .where(Package.name.like("dem.public.%")).order_by(Package.name)).all()


def _expected_references(session, release_id, shared):
    tables = Base.metadata.tables
    tokens = tables["formula_token"]
    queries = []
    for name, parent, formula_columns, symbol_columns in REFERENCES:
        detail = tables[name]
        owner = tables[parent] if parent else detail
        source = detail.join(owner, detail.c[parent + "_id"] == owner.c.id) if parent else detail
        owned = owner.c.release_id == release_id
        for column in formula_columns:
            query = select(tokens.c.symbol_id).select_from(source.join(tokens, tokens.c.formula_id == detail.c[column]))
            queries.append(query.where(owned, tokens.c.symbol_id.in_(shared)).distinct())
        for column in symbol_columns:
            queries.append(select(detail.c[column]).select_from(source)
                           .where(owned, detail.c[column].in_(shared)).distinct())
    return {symbol_id for query in queries for symbol_id in session.scalars(query)}


def test_seed_free_variables_are_canonical_and_unowned(fresh_seeded_session):
    assert len(SEED_VARIABLES) == 50
    assert_ownership(fresh_seeded_session, SEED_PHASE)


def test_public_seed_releases_use_schema_three(fresh_seeded_session):
    root = Path(__file__).resolve().parents[1]
    check_archive_schema(lambda path: (root / path).read_text(encoding="utf-8"))
    releases = _releases(fresh_seeded_session)
    assert len(releases) == 22
    assert all(type(row.manifest.get("schema_version")) is int and row.manifest["schema_version"] == 3
               for row in releases)


def test_seed_free_variables_are_all_marked(fresh_seeded_session):
    session = fresh_seeded_session
    rows = _free_variables(session)
    assert set(session.scalars(select(SharedVariable.symbol_id))) == {row.id for row in rows}
    assert all(row.release_id is None for row in rows)


def test_public_archives_have_exact_shared_variables(fresh_seeded_session, tmp_path):
    session = fresh_seeded_session
    shared = {row.id: row for row in _free_variables(session)}
    for model, column in ((SymbolAlias, SymbolAlias.symbol_id), (SymbolRole, SymbolRole.symbol_id),
                          (Definition, Definition.new_symbol_id)):
        assert session.scalar(select(column).select_from(model).where(column.in_(shared)).limit(1)) is None
    releases = _releases(session)
    assert len(releases) == 22
    for release in releases:
        expected = {}
        for symbol_id in _expected_references(session, release.id, shared):
            row = shared[symbol_id]
            assert row.release_id is None and session.get(SharedVariable, symbol_id) is not None
            kind = row.symbol_type.name
            assert row.arity >= 0 and (row.arity == 0 or kind == SymbolTypeName.FREE_PROP_VAR.value)
            pid = public_id_from_key("symbol", f"{DEFAULT_NAMESPACE_NAME}::{row.name}")
            expected[pid] = dict(public_id=pid, name=row.name, symbol_type=kind, arity=row.arity,
                                 namespace=DEFAULT_NAMESPACE_NAME, is_primitive=False, notation_kind="prefix",
                                 precedence=None, latex_template=None, remarks=None)
        path = tmp_path / f"{release.id}.dempkg"
        write_package_export(session, path, release.id)
        with ZipFile(path) as archive:
            variables = [json.loads(line) for line in archive.read("shared_variables.jsonl").splitlines()]
        assert len(variables) == len(expected), release.id
        assert {row["public_id"]: row for row in variables} == expected, release.id


def _non_shared_symbol(session):
    return session.scalar(select(Symbol).where(Symbol.name == "∅"))


def test_ownership_rejects_unowned_catalog_symbol(fresh_seeded_session):
    session = fresh_seeded_session
    assert_ownership(session, SEED_PHASE)
    row = _non_shared_symbol(session)
    assert row.release_id is not None and session.get(SharedVariable, row.id) is None
    row.release_id = None
    session.flush()
    with pytest.raises(AssertionError):
        assert_ownership(session, SEED_PHASE)


def test_trigger_rejects_mark_on_non_shared_symbol(fresh_seeded_session):
    session = fresh_seeded_session
    assert_ownership(session, SEED_PHASE)
    row = _non_shared_symbol(session)
    assert row.symbol_type.name not in FREE_TYPES
    with pytest.raises(IntegrityError, match="shared variable constraint"):
        with session.begin_nested():
            row.release_id = None
            session.flush()
            session.add(SharedVariable(symbol_id=row.id))
            session.flush()
    assert session.get(SharedVariable, row.id) is None
    assert_ownership(session, SEED_PHASE)


@pytest.mark.parametrize("expected_names", [SEED_VARIABLES - {"x"}, SEED_VARIABLES | {"extra_variable"}])
def test_ownership_rejects_different_shared_names(fresh_seeded_session, expected_names):
    assert_ownership(fresh_seeded_session, SEED_PHASE)
    with pytest.raises(AssertionError):
        assert_ownership(fresh_seeded_session, SEED_PHASE, expected_names=expected_names)


def test_assign_public_releases_rejects_shared_catalog_symbol(fresh_seeded_session, monkeypatch):
    session = fresh_seeded_session
    pid = public_id_from_key("symbol", f"{DEFAULT_NAMESPACE_NAME}::x")
    symbol = session.scalar(select(Symbol).where(Symbol.public_id == pid))
    assert session.get(SharedVariable, symbol.id) is not None
    entities = public_packages.PACKAGE_ENTITIES["public_core"]["entities"]
    assert pid not in entities["symbol"]
    monkeypatch.setitem(entities, "symbol", [*entities["symbol"], pid])
    with pytest.raises(ValueError, match="attempts to own shared variable"):
        public_packages.assign_public_releases(session)
    session.refresh(symbol)
    assert symbol.release_id is None


@pytest.mark.parametrize("schema", [{"schema_version": 2}, {"schema_version": True}, {}],
                         ids=["two", "boolean", "missing"])
def test_assign_public_releases_rejects_invalid_archive_schema(engines, monkeypatch, schema):
    packages = public_packages.PACKAGES
    first = dict(packages[0])
    del first["schema_version"]
    first.update(schema)
    monkeypatch.setattr(public_packages, "PACKAGES", (first, *packages[1:]))
    with Session(engines()) as session:
        statements = []

        @event.listens_for(session.connection(), "before_cursor_execute")
        def record(_conn, _cursor, statement, _parameters, _context, _executemany):
            statements.append(statement)

        with pytest.raises(ValueError, match="invalid public seed archive schema: public-core"):
            public_packages.assign_public_releases(session)
        assert statements == []


def test_public_seed_rejects_unmarked_noncanonical_x(engines):
    with Session(engines()) as session:
        seed_language(session)
        symbols = SymbolService(session)
        kind = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value)
        symbol = symbols.register("x", kind.id, 0, latex_template="x")
        assert symbol.public_id == public_id_from_key("symbol", f"{DEFAULT_NAMESPACE_NAME}::x")
        assert session.get(SharedVariable, symbol.id) is None
        before = set(session.scalars(select(Symbol.id)))
        with pytest.raises(ValueError, match="does not match its canonical row"):
            with session.begin_nested():
                seed_public_demos(session)
        assert session.get(SharedVariable, symbol.id) is None
        assert set(session.scalars(select(Symbol.id))) == before
