"""Imported provenance is display-only in theorem API responses."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.api import DemServices
from dem.db.models import ImportRecord
from dem.db.models.theorem import Proof, Theorem
from webapi.routers.theorems import get_theorem, list_external_sources


SEED_PHASE = "lean_vocabulary"
SEED_DATABASE = "sqlite"


def _record(theorem_id: int) -> ImportRecord:
    now = datetime.now(timezone.utc)
    return ImportRecord(
        theorem_id=theorem_id,
        source_system="lean4",
        source_system_version="v4.33.1",
        library="mathlib",
        library_version="v4.33.1",
        library_commit="0df444a360eaa60ab8c11dca51a86af692955474",
        declaration="of_not_not",
        module="Mathlib.Logic.Basic",
        file="Mathlib/Logic/Basic.lean",
        line=260,
        source_statement="∀ {a : Prop}, ¬¬a → a",
        source_statement_hash="0" * 64,
        universe_params=0,
        source_axioms='["propext", "Classical.choice", "Quot.sound"]',
        translator_version="b2.expr-v1.canonical-v1",
        mapping_table_version="b1.structure-range2-v1",
        prop_encoding="[]",
        check_model="passed",
        check_roundtrip="passed",
        check_toolchain="Lean 4.33.1 / Mathlib v4.33.1",
        check_artifact_hash="1" * 64,
        checked_at=now,
        license="Apache-2.0",
        copyright="Copyright (c) 2016 Jeremy Avigad. All rights reserved.",
        authors="Jeremy Avigad, Leonardo de Moura",
        upstream_origin="human",
        retrieved_at=now,
    )


def test_external_checks_do_not_change_dem_state_or_axiom_dependencies(
    fresh_seeded_session: Session,
) -> None:
    session = fresh_seeded_session
    proof = session.scalar(
        select(Proof).where(Proof.status == "verified").order_by(Proof.id)
    )
    assert proof is not None
    theorem = session.get(Theorem, proof.theorem_id)
    assert theorem is not None
    dem = DemServices(session)
    system = dem.axioms.list_systems()[0]
    before = {
        "status": theorem.status,
        "proof_status": proof.status,
        "axioms": [item.id for item in dem.proofs.list_used_axioms(proof.id)],
        "valid": dem.proofs.is_valid_in_system(proof.id, system.id),
    }

    record = _record(theorem.id)
    session.add(record)
    session.flush()
    response = get_theorem(theorem.public_id, dem)

    assert response.status == before["status"]
    assert "verified" not in response.model_dump()
    assert len(response.external_checks) == 1
    check = response.external_checks[0]
    assert check.declaration == "of_not_not"
    assert check.source_axioms == ["propext", "Classical.choice", "Quot.sound"]
    assert check.copyright == "Copyright (c) 2016 Jeremy Avigad. All rights reserved."
    assert check.axiom_comparison is None
    assert list_external_sources(dem)[0].imported_statements == 1

    session.delete(record)
    session.flush()
    without = get_theorem(theorem.public_id, dem)
    assert without.external_checks == []
    assert {
        "status": theorem.status,
        "proof_status": proof.status,
        "axioms": [item.id for item in dem.proofs.list_used_axioms(proof.id)],
        "valid": dem.proofs.is_valid_in_system(proof.id, system.id),
    } == before


_COMPARISON = {
    "lean": "L-summary",
    "lean_axiom": "Classical.choice",
    "lean_axiom_note": "L-note",
    "dem": "D-summary",
    "dem_unused_axiom": "D-axiom",
}


def _theorem_with_record(session: Session, comparison: str | None) -> Theorem:
    theorem = session.scalar(select(Theorem).order_by(Theorem.id))
    assert theorem is not None
    record = _record(theorem.id)
    record.axiom_comparison = comparison
    session.add(record)
    session.flush()
    return theorem


def test_recorded_axiom_comparison_is_exposed_verbatim(
    fresh_seeded_session: Session,
) -> None:
    session = fresh_seeded_session
    theorem = _theorem_with_record(session, json.dumps(_COMPARISON, ensure_ascii=False))

    check = get_theorem(theorem.public_id, DemServices(session)).external_checks[0]

    assert check.axiom_comparison is not None
    assert check.axiom_comparison.model_dump() == _COMPARISON


@pytest.mark.parametrize(
    "stored",
    [
        "not json",
        "[]",
        json.dumps({key: value for key, value in _COMPARISON.items() if key != "dem"}),
        json.dumps({**_COMPARISON, "extra": "x"}),
        json.dumps({**_COMPARISON, "lean_axiom": None}),
    ],
    ids=["not-json", "array", "missing-key", "extra-key", "null-value"],
)
def test_malformed_axiom_comparison_fails_the_response(
    fresh_seeded_session: Session,
    stored: str,
) -> None:
    session = fresh_seeded_session
    theorem = _theorem_with_record(session, stored)

    with pytest.raises(PydanticValidationError):
        get_theorem(theorem.public_id, DemServices(session))
