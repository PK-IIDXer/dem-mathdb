"""Published-release SQL guards on disposable copies of the public demo."""
import shutil
import uuid

import pytest
from sqlalchemy import event, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.models import (
    Axiom, Base, FormulaToken, Package, PackageRelease, Proof, ReleaseDependency,
    ReleaseLockEntry, Symbol, Theorem,
)
from dem.db.package_triggers import DETAILS, ENTITIES, PUBLISHED_GUARDS
from dem.services.axiom import AxiomService
from dem.services.definition import DefinitionService
from dem.services.formula import FormulaService
from dem.services.package import dependency_closure, publish_release
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.tag import TagService
from dem.services.theorem import TheoremService
from dem.types import (
    AxiomStepInput, PredicateDefinitionInput, PremiseStepInput, PropSubst,
    Substitution, SymbolTypeName, TermSubst, TheoremStepInput, Token,
)

from conftest import _database_for

SEED_PHASE = "public_demo"


def _populate(session):
    symbols = SymbolService(session)
    x = symbols.register("guard-x", symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value).id, 0)
    symbols.add_alias(x.id, "guard-x-alias")
    y = symbols.register("guard-y", x.symbol_type_id, 0)
    phi = symbols.register("guard-phi", symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value).id, 1)
    eq = symbols.get_by_role("equality")
    formulas = FormulaService(session)
    xx = formulas.register([Token(symbol_id=eq.id), Token(symbol_id=x.id), Token(symbol_id=x.id)])
    yy = formulas.register([Token(symbol_id=eq.id), Token(symbol_id=y.id), Token(symbol_id=y.id)])
    fy = formulas.register([Token(symbol_id=y.id)])
    phix = formulas.register([Token(symbol_id=phi.id), Token(symbol_id=x.id)])
    definition = DefinitionService(session).register(PredicateDefinitionInput("guard-predicate", (x.id,), xx.id))
    DefinitionService(session).set_display_formula(definition.id, xx.id)
    axioms = AxiomService(session)
    ax = axioms.register("guard-reflexivity", xx.id)
    ap = axioms.register("guard-proposition", phix.id)
    system = axioms.register_system("guard-system")
    axioms.add_to_system(system.id, ax.id)
    theorems, proofs = TheoremService(session), ProofService(session)
    t1 = theorems.register("guard-term", yy.id)
    p1 = proofs.create_proof(t1.id)
    proofs.add_step(p1.id, AxiomStepInput(ax.id, Substitution(term_substs=(TermSubst(x.id, fy.id),))))
    t2 = theorems.register("guard-prop", xx.id)
    p2 = proofs.create_proof(t2.id)
    proofs.add_step(p2.id, AxiomStepInput(ap.id, Substitution(prop_substs=(PropSubst(phi.id, xx.id, (x.id,)),))))
    premise = theorems.register("guard-premise", xx.id, premise_formula_ids=[xx.id])
    pp = proofs.create_proof(premise.id)
    proofs.add_step(pp.id, PremiseStepInput(0))
    proofs.validate(pp.id)
    pt = proofs.create_proof(t2.id)
    proofs.add_step(pt.id, AxiomStepInput(ax.id))
    proofs.add_step(pt.id, TheoremStepInput(pp.id, arg_step_ords=(0,)))
    tags = TagService(session)
    tag = tags.get_or_create("guard-tag")
    for kind, obj in (("theorem", t2), ("definition", definition), ("axiom", ax)):
        tags.attach(kind, obj.id, tag.id)

    def create_release(name):
        package = Package(name=name, owner="example", visibility="private")
        session.add(package)
        session.flush()
        release = PackageRelease(
            package_id=package.id, version="1.0.0", dem_runtime_range=">=0.1.0,<0.2.0", manifest={},
        )
        session.add(release)
        session.flush()
        return release

    root = create_release("example.published")
    dependency = create_release("example.dependency")
    defining_axiom = session.execute(select(Axiom).where(Axiom.definition_id == definition.id)).scalar_one()
    for row in (x, y, phi, definition.new_symbol, definition, defining_axiom,
                ax, ap, system, t1, t2, premise, p1, p2, pp, pt):
        row.release_id = root.id

    # Equality is existing logical vocabulary. Pin its owner and its closure
    # instead of reassigning it or any other row from the seed.
    equality_release = session.get(PackageRelease, eq.release_id)
    assert equality_release is not None
    pins = {dependency.id} | dependency_closure(session, equality_release.id)
    for required in (dependency, equality_release):
        session.add(ReleaseDependency(
            release_id=root.id, depends_package_id=required.package_id, range=f"={required.version}",
        ))
    for release_id in sorted(pins):
        session.add(ReleaseLockEntry(release_id=root.id, locked_release_id=release_id))
    return root.id, tag.id, xx.id


@pytest.fixture(scope="module")
def guarded_engine(seed_snapshot_factory):
    factory = seed_snapshot_factory.postgresql
    pg_phase = "pubguard" + uuid.uuid4().hex[:10]
    engine = None
    try:
        name = factory._worker_database(pg_phase, factory.get(SEED_PHASE))
        engine = make_engine(factory.admin_url.set(database=name))
        with Session(engine) as session, session.begin():
            engine.guard_release_id, engine.guard_tag_id, engine.guard_formula_id = _populate(session)
        yield engine
    finally:
        try:
            if engine is not None:
                engine.dispose()
        finally:
            factory.drop_worker_database(pg_phase)


@pytest.fixture
def content(guarded_engine):
    with Session(guarded_engine) as session:
        try:
            yield session
        finally:
            session.rollback()


def _publish(session):
    return publish_release(session, session.bind.guard_release_id)


def _operation(session, guard):
    table = Base.metadata.tables[guard.table]
    query = select(table)
    # Tier A delete guards run before the publication guards; probe rows that
    # they allow to be deleted.
    if guard.table == "definition" and guard.event == "DELETE":
        axiom = Base.metadata.tables["axiom"]
        query = query.where(~select(axiom.c.id).where(axiom.c.definition_id == table.c.id).exists())
    if guard.table == "axiom" and guard.event == "DELETE":
        step = Base.metadata.tables["proof_step"]
        proof = Base.metadata.tables["proof"]
        query = query.where(
            ~select(step.c.proof_id)
            .select_from(step.join(proof, proof.c.id == step.c.proof_id))
            .where(step.c.axiom_id == table.c.id, proof.c.status == "verified")
            .exists()
        )
    release_id = session.bind.guard_release_id
    if guard.table in ENTITIES:
        query = query.where(table.c.release_id == release_id)
        if guard.table == "proof":
            query = query.where(table.c.status == "draft")
    elif guard.table in DETAILS:
        parent_name, fk = DETAILS[guard.table]
        if parent_name == "package_release":
            query = query.where(table.c[fk] == release_id)
        else:
            parent = Base.metadata.tables[parent_name]
            query = query.join(parent, parent.c.id == table.c[fk]).where(parent.c.release_id == release_id)
            if parent_name == "proof":
                query = query.where(parent.c.status == "draft")
    elif guard.table == "package_release":
        query = query.where(table.c.id == release_id)
    elif guard.table == "package":
        query = query.where(table.c.id == session.get(PackageRelease, release_id).package_id)
    elif guard.table == "tag":
        query = query.where(table.c.id == session.bind.guard_tag_id)
    elif guard.table == "formula":
        query = query.where(table.c.id == session.bind.guard_formula_id)
    row = session.execute(query.order_by(*table.primary_key.columns)).mappings().first()
    assert row is not None, guard
    values = dict(row)
    predicate = [column == values[column.name] for column in table.primary_key.columns]
    if guard.event == "INSERT":
        if guard.table == "theorem":
            values["status"] = "conjecture"
        return table.insert().values(**values)
    if guard.event == "DELETE":
        return table.delete().where(*predicate)
    column = next(iter(table.c))
    changes = {column.name: column}
    if guard.table == "package_release":
        changes = {"content_digest": "changed"}
    return table.update().where(*predicate).values(**changes)


def _assert_guard(session, guard):
    statement = _operation(session, guard)
    with pytest.raises(IntegrityError, match=guard.name):
        with session.begin_nested():
            session.execute(statement)


@pytest.mark.parametrize("guard", PUBLISHED_GUARDS, ids=lambda guard: guard.name)
def test_each_published_guard_rejects_and_its_removal_is_detected(content, guard):
    # The same SQL on an unpublished release retains every existing Tier A/B
    # and FK rejection, but must not be rejected by the publication guard.
    bare_definition = guard.table == "definition" and guard.event == "DELETE"
    if bare_definition:
        # PostgreSQL runs definition_no_delete_referenced first. Isolate the
        # publication guard with a row that has no defining axiom.
        symbols = SymbolService(content)
        kind = symbols.get_symbol_type_by_name(SymbolTypeName.PREDICATE.value)
        unused = symbols.register("guard-unused", kind.id, 0)
        unused.release_id = content.bind.guard_release_id
        content.execute(Base.metadata.tables["definition"].insert().values(
            namespace_id=unused.namespace_id, name=unused.name, new_symbol_id=unused.id,
            kind="predicate", release_id=content.bind.guard_release_id,
        ))
    before = content.begin_nested()
    try:
        content.execute(_operation(content, guard))
    except IntegrityError as exc:
        assert "published release is immutable" not in str(exc)
    finally:
        before.rollback()
    if bare_definition:
        # The archive publisher correctly rejects an axiomless definition.
        # Set the SQL publication state only for this transaction-local probe.
        content.execute(update(PackageRelease).where(
            PackageRelease.id == content.bind.guard_release_id
        ).values(published_at=func.now()))
    else:
        _publish(content)
    _assert_guard(content, guard)
    connection = content.connection()
    suffix = "" if connection.dialect.name == "sqlite" else " ON " + guard.table
    connection.exec_driver_sql("DROP TRIGGER " + guard.name + suffix)
    # Other constraints may still reject the SQL. They must not masquerade as
    # the missing publication guard; its exact rejection assertion must fail.
    with pytest.raises((AssertionError, pytest.fail.Exception)):
        _assert_guard(content, guard)


def test_published_service_matrix_and_usage_counts(content):
    session = content
    theorem = session.scalar(select(Theorem).where(Theorem.name == "guard-prop"))
    symbol = session.scalar(select(Symbol).where(Symbol.name == "guard-x"))
    service = TheoremService(session)
    service.set_description(theorem.id, "before publication")
    session.flush()
    _publish(session)
    for operation in (
        lambda: service.set_description(theorem.id, "after publication"),
        lambda: ProofService(session).create_proof(theorem.id),
        lambda: TagService(session).attach("theorem", theorem.id, TagService(session).get_or_create("new-tag").id),
        lambda: TagService(session).detach("theorem", theorem.id, TagService(session).list_for("theorem", theorem.id)[0].id),
        lambda: session.execute(update(Symbol).where(Symbol.id == symbol.id).values(release_id=None)),
    ):
        with pytest.raises(IntegrityError, match="published"):
            with session.begin_nested():
                operation()
                session.flush()
    frozen = symbol.usage_count
    FormulaService(session).register([Token(symbol_id=symbol.id)])
    usages = dict((row.id, count) for row, count in SymbolService(session).list_with_usage())
    actual = session.scalar(select(func.count(func.distinct(FormulaToken.formula_id))).where(FormulaToken.symbol_id == symbol.id))
    assert usages[symbol.id] == actual
    assert symbol.usage_count == frozen
    SymbolService(session).recalculate_usage_counts()


def test_release_yank_only_and_repeat_publish_writes_nothing(content):
    release = _publish(content)
    release.yanked = True
    content.flush()
    for column in PackageRelease.__table__.columns:
        if column.name != "yanked":
            with pytest.raises(IntegrityError, match="published_package_release_update"):
                with content.begin_nested():
                    content.execute(update(PackageRelease).where(PackageRelease.id == release.id)
                                      .values({column.name: release.id + 1000 if column.name == "id" else None}))
    writes = []
    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().split()[0].upper() in {"INSERT", "UPDATE", "DELETE"}:
            writes.append(statement)
    event.listen(content.bind, "before_cursor_execute", record)
    try:
        _publish(content)
    finally:
        event.remove(content.bind, "before_cursor_execute", record)
    assert writes == []
