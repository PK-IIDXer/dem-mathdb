"""Definitions and statement signatures for the public rationals package."""

from dem.types import FunctionDefinitionInput


Z = "ℤ"
Q_REL = "LocRel(ℤ, NonZero(ℤ))"
Q_PAIRS = "Car(ℤ) × NonZero(ℤ)"
Q = "ℚ"
IOTA_Q = "ιℚ"
IOTA_Z = "ιℤ"
LOC_Z = "Loc(ℤ, NonZero(ℤ))"
ABCD_Z = ("a ∈ Car(ℤ)", "b ∈ Car(ℤ)", "c ∈ Car(ℤ)", "d ∈ Car(ℤ)")
ABCD_NZ = (*ABCD_Z, "¬(b = zero(ℤ))", "¬(d = zero(ℤ))")
AB_NZ = ("a ∈ Car(ℤ)", "b ∈ Car(ℤ)", "¬(b = zero(ℤ))")
AB_BOTH_NZ = ("a ∈ Car(ℤ)", "b ∈ Car(ℤ)", "¬(a = zero(ℤ))", "¬(b = zero(ℤ))")


def qcls(a, b):
    return f"EqClass({Q_REL}, ⟨,⟩({a}, {b}))"


RATIONAL_DEFINITIONS = (
    ("ℚ", FunctionDefinitionInput, (), "Frac(ℤ)", r"\mathbb{Q}"),
    ("ιℚ", FunctionDefinitionInput, (), "LocMap(ℤ, NonZero(ℤ))", r"\iota_{\mathbb{Q}}"),
)

NONZERO_INV_Z = "(∀ x. (x ∈ Car(ℤ) → (¬(x = zero(ℤ)) → IsInvertible(T, ev(f, x)))))"
QUOTIENT_SURJ_F = (
    "(∀ y. (y ∈ Car(F) → (∃ a. ∃ b. (a ∈ Car(ℤ) ∧ (b ∈ Car(ℤ) ∧ "
    "(¬(b = zero(ℤ)) ∧ y = op(F, ev(f, a), inv(F, ev(f, b)))))))))"
)

STATEMENTS = {
    # Natural-number order/cancellation helpers and integral domain property of ℤ
    "ZD1": (
        "自然数:差による順序の三分律",
        ("n ∈ ω", "m ∈ ω"),
        "n = m ∨ ((∃ p. (p ∈ ω ∧ n = m + succ(p))) ∨ (∃ p. (p ∈ ω ∧ m = n + succ(p))))",
    ),
    "ZD2a": (
        "自然数:後続との積で真に大きい差は矛盾",
        ("p ∈ ω", "c ∈ ω", "d ∈ ω", "q ∈ ω", "c = d + succ(q)", "succ(p) · c = succ(p) · d"),
        "⊥",
    ),
    "ZD2": (
        "自然数:後続との積の消去律",
        ("p ∈ ω", "c ∈ ω", "d ∈ ω", "succ(p) · c = succ(p) · d"),
        "c = d",
    ),
    "ZD3a": (
        "整数:正の差をもつ対との積が零なら他方が零",
        ("a ∈ ω", "b ∈ ω", "c ∈ ω", "d ∈ ω", "p ∈ ω", "a = b + succ(p)",
         "(a · c) + (b · d) = (a · d) + (b · c)"),
        "c = d",
    ),
    "ZD3b": (
        "整数:成分表示での零因子の不在",
        ("a ∈ ω", "b ∈ ω", "c ∈ ω", "d ∈ ω",
         "op(ℤ, EqClass(GrRel(mag(ω, Add)), ⟨,⟩(a, b)), EqClass(GrRel(mag(ω, Add)), ⟨,⟩(c, d))) = zero(ℤ)"),
        "EqClass(GrRel(mag(ω, Add)), ⟨,⟩(a, b)) = zero(ℤ) ∨ EqClass(GrRel(mag(ω, Add)), ⟨,⟩(c, d)) = zero(ℤ)",
    ),
    "ZD3": (
        "整数:零因子が無い",
        ("x ∈ Car(ℤ)", "y ∈ Car(ℤ)", "op(ℤ, x, y) = zero(ℤ)"),
        "x = zero(ℤ) ∨ y = zero(ℤ)",
    ),
    "ZD4": ("整数:整域である", (), "IsIntegralDomain(ℤ)"),
    "ZD5": (
        "整数:非零元の乗法消去律",
        ("x ∈ Car(ℤ)", "¬(x = zero(ℤ))", "y ∈ Car(ℤ)", "z ∈ Car(ℤ)", "op(ℤ, x, y) = op(ℤ, x, z)"),
        "y = z",
    ),
    "ZD6a": (
        "自然数:後続どうしの積が一なら零の後続",
        ("p ∈ ω", "q ∈ ω", "succ(p) · succ(q) = 1"),
        "p = 0",
    ),
    "ZD6b1": (
        "整数:正の差をもつ単数の自然数等式",
        ("a ∈ ω", "b ∈ ω", "c ∈ ω", "d ∈ ω", "p ∈ ω", "a = b + succ(p)",
         "((a · c) + (b · d)) + 0 = 1 + ((a · d) + (b · c))"),
        "succ(p) · c = 1 + (succ(p) · d)",
    ),
    "ZD6b2": (
        "自然数:後続の倍数の差が一なら零の後続",
        ("p ∈ ω", "c ∈ ω", "d ∈ ω", "succ(p) · c = 1 + (succ(p) · d)"),
        "p = 0",
    ),
    "ZD6b": (
        "整数:正の差をもつ単数は単位元",
        ("a ∈ ω", "b ∈ ω", "c ∈ ω", "d ∈ ω", "p ∈ ω", "a = b + succ(p)",
         "((a · c) + (b · d)) + 0 = 1 + ((a · d) + (b · c))"),
        "EqClass(GrRel(mag(ω, Add)), ⟨,⟩(a, b)) = unit(ℤ)",
    ),
    "ZD6c": (
        "整数:成分表示での単数の特徴づけ",
        ("a ∈ ω", "b ∈ ω", "c ∈ ω", "d ∈ ω",
         "op(ℤ, EqClass(GrRel(mag(ω, Add)), ⟨,⟩(a, b)), EqClass(GrRel(mag(ω, Add)), ⟨,⟩(c, d))) = unit(ℤ)"),
        "EqClass(GrRel(mag(ω, Add)), ⟨,⟩(a, b)) = unit(ℤ) ∨ EqClass(GrRel(mag(ω, Add)), ⟨,⟩(a, b)) = neg(ℤ, unit(ℤ))",
    ),
    "ZD6": (
        "整数:単数は一と負の一のみ",
        ("x ∈ Car(ℤ)",),
        "(IsInvertible(ℤ, x) ↔ (x = unit(ℤ) ∨ x = neg(ℤ, unit(ℤ))))",
    ),
    "ZD7": ("整数:体ではない", (), "¬(IsField(ℤ))"),

    # Rational field structure
    "Q0": ("有理数:局所化との一致", (), f"{Q} = {LOC_Z}"),
    "Q1": ("有理数:台", (), f"Car({Q}) = Quot({Q_PAIRS}, {Q_REL})"),
    "Q2": (
        "有理数:所属",
        (),
        f"(z ∈ Car({Q}) ↔ (∃ a. ∃ b. (a ∈ Car(ℤ) ∧ (b ∈ Car(ℤ) ∧ (¬(b = zero(ℤ)) ∧ z = {qcls('a', 'b')})))))",
    ),
    "Q3": (
        "有理数:類が等しい条件",
        ABCD_NZ,
        f"({qcls('a', 'b')} = {qcls('c', 'd')} ↔ op(ℤ, a, d) = op(ℤ, c, b))",
    ),
    "Q4": (
        "有理数:和",
        ABCD_NZ,
        f"add({Q}, {qcls('a', 'b')}, {qcls('c', 'd')}) = {qcls('add(ℤ, op(ℤ, a, d), op(ℤ, c, b))', 'op(ℤ, b, d)')}",
    ),
    "Q5": (
        "有理数:積",
        ABCD_NZ,
        f"op({Q}, {qcls('a', 'b')}, {qcls('c', 'd')}) = {qcls('op(ℤ, a, c)', 'op(ℤ, b, d)')}",
    ),
    "Q6": ("有理数:零元", (), f"zero({Q}) = {qcls('zero(ℤ)', 'unit(ℤ)')}"),
    "Q7": ("有理数:単位元", (), f"unit({Q}) = {qcls('unit(ℤ)', 'unit(ℤ)')}"),
    "Q8": (
        "有理数:加法の逆元",
        AB_NZ,
        f"neg({Q}, {qcls('a', 'b')}) = {qcls('neg(ℤ, a)', 'b')}",
    ),
    "Q9": (
        "有理数:乗法の逆元",
        AB_BOTH_NZ,
        f"inv({Q}, {qcls('a', 'b')}) = {qcls('b', 'a')}",
    ),
    "Q10": ("有理数:体である", (), f"IsField({Q})"),

    # Embeddings and non-inclusion probes
    "QE1": ("有理数:埋め込みの値", ("x ∈ Car(ℤ)",), f"ev({IOTA_Q}, x) = {qcls('x', 'unit(ℤ)')}"),
    "QE2": ("有理数:埋め込みは環準同型", (), f"IsRingHom({IOTA_Q}, {Z}, {Q})"),
    "QE3": ("有理数:埋め込みは単射", (), f"IsInjection({IOTA_Q}, Car({Z}), Car({Q}))"),
    "QE4": (
        "有理数:元は埋め込みの値の商",
        (f"z ∈ Car({Q})",),
        f"(∃ a. ∃ b. (a ∈ Car(ℤ) ∧ (b ∈ Car(ℤ) ∧ (¬(b = zero(ℤ)) ∧ z = op({Q}, ev({IOTA_Q}, a), inv({Q}, ev({IOTA_Q}, b)))))))",
    ),
    "QE5": ("有理数:自然数の埋め込みは単射", (), f"IsInjection({IOTA_Q} ∘ {IOTA_Z}, ω, Car({Q}))"),
    "QE6a": (
        "有理数:自然数の埋め込みは加法のモノイド準同型",
        (),
        f"IsMonoidHom({IOTA_Q} ∘ {IOTA_Z}, mag(ω, Add), mag(Car({Q}), AddOpr({Q})))",
    ),
    "QE6b": (
        "有理数:自然数の埋め込みは乗法のモノイド準同型",
        (),
        f"IsMonoidHom({IOTA_Q} ∘ {IOTA_Z}, mag(ω, Mul), {Q})",
    ),
    "QE7": ("有理数:整数の集合は有理数の集合に含まれない", (), f"¬(Car({Z}) ⊂ Car({Q}))"),
    "QE8": ("有理数:自然数の集合は有理数の集合に含まれない", (), f"¬(ω ⊂ Car({Q}))"),

    # Universal properties and uniqueness
    "QU1": (
        "有理数:局所化としての普遍性",
        ("IsRing(T)", "IsRingHom(f, ℤ, T)", NONZERO_INV_Z),
        f"(∃! g. (IsRingHom(g, {Q}, T) ∧ (∀ x. (x ∈ Car(ℤ) → ev(g, ev({IOTA_Q}, x)) = ev(f, x)))))",
    ),
    "QU2": (
        "有理数:体への単射環準同型の延長",
        ("IsField(F)", "IsRingHom(f, ℤ, F)", "IsInjection(f, Car(ℤ), Car(F))"),
        f"(∃! g. (IsRingHom(g, {Q}, F) ∧ (∀ x. (x ∈ Car(ℤ) → ev(g, ev({IOTA_Q}, x)) = ev(f, x)))))",
    ),
    "QU3a": (
        "整数:自然数の埋め込み上での環準同型の一致",
        ("IsRing(T)", "IsRingHom(f, ℤ, T)", "IsRingHom(k, ℤ, T)"),
        "(∀ n. (n ∈ ω → ev(f, ev(ιℤ, n)) = ev(k, ev(ιℤ, n))))",
    ),
    "QU3b": (
        "整数:環準同型の一意性",
        ("IsRing(T)", "IsRingHom(f, ℤ, T)", "IsRingHom(k, ℤ, T)"),
        "(∀ x. (x ∈ Car(ℤ) → ev(f, x) = ev(k, x)))",
    ),
    "QU3": (
        "有理数:環準同型の一意性",
        ("IsRing(T)", f"IsRingHom(g, {Q}, T)", f"IsRingHom(h, {Q}, T)"),
        "g = h",
    ),
    "QU4a": (
        "有理数:商の表示をもつ体への延長は全射",
        ("IsField(F)", "IsRingHom(f, ℤ, F)", "IsInjection(f, Car(ℤ), Car(F))",
         QUOTIENT_SURJ_F, f"IsRingHom(g, {Q}, F)",
         f"(∀ x. (x ∈ Car(ℤ) → ev(g, ev({IOTA_Q}, x)) = ev(f, x)))"),
        f"IsSurjection(g, Car({Q}), Car(F))",
    ),
    "QU4": (
        "有理数:商の表示をもつ体との同型の一意存在",
        ("IsField(F)", "IsRingHom(f, ℤ, F)", "IsInjection(f, Car(ℤ), Car(F))", QUOTIENT_SURJ_F),
        f"(∃! g. (IsRingIso(g, {Q}, F) ∧ (∀ x. (x ∈ Car(ℤ) → ev(g, ev({IOTA_Q}, x)) = ev(f, x)))))",
    ),
}

THEOREM_NAMES = tuple(name for name, _, _ in STATEMENTS.values())
