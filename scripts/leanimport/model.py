"""DEM formulas and definitions of the Lean foundation, read into the model.

Design: `docs/design/todo/lean-import-design.md` §3.8.

The model is Mathlib's ``ZFSet``.  A DEM formula becomes a Lean proposition
about it: the four interpretations a human may write come from the
correspondence table, every defined symbol becomes the Lean definition this
module generates from the database's defining axiom, and nothing else is
translated.  Neither this module nor the table decides whether a statement is
true -- Lean does.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from sqlalchemy import text

from scripts.backtest.dem_db import (
    BacktestError,
    DemDatabase,
    FREE_PROP_VAR,
    FREE_TERM_VAR,
    PROP_BINDER,
    Symbol,
)
from scripts.backtest.formula import Node, parse
from scripts.leanimport.mapping import Mapping, MappingError, fill


#: The Lean identifier of the model's universe, bound in the generated prelude.
UNIVERSE = "M"


@dataclass(frozen=True)
class Definition:
    """A definition of the Lean foundation, decomposed from its axiom."""

    id: int
    name: str
    public_id: str
    kind: str
    symbol: Symbol
    params: tuple[Symbol, ...]
    #: The definition's body.  Its de Bruijn context is the parameters,
    #: outermost first, followed by the value variable of a ``function_desc``.
    body: Node


@dataclass(frozen=True)
class AxiomRow:
    id: int
    name: str
    formula_id: int


class LeanFoundation:
    """What the checks need from one database, read-only and by raw SQL."""

    def __init__(self, database: Path | str, mapping: Mapping) -> None:
        self.db = DemDatabase(database)
        self.mapping = mapping
        self.symbols = self.db.symbols()
        self._public_ids = {
            row["id"]: row["public_id"]
            for row in self.db.connection.execute(text("select id, public_id from symbol")).mappings()
        }

    # -- reading -------------------------------------------------------------

    def public_id_of(self, symbol_id: int) -> str:
        public_id = self._public_ids.get(symbol_id)
        if public_id is None:
            raise BacktestError(f"unknown symbol id {symbol_id}")
        return public_id

    def non_definitional_axioms(self) -> list[AxiomRow]:
        """The axioms of the foundation's system that are not definitional."""
        rows = self.db.connection.execute(
            text(
                """
                select a.id, a.name, a.formula_id
                  from axiom a
                  join axiom_system_member m on m.axiom_id = a.id
                  join axiom_system s on s.id = m.axiom_system_id
                 where s.name = :system_name and a.origin_kind = 'primitive'
                 order by a.id
                """
            ),
            {"system_name": self.mapping.axiom_system},
        ).mappings().all()
        if not rows:
            raise MappingError(
                f"axiom system {self.mapping.axiom_system!r} has no primitive axiom"
            )
        return [AxiomRow(r["id"], r["name"], r["formula_id"]) for r in rows]

    def definitions(self) -> list[Definition]:
        """Every definition, in creation order (so a body's symbols precede it)."""
        rows = self.db.connection.execute(
            text(
                """
                select d.id, d.name, d.public_id, d.kind, d.new_symbol_id,
                       a.formula_id as axiom_formula_id
                  from definition d
                  join axiom a on a.definition_id = d.id
                 order by d.id
                """
            )
        ).mappings().all()
        result = []
        for row in rows:
            params = [
                self.symbols[record["param_symbol_id"]]
                for record in self.db.connection.execute(
                    text(
                        """
                        select param_symbol_id from definition_formal_param
                         where definition_id = :definition_id order by ord
                        """
                    ),
                    {"definition_id": row["id"]},
                ).mappings().all()
            ]
            symbol = self.symbols[row["new_symbol_id"]]
            tree = parse(self.db.formula_tokens(row["axiom_formula_id"]), self.symbols)
            result.append(
                Definition(
                    id=row["id"],
                    name=row["name"],
                    public_id=row["public_id"],
                    kind=row["kind"],
                    symbol=symbol,
                    params=tuple(params),
                    body=self._decompose(row["kind"], symbol, params, tree),
                )
            )
        return result

    def _decompose(
        self, kind: str, symbol: Symbol, params: Sequence[Symbol], tree: Node
    ) -> Node:
        """Strip the defining axiom's binders and its left-hand side.

        The shapes are fixed by ``DefinitionService.compute_defining_formula_tokens``:
        a predicate is ``∀params. (N(params) ↔ body)``, an explicit function
        ``∀params. (N(params) = body)`` and a descriptive one
        ``∀params ∀v. (N(params) = v ↔ body)``.
        """
        if kind == "quant_prop":
            # Only the logical unique-existence definition is supported. Match
            # its entire axiom, including both de Bruijn indices; a similar
            # looking binder must not acquire ExistsUnique semantics by name.
            if (symbol.name != "∃!" or symbol.type_name != PROP_BINDER
                    or symbol.arity != 1 or len(params) != 1
                    or params[0].type_name != FREE_PROP_VAR or params[0].arity != 1):
                raise MappingError("unsupported quant_prop definition")
            ids = {self.public_id_of(sid): sid for sid in self.symbols}

            def app(role: str, *children: Node) -> Node:
                return Node(ids[self.mapping.translation_roles[role]], None, tuple(children))

            x, y = Node(None, 0, ()), Node(None, 1, ())
            predicate = lambda arg: Node(params[0].id, None, (arg,))
            body = app("exists", app("and", predicate(x), app("forall",
                app("implies", predicate(x), app("equal", x, y)))))
            expected = app("iff", Node(symbol.id, None, (predicate(x),)), body)
            if tree != expected:
                raise MappingError("unsupported quant_prop defining axiom")
            return body
        binders = len(params) + (1 if kind == "function_desc" else 0)
        node = tree
        for _ in range(binders):
            if node.symbol_id is None or not self.symbols[node.symbol_id].is_quantifier:
                raise MappingError(f"definition {symbol.name!r} has too few binders")
            node = node.children[0]
        if kind not in {"predicate", "function", "function_desc"}:
            raise MappingError(f"unsupported definition kind {kind!r}")
        if node.symbol_id is None or len(node.children) != 2:
            raise MappingError(f"definition {symbol.name!r} has an unexpected shape")
        return node.children[1]

    def close(self) -> None:
        self.db.close()


class Renderer:
    """A DEM syntax tree, in the model.

    ``context`` names the de Bruijn binders already in scope, outermost first;
    deeper binders are named ``z<depth>`` as the back-test does.
    """

    def __init__(self, foundation: LeanFoundation) -> None:
        self.foundation = foundation
        self.symbols = foundation.symbols
        self.mapping = foundation.mapping
        self._lean_names = {row.public_id: row.lean_name for row in self.mapping.rows}

    def render(self, node: Node, context: Sequence[str] = ()) -> str:
        return self._render(node, list(context))

    def _render(self, node: Node, context: list[str]) -> str:
        if node.symbol_id is None:
            index = node.de_bruijn_index or 0
            position = len(context) - 1 - index
            if position < 0:
                raise MappingError(f"unbound de Bruijn index {index}")
            return context[position]

        symbol = self.symbols[node.symbol_id]
        public_id = self.foundation.public_id_of(symbol.id)
        primitive = self.mapping.primitive(public_id)

        if symbol.is_quantifier:
            name = f"z{len(context)}"
            if primitive is None:
                supported = {d.symbol.id for d in self.foundation.definitions()
                             if d.kind == "quant_prop"}
                lean_name = self._lean_names.get(public_id)
                if symbol.id not in supported or lean_name is None:
                    raise MappingError(f"no binder interpretation for {symbol.name!r}")
                body = self._render(node.children[0], [*context, name])
                return f"({lean_name} (fun ({name} : {UNIVERSE}) => {body}))"
            if not primitive.is_binder:
                raise MappingError(f"no binder interpretation for {symbol.name!r}")
            body = self._render(node.children[0], [*context, name])
            return primitive.lean.format(v=name, body=body, universe=UNIVERSE)

        arguments = [self._render(child, context) for child in node.children]
        if primitive is not None:
            return fill(primitive.lean, arguments)
        if symbol.is_free_variable:
            return _applied(_variable_name(symbol), arguments)
        lean_name = self._lean_names.get(public_id)
        if lean_name is None:
            raise MappingError(
                f"symbol {symbol.name!r} has neither an interpretation nor a table row"
            )
        return _applied(lean_name, arguments)

    # -- binders for a formula's free variables ------------------------------

    def free_variable_binders(self, node: Node) -> tuple[str, list[Symbol]]:
        found: dict[int, Symbol] = {}
        _collect(node, self.symbols, found)
        ordered = [found[key] for key in sorted(found)]
        parts = [f"({_variable_name(item)} : {_variable_type(item)})" for item in ordered]
        return " ".join(parts), ordered


def _collect(node: Node, symbols: dict[int, Symbol], found: dict[int, Symbol]) -> None:
    if node.symbol_id is not None and symbols[node.symbol_id].is_free_variable:
        found[node.symbol_id] = symbols[node.symbol_id]
    for child in node.children:
        _collect(child, symbols, found)


def _variable_name(symbol: Symbol) -> str:
    return f"v{symbol.id}"


def _variable_type(symbol: Symbol) -> str:
    if symbol.type_name == FREE_TERM_VAR:
        return UNIVERSE
    if symbol.type_name == FREE_PROP_VAR:
        return " → ".join([UNIVERSE] * symbol.arity + ["Prop"])
    raise MappingError(f"symbol {symbol.name!r} is not a free variable")


def _applied(head: str, arguments: Sequence[str]) -> str:
    if not arguments:
        return head
    return f"({head} {' '.join(arguments)})"
