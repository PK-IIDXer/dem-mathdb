"""The read side of the axiom concerns: judgement, read order and DB constraints."""

from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta

import pytest
from axiom_concern_fixture import RAISED_AT, add_concern
from sqlalchemy import event, select, text
from sqlalchemy.exc import IntegrityError
from what_if_fixture import build_impact_world

from dem.db.models.theorem import Proof, Theorem
from dem.errors import ValidationError
from dem.services import axiom_concern, axiom_impact

LATER = RAISED_AT + timedelta(days=1)


@pytest.fixture
def world(pg_empty_session):
    return build_impact_world(pg_empty_session)


@contextmanager
def recorded_sql(session):
    session.flush()
    session.execute(text("SELECT 1"))  # open the transaction outside the recording
    statements = []

    def record(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    bind = session.get_bind()
    event.listen(bind, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(bind, "before_cursor_execute", record)


def _concern(world, *names, **values):
    return add_concern(world.dem.session, [world.axioms[name] for name in names], **values)


def _report(world):
    return world.dem.axiom_concerns.report()


def _impacts(world):
    report = _report(world)
    return {name: report.for_theorem(t.id).impact for name, t in world.theorems.items()}


def _expected(world, every=(), some=()):
    return {
        name: "all_proofs" if name in every else "some_proofs" if name in some else "none"
        for name in world.theorems
    }


A_ALL = ("T1", "T2", "T5", "T9", "T12", "T13", "T14")
A_SOME = ("T3", "T4")
PAIR_ALL = ("T9", "T14")


def test_single_axiom_concern(world):  # S1
    _concern(world, "A")
    assert _impacts(world) == _expected(world, A_ALL, A_SOME)


def test_separate_concerns_need_no_shared_axiom(world):  # S2
    first = _concern(world, "A")
    second = _concern(world, "B", raised_at=LATER)
    judgement = _report(world).for_theorem(world.theorems["T3"].id)
    assert judgement.impact == "all_proofs"
    assert judgement.concern_keys == (first, second)


def test_combined_concern_needs_every_axiom(world):  # S3
    concern = _concern(world, "A", "B")
    assert _impacts(world) == _expected(world, PAIR_ALL)
    report = _report(world)
    assert report.for_proof(world.proofs["p3a"].id) == ()
    assert report.for_proof(world.proofs["p3b"].id) == ()
    assert report.for_proof(world.proofs["p9"].id) == (concern,)


def test_concern_reaches_through_a_descriptive_symbol(world):  # S4
    _concern(world, "X")
    assert _impacts(world) == _expected(world, ("E", "T10"))


def test_theorem_without_verified_proof_is_unaffected(world):  # S5
    _concern(world, "A")
    report = _report(world)
    for name in ("T6", "T7"):
        judgement = report.for_theorem(world.theorems[name].id)
        assert (judgement.impact, judgement.concern_keys) == ("none", ())


def test_a_draft_proof_is_warned_without_changing_its_theorem(world):  # S6
    concern = _concern(world, "A")
    report = _report(world)
    for name in ("T7", "T8"):
        assert report.for_proof(world.drafts[name].id) == (concern,)
        assert report.for_theorem(world.theorems[name].id).impact == "none"


def test_a_concern_changes_no_mathematical_state(world):  # S7
    dem = world.dem
    system = dem.axioms.register_system("concern-system")
    for name in ("A", "C"):
        dem.axioms.add_to_system(system.id, world.axioms[name].id)

    def state():
        dem.session.expire_all()
        proofs = dict(dem.session.execute(select(Proof.id, Proof.status)).all())
        return (
            proofs,
            dict(dem.session.execute(select(Theorem.id, Theorem.status)).all()),
            {pid: dem.proofs.is_valid_in_system(pid, system.id) for pid in proofs},
            sorted(t.id for t in dem.axioms.list_theorems_provable_in_system(system.id)),
        )

    before = state()
    assert set(before[2].values()) == {True, False}
    _concern(world, "A")
    assert _report(world).concerns
    assert state() == before


@pytest.mark.parametrize("resolved_only", [False, True])
def test_no_active_concern_costs_one_statement(world, monkeypatch, resolved_only):  # S8
    if resolved_only:
        _concern(world, "A", resolved_at=LATER)

    def forbidden(session):
        pytest.fail("the proofs and the graph must not be read")

    monkeypatch.setattr(axiom_concern, "load_verified_proof_ids", forbidden)
    monkeypatch.setattr(axiom_concern, "load_proof_axiom_usage", forbidden)
    with recorded_sql(world.dem.session) as statements:
        report = _report(world)
    assert len(statements) == 1, statements
    assert report.for_proof(world.proofs["p1"].id) == ()
    assert report.for_theorem(world.theorems["T1"].id).impact == "none"


def test_concerns_are_read_before_proofs_and_proofs_before_the_graph(world):  # S9
    _concern(world, "A")
    with recorded_sql(world.dem.session) as statements:
        _report(world)
    assert "FROM axiom_concern" in statements[0]
    assert "FROM proof " in statements[1] and "proof.status" in statements[1]
    assert "FROM proof_step" in statements[2]
    assert all("axiom_concern" not in statement for statement in statements[1:])


def test_list_active_order_and_single_statement(world):  # S10
    low, high = (f"00000000-0000-4000-8000-00000000000{n}" for n in (1, 2))
    last = _concern(world, "A", title="last", raised_at=LATER)
    _concern(world, "B", "A", public_id=high)
    _concern(world, "C", public_id=low)
    _concern(world, "C", resolved_at=LATER)

    with recorded_sql(world.dem.session) as statements:
        listed = world.dem.axiom_concerns.list_active()
    assert len(statements) == 1, statements
    assert [concern.public_id for concern in listed] == [low, high, last]
    pair = listed[1]
    expected = sorted((world.axioms["A"], world.axioms["B"]), key=lambda axiom: axiom.id)
    assert [(a.id, a.public_id, a.name, a.namespace_name) for a in pair.axioms] == [
        (a.id, a.public_id, a.name, a.namespace.name) for a in expected
    ]


def test_a_concern_without_members_fails_the_whole_answer(world):  # S11
    _concern(world, "A")
    add_concern(world.dem.session, [])
    for read in (world.dem.axiom_concerns.list_active, world.dem.axiom_concerns.report):
        with pytest.raises(ValidationError) as caught:
            read()
        assert caught.value.code == "axiom_impact.empty_set"


@pytest.mark.parametrize(("values", "constraint"), [
    ({"title": "  "}, "ck_axiom_concern_title_not_blank"),
    ({"source_url": "javascript:alert(1)"}, "ck_axiom_concern_source_url_http"),
    ({"resolved_at": RAISED_AT - timedelta(seconds=1)}, "ck_axiom_concern_resolved_after_raised"),
])
def test_database_rejects_a_malformed_concern(world, values, constraint):  # S12
    with pytest.raises(IntegrityError, match=constraint):
        with world.dem.session.begin_nested():
            _concern(world, "A", **values)


def test_database_keeps_an_axiom_that_a_concern_names(world):  # S12
    session = world.dem.session
    unused = world.dem.axioms.register("concern-unused", world.body_formula_id)
    add_concern(session, [unused])
    with pytest.raises(IntegrityError, match="fk_axiom_concern_member_axiom_id_axiom"):
        with session.begin_nested():
            session.execute(text("DELETE FROM axiom WHERE id = :id"), {"id": unused.id})


# --- mutation checks -----------------------------------------------------


def _mutate_any_overlap(monkeypatch):
    monkeypatch.setattr(axiom_impact, "affects", lambda concern, used: bool(concern & used))


def _mutate_count_drafts(monkeypatch):
    def every_status(session):
        grouped = {}
        for theorem_id, proof_id in session.execute(
            select(Proof.theorem_id, Proof.id).order_by(Proof.id)
        ):
            grouped.setdefault(theorem_id, []).append(proof_id)
        return {key: tuple(value) for key, value in grouped.items()}

    monkeypatch.setattr(axiom_concern, "load_verified_proof_ids", every_status)


def _mutate_ignore_lemmas(monkeypatch):
    original = axiom_concern.load_proof_axiom_usage

    def direct_only(session):
        usage = original(session)
        return replace(usage, used_axiom_ids=usage.direct_axiom_ids)

    monkeypatch.setattr(axiom_concern, "load_proof_axiom_usage", direct_only)


@pytest.mark.parametrize(("mutate", "names", "every", "some", "changes"), [
    pytest.param(
        _mutate_any_overlap, ("A", "B"), PAIR_ALL, (),
        {**dict.fromkeys(("T1", "T2", "T3", "T5", "T12", "T13"), "all_proofs"),
         "T4": "some_proofs"},
        id="M1-any-overlap",
    ),
    pytest.param(
        _mutate_count_drafts, ("A",), A_ALL, A_SOME,
        {"T7": "all_proofs", "T8": "some_proofs"},
        id="M2-count-drafts",
    ),
    pytest.param(
        _mutate_ignore_lemmas, ("A",), A_ALL, A_SOME,
        dict.fromkeys(("T2", "T5", "T13", "T14"), "none"),
        id="M3-ignore-lemmas",
    ),
])
def test_mutation_is_detected(world, monkeypatch, mutate, names, every, some, changes):
    _concern(world, *names)
    expected = _expected(world, every, some)
    assert _impacts(world) == expected

    mutate(monkeypatch)
    different = {
        name: impact for name, impact in _impacts(world).items() if impact != expected[name]
    }
    assert different == changes
