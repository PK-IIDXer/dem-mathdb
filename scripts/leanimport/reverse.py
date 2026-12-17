"""Render one DB formula through only the inverse correspondence table."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import text

from scripts.backtest.dem_db import DemDatabase
from scripts.leanimport.mapping import load


class ReverseError(Exception):
    pass


@dataclass
class Node:
    public_id: str | None
    index: int | None
    children: list["Node"]


@dataclass(frozen=True)
class Variable:
    name: str
    kind: str


def _tree(conn, formula_id: int):
    symbols = {
        row["id"]: row
        for row in conn.execute(
            text(
                "select s.id,s.public_id,s.arity,st.is_quantifier,st.name as type_name "
                "from symbol s join symbol_type st on st.id=s.symbol_type_id"
            )
        ).mappings()
    }
    tokens = list(
        conn.execute(
            text(
                "select symbol_id,de_bruijn_index from formula_token "
                "where formula_id=:formula_id order by position"
            ),
            {"formula_id": formula_id},
        )
    )

    def take(position: int):
        if position >= len(tokens):
            raise ReverseError("formula token stream ended early")
        token = tokens[position]
        if token[0] is None:
            return Node(None, int(token[1]), []), position + 1
        symbol = symbols[token[0]]
        children = []
        end = position + 1
        for _ in range(int(symbol["arity"])):
            child, end = take(end)
            children.append(child)
        return Node(symbol["public_id"], None, children), end

    root, end = take(0)
    if end != len(tokens):
        raise ReverseError("trailing formula tokens")
    return root, symbols


def render(database: Path | str, mapping_path: Path, formula_id: int) -> str:
    with DemDatabase(database) as db:
        return render_connection(db.connection, mapping_path, formula_id)


def render_connection(connection, mapping_path: Path, formula_id: int) -> str:
    root, symbols = _tree(connection, formula_id)
    mapping = load(mapping_path)
    inverse = {value: key for key, value in mapping.translation_roles.items()}
    structure_predicates = {
        item.predicate_public_id: item
        for item in (mapping.structures.classes if mapping.structures else ())
    }
    structure_fields = {
        public_id: (item, field)
        for item in (mapping.structures.classes if mapping.structures else ())
        for field, public_id in item.fields.items()
    }
    rows_by_lean = {item.lean_name: item for item in mapping.rows}
    eval_public_id = rows_by_lean.get("demEval").public_id if "demEval" in rows_by_lean else None
    pair_public_id = rows_by_lean.get("demOrderedPair").public_id if "demOrderedPair" in rows_by_lean else None
    schema = {
        row["public_id"]: (row["arity"], row["type_name"])
        for row in symbols.values()
    }
    propositions: list[tuple[str, int]] = []

    def role(node: Node) -> str | None:
        return inverse.get(node.public_id) if node.public_id is not None else None

    def variable(node: Node, context: list[Variable]) -> Variable:
        if node.public_id is not None or node.index is None:
            raise ReverseError("canonical guard does not bind its own variable")
        try:
            return context[-1 - node.index]
        except IndexError as error:
            raise ReverseError("formula contains an unbound index") from error

    def term(node: Node, context: list[Variable]) -> tuple[str, str]:
        if node.public_id is None:
            item = variable(node, context)
            if item.kind == "carrier":
                return "Set.univ", "set"
            return item.name, item.kind
        field_info = structure_fields.get(str(node.public_id))
        if field_info is not None:
            _, field = field_info
            if field in ("zero", "one") and len(node.children) == 1:
                instance = variable(node.children[0], context)
                if not instance.kind.startswith("instance:"):
                    raise ReverseError("structure field does not use its instance binder")
                return ("0" if field == "zero" else "1"), "elem"
            raise ReverseError("structure operation graph is not in canonical eval form")
        if node.public_id == eval_public_id and len(node.children) == 2:
            graph, argument = node.children
            field_info = structure_fields.get(str(graph.public_id))
            if field_info is not None and len(graph.children) == 1:
                item, field = field_info
                instance = variable(graph.children[0], context)
                if instance.kind != f"instance:{item.lean_class}":
                    raise ReverseError("structure operation uses the wrong instance binder")
                if field in ("neg", "inv"):
                    value, _ = term(argument, context)
                    return (f"(-{value})" if field == "neg" else f"({value}⁻¹)"), "elem"
                if field in ("add", "mul"):
                    if argument.public_id != pair_public_id or len(argument.children) != 2:
                        raise ReverseError("binary structure operation lacks its ordered pair")
                    left, _ = term(argument.children[0], context)
                    right, _ = term(argument.children[1], context)
                    operator = "+" if field == "add" else "*"
                    return f"({left} {operator} {right})", "elem"
            raise ReverseError("eval is not a canonical structure operation")
        item_role = role(node)
        if item_role is None:
            arity, type_name = schema.get(node.public_id, (None, None))
            if "命題型自由変数" in str(type_name):
                key = (str(node.public_id), int(arity))
                if key not in propositions:
                    propositions.append(key)
                name = f"p{propositions.index(key)}"
                children = [term(child, context)[0] for child in node.children]
                return (name if not children else f"({name} {' '.join(children)})", "prop")
            raise ReverseError(f"inverse mapping has no row for {node.public_id}")
        children = [term(child, context) for child in node.children]
        text = [child[0] for child in children]
        if item_role == "empty":
            return "0", "nat"
        if item_role == "omega":
            return "Nat", "carrier"
        if item_role == "succ":
            if children[0][1] == "nat":
                return f"Nat.succ {text[0]}", "nat"
            return f"insert {text[0]} {text[0]}", children[0][1]
        if item_role == "singleton":
            return f"({{{text[0]}}} : Set α)", "set"
        if item_role == "pair":
            return f"({{{text[0]}, {text[1]}}} : Set α)", "set"
        if item_role in ("union", "inter", "diff"):
            if (
                item_role == "union"
                and role(node.children[0]) == "singleton"
                and role(node.children[1]) == "singleton"
            ):
                left, _ = term(node.children[0].children[0], context)
                right, _ = term(node.children[1].children[0], context)
                return f"({{{left}, {right}}} : Set α)", "set"
            operator = {"union": "∪", "inter": "∩", "diff": "\\"}[item_role]
            return f"({text[0]} {operator} {text[1]})", "set"
        if item_role == "powerset":
            raise ReverseError("powerset is not a Lean Set term in the accepted subset")
        return proposition(node, context), "prop"

    def guard(node: Node, context: list[Variable]) -> tuple[str, str] | None:
        item_role = role(node)
        if item_role not in ("member", "subset") or len(node.children) != 2:
            return None
        bound = node.children[0]
        if bound.public_id is not None or bound.index != 0:
            return None
        carrier_text, carrier_kind = term(node.children[1], context)
        if item_role == "subset":
            if carrier_kind != "set":
                raise ReverseError("set guard has a non-carrier right side")
            return "Set α", "set"
        if carrier_text == "Nat":
            return "Nat", "nat"
        return "α", "elem"

    def structure_guard(node: Node, context: list[Variable]):
        item = structure_predicates.get(str(node.public_id))
        if item is None or len(node.children) != 2:
            return None
        carrier, instance = node.children
        if instance.public_id is not None or instance.index != 0:
            return None
        carrier_variable = variable(carrier, context)
        if carrier_variable.kind != "carrier":
            raise ReverseError("structure guard has a non-carrier argument")
        return item, carrier_variable.name

    def continuation(node: Node, context: list[Variable]) -> Variable | None:
        """Recognize the one canonical separation characterization."""
        if role(node) != "forall":
            return None
        characteristic = node.children[0]
        if role(characteristic) != "iff":
            return None
        left, right = characteristic.children
        if role(left) != "member" or role(right) != "and":
            return None
        if (
            left.children[0].public_id is not None
            or left.children[0].index != 0
            or left.children[1].public_id is not None
            or left.children[1].index != 1
        ):
            return None
        carrier_guard, predicate = right.children
        if role(carrier_guard) != "member":
            return None
        if (
            carrier_guard.children[0].public_id is not None
            or carrier_guard.children[0].index != 0
            or carrier_guard.children[1].public_id is not None
            or carrier_guard.children[1].index != 2
        ):
            return None
        z_name = f"z{len(context)}"
        predicate_context = [
            *context,
            Variable("_separated", "set"),
            Variable(z_name, "elem"),
        ]
        predicate_text = proposition(predicate, predicate_context)
        return Variable(f"{{{z_name} : α | {predicate_text}}}", "set")

    def proposition(node: Node, context: list[Variable]) -> str:
        if node.public_id is None:
            return term(node, context)[0]
        item_role = role(node)
        if item_role == "is_set":
            raise ReverseError("sethood guard occurs outside a canonical binder")
        if item_role == "false":
            return "False"
        if item_role == "not":
            return f"(¬ {proposition(node.children[0], context)})"
        if item_role in ("and", "or", "implies", "iff"):
            operator = {"and": "∧", "or": "∨", "implies": "→", "iff": "↔"}[item_role]
            return (
                f"({proposition(node.children[0], context)} {operator} "
                f"{proposition(node.children[1], context)})"
            )
        if item_role == "equal":
            left, _ = term(node.children[0], context)
            right, _ = term(node.children[1], context)
            return f"({left} = {right})"
        if item_role in ("member", "subset"):
            left, left_kind = term(node.children[0], context)
            right, right_kind = term(node.children[1], context)
            if item_role == "member" and left_kind == right_kind == "nat":
                return f"({left} < {right})"
            operator = "∈" if item_role == "member" else "⊆"
            return f"({left} {operator} {right})"
        if item_role in ("nonempty", "subsingleton", "nontrivial"):
            value, _ = term(node.children[0], context)
            suffix = {
                "nonempty": "Nonempty",
                "subsingleton": "Subsingleton",
                "nontrivial": "Nontrivial",
            }[item_role]
            return f"({value}).{suffix}"
        if item_role == "forall":
            body = node.children[0]
            if (role(body) != "implies" or role(body.children[0]) != "is_set"
                    or len(body.children[0].children) != 1
                    or body.children[0].children[0].public_id is not None
                    or body.children[0].children[0].index != 0):
                raise ReverseError("canonical universal sethood guard is missing or binds another variable")
            body = body.children[1]
            pending_context = [*context, Variable("_", "pending")]
            if role(body) == "implies":
                separated = continuation(body.children[0], context)
                if separated is not None:
                    return proposition(body.children[1], [*context, separated])
            # A carrier has its sethood guard and no element/subset guard.
            guarded = role(body) == "implies" and guard(
                body.children[0], pending_context
            )
            if not context and not guarded:
                return f"∀ {{α : Type}}, {proposition(body, [Variable('α', 'carrier')])}"
            if role(body) != "implies":
                raise ReverseError("canonical universal guard is missing")
            structure_info = structure_guard(body.children[0], pending_context)
            if structure_info is not None:
                item, carrier_text = structure_info
                name = f"v{len(context)}"
                return (
                    f"∀ [{name} : {item.lean_class} {carrier_text}], "
                    f"{proposition(body.children[1], [*context, Variable(name, f'instance:{item.lean_class}')])}"
                )
            guard_info = guard(body.children[0], pending_context)
            if guard_info is None:
                raise ReverseError("canonical universal guard has the wrong form")
            type_name, kind = guard_info
            name = f"v{len(context)}"
            return (
                f"∀ {{{name} : {type_name}}}, "
                f"{proposition(body.children[1], [*context, Variable(name, kind)])}"
            )
        if item_role == "exists":
            body = node.children[0]
            if (role(body) != "and" or role(body.children[0]) != "is_set"
                    or len(body.children[0].children) != 1
                    or body.children[0].children[0].public_id is not None
                    or body.children[0].children[0].index != 0):
                raise ReverseError("canonical existential sethood guard must be conjunction on its own variable")
            body = body.children[1]
            if role(body) != "and":
                raise ReverseError("canonical existential guard must be conjunction")
            guard_info = guard(
                body.children[0], [*context, Variable("_", "pending")]
            )
            if guard_info is None:
                raise ReverseError("canonical existential guard has the wrong form")
            type_name, kind = guard_info
            name = f"v{len(context)}"
            return (
                f"∃ {name} : {type_name}, "
                f"{proposition(body.children[1], [*context, Variable(name, kind)])}"
            )
        return term(node, context)[0]

    body = proposition(root, [])
    if propositions:
        binders = " ".join(f"{{p{index} : Prop}}" for index, _ in enumerate(propositions))
        body = f"∀ {binders}, {body}"
    return body
