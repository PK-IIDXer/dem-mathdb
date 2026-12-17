"""Adversarial mutation matrix V2-V11 for B-PG1 PostgreSQL write audit triggers."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, select, text

from dem.db.models import Axiom, PackageRelease, Symbol, Tag
from beta2_support import base_api, content_digests, published_api  # noqa: F401
from pg_write_audit import AUDIT_TABLE, PgWriteAuditor, verify_export_catalog_freeze
from scripts.beta_base import publish_all

SEED_PHASE = "public_demo"


def _published_axiom_and_symbol(api):
    with api.session() as dem:
        axiom = dem.session.scalar(select(Axiom).where(Axiom.release_id.is_not(None)).order_by(Axiom.id).limit(1))
        symbol = dem.session.scalar(select(Symbol).where(Symbol.release_id.is_not(None)).order_by(Symbol.id).limit(1))
        return axiom.id, symbol.id


def test_v2_and_v10_paired_tag_attach_caught_on_post_and_r2_required(published_api):
    """V2 & V10: attaching a tag to a published axiom is caught immediately by R2 (not hidden by later DELETE)."""
    api = published_api
    axiom_id, _ = _published_axiom_and_symbol(api)
    auditor = PgWriteAuditor.install(api.engine)
    with api.engine.begin() as conn:
        conn.exec_driver_sql("DROP TRIGGER published_axiom_tag_insert ON axiom_tag")
        conn.exec_driver_sql("DROP TRIGGER published_axiom_tag_delete ON axiom_tag")

    with api.engine.begin() as conn:
        tag_id = conn.execute(text("INSERT INTO tag (name) VALUES ('v2-probe-tag') RETURNING id")).scalar_one()
    auditor.assert_step(expect_no_writes=False, context_label="V2 create user tag")

    # Simulate tampered POST /axioms/{user}/tags that also attaches to published axiom.
    with api.engine.begin() as conn:
        conn.execute(text("INSERT INTO axiom_tag (axiom_id, tag_id) VALUES (:a, :t)"), {"a": axiom_id, "t": tag_id})
    with pytest.raises(AssertionError, match=r"R2\(ii\) violation.*axiom_tag\.axiom_id"):
        auditor.assert_step(expect_no_writes=False, context_label="V2 POST attach")

    # V10 mutation: disabling R2 lets a new paired write onto the published axiom slip through.
    with api.engine.begin() as conn:
        tag_id_2 = conn.execute(text("INSERT INTO tag (name) VALUES ('v10-probe-tag') RETURNING id")).scalar_one()
    auditor.assert_step(expect_no_writes=False, context_label="V10 create second tag")
    with api.engine.begin() as conn:
        conn.execute(text("INSERT INTO axiom_tag (axiom_id, tag_id) VALUES (:a, :t)"), {"a": axiom_id, "t": tag_id_2})
    auditor.enforce_r2 = False
    auditor.assert_step(expect_no_writes=False, context_label="V10 R2 disabled")


def test_v3_and_v9_non_export_column_update_caught_by_r1(published_api):
    """V3 & V9: updating a non-exported column on a baseline row is caught by R1; disabling R1 misses it."""
    api = published_api
    _, symbol_id = _published_axiom_and_symbol(api)
    auditor = PgWriteAuditor.install(api.engine)
    with api.engine.begin() as conn:
        conn.exec_driver_sql("DROP TRIGGER published_symbol_update ON symbol")

    with api.engine.begin() as conn:
        conn.execute(text("UPDATE symbol SET usage_count = usage_count + 1 WHERE id = :id"), {"id": symbol_id})
    with pytest.raises(AssertionError, match=r"R1 violation.*UPDATE touched baseline row symbol"):
        auditor.assert_step(expect_no_writes=False, context_label="V3 non-export update")

    # V9 mutation: disabling R1 lets a baseline row UPDATE (with no R2 FK violation) slip through.
    with api.engine.begin() as conn:
        ns_id = conn.execute(text("SELECT id FROM namespace ORDER BY id LIMIT 1")).scalar_one()
        conn.execute(text("UPDATE namespace SET name = name WHERE id = :id"), {"id": ns_id})
    auditor.enforce_r1 = False
    auditor.assert_step(expect_no_writes=False, context_label="V9 R1 disabled")


def test_v4_external_engine_update_caught_by_db_audit(published_api):
    """V4: a write committed through an independent engine is still captured and rejected by DB audit."""
    api = published_api
    _, symbol_id = _published_axiom_and_symbol(api)
    auditor = PgWriteAuditor.install(api.engine)
    with api.engine.begin() as conn:
        conn.exec_driver_sql("DROP TRIGGER published_symbol_update ON symbol")

    rogue = create_engine(api.engine.url)
    try:
        with rogue.begin() as conn:
            conn.execute(text("UPDATE symbol SET remarks = 'rogue' WHERE id = :id"), {"id": symbol_id})
    finally:
        rogue.dispose()

    with pytest.raises(AssertionError, match=r"R1 violation.*symbol"):
        auditor.assert_step(expect_no_writes=False, context_label="V4 external engine")


def test_v5_replica_role_and_r4_sql_guard(published_api):
    """V5: R4 SQL watcher catches session_replication_role attempts, and ENABLE ALWAYS triggers stay active."""
    api = published_api
    auditor = PgWriteAuditor.install(api.engine)

    with auditor.watch_r4_sql():
        with api.engine.connect() as conn:
            try:
                conn.exec_driver_sql("SET LOCAL session_replication_role = replica")
            except Exception:
                # Non-superuser role rejects SET session_replication_role at PG level too.
                pass
    with pytest.raises(AssertionError, match="R4 SQL violation"):
        auditor.assert_step(expect_no_writes=True, context_label="V5 replica role attempt")

    # Also verify catalog fingerprint detects trigger tampering (R4).
    with api.engine.begin() as conn:
        conn.exec_driver_sql("DROP TRIGGER published_symbol_update ON symbol")
    with pytest.raises(AssertionError, match="R4 violation"):
        auditor.assert_catalog_unchanged()


def test_v6_catalog_frozen_and_r3_fallback_when_unfrozen(published_api):
    """V6: frozen catalog writes pass R1-R4; unfrozen catalog writes (G) trigger R3 digest check."""
    api = published_api
    before = content_digests(api)
    auditor = PgWriteAuditor.install(api.engine)
    assert auditor.unfrozen_catalog_tables == {"formula_type", "inference_rule", "symbol_role", "symbol_type"}

    # Inserting a fresh tag (frozen in _archive_catalogs) does not trigger R3.
    called = []
    with api.engine.begin() as conn:
        conn.execute(text("INSERT INTO tag (name) VALUES ('v6-frozen-tag')"))
    auditor.assert_step(expect_no_writes=False, context_label="V6 frozen", check_unfrozen_digests=lambda: called.append(True))
    assert called == []
    assert content_digests(api) == before

    # Inserting into an unfrozen catalog table in G (inference_rule) triggers R3
    # and catches the resulting export change.
    with api.engine.begin() as conn:
        conn.execute(text("INSERT INTO inference_rule (name, kind, tier, premise_count) VALUES ('v6-probe-rule', 'modus_ponens', 'primitive', 2)"))

    def check_digests():
        called.append(True)
        assert content_digests(api) == before, "R3 caught unfrozen catalog export change"

    with pytest.raises(AssertionError, match="R3 caught unfrozen catalog export change"):
        auditor.assert_step(expect_no_writes=False, context_label="V6 unfrozen", check_unfrozen_digests=check_digests)
    assert called == [True]


def test_v8_disabled_audit_caught_by_positive_control(published_api):
    """V8: disabling the audit trigger on tag causes the positive control to fail immediately."""
    api = published_api
    auditor = PgWriteAuditor.install(api.engine)
    with api.engine.begin() as conn:
        conn.exec_driver_sql("ALTER TABLE tag DISABLE TRIGGER dem_test_audit_row_tag")
    with pytest.raises(AssertionError, match="Positive control failed"):
        auditor.run_positive_control()


def test_v11_unfrozen_tags_catalog_caught_by_p_b1b(base_api):
    """V11: removing tags.jsonl from a published release's _archive_catalogs fails P-B1b."""
    api = base_api
    publish_all(api.engine)
    assert "tag" not in verify_export_catalog_freeze(api.engine)

    with api.engine.begin() as conn:
        conn.exec_driver_sql("DROP TRIGGER published_package_release_update ON package_release")
        conn.execute(
            text(
                "UPDATE package_release "
                "SET manifest = (manifest::jsonb #- '{_archive_catalogs,tags.jsonl}')::json "
                "WHERE id = (SELECT MIN(id) FROM package_release WHERE published_at IS NOT NULL)"
            )
        )

    assert "tag" in verify_export_catalog_freeze(api.engine)
    with pytest.raises(AssertionError, match="P-B1b violation.*tag"):
        PgWriteAuditor.install(api.engine)


def test_truncate_is_captured_and_rejected(published_api):
    """TRUNCATE triggers are installed ENABLE ALWAYS and rejected as R1/R4 violations."""
    api = published_api
    auditor = PgWriteAuditor.install(api.engine)
    with api.engine.begin() as conn:
        conn.exec_driver_sql("TRUNCATE TABLE authoring_provenance")
    with pytest.raises(AssertionError, match=r"R1/R4 violation.*TRUNCATE on authoring_provenance"):
        auditor.assert_step(expect_no_writes=False, context_label="truncate probe")
