"""Generate the checked Lean bridge for the versioned algebra structures."""

from __future__ import annotations

import re

from scripts.leanimport.mapping import Mapping, StructureClass


def _field(class_name: str, name: str) -> str:
    return f"dem{class_name}{name[0].upper()}{name[1:]}"


def _parent(class_name: str, name: str) -> str:
    return f"dem{class_name}Parent{name}"


def _tail(term: str, count: int) -> str:
    for _ in range(count):
        term = f"demTupleTail ({term})"
    return term


def _item(term: str, index: int) -> str:
    return f"demTupleHead ({_tail(term, index)})"


def _tuple(items: list[str]) -> str:
    result = "demEmpty"
    for item in reversed(items):
        result = f"demOrderedPair ({item}) ({result})"
    return result


def _conjunction(parts: list[str]) -> str:
    result = parts[-1]
    for part in reversed(parts[:-1]):
        result = f"(({part}) ∧ {result})"
    return result


def _binary(graph: str, left: str, right: str) -> str:
    return f"demEval ({graph}) (demOrderedPair ({left}) ({right}))"


def _unary(graph: str, value: str) -> str:
    return f"demEval ({graph}) ({value})"


def _clauses(item: StructureClass) -> tuple[list[tuple[str, str]], dict[str, str]]:
    parents: list[str] = []
    occurrences = {name: [] for name in item.fields}
    clauses: list[tuple[str, str]] = [
        ("carrier_is_set", "IsSet A"),
        ("instance_is_set", "IsSet i"),
    ]
    for parent_index, parent in enumerate(item.parents):
        term = f"{_parent(item.lean_class, parent.name)} i"
        parents.append(term)
        for field_index, name in enumerate(parent.fields):
            occurrences[name].append(_item(term, field_index))
    direct = [_item("i", len(item.parents) + n) for n in range(len(item.direct_fields))]
    for name, term in zip(item.direct_fields, direct, strict=True):
        occurrences[name].append(term)
    fields = {name: f"{_field(item.lean_class, name)} i" for name in item.fields}
    clauses.append(("outer_shape", f"i = {_tuple([*parents, *direct])}"))
    for index, (term, parent) in enumerate(zip(parents, item.parents, strict=True)):
        values = [_item(term, n) for n in range(len(parent.fields))]
        clauses.append((f"parent_shape_{index}", f"{term} = {_tuple(values)}"))
    ordinal = 0
    for name, terms in occurrences.items():
        for term in terms:
            clauses.append((f"coherence_{ordinal}", f"{term} = {fields[name]}"))
            ordinal += 1
    for name, term in fields.items():
        if name in {"zero", "one"}:
            type_ = f"{term} ∈ A"
        elif name in {"neg", "inv"}:
            type_ = f"{term} ∈ demFuns A A"
        else:
            type_ = f"{term} ∈ demFuns (demProduct A A) A"
        clauses.append((f"{name}_typed", type_))
    return clauses, fields


def _law(name: str, f: dict[str, str]) -> str:
    add, mul = f.get("add", ""), f.get("mul", "")
    zero, one = f.get("zero", ""), f.get("one", "")
    neg, inv = f.get("neg", ""), f.get("inv", "")
    laws = {
        "add_assoc": f"∀ a, a ∈ A → ∀ b, b ∈ A → ∀ c, c ∈ A → {_binary(add, _binary(add, 'a', 'b'), 'c')} = {_binary(add, 'a', _binary(add, 'b', 'c'))}",
        "zero_add": f"∀ a, a ∈ A → {_binary(add, zero, 'a')} = a",
        "add_zero": f"∀ a, a ∈ A → {_binary(add, 'a', zero)} = a",
        "add_comm": f"∀ a, a ∈ A → ∀ b, b ∈ A → {_binary(add, 'a', 'b')} = {_binary(add, 'b', 'a')}",
        "mul_assoc": f"∀ a, a ∈ A → ∀ b, b ∈ A → ∀ c, c ∈ A → {_binary(mul, _binary(mul, 'a', 'b'), 'c')} = {_binary(mul, 'a', _binary(mul, 'b', 'c'))}",
        "one_mul": f"∀ a, a ∈ A → {_binary(mul, one, 'a')} = a",
        "mul_one": f"∀ a, a ∈ A → {_binary(mul, 'a', one)} = a",
        "mul_comm": f"∀ a, a ∈ A → ∀ b, b ∈ A → {_binary(mul, 'a', 'b')} = {_binary(mul, 'b', 'a')}",
        "zero_mul": f"∀ a, a ∈ A → {_binary(mul, zero, 'a')} = {zero}",
        "mul_zero": f"∀ a, a ∈ A → {_binary(mul, 'a', zero)} = {zero}",
        "left_distrib": f"∀ a, a ∈ A → ∀ b, b ∈ A → ∀ c, c ∈ A → {_binary(mul, 'a', _binary(add, 'b', 'c'))} = {_binary(add, _binary(mul, 'a', 'b'), _binary(mul, 'a', 'c'))}",
        "right_distrib": f"∀ a, a ∈ A → ∀ b, b ∈ A → ∀ c, c ∈ A → {_binary(mul, _binary(add, 'a', 'b'), 'c')} = {_binary(add, _binary(mul, 'a', 'c'), _binary(mul, 'b', 'c'))}",
        "neg_add_cancel": f"∀ a, a ∈ A → {_binary(add, _unary(neg, 'a'), 'a')} = {zero}",
        "inv_mul_cancel": f"∀ a, a ∈ A → {_binary(mul, _unary(inv, 'a'), 'a')} = {one}",
        "nontrivial": "demNontrivial A",
        "inv_zero": f"{_unary(inv, zero)} = {zero}",
        "mul_inv_cancel": f"∀ a, a ∈ A → a ≠ {zero} → {_binary(mul, 'a', _unary(inv, 'a'))} = {one}",
    }
    return re.sub(r"∀ (\w+),", lambda match: f"∀ {match[1]}, IsSet {match[1]} →", laws[name])


def _data(item: StructureClass, name: str) -> str:
    term = f"{_field(item.lean_class, name)} i"
    if name in {"add", "mul"}:
        return f"(binaryGraph A ({term}) h_{name}_typed).apply"
    if name in {"neg", "inv"}:
        return f"(unaryGraph A ({term}) h_{name}_typed).apply"
    return f"(⟨{term}, h_{name}_typed⟩ : Elem A)"


def _defaults(class_name: str) -> dict[str, str]:
    common = {
        "AddMonoid": {"nsmul": "nsmulRec"},
        "Monoid": {"npow": "npowRecAuto"},
        "CommMonoid": {"npow": "npowRecAuto"},
        "NonAssocSemiring": {"nsmul": "nsmulRec", "natCast": "Nat.unaryCast"},
        "Semiring": {"nsmul": "nsmulRec", "npow": "npowRecAuto", "natCast": "Nat.unaryCast"},
        "CommSemiring": {"nsmul": "nsmulRec", "npow": "npowRecAuto", "natCast": "Nat.unaryCast"},
        "CommMonoidWithZero": {"npow": "npowRecAuto"},
        "AddCommGroup": {"nsmul": "nsmulRec", "sub": "SubNegMonoid.sub'", "zsmul": "zsmulRec"},
        "Group": {"npow": "npowRecAuto", "div": "DivInvMonoid.div'", "zpow": "zpowRec"},
        "CommGroup": {"npow": "npowRecAuto", "div": "DivInvMonoid.div'", "zpow": "zpowRec"},
        "NonAssocRing": {"nsmul": "nsmulRec", "sub": "SubNegMonoid.sub'", "zsmul": "zsmulRec", "natCast": "Nat.unaryCast", "intCast": "Int.castDef"},
        "Ring": {"nsmul": "nsmulRec", "npow": "npowRecAuto", "sub": "SubNegMonoid.sub'", "zsmul": "zsmulRec", "natCast": "Nat.unaryCast", "intCast": "Int.castDef"},
        "CommRing": {"nsmul": "nsmulRec", "npow": "npowRecAuto", "sub": "SubNegMonoid.sub'", "zsmul": "zsmulRec", "natCast": "Nat.unaryCast", "intCast": "Int.castDef"},
        "GroupWithZero": {"npow": "npowRecAuto", "div": "DivInvMonoid.div'", "zpow": "zpowRec"},
    }
    return common.get(class_name, {})


def _forward_law(name: str) -> str:
    arity = {
        "add_assoc": 3, "zero_add": 1, "add_zero": 1, "add_comm": 2,
        "mul_assoc": 3, "one_mul": 1, "mul_one": 1, "mul_comm": 2,
        "zero_mul": 1, "mul_zero": 1, "left_distrib": 3, "right_distrib": 3,
        "neg_add_cancel": 1, "inv_mul_cancel": 1, "inv_zero": 0,
    }
    if name == "nontrivial":
        return "by rcases h_law_nontrivial with ⟨_,a,_,ha,b,_,hb,hab⟩; exact ⟨⟨a,ha⟩,⟨b,hb⟩,fun e => hab (congrArg Subtype.val e)⟩"
    if name == "mul_inv_cancel":
        return "by intro a ha; apply Subtype.ext; apply h_law_mul_inv_cancel a.1 (isSet_of_mem a.2) a.2; intro e; exact ha (Subtype.ext e)"
    variables = [chr(ord("a") + n) for n in range(arity[name])]
    intro = f"intro {' '.join(variables)}; " if variables else ""
    args = " ".join(f"{v}.1 (isSet_of_mem {v}.2) {v}.2" for v in variables)
    return f"by {intro}apply Subtype.ext; exact h_law_{name}{(' ' + args) if args else ''}"


def _component_type(item: StructureClass, name: str) -> str:
    data = _data(item, name).replace(f"h_{name}_typed", f"skeleton.{name}_typed")
    notation = {
        "add": "(fun a b => a + b)", "mul": "(fun a b => a * b)",
        "neg": "(fun a => -a)", "inv": "(fun a => a⁻¹)",
        "zero": "(0 : Elem A)", "one": "(1 : Elem A)",
    }[name]
    return f"(letI := inst; {notation} = {data})"


def _reverse_law(item: StructureClass, name: str) -> str:
    rewrites = ", ".join(f"w.{field}_eq" for field in item.fields)
    arity = {
        "add_assoc": 3, "zero_add": 1, "add_zero": 1, "add_comm": 2,
        "mul_assoc": 3, "one_mul": 1, "mul_one": 1, "mul_comm": 2,
        "zero_mul": 1, "mul_zero": 1, "left_distrib": 3, "right_distrib": 3,
        "neg_add_cancel": 1, "inv_mul_cancel": 1, "inv_zero": 0,
    }
    if name == "nontrivial":
        return "by rcases exists_pair_ne (α := Elem A) with ⟨a,b,h⟩; exact ⟨w.skeleton.carrier_is_set,a.1,isSet_of_mem a.2,a.2,b.1,isSet_of_mem b.2,b.2,fun e => h (Subtype.ext e)⟩"
    if name == "inv_zero":
        return f"by exact congrArg Subtype.val (by simpa only [{rewrites}] using (inv_zero : (0 : Elem A)⁻¹ = 0))"
    if name == "mul_inv_cancel":
        return f"by intro a _ ha hne; have hs : (⟨a,ha⟩ : Elem A) ≠ (0 : Elem A) := fun e => hne ((congrArg Subtype.val e).trans (congrArg Subtype.val w.zero_eq)); exact congrArg Subtype.val (by simpa only [{rewrites}] using mul_inv_cancel₀ hs)"
    variables = [chr(ord("a") + n) for n in range(arity[name])]
    intro = f"intro {' '.join(f'{v} _ h{v}' for v in variables)}; " if variables else ""
    args = " ".join(f"(⟨{v},h{v}⟩ : Elem A)" for v in variables)
    theorem = name
    return f"by {intro}exact congrArg Subtype.val (by simpa only [{rewrites}] using {theorem}{(' ' + args) if args else ''})"


def generate_structure_bridges(mapping: Mapping) -> str:
    assert mapping.structures is not None
    lines = [r'''

namespace DemLeanFoundation

set_option linter.style.haveILetI false

structure UnaryGraph (A : M) where
  graph : M
  typed : graph ∈ demFuns A A

structure BinaryGraph (A : M) where
  graph : M
  typed : graph ∈ demFuns (demProduct A A) A

noncomputable def UnaryGraph.apply {A : M} (f : UnaryGraph A) (x : Elem A) : Elem A :=
  ⟨demEval f.graph x.1, eval_mem f.typed x.2⟩

noncomputable def BinaryGraph.apply {A : M} (f : BinaryGraph A)
    (x y : Elem A) : Elem A :=
  ⟨demEval f.graph (demOrderedPair x.1 y.1), by
    apply eval_mem f.typed
    exact ordered_pair_mem_product x.2 y.2⟩

def unaryGraph (A graph : M) (typed : graph ∈ demFuns A A) : UnaryGraph A := ⟨graph, typed⟩
def binaryGraph (A graph : M)
    (typed : graph ∈ demFuns (demProduct A A) A) : BinaryGraph A := ⟨graph, typed⟩
''']
    for item in mapping.structures.classes:
        clauses, fields = _clauses(item)
        laws = [(f"law_{name}", _law(name, fields)) for name in item.laws]
        predicate = f"demIs{item.lean_class}"
        skeleton = f"{item.lean_class}Skeleton"
        realization = f"{item.lean_class}Realization"
        of_name = f"{item.lean_class[0].lower()}{item.lean_class[1:]}Of"
        lines.extend([f"structure {skeleton} (A i : M) : Prop where"])
        lines.extend(f"  {name} : {type_}" for name, type_ in clauses)
        lines.extend(["", f"structure {realization} (A i : M) where", f"  inst : {item.lean_class} (Elem A)", f"  skeleton : {skeleton} A i"])
        lines.extend(f"  {name}_eq : {_component_type(item, name)}" for name in item.fields)
        all_names = [name for name, _ in (*clauses, *laws)]
        pattern = ",".join(f"h_{name}" for name in all_names)
        lines.extend(["", f"@[instance_reducible] noncomputable def {of_name} (A i : M) (h : {predicate} A i) : {item.lean_class} (Elem A) := by", f"  simp only [{predicate}] at h", f"  rcases h with ⟨{pattern}⟩"])
        for name in item.fields:
            instance_class = {"add": "Add", "mul": "Mul", "neg": "Neg", "inv": "Inv", "zero": "Zero", "one": "One"}[name]
            lines.append(f"  letI {name}Inst : {instance_class} (Elem A) := ⟨{_data(item, name)}⟩")
        defaults = _defaults(item.lean_class)
        if "nsmul" in defaults:
            lines.append("  letI nsmulInst : NSMul (Elem A) := ⟨nsmulRec⟩")
        if "npow" in defaults:
            lines.extend(["  letI semigroupForPow : Semigroup (Elem A) := {", f"    mul_assoc := {_forward_law('mul_assoc')}", "  }", "  letI npowInst : NPow (Elem A) := ⟨npowRecAuto⟩"])
        if "zsmul" in defaults:
            lines.extend(["  letI addMonoidForRec : AddMonoid (Elem A) := {", f"    add_assoc := {_forward_law('add_assoc')}", f"    zero_add := {_forward_law('zero_add')}", f"    add_zero := {_forward_law('add_zero')}", "  }", "  letI zsmulInst : ZSMul (Elem A) := ⟨zsmulRec⟩"])
        if "zpow" in defaults:
            lines.extend(["  letI monoidForRec : Monoid (Elem A) := {", f"    mul_assoc := {_forward_law('mul_assoc')}", f"    one_mul := {_forward_law('one_mul')}", f"    mul_one := {_forward_law('mul_one')}", "  }", "  letI zpowInst : ZPow (Elem A) := ⟨zpowRec⟩"])
        if "sub" in defaults:
            lines.append("  letI subInst : Sub (Elem A) := ⟨SubNegMonoid.sub'⟩")
        if "natCast" in defaults:
            lines.append("  letI natCastInst : NatCast (Elem A) := ⟨Nat.unaryCast⟩")
        if "intCast" in defaults:
            lines.append("  letI intCastInst : IntCast (Elem A) := ⟨Int.castDef⟩")
        if "div" in defaults:
            lines.append("  letI divInst : Div (Elem A) := ⟨DivInvMonoid.div'⟩")
        lines.append("  exact {")
        lines.extend(f"    {name} := {_data(item, name)}" for name in item.fields)
        for law in item.laws:
            lean_name = "exists_pair_ne" if law == "nontrivial" else law
            lines.append(f"    {lean_name} := {_forward_law(law)}")
        placeholders = ", ".join("?_" for _ in range(1 + len(item.fields)))
        lines.extend(["  }", "", f"theorem {predicate}_table (A i : M) :", f"    {predicate} A i ↔ Nonempty ({realization} A i) := by", "  constructor", "  · intro h", f"    simp only [{predicate}] at h", f"    rcases h with ⟨{pattern}⟩", f"    let inst := {of_name} A i (by", f"      simp only [{predicate}]", f"      exact ⟨{pattern}⟩)", f"    refine ⟨⟨inst, {placeholders}⟩⟩", "    · exact {"])
        lines.extend(f"        {name} := h_{name}" for name, _ in clauses)
        lines.extend(["      }"])
        lines.extend("    · rfl" for _ in item.fields)
        lines.extend(["  · rintro ⟨w⟩", "    letI := w.inst", f"    simp only [{predicate}]", "    rcases w.skeleton with ⟨" + ",".join(f"h_{name}" for name, _ in clauses) + "⟩"])
        values = [f"h_{name}" for name, _ in clauses]
        values.extend(_reverse_law(item, law) for law in item.laws)
        lines.extend([f"    exact ⟨{', '.join(values)}⟩", ""])
    lines.append("end DemLeanFoundation\n")
    return "\n".join(lines)
