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
    ("ℚ", FunctionDefinitionInput, (), "ordFrac(ℤ)", r"\mathbb{Q}"),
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
    "Q0": ("有理数:局所化との一致", (), f"Car(ℚ) = Car({LOC_Z}) ∧ (AddOpr(ℚ) = AddOpr({LOC_Z}) ∧ Opr(ℚ) = Opr({LOC_Z}))"),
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

TWO_Z = "add(ℤ, unit(ℤ), unit(ℤ))"
TWO_Q = "add(ℚ, unit(ℚ), unit(ℚ))"
AB_Z = ABCD_Z[:2]
POS_B = "lt(ℤ, zero(ℤ), b)"
SQUARE_TWO = f"op(ℤ, a, a) = op(ℤ, {TWO_Z}, op(ℤ, b, b))"
SQRT_Q = f"∃ q. (q ∈ Car(ℚ) ∧ op(ℚ, q, q) = {TWO_Q})"
DIFF_Z = "add(ℤ, a, neg(ℤ, b))"
NEW_NUMERATOR = f"add(ℤ, b, neg(ℤ, {DIFF_Z}))"
SOLUTION = f"∃ a. (a ∈ Car(ℤ) ∧ {SQUARE_TWO})"
DENOMINATORS = f"({{|}} b. (b ∈ Car(ℤ) ∧ ({POS_B} ∧ {SOLUTION})))"
STATEMENTS.update({
    "QinvLoc": ("有理数:局所化での類の逆元", AB_BOTH_NZ,
                f"IsInvertible({LOC_Z}, {qcls('a', 'b')}) ∧ inv({LOC_Z}, {qcls('a', 'b')}) = {qcls('b', 'a')}"),
    "Qdecomp": ("有理数:成分表示の商と分母の可逆性", AB_NZ,
                f"{qcls('a', 'b')} = op(ℚ, ev(ιℚ, a), inv(ℚ, ev(ιℚ, b))) ∧ IsInvertible(ℚ, ev(ιℚ, b))"),
    "QO1": ("有理数の大小:順序の成分", (), "OrdRel(ℚ) = FracOrd(ℤ)"),
    "QO2": ("有理数の大小:成分表示", ABCD_NZ,
             f"(le(ℚ, {qcls('a', 'b')}, {qcls('c', 'd')}) ↔ "
             "le(ℤ, zero(ℤ), op(ℤ, add(ℤ, op(ℤ, c, b), neg(ℤ, op(ℤ, a, d))), op(ℤ, b, d))))"),
    "QO3": ("有理数の大小:正の分母での大小", (*ABCD_Z, POS_B, "lt(ℤ, zero(ℤ), d)"),
             f"(le(ℚ, {qcls('a', 'b')}, {qcls('c', 'd')}) ↔ le(ℤ, op(ℤ, a, d), op(ℤ, c, b)))"),
    "QO4": ("有理数:正の分母による表示", ("z ∈ Car(ℚ)",),
             f"(∃ a. ∃ b. (a ∈ Car(ℤ) ∧ (b ∈ Car(ℤ) ∧ ({POS_B} ∧ z = {qcls('a', 'b')}))))"),
    "QO5": ("有理数:順序体である", (), "IsOrderedField(ℚ)"),
    "QO6": ("有理数の大小:埋め込みは大小を保ち反映する", ("x ∈ Car(ℤ)", "y ∈ Car(ℤ)"),
             "(le(ℤ, x, y) ↔ le(ℚ, ev(ιℚ, x), ev(ιℚ, y)))"),
    "QO7": ("有理数:稠密である", (), "IsDense(ℚ)"),
    "QO8": ("有理数:環内自然数は自然数の像", (), "NatIn(ℚ) = Image(ιℚ ∘ ιℤ, ω)"),
    "QO9": ("有理数:アルキメデス的", (), "IsArchimedean(ℚ)"),
    "QO10": ("有理数:二乗して二になる有理数は無い", (), f"¬({SQRT_Q})"),
    "QO11": ("有理数:上限性質を持たない", (), "¬(HasLubProperty(ℚ))"),
    "QO12": ("有理数:完備順序体ではない", (), "¬(IsCompleteOrderedField(ℚ))"),
    "QO13": ("有理数:上に有界の言い換え", (),
             "(IsBoundedAbove(A, ℚ) ↔ (A ⊂ Car(ℚ) ∧ (∃ r. (r ∈ Car(ℚ) ∧ (∀ a. (a ∈ A → le(ℚ, a, r)))))))"),
    "QO14": ("有理数:絶対値の成分表示", AB_NZ,
              f"abs(ℚ, {qcls('a', 'b')}) = {qcls('abs(ℤ, a)', 'abs(ℤ, b)')}"),
    "QO15": ("有理数:埋め込みは絶対値を保つ", ("x ∈ Car(ℤ)",), "abs(ℚ, ev(ιℚ, x)) = ev(ιℚ, abs(ℤ, x))"),
    "QOa": ("整数:正の整数の平方の二倍となる平方は無い", (*AB_Z, POS_B, SQUARE_TWO), "⊥"),
    "QOlarge": ("有理数:どの元より大きい環内自然数がある", ("z ∈ Car(ℚ)",),
                "∃ n. (n ∈ NatIn(ℚ) ∧ lt(ℚ, z, n))"),
    "QOlargeRep": ("有理数:正の分母の商を超える自然数", (*AB_Z, POS_B),
                   f"∃ n. (n ∈ NatIn(ℤ) ∧ lt(ℚ, {qcls('a', 'b')}, ev(ιℚ, n)))"),
    "QOnatImage": ("有理数:埋め込みは環内自然数を保つ", ("n ∈ NatIn(ℤ)",), "ev(ιℚ, n) ∈ NatIn(ℚ)"),
    "QOabsInv": ("有理数:逆元の絶対値", ("x ∈ Car(ℚ)", "¬(x = zero(ℚ))"),
                 "abs(ℚ, inv(ℚ, x)) = inv(ℚ, abs(ℚ, x))"),
    "QOabsNZ": ("整数:絶対値は非零性を保つ", ("b ∈ Car(ℤ)", "¬(b = zero(ℤ))"),
                "¬(abs(ℤ, b) = zero(ℤ))"),
    "QOb": ("整数:平方が二倍になる正の分子の範囲",
             (*AB_Z, "lt(ℤ, zero(ℤ), a)", POS_B, SQUARE_TWO),
             f"lt(ℤ, b, a) ∧ lt(ℤ, a, op(ℤ, {TWO_Z}, b))"),
    "QOc": ("整数:平方の二倍の降下の恒等式", (*AB_Z, SQUARE_TWO),
             f"op(ℤ, {NEW_NUMERATOR}, {NEW_NUMERATOR}) = op(ℤ, {TWO_Z}, op(ℤ, {DIFF_Z}, {DIFF_Z}))"),
    "QOd": ("整数:平方の二倍の分母に最小元は無い", (f"IsLeast(b, {DENOMINATORS}, ℤ)",), "⊥"),
    "QOdenSet": ("整数:平方の二倍の正の分母の集合性", (), f"IsSet({DENOMINATORS})"),
    "QOdenMem": ("整数:平方の二倍の正の分母の所属", (),
                 f"(b ∈ {DENOMINATORS} ↔ (b ∈ Car(ℤ) ∧ ({POS_B} ∧ {SOLUTION})))"),
    "QOdenBound": ("整数:平方の二倍の正の分母は下に有界", (), f"IsBoundedBelow({DENOMINATORS}, ℤ)"),
    "QOabsSquare": ("整数:平方の二倍の分子を正に取る", (*AB_Z, POS_B, SQUARE_TWO),
                    f"lt(ℤ, zero(ℤ), abs(ℤ, a)) ∧ op(ℤ, abs(ℤ, a), abs(ℤ, a)) = op(ℤ, {TWO_Z}, op(ℤ, b, b))"),
    "QOsqAdd": ("整数:和の平方の展開", ("x ∈ Car(ℤ)", "y ∈ Car(ℤ)"),
                "op(ℤ, add(ℤ, x, y), add(ℤ, x, y)) = "
                "add(ℤ, add(ℤ, op(ℤ, x, x), op(ℤ, x, y)), add(ℤ, op(ℤ, x, y), op(ℤ, y, y)))"),
    "QOshuffle": ("整数:四項の和の入れ替え", ABCD_Z,
                  "add(ℤ, add(ℤ, a, b), add(ℤ, c, d)) = add(ℤ, add(ℤ, a, c), add(ℤ, b, d))"),
    "QOsqPair": ("整数:和と差の平方の和", ("x ∈ Car(ℤ)", "y ∈ Car(ℤ)"),
                 "add(ℤ, op(ℤ, add(ℤ, x, y), add(ℤ, x, y)), op(ℤ, add(ℤ, x, neg(ℤ, y)), add(ℤ, x, neg(ℤ, y)))) = "
                 f"add(ℤ, op(ℤ, {TWO_Z}, op(ℤ, x, x)), op(ℤ, {TWO_Z}, op(ℤ, y, y)))"),
    "QOtwice": ("整数:二倍は同じ元の和", ("x ∈ Car(ℤ)",), f"op(ℤ, {TWO_Z}, x) = add(ℤ, x, x)"),
    "QOtwo": ("有理数:二の成分表示", (), f"{TWO_Q} = {qcls(TWO_Z, 'unit(ℤ)')}"),
    "QOclear": ("有理数:平方が二なら分母を払った平方の等式", (
        *AB_Z, POS_B, f"op(ℚ, {qcls('a', 'b')}, {qcls('a', 'b')}) = {TWO_Q}",
    ), SQUARE_TWO),
})

# The order embedding of ℚ into an arbitrary ordered field F.
ORDER_Q = ("(∀ x. ∀ y. (x ∈ Car(ℚ) → (y ∈ Car(ℚ) → "
           "(le(ℚ, x, y) ↔ le(F, ev(g, x), ev(g, y))))))")
FIELD_HOM = ("IsOrderedField(F)", "IsRingHom(g, ℚ, F)")
FRACTION = ("∃ a. ∃ b. (a ∈ Car(ℤ) ∧ (b ∈ Car(ℤ) ∧ "
            "(lt(ℤ, zero(ℤ), b) ∧ op(ℚ, z, ev(ιℚ, b)) = ev(ιℚ, a))))")
CLEARED = ("IsOrderedRing(R)", "x ∈ Car(R)", "y ∈ Car(R)", "p ∈ Car(R)", "q ∈ Car(R)",
           "lt(R, zero(R), p)", "lt(R, zero(R), q)", "op(R, x, p) = s", "op(R, y, q) = t")
STATEMENTS.update({
    "QHa": ("有理数:正の分母を払った表示", ("z ∈ Car(ℚ)",), FRACTION),
    "QHb": ("順序環:正の分母を払った大小の比較", CLEARED,
            "(le(R, x, y) ↔ le(R, op(R, s, q), op(R, t, p)))"),
    "QHc": ("有理数から順序体へ:分数表示での大小の一致",
            (*FIELD_HOM, "x ∈ Car(ℚ)", "y ∈ Car(ℚ)", *ABCD_Z, POS_B, "lt(ℤ, zero(ℤ), d)",
             "op(ℚ, x, ev(ιℚ, b)) = ev(ιℚ, a)", "op(ℚ, y, ev(ιℚ, d)) = ev(ιℚ, c)"),
            "(le(ℚ, x, y) ↔ le(F, ev(g, x), ev(g, y)))"),
    "QH1": ("有理数から順序体へ:環準同型は大小を保ち反映する", FIELD_HOM, ORDER_Q),
    "QH2": ("有理数から順序体へ:環準同型は単射", FIELD_HOM, "IsInjection(g, Car(ℚ), Car(F))"),
    "QH3": ("有理数から順序体へ:順序を保つ単射環準同型の存在", ("IsOrderedField(F)",),
            "(∃ g. (IsRingHom(g, ℚ, F) ∧ (IsInjection(g, Car(ℚ), Car(F)) ∧ "
            f"{ORDER_Q})))"),
})


THEOREM_NAMES = tuple(name for name, _, _ in STATEMENTS.values())
