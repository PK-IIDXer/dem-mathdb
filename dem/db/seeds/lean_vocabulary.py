"""The Lean foundation's IsSet vocabulary.

The 16 formerly descriptive functions are explicit comprehension terms. Each
sethood and membership proof uses the unchanged kernel. Predicates guard their
inputs and quantified objects; the 86 composite term bodies retain their data.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models.definition import Definition
from dem.db.models.language import Namespace, Symbol
from dem.db.models.theorem import Proof, Theorem
from dem.db.seed_labels import definition_axiom_name
from dem.db.seeds._lean_kit import (
    LEAN_FOUNDATION,
    LEAN_FOUNDATION_NAMESPACE,
    Derivation,
    LeanKit,
)
from dem.db.seeds.zf import EMPTY, EMPTY_LATEX, _empty_is_complete
from dem.errors import ValidationError
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.types import (
    DescriptiveFunctionDefinitionInput,
    FunctionDefinitionInput,
    PredicateDefinitionInput,
)


# -- logical interface roles ------------------------------------------------

FORALL_ELIM = "forall_elim"
EXISTS_INTRO = "exists_intro"
EXISTS_ELIM = "exists_elim"
CONJ_INTRO = "and_intro"
CONJ_LEFT = "and_left"
CONJ_RIGHT = "and_right"
DISJ_LEFT = "or_left"
DISJ_RIGHT = "or_right"
DISJ_ELIM = "or_elim"
IFF_LEFT = "iff_left"
IFF_RIGHT = "iff_right"
IFF_INTRO = "iff_intro"
NEG_ELIM = "not_elim"
EXPLOSION = "explosion"
DISJ_IDEMPOTENT = "or_idempotent"
SWAP_ANTECEDENT = "swap_antecedent"
EQ_SUBST = "eq_subst"

EXTENSIONALITY = "ZF外延性公理"
PAIRING = "ZF対公理"
UNION_AXIOM = "ZF和集合公理"
POWER_AXIOM = "ZF冪集合公理"
INFINITY = "ZF無限公理"
SEPARATION = "ZF分出公理図式"
EQ_REFL = "eq_refl"


ISSET = 'IsSet'
COLLECT = '{|}'
COMP_MEM = 'ZF内包項所属公理図式'
COMP_EXT = 'ZF内包項外延性公理図式'
SET_ELEMENT = 'ZF集合元性公理'


def is_set(term):
    return f'{ISSET}({term})'


def collect(body, variable='z'):
    return f'({COLLECT} {variable}. ({body}))'


def sethood_name(name):
    return f'Lean:{name}の集合性'


# -- this layer's own lemmas -------------------------------------------------

EQ_SYMMETRY = "Lean:等号の対称性"
IFF_SYMMETRY = "Lean:同値の対称性"
IFF_TRANSITIVITY = "Lean:同値の推移"
DISJUNCTION_CONGRUENCE = "Lean:選言の右肢の置き換え"
UNIQUE_BY_EXTENSIONALITY = "Lean:所属で定まる集合の一意性"
EXISTENCE_TO_UNIQUE_EXISTENCE = "Lean:所属で定まる集合の存在一意性"
PAIR_IN_DOUBLE_POWER = "Lean:Kuratowski対の二重冪集合への所属"

LEMMAS: tuple[str, ...] = (
    EQ_SYMMETRY,
    IFF_SYMMETRY,
    IFF_TRANSITIVITY,
    DISJUNCTION_CONGRUENCE,
    PAIR_IN_DOUBLE_POWER,
)

#: Fixed roles among the term variables: a set's value, the uniqueness witness
#: and the member.  ``c``, ``d``, ``e``, ``u`` are local to a derivation.
VALUE = "v"
WITNESS = "w"
MEMBER = "z"


def existence_theorem_name(symbol: str) -> str:
    return f"Lean:{symbol}の存在と一意性"


def membership_theorem_name(symbol: str) -> str:
    return f"Lean:{symbol}の所属"


# -- the vocabulary ----------------------------------------------------------

PAIR = "{,}[zf]"
SINGLETON = "{}[zf]"
BIG_UNION = "⋃[zf]"
BINARY_UNION = "∪[zf]"
INTERSECTION = "∩[zf]"
DIFFERENCE = "∖[zf]"
POWERSET = "𝒫[zf]"
SUCCESSOR = "succ[zf]"
ORDERED_PAIR = "⟨,⟩[zf]"
OMEGA = "ω[zf]"

SUBSET = "⊆[zf]"
NONEMPTY = "Nonempty[zf]"
SUBSINGLETON = "Subsingleton[zf]"
NONTRIVIAL = "Nontrivial[zf]"

PRODUCT = "×[zf]"
RELATION = "Relation[zf]"
IS_FUNCTION = "IsFunc[zf]"
FUNS = "funs[zf]"
EVAL = "eval[zf]"
IDENTITY = "id[zf]"
COMPOSITION = "∘[zf]"
IMAGE = "image[zf]"
PREIMAGE = "preimage[zf]"
INJECTIVE = "Injective[zf]"
SURJECTIVE = "Surjective[zf]"
BIJECTIVE = "Bijective[zf]"
TUPLE_HEAD = "head[tuple]"
TUPLE_TAIL = "tail[tuple]"


#: ``t`` is an inductive set: it holds ∅ and is closed under the successor.
def _is_inductive(term: str) -> str:
    return f"(({EMPTY} ∈ {term}) ∧ ∀ z. (z ∈ {term} → {SUCCESSOR}(z) ∈ {term}))"


#: A member of ω: it belongs to every inductive set.
def _in_every_inductive(member: str, variable: str = "u") -> str:
    return f"(∀ {variable}. (IsSet({variable}) → {_is_inductive(variable)} → {member} ∈ {variable}))"


@dataclass(frozen=True)
class SetFunctionSpec:
    """A function symbol whose value is the set of the ``member`` condition.

    ``member`` is a template with ``$m`` for the member variable (a symbol name
    of this layer contains braces, so the placeholder is not a format field):
    the body is ``∀ z. (z ∈ v ↔ member)`` with ``$m`` read as ``z``, and the same
    template instantiates the schema of the two reusable lemmas.
    """

    name: str
    params: tuple[str, ...]
    member: str
    existence: str
    latex: str
    remarks: str

    def body(self, value: str = VALUE, member: str = MEMBER) -> str:
        condition = self.member.replace("$m", member)
        return f"∀ {member}. ({member} ∈ {value} ↔ {condition})"


@dataclass(frozen=True)
class ExplicitFunctionSpec:
    """A function symbol abbreviating an already well-formed term."""

    name: str
    params: tuple[str, ...]
    body: str
    #: The membership characterisation, as a ``$m`` template, and the builder
    #: that derives it.
    member: str
    membership: str
    latex: str
    remarks: str


@dataclass(frozen=True)
class PredicateSpec:
    name: str
    params: tuple[str, ...]
    body: str
    latex: str
    remarks: str


@dataclass(frozen=True)
class TermFunctionSpec:
    """An explicit term abbreviation that needs no membership lemma."""

    name: str
    params: tuple[str, ...]
    body: str
    latex: str
    remarks: str


@dataclass(frozen=True)
class StructureSpec:
    lean_class: str
    parents: tuple[tuple[str, tuple[str, ...]], ...]
    direct_fields: tuple[str, ...]
    fields: tuple[str, ...]
    laws: tuple[str, ...]
    excluded_fields: tuple[str, ...]


# Direct-parent order is copied from Mathlib v4.33.1 and is intentionally not
# inferred from Lean declarations.  A parent component is itself a right-nested
# tuple of the listed mathematical data fields.
STRUCTURE_SPECS: tuple[StructureSpec, ...] = (
    StructureSpec("Zero", (), ("zero",), ("zero",), (), ()),
    StructureSpec("AddMonoid", (("AddSemigroup", ("add",)), ("AddZeroClass", ("add", "zero"))), (), ("add", "zero"), ("add_assoc", "zero_add", "add_zero"), ("nsmul",)),
    StructureSpec("Monoid", (("Semigroup", ("mul",)), ("MulOneClass", ("mul", "one"))), (), ("mul", "one"), ("mul_assoc", "one_mul", "mul_one"), ("npow",)),
    StructureSpec("CommMonoid", (("Monoid", ("mul", "one")), ("CommSemigroup", ("mul",))), (), ("mul", "one"), ("mul_assoc", "one_mul", "mul_one", "mul_comm"), ("npow",)),
    StructureSpec("NonAssocSemiring", (("NonUnitalNonAssocSemiring", ("add", "zero", "mul")), ("MulZeroOneClass", ("mul", "zero", "one")), ("AddCommMonoidWithOne", ("add", "zero", "one"))), (), ("add", "zero", "mul", "one"), ("add_assoc", "zero_add", "add_zero", "add_comm", "zero_mul", "mul_zero", "one_mul", "mul_one", "left_distrib", "right_distrib"), ("nsmul", "natCast")),
    StructureSpec("Semiring", (("AddCommMonoid", ("add", "zero")), ("MonoidWithZero", ("mul", "one", "zero")), ("NonUnitalSemiring", ("add", "zero", "mul")), ("NonAssocSemiring", ("add", "zero", "mul", "one"))), (), ("add", "zero", "mul", "one"), ("add_assoc", "zero_add", "add_zero", "add_comm", "mul_assoc", "one_mul", "mul_one", "zero_mul", "mul_zero", "left_distrib", "right_distrib"), ("nsmul", "npow", "natCast")),
    StructureSpec("CommSemiring", (("Semiring", ("add", "zero", "mul", "one")), ("CommMonoid", ("mul", "one"))), (), ("add", "zero", "mul", "one"), ("add_assoc", "zero_add", "add_zero", "add_comm", "mul_assoc", "one_mul", "mul_one", "zero_mul", "mul_zero", "left_distrib", "right_distrib", "mul_comm"), ("nsmul", "npow", "natCast")),
    StructureSpec("CommMonoidWithZero", (("CommMonoid", ("mul", "one")), ("MonoidWithZero", ("mul", "one", "zero"))), (), ("mul", "one", "zero"), ("mul_assoc", "one_mul", "mul_one", "mul_comm", "zero_mul", "mul_zero"), ("npow",)),
    StructureSpec("AddCommGroup", (("AddGroup", ("add", "zero", "neg")), ("AddCommMonoid", ("add", "zero"))), (), ("add", "zero", "neg"), ("add_assoc", "zero_add", "add_zero", "add_comm", "neg_add_cancel"), ("nsmul", "sub", "zsmul")),
    StructureSpec("Group", (("DivInvMonoid", ("mul", "one", "inv")),), (), ("mul", "one", "inv"), ("mul_assoc", "one_mul", "mul_one", "inv_mul_cancel"), ("npow", "div", "zpow")),
    StructureSpec("CommGroup", (("Group", ("mul", "one", "inv")), ("CommMonoid", ("mul", "one"))), (), ("mul", "one", "inv"), ("mul_assoc", "one_mul", "mul_one", "inv_mul_cancel", "mul_comm"), ("npow", "div", "zpow")),
    StructureSpec("NonAssocRing", (("NonUnitalNonAssocRing", ("add", "zero", "neg", "mul")), ("NonAssocSemiring", ("add", "zero", "mul", "one")), ("AddCommGroupWithOne", ("add", "zero", "neg", "one"))), (), ("add", "zero", "neg", "mul", "one"), ("add_assoc", "zero_add", "add_zero", "add_comm", "neg_add_cancel", "zero_mul", "mul_zero", "one_mul", "mul_one", "left_distrib", "right_distrib"), ("nsmul", "sub", "zsmul", "natCast", "intCast")),
    StructureSpec("Ring", (("Semiring", ("add", "zero", "mul", "one")), ("AddCommGroup", ("add", "zero", "neg")), ("AddGroupWithOne", ("add", "zero", "neg", "one"))), (), ("add", "zero", "neg", "mul", "one"), ("add_assoc", "zero_add", "add_zero", "add_comm", "mul_assoc", "one_mul", "mul_one", "zero_mul", "mul_zero", "left_distrib", "right_distrib", "neg_add_cancel"), ("nsmul", "npow", "natCast", "sub", "zsmul", "intCast")),
    StructureSpec("CommRing", (("Ring", ("add", "zero", "neg", "mul", "one")), ("CommMonoid", ("mul", "one"))), (), ("add", "zero", "neg", "mul", "one"), ("add_assoc", "zero_add", "add_zero", "add_comm", "mul_assoc", "one_mul", "mul_one", "zero_mul", "mul_zero", "left_distrib", "right_distrib", "neg_add_cancel", "mul_comm"), ("nsmul", "npow", "natCast", "sub", "zsmul", "intCast")),
    StructureSpec("GroupWithZero", (("MonoidWithZero", ("mul", "one", "zero")), ("DivInvMonoid", ("mul", "one", "inv"))), (), ("mul", "one", "zero", "inv"), ("mul_assoc", "one_mul", "mul_one", "zero_mul", "mul_zero", "nontrivial", "inv_zero", "mul_inv_cancel"), ("npow", "div", "zpow")),
)


_SETS = (
    SetFunctionSpec(
        EMPTY,
        (),
        "⊥",
        "empty",
        EMPTY_LATEX,
        "空集合。共有 ZF の定義を使う",
    ),
    SetFunctionSpec(
        PAIR,
        ("a", "b"),
        "($m = a ∨ $m = b)",
        "pairing",
        r"\left\{\, #1, #2 \,\right\}",
        "非順序対。ZF対公理そのもの",
    ),
    SetFunctionSpec(
        BIG_UNION,
        ("a",),
        "∃ u. (u ∈ a ∧ $m ∈ u)",
        "union",
        r"\bigcup #1",
        "和集合。ZF和集合公理そのもの",
    ),
    SetFunctionSpec(
        POWERSET,
        ("a",),
        "(IsSet($m) ∧ (∀ u. (u ∈ $m → u ∈ a)))",
        "power",
        r"\mathcal{P}(#1)",
        "冪集合。ZF冪集合公理そのもの",
    ),
    SetFunctionSpec(
        INTERSECTION,
        ("a", "b"),
        "($m ∈ a ∧ $m ∈ b)",
        "intersection",
        r"#1 \cap #2",
        "共通部分。分出をパラメータ b を持つ式で使う",
    ),
    SetFunctionSpec(
        DIFFERENCE,
        ("a", "b"),
        "($m ∈ a ∧ ¬($m ∈ b))",
        "difference",
        r"#1 \setminus #2",
        "差集合。分出をパラメータ b を持つ式で使う",
    ),
)


_EXPLICIT = (
    ExplicitFunctionSpec(
        SINGLETON,
        ("a",),
        f"{PAIR}(a, a)",
        "$m = a",
        "singleton",
        r"\left\{\, #1 \,\right\}",
        "一点集合。非順序対の両成分を同じにした略記",
    ),
    ExplicitFunctionSpec(
        BINARY_UNION,
        ("a", "b"),
        f"{BIG_UNION}({PAIR}(a, b))",
        "($m ∈ a ∨ $m ∈ b)",
        "binary_union",
        r"#1 \cup #2",
        "二項和集合。対の和集合の略記",
    ),
    ExplicitFunctionSpec(
        ORDERED_PAIR,
        ("a", "b"),
        f"{PAIR}({SINGLETON}(a), {PAIR}(a, b))",
        "($m = " + SINGLETON + "(a) ∨ $m = " + PAIR + "(a, b))",
        "ordered_pair",
        r"\left\langle #1, #2 \right\rangle",
        "順序対。Kuratowski の {{a}, {a, b}}。Mathlib の ZFSet.pair に対応する",
    ),
    ExplicitFunctionSpec(
        SUCCESSOR,
        ("a",),
        f"{BINARY_UNION}(a, {SINGLETON}(a))",
        "($m ∈ a ∨ $m = a)",
        "successor",
        r"#1 \cup \left\{\, #1 \,\right\}",
        "後続者。von Neumann の自然数に使う略記",
    ),
)


_PREDICATES = (
    PredicateSpec(
        SUBSET,
        ("a", "b"),
        "∀ z. (z ∈ a → z ∈ b)",
        r"#1 \subseteq #2",
        "部分集合。Mathlib の HasSubset.Subset (Set) に対応する",
    ),
    PredicateSpec(
        NONEMPTY,
        ("a",),
        "∃ z. z ∈ a",
        r"\mathsf{Nonempty}(#1)",
        "空でないこと。Mathlib の Set.Nonempty に対応する",
    ),
    PredicateSpec(
        SUBSINGLETON,
        ("a",),
        "∀ z. (z ∈ a → ∀ u. (u ∈ a → z = u))",
        r"\mathsf{Subsingleton}(#1)",
        "元が高々 1 つであること。Mathlib の Set.Subsingleton に対応する",
    ),
    PredicateSpec(
        NONTRIVIAL,
        ("a",),
        "∃ z. (z ∈ a ∧ ∃ u. (u ∈ a ∧ ¬(z = u)))",
        r"\mathsf{Nontrivial}(#1)",
        "相異なる元が 2 つあること。Mathlib の Set.Nontrivial に対応する",
    ),
)


def _unique_graph_value(graph: str, argument: str, value: str) -> str:
    pair = f"{ORDERED_PAIR}({argument}, {value})"
    return (
        f"(IsSet({value}) ∧ ({pair} ∈ {graph} ∧ ∀ w. "
        f"(IsSet(w) → {ORDERED_PAIR}({argument}, w) ∈ {graph} → w = {value})))"
    )


_PRODUCT_MEMBER = (
    f"∃ c. (c ∈ a ∧ ∃ d. (d ∈ b ∧ $m = {ORDERED_PAIR}(c, d)))"
)
_PRODUCT_BOUND = f"{POWERSET}({POWERSET}({BINARY_UNION}(a, b)))"
_IS_FUNCTION_BODY = (
    f"({RELATION}(a, b, f) ∧ ∀ c. (c ∈ a → ∃ d. "
    f"({ORDERED_PAIR}(c, d) ∈ f ∧ ∀ e. "
    f"({ORDERED_PAIR}(c, e) ∈ f → e = d))))"
)
_FUNS_BOUND = f"{POWERSET}({PRODUCT}(a, b))"
_TRIPLE_UNION_G = f"{BIG_UNION}({BIG_UNION}({BIG_UNION}(g)))"
_EVAL_VALUE = _unique_graph_value("g", "a", "u")
_COMPOSITION_BOUND = (
    f"{PRODUCT}({BIG_UNION}({BIG_UNION}(h)), {BIG_UNION}({BIG_UNION}(g)))"
)
_COMPOSITION_MEMBER = (
    f"∃ c. (IsSet(c) ∧ ∃ d. (IsSet(d) ∧ ∃ e. (IsSet(e) ∧ "
    f"(($m = {ORDERED_PAIR}(c, e) ∧ {ORDERED_PAIR}(c, d) ∈ h) ∧ "
    f"{ORDERED_PAIR}(d, e) ∈ g))))"
)


_RANGE_ONE: tuple[object, ...] = (
    SetFunctionSpec(
        PRODUCT,
        ("a", "b"),
        _PRODUCT_MEMBER,
        "product",
        r"#1 \times #2",
        "直積。Kuratowski 対を二重冪集合から分出する",
    ),
    PredicateSpec(
        RELATION,
        ("a", "b", "f"),
        f"{SUBSET}(f, {PRODUCT}(a, b))",
        r"\mathsf{Relation}(#1,#2,#3)",
        "a から b への二項関係。直積の部分集合",
    ),
    PredicateSpec(
        IS_FUNCTION,
        ("a", "b", "f"),
        _IS_FUNCTION_BODY,
        r"\mathsf{IsFunc}(#1,#2,#3)",
        "a の各元へ b の元を一意に対応させる関数グラフ",
    ),
    SetFunctionSpec(
        FUNS,
        ("a", "b"),
        f"($m ∈ {_FUNS_BOUND} ∧ {IS_FUNCTION}(a, b, $m))",
        "funs",
        r"#2^{#1}",
        "a から b への関数グラフ全体。直積の冪集合から分出する",
    ),
    SetFunctionSpec(
        EVAL,
        ("g", "a"),
        f"($m ∈ {_TRIPLE_UNION_G} ∧ ∃ u. ({_EVAL_VALUE} ∧ $m ∈ u))",
        "eval",
        r"#1\left(#2\right)",
        "関数グラフの一意な値。一意な値が無いときは空集合になる記述的定義",
    ),
    SetFunctionSpec(
        IDENTITY,
        ("a",),
        f"($m ∈ {PRODUCT}(a, a) ∧ ∃ u. (u ∈ a ∧ $m = {ORDERED_PAIR}(u, u)))",
        "identity",
        r"\mathrm{id}_{#1}",
        "a 上の恒等関数グラフ",
    ),
    SetFunctionSpec(
        COMPOSITION,
        ("g", "h"),
        f"($m ∈ {_COMPOSITION_BOUND} ∧ {_COMPOSITION_MEMBER})",
        "composition",
        r"#1 \circ #2",
        "関数グラフの合成。二重和集合を台に分出する",
    ),
    SetFunctionSpec(
        IMAGE,
        ("g", "a"),
        f"($m ∈ {BIG_UNION}({BIG_UNION}(g)) ∧ ∃ u. "
        f"(u ∈ a ∧ {ORDERED_PAIR}(u, $m) ∈ g))",
        "image",
        r"#1\lbrack #2\rbrack",
        "関数グラフによる像。二重和集合から分出する",
    ),
    SetFunctionSpec(
        PREIMAGE,
        ("g", "a"),
        f"($m ∈ {BIG_UNION}({BIG_UNION}(g)) ∧ ∃ u. "
        f"(u ∈ a ∧ {ORDERED_PAIR}($m, u) ∈ g))",
        "preimage",
        r"#1^{-1}\lbrack #2\rbrack",
        "関数グラフによる逆像。二重和集合から分出する",
    ),
    PredicateSpec(
        INJECTIVE,
        ("a", "b", "f"),
        f"({IS_FUNCTION}(a, b, f) ∧ ∀ c. (c ∈ a → ∀ d. (d ∈ a → "
        f"({EVAL}(f, c) = {EVAL}(f, d) → c = d))))",
        r"\mathsf{Injective}(#1,#2,#3)",
        "a から b への関数グラフが単射であること",
    ),
    PredicateSpec(
        SURJECTIVE,
        ("a", "b", "f"),
        f"({IS_FUNCTION}(a, b, f) ∧ ∀ d. (d ∈ b → ∃ c. "
        f"(c ∈ a ∧ {EVAL}(f, c) = d)))",
        r"\mathsf{Surjective}(#1,#2,#3)",
        "a から b への関数グラフが全射であること",
    ),
    PredicateSpec(
        BIJECTIVE,
        ("a", "b", "f"),
        f"({INJECTIVE}(a, b, f) ∧ {SURJECTIVE}(a, b, f))",
        r"\mathsf{Bijective}(#1,#2,#3)",
        "a から b への関数グラフが全単射であること",
    ),
)


def structure_predicate_name(class_name: str) -> str:
    return f"Is{class_name}[zf]"


def structure_parent_name(class_name: str, parent_name: str) -> str:
    return f"parent[{class_name}.{parent_name}]"


def structure_field_name(class_name: str, field_name: str) -> str:
    return f"field[{class_name}.{field_name}]"


def _tuple_tail(term: str, count: int) -> str:
    for _ in range(count):
        term = f"{TUPLE_TAIL}({term})"
    return term


def _tuple_item(term: str, index: int) -> str:
    return f"{TUPLE_HEAD}({_tuple_tail(term, index)})"


def _tuple(items: Sequence[str]) -> str:
    result = EMPTY
    for item in reversed(items):
        result = f"{ORDERED_PAIR}({item}, {result})"
    return result


def _and_all(parts: Sequence[str]) -> str:
    if not parts:
        return "¬⊥"
    result = parts[-1]
    for part in reversed(parts[:-1]):
        result = f"(({part}) ∧ {result})"
    return result


def _binary(graph: str, left: str, right: str) -> str:
    return f"{EVAL}({graph}, {ORDERED_PAIR}({left}, {right}))"


def _unary(graph: str, value: str) -> str:
    return f"{EVAL}({graph}, {value})"


def _structure_law(spec: StructureSpec, law: str, fields: dict[str, str]) -> str:
    add = fields.get("add", "")
    mul = fields.get("mul", "")
    zero = fields.get("zero", "")
    one = fields.get("one", "")
    neg = fields.get("neg", "")
    inv = fields.get("inv", "")
    laws = {
        "add_assoc": f"∀ a. (a ∈ A → ∀ b. (b ∈ A → ∀ c. (c ∈ A → {_binary(add, _binary(add, 'a', 'b'), 'c')} = {_binary(add, 'a', _binary(add, 'b', 'c'))})))",
        "zero_add": f"∀ a. (a ∈ A → {_binary(add, zero, 'a')} = a)",
        "add_zero": f"∀ a. (a ∈ A → {_binary(add, 'a', zero)} = a)",
        "add_comm": f"∀ a. (a ∈ A → ∀ b. (b ∈ A → {_binary(add, 'a', 'b')} = {_binary(add, 'b', 'a')}))",
        "mul_assoc": f"∀ a. (a ∈ A → ∀ b. (b ∈ A → ∀ c. (c ∈ A → {_binary(mul, _binary(mul, 'a', 'b'), 'c')} = {_binary(mul, 'a', _binary(mul, 'b', 'c'))})))",
        "one_mul": f"∀ a. (a ∈ A → {_binary(mul, one, 'a')} = a)",
        "mul_one": f"∀ a. (a ∈ A → {_binary(mul, 'a', one)} = a)",
        "mul_comm": f"∀ a. (a ∈ A → ∀ b. (b ∈ A → {_binary(mul, 'a', 'b')} = {_binary(mul, 'b', 'a')}))",
        "zero_mul": f"∀ a. (a ∈ A → {_binary(mul, zero, 'a')} = {zero})",
        "mul_zero": f"∀ a. (a ∈ A → {_binary(mul, 'a', zero)} = {zero})",
        "left_distrib": f"∀ a. (a ∈ A → ∀ b. (b ∈ A → ∀ c. (c ∈ A → {_binary(mul, 'a', _binary(add, 'b', 'c'))} = {_binary(add, _binary(mul, 'a', 'b'), _binary(mul, 'a', 'c'))})))",
        "right_distrib": f"∀ a. (a ∈ A → ∀ b. (b ∈ A → ∀ c. (c ∈ A → {_binary(mul, _binary(add, 'a', 'b'), 'c')} = {_binary(add, _binary(mul, 'a', 'c'), _binary(mul, 'b', 'c'))})))",
        "neg_add_cancel": f"∀ a. (a ∈ A → {_binary(add, _unary(neg, 'a'), 'a')} = {zero})",
        "inv_mul_cancel": f"∀ a. (a ∈ A → {_binary(mul, _unary(inv, 'a'), 'a')} = {one})",
        "nontrivial": f"{NONTRIVIAL}(A)",
        "inv_zero": f"{_unary(inv, zero)} = {zero}",
        "mul_inv_cancel": f"∀ a. (a ∈ A → (¬(a = {zero}) → {_binary(mul, 'a', _unary(inv, 'a'))} = {one}))",
    }
    return laws[law]


def _structure_vocabulary() -> tuple[object, ...]:
    result: list[object] = [
        SetFunctionSpec(
            TUPLE_HEAD,
            ("q",),
            f"($m ∈ {BIG_UNION}({BIG_UNION}(q)) ∧ ∃ a. (IsSet(a) ∧ ∃ b. (IsSet(b) ∧ (q = {ORDERED_PAIR}(a, b) ∧ $m ∈ a))))",
            "tuple_head",
            r"\mathsf{head}(#1)",
            "Kuratowski 対の第 1 成分。対でない入力では候補の和集合",
        ),
        SetFunctionSpec(
            TUPLE_TAIL,
            ("q",),
            f"($m ∈ {BIG_UNION}({BIG_UNION}(q)) ∧ ∃ a. (IsSet(a) ∧ ∃ b. (IsSet(b) ∧ (q = {ORDERED_PAIR}(a, b) ∧ $m ∈ b))))",
            "tuple_tail",
            r"\mathsf{tail}(#1)",
            "Kuratowski 対の第 2 成分。対でない入力では候補の和集合",
        ),
    ]
    for spec in STRUCTURE_SPECS:
        parent_terms: list[str] = []
        occurrences: dict[str, list[str]] = {field: [] for field in spec.fields}
        for parent_index, (parent, parent_fields) in enumerate(spec.parents):
            parent_symbol = structure_parent_name(spec.lean_class, parent)
            parent_body = _tuple_item("i", parent_index)
            result.append(TermFunctionSpec(parent_symbol, ("i",), parent_body, f"{spec.lean_class}.{parent}", f"{spec.lean_class} tuple の {parent} 親成分"))
            parent_term = f"{parent_symbol}(i)"
            parent_terms.append(parent_term)
            for field_index, field_name in enumerate(parent_fields):
                occurrences[field_name].append(_tuple_item(parent_term, field_index))
        direct_offset = len(spec.parents)
        direct_terms = [_tuple_item("i", direct_offset + index) for index, _ in enumerate(spec.direct_fields)]
        for field_name, term in zip(spec.direct_fields, direct_terms, strict=True):
            occurrences[field_name].append(term)
        fields: dict[str, str] = {}
        for field_name in spec.fields:
            field_symbol = structure_field_name(spec.lean_class, field_name)
            body = occurrences[field_name][0]
            result.append(TermFunctionSpec(field_symbol, ("i",), body, f"{spec.lean_class}.{field_name}", f"{spec.lean_class} tuple の {field_name} 射影"))
            fields[field_name] = f"{field_symbol}(i)"
        shape_parts = [f"i = {_tuple([*parent_terms, *direct_terms])}"]
        for parent_term, (_, parent_fields) in zip(parent_terms, spec.parents, strict=True):
            raw_fields = [_tuple_item(parent_term, index) for index in range(len(parent_fields))]
            shape_parts.append(f"{parent_term} = {_tuple(raw_fields)}")
        for field_name, terms in occurrences.items():
            shape_parts.extend(f"{term} = {fields[field_name]}" for term in terms)
        for field_name, term in fields.items():
            if field_name in {"zero", "one"}:
                shape_parts.append(f"{term} ∈ A")
            elif field_name in {"neg", "inv"}:
                shape_parts.append(f"{term} ∈ {FUNS}(A, A)")
            else:
                shape_parts.append(f"{term} ∈ {FUNS}({PRODUCT}(A, A), A)")
        shape_parts.extend(_structure_law(spec, law, fields) for law in spec.laws)
        result.append(PredicateSpec(structure_predicate_name(spec.lean_class), ("A", "i"), _and_all(shape_parts), rf"\mathsf{{Is{spec.lean_class}}}(#1,#2)", f"Mathlib {spec.lean_class} の固定 tuple と法則"))
    return tuple(result)


_RANGE_TWO = _structure_vocabulary()


#: The whole vocabulary, in the order it has to be created: a definition's body
#: may only name symbols that exist already, and ω's names ∅ and ``succ``.
VOCABULARY: tuple[object, ...] = (
    *_SETS,
    *_EXPLICIT,
    SetFunctionSpec(
        OMEGA,
        (),
        _in_every_inductive("$m"),
        "omega",
        r"\omega",
        "自然数の集合。帰納的集合すべての共通部分。無限公理の集合から分出で作る",
    ),
    *_PREDICATES,
    *_RANGE_ONE,
    *_RANGE_TWO,
)

SET_FUNCTIONS: tuple[SetFunctionSpec, ...] = tuple(
    spec for spec in VOCABULARY if isinstance(spec, SetFunctionSpec)
)
EXPLICIT_FUNCTIONS: tuple[ExplicitFunctionSpec, ...] = tuple(
    spec for spec in VOCABULARY if isinstance(spec, ExplicitFunctionSpec)
)
TERM_FUNCTIONS: tuple[TermFunctionSpec, ...] = tuple(
    spec for spec in VOCABULARY if isinstance(spec, TermFunctionSpec)
)
PREDICATES: tuple[PredicateSpec, ...] = tuple(
    spec for spec in VOCABULARY if isinstance(spec, PredicateSpec)
)


@dataclass(frozen=True)
class LeanVocabularySummary:
    lemmas: tuple[str, ...] = LEMMAS
    predicates: tuple[str, ...] = tuple(spec.name for spec in PREDICATES)
    set_functions: tuple[str, ...] = tuple(spec.name for spec in SET_FUNCTIONS)
    explicit_functions: tuple[str, ...] = tuple(spec.name for spec in EXPLICIT_FUNCTIONS)

    @property
    def symbol_names(self) -> tuple[str, ...]:
        return (*self.set_functions, *self.explicit_functions, *(spec.name for spec in TERM_FUNCTIONS), *self.predicates)

    @property
    def theorem_names(self) -> tuple[str, ...]:
        return (
            *self.lemmas,
            *(sethood_name(name) for name in (*self.set_functions, *self.explicit_functions)),
            "Lean:ラッセルの内包項は集合でない",
            "Lean:冪集合への所属導入",
            "Lean:関数集合への所属導入",
            "Lean:集合の内包項表示",
            "Lean:後続者の内包項表示",
            *(membership_theorem_name(name) for name in self.set_functions),
            *(membership_theorem_name(name) for name in self.explicit_functions),
        )


# -- the seeder --------------------------------------------------------------


def seed_lean_vocabulary(session: Session) -> LeanVocabularySummary:
    return _LeanVocabularySeeder(session).seed()


class _ProofBasics:
    def _prove_equality_symmetry(self) -> Proof:
        def build(d: Derivation) -> None:
            assumed = d.assume("a = b")
            reflexive = d.ax(EQ_REFL, terms={"x": "a"})
            symmetric = d.rule(
                EQ_SUBST,
                {"φ¹": ("d = a", "d")},
                {"x": "a", "y": "b"},
                args=(assumed, reflexive),
            )
            implication = d.disch(assumed, symmetric)
            over_b = d.gen(implication, "b")
            d.gen(over_b, "a")

        return self.kit.prove(
            EQ_SYMMETRY,
            "∀ a. ∀ b. (a = b → b = a)",
            build,
            remarks="等号の対称性。反射律と代入から",
        )


    def _prove_iff_symmetry(self) -> Proof:
        def build(d: Derivation) -> None:
            given = d.premise(0)
            left = d.assume("ψ")
            to_phi = d.rule(IFF_RIGHT, {"φ": "φ", "ψ": "ψ"}, args=(given, left))
            forward = d.disch(left, to_phi)
            right = d.assume("φ")
            to_psi = d.rule(IFF_LEFT, {"φ": "φ", "ψ": "ψ"}, args=(given, right))
            backward = d.disch(right, to_psi)
            d.rule(IFF_INTRO, {"φ": "ψ", "ψ": "φ"}, args=(forward, backward))

        return self.kit.prove(
            IFF_SYMMETRY,
            "ψ ↔ φ",
            build,
            premises=("φ ↔ ψ",),
            remarks="同値の対称性",
        )


    def _prove_iff_transitivity(self) -> Proof:
        def build(d: Derivation) -> None:
            first = d.premise(0)
            second = d.premise(1)
            left = d.assume("φ")
            middle = d.rule(IFF_LEFT, {"φ": "φ", "ψ": "ψ"}, args=(first, left))
            right_ = d.rule(IFF_LEFT, {"φ": "ψ", "ψ": "χ"}, args=(second, middle))
            forward = d.disch(left, right_)
            right = d.assume("χ")
            middle2 = d.rule(IFF_RIGHT, {"φ": "ψ", "ψ": "χ"}, args=(second, right))
            left_ = d.rule(IFF_RIGHT, {"φ": "φ", "ψ": "ψ"}, args=(first, middle2))
            backward = d.disch(right, left_)
            d.rule(IFF_INTRO, {"φ": "φ", "ψ": "χ"}, args=(forward, backward))

        return self.kit.prove(
            IFF_TRANSITIVITY,
            "φ ↔ χ",
            build,
            premises=("φ ↔ ψ", "ψ ↔ χ"),
            remarks="同値の推移律",
        )


    def _prove_disjunction_congruence(self) -> Proof:
        def build(d: Derivation) -> None:
            given = d.premise(0)
            left = d.assume("(φ ∨ ψ)")
            keep_left = d.assume("φ")
            kept = d.rule(DISJ_LEFT, {"φ": "φ", "ψ": "χ"}, args=(keep_left,))
            first = d.disch(keep_left, kept)
            move_right = d.assume("ψ")
            moved = d.rule(IFF_LEFT, {"φ": "ψ", "ψ": "χ"}, args=(given, move_right))
            introduced = d.rule(DISJ_RIGHT, {"φ": "φ", "ψ": "χ"}, args=(moved,))
            second = d.disch(move_right, introduced)
            picked = d.rule(
                DISJ_ELIM,
                {"φ": "φ", "ψ": "ψ", "χ": "(φ ∨ χ)"},
                args=(first, second, left),
            )
            forward = d.disch(left, picked)
            right = d.assume("(φ ∨ χ)")
            keep = d.assume("φ")
            kept_back = d.rule(DISJ_LEFT, {"φ": "φ", "ψ": "ψ"}, args=(keep,))
            first_back = d.disch(keep, kept_back)
            move_back = d.assume("χ")
            moved_back = d.rule(IFF_RIGHT, {"φ": "ψ", "ψ": "χ"}, args=(given, move_back))
            introduced_back = d.rule(DISJ_RIGHT, {"φ": "φ", "ψ": "ψ"}, args=(moved_back,))
            second_back = d.disch(move_back, introduced_back)
            picked_back = d.rule(
                DISJ_ELIM,
                {"φ": "φ", "ψ": "χ", "χ": "(φ ∨ ψ)"},
                args=(first_back, second_back, right),
            )
            backward = d.disch(right, picked_back)
            d.rule(
                IFF_INTRO,
                {"φ": "(φ ∨ ψ)", "ψ": "(φ ∨ χ)"},
                args=(forward, backward),
            )

        return self.kit.prove(
            DISJUNCTION_CONGRUENCE,
            "(φ ∨ ψ) ↔ (φ ∨ χ)",
            build,
            premises=("ψ ↔ χ",),
            remarks="選言の右肢を同値なもので置き換える",
        )


    def _applied(self, name: str, params: Sequence[str]) -> str:
        if not params:
            return name
        return f"{name}({', '.join(params)})"


    def _close(self, text: str, params: Sequence[str]) -> str:
        for name in reversed(params):
            text = f"∀ {name}. {text}"
        return text


    def _define_predicate(self, spec: PredicateSpec) -> Definition:
        params = [self.kit.var(name) for name in spec.params]
        return self._register(
            PredicateDefinitionInput(
                name=spec.name,
                param_symbol_ids=tuple(symbol.id for symbol in params),
                body_formula_id=self.kit.f(spec.body).id,
                remarks=spec.remarks,
                latex_template=spec.latex,
            )
        )


    def _define_term_function(self, spec: TermFunctionSpec) -> Definition:
        params = [self.kit.var(name) for name in spec.params]
        return self._register(
            FunctionDefinitionInput(
                name=spec.name,
                param_symbol_ids=tuple(symbol.id for symbol in params),
                body_formula_id=self.kit.f(spec.body).id,
                remarks=spec.remarks,
                latex_template=spec.latex,
            )
        )


class _LeanVocabularySeeder(_ProofBasics):
    def __init__(self, session: Session) -> None:
        self.session = session
        self.kit = LeanKit(session, theorem_birth_keys={
            name(EMPTY): LEAN_FOUNDATION.key(name('∅[zf]'))
            for name in (sethood_name, membership_theorem_name)
        })
        self.definitions = DefinitionService(session, authoring_via="seed")

    def seed(self) -> LeanVocabularySummary:
        summary = LeanVocabularySummary()
        if self._is_complete(summary):
            return summary
        self.seed_core()
        self.guarded_predicate(next(s for s in PREDICATES if s.name == SUBSET))
        self.powerset()
        self.raw_membership(next(s for s in SET_FUNCTIONS if s.name == POWERSET), ('a',))
        for name in (SINGLETON, ORDERED_PAIR):
            self.explicit_pair(next(s for s in EXPLICIT_FUNCTIONS if s.name == name))
        for name in (INTERSECTION, DIFFERENCE):
            self.separation(next(s for s in SET_FUNCTIONS if s.name == name))
        self.prove_power_intro()
        self.double_power_bound()
        self.product()
        for name in (RELATION, IS_FUNCTION):
            self.guarded_predicate(next(s for s in PREDICATES if s.name == name))
        self.bounded_function(next(s for s in SET_FUNCTIONS if s.name == FUNS))
        self.funs_intro()
        self.representation_helper()
        self.successor()
        self.remaining_vocabulary()
        self.session.flush()
        return summary

    def _is_complete(self, summary: LeanVocabularySummary) -> bool:
        definitions = list(self.session.scalars(select(Definition).join(Namespace).where(Namespace.name == LEAN_FOUNDATION_NAMESPACE)))
        if {d.name for d in definitions} != set(summary.symbol_names) - {EMPTY}:
            return False
        # Check each defining formula through the ordinary public definition API.
        for spec in VOCABULARY:
            if isinstance(spec, (SetFunctionSpec, ExplicitFunctionSpec)):
                self.definition(spec)
            elif isinstance(spec, PredicateSpec):
                self.guarded_predicate(spec)
            else:
                self._define_term_function(spec)
        theorems = list(self.session.scalars(select(Theorem).join(Namespace).where(Namespace.name == LEAN_FOUNDATION_NAMESPACE, Theorem.name.in_(summary.theorem_names))))
        return (len(theorems) == len(summary.theorem_names) and all(t.status == 'proven' and self.kit.verified_proof(t) is not None for t in theorems))

    def _register(self, definition_input) -> Definition:
        existing = self.session.scalar(select(Definition).join(Namespace).where(Namespace.name == LEAN_FOUNDATION_NAMESPACE, Definition.name == definition_input.name))
        if existing is not None:
            expected_kind = 'predicate' if isinstance(definition_input, PredicateDefinitionInput) else 'function'
            if existing.kind != expected_kind:
                raise ValueError(f"existing definition {existing.name!r} has a different kind")
            tokens = self.definitions.compute_defining_formula_tokens(definition_input, existing.new_symbol_id)
            from dem.services.formula import compute_hash
            ids = {t.symbol_id: self.kit.symbols.get(t.symbol_id).public_id for t in tokens if t.symbol_id is not None}
            if compute_hash(tokens, ids) != self.kit.formulas.get(self.definitions.get_axiom(existing.id).formula_id).hash:
                raise ValueError(f"existing definition {existing.name!r} has a different formula")
            return existing
        return self.definitions.register(definition_input, namespace=LEAN_FOUNDATION_NAMESPACE,
            public_id_keys=DefinitionPublicIdKeys(symbol=LEAN_FOUNDATION.key(definition_input.name),
                definition=LEAN_FOUNDATION.key(definition_input.name),
                axiom=LEAN_FOUNDATION.key(definition_axiom_name(definition_input.name))))

    def definition(self, spec):
        body = collect(spec.member.replace('$m', 'z')) if isinstance(spec, SetFunctionSpec) else spec.body
        if spec.name == EMPTY:
            if not _empty_is_complete(self.session):
                raise ValueError("Lean vocabulary requires the shared ZF empty-set definition")
            return body
        self._register(FunctionDefinitionInput(
            name=spec.name,
            param_symbol_ids=tuple(self.kit.var(p).id for p in spec.params),
            body_formula_id=self.kit.f(body).id,
            remarks=spec.remarks, latex_template=spec.latex,
        ))
        return body


    def close(self, d, result, assumptions, params):
        for step in reversed(assumptions):
            result = d.disch(step, result)
        for param in reversed(params):
            result = d.gen(result, param)
        return result


    def guarded(self, conclusion, params, guards):
        for param in reversed(guards):
            conclusion = f'{is_set(param)} → ({conclusion})'
        return self._close(conclusion, params)


    def symmetry(self, d, step, a, b):
        return d.mp(step, d.inst_all(d.thm(EQ_SYMMETRY), (a, b)))


    def move(self, d, equation, a, b, body, given):
        return d.substitute_equal(equation, a, b, body, 'p', given)


    def defined_sethood(self, d, spec, body, given):
        applied = self._applied(spec.name, spec.params)
        eq = d.inst_all(d.ax(definition_axiom_name(spec.name)), spec.params)
        rev = self.symmetry(d, eq, applied, body)
        return self.move(d, rev, body, applied, is_set('p'), given)


    def defined_membership(self, d, spec, body, rhs, given):
        applied = self._applied(spec.name, spec.params)
        eq = d.inst_all(d.ax(definition_axiom_name(spec.name)), spec.params)
        rev = self.symmetry(d, eq, applied, body)
        return self.move(d, rev, body, applied, f'z ∈ p ↔ ({rhs})', given)


    def set_of_member(self, d, member, container, given):
        return d.mp(given, d.inst_all(d.ax('ZF純粋性公理'), (member, container)))


    def eligible(self, d, term, sethood):
        return d.mp(sethood, d.inst(d.ax(SET_ELEMENT), term))


    def comp_member(self, d, body, sethood):
        return d.mp(sethood, d.ax(COMP_MEM, {'φ¹': (body, 'z')}))


    def function_sethood(self, d, name, params, guards=()):
        result = d.inst_all(d.thm(sethood_name(name)), params)
        for guard in guards:
            result = d.mp(guard, result)
        return result


    def function_member(self, d, name, params, member, guards=()):
        result = d.inst_all(d.thm(membership_theorem_name(name)), params)
        for guard in guards:
            result = d.mp(guard, result)
        return d.inst(result, member)


    def basic(self, spec):
        body = self.definition(spec)
        applied = self._applied(spec.name, spec.params)
        guards = () if spec.name in (EMPTY, PAIR) else spec.params

        def build_set(d):
            assumptions = [d.assume(is_set(p)) for p in guards]
            if spec.name == PAIR:
                result = d.inst_all(d.ax(PAIRING), spec.params)
            elif spec.name == BIG_UNION:
                result = d.mp(assumptions[0], d.inst(d.ax(UNION_AXIOM), 'a'))
            elif spec.name == EMPTY:
                bound = collect('z = a ∨ z = a')
                pair_set = d.inst_all(d.ax(PAIRING), ('a', 'a'))
                separated = collect(f'z ∈ {bound} ∧ ⊥')
                sep_set = d.mp(pair_set, d.inst(d.ax(SEPARATION, {'φ¹': ('⊥', 'z')}), bound))
                false = d.assume('⊥')
                back = d.conjunction(d.rule('bottom_elim', {'φ': f'z ∈ {bound}'}, args=(false,)), false)
                backward = d.disch(false, back)
                left = d.assume(f'z ∈ {bound} ∧ ⊥')
                forward = d.disch(left, d.conjunct(left, f'z ∈ {bound}', '⊥', side=1))
                same = d.gen(d.equivalent(forward, backward, f'z ∈ {bound} ∧ ⊥', '⊥'), 'z')
                equation = d.mp(same, d.ax(COMP_EXT, {'φ¹': (f'z ∈ {bound} ∧ ⊥', 'z'), 'ψ¹': ('⊥', 'z')}))
                result = self.move(d, equation, separated, body, is_set('p'), sep_set)
            else:
                raise ValueError(spec.name)
            result = self.defined_sethood(d, spec, body, result)
            self.close(d, result, assumptions, spec.params)
        self.kit.prove(sethood_name(spec.name), self.guarded(is_set(applied), spec.params, guards), build_set)

        condition = spec.member.replace('$m', 'z')
        rhs = f'(∃ i. z ∈ i) ∧ ({condition})'
        def build_mem(d):
            assumptions = [d.assume(is_set(p)) for p in guards]
            named_set = self.function_sethood(d, spec.name, spec.params, assumptions)
            equation = d.inst_all(d.ax(definition_axiom_name(spec.name)), spec.params)
            raw_set = self.move(d, equation, applied, body, is_set('p'), named_set)
            member = d.inst(self.comp_member(d, condition, raw_set), 'z')
            result = self.defined_membership(d, spec, body, rhs, member)
            result = d.gen(result, 'z')
            self.close(d, result, assumptions, spec.params)
        self.kit.prove(membership_theorem_name(spec.name), self.guarded(f'∀ z. (z ∈ {applied} ↔ ({rhs}))', spec.params, guards), build_mem)


    def binary_union(self, spec):
        body = self.definition(spec)
        applied = self._applied(spec.name, spec.params)
        pair = f'{PAIR}(a, b)'
        def build_set(d):
            # The pair is a set without any assumptions on its inputs.
            pair_set = self.function_sethood(d, PAIR, ('a', 'b'))
            result = self.function_sethood(d, BIG_UNION, (pair,), (pair_set,))
            result = self.defined_sethood(d, spec, body, result)
            self.close(d, result, [], spec.params)
        self.kit.prove(sethood_name(spec.name), self._close(is_set(applied), spec.params), build_set)

        rhs = '(z ∈ a ∨ z ∈ b)'
        def build_mem(d):
            sa, sb = (d.assume(is_set(t)) for t in ('a', 'b'))
            pair_set = self.function_sethood(d, PAIR, ('a', 'b'))
            union_mem = self.function_member(d, BIG_UNION, (pair,), 'z', (pair_set,))
            union_rhs = f'(∃ i. z ∈ i) ∧ (∃ u. (u ∈ {pair} ∧ z ∈ u))'
            in_union = d.assume(f'z ∈ {body}')
            both = d.iff_mp(union_mem, in_union, f'z ∈ {body}', union_rhs)
            witness_ex = d.conjunct(both, '(∃ i. z ∈ i)', f'∃ u. (u ∈ {pair} ∧ z ∈ u)', side=1)
            witness = d.assume_open(witness_ex, 'c')
            in_pair = d.conjunct(witness, f'c ∈ {pair}', 'z ∈ c')
            in_c = d.conjunct(witness, f'c ∈ {pair}', 'z ∈ c', side=1)
            pair_mem = self.function_member(d, PAIR, ('a', 'b'), 'c')
            pair_rhs = '(∃ i. c ∈ i) ∧ (c = a ∨ c = b)'
            pair_both = d.iff_mp(pair_mem, in_pair, f'c ∈ {pair}', pair_rhs)
            cases = d.conjunct(pair_both, '(∃ i. c ∈ i)', '(c = a ∨ c = b)', side=1)
            branches = []
            for t, rule in (('a', 'or_left'), ('b', 'or_right')):
                eq = d.assume(f'c = {t}')
                moved = self.move(d, eq, 'c', t, 'z ∈ p', in_c)
                chosen = d.rule(rule, {'φ': 'z ∈ a', 'ψ': 'z ∈ b'}, args=(moved,))
                branches.append(d.disch(eq, chosen))
            chosen = d.rule('or_elim', {'φ': 'c = a', 'ψ': 'c = b', 'χ': rhs}, args=(*branches, cases))
            over_c = d.gen(d.disch(witness, chosen), 'c')
            chosen = d.exists_elim(witness_ex, over_c, rhs)
            forward = d.disch(in_union, chosen)

            given = d.assume(rhs)
            branches = []
            for t, st, rule in (('a', sa, 'or_left'), ('b', sb, 'or_right')):
                member = d.assume(f'z ∈ {t}')
                eligible_t = self.eligible(d, t, st)
                refl = d.ax('eq_refl', terms={'x': t})
                equality_case = d.rule(rule, {'φ': f'{t} = a', 'ψ': f'{t} = b'}, args=(refl,))
                in_pair_rhs = d.conjunction(eligible_t, equality_case)
                pair_t = self.function_member(d, PAIR, ('a', 'b'), t)
                in_pair_t = d.iff_mp(pair_t, in_pair_rhs, f'{t} ∈ {pair}', f'(∃ i. {t} ∈ i) ∧ ({t} = a ∨ {t} = b)', reverse=True)
                witness = d.conjunction(in_pair_t, member)
                some = d.exists_intro('u', f'u ∈ {pair} ∧ z ∈ u', t, witness)
                eligible_z = d.exists_intro('b', 'z ∈ b', t, member)
                both = d.conjunction(eligible_z, some)
                result = d.iff_mp(union_mem, both, f'z ∈ {body}', union_rhs, reverse=True)
                branches.append(d.disch(member, result))
            result = d.rule('or_elim', {'φ': 'z ∈ a', 'ψ': 'z ∈ b', 'χ': f'z ∈ {body}'}, args=(*branches, given))
            backward = d.disch(given, result)
            equivalence = d.equivalent(forward, backward, f'z ∈ {body}', rhs)
            result = self.defined_membership(d, spec, body, rhs, equivalence)
            result = d.gen(result, 'z')
            self.close(d, result, [sa, sb], spec.params)
        self.kit.prove(membership_theorem_name(spec.name), self.guarded(f'∀ z. (z ∈ {applied} ↔ {rhs})', spec.params, spec.params), build_mem)


    def seed_core(self):
        self.kit.vars('A a b c d e f g h i q u v w x z')
        self._prove_equality_symmetry()
        self._prove_iff_symmetry()
        self._prove_iff_transitivity()
        self._prove_disjunction_congruence()
        for name in (EMPTY, PAIR, BIG_UNION):
            self.basic(next(s for s in SET_FUNCTIONS if s.name == name))
        self.binary_union(next(s for s in EXPLICIT_FUNCTIONS if s.name == BINARY_UNION))


    def powerset(self):
        spec = next(s for s in SET_FUNCTIONS if s.name == POWERSET)
        body = self.definition(spec)
        applied = self._applied(spec.name, spec.params)
        def build(d):
            sa = d.assume(is_set('a'))
            result = d.mp(sa, d.inst(d.ax(POWER_AXIOM), 'a'))
            result = self.defined_sethood(d, spec, body, result)
            d.gen(d.disch(sa, result), 'a')
        self.kit.prove(sethood_name(POWERSET), self.guarded(is_set(applied), spec.params, spec.params), build)


    def raw_membership(self, spec, guards):
        body = collect(spec.member.replace('$m', 'z'))
        applied = self._applied(spec.name, spec.params)
        condition = spec.member.replace('$m', 'z')
        rhs = f'(∃ i. z ∈ i) ∧ ({condition})'
        def build(d):
            assumptions = [d.assume(is_set(p)) for p in guards]
            named_set = self.function_sethood(d, spec.name, spec.params, assumptions)
            equation = d.inst_all(d.ax(definition_axiom_name(spec.name)), spec.params)
            raw_set = self.move(d, equation, applied, body, is_set('p'), named_set)
            member = d.inst(self.comp_member(d, condition, raw_set), 'z')
            result = self.defined_membership(d, spec, body, rhs, member)
            self.close(d, d.gen(result, 'z'), assumptions, spec.params)
        self.kit.prove(membership_theorem_name(spec.name), self.guarded(f'∀ z. (z ∈ {applied} ↔ ({rhs}))', spec.params, guards), build)


    def explicit_pair(self, spec):
        body = self.definition(spec)
        applied = self._applied(spec.name, spec.params)
        parts = ('a', 'a') if spec.name == SINGLETON else (f'{SINGLETON}(a)', f'{PAIR}(a, b)')
        def build_set(d):
            result = self.function_sethood(d, PAIR, parts)
            result = self.defined_sethood(d, spec, body, result)
            self.close(d, result, [], spec.params)
        self.kit.prove(sethood_name(spec.name), self._close(is_set(applied), spec.params), build_set)
        condition = spec.member.replace('$m', 'z')
        rhs = f'(∃ i. z ∈ i) ∧ ({condition})'
        def build_member(d):
            characterized = self.function_member(d, PAIR, parts, 'z')
            if spec.name == SINGLETON:
                pair_rhs = '(∃ i. z ∈ i) ∧ (z = a ∨ z = a)'
                given = d.assume(f'z ∈ {body}')
                both = d.iff_mp(characterized, given, f'z ∈ {body}', pair_rhs)
                eligible = d.conjunct(both, '(∃ i. z ∈ i)', '(z = a ∨ z = a)')
                cases = d.conjunct(both, '(∃ i. z ∈ i)', '(z = a ∨ z = a)', side=1)
                eq = d.assume('z = a')
                branch = d.disch(eq, eq)
                eq = d.rule('or_elim', {'φ': 'z = a', 'ψ': 'z = a', 'χ': 'z = a'}, args=(branch, branch, cases))
                forward = d.disch(given, d.conjunction(eligible, eq))
                given = d.assume(rhs)
                eligible = d.conjunct(given, '(∃ i. z ∈ i)', 'z = a')
                eq = d.conjunct(given, '(∃ i. z ∈ i)', 'z = a', side=1)
                cases = d.rule('or_left', {'φ': 'z = a', 'ψ': 'z = a'}, args=(eq,))
                both = d.conjunction(eligible, cases)
                result = d.iff_mp(characterized, both, f'z ∈ {body}', pair_rhs, reverse=True)
                backward = d.disch(given, result)
                characterized = d.equivalent(forward, backward, f'z ∈ {body}', rhs)
            result = self.defined_membership(d, spec, body, rhs, characterized)
            self.close(d, d.gen(result, 'z'), [], spec.params)
        self.kit.prove(membership_theorem_name(spec.name), self._close(f'∀ z. (z ∈ {applied} ↔ ({rhs}))', spec.params), build_member)


    def separation(self, spec):
        body = self.definition(spec)
        applied = self._applied(spec.name, spec.params)
        # These two conditions are exactly the separation schema's conjunction.
        condition = ('z ∈ b' if spec.name == INTERSECTION else '¬(z ∈ b)')
        def build(d):
            assumptions = [d.assume(is_set(p)) for p in spec.params]
            result = d.mp(assumptions[0], d.inst(d.ax(SEPARATION, {'φ¹': (condition, 'z')}), 'a'))
            result = self.defined_sethood(d, spec, body, result)
            self.close(d, result, assumptions, spec.params)
        self.kit.prove(sethood_name(spec.name), self.guarded(is_set(applied), spec.params, spec.params), build)
        self.raw_membership(spec, spec.params)


    def double_power_bound(self):
        union = f'{BINARY_UNION}(a, b)'
        power = f'{POWERSET}({union})'
        double = f'{POWERSET}({power})'
        singleton = f'{SINGLETON}(c)'
        pair = f'{PAIR}(c, d)'
        ordered = f'{ORDERED_PAIR}(c, d)'

        def build(d):
            sa, sb = d.assume(is_set('a')), d.assume(is_set('b'))
            ca, db = d.assume('c ∈ a'), d.assume('d ∈ b')
            union_set = self.function_sethood(d, BINARY_UNION, ('a', 'b'))
            power_set = self.function_sethood(d, POWERSET, (union,), (union_set,))
            singleton_set = self.function_sethood(d, SINGLETON, ('c',))
            pair_set = self.function_sethood(d, PAIR, ('c', 'd'))
            ordered_set = self.function_sethood(d, ORDERED_PAIR, ('c', 'd'))

            def into_union(t, member, role):
                disjunction = d.rule(role, {'φ': f'{t} ∈ a', 'ψ': f'{t} ∈ b'}, args=(member,))
                characterization = self.function_member(d, BINARY_UNION, ('a', 'b'), t, (sa, sb))
                return d.iff_mp(characterization, disjunction, f'{t} ∈ {union}', f'{t} ∈ a ∨ {t} ∈ b', reverse=True)

            c_union = into_union('c', ca, 'or_left')
            d_union = into_union('d', db, 'or_right')

            def move_member(equation, variable, term, given, container):
                reverse = self.symmetry(d, equation, variable, term)
                return self.move(d, reverse, term, variable, f'p ∈ {container}', given)

            def component_condition(name, params, variable, given, condition):
                applied = self._applied(name, params)
                rhs = f'(∃ i. {variable} ∈ i) ∧ ({condition})'
                characterization = self.function_member(d, name, params, variable)
                both = d.iff_mp(characterization, given, f'{variable} ∈ {applied}', rhs)
                return d.conjunct(both, f'(∃ i. {variable} ∈ i)', condition, side=1)

            def in_power(term, sethood, subset, base, base_set):
                return self.power_intro(d, base, term, base_set, sethood, subset)

            given = d.assume(f'e ∈ {singleton}')
            equation = component_condition(SINGLETON, ('c',), 'e', given, 'e = c')
            in_union = move_member(equation, 'e', 'c', c_union, union)
            singleton_subset = d.gen(d.disch(given, in_union), 'e')
            singleton_in_power = in_power(singleton, singleton_set, singleton_subset, union, union_set)

            given = d.assume(f'e ∈ {pair}')
            cases = component_condition(PAIR, ('c', 'd'), 'e', given, '(e = c ∨ e = d)')
            branches = []
            for term, member in (('c', c_union), ('d', d_union)):
                equation = d.assume(f'e = {term}')
                result = move_member(equation, 'e', term, member, union)
                branches.append(d.disch(equation, result))
            result = d.rule('or_elim', {'φ': 'e = c', 'ψ': 'e = d', 'χ': f'e ∈ {union}'}, args=(*branches, cases))
            pair_subset = d.gen(d.disch(given, result), 'e')
            pair_in_power = in_power(pair, pair_set, pair_subset, union, union_set)

            given = d.assume(f'u ∈ {ordered}')
            cases = component_condition(ORDERED_PAIR, ('c', 'd'), 'u', given, f'(u = {singleton} ∨ u = {pair})')
            branches = []
            for term, member in ((singleton, singleton_in_power), (pair, pair_in_power)):
                equation = d.assume(f'u = {term}')
                result = move_member(equation, 'u', term, member, power)
                branches.append(d.disch(equation, result))
            result = d.rule('or_elim', {'φ': f'u = {singleton}', 'ψ': f'u = {pair}', 'χ': f'u ∈ {power}'}, args=(*branches, cases))
            ordered_subset = d.gen(d.disch(given, result), 'u')
            bounded = in_power(ordered, ordered_set, ordered_subset, power, power_set)
            self.close(d, bounded, [sa, sb, ca, db], ('a', 'b', 'c', 'd'))

        statement = self.guarded(f'c ∈ a → d ∈ b → {ordered} ∈ {double}', ('a', 'b', 'c', 'd'), ('a', 'b'))
        self.kit.prove(PAIR_IN_DOUBLE_POWER, statement, build)


    def power_intro(self, d, base, term, base_set, term_set, subset):
        step = d.inst_all(d.thm('Lean:冪集合への所属導入'), (base, term))
        for argument in (base_set, term_set, subset):
            step = d.mp(argument, step)
        return step


    def prove_power_intro(self):
        def build(d):
            sa, sx = d.assume(is_set('a')), d.assume(is_set('x'))
            subset = d.assume('∀ u. (u ∈ x → u ∈ a)')
            eligible = self.eligible(d, 'x', sx)
            characterization = self.function_member(d, POWERSET, ('a',), 'x', (sa,))
            rhs = '(∃ i. x ∈ i) ∧ (IsSet(x) ∧ (∀ u. (u ∈ x → u ∈ a)))'
            given = d.conjunction(eligible, d.conjunction(sx, subset))
            result = d.iff_mp(characterization, given, f'x ∈ {POWERSET}(a)', rhs, reverse=True)
            self.close(d, result, [sa, sx, subset], ('a', 'x'))
        self.kit.prove('Lean:冪集合への所属導入', f'∀ a. ∀ x. {is_set("a")} → {is_set("x")} → (∀ u. (u ∈ x → u ∈ a)) → x ∈ {POWERSET}(a)', build)


    def term_set(self, d, term, known):
        if term in known:
            return known[term]
        for spec in (*SET_FUNCTIONS, *EXPLICIT_FUNCTIONS):
            if not spec.params and spec.name == term:
                params = ()
            elif term.startswith(spec.name + '(') and term.endswith(')'):
                text = term[len(spec.name) + 1:-1]
                depth, start, params = 0, 0, []
                for i, char in enumerate(text):
                    if char in '({[⟨': depth += 1
                    elif char in ')}]⟩': depth -= 1
                    elif char == ',' and depth == 0:
                        params.append(text[start:i].strip()); start = i + 1
                params.append(text[start:].strip())
            else:
                continue
            assert len(params) == len(spec.params), (term, params)
            guards = () if spec.name in (EMPTY, PAIR, SINGLETON, ORDERED_PAIR, BINARY_UNION) else tuple(self.term_set(d, p, known) for p in params)
            result = self.function_sethood(d, spec.name, params, guards)
            known[term] = result
            return result
        raise ValueError(f'no sethood derivation for {term}')


    def product(self):
        spec = next(s for s in SET_FUNCTIONS if s.name == PRODUCT)
        body = self.definition(spec)
        applied = self._applied(spec.name, spec.params)
        condition = spec.member.replace('$m', 'z')
        bound = f'{POWERSET}({POWERSET}({BINARY_UNION}(a, b)))'
        bounded = f'z ∈ {bound} ∧ ({condition})'
        def build(d):
            sa, sb = d.assume(is_set('a')), d.assume(is_set('b'))
            bs = self.term_set(d, bound, {'a': sa, 'b': sb})
            sep_set = d.mp(bs, d.inst(d.ax(SEPARATION, {'φ¹': (condition, 'z')}), bound))
            given = d.assume(bounded)
            forward = d.disch(given, d.conjunct(given, f'z ∈ {bound}', condition, side=1))
            given = d.assume(condition)
            outer = d.assume_open(given, 'c')
            ca = d.conjunct(outer, 'c ∈ a', f'∃ d. (d ∈ b ∧ z = {ORDERED_PAIR}(c, d))')
            inner_ex = d.conjunct(outer, 'c ∈ a', f'∃ d. (d ∈ b ∧ z = {ORDERED_PAIR}(c, d))', side=1)
            inner = d.assume_open(inner_ex, 'd')
            db = d.conjunct(inner, 'd ∈ b', f'z = {ORDERED_PAIR}(c, d)')
            equation = d.conjunct(inner, 'd ∈ b', f'z = {ORDERED_PAIR}(c, d)', side=1)
            bound_pair = d.inst_all(d.thm(PAIR_IN_DOUBLE_POWER), ('a', 'b', 'c', 'd'))
            for arg in (sa, sb, ca, db): bound_pair = d.mp(arg, bound_pair)
            reversed_eq = self.symmetry(d, equation, 'z', f'{ORDERED_PAIR}(c, d)')
            bounded_z = self.move(d, reversed_eq, f'{ORDERED_PAIR}(c, d)', 'z', f'p ∈ {bound}', bound_pair)
            over_d = d.gen(d.disch(inner, bounded_z), 'd')
            bounded_z = d.exists_elim(inner_ex, over_d, f'z ∈ {bound}')
            over_c = d.gen(d.disch(outer, bounded_z), 'c')
            bounded_z = d.exists_elim(given, over_c, f'z ∈ {bound}')
            backward = d.disch(given, d.conjunction(bounded_z, given))
            same = d.gen(d.equivalent(forward, backward, bounded, condition), 'z')
            equation = d.mp(same, d.ax(COMP_EXT, {'φ¹': (bounded, 'z'), 'ψ¹': (condition, 'z')}))
            result = self.move(d, equation, collect(bounded), body, is_set('p'), sep_set)
            result = self.defined_sethood(d, spec, body, result)
            self.close(d, result, [sa, sb], ('a', 'b'))
        self.kit.prove(sethood_name(PRODUCT), self.guarded(is_set(applied), spec.params, spec.params), build)
        self.raw_membership(spec, spec.params)


    def formula_parts(self, d, step, expected):
        tokens = self.kit.tokens_of(d.conclusions[step])
        meta = self.kit.formulas._load_symbol_meta(tokens)
        assert tokens[0].symbol_id == self.kit.sym(expected).id
        def end(pos):
            token = tokens[pos]
            if token.is_bound_var: return pos + 1
            sym = meta[token.symbol_id]
            cursor = pos + 1
            for _ in range(1 if sym.is_quantifier else sym.arity): cursor = end(cursor)
            return cursor
        split = end(1)
        return tuple(self.kit.show(self.kit.formulas.register(t).id) for t in (tokens[1:split], tokens[split:]))


    def part(self, d, step, side):
        left, right = self.formula_parts(d, step, '∧')
        return d.conjunct(step, left, right, side=side)


    def iff_apply(self, d, equivalence, given, reverse=False):
        left, right = self.formula_parts(d, equivalence, '↔')
        return d.iff_mp(equivalence, given, left, right, reverse=reverse)


    def unfold(self, d, name, params, given):
        return self.iff_apply(d, d.inst_all(d.ax(definition_axiom_name(name)), params), given)


    def guarded_predicate(self, spec):
        from dem.types import Token, PredicateDefinitionInput
        tokens, _ = self.kit.formulas.parse_text(spec.body)
        meta = self.kit.formulas._load_symbol_meta(tokens)
        guard_id = self.kit.sym(ISSET).id
        forall_id, exists_id = self.kit.sym('∀').id, self.kit.sym('∃').id
        def visit(pos):
            token = tokens[pos]
            if token.is_bound_var: return [token], pos + 1
            symbol = meta[token.symbol_id]
            result, cursor = [token], pos + 1
            for _ in range(1 if symbol.is_quantifier else symbol.arity):
                child, cursor = visit(cursor)
                if token.symbol_id in (forall_id, exists_id):
                    connective = '→' if token.symbol_id == forall_id else '∧'
                    result += [Token(symbol_id=self.kit.sym(connective).id), Token(symbol_id=guard_id), Token(de_bruijn_index=0)]
                result += child
            return result, cursor
        guarded, cursor = visit(0)
        assert cursor == len(tokens)
        for param in reversed(spec.params):
            t, _ = self.kit.formulas.parse_text(is_set(param))
            guarded = [Token(symbol_id=self.kit.sym('∧').id), *t, *guarded]
        return self._register(PredicateDefinitionInput(name=spec.name,
            param_symbol_ids=tuple(self.kit.var(p).id for p in spec.params),
            body_formula_id=self.kit.formulas.register(guarded).id,
            remarks=spec.remarks, latex_template=spec.latex))


    def bounded_function(self, spec):
        body = self.definition(spec)
        applied = self._applied(spec.name, spec.params)
        text = spec.member.replace('$m', 'z')
        assert text.startswith('(') and text.endswith(')')
        text = text[1:-1]
        depth = 0
        for i, char in enumerate(text):
            if char == '(': depth += 1
            elif char == ')': depth -= 1
            if depth == 0 and text[i:i+3] == ' ∧ ':
                bound_part, condition = text[:i], text[i+3:]
                break
        else: raise ValueError(text)
        assert bound_part.startswith('z ∈ ')
        bound = bound_part[4:]
        def build(d):
            assumptions = [d.assume(is_set(p)) for p in spec.params]
            known = dict(zip(spec.params, assumptions))
            bound_set = self.term_set(d, bound, known)
            result = d.mp(bound_set, d.inst(d.ax(SEPARATION, {'φ¹': (condition, 'z')}), bound))
            result = self.defined_sethood(d, spec, body, result)
            self.close(d, result, assumptions, spec.params)
        self.kit.prove(sethood_name(spec.name), self.guarded(is_set(applied), spec.params, spec.params), build)
        self.raw_membership(spec, spec.params)


    def funs_intro(self):
        product = f'{PRODUCT}(a, b)'
        bound = f'{POWERSET}({product})'
        funs = f'{FUNS}(a, b)'
        def build(d):
            sa, sb = d.assume(is_set('a')), d.assume(is_set('b'))
            function = d.assume(f'{IS_FUNCTION}(a, b, g)')
            opened = self.unfold(d, IS_FUNCTION, ('a', 'b', 'g'), function)
            opened = self.part(d, self.part(d, opened, 1), 1)
            sf = self.part(d, opened, 0)
            function_body = self.part(d, opened, 1)
            relation = self.part(d, function_body, 0)
            opened = self.unfold(d, RELATION, ('a', 'b', 'g'), relation)
            for _ in range(3): opened = self.part(d, opened, 1)
            subset = self.unfold(d, SUBSET, ('g', product), opened)
            typed_subset = self.part(d, self.part(d, subset, 1), 1)
            member = d.assume('u ∈ g')
            su = self.set_of_member(d, 'u', 'g', member)
            in_product = d.mp(member, d.guarded_inst(typed_subset, 'u', su))
            raw_subset = d.gen(d.disch(member, in_product), 'u')
            product_set = self.term_set(d, product, {'a': sa, 'b': sb})
            in_power = self.power_intro(d, product, 'g', product_set, sf, raw_subset)
            eligible = self.eligible(d, 'g', sf)
            rhs = d.conjunction(eligible, d.conjunction(in_power, function))
            characterized = self.function_member(d, FUNS, ('a', 'b'), 'g', (sa, sb))
            result = self.iff_apply(d, characterized, rhs, reverse=True)
            self.close(d, result, [sa, sb, function], ('a', 'b', 'g'))
        self.kit.prove('Lean:関数集合への所属導入', f'∀ a. ∀ b. ∀ g. {is_set("a")} → {is_set("b")} → {IS_FUNCTION}(a, b, g) → g ∈ {funs}', build)


    def representation_helper(self):
        raw = collect('φ¹(z)')
        separated = collect('z ∈ a ∧ φ¹(z)')
        def build(d):
            sa = d.assume(is_set('a'))
            characterized = d.assume('∀ z. (z ∈ a ↔ φ¹(z))')
            sep_set = d.mp(sa, d.inst(d.ax(SEPARATION, {'φ¹': ('φ¹(z)', 'z')}), 'a'))
            both = d.assume('z ∈ a ∧ φ¹(z)')
            forward = d.disch(both, d.conjunct(both, 'z ∈ a', 'φ¹(z)', side=1))
            phi = d.assume('φ¹(z)')
            at_z = d.inst(characterized, 'z')
            in_a = d.iff_mp(at_z, phi, 'z ∈ a', 'φ¹(z)', reverse=True)
            backward = d.disch(phi, d.conjunction(in_a, phi))
            same = d.gen(d.equivalent(forward, backward, 'z ∈ a ∧ φ¹(z)', 'φ¹(z)'), 'z')
            eq = d.mp(same, d.ax(COMP_EXT, {'φ¹': ('z ∈ a ∧ φ¹(z)', 'z'), 'ψ¹': ('φ¹(z)', 'z')}))
            raw_set = self.move(d, eq, separated, raw, is_set('p'), sep_set)
            raw_member = d.inst(self.comp_member(d, 'φ¹(z)', raw_set), 'z')
            raw_rhs = '(∃ i. z ∈ i) ∧ φ¹(z)'
            in_a = d.assume('z ∈ a')
            phi = d.iff_mp(at_z, in_a, 'z ∈ a', 'φ¹(z)')
            eligible = d.exists_intro('i', 'z ∈ i', 'a', in_a)
            in_raw = d.iff_mp(raw_member, d.conjunction(eligible, phi), f'z ∈ {raw}', raw_rhs, reverse=True)
            forward = d.disch(in_a, in_raw)
            in_raw = d.assume(f'z ∈ {raw}')
            both = d.iff_mp(raw_member, in_raw, f'z ∈ {raw}', raw_rhs)
            phi = d.conjunct(both, '(∃ i. z ∈ i)', 'φ¹(z)', side=1)
            in_a = d.iff_mp(at_z, phi, 'z ∈ a', 'φ¹(z)', reverse=True)
            backward = d.disch(in_raw, in_a)
            all_members = d.gen(d.equivalent(forward, backward, 'z ∈ a', f'z ∈ {raw}'), 'z')
            eq = d.inst_all(d.ax(EXTENSIONALITY), ('a', raw))
            for arg in (sa, raw_set, all_members): eq = d.mp(arg, eq)
            self.close(d, eq, [sa, characterized], ('a',))
        self.kit.prove('Lean:集合の内包項表示', f'∀ a. {is_set("a")} → (∀ z. (z ∈ a ↔ φ¹(z))) → a = {raw}', build)


    def successor(self):
        spec = next(s for s in EXPLICIT_FUNCTIONS if s.name == SUCCESSOR)
        body = self.definition(spec)
        applied = f'{SUCCESSOR}(a)'
        single = f'{SINGLETON}(a)'
        condition = '(z ∈ a ∨ z = a)'
        raw = collect(condition)
        def build_set(d):
            result = self.function_sethood(d, BINARY_UNION, ('a', single))
            result = self.defined_sethood(d, spec, body, result)
            d.gen(result, 'a')
        self.kit.prove(sethood_name(SUCCESSOR), f'∀ a. {is_set(applied)}', build_set)
        def build_rep(d):
            sa = d.assume(is_set('a'))
            ss = self.function_sethood(d, SINGLETON, ('a',))
            eligible_a = self.eligible(d, 'a', sa)
            union_member = self.function_member(d, BINARY_UNION, ('a', single), 'z', (sa, ss))
            union_rhs = f'z ∈ a ∨ z ∈ {single}'
            singleton_member = self.function_member(d, SINGLETON, ('a',), 'z')
            single_rhs = '(∃ i. z ∈ i) ∧ z = a'
            given = d.assume(f'z ∈ {body}')
            cases = d.iff_mp(union_member, given, f'z ∈ {body}', union_rhs)
            first_member = d.assume('z ∈ a')
            branch = d.rule('or_left', {'φ': 'z ∈ a', 'ψ': 'z = a'}, args=(first_member,))
            first = d.disch(first_member, branch)
            in_single = d.assume(f'z ∈ {single}')
            both = d.iff_mp(singleton_member, in_single, f'z ∈ {single}', single_rhs)
            eq = d.conjunct(both, '(∃ i. z ∈ i)', 'z = a', side=1)
            branch = d.rule('or_right', {'φ': 'z ∈ a', 'ψ': 'z = a'}, args=(eq,))
            second = d.disch(in_single, branch)
            phi = d.rule('or_elim', {'φ': 'z ∈ a', 'ψ': f'z ∈ {single}', 'χ': condition}, args=(first, second, cases))
            forward = d.disch(given, phi)
            given = d.assume(condition)
            first_member = d.assume('z ∈ a')
            branch = d.rule('or_left', {'φ': 'z ∈ a', 'ψ': f'z ∈ {single}'}, args=(first_member,))
            first = d.disch(first_member, branch)
            eq = d.assume('z = a')
            rev = self.symmetry(d, eq, 'z', 'a')
            ez = self.move(d, rev, 'a', 'z', '∃ i. p ∈ i', eligible_a)
            in_single = d.iff_mp(singleton_member, d.conjunction(ez, eq), f'z ∈ {single}', single_rhs, reverse=True)
            branch = d.rule('or_right', {'φ': 'z ∈ a', 'ψ': f'z ∈ {single}'}, args=(in_single,))
            second = d.disch(eq, branch)
            cases = d.rule('or_elim', {'φ': 'z ∈ a', 'ψ': 'z = a', 'χ': union_rhs}, args=(first, second, given))
            in_body = d.iff_mp(union_member, cases, f'z ∈ {body}', union_rhs, reverse=True)
            backward = d.disch(given, in_body)
            same = d.equivalent(forward, backward, f'z ∈ {body}', condition)
            same = self.defined_membership(d, spec, body, condition, same)
            all_members = d.gen(same, 'z')
            term_set = self.function_sethood(d, SUCCESSOR, ('a',))
            representation = d.inst(d.thm('Lean:集合の内包項表示', {'φ¹': (condition, 'z')}), applied)
            result = d.mp(all_members, d.mp(term_set, representation))
            d.gen(d.disch(sa, result), 'a')
        self.kit.prove('Lean:後続者の内包項表示', f'∀ a. {is_set("a")} → {applied} = {raw}', build_rep)
        rhs = f'(∃ i. z ∈ i) ∧ {condition}'
        def build_mem(d):
            sa = d.assume(is_set('a'))
            eq = d.mp(sa, d.inst(d.thm('Lean:後続者の内包項表示'), 'a'))
            term_set = self.function_sethood(d, SUCCESSOR, ('a',))
            raw_set = self.move(d, eq, applied, raw, is_set('p'), term_set)
            member = d.inst(self.comp_member(d, condition, raw_set), 'z')
            rev = self.symmetry(d, eq, applied, raw)
            member = self.move(d, rev, raw, applied, f'z ∈ p ↔ ({rhs})', member)
            d.gen(d.disch(sa, d.gen(member, 'z')), 'a')
        self.kit.prove(membership_theorem_name(SUCCESSOR), f'∀ a. {is_set("a")} → (∀ z. z ∈ {applied} ↔ ({rhs}))', build_mem)


    def omega(self):
        predicate = f'(∀ u. ({is_set("u")} → ({_is_inductive("u")} → $m ∈ u)))'
        spec = replace(next(s for s in SET_FUNCTIONS if s.name == OMEGA), member=predicate)
        body = self.definition(spec)
        condition = predicate.replace('$m', 'z')
        bound = 'd'
        bounded = f'z ∈ {bound} ∧ ({condition})'
        separated = collect(bounded)
        def build(d):
            infinity = d.ax(INFINITY)
            opened = d.assume_open(infinity, 'd')
            sd = self.part(d, opened, 0)
            rest = self.part(d, opened, 1)
            empty_in = self.part(d, rest, 0)
            closed = self.part(d, rest, 1)
            in_d = d.assume('c ∈ d')
            raw_succ = collect('w ∈ c ∨ w = c', 'w')
            raw_in = d.mp(in_d, d.inst(closed, 'c'))
            sc = self.set_of_member(d, 'c', 'd', in_d)
            eq = d.mp(sc, d.inst(d.thm('Lean:後続者の内包項表示'), 'c'))
            succ_c = f'{SUCCESSOR}(c)'
            rev = self.symmetry(d, eq, succ_c, raw_succ)
            succ_in = self.move(d, rev, raw_succ, succ_c, 'p ∈ d', raw_in)
            closed_named = d.gen(d.disch(in_d, succ_in), 'c')
            inductive = d.conjunction(empty_in, closed_named)
            sep_set = d.mp(sd, d.inst(d.ax(SEPARATION, {'φ¹': (condition, 'z')}), bound))
            at_z = d.inst(self.comp_member(d, bounded, sep_set), 'z')
            rhs = f'(∃ i. z ∈ i) ∧ ({bounded})'
            member = d.assume(f'z ∈ {separated}')
            both = d.iff_mp(at_z, member, f'z ∈ {separated}', rhs)
            selected = d.conjunct(both, '(∃ i. z ∈ i)', bounded, side=1)
            selected = d.conjunct(selected, 'z ∈ d', condition, side=1)
            forward = d.disch(member, selected)
            selected = d.assume(condition)
            in_d = d.mp(inductive, d.guarded_inst(selected, bound, sd))
            eligible = d.exists_intro('i', 'z ∈ i', bound, in_d)
            both = d.conjunction(eligible, d.conjunction(in_d, selected))
            member = d.iff_mp(at_z, both, f'z ∈ {separated}', rhs, reverse=True)
            backward = d.disch(selected, member)
            all_members = d.gen(d.equivalent(forward, backward, f'z ∈ {separated}', condition), 'z')
            rep = d.inst(d.thm('Lean:集合の内包項表示', {'φ¹': (condition, 'z')}), separated)
            eq = d.mp(all_members, d.mp(sep_set, rep))
            raw_set = self.move(d, eq, separated, body, is_set('p'), sep_set)
            named_set = self.defined_sethood(d, spec, body, raw_set)
            over_d = d.gen(d.disch(opened, named_set), 'd')
            d.exists_elim(infinity, over_d, is_set(OMEGA))
        self.kit.prove(sethood_name(OMEGA), is_set(OMEGA), build)
        self.raw_membership(spec, ())


    def russell(self):
        term = collect('¬(z ∈ z)')
        self_member = f'{term} ∈ {term}'
        rhs = f'(∃ i. {term} ∈ i) ∧ ¬({self_member})'
        def build(d):
            assumed_set = d.assume(is_set(term))
            eligible = self.eligible(d, term, assumed_set)
            member_iff = d.inst(self.comp_member(d, '¬(z ∈ z)', assumed_set), term)
            self_in = d.assume(self_member)
            both = d.iff_mp(member_iff, self_in, self_member, rhs)
            not_self = d.conjunct(both, f'(∃ i. {term} ∈ i)', f'¬({self_member})', side=1)
            bottom = d.rule('not_elim', {'φ': self_member}, args=(not_self, self_in))
            not_self = d.rule('not_intro', {'φ': self_member}, args=(d.disch(self_in, bottom),))
            self_in = d.iff_mp(member_iff, d.conjunction(eligible, not_self), self_member, rhs, reverse=True)
            bottom = d.rule('not_elim', {'φ': self_member}, args=(not_self, self_in))
            d.rule('not_intro', {'φ': is_set(term)}, args=(d.disch(assumed_set, bottom),))
        self.kit.prove('Lean:ラッセルの内包項は集合でない', f'¬({is_set(term)})', build)


    def remaining_vocabulary(self):
        self.omega()
        for spec in VOCABULARY:
            if spec.name in {EMPTY, PAIR, BIG_UNION, BINARY_UNION, SUBSET, POWERSET, SINGLETON, ORDERED_PAIR, INTERSECTION, DIFFERENCE, PRODUCT, RELATION, IS_FUNCTION, FUNS, SUCCESSOR, OMEGA}:
                continue
            if isinstance(spec, SetFunctionSpec):
                self.bounded_function(spec)
            elif isinstance(spec, PredicateSpec):
                self.guarded_predicate(spec)
            elif isinstance(spec, TermFunctionSpec):
                self._define_term_function(spec)
            else:
                raise ValueError(spec)
        self.russell()
