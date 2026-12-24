"""Aggregation, input checks and read-only behaviour of the what-if service."""

import re
from uuid import uuid4

import pytest
from sqlalchemy import event, select
from what_if_fixture import build_impact_world

from dem.db.models.inference import Axiom
from dem.db.models.theorem import Proof, Theorem
from dem.errors import (
    DefinitionIntegrityError,
    NotFoundError,
    ProofValidationError,
    ValidationError,
)
from dem.services import axiom_impact
from dem.services.proof import ProofService
from dem.services.system_tags import HIDDEN_THEOREM_TAGS
from dem.types import TheoremStepInput


@pytest.fixture
def world(pg_empty_session):
    return build_impact_world(pg_empty_session)


def _run(world, *names, visible=False):
    return world.dem.what_if.without_axioms(
        [world.axioms[name].public_id for name in names],
        hidden_tags=HIDDEN_THEOREM_TAGS if visible else frozenset(),
    )


def _rows(world, result):
    by_id = {theorem.id: name for name, theorem in world.theorems.items()}
    return {by_id[row.theorem_id]: row for row in result.affected}


def _ids(world, names):
    return tuple(world.axioms[name].id for name in names)


# without -> (affected, verified, all, some, direct) with every theorem counted
EXPECTED = {
    ("A",): (
        9, 15,
        {"T1", "T2", "T5", "T9", "T12", "T13", "T14"}, {"T3", "T4"},
        {"T1", "T3", "T4", "T9", "T12"},
    ),
    ("A", "B"): (
        10, 15,
        {"T1", "T2", "T3", "T5", "T9", "T12", "T13", "T14"}, {"T4"},
        {"T1", "T3", "T4", "T9", "T12", "T14"},
    ),
    ("C",): (2, 15, {"T8"}, {"T4"}, {"T4", "T8"}),
    ("X",): (2, 15, {"E", "T10"}, set(), {"E"}),
}


@pytest.mark.parametrize(("without", "visible"), [
    (("A",), False), (("A",), True), (("A", "B"), False), (("A", "B"), True),
    (("C",), False), (("X",), False),
])
def test_counts_and_theorem_sets(world, without, visible):
    affected, verified, every, some, direct = EXPECTED[without]
    total = len(world.theorems)
    if visible:  # T12 carries the exploration tag and has one affected proof
        affected, verified, total = affected - 1, verified - 1, total - 1
        every, direct = every - {"T12"}, direct - {"T12"}
    result = _run(world, *without, visible=visible)
    rows = _rows(world, result)

    assert (result.affected_proof_count, result.verified_proof_count) == (affected, verified)
    assert {name for name, row in rows.items() if row.impact == "all_proofs"} == every
    assert {name for name, row in rows.items() if row.impact == "some_proofs"} == some
    assert {name for name, row in rows.items() if row.cites_directly} == direct
    assert result.all_proofs_count == len(every)
    assert result.some_proofs_count == len(some)
    assert result.none_count == total - len(every) - len(some)
    assert result.direct_theorem_count == len(direct)
    assert [row.theorem_id for row in result.affected] == sorted(
        row.theorem_id for row in result.affected
    )
    for row in rows.values():
        assert row.direct_axiom_ids or row.indirect_axiom_ids
        assert not set(row.direct_axiom_ids) & set(row.indirect_axiom_ids)


def test_direct_and_indirect_are_split_per_axiom(world):
    row = _rows(world, _run(world, "A", "B"))["T14"]
    assert row.direct_axiom_ids == _ids(world, ["B"])
    assert row.indirect_axiom_ids == _ids(world, ["A"])
    assert row.cites_directly


def test_descriptive_definition_is_indirect_and_its_proof_direct(world):
    rows = _rows(world, _run(world, "X"))
    assert (rows["T10"].direct_axiom_ids, rows["T10"].indirect_axiom_ids) == ((), _ids(world, "X"))
    assert (rows["E"].direct_axiom_ids, rows["E"].indirect_axiom_ids) == (_ids(world, "X"), ())


def test_citation_is_judged_over_the_verified_proofs(world):
    # One proof that cites A itself and also applies a lemma using A.
    world.theorem("S1")
    world.proof("S1", world.apply("p1"), world.cite("A"))
    # One direct proof and one through a lemma.
    world.theorem("S2")
    world.proof("S2", world.cite("A"))
    world.proof("S2", world.apply("p1"))
    # Only a draft cites A itself; the verified proof goes through a lemma.
    world.theorem("S3")
    world.proof("S3", world.cite("A"), verify=False)
    world.proof("S3", world.apply("p1"))

    rows = _rows(world, _run(world, "A"))
    for name in ("S1", "S2"):
        assert rows[name].direct_axiom_ids == _ids(world, "A"), name
        assert rows[name].indirect_axiom_ids == ()
    assert rows["S3"].direct_axiom_ids == ()
    assert rows["S3"].indirect_axiom_ids == _ids(world, "A")
    assert rows["S3"].verified_proof_count == 1
    # A citing step that does not feed the last line still counts as use.
    assert _rows(world, _run(world, "B"))["T9"].impact == "all_proofs"


@pytest.mark.parametrize("without", [("A",), ("B",), ("C",), ("X",), ("A", "B")])
def test_all_proofs_is_the_complement_of_provability(world, without):
    axioms = world.dem.axioms
    system = axioms.register_system(f"what-if-system-{'-'.join(without).lower()}")
    excluded = set(_ids(world, without))
    for axiom in axioms.list_axioms():
        if axiom.definition_id is None and axiom.id not in excluded:
            axioms.add_to_system(system.id, axiom.id)
    with_verified = set(world.dem.session.scalars(
        select(Proof.theorem_id).where(Proof.status == "verified")
    ))
    provable = {theorem.id for theorem in axioms.list_theorems_provable_in_system(system.id)}
    lost = {
        row.theorem_id for row in _run(world, *without).affected if row.impact == "all_proofs"
    }

    assert lost == with_verified - provable
    assert lost and provable


def test_hidden_theorems_leave_counts_and_list_but_stay_in_the_graph(world):
    everything = _run(world, "A")
    visible = _run(world, "A", visible=True)
    rows = _rows(world, visible)
    assert "T12" not in rows and "T12" in _rows(world, everything)
    assert rows["T13"].impact == "all_proofs"
    assert (
        visible.all_proofs_count + visible.some_proofs_count + visible.none_count
        == len(world.theorems) - 1
    )


def test_duplicates_are_removed_keeping_the_first_occurrence(world):
    result = _run(world, "B", "A", "B")
    assert [axiom.id for axiom in result.without] == list(_ids(world, ["B", "A"]))
    assert _rows(world, result)["T9"].direct_axiom_ids == _ids(world, ["B", "A"])


def _rejected(world, values, error, code):
    with pytest.raises(error) as caught:
        world.dem.what_if.without_axioms(values)
    assert caught.value.code == code
    return caught.value


def test_input_errors_and_their_order(world):
    a = world.axioms["A"]
    defining = world.defining["predicate"].public_id
    descriptive = world.defining["descriptive"].public_id
    unknown = str(uuid4())

    for values in ([], [""], ["   "], [a.public_id, " "], [" ", unknown, defining]):
        _rejected(world, values, ValidationError, "what_if.axioms_required")

    for value in (
        unknown, str(a.id), a.public_id.upper(), f" {a.public_id}",
        f"{a.public_id}\x00", "\x00",
    ):
        error = _rejected(world, [value], NotFoundError, "what_if.axiom_not_found")
        assert (error.entity, error.id, error.details) == ("Axiom", value, {"public_ids": [value]})

    error = _rejected(
        world, [defining, "no-b", a.public_id, "no-a", "no-b"],
        NotFoundError, "what_if.axiom_not_found",
    )
    assert error.id == "no-b"
    assert error.details == {"public_ids": ["no-b", "no-a"]}

    error = _rejected(
        world, [descriptive, a.public_id, defining, descriptive],
        ValidationError, "what_if.defining_axiom",
    )
    assert error.details == {"public_ids": [descriptive, defining]}


def test_rejected_proofs_are_not_counted(world):
    def reject(theorem):
        # The last line is the witness statement, which is not the goal.
        proof = world.proof(theorem, world.cite("A"), world.cite("X"), verify=False)
        with pytest.raises(ProofValidationError):
            world.dem.proofs.validate(proof.id)
        assert proof.status == "rejected"

    before = _run(world, "A")
    reject("T8")
    assert _run(world, "A") == before

    world.theorem("R")
    reject("R")
    after = _run(world, "A")
    assert after.affected == before.affected
    assert after.none_count == before.none_count + 1
    assert after.verified_proof_count == before.verified_proof_count


def _state(world, systems):
    session = world.dem.session
    proofs = ProofService(session)  # no cached closures from earlier calls
    proof_rows = list(session.execute(select(Proof.id, Proof.status).order_by(Proof.id)))
    return (
        proof_rows,
        list(session.execute(select(Theorem.id, Theorem.status).order_by(Theorem.id))),
        [
            (proof_id, system.id, proofs.is_valid_in_system(proof_id, system.id))
            for proof_id, _ in proof_rows
            for system in systems
        ],
    )


def test_simulation_changes_nothing(world):
    axioms = world.dem.axioms
    empty = axioms.register_system("what-if-empty")
    some = axioms.register_system("what-if-some")
    axioms.add_to_system(some.id, world.axioms["A"].id)
    before = _state(world, [empty, some])

    for names in (("A",), ("A", "B", "C", "X")):
        _run(world, *names)
        _run(world, *names, visible=True)
    session = world.dem.session
    assert not session.new and not session.dirty and not session.deleted

    assert _state(world, [empty, some]) == before


def test_statements_only_read_and_do_not_grow_with_proofs(world):
    session = world.dem.session
    public_id = world.axioms["A"].public_id
    connection = session.connection()  # open the transaction before recording
    statements: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany) -> None:  # noqa: ANN001
        statements.append(statement)

    def measure():
        session.expire_all()
        statements.clear()
        event.listen(connection, "before_cursor_execute", record)
        try:
            world.dem.what_if.without_axioms([public_id], hidden_tags=HIDDEN_THEOREM_TAGS)
        finally:
            event.remove(connection, "before_cursor_execute", record)
        assert statements
        assert all(statement.lstrip().startswith("SELECT") for statement in statements)
        # Verified proofs are read before the graph (dem/services/axiom_impact.py).
        [verified] = [i for i, text in enumerate(statements) if re.search(r"FROM proof\b", text)]
        [steps] = [i for i, text in enumerate(statements) if "FROM proof_step" in text]
        assert verified < steps
        return len(statements)

    before = measure()
    for index in range(20):
        world.theorem(f"S{index}")
        world.proof(f"S{index}", TheoremStepInput(world.proofs["p1"].id))
    session.flush()
    connection = session.connection()
    assert measure() == before


def test_integrity_errors_are_not_swallowed(world, monkeypatch):
    damaged = DefinitionIntegrityError("damaged", axiom_id=1, definition_id=1)

    def fail(session):
        raise damaged

    monkeypatch.setattr(axiom_impact, "load_definition_axioms", fail)
    with pytest.raises(DefinitionIntegrityError) as caught:
        _run(world, "A")
    assert caught.value is damaged


def test_every_axiom_of_the_world_is_known(world):
    """Guards the expectations above: only A, B, C and X are not defining axioms."""
    ids = set(world.dem.session.scalars(select(Axiom.id).where(Axiom.definition_id.is_(None))))
    assert ids == set(_ids(world, ["A", "B", "C", "X"]))
    assert len(world.theorems) == 15
    assert len(world.proofs) == 15
