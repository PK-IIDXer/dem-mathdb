"""The shared judgement of which proofs and theorems rest on a set of axioms."""

from dataclasses import replace

import pytest
from sqlalchemy import select
from what_if_fixture import build_impact_world

from dem.db.models.theorem import Proof
from dem.errors import ValidationError
from dem.services import axiom_impact
from dem.services.used_axioms import is_defining_axiom


@pytest.fixture
def world(pg_empty_session):
    return build_impact_world(pg_empty_session)


def _read(session):
    verified = axiom_impact.load_verified_proof_ids(session)
    return verified, axiom_impact.load_proof_axiom_usage(session)


def _judge(world, names, concerns):
    verified, usage = _read(world.dem.session)
    return {
        name: axiom_impact.judge_theorem(
            verified.get(world.theorems[name].id, ()), usage, concerns
        )
        for name in names
    }


def _concern(world, *names):
    return frozenset(world.axioms[name].id for name in names)


@pytest.mark.parametrize(("verified", "affected", "expected"), [
    (0, 0, "none"), (1, 0, "none"), (2, 1, "some_proofs"), (2, 2, "all_proofs"),
])
def test_classify_theorem(verified, affected, expected):
    assert axiom_impact.classify_theorem(verified, affected) == expected


@pytest.mark.parametrize(("verified", "affected"), [(1, 2), (1, -1)])
def test_classify_theorem_rejects_impossible_counts(verified, affected):
    with pytest.raises(ValueError):
        axiom_impact.classify_theorem(verified, affected)


@pytest.mark.parametrize("call", [
    lambda: axiom_impact.require_axiom_set([]),
    lambda: axiom_impact.affects(frozenset(), frozenset({1})),
    lambda: axiom_impact.matching_concerns(frozenset({1}), {"k": frozenset()}),
])
def test_empty_axiom_set_is_rejected(call):
    with pytest.raises(ValidationError) as caught:
        call()
    assert caught.value.code == "axiom_impact.empty_set"


def test_separate_concerns_need_no_shared_axiom(world):
    concerns = {"a": _concern(world, "A"), "b": _concern(world, "B")}
    judgement = _judge(world, ["T3"], concerns)["T3"]
    assert judgement.impact == "all_proofs"
    assert judgement.concern_keys == ("a", "b")
    assert judgement.verified_proof_count == 2


def test_combined_concern_needs_every_axiom(world):
    judged = _judge(world, world.theorems, {"ab": _concern(world, "A", "B")})
    affected = {name for name, item in judged.items() if item.impact != "none"}
    assert affected == {"T9", "T14"}
    assert {judged[name].impact for name in affected} == {"all_proofs"}


def test_theorem_without_verified_proof_is_unaffected(world):
    for judgement in _judge(world, ["T6", "T7"], {"a": _concern(world, "A")}).values():
        assert judgement.impact == "none"
        assert judgement.verified_proof_count == 0


def test_a_draft_is_matched_like_any_proof(world):
    _, usage = _read(world.dem.session)
    used = usage.used(world.drafts["T7"].id)
    assert axiom_impact.matching_concerns(used, {"a": _concern(world, "A")}) == ("a",)


def test_used_and_direct_axioms(world):
    _, usage = _read(world.dem.session)
    used = {name: usage.used(world.proofs[name].id) for name in ("p2", "p5", "p10", "p11")}
    assert used == {
        "p2": _concern(world, "A"), "p5": _concern(world, "A"),
        "p10": _concern(world, "X"), "p11": frozenset(),
    }
    assert all(usage.direct(world.proofs[name].id) == frozenset() for name in used)


def test_used_axioms_agree_with_the_proof_service(world):
    session = world.dem.session
    _, usage = _read(session)
    proof_ids = list(session.scalars(select(Proof.id)))
    assert len(proof_ids) == len(world.proofs) + len(world.drafts)
    for proof_id in proof_ids:
        expected = {
            axiom.id for axiom in world.dem.proofs.list_used_axioms(proof_id)
            if not is_defining_axiom(axiom)
        }
        assert usage.used(proof_id) == expected, proof_id


def test_keys_and_proofs_keep_the_input_order(world):
    concerns = {"b": _concern(world, "B"), "a": _concern(world, "A")}
    used = _concern(world, "A", "B")
    assert axiom_impact.matching_concerns(used, concerns) == ("b", "a")
    _, usage = _read(world.dem.session)
    proof_ids = (world.proofs["p3b"].id, world.proofs["p3a"].id)
    judgement = axiom_impact.judge_theorem(proof_ids, usage, concerns)
    assert judgement.affected_proof_ids == proof_ids
    assert judgement.concern_keys == ("b", "a")


def test_no_concerns_affect_nothing(world):
    judged = _judge(world, world.theorems, {})
    assert {item.impact for item in judged.values()} == {"none"}


# --- mutation checks -----------------------------------------------------
# Each mutation replaces a module global of axiom_impact and must change exactly
# the listed judgements, to the listed values.


def observed(world):
    """(scope, theorem) -> impact, through module attributes only."""
    session = world.dem.session
    verified = axiom_impact.load_verified_proof_ids(session)
    usage = axiom_impact.load_proof_axiom_usage(session)
    scopes = {
        "pair": {"ab": _concern(world, "A", "B")},
        "A": {"a": _concern(world, "A")},
        "X": {"x": _concern(world, "X")},
        "each": {"a": _concern(world, "A"), "b": _concern(world, "B")},
    }
    return {
        (scope, name): axiom_impact.judge_theorem(
            verified.get(theorem.id, ()), usage, concerns
        ).impact
        for scope, concerns in scopes.items()
        for name, theorem in world.theorems.items()
    }


def _expected(world):
    affected = {
        "pair": ({"T9", "T14"}, set()),
        "A": ({"T1", "T2", "T5", "T9", "T12", "T13", "T14"}, {"T3", "T4"}),
        "X": ({"E", "T10"}, set()),
        "each": ({"T1", "T2", "T3", "T5", "T9", "T12", "T13", "T14"}, {"T4"}),
    }
    return {
        (scope, name): (
            "all_proofs" if name in every else "some_proofs" if name in some else "none"
        )
        for scope, (every, some) in affected.items()
        for name in world.theorems
    }


def _changes(scope, impact, *names):
    return {(scope, name): impact for name in names}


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

    monkeypatch.setattr(axiom_impact, "load_verified_proof_ids", every_status)


def _mutate_ignore_lemmas(monkeypatch):
    original = axiom_impact.load_proof_edges

    def without_lemmas(session):
        return replace(original(session), applied_proof_ids={})

    monkeypatch.setattr(axiom_impact, "load_proof_edges", without_lemmas)


def _mutate_ignore_existence_proofs(monkeypatch):
    original = axiom_impact.load_definition_axioms

    def without_existence(session):
        return replace(original(session), existence_proof_ids={})

    monkeypatch.setattr(axiom_impact, "load_definition_axioms", without_existence)


def _mutate_zero_is_all(monkeypatch):
    def classify(verified_count, affected_count):
        if affected_count == verified_count:
            return "all_proofs"
        return "none" if affected_count == 0 else "some_proofs"

    monkeypatch.setattr(axiom_impact, "classify_theorem", classify)


def _mutate_require_shared_concern(monkeypatch):
    def shared_only(verified_proof_ids, usage, concerns):
        matched = [
            set(axiom_impact.matching_concerns(usage.used(proof_id), concerns))
            for proof_id in verified_proof_ids
        ]
        shared = set.intersection(*matched) if matched else set()
        affected = tuple(verified_proof_ids) if shared else ()
        return axiom_impact.TheoremJudgement(
            axiom_impact.classify_theorem(len(verified_proof_ids), len(affected)),
            len(verified_proof_ids),
            affected,
            tuple(key for key in concerns if key in shared),
        )

    monkeypatch.setattr(axiom_impact, "judge_theorem", shared_only)


MUTATIONS = {
    # Only a combined concern can tell "every axiom" from "any axiom".
    "M1-any-overlap": (_mutate_any_overlap, {
        **_changes("pair", "all_proofs", "T1", "T2", "T3", "T5", "T12", "T13"),
        **_changes("pair", "some_proofs", "T4"),
    }),
    "M2-count-drafts": (_mutate_count_drafts, {
        **_changes("A", "all_proofs", "T7"),
        **_changes("A", "some_proofs", "T8"),
        **_changes("each", "all_proofs", "T7"),
        **_changes("each", "some_proofs", "T8"),
    }),
    # p14 still cites B directly, so only the "each" scope keeps T14.
    "M3-ignore-lemmas": (_mutate_ignore_lemmas, {
        **_changes("A", "none", "T2", "T5", "T13", "T14"),
        **_changes("each", "none", "T2", "T5", "T13"),
        **_changes("pair", "none", "T14"),
    }),
    "M4-ignore-existence-proofs": (_mutate_ignore_existence_proofs, {
        **_changes("X", "none", "T10"),
    }),
    "M5-zero-is-all": (_mutate_zero_is_all, {
        key: "all_proofs"
        for scope in ("pair", "A", "X", "each")
        for key in _changes(scope, "all_proofs", "T6", "T7")
    }),
    "M6-require-shared-concern": (_mutate_require_shared_concern, {
        **_changes("each", "none", "T3", "T4"),
        **_changes("A", "none", "T3", "T4"),
    }),
}


@pytest.mark.parametrize("mutation", MUTATIONS)
def test_mutation_is_detected(world, monkeypatch, mutation):
    expected = _expected(world)
    assert observed(world) == expected

    mutate, changes = MUTATIONS[mutation]
    mutate(monkeypatch)
    mutated = observed(world)

    different = {key: value for key, value in mutated.items() if value != expected[key]}
    assert different == changes
