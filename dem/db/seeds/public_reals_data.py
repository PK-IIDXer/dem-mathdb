"""Definitions and statement signatures for the public reals package (M1-M2)."""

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

STATEMENTS = {**M1, **M2}

THEOREM_NAMES = tuple(name for name, _, _ in STATEMENTS.values())
