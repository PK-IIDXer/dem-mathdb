"""Database guards for the shared-variable marker and its canonical row."""
from dataclasses import dataclass

from dem.identity import DEFAULT_NAMESPACE_NAME
from dem.types import SymbolTypeName


@dataclass(frozen=True)
class SharedVariableGuard:
    table: str
    event: str
    condition: str
    lock_field: str | None = None

    @property
    def name(self):
        return f"share_guard_{self.table}_{self.event.lower()}"


def _marked(reference):
    return f"EXISTS (SELECT 1 FROM shared_variable sv WHERE sv.symbol_id = {reference})"


def _valid_symbol():
    term = SymbolTypeName.FREE_TERM_VAR.value
    prop = SymbolTypeName.FREE_PROP_VAR.value
    return f"""EXISTS (
        SELECT 1 FROM symbol s JOIN symbol_type st ON st.id = s.symbol_type_id
        JOIN namespace n ON n.id = s.namespace_id
        WHERE s.id = NEW.symbol_id AND s.release_id IS NULL
          AND (st.name = '{prop}' OR (st.name = '{term}' AND s.arity = 0))
          AND n.name = '{DEFAULT_NAMESPACE_NAME}'
          AND s.latex_template IS NULL AND s.remarks IS NULL AND s.precedence IS NULL
          AND s.is_primitive = FALSE AND s.notation_kind = 'prefix'
          AND NOT EXISTS (SELECT 1 FROM symbol_alias a WHERE a.symbol_id = s.id)
          AND NOT EXISTS (SELECT 1 FROM symbol_role r WHERE r.symbol_id = s.id)
          AND NOT EXISTS (SELECT 1 FROM definition d WHERE d.new_symbol_id = s.id)
    )"""


def _symbol_changed():
    columns = (
        "id", "public_id", "name", "symbol_type_id", "arity", "release_id",
        "namespace_id", "is_primitive", "notation_kind", "precedence",
        "latex_template", "remarks", "created_at",
    )
    return " OR ".join(f"NEW.{column} IS DISTINCT FROM OLD.{column}" for column in columns)


SHARED_VARIABLE_GUARDS = (
    SharedVariableGuard("shared_variable", "INSERT", "NOT " + _valid_symbol(), "symbol_id"),
    SharedVariableGuard("shared_variable", "UPDATE", "TRUE"),
    SharedVariableGuard("shared_variable", "DELETE", "TRUE"),
    # SQLite's implicit DELETE for INSERT OR REPLACE does not necessarily
    # run DELETE triggers. Guard every unique identity it could replace.
    SharedVariableGuard("symbol", "INSERT", """EXISTS (
        SELECT 1 FROM shared_variable sv JOIN symbol s ON s.id = sv.symbol_id
        WHERE s.id = NEW.id OR s.public_id = NEW.public_id
          OR (s.namespace_id = NEW.namespace_id AND s.name = NEW.name)
    )"""),
    SharedVariableGuard("symbol", "UPDATE", f"{_marked('OLD.id')} AND ({_symbol_changed()})"),
    SharedVariableGuard("symbol", "DELETE", _marked("OLD.id")),
    *(SharedVariableGuard(table, event, _marked("NEW." + field), field)
      for table, field in (("symbol_alias", "symbol_id"), ("symbol_role", "symbol_id"),
                           ("definition", "new_symbol_id"))
      for event in ("INSERT", "UPDATE")),
)


def create_shared_variable_triggers(connection):
    dialect = connection.dialect.name
    for guard in SHARED_VARIABLE_GUARDS:
        message = f"shared variable constraint: {guard.name}"
        if dialect == "sqlite":
            condition = guard.condition.replace("IS DISTINCT FROM", "IS NOT")
            connection.exec_driver_sql(f"""CREATE TRIGGER IF NOT EXISTS {guard.name}
                BEFORE {guard.event} ON {guard.table} FOR EACH ROW WHEN {condition}
                BEGIN SELECT RAISE(ABORT, '{message}'); END""")
        elif dialect == "postgresql":
            returned = "OLD" if guard.event == "DELETE" else "NEW"
            # Serialise the marker and detail writers on the same symbol row.
            lock = (f"PERFORM 1 FROM symbol WHERE id = NEW.{guard.lock_field} FOR NO KEY UPDATE;"
                    if guard.lock_field else "")
            connection.exec_driver_sql(f"""CREATE OR REPLACE FUNCTION {guard.name}() RETURNS trigger
                LANGUAGE plpgsql AS $$ BEGIN
                {lock}
                IF {guard.condition} THEN RAISE EXCEPTION '{message}' USING ERRCODE = '23514'; END IF;
                RETURN {returned}; END $$""")
            connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS {guard.name} ON {guard.table}")
            connection.exec_driver_sql(f"CREATE TRIGGER {guard.name} BEFORE {guard.event} ON {guard.table} "
                                       f"FOR EACH ROW EXECUTE FUNCTION {guard.name}()")
        else:
            raise RuntimeError(f"unsupported shared-variable dialect: {dialect}")


def drop_shared_variable_triggers(connection):
    for guard in reversed(SHARED_VARIABLE_GUARDS):
        if connection.dialect.name == "sqlite":
            connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS {guard.name}")
        else:
            connection.exec_driver_sql(f"DROP TRIGGER IF EXISTS {guard.name} ON {guard.table}")
            connection.exec_driver_sql(f"DROP FUNCTION IF EXISTS {guard.name}()")
