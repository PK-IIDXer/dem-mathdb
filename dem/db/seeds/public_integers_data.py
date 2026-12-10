"""Definitions and statement signatures for the public integers package."""

from dem.db.seeds.public_grothendieck_data import QUAD
from dem.types import FunctionDefinitionInput


N = "mag(ω, Add)"
NREL = f"GrRel({N})"
ABCD_W = tuple(f"{v} ∈ ω" for v in "abcd")


def zcls(x, y):
    return f"EqClass({NREL}, ⟨,⟩({x}, {y}))"


PAIR_MULT = "⟨,⟩((a · c) + (b · d), (a · d) + (b · c))"
INTEGER_DEFINITIONS = (
    ("ZPairMul", FunctionDefinitionInput, (),
     "{|} q. (∃ a. ∃ b. ∃ c. ∃ d. (a ∈ ω ∧ (b ∈ ω ∧ (c ∈ ω ∧ (d ∈ ω ∧ "
     f"q = ⟨,⟩({QUAD}, {PAIR_MULT}))))))",
     r"\mathrm{mul}_{\omega \times \omega}"),
    ("ℤ", FunctionDefinitionInput, (),
     f"ringStr(Car(Groth({N})), Opr(Groth({N})), QuotOp(ZPairMul, ω × ω, {NREL}))",
     r"\mathbb{Z}"),
    ("ιℤ", FunctionDefinitionInput, (), f"GrMap({N})", r"\iota_{\mathbb{Z}}"),
)
CANCEL_N = ("(∀ x. ∀ y. ∀ z. (x ∈ Car(mag(ω, Add)) → (y ∈ Car(mag(ω, Add)) → (z ∈ Car(mag(ω, Add)) → "
            "(op(mag(ω, Add), x, z) = op(mag(ω, Add), y, z) → x = y)))))")
Z = "ℤ"
IOTA = "ιℤ"
DIST_M = ("(∀ x. ∀ y. ∀ z. (x ∈ Car(ℤ) → (y ∈ Car(ℤ) → (z ∈ Car(ℤ) → "
          "(ev(m, ⟨,⟩(x, add(ℤ, y, z))) = add(ℤ, ev(m, ⟨,⟩(x, y)), ev(m, ⟨,⟩(x, z))) ∧ "
          "ev(m, ⟨,⟩(add(ℤ, x, y), z)) = add(ℤ, ev(m, ⟨,⟩(x, z)), ev(m, ⟨,⟩(y, z))))))))")
AGREE_M = "(∀ n. ∀ k. (n ∈ ω → (k ∈ ω → ev(m, ⟨,⟩(ev(ιℤ, n), ev(ιℤ, k))) = ev(ιℤ, n · k))))"
RSTR = "ringStr(Car(ℤ), AddOpr(ℤ), m)"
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
