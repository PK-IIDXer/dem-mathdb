"""検証済み proof を 1 本も落とさずに照合できることを、公開コーパス全体で固定する。

Lean は使わない。各 proof の DB 上の依存を `#print axioms` の形に書き出して
`check_output` に渡し、体系ごとの数え方をサービス層の答えと突き合わせる。
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from dem.services.axiom import AxiomService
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


def test_every_verified_proof_is_checked(seeded_session: Session) -> None:
    url = _database_url(seeded_session)
    with DemDatabase(url) as db:
        verified = db.verified_proofs()
        justifications = db.definition_justifications()
        closures = {
            proof.proof_id: db.axiom_closures(proof.proof_id, justifications)
            for proof in verified
        }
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
    # Lean は引用を辿った公理だけを報告する。定義の根拠は checker が展開する。
    result = check_output(
        url, "\n".join(_report(proof_id, own) for proof_id, (own, _) in closures.items())
    )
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
