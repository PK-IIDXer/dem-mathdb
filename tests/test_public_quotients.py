"""Definition mutation coverage for the public quotient statements."""

import json
from pathlib import Path

import pytest
from sqlalchemy import select

from dem.db.models import Proof, Theorem
from dem.db.seeds.public_map_properties import MapPropertyProofs
from dem.db.seeds.public_quotients import QuotientProofs
from dem.db.seeds.public_quotients_data import MAP_PROPERTY_STATEMENTS, QUOTIENT_STATEMENTS
from dem.db.seeds.public_relation_definitions import DEFINITIONS, register_definitions
from dem.db.seeds.public_relations import SetRelationProofs
from dem.db.seeds.public_unique_existence import seed_public_unique_existence
from dem.errors import ProofValidationError, ValidationError
from test_public_relations_maps import assert_definition


SEED_PHASE = "public_class_relations"
SPEC = json.loads((Path(__file__).parent / "fixtures/public-relations-maps-spec.json").read_text(encoding="utf-8"))
QUOTIENT_ROWS = {row["key"]: row for row in SPEC["theorems"] if row.get("key") in QUOTIENT_STATEMENTS | MAP_PROPERTY_STATEMENTS}


def seed_existing_relations(session):
    seed_public_unique_existence(session)
    register_definitions(session, "relations")
    SetRelationProofs(session, "relations").seed()


@pytest.mark.content_mutation
@pytest.mark.parametrize(("name", "symbol", "failure"), [
    ("QS-M1", "IsEquivRel", "ER1"),
    ("QS-M2", "IsEquivRel", "ER4"),
    ("QS-M3", "IsEquivRel", "ER3"),
    ("QS-M4", "EqClass", "EC1"),
    ("QS-M5", "IsCongruence", "CG2"),
    ("QS-M6", "QuotOp", "QOa"),
    ("QS-M7", "IsInjection", "IJ1"),
    ("QS-M8", "KerRel", "KRa"),
])
def test_definition_mutation(seed_snapshot_factory, monkeypatch, name, symbol, failure):
    mutations = {
        "QS-M1": lambda body: body.removeprefix("IsSet(X) ∧ ")[1:-1],
        "QS-M2": lambda body: body.replace(
            "x ∈ X → (y ∈ X → (⟨,⟩(x, y) ∈ R → ⟨,⟩(y, x) ∈ R))))",
            "⟨,⟩(x, y) ∈ R → ⟨,⟩(y, x) ∈ R))",
        ),
        "QS-M3": lambda body: body.replace("(∀ x. (x ∈ X → ⟨,⟩(x, x) ∈ R)) ∧ ", ""),
        "QS-M4": lambda body: body.replace("IsSet(y) ∧ ", ""),
        "QS-M5": lambda _body: "IsEquivRel(R, X) ∧ IsMap(f, X × X, X)",
        "QS-M6": lambda body: body.replace("ev(f, ⟨,⟩(x, y))", "ev(f, ⟨,⟩(y, x))"),
        "QS-M7": lambda _body: "IsMap(f, X, Y)",
        "QS-M8": lambda body: body.replace("(x ∈ X ∧ (y ∈ X ∧", "(y ∈ X ∧").removesuffix(")"),
    }
    mutated = tuple(
        (key, kind, params, mutations[name](body) if key == symbol else body, latex, precedence)
        for key, kind, params, body, latex, precedence in DEFINITIONS["relations"]
    )
    assert mutated != DEFINITIONS["relations"]
    monkeypatch.setitem(DEFINITIONS, "relations", mutated)

    with seed_snapshot_factory.session("public_mk", "sqlite") as session:
        seed_existing_relations(session)
        with pytest.raises(AssertionError):
            assert_definition(session, next(row for row in SPEC["definitions"] if row["name"] == symbol))

        with pytest.raises((ValidationError, ProofValidationError, ValueError)):
            QuotientProofs(session, "relations").seed()
            MapPropertyProofs(session, "relations").seed()
        verified = set(session.scalars(
            select(Theorem.name).join(Proof, Proof.theorem_id == Theorem.id).where(Proof.status == "verified")
        ))
        ordered = list(QUOTIENT_ROWS)
        expected_prefix = {QUOTIENT_ROWS[key]["name"] for key in ordered[:ordered.index(failure)]}
        assert verified & {row["name"] for row in QUOTIENT_ROWS.values()} == expected_prefix
        assert session.scalar(select(Theorem).where(Theorem.name == QUOTIENT_ROWS[failure]["name"])) is None
