"""検証済み proof を 1 本も落とさずに照合できることを、公開コーパス全体で固定する。

Lean は使わない。各 proof の DB 上の依存を `#print axioms` の形に書き出して
`check_output` に渡し、体系ごとの数え方をサービス層の答えと突き合わせる。
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from dem.services.axiom import AxiomService
from dem.services.used_axioms import (
    load_definition_axioms,
    load_proof_edges,
    used_axiom_ids_by_proof,
)
from scripts.backtest.check_axioms import check_output
from scripts.backtest.dem_db import DemDatabase

SEED_PHASE = "public_proof_pinning"
SPEC = json.loads(
    (Path(__file__).parent / "fixtures" / "public-proof-pinning-spec.json").read_text(encoding="utf-8")
)


def _database_url(session: Session) -> str:
    return session.get_bind().engine.url.render_as_string(hide_password=False)


def _report(proof_id: int, axioms: set[int]) -> str:
    if not axioms:
        return f"'dem_p{proof_id}' does not depend on any axioms"
    names = ", ".join(f"dem_ax{i}" for i in sorted(axioms))
    return f"'dem_p{proof_id}' depends on axioms: [{names}]"


def test_every_verified_proof_is_checked(
    seeded_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = _database_url(seeded_session)
    with DemDatabase(url) as db:
        verified = db.verified_proofs()
        systems = db.axiom_systems()
        derived = db.definition_derived_axiom_ids()
        names = {axiom.id: axiom.name for axiom in db.axioms()}
        total = db.connection.execute(
            text("select count(*) from proof where status = 'verified'")
        ).scalar_one()
        proof_ids = dict(
            db.connection.execute(text("select public_id, id from proof")).all()
        )

    assert len(verified) == total > 0
    definitions = load_definition_axioms(seeded_session)
    edges = load_proof_edges(seeded_session)
    service_full = used_axiom_ids_by_proof(edges, definitions)
    service_own = used_axiom_ids_by_proof(edges, replace(definitions, existence_proof_ids={}))

    # checker が実際に使う閉包を記録して、サービス層の答えと突き合わせる。
    closures: dict[int, tuple[set[int], set[int]]] = {}
    compute = DemDatabase.axiom_closures

    def recording(self, proof_id, justifications):
        closures[proof_id] = compute(self, proof_id, justifications)
        return closures[proof_id]

    monkeypatch.setattr(DemDatabase, "axiom_closures", recording)

    # Lean は引用を辿った公理だけを報告する。定義の根拠は checker が展開する。
    result = check_output(
        url,
        "\n".join(
            _report(p.proof_id, service_own.get(p.proof_id, frozenset())) for p in verified
        ),
    )

    assert set(closures) == {p.proof_id for p in verified}
    assert any(service_full.values())
    for proof_id, (own, full) in closures.items():
        assert own == service_own.get(proof_id, frozenset()), proof_id
        assert full == service_full.get(proof_id, frozenset()), proof_id
    assert result.mismatches == []
    assert result.forbidden == []
    assert result.missing_from_lean == []
    assert result.checked == total
    assert result.checked_theorems == len({proof.theorem_id for proof in verified})

    service = AxiomService(seeded_session)
    bulk = dict(result.systems)
    primary = dict(result.primary_systems)
    assert len(bulk) == len(systems) > 0
    for system_id, system_name, _ in systems:
        label = f"[{system_id}] {system_name}"
        assert bulk[label] == len(service.list_theorems_provable_in_system(system_id)), label
        assert primary[label] <= bulk[label], label
    assert any(primary[label] < bulk[label] for label in bulk)

    members = {name: ids for _, name, ids in systems}
    assert len(members) == len(systems)
    for theorem in SPEC["theorems"]:
        for row in theorem["proofs"]:
            _, full = closures[proof_ids[row["proof_id"]]]
            assert sorted(names[i] for i in full) == row["axioms"], row["name"]
            valid = [name for name in SPEC["systems"] if full - derived <= members[name]]
            assert valid == row["valid"], row["name"]
