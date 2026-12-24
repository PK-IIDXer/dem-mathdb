"""Definitions and statement signatures for the public reals package (M1-M7)."""

from dem.types import FunctionDefinitionInput, PredicateDefinitionInput


SEQ = "({|} u. IsMap(u, ω, Car(R)))"
CAU = "({|} u. IsCauchySeq(u, R))"
SR = "SeqRing(R)"
CR = "CauchyRing(R)"
NUL = "NullIdeal(R)"


def pointwise(operation, x, y):
    return (f"({{|}} p. (∃ n. ∃ z. (n ∈ ω ∧ (z ∈ Car(R) ∧ "
            f"(z = {operation}(R, ev({x}, n), ev({y}, n)) ∧ p = ⟨,⟩(n, z))))))")


def pointwise_neg(x):
    return (f"({{|}} p. (∃ n. ∃ z. (n ∈ ω ∧ (z ∈ Car(R) ∧ "
            f"(z = neg(R, ev({x}, n)) ∧ p = ⟨,⟩(n, z))))))")


def operation_graph(operation):
    return (f"({{|}} q. (∃ a. ∃ b. ∃ c. (a ∈ {SEQ} ∧ (b ∈ {SEQ} ∧ (c ∈ {SEQ} ∧ "
            f"(c = {pointwise(operation, 'a', 'b')} ∧ q = ⟨,⟩(⟨,⟩(a, b), c)))))))")


ADD_GRAPH = operation_graph("add")
MUL_GRAPH = operation_graph("op")


def const(value):
    return f"ω × {{}}({value})"


ZERO_SEQ, UNIT_SEQ = const("zero(R)"), const("unit(R)")


def distance(x, y):
    return f"abs(R, add(R, {x}, neg(R, {y})))"


def limit_tail(x, a, e):
    return (f"(∃ N. (N ∈ ω ∧ (∀ n. (n ∈ ω → (le(ordN, N, n) → "
            f"le(R, {distance(f'ev({x}, n)', a)}, {e}))))))")


def limit_law(x, a):
    return f"(∀ e. (e ∈ Car(R) → (lt(R, zero(R), e) → {limit_tail(x, a, 'e')})))"


def cauchy_tail(x, e):
    return (f"(∃ N. (N ∈ ω ∧ (∀ n. ∀ m. (n ∈ ω → (m ∈ ω → (le(ordN, N, n) → (le(ordN, N, m) → "
            f"le(R, {distance(f'ev({x}, n)', f'ev({x}, m)')}, {e}))))))))")


def cauchy_law(x):
    return f"(∀ e. (e ∈ Car(R) → (lt(R, zero(R), e) → {cauchy_tail(x, 'e')})))"


def limit(x, a):
    return f"IsSeqLimit({x}, {a}, R)"


def cauchy(x):
    return f"IsCauchySeq({x}, R)"


def is_seq(x):
    return f"IsMap({x}, ω, Car(R))"


# The reals are the Cauchy sequences of rationals modulo the null sequences.
QC, QN, QSR = "CauchyRing(ℚ)", "NullIdeal(ℚ)", "SeqRing(ℚ)"
QCOS = f"Cos({QN}, mag(Car({QC}), AddOpr({QC})))"
QUOT = f"QuotRing({QC}, {QN})"


def rcls(x):
    return f"EqClass({QCOS}, {x})"


def order_tail(x, y, e):
    return (f"(∃ N. (N ∈ ω ∧ (∀ n. (n ∈ ω → (le(ordN, N, n) → "
            f"le(ℚ, ev({x}, n), add(ℚ, ev({y}, n), {e})))))))")


def order_law(x, y):
    return f"(∀ e. (e ∈ Car(ℚ) → (lt(ℚ, zero(ℚ), e) → {order_tail(x, y, 'e')})))"


LEQ_BODY = (f"(∃ x. ∃ y. (x ∈ Car({QC}) ∧ (y ∈ Car({QC}) ∧ "
            f"({order_law('x', 'y')} ∧ q = ⟨,⟩({rcls('x')}, {rcls('y')})))))")
REAL_BODY = f"ordRingStr(Car({QUOT}), AddOpr({QUOT}), Opr({QUOT}), LeqR)"

def embedded(x):
    """The class of the constant sequence with value x."""
    return f"EqClass({QCOS}, {const(x)})"


IOTA_R_BODY = f"({{|}} q. (∃ x. (x ∈ Car(ℚ) ∧ q = ⟨,⟩(x, {embedded('x')}))))"

DEFINITIONS = (
    ("SeqRing", FunctionDefinitionInput, ("R",),
     f"ringStr({SEQ}, {ADD_GRAPH}, {MUL_GRAPH})", r"{#1}^{\omega}"),
    ("IsSeqLimit", PredicateDefinitionInput, ("x", "a", "R"),
     f"IsMap(x, ω, Car(R)) ∧ (a ∈ Car(R) ∧ {limit_law('x', 'a')})", r"#1 \xrightarrow{#3} #2"),
    ("IsCauchySeq", PredicateDefinitionInput, ("x", "R"),
     f"IsMap(x, ω, Car(R)) ∧ {cauchy_law('x')}", r"#1 \mathrel{\mathsf{IsCauchyIn}} #2"),
    ("CauchyRing", FunctionDefinitionInput, ("R",),
     f"RingRes(SeqRing(R), {CAU})", r"\operatorname{Cau}\left(#1\right)"),
    ("NullIdeal", FunctionDefinitionInput, ("R",),
     "{|} u. IsSeqLimit(u, zero(R), R)", r"\operatorname{Null}\left(#1\right)"),
    ("LeqR", FunctionDefinitionInput, (), f"({{|}} q. {LEQ_BODY})", r"\mathrm{Leq}_{\mathbb{R}}"),
    ("ℝ", FunctionDefinitionInput, (), REAL_BODY, r"\mathbb{R}"),
    ("ιℝ", FunctionDefinitionInput, (), IOTA_R_BODY, r"\iota_{\mathbb{R}}"),
)

RING, CRING = "IsRing(R)", "IsCommRing(R)"
ORING, OFIELD = "IsOrderedRing(R)", "IsOrderedField(R)"


def inside(carrier, *names):
    return tuple(f"{name} ∈ {carrier}" for name in names)


def car(*names):
    return inside("Car(R)", *names)


def seqs(*names):
    return inside(f"Car({SR})", *names)


def cauchys(*names):
    return inside(f"Car({CR})", *names)


def le(x, y):
    return f"le(R, {x}, {y})"


def positive(x):
    return f"lt(R, zero(R), {x})"


def sub(x, y):
    return f"add(R, {x}, neg(R, {y}))"


def size(x):
    return f"abs(R, {x})"


def add(x, y):
    return f"add(R, {x}, {y})"


def mul(x, y):
    return f"op(R, {x}, {y})"


GRAPH3 = ("({|} q. (∃ a. ∃ b. ∃ c. (a ∈ X ∧ (b ∈ X ∧ (c ∈ X ∧ "
          "(φ³(a, b, c) ∧ q = ⟨,⟩(⟨,⟩(a, b), c)))))))")
TOTAL3 = "(∀ a. ∀ b. (a ∈ X → (b ∈ X → (∃! c. (c ∈ X ∧ φ³(a, b, c))))))"
PAIR_CONDITION = "(∃ a. ∃ b. (a ∈ X ∧ (b ∈ X ∧ (z = ⟨,⟩(a, b) ∧ φ³(a, b, w)))))"
PAIR_GRAPH = ("({|} q. (∃ z. ∃ w. (z ∈ X × X ∧ (w ∈ X ∧ (" + PAIR_CONDITION
              + " ∧ q = ⟨,⟩(z, w))))))")


def total(operation):
    return (f"(∀ a. ∀ b. (a ∈ {SEQ} → (b ∈ {SEQ} → (∃! c. (c ∈ {SEQ} ∧ "
            f"c = {pointwise(operation, 'a', 'b')})))))")


TWO_SEQS = (is_seq("x"), is_seq("y"))
ADDITIVE_SR = f"mag(Car({SR}), AddOpr({SR}))"
ADDITIVE_CR = f"mag(Car({CR}), AddOpr({CR}))"
XYZ = ("x", "y", "z")


def both_laws(operation, structure, unit, x):
    return (f"{operation}({structure}, {unit}, {x}) = {x} ∧ "
            f"{operation}({structure}, {x}, {unit}) = {x}")


M1 = {
    "SE1": ("数列:数列全体の集合性", (), f"IsSet({SEQ})"),
    "SE2": ("数列:数列全体の所属", (), f"(x ∈ {SEQ} ↔ {is_seq('x')})"),
    "SE3": ("数列:値は台の元", (is_seq("x"), "n ∈ ω"), "ev(x, n) ∈ Car(R)"),
    "SE4": ("数列:定数列は写像", car("c"), is_seq(const("c"))),
    "SE5": ("数列:定数列の値", (*car("c"), "n ∈ ω"), f"ev({const('c')}, n) = c"),
    "SE6": ("数列:項ごとの和は数列", (RING, *TWO_SEQS), is_seq(pointwise("add", "x", "y"))),
    "SE7": ("数列:項ごとの積は数列", (RING, *TWO_SEQS), is_seq(pointwise("op", "x", "y"))),
    "SE8": ("数列:項ごとの加法逆元は数列", (RING, is_seq("x")), is_seq(pointwise_neg("x"))),
    "SE9": ("数列:項ごとの和の値", (RING, *TWO_SEQS, "n ∈ ω"),
            f"ev({pointwise('add', 'x', 'y')}, n) = {add('ev(x, n)', 'ev(y, n)')}"),
    "SE10": ("数列:項ごとの積の値", (RING, *TWO_SEQS, "n ∈ ω"),
             f"ev({pointwise('op', 'x', 'y')}, n) = {mul('ev(x, n)', 'ev(y, n)')}"),
    "SE11": ("数列:項ごとの加法逆元の値", (RING, is_seq("x"), "n ∈ ω"),
             f"ev({pointwise_neg('x')}, n) = neg(R, ev(x, n))"),
    "BG1": ("二項グラフ:対の条件で作るグラフとの一致", ("IsSet(X)",), f"{PAIR_GRAPH} = {GRAPH3}"),
    "BG2": ("二項グラフ:対ごとの値の一意存在", ("IsSet(X)", TOTAL3),
            f"(∀ z. (z ∈ X × X → (∃! w. (w ∈ X ∧ {PAIR_CONDITION}))))"),
    "BG3": ("二項グラフ:写像である", ("IsSet(X)", TOTAL3), f"IsMap({GRAPH3}, X × X, X)"),
    "BG4": ("二項グラフ:値", ("IsSet(X)", TOTAL3, "a ∈ X", "b ∈ X", "c ∈ X", "φ³(a, b, c)"),
            f"ev({GRAPH3}, ⟨,⟩(a, b)) = c"),
    "SR1": ("数列環:和の値の一意存在", (RING,), total("add")),
    "SR2": ("数列環:積の値の一意存在", (RING,), total("op")),
    "SR3": ("数列環:和のグラフは写像", (RING,), f"IsMap({ADD_GRAPH}, {SEQ} × {SEQ}, {SEQ})"),
    "SR4": ("数列環:積のグラフは写像", (RING,), f"IsMap({MUL_GRAPH}, {SEQ} × {SEQ}, {SEQ})"),
    "SR5": ("数列環:台", (RING,), f"Car({SR}) = {SEQ}"),
    "SR6": ("数列環:加法のグラフ", (RING,), f"AddOpr({SR}) = {ADD_GRAPH}"),
    "SR7": ("数列環:乗法のグラフ", (RING,), f"Opr({SR}) = {MUL_GRAPH}"),
    "SR8": ("数列環:台の元は数列", (RING, *seqs("x")), is_seq("x")),
    "SR9": ("数列環:数列は台の元", (RING, is_seq("x")), f"x ∈ Car({SR})"),
    "SR10": ("数列環:和", (RING, *seqs("x", "y")), f"add({SR}, x, y) = {pointwise('add', 'x', 'y')}"),
    "SR11": ("数列環:積", (RING, *seqs("x", "y")), f"op({SR}, x, y) = {pointwise('op', 'x', 'y')}"),
    "SR12": ("数列環:和の値", (RING, *seqs("x", "y"), "n ∈ ω"),
             f"ev(add({SR}, x, y), n) = {add('ev(x, n)', 'ev(y, n)')}"),
    "SR13": ("数列環:積の値", (RING, *seqs("x", "y"), "n ∈ ω"),
             f"ev(op({SR}, x, y), n) = {mul('ev(x, n)', 'ev(y, n)')}"),
    "SR14": ("数列環:和は台の元", (RING, *seqs("x", "y")), f"add({SR}, x, y) ∈ Car({SR})"),
    "SR15": ("数列環:積は台の元", (RING, *seqs("x", "y")), f"op({SR}, x, y) ∈ Car({SR})"),
    "SR16": ("数列環:外延性", (RING, *seqs("x", "y"), "(∀ n. (n ∈ ω → ev(x, n) = ev(y, n)))"), "x = y"),
    "SR17": ("数列環:定数列は台の元", (RING, *car("c")), f"{const('c')} ∈ Car({SR})"),
    "SR18": ("数列環:加法の結合律", (RING, *seqs(*XYZ)),
             f"add({SR}, add({SR}, x, y), z) = add({SR}, x, add({SR}, y, z))"),
    "SR19": ("数列環:乗法の結合律", (RING, *seqs(*XYZ)),
             f"op({SR}, op({SR}, x, y), z) = op({SR}, x, op({SR}, y, z))"),
    "SR20": ("数列環:加法の可換律", (RING, *seqs("x", "y")), f"add({SR}, x, y) = add({SR}, y, x)"),
    "SR21": ("数列環:乗法の可換律", (CRING, *seqs("x", "y")), f"op({SR}, x, y) = op({SR}, y, x)"),
    "SR22": ("数列環:左分配律", (RING, *seqs(*XYZ)),
             f"op({SR}, x, add({SR}, y, z)) = add({SR}, op({SR}, x, y), op({SR}, x, z))"),
    "SR23": ("数列環:右分配律", (RING, *seqs(*XYZ)),
             f"op({SR}, add({SR}, x, y), z) = add({SR}, op({SR}, x, z), op({SR}, y, z))"),
    "SR24": ("数列環:零の定数列は加法の単位元", (RING, *seqs("x")),
             both_laws("add", SR, ZERO_SEQ, "x")),
    "SR25": ("数列環:一の定数列は乗法の単位元", (RING, *seqs("x")),
             both_laws("op", SR, UNIT_SEQ, "x")),
    "SR26": ("数列環:項ごとの加法逆元との和", (RING, *seqs("x")),
             f"{pointwise_neg('x')} ∈ Car({SR}) ∧ "
             f"(add({SR}, x, {pointwise_neg('x')}) = {ZERO_SEQ} ∧ "
             f"add({SR}, {pointwise_neg('x')}, x) = {ZERO_SEQ})"),
    "SR27": ("数列環:加法の半群", (RING,), f"IsSemigroup({ADDITIVE_SR})"),
    "SR28": ("数列環:加法の単位元の法則", (RING,),
             f"{ZERO_SEQ} ∈ Car({ADDITIVE_SR}) ∧ (∀ x. (x ∈ Car({ADDITIVE_SR}) → "
             f"({both_laws('op', ADDITIVE_SR, ZERO_SEQ, 'x')})))"),
    "SR29": ("数列環:零元", (RING,), f"zero({SR}) = {ZERO_SEQ}"),
    "SR30": ("数列環:加法の可換群", (RING,), f"IsAbelianGroup({ADDITIVE_SR})"),
    "SR31": ("数列環:乗法の半群", (RING,), f"IsSemigroup({SR})"),
    "SR32": ("数列環:乗法の単位元の法則", (RING,),
             f"{UNIT_SEQ} ∈ Car({SR}) ∧ (∀ x. (x ∈ Car({SR}) → ({both_laws('op', SR, UNIT_SEQ, 'x')})))"),
    "SR33": ("数列環:単位元", (RING,), f"unit({SR}) = {UNIT_SEQ}"),
    "SR34": ("数列環:環である", (RING,), f"IsRing({SR})"),
    "SR35": ("数列環:可換環である", (CRING,), f"IsCommRing({SR})"),
    "SR36": ("数列環:加法の逆元", (RING, *seqs("x")), f"neg({SR}, x) = {pointwise_neg('x')}"),
    "SR37": ("数列環:加法の逆元は台の元", (RING, *seqs("x")), f"neg({SR}, x) ∈ Car({SR})"),
    "SR38": ("数列環:加法の逆元の値", (RING, *seqs("x"), "n ∈ ω"),
             f"ev(neg({SR}, x), n) = neg(R, ev(x, n))"),
    "RC1": ("部分環:可換環の部分環は可換環", (CRING, "IsSubring(S, R)"), "IsCommRing(RingRes(R, S))"),
}

ABC = car("a", "b", "c")
XPYQ = car("x", "y", "p", "q")
LIM_X = (OFIELD, limit("x", "a"))
LIM_XY = (OFIELD, limit("x", "a"), limit("y", "b"))
NAT_BOUND = ("(∃ k. (k ∈ ω ∧ (∀ n. (n ∈ ω → (le(ordN, k, n) → "
             "(le(ordN, N, n) ∧ le(ordN, M, n)))))))")


def witness_with_sum(total_value):
    return f"(∃ d. (d ∈ Car(R) ∧ (lt(R, zero(R), d) ∧ {total_value} = e)))"


def bound_below(k):
    return (f"(∃ M. (M ∈ Car(R) ∧ (∀ n. (n ∈ {k} → le(R, abs(R, ev(x, n)), M)))))")


BOUNDED = ("(∃ M. (M ∈ Car(R) ∧ (lt(R, zero(R), M) ∧ "
           "(∀ n. (n ∈ ω → le(R, abs(R, ev(x, n)), M))))))")

M2 = {
    # Arithmetic in the coefficient ring.
    "OA1": ("順序環:大小の辺々の和", (ORING, *XPYQ, le("x", "p"), le("y", "q")),
            le(add("x", "y"), add("p", "q"))),
    "OA2": ("環:加法の四項の入れ替え", (RING, *car("x", "y", "z", "w")),
            "add(R, add(R, x, y), add(R, z, w)) = add(R, add(R, x, z), add(R, y, w))"),
    "OA3": ("環:和の加法逆元", (RING, *car("a", "b")), "neg(R, add(R, a, b)) = add(R, neg(R, a), neg(R, b))"),
    "OA4": ("環:和の差は差の和", (RING, *car("x", "y", "a", "b")),
            f"{sub(add('x', 'y'), add('a', 'b'))} = {add(sub('x', 'a'), sub('y', 'b'))}"),
    "OA5": ("環:差の連結", (RING, *ABC), f"{add(sub('a', 'b'), sub('b', 'c'))} = {sub('a', 'c')}"),
    "OA6": ("環:差に引いた元を足す", (RING, *car("a", "b")), f"{add(sub('a', 'b'), 'b')} = a"),
    "OA7": ("環:差が零なら等しい", (RING, *car("a", "b"), f"{sub('a', 'b')} = zero(R)"), "a = b"),
    "OA8": ("環:積の差の分解", (RING, *car("x", "y", "a", "b")),
            f"{sub(mul('x', 'y'), mul('a', 'b'))} = {add(mul('x', sub('y', 'b')), mul(sub('x', 'a'), 'b'))}"),
    "OA9": ("絶対値:差の向きを変えても同じ", (ORING, *car("a", "b")),
            f"{distance('a', 'b')} = {distance('b', 'a')}"),
    "OA10": ("絶対値:差の三角不等式", (ORING, *ABC, *car("p", "q"), le(distance("a", "b"), "p"),
             le(distance("b", "c"), "q")), le(distance("a", "c"), add("p", "q"))),
    "OA11": ("順序環:非負の元を掛けても大小は保たれる", (ORING, *ABC, le("zero(R)", "c"), le("a", "b")),
             f"{le(mul('c', 'a'), mul('c', 'b'))} ∧ {le(mul('a', 'c'), mul('b', 'c'))}"),
    "OA12": ("絶対値:積の上からの評価", (ORING, *XPYQ, le(size("x"), "p"), le(size("y"), "q")),
             le(size(mul("x", "y")), mul("p", "q"))),
    "OA13": ("絶対値:積の差の評価",
             (ORING, *car("x", "y", "a", "b", "M", "d"), le(size("x"), "M"), le(size("b"), "M"),
              le(distance("x", "a"), "d"), le(distance("y", "b"), "d")),
             le(distance(mul("x", "y"), mul("a", "b")), add(mul("M", "d"), mul("M", "d")))),
    "OA14": ("順序体:正の元の半分", (OFIELD, *car("e"), positive("e")),
             witness_with_sum("add(R, d, d)")),
    "OA15": ("順序体:積の和が与えた正の元になる正の元", (OFIELD, *car("M", "e"), positive("M"), positive("e")),
             witness_with_sum("add(R, op(R, M, d), op(R, M, d))")),
    "OA16": ("順序体:どの正の元以下でもある元は非正",
             (OFIELD, *car("c"), "(∀ e. (e ∈ Car(R) → (lt(R, zero(R), e) → le(R, c, e))))"),
             le("c", "zero(R)")),
    "NB1": ("数列:二つの番号より先の番号", ("N ∈ ω", "M ∈ ω"), NAT_BOUND),

    # Limits.
    "LM1": ("数列の極限:数列と極限値", (limit("x", "a"),), f"{is_seq('x')} ∧ a ∈ Car(R)"),
    "LM2": ("数列の極限:番号の存在", (limit("x", "a"), *car("e"), positive("e")), limit_tail("x", "a", "e")),
    "LM3": ("数列の極限:導入", (is_seq("x"), *car("a"), limit_law("x", "a")), limit("x", "a")),
    "LM4": ("数列の極限:一意性", (OFIELD, limit("x", "a"), limit("x", "b")), "a = b"),
    "LM5": ("数列の極限:定数列", (ORING, *car("c")), limit(const("c"), "c")),
    "LM6": ("数列の極限:和", LIM_XY, limit(f"add({SR}, x, y)", add("a", "b"))),
    "LM7": ("数列の極限:加法逆元", (ORING, limit("x", "a")), limit(f"neg({SR}, x)", "neg(R, a)")),
    "LM8": ("数列の極限:差", LIM_XY, limit(f"add({SR}, x, neg({SR}, y))", sub("a", "b"))),
    "LM9": ("数列の極限:大小の保存", (*LIM_XY, "(∀ n. (n ∈ ω → le(R, ev(x, n), ev(y, n))))"), le("a", "b")),
    "LM10": ("数列の極限:収束列はコーシー列", LIM_X, cauchy("x")),

    # Cauchy sequences.
    "CS1": ("コーシー列:数列である", (cauchy("x"),), is_seq("x")),
    "CS2": ("コーシー列:番号の存在", (cauchy("x"), *car("e"), positive("e")), cauchy_tail("x", "e")),
    "CS3": ("コーシー列:導入", (is_seq("x"), cauchy_law("x")), cauchy("x")),
    "CS4": ("コーシー列:有限個の項の上界", (ORING, is_seq("x"), "k ∈ ω"), bound_below("k")),
    "CS5": ("コーシー列:有界である", (ORING, cauchy("x")), BOUNDED),
    "CS6": ("コーシー列:定数列", (OFIELD, *car("c")), cauchy(const("c"))),
    "CS7": ("コーシー列:和で閉じる", (OFIELD, cauchy("x"), cauchy("y")), cauchy(f"add({SR}, x, y)")),
    "CS8": ("コーシー列:加法逆元で閉じる", (ORING, cauchy("x")), cauchy(f"neg({SR}, x)")),
    "CS9": ("コーシー列:積で閉じる", (OFIELD, cauchy("x"), cauchy("y")), cauchy(f"op({SR}, x, y)")),
    "CS10": ("コーシー列:全体の集合性", (), f"IsSet({CAU})"),
    "CS11": ("コーシー列:全体の所属", (), f"(x ∈ {CAU} ↔ {cauchy('x')})"),
    "LM11": ("数列の極限:積", LIM_XY, limit(f"op({SR}, x, y)", mul("a", "b"))),
    "CS12": ("コーシー列:数列環の部分群", (OFIELD,), f"IsSubgroup({CAU}, {ADDITIVE_SR})"),
    "CS13": ("コーシー列:数列環の部分環", (OFIELD,), f"IsSubring({CAU}, {SR})"),

    # The Cauchy ring, with evaluation rules that hide the restriction.
    "CR1": ("コーシー列環:台", (OFIELD,), f"Car({CR}) = {CAU}"),
    "CR2": ("コーシー列環:可換環である", (OFIELD,), f"IsCommRing({CR})"),
    "CR3": ("コーシー列環:所属", (OFIELD,), f"(x ∈ Car({CR}) ↔ {cauchy('x')})"),
    "CR4": ("コーシー列環:元は数列環の元", (OFIELD, *cauchys("x")), f"x ∈ Car({SR})"),
    "CR5": ("コーシー列環:和", (OFIELD, *cauchys("x", "y")), f"add({CR}, x, y) = add({SR}, x, y)"),
    "CR6": ("コーシー列環:積", (OFIELD, *cauchys("x", "y")), f"op({CR}, x, y) = op({SR}, x, y)"),
    "CR7": ("コーシー列環:零元", (OFIELD,), f"zero({CR}) = {ZERO_SEQ}"),
    "CR8": ("コーシー列環:単位元", (OFIELD,), f"unit({CR}) = {UNIT_SEQ}"),
    "CR9": ("コーシー列環:加法の逆元", (OFIELD, *cauchys("x")), f"neg({CR}, x) = neg({SR}, x)"),
    "CR10": ("コーシー列環:和の値", (OFIELD, *cauchys("x", "y"), "n ∈ ω"),
             f"ev(add({CR}, x, y), n) = {add('ev(x, n)', 'ev(y, n)')}"),
    "CR11": ("コーシー列環:積の値", (OFIELD, *cauchys("x", "y"), "n ∈ ω"),
             f"ev(op({CR}, x, y), n) = {mul('ev(x, n)', 'ev(y, n)')}"),
    "CR12": ("コーシー列環:加法の逆元の値", (OFIELD, *cauchys("x"), "n ∈ ω"),
             f"ev(neg({CR}, x), n) = neg(R, ev(x, n))"),
    "CR13": ("コーシー列環:定数列は台の元", (OFIELD, *car("c")), f"{const('c')} ∈ Car({CR})"),

    # Null sequences.
    "NL0": ("零列:全体の集合性", (), f"IsSet({NUL})"),
    "NL1": ("零列:所属", (), f"(x ∈ {NUL} ↔ {limit('x', 'zero(R)')})"),
    "NL2": ("零列:コーシー列環に含まれる", (OFIELD,), f"{NUL} ⊂ Car({CR})"),
    "NL3": ("零列:コーシー列環の加法の部分群", (OFIELD,), f"IsSubgroup({NUL}, {ADDITIVE_CR})"),
    "NL4": ("零列:コーシー列との積は零列", (OFIELD, *cauchys("x"), f"y ∈ {NUL}"), f"op({CR}, x, y) ∈ {NUL}"),
    "NL5": ("零列:コーシー列環のイデアル", (OFIELD,), f"IsIdeal({NUL}, {CR})"),
    "NL6": ("零列:差が零列となる条件", (OFIELD, *cauchys("x", "y")),
            f"(add({CR}, neg({CR}, x), y) ∈ {NUL} ↔ "
            f"{limit(f'add({SR}, y, neg({SR}, x))', 'zero(R)')})"),
}

def qcs(*names):
    return inside(f"Car({QC})", *names)


def qs(*names):
    return inside("Car(ℚ)", *names)


def reals(*names):
    return inside("Car(ℝ)", *names)


def qpositive(x):
    return f"lt(ℚ, zero(ℚ), {x})"


def null_limit(term):
    return f"IsSeqLimit({term}, zero(ℚ), ℚ)"


def qdiff(x, y):
    """The sequence y - x."""
    return f"add({QSR}, {y}, neg({QSR}, {x}))"


def over_q(text):
    """Instantiate a coefficient-ring text at ℚ."""
    return text.replace("(R,", "(ℚ,").replace("(R)", "(ℚ)")


def same_class(x, y):
    return f"{rcls(x)} = {rcls(y)}"


def rle(x, y):
    return f"le(ℝ, {x}, {y})"


def rpositive(x):
    return f"lt(ℝ, zero(ℝ), {x})"


def cle(x, y):
    return rle(rcls(x), rcls(y))


def eventual_from(N, body):
    return f"(∀ n. (n ∈ ω → (le(ordN, {N}, n) → {body})))"


def bounded_from_below(term):
    return (f"(∃ c. ∃ N. (c ∈ Car(ℚ) ∧ ({qpositive('c')} ∧ (N ∈ ω ∧ "
            f"{eventual_from('N', f'le(ℚ, c, {term})')}))))")


SEPARATED = bounded_from_below("abs(ℚ, ev(x, n))")
POSITIVE = bounded_from_below("ev(x, n)")


def separation_data(term):
    return (*qcs("x"), *qs("c"), qpositive("c"), "N ∈ ω", eventual_from("N", f"le(ℚ, c, {term})"))


SEPARATION = separation_data("abs(ℚ, ev(x, n))")
RECIPROCAL = ("((ev(x, n) = zero(ℚ) ∧ z = zero(ℚ)) ∨ "
              "(¬(ev(x, n) = zero(ℚ)) ∧ z = inv(ℚ, ev(x, n))))")
INV_SEQ = (f"({{|}} p. (∃ n. ∃ z. (n ∈ ω ∧ (z ∈ Car(ℚ) ∧ "
           f"({RECIPROCAL} ∧ p = ⟨,⟩(n, z))))))")
UNIT_Q, ZERO_Q = const("unit(ℚ)"), const("zero(ℚ)")


def right_inverse(x):
    return f"(∃ y. (y ∈ Car(ℝ) ∧ op(ℝ, {x}, y) = unit(ℝ)))"


def one_sided(N, first, second):
    return eventual_from(N, f"le(ℚ, {first}, {second})")


def either_sign(N):
    return f"({one_sided(N, 'zero(ℚ)', 'ev(x, n)')} ∨ {one_sided(N, 'ev(x, n)', 'zero(ℚ)')})"


EVENTUAL_SIGN = f"(∃ N. (N ∈ ω ∧ {either_sign('N')}))"
NEAR_PIVOT = eventual_from("N", "le(ℚ, abs(ℚ, add(ℚ, ev(x, n), neg(ℚ, ev(x, N)))), d)")
INVERSE_DIFF = sub("inv(R, a)", "inv(R, b)")

M3 = {
    # Further arithmetic in the coefficient ring.
    "OA17": ("環:零を引いても元は変わらない", (RING, *car("a")), "add(R, a, neg(R, zero(R))) = a"),
    "OA18": ("順序体:絶対値が正の下界を持つ元の逆元の評価",
             (OFIELD, *car("a", "c"), positive("c"), le("c", size("a"))),
             f"¬(a = zero(R)) ∧ {le(size('inv(R, a)'), 'inv(R, c)')}"),
    "OA19": ("順序体:逆元の差の分解",
             (OFIELD, *car("a", "b"), "¬(a = zero(R))", "¬(b = zero(R))"),
             f"{INVERSE_DIFF} = {mul(mul('inv(R, a)', 'inv(R, b)'), sub('b', 'a'))}"),
    "OA20": ("順序体:逆元の差の評価",
             (OFIELD, *car("a", "b", "c", "d"), positive("c"), le("c", size("a")), le("c", size("b")),
              le(distance("a", "b"), "d")),
             le(distance("inv(R, a)", "inv(R, b)"), mul(mul("inv(R, c)", "inv(R, c)"), "d"))),
    "OA21": ("順序環:非負の元はその二倍以下", (ORING, *car("a"), le("zero(R)", "a")),
             le("a", add("a", "a"))),

    # The record of the reals.
    "RE1": ("実数の構成:コーシー列の類は商環の元", qcs("x"), f"{rcls('x')} ∈ Car({QUOT})"),
    "RE2": ("実数の構成:順序の元は商環の台の直積の元", (LEQ_BODY,), f"q ∈ Car({QUOT}) × Car({QUOT})"),
    "RE3": ("実数の構成:順序の集合性", (), "IsSet(LeqR)"),
    "RE4": ("実数:台は商環の台", (), f"Car(ℝ) = Car({QUOT})"),
    "RE5": ("実数:加法は商環の加法", (), f"AddOpr(ℝ) = AddOpr({QUOT})"),
    "RE6": ("実数:乗法は商環の乗法", (), f"Opr(ℝ) = Opr({QUOT})"),
    "RE7": ("実数:順序の成分", (), "OrdRel(ℝ) = LeqR"),
    "RE8": ("実数:可換環である", (), "IsCommRing(ℝ)"),

    # Evaluation rules on classes, which hide the quotient construction.
    "RK1": ("実数:コーシー列の類は実数", qcs("x"), f"{rcls('x')} ∈ Car(ℝ)"),
    "RK2": ("実数:元はコーシー列の類で表される", (),
            f"(z ∈ Car(ℝ) ↔ (∃ x. (x ∈ Car({QC}) ∧ z = {rcls('x')})))"),
    "RK3": ("実数:類が等しいのは差が零列のとき", qcs("x", "y"),
            f"({same_class('x', 'y')} ↔ {null_limit(qdiff('x', 'y'))})"),
    "RK4": ("実数:類の和", qcs("x", "y"),
            f"add(ℝ, {rcls('x')}, {rcls('y')}) = {rcls(f'add({QC}, x, y)')}"),
    "RK5": ("実数:類の積", qcs("x", "y"),
            f"op(ℝ, {rcls('x')}, {rcls('y')}) = {rcls(f'op({QC}, x, y)')}"),
    "RK6": ("実数:零元は零の定数列の類", (), f"zero(ℝ) = {rcls(ZERO_Q)}"),
    "RK7": ("実数:単位元は一の定数列の類", (), f"unit(ℝ) = {rcls(UNIT_Q)}"),
    "RK8": ("実数:類の加法の逆元", qcs("x"), f"neg(ℝ, {rcls('x')}) = {rcls(f'neg({QC}, x)')}"),
    "RK9": ("実数:類が零元となる条件", qcs("x"), f"({rcls('x')} = zero(ℝ) ↔ x ∈ {QN})"),
    "RK10": ("実数:零元と単位元は異なる", (), "¬(zero(ℝ) = unit(ℝ))"),

    # A Cauchy sequence that is not null stays away from zero.
    "SZ1": ("実数:零から分離しない列の末尾は零に近い",
            (*qcs("x"), *qs("e"), qpositive("e"), f"¬({SEPARATED})"),
            over_q(limit_tail("x", "zero(R)", "e"))),
    "SZ2": ("実数:零列でないコーシー列は零から分離する", (*qcs("x"), f"¬(x ∈ {QN})"), SEPARATED),
    "SZ3": ("実数:零から分離した末尾の項は零でない", SEPARATION,
            eventual_from("N", "¬(ev(x, n) = zero(ℚ))")),

    # The termwise reciprocal.
    "IV1": ("逆数列:写像である", ("IsMap(x, ω, Car(ℚ))",), f"IsMap({INV_SEQ}, ω, Car(ℚ))"),
    "IV2": ("逆数列:零でない項の値", ("IsMap(x, ω, Car(ℚ))", "n ∈ ω", "¬(ev(x, n) = zero(ℚ))"),
            f"ev({INV_SEQ}, n) = inv(ℚ, ev(x, n))"),
    "IV3": ("逆数列:コーシー列である", SEPARATION, f"IsCauchySeq({INV_SEQ}, ℚ)"),
    "IV4": ("逆数列:元との積と一との差は零列", SEPARATION,
            null_limit(f"add({QSR}, {UNIT_Q}, neg({QSR}, op({QSR}, x, {INV_SEQ})))")),
    "IV5": ("逆数列:分離した類は右逆元を持つ", SEPARATION, right_inverse(rcls("x"))),
    "RF1": ("実数:零でない元は右逆元を持つ", (*reals("z"), "¬(z = zero(ℝ))"), right_inverse("z")),
    "RF2": ("実数:体である", (), "IsField(ℝ)"),
    "RF3": ("実数:零でない類は可逆", (*qcs("x"), f"¬({rcls('x')} = zero(ℝ))"),
            f"IsInvertible(ℝ, {rcls('x')})"),
}

LE_XY = (*qcs("x", "y"), cle("x", "y"))
TOTAL_XY = f"{cle('x', 'y')} ∨ {cle('y', 'x')}"

M4 = {
    # Order arithmetic in the coefficient ring.
    "OA22": ("順序環:差の上界から元の上界", (ORING, *car("a", "b", "e"), le(sub("a", "b"), "e")),
             le("a", add("b", "e"))),
    "OA23": ("順序環:元の上界から差の上界", (ORING, *car("a", "b", "e"), le("a", add("b", "e"))),
             le(sub("a", "b"), "e")),
    "OA24": ("順序環:差が零に近ければ上から抑えられる",
             (ORING, *car("a", "b", "e"), le(distance(sub("a", "b"), "zero(R)"), "e")),
             le("a", add("b", "e"))),
    "OA25": ("順序環:互いに上から抑えられる二元の差は零に近い",
             (ORING, *car("a", "b", "e"), le("a", add("b", "e")), le("b", add("a", "e"))),
             le(distance(sub("b", "a"), "zero(R)"), "e")),
    "OA26": ("順序環:非負の元を足した側も上界", (ORING, *car("a", "b", "e"), le("a", "b"), le("zero(R)", "e")),
             le("a", add("b", "e"))),
    "OA27": ("順序環:加える元を持つ上からの評価の連結",
             (ORING, *car("a", "b", "c", "p", "q"), le("a", add("b", "p")), le("b", add("c", "q"))),
             le("a", add("c", add("q", "p")))),
    "OA28": ("順序環:加える元を持つ上からの評価は和で保たれる",
             (ORING, *car("a", "b", "f", "e"), le("a", add("b", "e"))),
             le(add("a", "f"), add(add("b", "f"), "e"))),
    "OA29": ("順序環:絶対値が大きく下に寄りすぎない元は正の側",
             (ORING, *car("a", "d"), positive("d"), le(add("d", "d"), size("a")),
              le("zero(R)", add("a", "d"))),
             le(add("d", "d"), "a")),
    "OA30": ("順序環:大きい非負の元に近い元の下界",
             (ORING, *car("a", "b", "d"), le(add("d", "d"), size("a")), le(distance("b", "a"), "d"),
              le("zero(R)", "a")),
             le("d", "b")),
    "OA31": ("順序環:大きい非正の元に近い元の上界",
             (ORING, *car("a", "b", "d"), le(add("d", "d"), size("a")), le(distance("b", "a"), "d"),
              le("a", "zero(R)")),
             le("b", "neg(R, d)")),
    "OA32": ("順序環:非負の下界どうしの積は積の下界",
             (ORING, *car("a", "b", "c", "d"), le("zero(R)", "c"), le("zero(R)", "d"), le("c", "a"),
              le("d", "b")),
             le(mul("c", "d"), mul("a", "b"))),

    # Differences of representatives.
    "DF1": ("代表列の差:コーシー列環の元", qcs("x", "y"), f"{qdiff('x', 'y')} ∈ Car({QC})"),
    "DF2": ("代表列の差:値", (*qcs("x", "y"), "n ∈ ω"),
            f"ev({qdiff('x', 'y')}, n) = add(ℚ, ev(y, n), neg(ℚ, ev(x, n)))"),

    # The order on classes.
    "LQa": ("実数の順序:左の代表元の取り替え",
            (*qcs("x", "y", "a"), same_class("x", "a"), order_law("x", "y")), order_law("a", "y")),
    "LQb": ("実数の順序:右の代表元の取り替え",
            (*qcs("x", "y", "b"), same_class("y", "b"), order_law("x", "y")), order_law("x", "b")),
    "LQ1": ("実数の順序:代表元の取り替え",
            (*qcs("x", "y", "a", "b"), same_class("x", "a"), same_class("y", "b"), order_law("x", "y")),
            order_law("a", "b")),
    "LQ2": ("実数の順序:類の対の所属", qcs("x", "y"),
            f"(⟨,⟩({rcls('x')}, {rcls('y')}) ∈ LeqR ↔ {order_law('x', 'y')})"),
    "LQ3": ("実数の順序:類の大小", qcs("x", "y"), f"({cle('x', 'y')} ↔ {order_law('x', 'y')})"),
    "LQ4": ("実数の順序:末尾の項ごとの大小",
            (*qcs("x", "y"), "N ∈ ω", one_sided("N", "ev(x, n)", "ev(y, n)")), cle("x", "y")),
    "LQ5": ("実数の順序:類の反射律", qcs("x"), cle("x", "x")),
    "LQ6": ("実数の順序:類の推移律", (*qcs("x", "y", "a"), cle("x", "y"), cle("y", "a")), cle("x", "a")),
    "LQ7": ("実数の順序:類の反対称律", (*qcs("x", "y"), cle("x", "y"), cle("y", "x")), same_class("x", "y")),
    "LQ8": ("実数の順序:反射律", reals("z"), rle("z", "z")),
    "LQ9": ("実数の順序:推移律", (*reals("x", "y", "z"), rle("x", "y"), rle("y", "z")), rle("x", "z")),
    "LQ10": ("実数の順序:反対称律", (*reals("x", "y"), rle("x", "y"), rle("y", "x")), "x = y"),
    "LQ11": ("実数の順序:台の上の関係", (), "IsRelation(LeqR, Car(ℝ), Car(ℝ))"),
    "LQ12": ("実数の順序:半順序である", (), "IsPartialOrder(LeqR, Car(ℝ))"),

    # Strict positivity is a uniform positive lower bound on a tail.
    "PT0": ("実数の正値性:正の下界を持つ列は零列でない", separation_data("ev(x, n)"), f"¬(x ∈ {QN})"),
    "PT1": ("実数の正値性:正の類は正の下界を持つ", (*qcs("x"), rpositive(rcls("x"))), POSITIVE),
    "PT2": ("実数の正値性:正の下界を持つ類は正", separation_data("ev(x, n)"), rpositive(rcls("x"))),
    "PT3": ("実数の正値性:言い換え", qcs("x"), f"({rpositive(rcls('x'))} ↔ {POSITIVE})"),

    # Linearity.
    "TL0a": ("実数の全順序性:分離した値に近い末尾は符号が定まる",
             ("IsMap(x, ω, Car(ℚ))", *qs("d"), qpositive("d"), "N ∈ ω",
              "le(ℚ, add(ℚ, d, d), abs(ℚ, ev(x, N)))", NEAR_PIVOT),
             either_sign("N")),
    "TL0": ("実数の全順序性:零列でないコーシー列は末尾の符号が定まる",
            (*qcs("x"), f"¬(x ∈ {QN})"), EVENTUAL_SIGN),
    "TL1": ("実数の全順序性:差が零列でない類の比較",
            (*qcs("x", "y"), f"¬({qdiff('x', 'y')} ∈ {QN})"), TOTAL_XY),
    "TL2": ("実数の全順序性:類の比較可能性", qcs("x", "y"), TOTAL_XY),
    "TL3": ("実数の全順序性:比較可能性", reals("x", "y"), f"{rle('x', 'y')} ∨ {rle('y', 'x')}"),
    "TL4": ("実数の全順序性:全順序構造である", (), "IsLinearOrder(ℝ)"),

    # Compatibility with the operations.
    "AC1": ("実数の順序:類の加法との両立", (*qcs("x", "y", "a"), cle("x", "y")),
            rle(f"add(ℝ, {rcls('x')}, {rcls('a')})", f"add(ℝ, {rcls('y')}, {rcls('a')})")),
    "AC2": ("実数の順序:加法との両立", (*reals("x", "y", "z"), rle("x", "y")),
            rle("add(ℝ, x, z)", "add(ℝ, y, z)")),
    "PM1": ("実数の順序:正の類の積は正",
            (*qcs("x", "y"), rpositive(rcls("x")), rpositive(rcls("y"))),
            rpositive(f"op(ℝ, {rcls('x')}, {rcls('y')})")),
    "PM2": ("実数の順序:正の元の積は正", (*reals("x", "y"), rpositive("x"), rpositive("y")),
            rpositive("op(ℝ, x, y)")),
    "RO1": ("実数:順序環である", (), "IsOrderedRing(ℝ)"),
    "RO2": ("実数:順序体である", (), "IsOrderedField(ℝ)"),
}

# ----------------------------------------------------------------------
# M5: the embedding of ℚ, the Archimedean property and density
# ----------------------------------------------------------------------
def iota(x):
    return f"ev(ιℝ, {x})"


def radd(x, y):
    return f"add(ℝ, {x}, {y})"


def rlt(x, y):
    return f"lt(ℝ, {x}, {y})"


# The graph of ιℝ in the shape produced by the map constructor.
IOTA_R_GRAPH = ("({|} q. (∃ x. ∃ y. (x ∈ Car(ℚ) ∧ (y ∈ Car(ℝ) ∧ "
                f"(y = {embedded('x')} ∧ q = ⟨,⟩(x, y))))))")
FIELD_HOM = ("IsOrderedField(F)", "IsRingHom(j, ℚ, F)")
# An Archimedean ordered field F with a ring homomorphism j : ℚ → F.
ARCH = ("IsOrderedField(F)", "IsArchimedean(F)", "IsRingHom(j, ℚ, F)")
RATIONAL_TAIL = over_q("(∀ n. ∀ m. (n ∈ ω → (m ∈ ω → (le(ordN, N, n) → (le(ordN, N, m) → "
                       f"le(R, {distance('ev(x, n)', 'ev(x, m)')}, d))))))")
NEAR_UPPER = rle(rcls("x"), radd(iota("ev(x, n)"), iota("d")))
NEAR_LOWER = rle(iota("ev(x, n)"), radd(rcls("x"), iota("d")))
STEP = iota("d")
FOUR_STEPS = radd(radd(STEP, STEP), radd(STEP, STEP))
SHIFTED = "add(ℚ, add(ℚ, p, d), d)"
BETWEEN = f"∃ q. (q ∈ Car(ℚ) ∧ ({rlt('u', iota('q'))} ∧ {rlt(iota('q'), 'v')}))"

M5 = {
    "EM0": ("実数の埋め込み:写像構成の形のグラフとの一致", (), f"ιℝ = {IOTA_R_GRAPH}"),
    "EM1": ("実数の埋め込み:写像である", (), "IsMap(ιℝ, Car(ℚ), Car(ℝ))"),
    "EM2": ("実数の埋め込み:値は定数列の類", qs("x"), f"{iota('x')} = {embedded('x')}"),
    "EC1": ("実数の埋め込み:定数列の和", qs("x", "y"),
            f"add({QC}, {const('x')}, {const('y')}) = {const('add(ℚ, x, y)')}"),
    "EC2": ("実数の埋め込み:定数列の積", qs("x", "y"),
            f"op({QC}, {const('x')}, {const('y')}) = {const('op(ℚ, x, y)')}"),
    "EM3": ("実数の埋め込み:環準同型である", (), "IsRingHom(ιℝ, ℚ, ℝ)"),
    "EM4": ("実数の埋め込み:単射である", (), "IsInjection(ιℝ, Car(ℚ), Car(ℝ))"),
    "EM5": ("実数の埋め込み:大小を保ち反映する", qs("x", "y"),
            f"(le(ℚ, x, y) ↔ {rle(iota('x'), iota('y'))})"),
    "OH1": ("有理数から順序体へ:環準同型は絶対値を保つ", (*FIELD_HOM, *qs("x")),
            "abs(F, ev(j, x)) = ev(j, abs(ℚ, x))"),
    "OH2": ("有理数から順序体へ:正の有理数の像は正", (*FIELD_HOM, *qs("x"), qpositive("x")),
            "lt(F, zero(F), ev(j, x))"),
    "OH3": ("有理数から順序体へ:環準同型は正の有理数の逆元を保つ", (*FIELD_HOM, *qs("x"), qpositive("x")),
            "ev(j, inv(ℚ, x)) = inv(F, ev(j, x))"),
    "EM6": ("実数の埋め込み:絶対値を保つ", qs("x"), f"abs(ℝ, {iota('x')}) = {iota('abs(ℚ, x)')}"),
    "AF1": ("実数:アルキメデス的である", (), "IsArchimedean(ℝ)"),
    "EM7": ("実数:稠密である", (), "IsDense(ℝ)"),
    "AF2": ("有理数:どの元より大きい整数がある", qs("x"),
            "∃ m. (m ∈ Car(ℤ) ∧ lt(ℚ, x, ev(ιℚ, m)))"),
    "AF3": ("アルキメデス順序体:どの元より大きい整数の像がある", (*ARCH, "x ∈ Car(F)"),
            "∃ m. (m ∈ Car(ℤ) ∧ lt(F, x, ev(j, ev(ιℚ, m))))"),
    "AF4a": ("順序体:正の環内自然数は正の有理数の像", (*FIELD_HOM, "x ∈ NatIn(F)", "lt(F, zero(F), x)"),
             "∃ r. (r ∈ Car(ℚ) ∧ (lt(ℚ, zero(ℚ), r) ∧ ev(j, r) = x))"),
    "AF4": ("アルキメデス順序体:どの正の元以下にも正の有理数の像がある",
            (*ARCH, "x ∈ Car(F)", "lt(F, zero(F), x)"),
            "∃ r. (r ∈ Car(ℚ) ∧ (lt(ℚ, zero(ℚ), r) ∧ le(F, ev(j, r), x)))"),
    "GC1": ("数列:有理数列と準同型の合成は数列", (*FIELD_HOM, "IsMap(f, ω, Car(ℚ))"),
            "IsMap(j ∘ f, ω, Car(F))"),
    "GC2": ("数列:有理数列と準同型の合成の値", (*FIELD_HOM, "IsMap(f, ω, Car(ℚ))", "n ∈ ω"),
            "ev(j ∘ f, n) = ev(j, ev(f, n))"),
    "EM8a": ("実数の埋め込み:コーシー列の項と類の近さ",
             (*qcs("x"), *qs("d"), "N ∈ ω", RATIONAL_TAIL, "n ∈ ω", "le(ordN, N, n)"),
             f"{NEAR_UPPER} ∧ {NEAR_LOWER}"),
    "EM8": ("実数の埋め込み:コーシー列の像はその類に収束する", qcs("x"),
            f"IsSeqLimit(ιℝ ∘ x, {rcls('x')}, ℝ)"),
    "EM9a": ("実数:近似値から間の有理数を作る",
             (*reals("u", "v"), *qs("p", "d"), qpositive("d"),
              rle(FOUR_STEPS, "add(ℝ, v, neg(ℝ, u))"),
              rle("u", radd(iota("p"), STEP)), rle(iota("p"), radd("u", STEP))),
             f"{rlt('u', iota(SHIFTED))} ∧ {rlt(iota(SHIFTED), 'v')}"),
    "EM9": ("実数:有理数は稠密に埋め込まれる", (*reals("u", "v"), rlt("u", "v")), BETWEEN),
}


# ----------------------------------------------------------------------
# M6: the rational grid and completeness
# ----------------------------------------------------------------------
def fraction(k, b):
    return f"op(ℚ, ev(ιℚ, {k}), inv(ℚ, ev(ιℚ, {b})))"


def reciprocal_of(b):
    return f"inv(ℚ, ev(ιℚ, {b}))"


def zpositive(x):
    return f"lt(ℤ, zero(ℤ), {x})"


def cuts(b, F="F", j="j"):
    """The numerators k for which k / b maps to an upper bound of A."""
    return (f"({{|}} m. (m ∈ Car(ℤ) ∧ IsUpperBound(ev({j}, {fraction('m', b)}), A, {F})))")


def grid_condition(x, y, d, F="F", j="j"):
    return (f"(∃ k. (IsLeast(k, {cuts(f'ev({d}, {x})', F, j)}, ℤ) ∧ "
            f"{y} = {fraction('k', f'ev({d}, {x})')}))")


def grid(d, F="F", j="j"):
    """n ↦ (the least k with j(k / d n) above A) / d n, as a sequence of rationals."""
    return ("({|} q. (∃ x. ∃ y. (x ∈ ω ∧ (y ∈ Car(ℚ) ∧ "
            f"({grid_condition('x', 'y', d, F, j)} ∧ q = ⟨,⟩(x, y))))))")


def positive_terms(d):
    return f"(∀ n. (n ∈ ω → {zpositive(f'ev({d}, n)')}))"


def unbounded(d):
    return ("(∀ M. (M ∈ Car(ℤ) → (∃ N. (N ∈ ω ∧ (∀ n. (n ∈ ω → (le(ordN, N, n) → "
            f"lt(ℤ, M, ev({d}, n)))))))))")


DENOMINATOR = ("b ∈ Car(ℤ)", zpositive("b"))
BOUNDED_SET = "IsBoundedAbove(A, F)"
NONEMPTY_SET = "(∃ a. a ∈ A)"
GRID = grid("d")
GRID_DATA = (*ARCH, BOUNDED_SET, NONEMPTY_SET, "IsMap(d, ω, Car(ℤ))", positive_terms("d"))
GRID_LIMIT_DATA = (*GRID_DATA, unbounded("d"))
TERM = f"ev({GRID}, n)"
STEP_N = reciprocal_of("ev(d, n)")
BELOW = f"add(ℚ, {TERM}, neg(ℚ, {STEP_N}))"
GRID_LIMIT = f"IsSeqLimit(j ∘ {GRID}, s, F)"
SUPREMUM = "IsSupremum(s, A, F)"

# The concrete denominators n + 1.
SUCCESSORS = ("({|} q. (∃ x. ∃ y. (x ∈ ω ∧ (y ∈ Car(ℤ) ∧ "
              "(y = ev(ιℤ, succ(x)) ∧ q = ⟨,⟩(x, y))))))")
REAL_GRID = grid(SUCCESSORS, "ℝ", "ιℝ")
REAL_BOUNDED = ("IsBoundedAbove(A, ℝ)", NONEMPTY_SET)
SQRT_TWO = ("∃ s. (s ∈ Car(ℝ) ∧ (lt(ℝ, zero(ℝ), s) ∧ "
            "op(ℝ, s, s) = add(ℝ, unit(ℝ), unit(ℝ))))")

M6 = {
    "OA33": ("順序体:逆元より大きい元の逆元は小さい",
             (OFIELD, *car("a", "b"), positive("a"), "lt(R, inv(R, a), b)"), le("inv(R, b)", "a")),

    # Fractions with a positive denominator.
    "GP1": ("有理格子:正の分母の性質", DENOMINATOR,
            f"ev(ιℚ, b) ∈ Car(ℚ) ∧ ({qpositive('ev(ιℚ, b)')} ∧ (¬(ev(ιℚ, b) = zero(ℚ)) ∧ "
            f"({qpositive(reciprocal_of('b'))} ∧ {reciprocal_of('b')} ∈ Car(ℚ))))"),
    "GP2": ("有理格子:格子点は有理数", ("k ∈ Car(ℤ)", *DENOMINATOR), f"{fraction('k', 'b')} ∈ Car(ℚ)"),
    "GP3": ("有理格子:分子の大小と格子点の大小",
            ("m ∈ Car(ℤ)", "k ∈ Car(ℤ)", *DENOMINATOR, "le(ℤ, m, k)"),
            f"le(ℚ, {fraction('m', 'b')}, {fraction('k', 'b')})"),
    "GP4": ("有理格子:分母の倍数の分子", ("m ∈ Car(ℤ)", *DENOMINATOR),
            f"{fraction('op(ℤ, m, b)', 'b')} = ev(ιℚ, m)"),
    "GP5": ("有理格子:一つ前の格子点", ("k ∈ Car(ℤ)", *DENOMINATOR),
            f"{fraction('add(ℤ, k, neg(ℤ, unit(ℤ)))', 'b')} = "
            f"add(ℚ, {fraction('k', 'b')}, neg(ℚ, {reciprocal_of('b')}))"),

    # The least numerator for one denominator.
    "GL1": ("有理格子:上界となる分子全体の集合性", (), f"IsSet({cuts('b')})"),
    "GL2": ("有理格子:上界となる分子全体の所属", (),
            f"(k ∈ {cuts('b')} ↔ (k ∈ Car(ℤ) ∧ IsUpperBound(ev(j, {fraction('k', 'b')}), A, F)))"),
    "GL3": ("有理格子:分子全体は整数の部分集合", (), f"{cuts('b')} ⊂ Car(ℤ)"),
    "GL4": ("有理格子:上界となる分子が存在する", (*ARCH, BOUNDED_SET, *DENOMINATOR),
            f"∃ k. k ∈ {cuts('b')}"),
    "GL5a": ("有理格子:分子の下界の構成",
             (*ARCH, BOUNDED_SET, *DENOMINATOR, "a ∈ A", "m ∈ Car(ℤ)",
              "lt(F, neg(F, a), ev(j, ev(ιℚ, m)))"),
             f"IsLowerBound(op(ℤ, neg(ℤ, m), b), {cuts('b')}, ℤ)"),
    "GL5": ("有理格子:分子全体は下に有界", (*ARCH, BOUNDED_SET, NONEMPTY_SET, *DENOMINATOR),
            f"IsBoundedBelow({cuts('b')}, ℤ)"),
    "GL6": ("有理格子:最小の分子の一意存在", (*ARCH, BOUNDED_SET, NONEMPTY_SET, *DENOMINATOR),
            f"∃! k. IsLeast(k, {cuts('b')}, ℤ)"),

    # The grid sequence.
    "GL7": ("有理格子:各項の一意存在", GRID_DATA,
            "(∀ x. (x ∈ ω → (∃! y. (y ∈ Car(ℚ) ∧ "
            f"{grid_condition('x', 'y', 'd')}))))"),
    "GL8": ("有理格子:格子列は写像", GRID_DATA, f"IsMap({GRID}, ω, Car(ℚ))"),
    "GL9": ("有理格子:格子列の項は最小の分子をもつ", (*GRID_DATA, "n ∈ ω"),
            grid_condition("n", TERM, "d")),
    "GL10": ("有理格子:格子列の項は上界", (*GRID_DATA, "n ∈ ω"), f"IsUpperBound(ev(j, {TERM}), A, F)"),
    "GL11": ("有理格子:一つ前の格子点は上界でない", (*GRID_DATA, "n ∈ ω"),
             f"¬(IsUpperBound(ev(j, {BELOW}), A, F))"),
    "GL12": ("有理格子:二つの項の大小", (*GRID_DATA, "n ∈ ω", "m ∈ ω"),
             f"le(ℚ, ev({GRID}, m), add(ℚ, {TERM}, {reciprocal_of('ev(d, m)')}))"),
    "DS1": ("有理格子:分母が非有界なら逆数はいくらでも小さい",
            ("IsMap(d, ω, Car(ℤ))", unbounded("d"), *qs("x"), qpositive("x")),
            "∃ N. (N ∈ ω ∧ (∀ n. (n ∈ ω → (le(ordN, N, n) → "
            f"le(ℚ, {STEP_N}, x)))))"),
    "GL13a": ("有理格子:細かい二項の差",
              (*GRID_DATA, "n ∈ ω", "m ∈ ω", *qs("e"), f"le(ℚ, {STEP_N}, e)",
               f"le(ℚ, {reciprocal_of('ev(d, m)')}, e)"),
              f"le(ℚ, abs(ℚ, add(ℚ, {TERM}, neg(ℚ, ev({GRID}, m)))), e)"),
    "GL13": ("有理格子:格子列はコーシー列", GRID_LIMIT_DATA, f"IsCauchySeq({GRID}, ℚ)"),

    # The limit of the grid sequence is the supremum.
    "GL14a": ("有理格子:項は上界より刻み幅以上は超えない",
              (*GRID_DATA, "IsUpperBound(u, A, F)", "n ∈ ω"),
              f"le(F, ev(j, {TERM}), add(F, u, ev(j, {STEP_N})))"),
    "GL14b": ("有理格子:上限の近くの項",
              (*GRID_DATA, SUPREMUM, "n ∈ ω", "e ∈ Car(F)", "lt(F, zero(F), e)",
               f"le(F, ev(j, {STEP_N}), e)"),
              f"le(F, abs(F, add(F, ev(j, {TERM}), neg(F, s))), e)"),
    "GL14": ("有理格子:上限は格子列の像の極限", (*GRID_LIMIT_DATA, SUPREMUM), GRID_LIMIT),
    "GL15a": ("有理格子:極限は上界", (*GRID_DATA, GRID_LIMIT), "IsUpperBound(s, A, F)"),
    "GL15b": ("有理格子:極限と上界の差の評価",
              (*GRID_DATA, "s ∈ Car(F)", "IsUpperBound(u, A, F)", "n ∈ ω", "h ∈ Car(F)",
               f"le(F, abs(F, add(F, ev(j, {TERM}), neg(F, s))), h)", f"le(F, ev(j, {STEP_N}), h)"),
              "le(F, add(F, s, neg(F, u)), add(F, h, h))"),
    "GL15c": ("有理格子:極限はどの上界以下", (*GRID_LIMIT_DATA, GRID_LIMIT, "IsUpperBound(u, A, F)"),
              "le(F, s, u)"),
    "GL15": ("有理格子:格子列の像の極限は上限", (*GRID_LIMIT_DATA, GRID_LIMIT), SUPREMUM),
    "GL16": ("有理格子:格子列の像の極限と上限の一致", GRID_LIMIT_DATA, f"({GRID_LIMIT} ↔ {SUPREMUM})"),

    # The denominators n + 1.
    "DS2": ("有理格子:後続の分母は写像", (), f"IsMap({SUCCESSORS}, ω, Car(ℤ))"),
    "DS3": ("有理格子:後続の分母の値", ("n ∈ ω",), f"ev({SUCCESSORS}, n) = ev(ιℤ, succ(n))"),
    "DS4a": ("有理格子:後続の分母は番号より大きい", ("n ∈ ω",),
             f"le(ℤ, zero(ℤ), ev(ιℤ, n)) ∧ lt(ℤ, ev(ιℤ, n), ev({SUCCESSORS}, n))"),
    "DS4": ("有理格子:後続の分母は正", (), positive_terms(SUCCESSORS)),
    "DS5": ("有理格子:後続の分母は非有界", (), unbounded(SUCCESSORS)),

    # Completeness of the reals.
    "CO1": ("実数の完備性:格子列はコーシー列", REAL_BOUNDED, f"IsCauchySeq({REAL_GRID}, ℚ)"),
    "CO2": ("実数の完備性:格子列の類は上限", REAL_BOUNDED, f"IsSupremum({rcls(REAL_GRID)}, A, ℝ)"),
    "CO3": ("実数:上限性質をもつ", (), "HasLubProperty(ℝ)"),
    "CO4": ("実数:完備順序体である", (), "IsCompleteOrderedField(ℝ)"),
    "CO5": ("実数:二の正の平方根がある", (), SQRT_TWO),
}


# ----------------------------------------------------------------------
# M7: categoricity of complete ordered fields
# ----------------------------------------------------------------------
CFIELD = "IsCompleteOrderedField(F)"
CFIELD_K = "IsCompleteOrderedField(K)"
# The eventual lower bounds of a sequence x in F; their supremum is the limit of x.
EVENTUAL_LOWER = ("({|} u. (u ∈ Car(F) ∧ (∃ M. (M ∈ ω ∧ (∀ m. (m ∈ ω → (le(ordN, M, m) → "
                  "le(F, u, ev(x, m)))))))))")
CAUCHY_X = (CFIELD, "IsCauchySeq(x, F)")
LOWER_SUP = f"IsSupremum(s, {EVENTUAL_LOWER}, F)"
TAIL_F = ("(∀ n. ∀ m. (n ∈ ω → (m ∈ ω → (le(ordN, N, n) → (le(ordN, N, m) → "
          "le(F, abs(F, add(F, ev(x, n), neg(F, ev(x, m)))), h))))))")
TAIL_DATA = (*CAUCHY_X, "h ∈ Car(F)", "N ∈ ω", TAIL_F)

# A complete ordered field with a ring homomorphism from the rationals.
COMPLETE_HOM = (CFIELD, "IsRingHom(j, ℚ, F)")


def lim_j(x, a):
    return f"IsSeqLimit(j ∘ {x}, {a}, F)"


# The limit map CauchyRing(ℚ) → F.
LIMIT_MAP = (f"({{|}} q. (∃ x. ∃ y. (x ∈ Car({QC}) ∧ (y ∈ Car(F) ∧ "
             f"({lim_j('x', 'y')} ∧ q = ⟨,⟩(x, y))))))")
LIMIT_TOTAL = f"(∀ x. (x ∈ Car({QC}) → (∃! y. (y ∈ Car(F) ∧ {lim_j('x', 'y')}))))"
LIMIT_KERNEL = f"Ker({LIMIT_MAP}, mag(Car({QC}), AddOpr({QC})), mag(Car(F), AddOpr(F)))"


def limit_value(x):
    return f"ev({LIMIT_MAP}, {x})"


# g sends the class of a rational Cauchy sequence to the limit of its image in F.
G_OF_CLASS = f"ev(g, {rcls('x')})"
LIMIT_LAW = f"(∀ x. (x ∈ Car({QC}) → {lim_j('x', G_OF_CLASS)}))"
CLASSIFYING = (*COMPLETE_HOM, "IsRingIso(g, ℝ, F)", LIMIT_LAW)
MONOTONE = ("(∀ x. ∀ y. (x ∈ Car(R) → (y ∈ Car(R) → "
            "(le(R, x, y) → le(S, ev(f, x), ev(f, y))))))")
SLACK = ("(∀ n. (n ∈ ω → (le(ordN, N, n) → le(R, ev(x, n), add(R, ev(y, n), c)))))")
SLACK_DATA = (*LIM_XY, *car("c"), "N ∈ ω", SLACK)


def ordered_iso(f, source="ℝ", target="F"):
    return f"IsOrderedRingIso({f}, {source}, {target})"


TWO_ISOS = (CFIELD, ordered_iso("g"), ordered_iso("h"))

M7 = {
    # Every Cauchy sequence of a complete ordered field converges.
    "CC1": ("完備順序体の収束:最終的な下界の集合性", (CFIELD,), f"IsSet({EVENTUAL_LOWER})"),
    "CC2": ("完備順序体の収束:最終的な下界の所属", (CFIELD,),
            f"(u ∈ {EVENTUAL_LOWER} ↔ (u ∈ Car(F) ∧ (∃ M. (M ∈ ω ∧ (∀ m. (m ∈ ω → "
            "(le(ordN, M, m) → le(F, u, ev(x, m)))))))))"),
    "CC3": ("完備順序体の収束:最終的な下界は有界で空でない", CAUCHY_X,
            f"IsBoundedAbove({EVENTUAL_LOWER}, F) ∧ (∃ a. a ∈ {EVENTUAL_LOWER})"),
    "CC4a": ("完備順序体の収束:末尾の下側の元は最終的な下界", TAIL_DATA,
             f"add(F, ev(x, N), neg(F, h)) ∈ {EVENTUAL_LOWER}"),
    "CC4b": ("完備順序体の収束:末尾の項と上限の相互の評価", (*TAIL_DATA, LOWER_SUP),
             "le(F, ev(x, N), add(F, s, h)) ∧ le(F, s, add(F, ev(x, N), h))"),
    "CC4": ("完備順序体の収束:末尾の項は上限に近い",
            (*TAIL_DATA, LOWER_SUP, "n ∈ ω", "le(ordN, N, n)"),
            "le(F, abs(F, add(F, ev(x, n), neg(F, s))), add(F, h, h))"),
    "CC5": ("完備順序体の収束:コーシー列は最終的な下界の上限に収束する", CAUCHY_X,
            f"IsSeqLimit(x, sup(F, {EVENTUAL_LOWER}), F)"),
    "CC6": ("完備順序体の収束:コーシー列は収束する", CAUCHY_X, "∃ a. IsSeqLimit(x, a, F)"),

    # The limit map from the Cauchy ring of ℚ.
    "LH1": ("極限写像:有理コーシー列の像はコーシー列", (*COMPLETE_HOM, f"x ∈ Car({QC})"),
            "IsCauchySeq(j ∘ x, F)"),
    "LH2": ("極限写像:値の一意存在", COMPLETE_HOM, LIMIT_TOTAL),
    "LH3": ("極限写像:写像である", COMPLETE_HOM, f"IsMap({LIMIT_MAP}, Car({QC}), Car(F))"),
    "LH4": ("極限写像:極限値が写像の値", (*COMPLETE_HOM, f"x ∈ Car({QC})", "y ∈ Car(F)", lim_j("x", "y")),
            f"{limit_value('x')} = y"),
    "LH5": ("極限写像:値は像の極限", (*COMPLETE_HOM, f"x ∈ Car({QC})"), lim_j("x", limit_value("x"))),
    "LH6a": ("極限写像:単位元を保つ", COMPLETE_HOM, f"{limit_value(f'unit({QC})')} = unit(F)"),
    "LH6b": ("極限写像:和を保つ", (*COMPLETE_HOM, *qcs("x", "y")),
             f"{limit_value(f'add({QC}, x, y)')} = add(F, {limit_value('x')}, {limit_value('y')})"),
    "LH6c": ("極限写像:積を保つ", (*COMPLETE_HOM, *qcs("x", "y")),
             f"{limit_value(f'op({QC}, x, y)')} = op(F, {limit_value('x')}, {limit_value('y')})"),
    "LH6": ("極限写像:環準同型である", COMPLETE_HOM, f"IsRingHom({LIMIT_MAP}, {QC}, F)"),
    "LH7a": ("極限写像:核の列は零列", (*COMPLETE_HOM, f"x ∈ Car({QC})", f"{limit_value('x')} = zero(F)"),
             null_limit("x")),
    "LH7b": ("極限写像:零列は核の元", (*COMPLETE_HOM, f"x ∈ Car({QC})", null_limit("x")),
             f"{limit_value('x')} = zero(F)"),
    "LH7": ("極限写像:核は零列全体", COMPLETE_HOM, f"{LIMIT_KERNEL} = {QN}"),
    "LH8a": ("完備順序体:一点集合の上限", (CFIELD, "s ∈ Car(F)"),
             "IsSupremum(s, {}(s), F) ∧ (IsBoundedAbove({}(s), F) ∧ (∃ a. a ∈ {}(s)))"),
    "LH8": ("極限写像:どの元も値になる", (*COMPLETE_HOM, "s ∈ Car(F)"),
            f"∃ x. (x ∈ Car({QC}) ∧ {limit_value('x')} = s)"),
    "LH9": ("極限写像:全射である", COMPLETE_HOM, f"IsSurjection({LIMIT_MAP}, Car({QC}), Car(F))"),

    # The isomorphism ℝ → F and its compatibility with the order.
    "CL1": ("実数の圏性:極限を与える環同型の存在", COMPLETE_HOM,
            f"∃ g. (IsRingIso(g, ℝ, F) ∧ {LIMIT_LAW})"),
    "CL2a": ("順序体の極限:大小の余裕を持つ末尾の比較", (*SLACK_DATA, *car("e"), positive("e")),
             le(sub("a", add("b", "c")), "e")),
    "CL2": ("順序体の極限:末尾の大小は余裕を込めて保たれる", SLACK_DATA, le("a", add("b", "c"))),
    "CL3a": ("実数の圏性:類の大小と極限の差の評価",
             (*COMPLETE_HOM, *qcs("x", "y"), order_law("x", "y"), lim_j("x", "a"), lim_j("y", "b"),
              "e ∈ Car(F)", "lt(F, zero(F), e)"),
             "le(F, add(F, a, neg(F, b)), e)"),
    "CL3": ("実数の圏性:類の大小は極限の大小",
            (*COMPLETE_HOM, *qcs("x", "y"), order_law("x", "y"), lim_j("x", "a"), lim_j("y", "b")),
            "le(F, a, b)"),
    "CL4": ("実数の圏性:極限を与える環同型は順序を保つ",
            (*CLASSIFYING, *reals("c", "d"), rle("c", "d")), "le(F, ev(g, c), ev(g, d))"),
    "CL5": ("順序環:順序を保つ環同型は順序環同型",
            ("IsOrderedRing(R)", "IsOrderedRing(S)", "IsRingIso(f, R, S)", MONOTONE),
            "IsOrderedRingIso(f, R, S)"),
    "CL6": ("実数の圏性:極限を与える環同型は順序環同型", CLASSIFYING, ordered_iso("g")),
    "CL7": ("実数の圏性:順序環同型の存在", (CFIELD,), f"∃ g. {ordered_iso('g')}"),

    # Uniqueness, through the density of ℚ in ℝ.
    "CU1": ("実数の圏性:同型は有理数の上で一致する", TWO_ISOS,
            f"(∀ q. (q ∈ Car(ℚ) → ev(g, {iota('q')}) = ev(h, {iota('q')})))"),
    "CU2a": ("実数の圏性:間にある有理数は値の食い違いと両立しない",
             (*TWO_ISOS, *reals("u", "c"), *qs("q"), rle("u", iota("q")), rlt(iota("q"), "c"),
              "ev(g, c) = ev(h, u)"),
             "⊥"),
    "CU2": ("実数の圏性:二つの同型の値は狭義の大小にならない", (*TWO_ISOS, *reals("u")),
            "¬(lt(F, ev(g, u), ev(h, u)))"),
    "CU3": ("実数の圏性:順序環同型の一意性", TWO_ISOS, "g = h"),

    # Categoricity.
    "CAT1": ("実数の圏性:完備順序体への順序環同型の一意存在", (CFIELD,), f"∃! g. {ordered_iso('g')}"),
    "CAT2a": ("完備順序体の圏性:順序環同型の存在", (CFIELD, CFIELD_K),
              f"∃ g. {ordered_iso('g', 'F', 'K')}"),
    "CAT2b": ("完備順序体の圏性:順序環同型の一致",
              (CFIELD, CFIELD_K, ordered_iso("g", "F", "K"), ordered_iso("h", "F", "K")), "g = h"),
    "CAT2": ("完備順序体の圏性:順序環同型の一意存在", (CFIELD, CFIELD_K),
             f"∃! g. {ordered_iso('g', 'F', 'K')}"),
}

STATEMENTS = {**M1, **M2, **M3, **M4, **M5, **M6, **M7}

THEOREM_NAMES = tuple(name for name, _, _ in STATEMENTS.values())
