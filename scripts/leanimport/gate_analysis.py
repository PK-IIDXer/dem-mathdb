"""Exhaustive, read-only diagnostics for gates outside the accepted Lean subset.

This module never participates in translation.  It inspects the extracted Expr
after the fail-closed translator has made its decision, so collecting more
diagnostics cannot make a rejected declaration acceptable.
"""

from __future__ import annotations

from collections import Counter

from scripts.leanimport import translator
from scripts.leanimport.axioms import AXIOM_REJECTION_REASON
from scripts.leanimport.mapping import Mapping


CANDIDATE_RANGES = (
    "order",
    "normed",
    "topology_measurable",
    "finiteness",
    "category_theory",
    "cardinal_ordinal",
    "stage_c_arithmetic",
    "parent_instance_projection",
)

VERSION = "all-gates-v1"

PARENT_PROJECTIONS = {
    "CommSemiring.toSemiring",
    "CommRing.toCommSemiring",
}

OPERATIONS = {
    "Add.add",
    "HAdd.hAdd",
    "Mul.mul",
    "HMul.hMul",
    "Neg.neg",
    "Inv.inv",
    "Zero.zero",
    "One.one",
    "Sub.sub",
    "HSub.hSub",
    "Div.div",
    "HDiv.hDiv",
    "Pow.pow",
    "HPow.hPow",
    "SMul.smul",
    "HSMul.hSMul",
    "OfNat.ofNat",
    "OfScientific.ofScientific",
}

MECHANISM_PREFIX = "mechanism:"


class _DiagnosticStructure:
    """A carrier for continuing after an unsupported structure binder."""

    lean_class = "<diagnostic>"
    predicate_public_id = "<diagnostic-predicate>"
    fields = {
        name: f"<diagnostic-{name}>"
        for name in ("add", "mul", "neg", "inv", "zero", "one")
    }


class _DiagnosticTranslator(translator.T):
    """Run the accepted traversal while accumulating rather than throwing.

    This is intentionally a subclass in the reporting module.  The production
    translator and its fail-closed exception path are not changed.
    """

    def __init__(self, mapping: Mapping):
        super().__init__(mapping)
        self.gates: set[str] = set()

    def _record(self, error: translator.Reject) -> None:
        self.gates.update(str(item) for item in error.missing if item)
        reason = str(error.reason)
        if reason.startswith("除外 field "):
            field = reason.removeprefix("除外 field ").removesuffix(" を文が使用")
            self.gates.add(f"{MECHANISM_PREFIX}excluded_field:{field}")
        elif not error.missing:
            self.gates.add(f"{MECHANISM_PREFIX}{reason}")

    def term(self, expr: dict) -> translator.D:
        try:
            return super().term(expr)
        except translator.Reject as error:
            self._record(error)
            # Parent projections passed to an otherwise unsupported constant
            # are themselves gates.  Other implicit arguments are deliberately
            # not searched: the accepted translator does not consume them.
            head, arguments = translator.ha(expr)
            self.gates.update(
                name
                for argument in arguments
                if (name := translator.cn(argument)) in PARENT_PROJECTIONS
            )
            if head.get("name") in OPERATIONS:
                value_arity = 1 if head.get("name") in {
                    "Neg.neg",
                    "Inv.inv",
                    "Zero.zero",
                    "One.one",
                    "OfNat.ofNat",
                    "OfScientific.ofScientific",
                } else 2
                for argument in arguments[-value_arity:]:
                    if argument.get("kind") not in {"bvar", "literal"}:
                        self.term(argument)
            return translator.D("symbol", "<diagnostic-term>")

    def prop(self, expr: dict, outer: bool = False) -> translator.D:
        try:
            return super().prop(expr, outer)
        except translator.Reject as error:
            self._record(error)
            _, arguments = translator.ha(expr)
            self.gates.update(
                name
                for argument in arguments
                if (name := translator.cn(argument)) in PARENT_PROJECTIONS
            )
            return translator.D("symbol", "<diagnostic-prop>")

    def exists(self, ty: dict, predicate: dict, unique: bool = False) -> translator.D:
        try:
            return super().exists(ty, predicate, unique)
        except translator.Reject as error:
            self._record(error)
            value = translator.D("bound", self.depth)
            self.ctx.append(
                translator.E("term", value, translator.D("symbol", "<diagnostic-carrier>"))
            )
            self.depth += 1
            try:
                self.prop(predicate["body"])
            finally:
                self.depth -= 1
                self.ctx.pop()
            return translator.D("symbol", "<diagnostic-exists>")

    def all(self, expr: dict, outer: bool) -> translator.D:
        try:
            return super().all(expr, outer)
        except translator.Reject as error:
            self._record(error)
            ty = expr["type"]
            if expr.get("binder_info") == "instance":
                value = translator.D("bound", self.depth)
                entry = translator.E(
                    "instance",
                    value,
                    translator.D("symbol", "<diagnostic-carrier>"),
                    structure=_DiagnosticStructure(),
                )
            elif self.isprop(ty):
                entry = translator.E("proof")
                value = None
            else:
                value = translator.D("bound", self.depth)
                entry = translator.E(
                    "term", value, translator.D("symbol", "<diagnostic-carrier>")
                )
            self.ctx.append(entry)
            if value is not None:
                self.depth += 1
            try:
                body = self.prop(expr["body"], outer)
            finally:
                if value is not None:
                    self.depth -= 1
                self.ctx.pop()
            return body


def diagnostic_gates(expr: dict, mapping: Mapping) -> set[str]:
    scan = _DiagnosticTranslator(mapping)
    universe = {
        name
        for name in constants(expr)
        if any(
            name == stem or name.startswith(f"{stem}.")
            for stem in translator.UNIVERSE
        )
    }
    if universe:
        scan.gates.update(universe)
        scan.gates.add(f"{MECHANISM_PREFIX}universe")
    scan.prop(expr, True)
    return scan.gates


def _head_args(expr: dict) -> tuple[dict, list[dict]]:
    arguments: list[dict] = []
    while expr.get("kind") == "app":
        arguments.append(expr["arg"])
        expr = expr["fn"]
    return expr, list(reversed(arguments))


def constants(expr: dict) -> set[str]:
    result: set[str] = set()
    if expr.get("kind") == "const" and expr.get("name"):
        result.add(str(expr["name"]))
    for value in expr.values():
        if isinstance(value, dict):
            result.update(constants(value))
        elif isinstance(value, list):
            for child in value:
                if isinstance(child, dict):
                    result.update(constants(child))
    return result


def parent_projection_usage(expr: dict) -> dict[str, str]:
    """Classify each parent projection hit as operation-only or other use.

    An occurrence beneath an operation's non-value arguments is typeclass
    plumbing (i).  Any occurrence elsewhere wins and makes the declaration's
    use (ii), because root-field normalization cannot reconstruct that value.
    """

    usage: dict[str, set[str]] = {name: set() for name in PARENT_PROJECTIONS}

    def visit(node: dict, operation_instance: bool = False) -> None:
        if node.get("kind") == "const" and node.get("name") in PARENT_PROJECTIONS:
            usage[str(node["name"])].add(
                "operation" if operation_instance else "argument"
            )
            return
        if node.get("kind") == "app":
            head, arguments = _head_args(node)
            name = str(head.get("name", ""))
            if name in PARENT_PROJECTIONS:
                usage[name].add("operation" if operation_instance else "argument")
                for argument in arguments:
                    visit(argument, False)
                return
            if name in OPERATIONS:
                value_arity = 1 if name in {
                    "Neg.neg",
                    "Inv.inv",
                    "Zero.zero",
                    "One.one",
                    "OfNat.ofNat",
                    "OfScientific.ofScientific",
                } else 2
                split = max(0, len(arguments) - value_arity)
                for argument in arguments[:split]:
                    visit(argument, True)
                for argument in arguments[split:]:
                    visit(argument, False)
                return
            for argument in arguments:
                visit(argument, False)
            return
        for value in node.values():
            if isinstance(value, dict):
                visit(value, operation_instance)
            elif isinstance(value, list):
                for child in value:
                    if isinstance(child, dict):
                        visit(child, operation_instance)

    visit(expr)
    return {
        name: ("derived_instance_argument" if "argument" in kinds else "operation_only")
        for name, kinds in usage.items()
        if kinds
    }


def gate_range(gate: str) -> str | None:
    if gate in PARENT_PROJECTIONS:
        return "parent_instance_projection"
    if gate.startswith(MECHANISM_PREFIX):
        return None
    lowered = gate.lower()
    if gate.startswith(("Cardinal", "Ordinal")):
        return "cardinal_ordinal"
    if gate.startswith("CategoryTheory") or any(
        part in gate for part in ("Category", "Functor", "Morphism", "NatTrans")
    ):
        return "category_theory"
    if any(part in lowered for part in ("topolog", "measur", "borel")):
        return "topology_measurable"
    if any(part in lowered for part in ("normed", "seminorm", "isometry")):
        return "normed"
    if any(
        part in gate
        for part in (
            "Preorder",
            "PartialOrder",
            "LinearOrder",
            "BddAbove",
            "BddBelow",
            "Lattice",
            "OrderBot",
            "OrderTop",
            "Covariant",
        )
    ):
        return "order"
    if any(
        part in gate
        for part in ("Finite", "Fintype", "Finset", "DecidableEq", "Set.Finite")
    ):
        return "finiteness"
    if gate.startswith(("Nat.", "Int.", "Rat.")) or gate in {
        "Odd",
        "Even",
        "Int",
        "Rat",
        "OfScientific.ofScientific",
    }:
        return "stage_c_arithmetic"
    return None


def _top_combinations(rows: list[dict], size: int, limit: int = 10) -> list[dict]:
    counts: Counter[tuple[str, ...]] = Counter()
    examples: dict[tuple[str, ...], list[dict]] = {}
    for row in rows:
        ranges = {gate_range(gate) for gate in row["gates"]}
        if None in ranges or len(ranges) != size:
            continue
        candidate = tuple(item for item in CANDIDATE_RANGES if item in ranges)
        counts[candidate] += 1
        examples.setdefault(candidate, []).append(
            {"sample_id": row["sample_id"], "declaration": row["declaration"]}
        )
    return [
        {
            "ranges": list(candidate),
            "count": count,
            "declarations": examples[candidate],
        }
        for candidate, count in sorted(
            counts.items(), key=lambda item: (-item[1], item[0])
        )[:limit]
        if count
    ]


def analyze(document: dict, mapping: Mapping | None = None) -> dict:
    rows: list[dict] = []
    parent_rows: list[dict] = []
    for row in document["rows"]:
        result = row["translation"]
        if result["accepted"]:
            continue
        source = row["source"]
        expr = source.get("expr")
        if expr is None:
            gates = set(result.get("missing_constants", ()))
            usage = {}
        elif mapping is None:
            gates = set(result.get("missing_constants", ()))
            usage = parent_projection_usage(expr)
        else:
            gates = diagnostic_gates(expr, mapping)
            usage = parent_projection_usage(expr)
            # Count the 12 parent-projection gates already exposed by the
            # fail-closed translator (8 + 4).  Occurrences hidden solely in
            # erased implicit arguments are not consumed by translation and
            # therefore are not gates for the proposed root-field rule.
            visible_parent_gates = PARENT_PROJECTIONS & set(
                result.get("missing_constants", ())
            )
            gates.difference_update(PARENT_PROJECTIONS)
            gates.update(visible_parent_gates)
        if result.get("rejection_reason") == AXIOM_REJECTION_REASON:
            gates.update(result.get("missing_constants", ()))
            gates.add(f"{MECHANISM_PREFIX}{AXIOM_REJECTION_REASON}")
        if not gates:
            gates.add(f"{MECHANISM_PREFIX}{result['rejection_reason']}")
        item = {
            "sample_id": source["sample_id"],
            "declaration": source.get("name"),
            "gates": sorted(gates),
            "ranges": sorted(
                {value for gate in gates if (value := gate_range(gate)) is not None}
            ),
        }
        rows.append(item)
        for constant, kind in sorted(usage.items()):
            if constant not in gates:
                continue
            parent_rows.append(
                {
                    "sample_id": source["sample_id"],
                    "declaration": source.get("name"),
                    "constant": constant,
                    "usage": kind,
                }
            )

    distribution = Counter(len(row["gates"]) for row in rows)
    single_ranges = []
    for candidate in CANDIDATE_RANGES:
        unlocked = [
            row
            for row in rows
            if row["gates"] and all(gate_range(gate) == candidate for gate in row["gates"])
        ]
        single_ranges.append(
            {
                "range": candidate,
                "count": len(unlocked),
                "declarations": [
                    {"sample_id": row["sample_id"], "declaration": row["declaration"]}
                    for row in unlocked
                ],
            }
        )
    parent_counts = Counter(row["usage"] for row in parent_rows)
    constant_counts = Counter(row["constant"] for row in parent_rows)
    return {
        "version": VERSION,
        "statements": rows,
        "gate_count_distribution": [
            {"gate_count": count, "statement_count": statements}
            for count, statements in sorted(distribution.items())
        ],
        "single_range_unlocks": single_ranges,
        "two_range_unlocks": _top_combinations(rows, 2),
        "three_range_unlocks": _top_combinations(rows, 3),
        "parent_instance_projection": {
            "total_hits": len(parent_rows),
            "by_constant": [
                {"constant": constant, "count": count}
                for constant, count in sorted(constant_counts.items())
            ],
            "by_usage": [
                {"usage": usage, "count": count}
                for usage, count in sorted(parent_counts.items())
            ],
            "statements": parent_rows,
        },
    }
