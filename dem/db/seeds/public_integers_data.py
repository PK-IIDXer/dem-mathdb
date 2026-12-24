"""Definitions and statement signatures for the public integers package."""

from dem.db.seeds.public_grothendieck_data import QUAD
from dem.db.seeds.public_ordered_rings_data import add_compat, pos_mul
from dem.types import FunctionDefinitionInput


N = "mag(ω, Add)"
NREL = f"GrRel({N})"
ABCD_W = tuple(f"{v} ∈ ω" for v in "abcd")


def zcls(x, y):
    return f"EqClass({NREL}, ⟨,⟩({x}, {y}))"


PAIR_MULT = "⟨,⟩((a · c) + (b · d), (a · d) + (b · c))"
INTEGER_DEFINITIONS = (
    ("LeqN", FunctionDefinitionInput, (),
     "{|} q. (∃ n. ∃ m. (n ∈ ω ∧ (m ∈ ω ∧ ((∃ k. (k ∈ ω ∧ m = n + k)) ∧ q = ⟨,⟩(n, m)))))",
     r"\mathrm{Leq}_{\omega}"),
    ("ordN", FunctionDefinitionInput, (), "ordStr(ω, LeqN)", r"\mathbb{N}"),
    ("ZPairMul", FunctionDefinitionInput, (),
     "{|} q. (∃ a. ∃ b. ∃ c. ∃ d. (a ∈ ω ∧ (b ∈ ω ∧ (c ∈ ω ∧ (d ∈ ω ∧ "
     f"q = ⟨,⟩({QUAD}, {PAIR_MULT}))))))",
     r"\mathrm{mul}_{\omega \times \omega}"),
    ("ιℤ", FunctionDefinitionInput, (), f"GrMap({N})", r"\iota_{\mathbb{Z}}"),
    ("LeqZ", FunctionDefinitionInput, (),
     f"{{|}} q. (∃ x. ∃ y. (x ∈ Car(Groth({N})) ∧ (y ∈ Car(Groth({N})) ∧ "
     f"((∃ n. (n ∈ ω ∧ y = op(Groth({N}), x, ev(ιℤ, n)))) ∧ q = ⟨,⟩(x, y)))))",
     r"\mathrm{Leq}_{\mathbb{Z}}"),
    ("ℤ", FunctionDefinitionInput, (),
     f"ordRingStr(Car(Groth({N})), Opr(Groth({N})), QuotOp(ZPairMul, ω × ω, {NREL}), LeqZ)",
     r"\mathbb{Z}"),
)
CANCEL_N = ("(∀ x. ∀ y. ∀ z. (x ∈ Car(mag(ω, Add)) → (y ∈ Car(mag(ω, Add)) → (z ∈ Car(mag(ω, Add)) → "
            "(op(mag(ω, Add), x, z) = op(mag(ω, Add), y, z) → x = y)))))")
Z = "ℤ"
IOTA = "ιℤ"
DIST_M = ("(∀ x. ∀ y. ∀ z. (x ∈ Car(ℤ) → (y ∈ Car(ℤ) → (z ∈ Car(ℤ) → "
          "(ev(m, ⟨,⟩(x, add(ℤ, y, z))) = add(ℤ, ev(m, ⟨,⟩(x, y)), ev(m, ⟨,⟩(x, z))) ∧ "
          "ev(m, ⟨,⟩(add(ℤ, x, y), z)) = add(ℤ, ev(m, ⟨,⟩(x, z)), ev(m, ⟨,⟩(y, z))))))))")
AGREE_M = "(∀ n. ∀ k. (n ∈ ω → (k ∈ ω → ev(m, ⟨,⟩(ev(ιℤ, n), ev(ιℤ, k))) = ev(ιℤ, n · k))))"
RSTR = "ordRingStr(Car(ℤ), AddOpr(ℤ), m, OrdRel(ℤ))"
AGREE_R = f"(∀ n. ∀ k. (n ∈ ω → (k ∈ ω → op({RSTR}, ev(ιℤ, n), ev(ιℤ, k)) = ev(ιℤ, n · k))))"
NM = ("n ∈ ω", "m ∈ ω")

STATEMENTS = {
    "IZ1": ("自然数:加法は可換モノイド", (), f"IsCommMonoid({N})"),
    "IZ2": ("自然数:加法は消去律を満たす", (), CANCEL_N),
    "IZ3": ("自然数:乗法は可換モノイド", (), "IsCommMonoid(mag(ω, Mul))"),
    "IZ4": ("自然数:乗法の群化では零と一が等しい", (),
            "ev(GrMap(mag(ω, Mul)), 0) = ev(GrMap(mag(ω, Mul)), 1)"),
    "IZ5": ("自然数:乗法の零写像は単位元を保たない", (),
            "(∀ x. ∀ y. (x ∈ ω → (y ∈ ω → ev(ω × {}(0), x · y) = ev(ω × {}(0), x) · ev(ω × {}(0), y)))) ∧ "
            "¬(IsMonoidHom(ω × {}(0), mag(ω, Mul), mag(ω, Mul)))"),
    "Z1": ("整数:台", (), f"Car(ℤ) = Car(Groth({N}))"),
    "Z2": ("整数:加法の群はグロタンディーク群", (), f"mag(Car(ℤ), AddOpr(ℤ)) = Groth({N})"),
    "Z3": ("整数:関係の所属", ABCD_W, f"({QUAD} ∈ {NREL} ↔ a + d = c + b)"),
    "Z4": ("整数:所属", (), f"(z ∈ Car(ℤ) ↔ (∃ a. ∃ b. (a ∈ ω ∧ (b ∈ ω ∧ z = {zcls('a', 'b')}))))"),
    "Z5": ("整数:類が等しい条件", ABCD_W, f"({zcls('a', 'b')} = {zcls('c', 'd')} ↔ a + d = c + b)"),
    "Z6": ("整数:和", ABCD_W, f"add(ℤ, {zcls('a', 'b')}, {zcls('c', 'd')}) = {zcls('a + c', 'b + d')}"),
    "Z7": ("整数:成分の積は写像", (), "IsMap(ZPairMul, (ω × ω) × (ω × ω), ω × ω)"),
    "Z8": ("整数:成分の積の値", ABCD_W, f"ev(ZPairMul, {QUAD}) = {PAIR_MULT}"),
    "Z9": ("整数:成分の積は関係と両立する", (), f"IsCongruence({NREL}, ZPairMul, ω × ω)"),
    "Z10": ("整数:乗法のグラフ", (), f"Opr(ℤ) = QuotOp(ZPairMul, ω × ω, {NREL})"),
    "Z11": ("整数:積", ABCD_W,
            f"op(ℤ, {zcls('a', 'b')}, {zcls('c', 'd')}) = {zcls('(a · c) + (b · d)', '(a · d) + (b · c)')}"),
    "Z12": ("整数:零元", (), f"zero(ℤ) = {zcls('0', '0')}"),
    "Z13": ("整数:単位元", (), f"unit(ℤ) = {zcls('1', '0')}"),
    "Z14": ("整数:加法の逆元", ABCD_W[:2], f"neg(ℤ, {zcls('a', 'b')}) = {zcls('b', 'a')}"),
    "Z15": ("整数:環である", (), "IsRing(ℤ)"),
    "Z16": ("整数:可換環である", (), "IsCommRing(ℤ)"),
    "Z17": ("整数:零元と単位元は異なる", (), "¬(zero(ℤ) = unit(ℤ))"),
    "E1": ("整数:埋め込みの値", ("n ∈ ω",), f"ev(ιℤ, n) = {zcls('n', '0')}"),
    "E2": ("整数:埋め込みは単射", (), "IsInjection(ιℤ, ω, Car(ℤ))"),
    "E3": ("整数:埋め込みは和を保つ", NM, "ev(ιℤ, n + m) = add(ℤ, ev(ιℤ, n), ev(ιℤ, m))"),
    "E4": ("整数:埋め込みは積を保つ", NM, "ev(ιℤ, n · m) = op(ℤ, ev(ιℤ, n), ev(ιℤ, m))"),
    "E5": ("整数:埋め込みは零を保つ", (), "ev(ιℤ, 0) = zero(ℤ)"),
    "E6": ("整数:埋め込みは一を保つ", (), "ev(ιℤ, 1) = unit(ℤ)"),
    "E7": ("整数:埋め込みは加法のモノイド準同型", (), f"IsMonoidHom(ιℤ, {N}, mag(Car(ℤ), AddOpr(ℤ)))"),
    "E8": ("整数:埋め込みは乗法のモノイド準同型", (), "IsMonoidHom(ιℤ, mag(ω, Mul), ℤ)"),
    "E9": ("整数:元は埋め込みの値の差", ("z ∈ Car(ℤ)",),
           "(∃ n. ∃ m. (n ∈ ω ∧ (m ∈ ω ∧ z = add(ℤ, ev(ιℤ, n), neg(ℤ, ev(ιℤ, m))))))"),
    "E10": ("整数:自然数の集合は整数の集合に含まれない", (), "¬(ω ⊂ Car(ℤ))"),
    "U1": ("整数:乗法の一意性", ("IsMap(m, Car(ℤ) × Car(ℤ), Car(ℤ))", DIST_M, AGREE_M), "m = Opr(ℤ)"),
    "U2": ("整数:環の構造の一意性", ("IsSet(m)", f"IsRing({RSTR})", AGREE_R), f"{RSTR} = ℤ"),
}

PAIRS = "ω × ω"
PAIR_DOMAIN = f"({PAIRS}) × ({PAIRS})"
Q_MUL = f"QuotOp(ZPairMul, {PAIRS}, {NREL})"
GROUP = f"Groth({N})"
Z_CAR = f"Car({GROUP})"
Z_ADD = f"Opr({GROUP})"
OTHER_QUAD = "⟨,⟩(⟨,⟩(e, h), ⟨,⟩(n, u))"
OTHER_MULT = "⟨,⟩((e · n) + (h · u), (e · u) + (h · n))"


def pair_mult(a, b, c, d):
    return f"(({a} · {c}) + ({b} · {d}))", f"(({a} · {d}) + ({b} · {c}))"


def pair(a, b):
    return f"⟨,⟩({a}, {b})"


def related(x, y):
    return f"{pair(x, y)} ∈ {NREL}"


def ev_mult(x, y):
    return f"ev(ZPairMul, {pair(x, y)})"


P, Q = pair_mult("a", "b", "c", "d")
PP, QQ = pair_mult("e", "h", "c", "d")
AB, CD, EH, NU = (pair(a, b) for a, b in ("ab", "cd", "eh", "nu"))
EH_W = tuple(f"{v} ∈ ω" for v in "eh")
NU_W = tuple(f"{v} ∈ ω" for v in "nu")
SIX_W = (*ABCD_W, *EH_W)
XYZ_Z = tuple(f"{v} ∈ Car(ℤ)" for v in "xyz")
ZAB, ZCD, ZEH = (zcls(a, b) for a, b in ("ab", "cd", "eh"))
LEFT_DIST = "op(ℤ, x, add(ℤ, y, z)) = add(ℤ, op(ℤ, x, y), op(ℤ, x, z))"
RIGHT_DIST = "op(ℤ, add(ℤ, x, y), z) = add(ℤ, op(ℤ, x, z), op(ℤ, y, z))"
ASSOC_CLASS = f"op(ℤ, op(ℤ, {ZAB}, {ZCD}), {ZEH}) = op(ℤ, {ZAB}, op(ℤ, {ZCD}, {ZEH}))"
DIST_CLASS = (f"op(ℤ, {ZAB}, add(ℤ, {ZCD}, {ZEH})) = "
              f"add(ℤ, op(ℤ, {ZAB}, {ZCD}), op(ℤ, {ZAB}, {ZEH}))")
U_PREMISES = STATEMENTS["U1"][1]
I_N = "ev(ιℤ, n)"
DIST_M_LEFT = ("ev(m, ⟨,⟩(x, add(ℤ, y, z))) = "
               "add(ℤ, ev(m, ⟨,⟩(x, y)), ev(m, ⟨,⟩(x, z)))")
DIST_M_RIGHT = ("ev(m, ⟨,⟩(add(ℤ, x, y), z)) = "
                "add(ℤ, ev(m, ⟨,⟩(x, z)), ev(m, ⟨,⟩(y, z)))")


def mult_agreement(x, y):
    return f"ev(m, ⟨,⟩({x}, {y})) = op(ℤ, {x}, {y})"

AUXILIARY = {
    "Za0": ("成分の積の範囲", ABCD_W, f"⟨,⟩({QUAD}, {PAIR_MULT}) ∈ ({PAIR_DOMAIN}) × ({PAIRS})"),
    "Za": ("成分の積のグラフは関係", (), f"IsRelation(ZPairMul, {PAIR_DOMAIN}, {PAIRS})"),
    "Za′": ("成分の積のグラフの所属", (*ABCD_W, "IsSet(y)"),
            f"(⟨,⟩({QUAD}, y) ∈ ZPairMul ↔ y = {PAIR_MULT})"),
    "Za″": ("成分の積のグラフの値の一意性",
            (*ABCD_W, *(f"{v} ∈ ω" for v in "ehnu"), "IsSet(y)",
             f"⟨,⟩({QUAD}, y) = ⟨,⟩({OTHER_QUAD}, {OTHER_MULT})"),
            f"y = {PAIR_MULT}"),
    "Znat": ("自然数モノイドの台", (), f"Car({N}) = ω ∧ Car(mag(ω, Mul)) = ω"),
    "Zsets": ("構造の三成分の集合性", (), f"IsSet({Z_CAR}) ∧ (IsSet({Z_ADD}) ∧ IsSet({Q_MUL}))"),
    "ZaddProjection": ("加法のグラフ", (), f"AddOpr(ℤ) = {Z_ADD}"),
    "Zred": ("加法と加法群の演算", (), "op(Groth(mag(ω, Add)), x, y) = add(ℤ, x, y)"),
    "Zmember": ("類は整数の元", ABCD_W[:2], f"{zcls('a', 'b')} ∈ Car(ℤ)"),
    "Zmulmap": ("乗法は写像", (), "IsMap(Opr(ℤ), Car(ℤ) × Car(ℤ), Car(ℤ))"),
    "Zzero": ("自然数の零写像の値", ("x ∈ ω",), "ev(ω × {}(0), x) = 0"),
    "Zd": ("自然数の和の四項の入れ替え", ABCD_W,
           "(a + b) + (c + d) = (a + c) + (b + d)"),
    "Zb": ("成分の積の交差和の合同", (*ABCD_W, *EH_W, "a + h = e + b"),
           f"{P} + {QQ} = {PP} + {Q}"),
    "Zc": ("成分の積の第一引数の合同", (*ABCD_W, *EH_W, related(AB, EH)),
           related(ev_mult(AB, CD), ev_mult(EH, CD))),
    "Zc′": ("成分の積の可換律", ABCD_W, f"{ev_mult(AB, CD)} = {ev_mult(CD, AB)}"),
    "Zc″": ("成分の積の両引数の合同", (*ABCD_W, *EH_W, *NU_W, related(AB, EH), related(CD, NU)),
            related(ev_mult(AB, CD), ev_mult(EH, NU))),
    "Zcp": ("成分の積は自然数の対", ABCD_W, f"{ev_mult(AB, CD)} ∈ ({PAIRS})"),
    "Zidentity": ("成分表示での乗法の左単位律", ABCD_W[:2],
                  f"op(ℤ, {zcls('1', '0')}, {zcls('a', 'b')}) = {zcls('a', 'b')}"),
    "ZcommClass": ("成分表示での乗法の可換律", ABCD_W,
                   f"op(ℤ, {zcls('a', 'b')}, {zcls('c', 'd')}) = op(ℤ, {zcls('c', 'd')}, {zcls('a', 'b')})"),
    "Zcomm": ("乗法の可換律", ("x ∈ Car(ℤ)", "y ∈ Car(ℤ)"), "op(ℤ, x, y) = op(ℤ, y, x)"),
    "Znonzero": ("自然数の一は零と異なる", (), "¬(1 = 0)"),
    "Ze": ("乗法は半群", (), "IsSemigroup(ℤ)"),
    "Zf": ("乗法はモノイド", (), "IsMonoid(ℤ)"),
    "Zg": ("左分配律", XYZ_Z, LEFT_DIST),
    "Zh": ("右分配律", XYZ_Z, RIGHT_DIST),
    "Zi": ("成分の積の結合律の計算", SIX_W,
           "(((a · c) + (b · d)) · e) + (((a · d) + (b · c)) · h) = "
           "(a · ((c · e) + (d · h))) + (b · ((c · h) + (d · e)))"),
    "Zj": ("成分表示での乗法の結合律", SIX_W, ASSOC_CLASS),
    "Zk": ("成分の積の分配律の計算", SIX_W,
           "(a · (c + e)) + (b · (d + h)) = ((a · c) + (b · d)) + ((a · e) + (b · h))"),
    "Zl": ("成分表示での左分配律", SIX_W, DIST_CLASS),
    "Zaddclosed": ("和は整数の元", XYZ_Z[:2], "add(ℤ, x, y) ∈ Car(ℤ)"),
    "Zm": ("成分表示と埋め込みの和", ABCD_W[:2], f"add(ℤ, {ZAB}, ev(ιℤ, b)) = ev(ιℤ, a)"),
    "Zimage": ("埋め込みの値の所属", ("n ∈ ω",), f"{I_N} ∈ Car(ℤ)"),
    "ZmapValue": ("二項写像の値の所属", (U_PREMISES[0], *XYZ_Z[:2]), "ev(m, ⟨,⟩(x, y)) ∈ Car(ℤ)"),
    "Zn0": ("乗法の一致と第二引数の成分表示", (*U_PREMISES, "n ∈ ω", *ABCD_W[2:]), mult_agreement(I_N, ZCD)),
    "Zn": ("乗法の一致と第一引数の埋め込み", (*U_PREMISES, "n ∈ ω", XYZ_Z[1]), mult_agreement(I_N, "y")),
    "Zo0": ("乗法の一致と第一引数の成分表示", (*U_PREMISES, *ABCD_W[:2], XYZ_Z[1]), mult_agreement(ZAB, "y")),
    "Zo": ("乗法の一致と任意の二整数", (*U_PREMISES, *XYZ_Z[:2]), mult_agreement("x", "y")),
    "Zu": ("候補の環の成分",
           ("IsSet(m)",),
           f"Car({RSTR}) = Car(ℤ) ∧ (Opr({RSTR}) = m ∧ AddOpr({RSTR}) = AddOpr(ℤ))"),
    "Zu′": ("候補の環の分配律", STATEMENTS["U2"][1][:2], DIST_M),
    "ZuL": ("候補の環の左分配律", (*STATEMENTS["U2"][1][:2], *XYZ_Z), DIST_M_LEFT),
    "ZuR": ("候補の環の右分配律", (*STATEMENTS["U2"][1][:2], *XYZ_Z), DIST_M_RIGHT),
}
STATEMENTS.update({key: ("整数:" + name, premises, conclusion)
                   for key, (name, premises, conclusion) in AUXILIARY.items()})

NATURAL_DIFFERENCE = "(∃ k. (k ∈ ω ∧ m = n + k))"
INTEGER_DIFFERENCE = "(∃ n. (n ∈ ω ∧ y = add(ℤ, x, ev(ιℤ, n))))"
Z2_MEMBERS = ("x ∈ Car(ℤ)", "y ∈ Car(ℤ)")
ORDER_CANDIDATE = "ordRingStr(Car(ℤ), AddOpr(ℤ), Opr(ℤ), O)"
CANDIDATE_SET = ("IsSet(O)",)
ORDER_CANDIDATE_PREMISES = (*CANDIDATE_SET, f"IsOrderedRing({ORDER_CANDIDATE})")
STATEMENTS.update({
    "Nrel": ("自然数の大小:台上の関係", (), "IsRelation(LeqN, ω, ω)"),
    "NsetsOrd": ("自然数の大小:関係の集合性", (), "IsSet(LeqN)"),
    "NO1": ("自然数の大小:関係の所属", NM, f"(⟨,⟩(n, m) ∈ LeqN ↔ {NATURAL_DIFFERENCE})"),
    "NO2": ("自然数の大小:構造の成分", (), "Car(ordN) = ω ∧ OrdRel(ordN) = LeqN"),
    "NO3": ("自然数の大小:差による特徴づけ", NM, f"(le(ordN, n, m) ↔ {NATURAL_DIFFERENCE})"),
    "NO4": ("自然数の大小:所属との関係", NM, "(le(ordN, n, m) ↔ (n ∈ m ∨ n = m))"),
    "NO5": ("自然数の大小:狭義の大小は所属", NM, "(lt(ordN, n, m) ↔ n ∈ m)"),
    "NO6": ("自然数の大小:整列順序", (), "IsWellOrder(LeqN, ω)"),
    "NO7": ("自然数の大小:全順序構造", (), "IsLinearOrder(ordN)"),
    "NO8": ("自然数の大小:加法は大小を保つ", (*NM, "k ∈ ω", "le(ordN, n, m)"),
            "le(ordN, n + k, m + k)"),
    "NO9": ("自然数の大小:乗法は大小を保つ", (*NM, "k ∈ ω", "le(ordN, n, m)"),
            "le(ordN, n · k, m · k)"),
    "NO10": ("自然数の大小:零は最小", NM[:1], "le(ordN, 0, n)"),
    "NO11": ("自然数の大小:後続は直後", NM, "(lt(ordN, n, m) ↔ le(ordN, succ(n), m))"),
    "NO12": ("自然数の大小:ωは上に有界でない", (), "¬(IsBoundedAbove(ω, ordN))"),
    "NO13": ("自然数の大小:空でない部分集合の最小元", ("A ⊂ ω", "(∃ x. x ∈ A)"),
             "(∃ m. IsLeast(m, A, ordN))"),
    "NOrel": ("自然数の大小:対の所属と大小", (), "(le(ordN, n, m) ↔ ⟨,⟩(n, m) ∈ LeqN)"),
    "NOle": ("自然数の大小:対の所属の言い換え", NM, "(⟨,⟩(n, m) ∈ LeqN ↔ (n ∈ m ∨ n = m))"),
    "NOtotal": ("自然数の大小:台上の全順序", (), "IsTotalOrder(LeqN, ω)"),
    "Zrel": ("整数の大小:台上の関係", (), f"IsRelation(LeqZ, Car(Groth({N})), Car(Groth({N})))"),
    "ZsetsOrd": ("整数の大小:関係の集合性", (), "IsSet(LeqZ)"),
    "ZO1": ("整数の大小:関係の所属", Z2_MEMBERS, f"(⟨,⟩(x, y) ∈ LeqZ ↔ {INTEGER_DIFFERENCE})"),
    "ZO2": ("整数の大小:順序の成分", (), "OrdRel(ℤ) = LeqZ"),
    "ZO3": ("整数の大小:差による特徴づけ", Z2_MEMBERS, f"(le(ℤ, x, y) ↔ {INTEGER_DIFFERENCE})"),
    "ZO4": ("整数の大小:成分表示", ABCD_W,
            f"(le(ℤ, {zcls('a', 'b')}, {zcls('c', 'd')}) ↔ le(ordN, a + d, c + b))"),
    "ZO5": ("整数の大小:非負の整数は自然数の像", Z2_MEMBERS[:1],
            "(le(ℤ, zero(ℤ), x) ↔ (∃ n. (n ∈ ω ∧ x = ev(ιℤ, n))))"),
    "ZO6": ("整数の大小:自然数の像か負の像", Z2_MEMBERS[:1],
            "(∃ n. (n ∈ ω ∧ (x = ev(ιℤ, n) ∨ x = neg(ℤ, ev(ιℤ, n)))))"),
    "ZO7": ("整数の大小:全順序", (), "IsLinearOrder(ℤ)"),
    "ZO8": ("整数の大小:加法と両立", (), add_compat("ℤ")),
    "ZO9": ("整数の大小:正の元の積は正", (), pos_mul("ℤ")),
    "ZO10": ("整数:順序環である", (), "IsOrderedRing(ℤ)"),
    "ZO11": ("整数の大小:埋め込みは大小を保ち反映する", NM,
             "(le(ordN, n, m) ↔ le(ℤ, ev(ιℤ, n), ev(ιℤ, m)))"),
    "ZOa": ("整数の大小:自然数の差による符号", ABCD_W[:2],
            f"∃ n. (n ∈ ω ∧ ({zcls('a', 'b')} = ev(ιℤ, n) ∨ {zcls('a', 'b')} = neg(ℤ, ev(ιℤ, n))))"),
    "ZOb": ("整数の大小:反射律", Z2_MEMBERS[:1], "le(ℤ, x, x)"),
    "ZOc": ("整数の大小:推移律", (*Z2_MEMBERS, "z ∈ Car(ℤ)", "le(ℤ, x, y)", "le(ℤ, y, z)"),
            "le(ℤ, x, z)"),
    "ZOd": ("整数の大小:反対称律", (*Z2_MEMBERS, "le(ℤ, x, y)", "le(ℤ, y, x)"), "x = y"),
    "ZOe": ("整数の大小:比較可能性", Z2_MEMBERS, "le(ℤ, x, y) ∨ le(ℤ, y, x)"),
    "ZOrel": ("整数の大小:対の所属と大小", (), "(le(ℤ, x, y) ↔ ⟨,⟩(x, y) ∈ LeqZ)"),
    "ZOgap": ("整数の大小:類の差の証人", (*ABCD_W, "n ∈ ω"),
              f"(add(ℤ, {zcls('a', 'b')}, ev(ιℤ, n)) = {zcls('c', 'd')} ↔ c + b = (a + d) + n)"),
    "ZOpos": ("整数の大小:正の整数は非零な自然数の像", (*Z2_MEMBERS[:1], "lt(ℤ, zero(ℤ), x)"),
              "∃ n. (n ∈ ω ∧ (¬(n = 0) ∧ x = ev(ιℤ, n)))"),
    "ZO12": ("整数:環内自然数は埋め込みの像", (), "NatIn(ℤ) = Image(ιℤ, ω)"),
    "ZO13": ("整数:アルキメデス的", (), "IsArchimedean(ℤ)"),
    "ZO14": ("整数の大小:正の整数は一以上", (*Z2_MEMBERS[:1], "lt(ℤ, zero(ℤ), x)"),
             "le(ℤ, unit(ℤ), x)"),
    "ZO15": ("整数の大小:下に有界な空でない集合の最小元", ("IsBoundedBelow(A, ℤ)", "(∃ x. x ∈ A)"),
             "(∃ m. IsLeast(m, A, ℤ))"),
    "ZO17": ("整数:稠密ではない", (), "¬(IsDense(ℤ))"),
    "ZOimg": ("整数の大小:埋め込みの像の所属", (),
              "(x ∈ Image(ιℤ, ω) ↔ (∃ n. (n ∈ ω ∧ x = ev(ιℤ, n))))"),
    "ZOsucc": ("整数の大小:埋め込みは後続を一の加算に移す", NM[:1],
               "ev(ιℤ, succ(n)) = add(ℤ, ev(ιℤ, n), unit(ℤ))"),
    "ZOshift": ("整数の大小:下界からの自然数差",
                ("IsLowerBound(u, A, ℤ)", "A ⊂ Car(ℤ)", "a ∈ A"),
                "∃ n. (n ∈ ω ∧ a = add(ℤ, u, ev(ιℤ, n)))"),
    "ZOleast": ("整数の大小:自然数差が最小の元は最小元", (
        "IsLowerBound(u, A, ℤ)", "A ⊂ Car(ℤ)", "m ∈ ω", "add(ℤ, u, ev(ιℤ, m)) ∈ A",
        "∀ n. (n ∈ m → ¬(add(ℤ, u, ev(ιℤ, n)) ∈ A))",
    ), "IsLeast(add(ℤ, u, ev(ιℤ, m)), A, ℤ)"),
    "ZO16": ("整数:順序環の順序の一意性", ORDER_CANDIDATE_PREMISES, "O = LeqZ"),
    "ZOringParts": ("整数の大小:候補の順序環の成分", CANDIDATE_SET,
                    f"Car({ORDER_CANDIDATE}) = Car(ℤ) ∧ (AddOpr({ORDER_CANDIDATE}) = AddOpr(ℤ) ∧ "
                    f"(Opr({ORDER_CANDIDATE}) = Opr(ℤ) ∧ OrdRel({ORDER_CANDIDATE}) = O))"),
    "ZOcandN": ("整数の大小:候補の順序で自然数の像は非負", ORDER_CANDIDATE_PREMISES,
                f"∀ n. (n ∈ ω → le({ORDER_CANDIDATE}, zero({ORDER_CANDIDATE}), ev(ιℤ, n)))"),
    "ZOcandSign": ("整数の大小:候補の順序の非負の元", (*ORDER_CANDIDATE_PREMISES, *Z2_MEMBERS[:1]),
                   f"(le({ORDER_CANDIDATE}, zero({ORDER_CANDIDATE}), x) ↔ le(ℤ, zero(ℤ), x))"),
    "ZOcandLe": ("整数の大小:候補の順序での比較", (*ORDER_CANDIDATE_PREMISES, *Z2_MEMBERS),
                 f"(le({ORDER_CANDIDATE}, x, y) ↔ le(ℤ, x, y))"),
    "ZOcandRel": ("整数の大小:候補の順序は台上の関係", ORDER_CANDIDATE_PREMISES,
                  "IsRelation(O, Car(ℤ), Car(ℤ))"),
    "ZOcandPair": ("整数の大小:候補の関係の対の所属", (*ORDER_CANDIDATE_PREMISES, *Z2_MEMBERS),
                   "(⟨,⟩(x, y) ∈ O ↔ ⟨,⟩(x, y) ∈ LeqZ)"),
})

# The canonical ring homomorphism ℤ → T: recursion on ω, then the group completion.
STEP_GRAPH = ("({|} q. (∃ x. ∃ y. (x ∈ Car(T) ∧ (y ∈ Car(T) ∧ "
              "(y = add(T, x, unit(T)) ∧ q = ⟨,⟩(x, y))))))")
NAT_HOM = f"rec(Car(T), zero(T), {STEP_GRAPH})"
ADDITIVE_T = "mag(Car(T), AddOpr(T))"
STEP_TOTAL = "(∀ x. (x ∈ Car(T) → (∃! y. (y ∈ Car(T) ∧ y = add(T, x, unit(T))))))"
HOM_ADD = ("(∀ x. ∀ y. (x ∈ Car(ℤ) → (y ∈ Car(ℤ) → "
           "ev(g, add(ℤ, x, y)) = add(T, ev(g, x), ev(g, y)))))")
HOM_NAT = f"(∀ n. (n ∈ ω → ev(g, ev(ιℤ, n)) = ev({NAT_HOM}, n)))"
RING_T = ("IsRing(T)",)
EXTENSION = (*RING_T, "IsMap(g, Car(ℤ), Car(T))", HOM_ADD, HOM_NAT)
EXTENSION_EXISTS = f"(∃ g. (IsMap(g, Car(ℤ), Car(T)) ∧ ({HOM_ADD} ∧ {HOM_NAT})))"
ORDER_Z = ("(∀ x. ∀ y. (x ∈ Car(ℤ) → (y ∈ Car(ℤ) → "
           "(le(ℤ, x, y) ↔ le(T, ev(f, x), ev(f, y))))))")
EMBEDDING = f"IsInjection(f, Car(ℤ), Car(T)) ∧ {ORDER_Z}"
ORDERED_HOM = ("IsOrderedRing(T)", "IsRingHom(f, ℤ, T)")
ZX = "x ∈ Car(ℤ)"
ZXY = (ZX, "y ∈ Car(ℤ)")


def nat_value(n):
    return f"ev({NAT_HOM}, {n})"


STATEMENTS.update({
    "ZH0": ("整数から環へ:一を足す値の一意存在", RING_T, STEP_TOTAL),
    "ZH1": ("整数から環へ:一を足す対応は写像", RING_T, f"IsMap({STEP_GRAPH}, Car(T), Car(T))"),
    "ZH2": ("整数から環へ:一を足す写像の値", (*RING_T, "x ∈ Car(T)"),
            f"ev({STEP_GRAPH}, x) = add(T, x, unit(T))"),
    "ZH3": ("自然数から環へ:再帰写像は写像", RING_T, f"IsMap({NAT_HOM}, ω, Car(T))"),
    "ZH4": ("自然数から環へ:零での値", RING_T, f"{nat_value('0')} = zero(T)"),
    "ZH5": ("自然数から環へ:値の所属", (*RING_T, "n ∈ ω"), f"{nat_value('n')} ∈ Car(T)"),
    "ZH6": ("自然数から環へ:後続での値", (*RING_T, "n ∈ ω"),
            f"{nat_value('succ(n)')} = add(T, {nat_value('n')}, unit(T))"),
    "ZH7": ("自然数から環へ:和を保つ", (*RING_T, *NM),
            f"{nat_value('n + m')} = add(T, {nat_value('n')}, {nat_value('m')})"),
    "ZH8": ("自然数から環へ:積を保つ", (*RING_T, *NM),
            f"{nat_value('n · m')} = op(T, {nat_value('n')}, {nat_value('m')})"),
    "ZH9": ("自然数から環へ:一での値", RING_T, f"{nat_value('1')} = unit(T)"),
    "ZH10": ("自然数から環へ:加法のモノイド準同型", RING_T,
             f"IsMonoidHom({NAT_HOM}, {N}, {ADDITIVE_T})"),
    "ZH11": ("整数から環へ:加法を保つ延長の存在", RING_T, EXTENSION_EXISTS),
    "ZH12": ("整数から環へ:延長は零元を保つ", EXTENSION, "ev(g, zero(ℤ)) = zero(T)"),
    "ZH13": ("整数から環へ:延長は加法の逆元を保つ", (*EXTENSION, ZX), "ev(g, neg(ℤ, x)) = neg(T, ev(g, x))"),
    "ZH14": ("整数から環へ:延長は差を保つ", (*EXTENSION, *ZXY),
             "ev(g, add(ℤ, x, neg(ℤ, y))) = add(T, ev(g, x), neg(T, ev(g, y)))"),
    "ZH15": ("整数から環へ:延長は自然数の積を保つ", (*EXTENSION, *NM),
             "ev(g, op(ℤ, ev(ιℤ, n), ev(ιℤ, m))) = op(T, ev(g, ev(ιℤ, n)), ev(g, ev(ιℤ, m)))"),
    "ZH16": ("整数から環へ:延長は自然数を左因子とする積を保つ", (*EXTENSION, "n ∈ ω", "y ∈ Car(ℤ)"),
             "ev(g, op(ℤ, ev(ιℤ, n), y)) = op(T, ev(g, ev(ιℤ, n)), ev(g, y))"),
    "ZH17": ("整数から環へ:延長は積を保つ", (*EXTENSION, *ZXY),
             "ev(g, op(ℤ, x, y)) = op(T, ev(g, x), ev(g, y))"),
    "ZH18": ("整数から環へ:延長は環準同型", EXTENSION, "IsRingHom(g, ℤ, T)"),
    "ZH19": ("整数から環へ:環準同型の存在", RING_T, "(∃ f. IsRingHom(f, ℤ, T))"),
    "ZH20": ("整数から順序環へ:非負の元の像は非負", (*ORDERED_HOM, ZX, "le(ℤ, zero(ℤ), x)"),
             "le(T, zero(T), ev(f, x))"),
    "ZH21": ("整数から順序環へ:正の元の像は正", (*ORDERED_HOM, ZX, "lt(ℤ, zero(ℤ), x)"),
             "lt(T, zero(T), ev(f, x))"),
    "ZH22": ("整数から順序環へ:大小を保つ", (*ORDERED_HOM, *ZXY, "le(ℤ, x, y)"),
             "le(T, ev(f, x), ev(f, y))"),
    "ZH23": ("整数から順序環へ:大小を反映する", (*ORDERED_HOM, *ZXY, "le(T, ev(f, x), ev(f, y))"),
             "le(ℤ, x, y)"),
    "ZH24": ("整数から順序環へ:環準同型は順序を保つ単射", ORDERED_HOM, EMBEDDING),
    "ZH25": ("整数から順序環へ:順序を保つ単射環準同型の存在", ("IsOrderedRing(T)",),
             f"(∃ f. (IsRingHom(f, ℤ, T) ∧ ({EMBEDDING})))"),
})

