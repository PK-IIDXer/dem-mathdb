"""Definitions and statement signatures for the public reals package (M1-M4)."""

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

STATEMENTS = {**M1, **M2, **M3, **M4}

THEOREM_NAMES = tuple(name for name, _, _ in STATEMENTS.values())
