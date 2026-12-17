"""PostgreSQL DB-side write audit triggers and rules R1-R4 (Track 3 B-PG1)."""
from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass, field
from uuid import uuid4

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine

from dem.db.package_triggers import DETAILS, ENTITIES
from webapi.package_export import _OWNERS
from webapi.workspace_export import _JSONL_EXPORTS

AUDIT_TABLE = "dem_test_write_audit"
AUDIT_ROW_FN = "dem_test_audit_row"
AUDIT_TRUNC_FN = "dem_test_audit_truncate"

# Exact 9-edge allowlist L confirmed by P-B1a (track123_precheck_report.md §4.3).
ALLOWLISTED_B_FK_EDGES: frozenset[tuple[str, str, str, str]] = frozenset({
    ("axiom", "formula_id", "formula", "id"),
    ("axiom_system_member", "axiom_id", "axiom", "id"),
    ("formula", "formula_type_id", "formula_type", "id"),
    ("formula_token", "symbol_id", "symbol", "id"),
    ("proof_step", "axiom_id", "axiom", "id"),
    ("proof_step", "conclusion_formula_id", "formula", "id"),
    ("symbol", "symbol_type_id", "symbol_type", "id"),
    ("theorem", "conclusion_formula_id", "formula", "id"),
    ("theorem_premise", "formula_id", "formula", "id"),
})

# Static R2(i) invariants on L: DETAILS parent edges, ENTITIES.release_id,
# and formula_token.formula_id MUST NEVER enter L.
_FORBIDDEN_EDGE_PAIRS = (
    {(table, column) for table, (_, column) in DETAILS.items()}
    | {(table, "release_id") for table in ENTITIES}
    | {("formula_token", "formula_id")}
)
assert not ({(s, c) for s, c, _, _ in ALLOWLISTED_B_FK_EDGES} & _FORBIDDEN_EDGE_PAIRS), (
    "R2(i) violation in ALLOWLISTED_B_FK_EDGES"
)

CATALOG_MEMBER_TABLES: dict[str, str] = {
    "tags.jsonl": "tag",
    "namespaces.jsonl": "namespace",
    "formula_types.jsonl": "formula_type",
    "symbol_types.jsonl": "symbol_type",
    "inference_rules.jsonl": "inference_rule",
    "symbol_roles.jsonl": "symbol_role",
}
REQUIRED_FROZEN_CATALOG_TABLES: frozenset[str] = frozenset({"tag", "namespace"})
_EXPECTED_EXPORT_MEMBERS = (
    {f"{name}.jsonl" for name in _OWNERS}
    | {"formulas.jsonl", "formula_tokens.jsonl"}
    | set(CATALOG_MEMBER_TABLES)
)


def verify_export_catalog_freeze(engine: Engine) -> set[str]:
    """Verify P-B1b: export members match the 4 known classes and all catalogs are frozen.

    Returns the set of unfrozen catalog table names (expected empty).
    """
    actual_members = {item.filename for item in _JSONL_EXPORTS}
    assert actual_members == _EXPECTED_EXPORT_MEMBERS, (
        f"P-B1b violation: unexpected export members {actual_members ^ _EXPECTED_EXPORT_MEMBERS}"
    )

    unfrozen_tables: set[str] = set()
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT id, manifest FROM package_release "
                "WHERE published_at IS NOT NULL ORDER BY id"
            )
        ).all()
        assert rows, "P-B1b requires at least one published release"
        for release_id, manifest in rows:
            catalogs = (manifest or {}).get("_archive_catalogs") or {}
            for filename, table_name in CATALOG_MEMBER_TABLES.items():
                if filename not in catalogs:
                    unfrozen_tables.add(table_name)
    return unfrozen_tables


def catalog_fingerprint(engine: Engine) -> dict[str, object]:
    """Capture R4 DDL/trigger/function/column fingerprint excluding our audit objects."""
    with engine.connect() as conn:
        triggers = dict(
            conn.execute(
                text(
                    """
                    SELECT t.tgname,
                           ARRAY[pg_get_triggerdef(t.oid), t.tgenabled::text]
                    FROM pg_trigger t
                    JOIN pg_class c ON c.oid = t.tgrelid
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE NOT t.tgisinternal
                      AND n.nspname = current_schema()
                      AND c.relname <> :audit_table
                      AND t.tgname NOT LIKE 'dem_test_audit_%'
                    ORDER BY t.tgname
                    """
                ),
                {"audit_table": AUDIT_TABLE},
            ).all()
        )
        functions = dict(
            conn.execute(
                text(
                    """
                    SELECT p.proname || '(' || pg_get_function_identity_arguments(p.oid) || ')',
                           p.prosrc
                    FROM pg_proc p
                    JOIN pg_namespace n ON n.oid = p.pronamespace
                    WHERE n.nspname = current_schema()
                      AND p.proname NOT IN (:row_fn, :trunc_fn)
                    ORDER BY 1
                    """
                ),
                {"row_fn": AUDIT_ROW_FN, "trunc_fn": AUDIT_TRUNC_FN},
            ).all()
        )
        columns = [
            tuple(row)
            for row in conn.execute(
                text(
                    """
                    SELECT table_name, column_name, data_type, udt_name, is_nullable
                    FROM information_schema.columns
                    WHERE table_schema = current_schema()
                      AND table_name <> :audit_table
                    ORDER BY table_name, ordinal_position
                    """
                ),
                {"audit_table": AUDIT_TABLE},
            ).all()
        ]
    return {"triggers": triggers, "functions": functions, "columns": columns}


def _discover_schema(engine: Engine) -> tuple[list[str], dict[str, tuple[str, ...]], dict[str, list[tuple[str, str, str]]]]:
    """Return (tables, pk_columns_by_table, single_col_fks_by_table)."""
    with engine.connect() as conn:
        tables = list(
            conn.scalars(
                text(
                    """
                    SELECT c.relname
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = current_schema()
                      AND c.relkind = 'r'
                      AND c.relname <> :audit_table
                    ORDER BY c.relname
                    """
                ),
                {"audit_table": AUDIT_TABLE},
            )
        )
        pk_rows = conn.execute(
            text(
                """
                SELECT c.relname, a.attname, array_position(con.conkey, a.attnum) AS ord
                FROM pg_constraint con
                JOIN pg_class c ON c.oid = con.conrelid
                JOIN pg_namespace n ON n.oid = c.relnamespace
                JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum = ANY(con.conkey)
                WHERE con.contype = 'p'
                  AND n.nspname = current_schema()
                  AND c.relname <> :audit_table
                ORDER BY c.relname, ord
                """
            ),
            {"audit_table": AUDIT_TABLE},
        ).all()
        pk_map: dict[str, list[str]] = defaultdict(list)
        for tbl, col, _ in pk_rows:
            pk_map[tbl].append(col)

        missing_pk = [tbl for tbl in tables if tbl not in pk_map]
        assert not missing_pk, f"B-PG1 requires primary keys on every table; missing: {missing_pk}"

        fk_rows = conn.execute(
            text(
                """
                SELECT src.relname AS src_table,
                       src_att.attname AS src_col,
                       tgt.relname AS tgt_table,
                       tgt_att.attname AS tgt_col,
                       array_length(con.conkey, 1) AS width,
                       con.conname
                FROM pg_constraint con
                JOIN pg_class src ON src.oid = con.conrelid
                JOIN pg_namespace n ON n.oid = src.relnamespace
                JOIN pg_class tgt ON tgt.oid = con.confrelid
                JOIN pg_attribute src_att ON src_att.attrelid = src.oid AND src_att.attnum = con.conkey[1]
                JOIN pg_attribute tgt_att ON tgt_att.attrelid = tgt.oid AND tgt_att.attnum = con.confkey[1]
                WHERE con.contype = 'f'
                  AND n.nspname = current_schema()
                  AND src.relname <> :audit_table
                ORDER BY src.relname, con.conname
                """
            ),
            {"audit_table": AUDIT_TABLE},
        ).all()
        fks_by_table: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
        # Also handle composite FKs column-by-column if present.
        composite_rows = conn.execute(
            text(
                """
                SELECT src.relname, src_att.attname, tgt.relname, tgt_att.attname
                FROM pg_constraint con
                JOIN pg_class src ON src.oid = con.conrelid
                JOIN pg_namespace n ON n.oid = src.relnamespace
                JOIN pg_class tgt ON tgt.oid = con.confrelid
                CROSS JOIN LATERAL unnest(con.conkey, con.confkey) WITH ORDINALITY AS k(src_num, tgt_num, ord)
                JOIN pg_attribute src_att ON src_att.attrelid = src.oid AND src_att.attnum = k.src_num
                JOIN pg_attribute tgt_att ON tgt_att.attrelid = tgt.oid AND tgt_att.attnum = k.tgt_num
                WHERE con.contype = 'f'
                  AND n.nspname = current_schema()
                  AND src.relname <> :audit_table
                  AND array_length(con.conkey, 1) > 1
                ORDER BY src.relname, con.conname, k.ord
                """
            ),
            {"audit_table": AUDIT_TABLE},
        ).all()
        for src_table, src_col, tgt_table, tgt_col, width, _ in fk_rows:
            if width == 1:
                fks_by_table[src_table].append((src_col, tgt_table, tgt_col))
        for src_table, src_col, tgt_table, tgt_col in composite_rows:
            fks_by_table[src_table].append((src_col, tgt_table, tgt_col))

    return tables, {k: tuple(v) for k, v in pk_map.items()}, dict(fks_by_table)


@dataclass
class PgWriteAuditor:
    """Tracks committed writes via ENABLE ALWAYS PG triggers and enforces R1-R4."""

    engine: Engine
    pk_columns: dict[str, tuple[str, ...]]
    fks_by_table: dict[str, list[tuple[str, str, str]]]
    unfrozen_catalog_tables: set[str]
    baseline_catalog: dict[str, object]
    cursor: int = 0
    new_pks: dict[str, set[tuple[object, ...]]] = field(default_factory=lambda: defaultdict(set))
    new_col_values: dict[tuple[str, str], set[object]] = field(default_factory=lambda: defaultdict(set))
    enforce_r1: bool = True
    enforce_r2: bool = True
    allowlist: frozenset[tuple[str, str, str, str]] = ALLOWLISTED_B_FK_EDGES
    _r4_violation: list[str] = field(default_factory=list)
    _r4_listener_installed: bool = False

    @classmethod
    def install(cls, engine: Engine) -> "PgWriteAuditor":
        unfrozen = verify_export_catalog_freeze(engine)
        missing_required = sorted(REQUIRED_FROZEN_CATALOG_TABLES & unfrozen)
        assert not missing_required, (
            f"P-B1b violation: required frozen catalog tables not in _archive_catalogs: {missing_required}"
        )
        tables, pk_columns, fks_by_table = _discover_schema(engine)
        baseline_catalog = catalog_fingerprint(engine)

        with engine.begin() as conn:
            conn.exec_driver_sql(f"DROP TABLE IF EXISTS {AUDIT_TABLE}")
            conn.exec_driver_sql(
                f"""
                CREATE UNLOGGED TABLE {AUDIT_TABLE} (
                    seq bigserial PRIMARY KEY,
                    xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
                    tbl text NOT NULL,
                    op text NOT NULL,
                    old_row jsonb,
                    new_row jsonb
                )
                """
            )
            conn.exec_driver_sql(
                f"""
                CREATE OR REPLACE FUNCTION {AUDIT_ROW_FN}() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    IF TG_OP = 'INSERT' THEN
                        INSERT INTO {AUDIT_TABLE}(tbl, op, old_row, new_row)
                        VALUES (TG_TABLE_NAME, TG_OP, NULL, to_jsonb(NEW));
                    ELSIF TG_OP = 'UPDATE' THEN
                        INSERT INTO {AUDIT_TABLE}(tbl, op, old_row, new_row)
                        VALUES (TG_TABLE_NAME, TG_OP, to_jsonb(OLD), to_jsonb(NEW));
                    ELSIF TG_OP = 'DELETE' THEN
                        INSERT INTO {AUDIT_TABLE}(tbl, op, old_row, new_row)
                        VALUES (TG_TABLE_NAME, TG_OP, to_jsonb(OLD), NULL);
                    END IF;
                    RETURN NULL;
                END;
                $$
                """
            )
            conn.exec_driver_sql(
                f"""
                CREATE OR REPLACE FUNCTION {AUDIT_TRUNC_FN}() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    INSERT INTO {AUDIT_TABLE}(tbl, op, old_row, new_row)
                    VALUES (TG_TABLE_NAME, 'TRUNCATE', NULL, NULL);
                    RETURN NULL;
                END;
                $$
                """
            )
            for tbl in tables:
                row_trig = f"dem_test_audit_row_{tbl}"
                trunc_trig = f"dem_test_audit_trunc_{tbl}"
                conn.exec_driver_sql(f'DROP TRIGGER IF EXISTS "{row_trig}" ON "{tbl}"')
                conn.exec_driver_sql(
                    f'CREATE TRIGGER "{row_trig}" '
                    f'AFTER INSERT OR UPDATE OR DELETE ON "{tbl}" '
                    f"FOR EACH ROW EXECUTE FUNCTION {AUDIT_ROW_FN}()"
                )
                conn.exec_driver_sql(
                    f'ALTER TABLE "{tbl}" ENABLE ALWAYS TRIGGER "{row_trig}"'
                )
                conn.exec_driver_sql(f'DROP TRIGGER IF EXISTS "{trunc_trig}" ON "{tbl}"')
                conn.exec_driver_sql(
                    f'CREATE TRIGGER "{trunc_trig}" '
                    f'AFTER TRUNCATE ON "{tbl}" '
                    f"FOR EACH STATEMENT EXECUTE FUNCTION {AUDIT_TRUNC_FN}()"
                )
                conn.exec_driver_sql(
                    f'ALTER TABLE "{tbl}" ENABLE ALWAYS TRIGGER "{trunc_trig}"'
                )

            # Verify every single table received both ENABLE ALWAYS ('A') triggers.
            installed = dict(
                conn.execute(
                    text(
                        """
                        SELECT t.tgname, t.tgenabled::text
                        FROM pg_trigger t
                        JOIN pg_class c ON c.oid = t.tgrelid
                        JOIN pg_namespace n ON n.oid = c.relnamespace
                        WHERE NOT t.tgisinternal
                          AND n.nspname = current_schema()
                          AND t.tgname LIKE 'dem_test_audit_%'
                        """
                    )
                ).all()
            )
            for tbl in tables:
                assert installed.get(f"dem_test_audit_row_{tbl}") == "A", tbl
                assert installed.get(f"dem_test_audit_trunc_{tbl}") == "A", tbl

        auditor = cls(
            engine=engine,
            pk_columns=pk_columns,
            fks_by_table=fks_by_table,
            unfrozen_catalog_tables=unfrozen,
            baseline_catalog=baseline_catalog,
        )
        auditor.run_positive_control()
        return auditor

    def run_positive_control(self) -> None:
        """V8 guard: commit a sentinel row on an independent connection and confirm audit capture."""
        sentinel = f"dem-audit-positive-control-{uuid4().hex}"
        probe_engine = create_engine(self.engine.url)
        try:
            with probe_engine.begin() as conn:
                tag_id = conn.execute(
                    text("INSERT INTO tag (name) VALUES (:name) RETURNING id"),
                    {"name": sentinel},
                ).scalar_one()
                conn.execute(text("DELETE FROM tag WHERE id = :id"), {"id": tag_id})
        finally:
            probe_engine.dispose()

        rows = self._read_new_rows()
        ops = [(r["tbl"], r["op"]) for r in rows]
        assert ("tag", "INSERT") in ops and ("tag", "DELETE") in ops, (
            f"Positive control failed: expected tag INSERT/DELETE in audit, got {ops}"
        )
        # Advance cursor past the positive control; t0 starts cleanly now.
        self.cursor = rows[-1]["seq"]

    def _read_new_rows(self) -> list[dict[str, object]]:
        with self.engine.connect() as conn:
            result = conn.execute(
                text(
                    f"SELECT seq, xid::text AS xid, tbl, op, old_row, new_row "
                    f"FROM {AUDIT_TABLE} WHERE seq > :cursor ORDER BY seq"
                ),
                {"cursor": self.cursor},
            ).mappings().all()
        return [dict(row) for row in result]

    def _pk_tuple(self, tbl: str, row: dict[str, object]) -> tuple[object, ...]:
        return tuple(row[col] for col in self.pk_columns[tbl])

    def _record_new_row(self, tbl: str, row: dict[str, object]) -> None:
        self.new_pks[tbl].add(self._pk_tuple(tbl, row))
        for col, val in row.items():
            if val is not None:
                self.new_col_values[(tbl, col)].add(val)

    def _check_fk_edges(self, tbl: str, row: dict[str, object], context_label: str) -> None:
        if not self.enforce_r2:
            return
        if tbl in ENTITIES:
            assert row.get("release_id") is None, (
                f"R2(i) violation ({context_label}): new/updated {tbl} row has release_id={row.get('release_id')!r}"
            )
        for src_col, tgt_table, tgt_col in self.fks_by_table.get(tbl, ()):
            value = row.get(src_col)
            if value is None:
                continue
            # If the target value was created after t0 (in N), it does not touch baseline B.
            if value in self.new_col_values.get((tgt_table, tgt_col), ()):
                continue
            edge = (tbl, src_col, tgt_table, tgt_col)
            assert edge in self.allowlist, (
                f"R2(ii) violation ({context_label}): {tbl}.{src_col}={value!r} -> "
                f"{tgt_table}.{tgt_col} in baseline B is not in allowlist L"
            )

    def assert_step(
        self,
        *,
        expect_no_writes: bool,
        context_label: str,
        check_unfrozen_digests=None,
    ) -> list[dict[str, object]]:
        """Check all committed audit rows since the previous step against R1-R4."""
        if self._r4_violation:
            violations = list(self._r4_violation)
            self._r4_violation.clear()
            raise AssertionError(f"R4 SQL violation ({context_label}): {violations}")

        rows = self._read_new_rows()
        if rows:
            self.cursor = rows[-1]["seq"]

        if expect_no_writes:
            assert not rows, (
                f"B-PG1a violation ({context_label}): expected 0 committed writes, "
                f"got {[(r['tbl'], r['op']) for r in rows]}"
            )
            return rows

        touched_unfrozen = False
        for entry in rows:
            tbl = str(entry["tbl"])
            op = str(entry["op"])
            old_row = entry["old_row"]
            new_row = entry["new_row"]

            if op == "TRUNCATE":
                raise AssertionError(f"R1/R4 violation ({context_label}): TRUNCATE on {tbl}")
            if op == "INSERT":
                assert isinstance(new_row, dict)
                self._check_fk_edges(tbl, new_row, context_label)
                self._record_new_row(tbl, new_row)
            elif op == "UPDATE":
                assert isinstance(old_row, dict) and isinstance(new_row, dict)
                old_pk = self._pk_tuple(tbl, old_row)
                new_pk = self._pk_tuple(tbl, new_row)
                if self.enforce_r1:
                    assert old_pk in self.new_pks[tbl], (
                        f"R1 violation ({context_label}): UPDATE touched baseline row {tbl}{old_pk}"
                    )
                    assert new_pk == old_pk, (
                        f"R1 violation ({context_label}): UPDATE mutated PK on {tbl}: {old_pk} -> {new_pk}"
                    )
                self._check_fk_edges(tbl, new_row, context_label)
                if new_pk in self.new_pks[tbl]:
                    self._record_new_row(tbl, new_row)
            elif op == "DELETE":
                assert isinstance(old_row, dict)
                old_pk = self._pk_tuple(tbl, old_row)
                if self.enforce_r1:
                    assert old_pk in self.new_pks[tbl], (
                        f"R1 violation ({context_label}): DELETE touched baseline row {tbl}{old_pk}"
                    )
                self.new_pks[tbl].discard(old_pk)
            else:
                raise AssertionError(f"Unexpected audit op {op!r} on {tbl}")

            if tbl in self.unfrozen_catalog_tables:
                touched_unfrozen = True

        if touched_unfrozen and check_unfrozen_digests is not None:
            check_unfrozen_digests()

        return rows

    def assert_catalog_unchanged(self) -> None:
        """Verify R4: no DDL, trigger disabling, or function tampering occurred."""
        assert catalog_fingerprint(self.engine) == self.baseline_catalog, (
            "R4 violation: PostgreSQL catalog/trigger/function fingerprint changed"
        )

    @contextmanager
    def watch_r4_sql(self):
        """Reject any DDL or session_replication_role statement executed via the app engine."""
        from beta2_support import _sql_start
        import re

        forbidden = re.compile(
            r"(?:CREATE|ALTER|DROP|TRUNCATE)\b|SET\s+(?:LOCAL\s+|SESSION\s+)?session_replication_role\b",
            re.IGNORECASE,
        )

        def before(connection, cursor, statement, parameters, context, executemany):
            offset = _sql_start(statement, True)
            if forbidden.match(statement, offset):
                self._r4_violation.append(statement)

        event.listen(self.engine, "before_cursor_execute", before)
        try:
            yield
        finally:
            event.remove(self.engine, "before_cursor_execute", before)
