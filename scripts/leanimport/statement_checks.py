"""Generate per-statement K-model and isolated K-roundtrip Lean sources."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from dem.services.formula import FormulaService
from scripts.leanimport.importer import _tokens
from scripts.leanimport.generate import generate_k_type
from scripts.leanimport.mapping import Mapping, fill
from scripts.leanimport.axioms import with_axiom_audit
from scripts.leanimport.reverse import render_connection as reverse_render_connection


def _schemas(node: dict[str, Any]) -> set[tuple[int, int]]:
    found: set[tuple[int, int]] = set()
    if node["kind"] == "schema":
        found.add((int(node["arity"]), int(node["ordinal"])))
    for child in node.get("children", []):
        found |= _schemas(child)
    if "body" in node:
        found |= _schemas(node["body"])
    return found


def _public_ids(node: dict[str, Any]) -> set[str]:
    found = {str(node["public_id"])} if "public_id" in node else set()
    for child in node.get("children", []):
        found |= _public_ids(child)
    if "body" in node:
        found |= _public_ids(node["body"])
    return found


def _replace_once(source: str, old: str, new: str, mutation: str) -> str:
    if source.count(old) != 1:
        raise ValueError(
            f"{mutation}: expected one generated occurrence of {old!r}, "
            f"found {source.count(old)}"
        )
    return source.replace(old, new, 1)


def _replace_theorem_proof(source: str, theorem: str, proof: str) -> str:
    pattern = re.compile(
        rf"(theorem {re.escape(theorem)}\b.*? :=)\n.*?(?=\ntheorem |\nend )",
        re.DOTALL,
    )
    match = pattern.search(source)
    if match is None:
        raise ValueError(f"generated theorem not found: {theorem}")
    return source[: match.start()] + match.group(1) + f"\n  {proof}\n" + source[match.end() :]


def _drop_first_generated_guard(source: str) -> str:
    lines = source.splitlines()
    marker = "((v1 ∈ v0) → "
    index = next(
        (
            i
            for i, line in enumerate(lines)
            if line.startswith("theorem k_model_") and marker in line
        ),
        None,
    )
    if index is None:
        raise ValueError("guard_drop: generated theorem with element guard not found")
    if lines[index].count(marker) != 1:
        raise ValueError("guard_drop: canonical element guard not found once")
    lines[index] = lines[index].replace(marker, "", 1)
    statement_end = lines[index].rfind(" :=")
    if statement_end < 1 or lines[index][statement_end - 1] != ")":
        raise ValueError("guard_drop: generated statement terminator changed")
    lines[index] = lines[index][: statement_end - 1] + lines[index][statement_end:]
    return "\n".join(lines) + "\n"


def _model(
    node: dict[str, Any],
    roles: dict[str, str],
    context: list[str],
    table: dict[str, str] | None = None,
    primitives: dict[str, str] | None = None,
) -> str:
    inverse = {public_id: role for role, public_id in roles.items()}
    kind = node["kind"]
    if kind == "bound":
        return context[-1 - int(node["index"])]
    if kind == "schema":
        name = f"p{int(node['ordinal'])}"
        children = [_model(child, roles, context, table, primitives) for child in node["children"]]
        return name if not children else f"({name} {' '.join(children)})"
    if kind in ("forall", "exists"):
        name = f"v{len(context)}"
        quantifier = "∀" if kind == "forall" else "∃"
        body = _model(node["body"], roles, [*context, name], table, primitives)
        return f"({quantifier} {name} : M, {body})"
    children = [_model(child, roles, context, table, primitives) for child in node["children"]]
    if table is not None and node["public_id"] in table:
        name = f"DemLeanFoundation.{table[node['public_id']]}"
        return name if not children else f"({name} {' '.join(children)})"
    if primitives is not None and node["public_id"] in primitives:
        return fill(primitives[node["public_id"]], children)
    role = inverse.get(node["public_id"])
    if role is None:
        raise ValueError(f"no model renderer for public ID {node['public_id']}")
    if role == "false":
        return "False"
    if role == "not":
        return f"(¬ {children[0]})"
    if role in ("and", "or", "implies", "iff", "equal"):
        operator = {
            "and": "∧",
            "or": "∨",
            "implies": "→",
            "iff": "↔",
            "equal": "=",
        }[role]
        return f"({children[0]} {operator} {children[1]})"
    if role == "member":
        return f"({children[0]} ∈ {children[1]})"
    if role == "subset":
        return f"((↑({children[0]}) : Set M) ⊆ (↑({children[1]}) : Set M))"
    if role in ("nonempty", "subsingleton", "nontrivial"):
        suffix = {"nonempty": "Nonempty", "subsingleton": "Subsingleton", "nontrivial": "Nontrivial"}[role]
        return f"(↑({children[0]}) : Set M).{suffix}"
    if role == "empty":
        return "(∅ : M)"
    if role == "omega":
        return "ZFSet.omega"
    if role == "singleton":
        return f"({{{children[0]}}} : M)"
    if role == "pair":
        return f"({{{children[0]}, {children[1]}}} : M)"
    if role == "union":
        return f"({children[0]} ∪ {children[1]})"
    if role == "inter":
        return f"({children[0]} ∩ {children[1]})"
    if role == "diff":
        return f"({children[0]} \\ {children[1]})"
    if role == "succ":
        return f"insert {children[0]} {children[0]}"
    if role == "powerset":
        return f"𝒫 {children[0]}"
    raise ValueError(f"no model renderer for role {role}")


def _head_args(expr: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    arguments = []
    while expr.get("kind") == "app":
        arguments.append(expr["arg"])
        expr = expr["fn"]
    return expr, list(reversed(arguments))


def _constant_name(expr: dict[str, Any]) -> str | None:
    head, _ = _head_args(expr)
    return str(head["name"]) if head.get("kind") == "const" else None


def _contains_constant(expr: dict[str, Any], name: str) -> bool:
    if expr.get("kind") == "const" and expr.get("name") == name:
        return True
    return any(
        _contains_constant(value, name)
        for value in expr.values()
        if isinstance(value, dict)
    ) or any(
        _contains_constant(item, name)
        for value in expr.values()
        if isinstance(value, list)
        for item in value
        if isinstance(item, dict)
    )


def _is_prop_sort(expr: dict[str, Any]) -> bool:
    return expr.get("kind") == "sort" and expr["level"].get("kind") == "zero"


def _role(node: dict[str, Any], roles: dict[str, str]) -> str | None:
    if "public_id" not in node:
        return None
    return next(
        (role for role, public_id in roles.items() if public_id == node["public_id"]),
        None,
    )


_TRANSPORT_LEMMAS = (
    "← elem_eq_iff",
    "← elem_ne_iff",
    "← mem_setToSubset_elem",
    "setToSubset_empty",
    "setToSubset_singleton",
    "setToSubset_pair",
    "setToSubset_union",
    "setToSubset_inter",
    "setToSubset_diff",
    "← setToSubset_inj",
    "← setToSubset_subset_iff",
    "← setToSubset_nonempty_iff",
    "← setToSubset_subsingleton_iff",
    "← setToSubset_nontrivial_iff",
    "subset_roundtrip",
    "set_roundtrip",
    "UnaryGraph.apply",
    "unaryGraph",
    "BinaryGraph.apply",
    "binaryGraph",
)


def _mechanical_proof(
    source: dict[str, Any], formula: dict[str, Any], mapping: Mapping
) -> list[str]:
    """Instantiate carrier types, then lift every typed universal through K-type.

    No declaration name is inspected.  The source binder types and the canonical
    formula jointly determine every step; the final line is only a fixed set of
    K-type rewrites applied to the original declaration.
    """

    roles = mapping.translation_roles
    primitives = {p.public_id: p.lean for p in mapping.primitives if not p.is_binder}
    structures = {
        item.lean_class: item
        for item in (mapping.structures.classes if mapping.structures else ())
    }
    table = {
        item.public_id: item.lean_name
        for item in mapping.rows
    }
    encodings = {
        str(item.get("binder_id", item.get("binder"))): item
        for item in source["translation"]["prop_encoding"]
    }
    expr = source["source"]["expr"]
    node = formula
    source_context: list[dict[str, Any]] = []
    formula_context: list[str] = []
    source_arguments: list[str] = []
    proof_lines: list[str] = []
    variable_index = 0
    declaration = str(source["source"]["name"])
    rewrites = ", ".join([*_TRANSPORT_LEMMAS, "natZ_lt"])

    def classify(
        binder_type: dict[str, Any], context: list[dict[str, Any]], binder_id: str
    ) -> tuple[str, dict[str, Any] | None]:
        if binder_type.get("kind") == "sort" and not _is_prop_sort(binder_type):
            return "carrier", None
        if _is_prop_sort(binder_type):
            encoding = encodings.get(binder_id)
            return ("schema", None) if encoding and encoding.get("encoding") == "P1" else ("other", None)
        if _constant_name(binder_type) == "Nat":
            return "nat", None
        if binder_type.get("kind") == "bvar":
            carrier = context[-1 - int(binder_type["index"])]
            return ("elem", carrier) if carrier["kind"] == "carrier" else ("other", None)
        head, arguments = _head_args(binder_type)
        structure = structures.get(str(head.get("name")))
        if structure is not None and arguments:
            carrier_type = arguments[-1]
            if carrier_type.get("kind") == "bvar":
                carrier = context[-1 - int(carrier_type["index"])]
                if carrier["kind"] == "carrier":
                    return "instance", {"carrier": carrier, "structure": structure}
        if (
            head.get("kind") == "const"
            and head.get("name") == "Set"
            and len(arguments) == 1
            and arguments[0].get("kind") == "bvar"
        ):
            carrier = context[-1 - int(arguments[0]["index"])]
            return ("set", carrier) if carrier["kind"] == "carrier" else ("other", None)
        return "other", None

    def set_guard(body: dict[str, Any]) -> dict[str, Any]:
        if _role(body, roles) != "implies":
            raise ValueError("typed binder lacks its canonical IsSet guard")
        guard, rest = body["children"]
        if (_role(guard, roles) != "is_set" or guard.get("children") !=
                [{"kind": "bound", "index": 0}]):
            raise ValueError("typed binder has the wrong canonical IsSet guard")
        return rest

    # Carrier and P1 binders are instantiated before the recursive guard proof.
    while expr.get("kind") == "forall":
        binder_id = str(len(source_context))
        kind, _ = classify(expr["type"], source_context, binder_id)
        if kind == "carrier":
            if node.get("kind") != "forall":
                raise ValueError("carrier binder does not match the canonical formula")
            name = f"A{variable_index}"
            variable_index += 1
            proof_lines.append(f"intro {name} h{name}")
            source_arguments.append(f"(Elem {name})")
            source_context.append({"kind": "carrier", "name": name, "sethood": f"h{name}"})
            formula_context.append(name)
            node = set_guard(node["body"])
            expr = expr["body"]
            continue
        if kind == "schema":
            ordinal = sum(
                1
                for key, item in encodings.items()
                if int(key) < int(binder_id) and item.get("encoding") == "P1"
            )
            source_arguments.append(f"p{ordinal}")
            source_context.append({"kind": "schema"})
            expr = expr["body"]
            continue
        break

    source_proof = " ".join([f"@{declaration}", *source_arguments])

    def proof_rewrites(context: list[dict[str, Any]]) -> str:
        component_rewrites = [
            f"{item['witness']}.{field}_eq"
            for item in context
            if item["kind"] == "instance"
            for field in item["structure"].fields
        ]
        return ", ".join([rewrites, *component_rewrites, *[str(item["sethood"]) for item in context if item["kind"] == "carrier"]])

    def prove(
        source_expr: dict[str, Any],
        formula_node: dict[str, Any],
        context: list[dict[str, Any]],
        rendered_context: list[str],
        proof: str,
        indent: str = "",
    ) -> list[str]:
        nonlocal variable_index
        if source_expr.get("kind") != "forall":
            if any(item["kind"] == "nat" for item in context) and _contains_constant(
                source_expr, "LT.lt"
            ):
                transported = f"transported{variable_index}"
                return [
                    f"{indent}have {transported} := ({proof})",
                    f"{indent}rw [natZ_lt] at {transported}",
                    f"{indent}simpa only [{proof_rewrites(context)}] using ({transported})",
                ]
            return [f"{indent}simpa only [{proof_rewrites(context)}] using ({proof})"]
        kind, carrier = classify(source_expr["type"], context, str(len(context)))
        if kind == "instance":
            assert carrier is not None
            item = carrier["structure"]
            carrier_name = str(carrier["carrier"]["name"])
            if source_expr.get("binder_info") != "instance":
                raise ValueError("explicit structure instance reached K-model generation")
            if formula_node.get("kind") != "forall" or _role(formula_node, roles) != "forall":
                raise ValueError("structure instance lacks its canonical universal")
            implication = set_guard(formula_node["body"])
            if _role(implication, roles) != "implies":
                raise ValueError("structure instance lacks its canonical guard")
            guard, rest = implication["children"]
            if guard.get("public_id") != item.predicate_public_id:
                raise ValueError("structure instance has the wrong canonical guard")
            index = variable_index
            variable_index += 1
            instance_name, guard_name, witness_name = f"i{index}", f"hi{index}", f"w{index}"
            lines = [
                f"{indent}intro {instance_name} hs{index} {guard_name}",
                f"{indent}rcases {guard_name} with ⟨{witness_name}⟩",
                f"{indent}letI := {witness_name}.inst",
            ]
            lines.extend(
                prove(
                    source_expr["body"],
                    rest,
                    [*context, {"kind": "instance", "carrier": carrier["carrier"], "structure": item, "witness": witness_name}],
                    [*rendered_context, instance_name],
                    f"{proof} {witness_name}.inst",
                    indent,
                )
            )
            return lines
        if kind not in {"elem", "set", "nat"}:
            return [f"{indent}simpa only [{proof_rewrites(context)}] using ({proof})"]
        if formula_node.get("kind") != "forall" or _role(formula_node, roles) != "forall":
            raise ValueError(f"{kind} binder lacks its canonical universal")
        implication = set_guard(formula_node["body"])
        if _role(implication, roles) != "implies":
            raise ValueError(f"{kind} binder lacks its canonical guard")
        guard, rest = implication["children"]
        expected_guard = "subset" if kind == "set" else "member"
        if _role(guard, roles) != expected_guard:
            raise ValueError(f"{kind} binder has the wrong canonical guard")

        index = variable_index
        variable_index += 1
        if kind == "elem":
            assert carrier is not None
            carrier_name = str(carrier["name"])
            name = f"x{index}"
            representation = f"{name}.1"
            predicate = _model(rest, roles, [*rendered_context, representation], table, primitives)
            lines = [
                f"{indent}apply (forall_elem_guard {carrier_name} "
                f"(fun ({name} : Elem {carrier_name}) => {predicate})).mp",
                f"{indent}intro {name}",
            ]
            lines.extend(
                prove(
                    source_expr["body"],
                    rest,
                    [*context, {"kind": "elem", "carrier": carrier}],
                    [*rendered_context, representation],
                    f"{proof} {name}",
                    indent,
                )
            )
            return lines
        if kind == "nat":
            name = f"n{index}"
            representation = f"(natZ {name} : M)"
            predicate = _model(rest, roles, [*rendered_context, representation], table, primitives)
            lines = [
                f"{indent}apply (forall_nat_guard "
                f"(fun (z{index} : M) => {_model(rest, roles, [*rendered_context, f'z{index}'], table, primitives)})).mp",
                f"{indent}intro {name}",
            ]
            lines.extend(
                prove(
                    source_expr["body"],
                    rest,
                    [*context, {"kind": "nat"}],
                    [*rendered_context, representation],
                    f"{proof} {name}",
                    indent,
                )
            )
            return lines

        assert carrier is not None
        carrier_name = str(carrier["name"])
        source_name, raw_name = f"s{index}", f"t{index}"
        representation = f"(setToSubset {carrier_name} {source_name})"
        predicate = _model(rest, roles, [*rendered_context, representation], table, primitives)
        guard_name = f"h{raw_name}"
        carrier_sethood = str(carrier["sethood"])
        lifted = f"lifted{index}"
        lines = [
            f"{indent}intro {raw_name} hs{index} {guard_name}",
            f"{indent}have {lifted} := (forall_set_guard {carrier_name} {carrier_sethood} "
            f"(fun ({source_name} : Set (Elem {carrier_name})) => {predicate})).mp (by",
            f"{indent}  intro {source_name}",
        ]
        lines.extend(
            prove(
                source_expr["body"],
                rest,
                [*context, {"kind": "set", "carrier": carrier}],
                [*rendered_context, representation],
                f"{proof} {source_name}",
                indent + "  ",
            )
        )
        lines.extend(
            [
                f"{indent})",
                f"{indent}simpa only [subset_roundtrip {carrier_name} {raw_name} {carrier_sethood} {guard_name}] "
                f"using ({lifted} {raw_name} hs{index} {guard_name})",
            ]
        )
        return lines

    proof_lines.extend(prove(expr, node, source_context, formula_context, source_proof))
    combined: list[str] = []
    for line in proof_lines:
        stripped = line.lstrip()
        indent = line[: len(line) - len(stripped)]
        if stripped.startswith("intro ") and combined:
            previous = combined[-1]
            previous_stripped = previous.lstrip()
            previous_indent = previous[: len(previous) - len(previous_stripped)]
            if previous_indent == indent and previous_stripped.startswith("intro "):
                combined[-1] = previous + " " + stripped.removeprefix("intro ")
                continue
        combined.append(line)
    return combined


def build_statement_checks(
    database: Path | str,
    mapping_path: Path,
    mapping: Mapping,
    translations_path: Path,
    out: Path,
) -> dict[str, Any]:
    from sqlalchemy.engine import make_url

    document = json.loads(translations_path.read_text(encoding="utf-8"))
    accepted = [row for row in document["rows"] if row["translation"]["accepted"]]
    url = make_url(str(database))
    if url.get_backend_name() != "postgresql":
        raise ValueError(f"PostgreSQL database URL required: {database!r}")
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    engine = create_engine(url)
    formula_ids: dict[int, int] = {}
    reconstructed_by_sample: dict[int, str] = {}
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                with Session(bind=connection) as session:
                    for row in accepted:
                        formula = FormulaService(session).register(
                            _tokens(session, row["translation"]["formula"])
                        )
                        session.flush()
                        sample_id = int(row["source"]["sample_id"])
                        formula_ids[sample_id] = formula.id
                        reconstructed_by_sample[sample_id] = (
                            reverse_render_connection(connection, mapping_path, formula.id)
                        )
            finally:
                transaction.rollback()
    finally:
        engine.dispose()

    imports = sorted({str(row["source"]["module"]) for row in accepted})
    prelude = "\n".join(f"import {module}" for module in imports)
    model_lines = [
        prelude,
        "import KType",
        "",
        "namespace DemLeanStatements",
        "open DemLeanFoundation",
        "set_option linter.unusedSimpArgs false",
        "set_option linter.style.haveILetI false",
        "",
    ]
    roundtrip_lines = [
        prelude,
        "",
        "namespace DemLeanRoundtrip",
        "set_option linter.unusedVariables false",
        "",
    ]
    table = {item.public_id: item.lean_name for item in mapping.rows}
    primitives = {p.public_id: p.lean for p in mapping.primitives if not p.is_binder}
    records: list[dict[str, Any]] = []
    for index, row in enumerate(accepted):
        source, translation = row["source"], row["translation"]
        name = str(source["name"])
        formula = translation["formula"]
        binders = sorted(_schemas(formula))
        if any(arity != 0 for arity, _ in binders):
            raise ValueError(f"higher-arity P1 model binder is not implemented: {name}")
        parameters = " ".join(f"(p{ordinal} : Prop)" for _, ordinal in binders)
        statement = _model(formula, mapping.translation_roles, [], table, primitives)
        proof = _mechanical_proof(row, formula, mapping)
        used_ids = _public_ids(formula)
        structure_field_ids = {
            public_id
            for item in (mapping.structures.classes if mapping.structures else ())
            for public_id in item.fields.values()
        }
        structure_predicate_ids = {
            item.predicate_public_id
            for item in (mapping.structures.classes if mapping.structures else ())
        }
        has_structure = bool(used_ids & structure_predicate_ids)
        protected_names = {"demEval", "demOrderedPair"} if has_structure else set()
        table_rewrites = ", ".join(
            f"DemLeanFoundation.{item.lean_name}_table"
            for item in mapping.rows
            if item.public_id in used_ids
            and item.public_id in structure_predicate_ids
        )
        setup = [f"    simp only [{table_rewrites}]"] if table_rewrites else []
        model_lines.extend(
            [
                f"theorem k_model_{index} {parameters} : {statement} :=",
                "  by",
                *setup,
                *(f"    {line}" for line in proof),
                "",
            ]
        )
        reconstructed = reconstructed_by_sample[int(source["sample_id"])]
        levels = int(source["universe_params"])
        declaration = name + (
            f".{{{','.join('0' for _ in range(levels))}}}" if levels else ""
        )
        roundtrip_lines.extend(
            [
                f"abbrev rt_{index} : Prop := {reconstructed}",
                f"theorem k_roundtrip_{index} : rt_{index} = (type_of% (@{declaration})) := rfl",
                "",
            ]
        )
        records.append(
            {
                "sample_id": source["sample_id"],
                "declaration": name,
                "formula_id": formula_ids[int(source["sample_id"])],
            }
        )
    model_lines.append("end DemLeanStatements")
    roundtrip_lines.append("end DemLeanRoundtrip")
    files = {}
    for name, lines in (
        ("KModel.lean", model_lines),
        ("KRoundtrip.lean", roundtrip_lines),
    ):
        contents = with_axiom_audit("\n".join(lines))
        (out / name).write_text(contents, encoding="utf-8", newline="\n")
        files[name] = hashlib.sha256(contents.encode()).hexdigest()
    false_witnesses = r'''import Mathlib.SetTheory.ZFC.Basic

namespace DemLeanFalseWitnesses
abbrev M := ZFSet.{0}
def Sub (s t : M) := (s : Set M) ⊆ (t : Set M)

/-- Reversing subset makes the translated theorem false. -/
theorem reversed_subset_is_false :
    ¬ ∀ A s t : M, Sub s A → Sub t A → Sub (s ∪ t) s := by
  intro h
  have bad := h {∅} ∅ {∅} (by simp [Sub]) (by simp [Sub])
  exact ZFSet.notMem_empty ∅ (bad (by simp))

/-- Replacing union by intersection makes the translated theorem false. -/
theorem union_as_intersection_is_false :
    ¬ ∀ s t : Set Nat, s ⊆ s ∩ t := by
  intro h
  have hz : 0 ∈ ({0} : Set Nat) ∩ (∅ : Set Nat) := h {0} ∅ (by simp)
  simpa using hz.2

/-- Replacing `<` by `≤` makes irrefl false. -/
theorem lt_as_le_is_false : ¬ ∀ n : Nat, ¬ n ≤ n := by
  intro h
  exact h 0 (Nat.le_refl 0)

end DemLeanFalseWitnesses
'''
    false_witnesses = with_axiom_audit(false_witnesses)
    false_witness_name = "KFalseWitnesses.lean"
    (out / false_witness_name).write_text(
        false_witnesses, encoding="utf-8", newline="\n"
    )
    files[false_witness_name] = hashlib.sha256(false_witnesses.encode()).hexdigest()
    model_source = (out / "KModel.lean").read_text(encoding="utf-8")
    roundtrip_source = (out / "KRoundtrip.lean").read_text(encoding="utf-8")
    k_type_source = generate_k_type(mapping)

    mutation_sources: dict[str, str] = {}
    mutations = [
        {
            "category": "exists_guard_and_to_implies",
            "artifact": "canonical formula",
            "expected_check": "Python reverse before Lean source generation",
            "test": "test_inverse_rejects_exists_guard_with_implication",
            "expected": "reject",
        },
        {
            "category": "separation_iff_to_implies",
            "artifact": "canonical formula",
            "expected_check": "Python reverse before Lean source generation",
            "test": "test_separation_continuation_roundtrips_and_weakened_arrow_is_rejected",
            "expected": "reject",
        },
    ]

    def add_mutation(
        category: str, artifact: str, contents: str, check: str, expected: str = "reject",
        *, expected_message: str | None = None,
    ) -> None:
        mutation_sources[artifact] = contents
        mutations.append(
            {
                "category": category,
                "artifact": artifact,
                "expected_check": check,
                "expected": expected,
                **({"expected_message": expected_message} if expected_message is not None else {}),
            }
        )

    k0_path = out / "K0.lean"
    if mapping.type_bridge == "class" and k0_path.exists():
        original = k0_path.read_text(encoding="utf-8")
        match = re.search(r"(/-- K0 ZF分出公理図式 -/.*?)(?=\n/-- K0 )", original, re.DOTALL)
        if match is None:
            raise ValueError("sethood_guard_drop: generated separation axiom not found")
        segment = match.group(1)
        guard = "((DemLeanIsSetSpike.IsSet z0) → "
        if segment.count(guard) != 1:
            raise ValueError("sethood_guard_drop: canonical separation guard changed")
        weakened = segment.replace(guard, "", 1)
        end = weakened.index(" :=")
        if weakened[end - 1] != ")":
            raise ValueError("sethood_guard_drop: separation terminator changed")
        weakened = weakened[:end - 1] + weakened[end:]
        add_mutation("sethood_guard_removed", "MutationIsSetGuardDrop.lean",
                     original.replace(segment, weakened, 1), "K0 separation Lean proof")

    if accepted:
        leaked_model = _replace_once(
            model_source,
            "namespace DemLeanStatements",
            "namespace DemLeanStatements\naxiom demLeakAx : False",
            "nonstandard_axiom",
        )
        add_mutation(
            "nonstandard_axiom",
            "MutationNonstandardAxiom.lean",
            _replace_theorem_proof(leaked_model, "k_model_0", "demLeakAx.elim"),
            "K-model axiom audit",
            expected_message="Lean axiom policy",
        )
        add_mutation(
            "nonstandard_axiom_in_definition",
            "MutationNonstandardAxiomInDefinition.lean",
            _replace_once(
                leaked_model,
                "axiom demLeakAx : False",
                "axiom demLeakAx : False\nnoncomputable def demLeakDef : Nat := demLeakAx.elim",
                "nonstandard_axiom_in_definition",
            ),
            "K-model definition axiom audit",
            expected_message="Lean axiom policy",
        )

    if "((v1 ∈ v0) → " in model_source:
        add_mutation(
            "type_guard_removed",
            "MutationGuardDrop.lean",
            _drop_first_generated_guard(model_source),
            "K-model Lean proof",
        )
    if "DemLeanFoundation.demUnion" in model_source:
        add_mutation(
            "union_to_inter",
            "MutationUnionToInter.lean",
            model_source.replace(
                "DemLeanFoundation.demUnion", "DemLeanFoundation.demInter"
            ).replace(
                "DemLeanFoundation.demUnion_table",
                "DemLeanFoundation.demInter_table",
            ),
            "K-model Lean proof",
        )
    subset_pattern = "(DemLeanFoundation.demSubset v1 (DemLeanFoundation.demUnion v1 v2))"
    if subset_pattern in model_source:
        subset_theorem = re.search(
            rf"theorem (k_model_\d+) .*{re.escape(subset_pattern)}", model_source
        )
        if subset_theorem is None:
            raise ValueError("weak_model: generated subset theorem not found")
        add_mutation(
            "subset_reversed",
            "MutationSubsetReversed.lean",
            _replace_once(
                model_source,
                subset_pattern,
                "(DemLeanFoundation.demSubset (DemLeanFoundation.demUnion v1 v2) v1)",
                "subset_reversed",
            ),
            "K-model Lean proof",
        )
        weak_model = _replace_once(
            model_source,
            subset_pattern,
            "(DemLeanFoundation.demSubset v1 v0)",
            "weak_model",
        )
        add_mutation(
            "weak_translation",
            "MutationWeakModelPasses.lean",
            _replace_theorem_proof(weak_model, subset_theorem.group(1), "by aesop"),
            "K-model alone",
            "pass",
        )
    if "(v0 < v0)" in roundtrip_source:
        add_mutation(
            "lt_to_le",
            "MutationLtToLe.lean",
            _replace_once(roundtrip_source, "(v0 < v0)", "(v0 ≤ v0)", "lt_to_le"),
            "K-roundtrip rfl",
        )
    if "(v1 = v2)" in roundtrip_source:
        add_mutation(
            "equality_argument_order",
            "MutationArgumentOrder.lean",
            _replace_once(
                roundtrip_source, "(v1 = v2)", "(v2 = v1)", "argument_order"
            ),
            "K-roundtrip rfl",
        )
    k_type_reversed = _replace_once(
        k_type_source,
        "    setToSubset A (subsetToSet A s) = s := by",
        "    s = setToSubset A (subsetToSet A s) := by",
        "k_type_one_direction_reversed",
    )

    add_mutation(
        "k_type_one_direction_reversed",
        "MutationKTypeReverse.lean",
        k_type_reversed,
        "K-type Lean proof",
    )
    for name, contents in mutation_sources.items():
        (out / name).write_text(contents, encoding="utf-8", newline="\n")
        files[name] = hashlib.sha256(contents.encode()).hexdigest()
    return {
        "statement_count": len(records),
        "statements": records,
        "translations_hash": hashlib.sha256(
            json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "false_witnesses": [
            "reversed_subset_is_false",
            "union_as_intersection_is_false",
            "lt_as_le_is_false",
        ],
        "mutations": mutations,
        "files": files,
    }
