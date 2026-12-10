"""Definitions and statements for integral domains, fields, localizations, and fraction fields."""

from dem.types import FunctionDefinitionInput, PredicateDefinitionInput

NO_ZERO_DIV = (
    "(∀ x. ∀ y. (x ∈ Car(R) → (y ∈ Car(R) → "
    "(op(R, x, y) = zero(R) → (x = zero(R) ∨ y = zero(R))))))"
)
LEFT_CANCEL_R = (
    "(∀ a. ∀ x. ∀ y. (a ∈ Car(R) → (¬(a = zero(R)) → "
    "(x ∈ Car(R) → (y ∈ Car(R) → (op(R, a, x) = op(R, a, y) → x = y))))))"
)
NONZERO_INV = "(∀ x. (x ∈ Car(F) → (¬(x = zero(F)) → IsInvertible(F, x))))"
NONZERO_RIGHT_INV = (
    "(∀ x. (x ∈ Car(F) → (¬(x = zero(F)) → (∃ y. (y ∈ Car(F) ∧ op(F, x, y) = unit(F))))))"
)
MULT_CLOSED = "(∀ x. ∀ y. (x ∈ S → (y ∈ S → op(R, x, y) ∈ S)))"
LOC_WITNESS = "(∃ u. (u ∈ S ∧ op(R, op(R, a, t), u) = op(R, op(R, b, s), u)))"
LOC_PAIRS = "Car(R) × S"
LOC_REL = "LocRel(R, S)"
LOC_ADD = "LocAdd(R, S)"
LOC_MUL = "LocMul(R, S)"
LOC = "Loc(R, S)"
LOC_MAP = "LocMap(R, S)"
NZ = "NonZero(R)"
FRAC = "Frac(R)"
FRAC_MAP = "LocMap(R, NonZero(R))"
ZERO_RING = "ringStr({}(a), {}(⟨,⟩(⟨,⟩(a, a), a)), {}(⟨,⟩(⟨,⟩(a, a), a)))"
PRINCIPAL_IDEAL = "({|} y. (∃ r. (r ∈ Car(R) ∧ y = op(R, x, r))))"
QUAD_AS_BT = "⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t))"
AS_BT = ("a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S")
COMM_SUB = ("IsCommRing(R)", "IsMultSubset(S, R)")
LOC_UNIV_PREM = (
    "IsCommRing(R)",
    "IsMultSubset(S, R)",
    "IsRing(T)",
    "IsRingHom(f, R, T)",
    "(∀ s. (s ∈ S → IsInvertible(T, ev(f, s))))",
)


def loc_class(a, s, ring="R", subset="S"):
    return f"EqClass(LocRel({ring}, {subset}), ⟨,⟩({a}, {s}))"


def loc_add_value(pair_var, out_var):
    return (
        f"(∃ a. ∃ s. ∃ b. ∃ t. (a ∈ Car(R) ∧ (s ∈ S ∧ (b ∈ Car(R) ∧ (t ∈ S ∧ "
        f"({pair_var} = ⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t)) ∧ "
        f"{out_var} = ⟨,⟩(add(R, op(R, a, t), op(R, b, s)), op(R, s, t))))))))"
    )


def loc_mul_value(pair_var, out_var):
    return (
        f"(∃ a. ∃ s. ∃ b. ∃ t. (a ∈ Car(R) ∧ (s ∈ S ∧ (b ∈ Car(R) ∧ (t ∈ S ∧ "
        f"({pair_var} = ⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t)) ∧ "
        f"{out_var} = ⟨,⟩(op(R, a, b), op(R, s, t))))))))"
    )


def loc_desc_value(pair_var, out_var):
    return (
        f"(∃ a. ∃ s. (a ∈ Car(R) ∧ (s ∈ S ∧ "
        f"({pair_var} = ⟨,⟩(a, s) ∧ {out_var} = op(T, ev(f, a), inv(T, ev(f, s)))))))"
    )


LOC_ADD_GRAPH = (
    f"{{|}} q. (∃ x. ∃ y. (x ∈ ({LOC_PAIRS}) × ({LOC_PAIRS}) ∧ "
    f"(y ∈ {LOC_PAIRS} ∧ ({loc_add_value('x', 'y')} ∧ q = ⟨,⟩(x, y)))))"
)
LOC_MUL_GRAPH = (
    f"{{|}} q. (∃ x. ∃ y. (x ∈ ({LOC_PAIRS}) × ({LOC_PAIRS}) ∧ "
    f"(y ∈ {LOC_PAIRS} ∧ ({loc_mul_value('x', 'y')} ∧ q = ⟨,⟩(x, y)))))"
)
LOC_MAP_GRAPH = (
    f"{{|}} q. (∃ x. ∃ y. (x ∈ Car(R) ∧ (y ∈ Car({LOC}) ∧ "
    f"(y = {loc_class('x', 'unit(R)')} ∧ q = ⟨,⟩(x, y)))))"
)
LOC_DESC_GRAPH = (
    f"{{|}} q. (∃ x. ∃ y. (x ∈ {LOC_PAIRS} ∧ (y ∈ Car(T) ∧ "
    f"({loc_desc_value('x', 'y')} ∧ q = ⟨,⟩(x, y)))))"
)

DEFINITIONS = (
    ("IsIntegralDomain", PredicateDefinitionInput, ("R",),
     f"IsCommRing(R) ∧ (¬(zero(R) = unit(R)) ∧ {NO_ZERO_DIV})",
     r"#1 \mathrel{\mathsf{IsIntegralDomain}}"),
    ("IsField", PredicateDefinitionInput, ("F",),
     f"IsCommRing(F) ∧ (¬(zero(F) = unit(F)) ∧ {NONZERO_INV})",
     r"#1 \mathrel{\mathsf{IsField}}"),
    ("IsMultSubset", PredicateDefinitionInput, ("S", "R"),
     f"IsSet(S) ∧ (S ⊂ Car(R) ∧ (unit(R) ∈ S ∧ {MULT_CLOSED}))",
     r"#1 \mathrel{\mathsf{IsMultSubsetOf}} #2"),
    ("LocRel", FunctionDefinitionInput, ("R", "S"),
     "{|} q. (∃ a. ∃ s. ∃ b. ∃ t. (a ∈ Car(R) ∧ (s ∈ S ∧ (b ∈ Car(R) ∧ (t ∈ S ∧ "
     f"({LOC_WITNESS} ∧ q = ⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t))))))))",
     r"{\approx}_{#1, #2}"),
    ("LocAdd", FunctionDefinitionInput, ("R", "S"),
     "{|} q. (∃ a. ∃ s. ∃ b. ∃ t. (a ∈ Car(R) ∧ (s ∈ S ∧ (b ∈ Car(R) ∧ (t ∈ S ∧ "
     "q = ⟨,⟩(⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t)), ⟨,⟩(add(R, op(R, a, t), op(R, b, s)), op(R, s, t))))))))",
     r"\mathrm{add}_{#1, #2}"),
    ("LocMul", FunctionDefinitionInput, ("R", "S"),
     "{|} q. (∃ a. ∃ s. ∃ b. ∃ t. (a ∈ Car(R) ∧ (s ∈ S ∧ (b ∈ Car(R) ∧ (t ∈ S ∧ "
     "q = ⟨,⟩(⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t)), ⟨,⟩(op(R, a, b), op(R, s, t))))))))",
     r"\mathrm{mul}_{#1, #2}"),
    ("Loc", FunctionDefinitionInput, ("R", "S"),
     f"ringStr(Quot({LOC_PAIRS}, {LOC_REL}), QuotOp({LOC_ADD}, {LOC_PAIRS}, {LOC_REL}), "
     f"QuotOp({LOC_MUL}, {LOC_PAIRS}, {LOC_REL}))",
     r"#2^{-1} #1"),
    ("LocMap", FunctionDefinitionInput, ("R", "S"),
     f"{{|}} q. (∃ x. (x ∈ Car(R) ∧ q = ⟨,⟩(x, EqClass({LOC_REL}, ⟨,⟩(x, unit(R))))))",
     r"\iota_{#1, #2}"),
    ("NonZero", FunctionDefinitionInput, ("R",),
     "{|} x. (x ∈ Car(R) ∧ ¬(x = zero(R)))",
     r"\left\|#1\right\|^{\neq 0_{#1}}"),
    ("Frac", FunctionDefinitionInput, ("R",),
     "Loc(R, NonZero(R))",
     r"\operatorname{Frac}\left(#1\right)"),
)

STATEMENTS = {
    # Ring homomorphism inverses and auxiliary monoid commutation
    "RH12": ("環準同型:可逆元を保つ",
             ("IsRing(R)", "IsRing(S)", "IsRingHom(f, R, S)", "x ∈ Car(R)", "IsInvertible(R, x)"),
             "IsInvertible(S, ev(f, x))"),
    "RH13": ("環準同型:可逆元の逆元を保つ",
             ("IsRing(R)", "IsRing(S)", "IsRingHom(f, R, S)", "x ∈ Car(R)", "IsInvertible(R, x)"),
             "ev(f, inv(R, x)) = inv(S, ev(f, x))"),
    "CRm": ("可換環:乗法は可換モノイド",
            ("IsCommRing(R)",),
            "IsCommMonoid(R)"),
    "MC1": ("モノイド:可逆元と可換なら逆元とも可換",
            ("IsMonoid(T)", "x ∈ Car(T)", "IsInvertible(T, y)", "op(T, x, y) = op(T, y, x)"),
            "op(T, x, inv(T, y)) = op(T, inv(T, y), x)"),
    "MC2": ("モノイド:可換な可逆元の積の逆元",
            ("IsMonoid(T)", "IsInvertible(T, x)", "IsInvertible(T, y)", "op(T, x, y) = op(T, y, x)"),
            "inv(T, op(T, x, y)) = op(T, inv(T, x), inv(T, y))"),
    "MC3": ("モノイド:右からの可逆元の消去",
            ("IsMonoid(T)", "x ∈ Car(T)", "y ∈ Car(T)", "IsInvertible(T, z)", "op(T, x, z) = op(T, y, z)"),
            "x = y"),

    # Integral domains
    "DM1": ("整域:可換環である", ("IsIntegralDomain(R)",), "IsCommRing(R)"),
    "DM2": ("整域:零元と単位元は異なる", ("IsIntegralDomain(R)",), "¬(zero(R) = unit(R))"),
    "DM3": ("整域:零因子が無い",
            ("IsIntegralDomain(R)", "x ∈ Car(R)", "y ∈ Car(R)", "op(R, x, y) = zero(R)"),
            "x = zero(R) ∨ y = zero(R)"),
    "DM4": ("整域:非零元の積は非零",
            ("IsIntegralDomain(R)", "x ∈ Car(R)", "y ∈ Car(R)", "¬(x = zero(R))", "¬(y = zero(R))"),
            "¬(op(R, x, y) = zero(R))"),
    "DM5": ("整域:導入", ("IsCommRing(R)", "¬(zero(R) = unit(R))", NO_ZERO_DIV), "IsIntegralDomain(R)"),
    "DM6": ("整域:左消去律",
            ("IsIntegralDomain(R)", "a ∈ Car(R)", "¬(a = zero(R))", "x ∈ Car(R)", "y ∈ Car(R)",
             "op(R, a, x) = op(R, a, y)"),
            "x = y"),
    "DM7": ("整域:右消去律",
            ("IsIntegralDomain(R)", "a ∈ Car(R)", "¬(a = zero(R))", "x ∈ Car(R)", "y ∈ Car(R)",
             "op(R, x, a) = op(R, y, a)"),
            "x = y"),
    "DM8": ("整域:消去律による導入",
            ("IsCommRing(R)", "¬(zero(R) = unit(R))", LEFT_CANCEL_R),
            "IsIntegralDomain(R)"),

    # Fields
    "FD1": ("体:可換環である", ("IsField(F)",), "IsCommRing(F)"),
    "FD2": ("体:零元と単位元は異なる", ("IsField(F)",), "¬(zero(F) = unit(F))"),
    "FD3": ("体:非零元は可逆", ("IsField(F)", "x ∈ Car(F)", "¬(x = zero(F))"), "IsInvertible(F, x)"),
    "FD4": ("体:導入", ("IsCommRing(F)", "¬(zero(F) = unit(F))", NONZERO_INV), "IsField(F)"),
    "FD5": ("体:右逆元による導入", ("IsCommRing(F)", "¬(zero(F) = unit(F))", NONZERO_RIGHT_INV), "IsField(F)"),
    "FD6": ("環:非自明な環の零元は可逆でない",
            ("IsRing(R)", "¬(zero(R) = unit(R))"),
            "¬(IsInvertible(R, zero(R)))"),
    "FD7": ("体:非零元の逆元の所属", ("IsField(F)", "x ∈ Car(F)", "¬(x = zero(F))"), "inv(F, x) ∈ Car(F)"),
    "FD8": ("体:非零元の逆元との積",
            ("IsField(F)", "x ∈ Car(F)", "¬(x = zero(F))"),
            "op(F, x, inv(F, x)) = unit(F) ∧ op(F, inv(F, x), x) = unit(F)"),
    "FD9": ("体:非零元の逆元は非零",
            ("IsField(F)", "x ∈ Car(F)", "¬(x = zero(F))"),
            "¬(inv(F, x) = zero(F))"),
    "FD10": ("体:一次方程式の解",
             ("IsField(F)", "a ∈ Car(F)", "¬(a = zero(F))", "b ∈ Car(F)", "x ∈ Car(F)"),
             "(op(F, a, x) = b ↔ x = op(F, inv(F, a), b))"),
    "FD11": ("体:整域である", ("IsField(F)",), "IsIntegralDomain(F)"),
    "FDa": ("イデアル:零イデアルでなければ非零元を含む",
            ("IsRing(R)", "IsIdeal(I, R)", "¬(I = {}(zero(R)))"),
            "(∃ x. (x ∈ I ∧ ¬(x = zero(R))))"),
    "FD12": ("体:イデアルは零イデアルか全体",
             ("IsField(F)", "IsIdeal(I, F)"),
             "I = {}(zero(F)) ∨ I = Car(F)"),
    "FD13": ("体:非自明な環への環準同型は単射",
             ("IsField(F)", "IsRing(S)", "¬(zero(S) = unit(S))", "IsRingHom(f, F, S)"),
             "IsInjection(f, Car(F), Car(S))"),
    "FDb": ("単項イデアル:集合性と所属",
            ("IsRing(R)", "x ∈ Car(R)"),
            f"IsSet({PRINCIPAL_IDEAL}) ∧ (∀ y. (y ∈ {PRINCIPAL_IDEAL} ↔ (∃ r. (r ∈ Car(R) ∧ y = op(R, x, r)))))"),
    "FDc1": ("単項イデアル:加法の部分群",
             ("IsRing(R)", "x ∈ Car(R)"),
             f"IsSubgroup({PRINCIPAL_IDEAL}, mag(Car(R), AddOpr(R)))"),
    "FDc": ("単項イデアル:イデアルである",
            ("IsCommRing(R)", "x ∈ Car(R)"),
            f"IsIdeal({PRINCIPAL_IDEAL}, R)"),
    "FD14": ("体:非自明なイデアルが全体のみなら体",
             ("IsCommRing(F)", "¬(zero(F) = unit(F))", "(∀ I. (IsIdeal(I, F) → (I = {}(zero(F)) ∨ I = Car(F))))"),
             "IsField(F)"),
    "FD15": ("体:零環は体でない", ("IsSet(a)",), f"¬(IsField({ZERO_RING}))"),

    # Multiplicative subsets
    "MS1": ("積閉集合:集合性", ("IsMultSubset(S, R)",), "IsSet(S)"),
    "MS2": ("積閉集合:台に含まれる", ("IsMultSubset(S, R)",), "S ⊂ Car(R)"),
    "MS3": ("積閉集合:単位元の所属", ("IsMultSubset(S, R)",), "unit(R) ∈ S"),
    "MS4": ("積閉集合:積で閉じる", ("IsMultSubset(S, R)", "x ∈ S", "y ∈ S"), "op(R, x, y) ∈ S"),
    "MS5": ("積閉集合:導入", ("IsSet(S)", "S ⊂ Car(R)", "unit(R) ∈ S", MULT_CLOSED), "IsMultSubset(S, R)"),
    "MS6": ("積閉集合:元は台の元", ("IsMultSubset(S, R)", "x ∈ S"), "x ∈ Car(R)"),
    "MS7": ("積閉集合:全体", ("IsRing(R)",), "IsMultSubset(Car(R), R)"),
    "MS8": ("積閉集合:単位元のみ", ("IsRing(R)",), "IsMultSubset({}(unit(R)), R)"),

    # Localization relation, operations, and congruences
    "LRc": ("局所化:対の成分の等式",
            ("a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S",
             "e ∈ Car(R)", "h ∈ S", "n ∈ Car(R)", "u ∈ S",
             f"{QUAD_AS_BT} = ⟨,⟩(⟨,⟩(e, h), ⟨,⟩(n, u))"),
            "a = e ∧ (s = h ∧ (b = n ∧ t = u))"),
    "LRa": ("局所化:関係は関係である",
            ("IsSet(Car(R))", "IsSet(S)"),
            f"IsRelation({LOC_REL}, {LOC_PAIRS}, {LOC_PAIRS})"),
    "LR1": ("局所化:関係の所属",
            ("IsSet(Car(R))", "IsSet(S)", *AS_BT),
            f"({QUAD_AS_BT} ∈ {LOC_REL} ↔ {LOC_WITNESS})"),
    "LRb0": ("局所化:推移律の計算",
             (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S", "c ∈ Car(R)", "r ∈ S",
              "u ∈ S", "k ∈ S",
              "op(R, op(R, a, t), u) = op(R, op(R, b, s), u)",
              "op(R, op(R, b, r), k) = op(R, op(R, c, t), k)"),
             "op(R, op(R, a, r), op(R, op(R, t, u), k)) = op(R, op(R, c, s), op(R, op(R, t, u), k))"),
    "LRb": ("局所化:関係は推移的",
            COMM_SUB,
            f"(∀ x. ∀ y. ∀ z. (x ∈ {LOC_PAIRS} → (y ∈ {LOC_PAIRS} → (z ∈ {LOC_PAIRS} → "
            f"(⟨,⟩(x, y) ∈ {LOC_REL} → (⟨,⟩(y, z) ∈ {LOC_REL} → ⟨,⟩(x, z) ∈ {LOC_REL}))))))"),
    "LR2": ("局所化:関係は同値関係", COMM_SUB, f"IsEquivRel({LOC_REL}, {LOC_PAIRS})"),
    "LRd0a": ("局所化:成分の和のグラフの包含",
              COMM_SUB,
              "(∀ q. ((∃ a. ∃ s. ∃ b. ∃ t. (a ∈ Car(R) ∧ (s ∈ S ∧ (b ∈ Car(R) ∧ (t ∈ S ∧ "
              "q = ⟨,⟩(⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t)), ⟨,⟩(add(R, op(R, a, t), op(R, b, s)), op(R, s, t)))))))) → "
              f"(∃ x. ∃ y. (x ∈ ({LOC_PAIRS}) × ({LOC_PAIRS}) ∧ "
              f"(y ∈ {LOC_PAIRS} ∧ ({loc_add_value('x', 'y')} ∧ q = ⟨,⟩(x, y)))))))"),
    "LRd0": ("局所化:成分の和のグラフ", COMM_SUB, f"{LOC_ADD} = ({LOC_ADD_GRAPH})"),
    "LRd1a": ("局所化:成分の和の対に対する一意存在",
              (*COMM_SUB, "e ∈ Car(R)", "h ∈ S", "n ∈ Car(R)", "w ∈ S"),
              f"(∃! y. (y ∈ {LOC_PAIRS} ∧ {loc_add_value('⟨,⟩(⟨,⟩(e, h), ⟨,⟩(n, w))', 'y')}))"),
    "LRd1": ("局所化:成分の和の値の一意存在",
             COMM_SUB,
             f"(∀ x. (x ∈ ({LOC_PAIRS}) × ({LOC_PAIRS}) → "
             f"(∃! y. (y ∈ {LOC_PAIRS} ∧ {loc_add_value('x', 'y')}))))"),
    "LR3a": ("局所化:成分の和は写像",
             COMM_SUB,
             f"IsMap({LOC_ADD}, ({LOC_PAIRS}) × ({LOC_PAIRS}), {LOC_PAIRS})"),
    "LR4a": ("局所化:成分の和の値",
             (*COMM_SUB, *AS_BT),
             f"ev({LOC_ADD}, {QUAD_AS_BT}) = ⟨,⟩(add(R, op(R, a, t), op(R, b, s)), op(R, s, t))"),
    "LRe0a": ("局所化:成分の積のグラフの包含",
              COMM_SUB,
              "(∀ q. ((∃ a. ∃ s. ∃ b. ∃ t. (a ∈ Car(R) ∧ (s ∈ S ∧ (b ∈ Car(R) ∧ (t ∈ S ∧ "
              "q = ⟨,⟩(⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t)), ⟨,⟩(op(R, a, b), op(R, s, t)))))))) → "
              f"(∃ x. ∃ y. (x ∈ ({LOC_PAIRS}) × ({LOC_PAIRS}) ∧ "
              f"(y ∈ {LOC_PAIRS} ∧ ({loc_mul_value('x', 'y')} ∧ q = ⟨,⟩(x, y)))))))"),
    "LRe0": ("局所化:成分の積のグラフ", COMM_SUB, f"{LOC_MUL} = ({LOC_MUL_GRAPH})"),
    "LRe1a": ("局所化:成分の積の対に対する一意存在",
              (*COMM_SUB, "e ∈ Car(R)", "h ∈ S", "n ∈ Car(R)", "w ∈ S"),
              f"(∃! y. (y ∈ {LOC_PAIRS} ∧ {loc_mul_value('⟨,⟩(⟨,⟩(e, h), ⟨,⟩(n, w))', 'y')}))"),
    "LRe1": ("局所化:成分の積の値の一意存在",
             COMM_SUB,
             f"(∀ x. (x ∈ ({LOC_PAIRS}) × ({LOC_PAIRS}) → "
             f"(∃! y. (y ∈ {LOC_PAIRS} ∧ {loc_mul_value('x', 'y')}))))"),
    "LR3b": ("局所化:成分の積は写像",
             COMM_SUB,
             f"IsMap({LOC_MUL}, ({LOC_PAIRS}) × ({LOC_PAIRS}), {LOC_PAIRS})"),
    "LR4b": ("局所化:成分の積の値",
             (*COMM_SUB, *AS_BT),
             f"ev({LOC_MUL}, {QUAD_AS_BT}) = ⟨,⟩(op(R, a, b), op(R, s, t))"),
    "LRf1": ("局所化:和の左合同計算",
             (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S", "c ∈ Car(R)", "r ∈ S",
              "u ∈ S", "op(R, op(R, a, t), u) = op(R, op(R, b, s), u)"),
             "op(R, op(R, add(R, op(R, a, r), op(R, c, s)), op(R, t, r)), u) = "
             "op(R, op(R, add(R, op(R, b, r), op(R, c, t)), op(R, s, r)), u)"),
    "LRf2": ("局所化:成分の和の可換性",
             (*COMM_SUB, *AS_BT),
             f"ev({LOC_ADD}, {QUAD_AS_BT}) = ev({LOC_ADD}, ⟨,⟩(⟨,⟩(b, t), ⟨,⟩(a, s)))"),
    "LRf3a": ("局所化:和の左合同性",
              (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S", "c ∈ Car(R)", "r ∈ S",
               f"⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t)) ∈ {LOC_REL}"),
              f"⟨,⟩(ev({LOC_ADD}, ⟨,⟩(⟨,⟩(a, s), ⟨,⟩(c, r))), ev({LOC_ADD}, ⟨,⟩(⟨,⟩(b, t), ⟨,⟩(c, r)))) ∈ {LOC_REL}"),
    "LRf3b": ("局所化:成分の和の値の所属",
              (*COMM_SUB, *AS_BT),
              f"ev({LOC_ADD}, {QUAD_AS_BT}) ∈ {LOC_PAIRS}"),
    "LRf3": ("局所化:和の対の合同性",
             (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S",
              "c ∈ Car(R)", "r ∈ S", "d ∈ Car(R)", "w ∈ S",
              f"⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t)) ∈ {LOC_REL}",
              f"⟨,⟩(⟨,⟩(c, r), ⟨,⟩(d, w)) ∈ {LOC_REL}"),
             f"⟨,⟩(ev({LOC_ADD}, ⟨,⟩(⟨,⟩(a, s), ⟨,⟩(c, r))), ev({LOC_ADD}, ⟨,⟩(⟨,⟩(b, t), ⟨,⟩(d, w)))) ∈ {LOC_REL}"),
    "LR5a": ("局所化:関係は和と両立する", COMM_SUB, f"IsCongruence({LOC_REL}, {LOC_ADD}, {LOC_PAIRS})"),
    "LRg1": ("局所化:積の合同計算",
             (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S",
              "c ∈ Car(R)", "r ∈ S", "d ∈ Car(R)", "w ∈ S", "u ∈ S", "k ∈ S",
              "op(R, op(R, a, t), u) = op(R, op(R, b, s), u)",
              "op(R, op(R, c, w), k) = op(R, op(R, d, r), k)"),
             "op(R, op(R, op(R, a, c), op(R, t, w)), op(R, u, k)) = "
             "op(R, op(R, op(R, b, d), op(R, s, r)), op(R, u, k))"),
    "LRg2": ("局所化:積の対の合同性",
             (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S",
              "c ∈ Car(R)", "r ∈ S", "d ∈ Car(R)", "w ∈ S",
              f"⟨,⟩(⟨,⟩(a, s), ⟨,⟩(b, t)) ∈ {LOC_REL}",
              f"⟨,⟩(⟨,⟩(c, r), ⟨,⟩(d, w)) ∈ {LOC_REL}"),
             f"⟨,⟩(ev({LOC_MUL}, ⟨,⟩(⟨,⟩(a, s), ⟨,⟩(c, r))), ev({LOC_MUL}, ⟨,⟩(⟨,⟩(b, t), ⟨,⟩(d, w)))) ∈ {LOC_REL}"),
    "LR5b": ("局所化:関係は積と両立する", COMM_SUB, f"IsCongruence({LOC_REL}, {LOC_MUL}, {LOC_PAIRS})"),

    # Localization ring structure
    "LR6": ("局所化:台", COMM_SUB, f"Car({LOC}) = Quot({LOC_PAIRS}, {LOC_REL})"),
    "LR6a": ("局所化:加法のグラフ", COMM_SUB, f"AddOpr({LOC}) = QuotOp({LOC_ADD}, {LOC_PAIRS}, {LOC_REL})"),
    "LR6b": ("局所化:乗法のグラフ", COMM_SUB, f"Opr({LOC}) = QuotOp({LOC_MUL}, {LOC_PAIRS}, {LOC_REL})"),
    "LR7": ("局所化:所属",
            COMM_SUB,
            f"(z ∈ Car({LOC}) ↔ (∃ a. ∃ s. (a ∈ Car(R) ∧ (s ∈ S ∧ z = {loc_class('a', 's')}))))"),
    "LR8": ("局所化:類が等しい条件",
            (*COMM_SUB, *AS_BT),
            f"({loc_class('a', 's')} = {loc_class('b', 't')} ↔ {LOC_WITNESS})"),
    "LR9": ("局所化:和",
            (*COMM_SUB, *AS_BT),
            f"add({LOC}, {loc_class('a', 's')}, {loc_class('b', 't')}) = "
            f"{loc_class('add(R, op(R, a, t), op(R, b, s))', 'op(R, s, t)')}"),
    "LR10": ("局所化:積",
             (*COMM_SUB, *AS_BT),
             f"op({LOC}, {loc_class('a', 's')}, {loc_class('b', 't')}) = "
             f"{loc_class('op(R, a, b)', 'op(R, s, t)')}"),
    "LRc0": ("局所化:共通因子の消去",
             (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "u ∈ S"),
             f"{loc_class('op(R, a, u)', 'op(R, s, u)')} = {loc_class('a', 's')}"),
    "LR11a0": ("局所化:和の結合律の分子計算",
               (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S", "c ∈ Car(R)", "r ∈ S"),
               "add(R, op(R, add(R, op(R, a, t), op(R, b, s)), r), op(R, c, op(R, s, t))) = "
               "add(R, op(R, a, op(R, t, r)), op(R, add(R, op(R, b, r), op(R, c, t)), s))"),
    "LR11a1": ("局所化:類の和の結合律",
               (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S", "c ∈ Car(R)", "r ∈ S"),
               f"add({LOC}, add({LOC}, {loc_class('a', 's')}, {loc_class('b', 't')}), {loc_class('c', 'r')}) = "
               f"add({LOC}, {loc_class('a', 's')}, add({LOC}, {loc_class('b', 't')}, {loc_class('c', 'r')}))"),
    "LR11a2": ("局所化:加法の結合律",
               COMM_SUB,
               f"(∀ x. ∀ y. ∀ z. (x ∈ Car(mag(Car({LOC}), AddOpr({LOC}))) → "
               f"(y ∈ Car(mag(Car({LOC}), AddOpr({LOC}))) → "
               f"(z ∈ Car(mag(Car({LOC}), AddOpr({LOC}))) → "
               f"op(mag(Car({LOC}), AddOpr({LOC})), op(mag(Car({LOC}), AddOpr({LOC})), x, y), z) = "
               f"op(mag(Car({LOC}), AddOpr({LOC})), x, op(mag(Car({LOC}), AddOpr({LOC})), y, z))))))"),
    "LR11a": ("局所化:加法は半群", COMM_SUB, f"IsSemigroup(mag(Car({LOC}), AddOpr({LOC})))"),
    "LR11b0": ("局所化:加法の単位元",
               COMM_SUB,
               f"IsMonoid(mag(Car({LOC}), AddOpr({LOC}))) ∧ zero({LOC}) = {loc_class('zero(R)', 'unit(R)')}"),
    "LR11b1": ("局所化:加法の逆元の和",
               (*COMM_SUB, "a ∈ Car(R)", "s ∈ S"),
               f"add({LOC}, {loc_class('a', 's')}, {loc_class('neg(R, a)', 's')}) = {loc_class('zero(R)', 'unit(R)')} ∧ "
               f"add({LOC}, {loc_class('neg(R, a)', 's')}, {loc_class('a', 's')}) = {loc_class('zero(R)', 'unit(R)')}"),
    "LR11b2": ("局所化:加法の可換律",
               COMM_SUB,
               f"(∀ x. ∀ y. (x ∈ Car(mag(Car({LOC}), AddOpr({LOC}))) → "
               f"(y ∈ Car(mag(Car({LOC}), AddOpr({LOC}))) → "
               f"op(mag(Car({LOC}), AddOpr({LOC})), x, y) = op(mag(Car({LOC}), AddOpr({LOC})), y, x))))"),
    "LR11b": ("局所化:加法は可換群", COMM_SUB, f"IsAbelianGroup(mag(Car({LOC}), AddOpr({LOC})))"),
    "LR11c0a": ("局所化:類の積の結合律",
                (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S", "c ∈ Car(R)", "r ∈ S"),
                f"op({LOC}, op({LOC}, {loc_class('a', 's')}, {loc_class('b', 't')}), {loc_class('c', 'r')}) = "
                f"op({LOC}, {loc_class('a', 's')}, op({LOC}, {loc_class('b', 't')}, {loc_class('c', 'r')}))"),
    "LR11c0": ("局所化:乗法は半群", COMM_SUB, f"IsSemigroup({LOC})"),
    "LR11c": ("局所化:乗法はモノイドと単位元",
              COMM_SUB,
              f"IsMonoid({LOC}) ∧ unit({LOC}) = {loc_class('unit(R)', 'unit(R)')}"),
    "LR11c1": ("局所化:乗法の可換律",
               COMM_SUB,
               f"(∀ x. ∀ y. (x ∈ Car({LOC}) → (y ∈ Car({LOC}) → op({LOC}, x, y) = op({LOC}, y, x))))"),
    "LR11d0": ("局所化:分配律の計算",
               (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S", "c ∈ Car(R)", "r ∈ S"),
               "add(R, op(R, op(R, a, b), op(R, s, r)), op(R, op(R, a, c), op(R, s, t))) = "
               "op(R, op(R, a, add(R, op(R, b, r), op(R, c, t))), s) ∧ "
               "op(R, op(R, s, t), op(R, s, r)) = op(R, op(R, s, op(R, t, r)), s)"),
    "LR11d1a": ("局所化:類の左分配律",
                (*COMM_SUB, "a ∈ Car(R)", "s ∈ S", "b ∈ Car(R)", "t ∈ S", "c ∈ Car(R)", "r ∈ S"),
                f"op({LOC}, {loc_class('a', 's')}, add({LOC}, {loc_class('b', 't')}, {loc_class('c', 'r')})) = "
                f"add({LOC}, op({LOC}, {loc_class('a', 's')}, {loc_class('b', 't')}), "
                f"op({LOC}, {loc_class('a', 's')}, {loc_class('c', 'r')}))"),
    "LR11d1": ("局所化:左分配律",
               COMM_SUB,
               f"(∀ x. ∀ y. ∀ z. (x ∈ Car({LOC}) → (y ∈ Car({LOC}) → (z ∈ Car({LOC}) → "
               f"op({LOC}, x, add({LOC}, y, z)) = add({LOC}, op({LOC}, x, y), op({LOC}, x, z))))))"),
    "LR11d": ("局所化:分配律",
              COMM_SUB,
              f"(∀ x. ∀ y. ∀ z. (x ∈ Car({LOC}) → (y ∈ Car({LOC}) → (z ∈ Car({LOC}) → "
              f"(op({LOC}, x, add({LOC}, y, z)) = add({LOC}, op({LOC}, x, y), op({LOC}, x, z)) ∧ "
              f"op({LOC}, add({LOC}, x, y), z) = add({LOC}, op({LOC}, x, z), op({LOC}, y, z)))))))"),
    "LR11": ("局所化:可換環である", COMM_SUB, f"IsCommRing({LOC})"),
    "LR12a": ("局所化:零元", COMM_SUB, f"zero({LOC}) = {loc_class('zero(R)', 'unit(R)')}"),
    "LR12b": ("局所化:単位元", COMM_SUB, f"unit({LOC}) = {loc_class('unit(R)', 'unit(R)')}"),
    "LR12c": ("局所化:加法の逆元",
              (*COMM_SUB, "a ∈ Car(R)", "s ∈ S"),
              f"neg({LOC}, {loc_class('a', 's')}) = {loc_class('neg(R, a)', 's')}"),
    "LR13": ("局所化:零環になる条件", COMM_SUB, f"(zero({LOC}) = unit({LOC}) ↔ zero(R) ∈ S)"),

    # Canonical map and universal property
    "LR14a": ("局所化:標準写像のグラフ", COMM_SUB, f"{LOC_MAP} = ({LOC_MAP_GRAPH})"),
    "LR14b": ("局所化:標準写像は写像", COMM_SUB, f"IsMap({LOC_MAP}, Car(R), Car({LOC}))"),
    "LR14": ("局所化:標準写像の値", (*COMM_SUB, "x ∈ Car(R)"), f"ev({LOC_MAP}, x) = {loc_class('x', 'unit(R)')}"),
    "LR15": ("局所化:標準写像は環準同型", COMM_SUB, f"IsRingHom({LOC_MAP}, R, {LOC})"),
    "LR16a": ("局所化:積閉集合の元の像は可逆",
              (*COMM_SUB, "s ∈ S"),
              f"IsInvertible({LOC}, ev({LOC_MAP}, s))"),
    "LR16b": ("局所化:積閉集合の元の像の逆元",
              (*COMM_SUB, "s ∈ S"),
              f"inv({LOC}, ev({LOC_MAP}, s)) = {loc_class('unit(R)', 's')}"),
    "LR17": ("局所化:元は標準写像の値と逆元の積",
             (*COMM_SUB, "a ∈ Car(R)", "s ∈ S"),
             f"{loc_class('a', 's')} = op({LOC}, ev({LOC_MAP}, a), inv({LOC}, ev({LOC_MAP}, s)))"),
    "LR18": ("局所化:標準写像が単射となる条件",
             COMM_SUB,
             f"(IsInjection({LOC_MAP}, Car(R), Car({LOC})) ↔ "
             f"(∀ x. ∀ s. (x ∈ Car(R) → (s ∈ S → (op(R, x, s) = zero(R) → x = zero(R))))))"),
    "LR19": ("局所化:整域で零を含まなければ単射",
             ("IsIntegralDomain(R)", "IsMultSubset(S, R)", "¬(zero(R) ∈ S)"),
             f"IsInjection({LOC_MAP}, Car(R), Car({LOC}))"),
    "LRu0": ("局所化:降下写像の値の一意存在",
             LOC_UNIV_PREM,
             f"(∀ x. (x ∈ {LOC_PAIRS} → (∃! y. (y ∈ Car(T) ∧ {loc_desc_value('x', 'y')}))))"),
    "LRu1": ("局所化:降下写像は写像",
             LOC_UNIV_PREM,
             f"IsMap(({LOC_DESC_GRAPH}), {LOC_PAIRS}, Car(T))"),
    "LRu2": ("局所化:降下写像の値",
             (*LOC_UNIV_PREM, "a ∈ Car(R)", "s ∈ S"),
             f"ev(({LOC_DESC_GRAPH}), ⟨,⟩(a, s)) = op(T, ev(f, a), inv(T, ev(f, s)))"),
    "LRu3": ("局所化:降下写像の対の代表元不変性",
             (*LOC_UNIV_PREM, *AS_BT, f"{QUAD_AS_BT} ∈ {LOC_REL}"),
             "op(T, ev(f, a), inv(T, ev(f, s))) = op(T, ev(f, b), inv(T, ev(f, t)))"),
    "LRu4": ("局所化:降下写像の関係との両立",
             LOC_UNIV_PREM,
             f"(∀ x. ∀ y. (x ∈ {LOC_PAIRS} → (y ∈ {LOC_PAIRS} → "
             f"(⟨,⟩(x, y) ∈ {LOC_REL} → ev(({LOC_DESC_GRAPH}), x) = ev(({LOC_DESC_GRAPH}), y)))))"),
    "LRu5a": ("局所化:降下写像の和の計算",
              (*LOC_UNIV_PREM, *AS_BT),
              "op(T, ev(f, add(R, op(R, a, t), op(R, b, s))), inv(T, ev(f, op(R, s, t)))) = "
              "add(T, op(T, ev(f, a), inv(T, ev(f, s))), op(T, ev(f, b), inv(T, ev(f, t))))"),
    "LRu5b": ("局所化:降下写像の積の計算",
              (*LOC_UNIV_PREM, *AS_BT),
              "op(T, ev(f, op(R, a, b)), inv(T, ev(f, op(R, s, t)))) = "
              "op(T, op(T, ev(f, a), inv(T, ev(f, s))), op(T, ev(f, b), inv(T, ev(f, t))))"),
    "LRu6a": ("局所化:誘導写像は和を保つ",
              (*LOC_UNIV_PREM,
               f"(∀ x. (x ∈ {LOC_PAIRS} → ev(g, EqClass({LOC_REL}, x)) = ev(({LOC_DESC_GRAPH}), x)))"),
              f"(∀ x. ∀ y. (x ∈ Car({LOC}) → (y ∈ Car({LOC}) → "
              f"ev(g, add({LOC}, x, y)) = add(T, ev(g, x), ev(g, y)))))"),
    "LRu6b": ("局所化:誘導写像は積を保つ",
              (*LOC_UNIV_PREM,
               f"(∀ x. (x ∈ {LOC_PAIRS} → ev(g, EqClass({LOC_REL}, x)) = ev(({LOC_DESC_GRAPH}), x)))"),
              f"(∀ x. ∀ y. (x ∈ Car({LOC}) → (y ∈ Car({LOC}) → "
              f"ev(g, op({LOC}, x, y)) = op(T, ev(g, x), ev(g, y)))))"),
    "LRu6": ("局所化:誘導写像は環準同型",
             (*LOC_UNIV_PREM,
              f"IsMap(g, Car({LOC}), Car(T))",
              f"(∀ x. (x ∈ {LOC_PAIRS} → ev(g, EqClass({LOC_REL}, x)) = ev(({LOC_DESC_GRAPH}), x)))"),
             f"IsRingHom(g, {LOC}, T)"),
    "LRu7": ("局所化:普遍性の一意性",
             (*COMM_SUB, "IsRing(T)",
              f"IsRingHom(g, {LOC}, T)",
              f"(∀ x. (x ∈ Car(R) → ev(g, ev({LOC_MAP}, x)) = ev(f, x)))",
              f"IsRingHom(h, {LOC}, T)",
              f"(∀ x. (x ∈ Car(R) → ev(h, ev({LOC_MAP}, x)) = ev(f, x)))"),
             "g = h"),
    "LR20": ("局所化:普遍性",
             LOC_UNIV_PREM,
             f"(∃! g. (IsRingHom(g, {LOC}, T) ∧ (∀ x. (x ∈ Car(R) → ev(g, ev({LOC_MAP}, x)) = ev(f, x)))))"),
    "LR21": ("局所化:単位元のみによる局所化はもとの環と同型",
             ("IsCommRing(R)",),
             "IsRingIso(LocMap(R, {}(unit(R))), R, Loc(R, {}(unit(R))))"),

    # Nonzero elements and fraction field
    "NZ1": ("非零元:集合性", ("IsSet(Car(R))",), f"IsSet({NZ})"),
    "NZ2": ("非零元:所属", ("IsSet(Car(R))",), f"(x ∈ {NZ} ↔ (x ∈ Car(R) ∧ ¬(x = zero(R))))"),
    "NZ3": ("整域:非零元全体は積閉集合", ("IsIntegralDomain(R)",), f"IsMultSubset({NZ}, R)"),
    "FR1a": ("商体:非零元の右逆元",
             ("IsIntegralDomain(R)", "a ∈ Car(R)", f"s ∈ {NZ}",
              f"¬({loc_class('a', 's', 'R', NZ)} = zero(Loc(R, {NZ})))"),
             f"(∃ y. (y ∈ Car(Loc(R, {NZ})) ∧ op(Loc(R, {NZ}), {loc_class('a', 's', 'R', NZ)}, y) = unit(Loc(R, {NZ}))))"),
    "FR1": ("商体:体である", ("IsIntegralDomain(R)",), f"IsField({FRAC})"),
    "FR2": ("商体:類が等しい条件",
            ("IsIntegralDomain(R)", "a ∈ Car(R)", f"s ∈ {NZ}", "b ∈ Car(R)", f"t ∈ {NZ}"),
            f"({loc_class('a', 's', 'R', NZ)} = {loc_class('b', 't', 'R', NZ)} ↔ op(R, a, t) = op(R, b, s))"),
    "FR3a": ("商体:標準写像は環準同型", ("IsIntegralDomain(R)",), f"IsRingHom({FRAC_MAP}, R, {FRAC})"),
    "FR3b": ("商体:標準写像は単射", ("IsIntegralDomain(R)",), f"IsInjection({FRAC_MAP}, Car(R), Car({FRAC}))"),
    "FR4": ("商体:普遍性",
            ("IsIntegralDomain(R)", "IsField(F)", "IsRingHom(f, R, F)", "IsInjection(f, Car(R), Car(F))"),
            f"(∃! g. (IsRingHom(g, {FRAC}, F) ∧ (∀ x. (x ∈ Car(R) → ev(g, ev({FRAC_MAP}, x)) = ev(f, x)))))"),
    "FR5": ("商体:体への環準同型は単射",
            ("IsIntegralDomain(R)", "IsField(F)", f"IsRingHom(g, {FRAC}, F)"),
            f"IsInjection(g, Car({FRAC}), Car(F))"),
    "FR6": ("商体:体自身の商体はもとの体と同型",
            ("IsField(F)",),
            "IsRingIso(LocMap(F, NonZero(F)), F, Frac(F))"),
}

THEOREM_NAMES = tuple(name for name, _, _ in STATEMENTS.values())
