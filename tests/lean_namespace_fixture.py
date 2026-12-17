"""Allowlist for the isolated Lean branches and their axiom memberships."""

from sqlalchemy import select

from dem.db.models import Axiom, AxiomSystem, Definition, Namespace, Symbol, Theorem
from dem.db.models.inference import AxiomSystemMember
from dem.identity import DEFAULT_NAMESPACE_NAME


LOGIC_NAMESPACES = {DEFAULT_NAMESPACE_NAME, "global"}


def _allowed(namespace: str) -> bool:
    return namespace in LOGIC_NAMESPACES | {"dem.zf"} or namespace.startswith("dem.lean.")


def assert_lean_namespaces(session) -> None:
    """Check every entity, then independently inspect every Lean system member."""
    for model in (Symbol, Definition, Axiom, Theorem, AxiomSystem):
        rows = session.execute(
            select(model.id, Namespace.name)
            .outerjoin(Namespace, Namespace.id == model.namespace_id)
        )
        invalid = [(row_id, namespace) for row_id, namespace in rows
                   if namespace is None or not _allowed(namespace)]
        assert not invalid, (model.__tablename__, invalid)

    assert_lean_system_members(session)


def assert_lean_system_members(session) -> None:
    """Check all systems, including Lean systems in the default namespace."""
    for system in session.scalars(select(AxiomSystem)):
        members = session.execute(
            select(AxiomSystemMember.axiom_id, Namespace.name)
            .outerjoin(Axiom, Axiom.id == AxiomSystemMember.axiom_id)
            .outerjoin(Namespace, Namespace.id == Axiom.namespace_id)
            .where(AxiomSystemMember.axiom_system_id == system.id)
        )
        invalid = [(axiom_id, namespace) for axiom_id, namespace in members
                   if namespace is None or not _allowed(namespace)]
        assert not invalid, (system.id, invalid)
