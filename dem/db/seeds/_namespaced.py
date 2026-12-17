"""Generic namespaced authoring services with explicit birth keys."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models.language import FormulaToken, Namespace, Symbol
from dem.db.seed_labels import definition_axiom_name
from dem.db.seeds._variable_pool import SeedSymbolService
from dem.services.axiom import AxiomService
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.symbol import SymbolService
from dem.services.tag import TagService
from dem.services.theorem import TheoremService
from dem.types import DefinitionInput


LOGIC_NAMESPACE = "dem.foundation.logic"


@dataclass(frozen=True)
class FoundationIdentity:
    """Where a seeder's rows live, and the namespace their public IDs were born in."""

    namespace: str
    birth_namespace: str

    def key(self, name: str) -> str:
        return f"{self.birth_namespace}::{name}"




class FoundationSymbolService(SymbolService):
    """``SymbolService`` whose new symbols belong to one foundation."""

    def __init__(self, session: Session, identity: FoundationIdentity) -> None:
        super().__init__(session)
        self.identity = identity

    def register(self, name: str, *args, **kwargs):
        kwargs.setdefault("namespace", self.identity.namespace)
        kwargs.setdefault("public_id_key", self.identity.key(name))
        return super().register(name, *args, **kwargs)


class FoundationSeedSymbolService(SeedSymbolService):
    """``SeedSymbolService`` (variable-pool lookup) whose new symbols belong to one foundation."""

    def __init__(self, session: Session, identity: FoundationIdentity) -> None:
        super().__init__(session)
        self.identity = identity

    def register(self, name: str, *args, **kwargs):
        kwargs.setdefault("namespace", self.identity.namespace)
        kwargs.setdefault("public_id_key", self.identity.key(name))
        return super().register(name, *args, **kwargs)


class FoundationAxiomService(AxiomService):
    """``AxiomService`` whose new primitive axioms belong to one foundation."""

    def __init__(self, session: Session, identity: FoundationIdentity) -> None:
        super().__init__(session)
        self.identity = identity

    def register(self, name: str, *args, **kwargs):
        kwargs.setdefault("namespace", self.identity.namespace)
        kwargs.setdefault("public_id_key", self.identity.key(name))
        return super().register(name, *args, **kwargs)


class FoundationTagService(TagService):
    pass


class FoundationDefinitionService(DefinitionService):
    """``DefinitionService`` whose symbol, definition and defining axiom belong to one foundation."""

    def __init__(
        self,
        session: Session,
        identity: FoundationIdentity,
        **kwargs,
    ) -> None:
        super().__init__(session, **kwargs)
        self.identity = identity

    def register(self, definition_input: DefinitionInput, **kwargs):
        name = definition_input.name
        kwargs.setdefault("namespace", self.identity.namespace)
        kwargs.setdefault(
            "public_id_keys",
            DefinitionPublicIdKeys(
                symbol=self.identity.key(name),
                definition=self.identity.key(name),
                axiom=self.identity.key(definition_axiom_name(name)),
            ),
        )
        return super().register(definition_input, **kwargs)


class FoundationTheoremService(TheoremService):
    """Theorem authoring with explicit namespace and stable birth identity."""

    def __init__(
        self,
        session: Session,
        identity: FoundationIdentity,
        **kwargs,
    ) -> None:
        super().__init__(session, **kwargs)
        self.identity = identity

    def register(
        self,
        name: str,
        conclusion_formula_id: int,
        premise_formula_ids: list[int] | None = None,
        *args,
        **kwargs,
    ):
        if "namespace" not in kwargs and "namespace_id" not in kwargs:
            formula_ids = [conclusion_formula_id, *(premise_formula_ids or [])]
            if not uses_only_logic_symbols(self._session, formula_ids):
                kwargs["namespace"] = self.identity.namespace
                kwargs.setdefault("public_id_key", self.identity.key(name))
        return super().register(name, conclusion_formula_id, premise_formula_ids, *args, **kwargs)


def uses_only_logic_symbols(session: Session, formula_ids: Sequence[int]) -> bool:
    """Whether every symbol in these formulas belongs to the logical layer."""
    namespaces = set(
        session.scalars(
            select(Namespace.name)
            .select_from(FormulaToken)
            .join(Symbol, Symbol.id == FormulaToken.symbol_id)
            .join(Namespace, Namespace.id == Symbol.namespace_id)
            .where(FormulaToken.formula_id.in_(set(formula_ids)))
            .distinct()
        )
    )
    return namespaces <= {LOGIC_NAMESPACE}


def ensure_foundation_variable(session: Session, name: str, *, identity: FoundationIdentity) -> Symbol:
    """Reuse a term variable or create it under an explicit birth identity."""
    from dem.errors import ValidationError
    from dem.types import SymbolTypeName

    existing = session.scalar(select(Symbol).where(Symbol.name == name))
    if existing is not None:
        if existing.symbol_type.name != SymbolTypeName.FREE_TERM_VAR.value:
            raise ValidationError(f"variable-pool name {name!r} has a different type")
        return existing
    symbols = FoundationSymbolService(session, identity)
    kind = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value)
    return symbols.register(name, kind.id, 0, is_primitive=False,
                            latex_template=name, remarks="共有項変数プール")
