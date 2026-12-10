"""Definitions and statements for the completion of a commutative monoid."""

from dem.types import FunctionDefinitionInput

CM = "IsCommMonoid(M)"
CAR = "Car(M)"
PAIRS = "Car(M) × Car(M)"
WITNESS = "(∃ k. (k ∈ Car(M) ∧ op(M, op(M, a, d), k) = op(M, op(M, c, b), k)))"
CANCEL_M = ("(∀ x. ∀ y. ∀ z. (x ∈ Car(M) → (y ∈ Car(M) → (z ∈ Car(M) → "
            "(op(M, x, z) = op(M, y, z) → x = y)))))")
QUAD = "⟨,⟩(⟨,⟩(a, b), ⟨,⟩(c, d))"
ABCD_M = tuple(f"{v} ∈ Car(M)" for v in "abcd")


def gcls(x, y, m="M"):
    return f"EqClass(GrRel({m}), ⟨,⟩({x}, {y}))"


GROTH_DEFINITIONS = (
    ("GrRel", FunctionDefinitionInput, ("M",),
     "{|} q. (∃ a. ∃ b. ∃ c. ∃ d. (a ∈ Car(M) ∧ (b ∈ Car(M) ∧ (c ∈ Car(M) ∧ (d ∈ Car(M) ∧ "
     f"({WITNESS} ∧ q = {QUAD}))))))",
     r"{\approx}_{#1}"),
    ("GrOp", FunctionDefinitionInput, ("M",),
     "{|} q. (∃ a. ∃ b. ∃ c. ∃ d. (a ∈ Car(M) ∧ (b ∈ Car(M) ∧ (c ∈ Car(M) ∧ (d ∈ Car(M) ∧ "
     f"q = ⟨,⟩({QUAD}, ⟨,⟩(op(M, a, c), op(M, b, d))))))))",
     r"{\cdot}_{#1 \times #1}"),
    ("Groth", FunctionDefinitionInput, ("M",),
     f"mag(Quot({PAIRS}, GrRel(M)), QuotOp(GrOp(M), {PAIRS}, GrRel(M)))",
     r"\operatorname{Gr}\left(#1\right)"),
    ("GrMap", FunctionDefinitionInput, ("M",),
     "{|} q. (∃ x. (x ∈ Car(M) ∧ q = ⟨,⟩(x, EqClass(GrRel(M), ⟨,⟩(x, unit(M))))))",
     r"\iota_{#1}"),
)
GROUPS_STATEMENTS = {
    "AG6": ("可換群:可換モノイドである", ("IsAbelianGroup(G)",), "IsCommMonoid(G)"),
    "GH0": ("群準同型:モノイド準同型と同値", (), "(IsGroupHom(f, G, H) ↔ IsMonoidHom(f, G, H))"),
    "GC1": ("群:可換な元の逆元も可換", ("IsGroup(G)", "g ∈ Car(G)", "h ∈ Car(G)", "op(G, g, h) = op(G, h, g)"),
            "op(G, inv(G, g), h) = op(G, h, inv(G, g))"),
    "GR1": ("グロタンディーク構成:関係の所属", ("IsSet(Car(M))", *ABCD_M), f"({QUAD} ∈ GrRel(M) ↔ {WITNESS})"),
    "GR2": ("グロタンディーク構成:関係は同値関係", (CM,), f"IsEquivRel(GrRel(M), {PAIRS})"),
    "GR3": ("グロタンディーク構成:成分ごとの演算は写像", ("IsMonoid(M)",),
            f"IsMap(GrOp(M), ({PAIRS}) × ({PAIRS}), {PAIRS})"),
    "GR4": ("グロタンディーク構成:成分ごとの演算の値", ("IsMonoid(M)", *ABCD_M),
            f"ev(GrOp(M), {QUAD}) = ⟨,⟩(op(M, a, c), op(M, b, d))"),
    "GR5": ("グロタンディーク構成:関係は演算と両立する", (CM,), f"IsCongruence(GrRel(M), GrOp(M), {PAIRS})"),
    "GR6": ("グロタンディーク構成:台", (CM,), f"Car(Groth(M)) = Quot({PAIRS}, GrRel(M))"),
    "GR7": ("グロタンディーク構成:所属", (CM,),
            f"(z ∈ Car(Groth(M)) ↔ (∃ a. ∃ b. (a ∈ Car(M) ∧ (b ∈ Car(M) ∧ z = {gcls('a', 'b')}))))"),
    "GR8": ("グロタンディーク構成:類が等しい条件", (CM, *ABCD_M), f"({gcls('a', 'b')} = {gcls('c', 'd')} ↔ {WITNESS})"),
    "GR9": ("グロタンディーク構成:積", (CM, *ABCD_M),
            f"op(Groth(M), {gcls('a', 'b')}, {gcls('c', 'd')}) = {gcls('op(M, a, c)', 'op(M, b, d)')}"),
    "GR10": ("グロタンディーク構成:可換群である", (CM,), "IsAbelianGroup(Groth(M))"),
    "GR11": ("グロタンディーク構成:単位元", (CM,), f"unit(Groth(M)) = {gcls('unit(M)', 'unit(M)')}"),
    "GR12": ("グロタンディーク構成:逆元", (CM, ABCD_M[0], ABCD_M[1]),
             f"inv(Groth(M), {gcls('a', 'b')}) = {gcls('b', 'a')}"),
    "GR13": ("グロタンディーク構成:消去律があれば関係は等式", (CM, CANCEL_M, *ABCD_M),
             f"({QUAD} ∈ GrRel(M) ↔ op(M, a, d) = op(M, c, b))"),
    "GR14": ("グロタンディーク構成:標準写像の値", (CM, "x ∈ Car(M)"),
             f"ev(GrMap(M), x) = {gcls('x', 'unit(M)')}"),
    "GR15": ("グロタンディーク構成:標準写像はモノイド準同型", (CM,), "IsMonoidHom(GrMap(M), M, Groth(M))"),
    "GR16": ("グロタンディーク構成:消去律があれば標準写像は単射", (CM, CANCEL_M),
             "IsInjection(GrMap(M), Car(M), Car(Groth(M)))"),
    "GR17": ("グロタンディーク構成:元は標準写像の値と逆元の積", (CM, ABCD_M[0], ABCD_M[1]),
             f"{gcls('a', 'b')} = op(Groth(M), ev(GrMap(M), a), inv(Groth(M), ev(GrMap(M), b)))"),
    "GR18": ("グロタンディーク構成:普遍性", (CM, "IsGroup(H)", "IsMonoidHom(f, M, H)"),
             "(∃! g. (IsGroupHom(g, Groth(M), H) ∧ (∀ x. (x ∈ Car(M) → ev(g, ev(GrMap(M), x)) = ev(f, x)))))"),
}

GROUPS_STATEMENTS["GRa"] = (
    "グロタンディーク構成:集合上の関係", ("IsSet(Car(M))",), f"IsRelation(GrRel(M), {PAIRS}, {PAIRS})",
)


GROUPS_STATEMENTS["GRc"] = (
    "グロタンディーク構成:対の成分の等式",
    (*ABCD_M, *(f"{name} ∈ Car(M)" for name in ("e", "h", "n", "u")),
     f"{QUAD} = ⟨,⟩(⟨,⟩(e, h), ⟨,⟩(n, u))"),
    "a = e ∧ (b = h ∧ (c = n ∧ d = u))",
)

GROUPS_STATEMENTS["GRb"] = (
    "グロタンディーク構成:推移律の証拠",
    (CM, *ABCD_M, *(f"{v} ∈ Car(M)" for v in ("e", "s", "k", "l")),
     "op(M, op(M, a, d), k) = op(M, op(M, c, b), k)",
     "op(M, op(M, c, s), l) = op(M, op(M, e, d), l)"),
    "op(M, op(M, a, s), op(M, op(M, d, k), l)) = op(M, op(M, e, b), op(M, op(M, d, k), l))",
)

GROUPS_STATEMENTS["GRb′"] = (
    "グロタンディーク構成:推移律", (CM,),
    f"(∀ x. ∀ y. ∀ z. (x ∈ ({PAIRS}) → (y ∈ ({PAIRS}) → (z ∈ ({PAIRS}) → "
    "(⟨,⟩(x, y) ∈ GrRel(M) → (⟨,⟩(y, z) ∈ GrRel(M) → ⟨,⟩(x, z) ∈ GrRel(M)))))))",
)

PAIR_DOMAIN = f"({PAIRS}) × ({PAIRS})"
PAIR_VALUE = "⟨,⟩(op(M, a, c), op(M, b, d))"
GROUPS_STATEMENTS["GRd"] = (
    "グロタンディーク構成:成分ごとの演算のグラフは関係",
    ("IsMonoid(M)",), f"IsRelation(GrOp(M), {PAIR_DOMAIN}, {PAIRS})",
)
GROUPS_STATEMENTS["GRd′"] = (
    "グロタンディーク構成:成分ごとの演算のグラフへの所属",
    ("IsMonoid(M)", *ABCD_M, "IsSet(y)"),
    f"(⟨,⟩({QUAD}, y) ∈ GrOp(M) ↔ y = {PAIR_VALUE})",
)

GROUPS_STATEMENTS["GRd0"] = (
    "グロタンディーク構成:演算の順序対は台に属する",
    ("IsMonoid(M)", *ABCD_M), f"⟨,⟩({QUAD}, {PAIR_VALUE}) ∈ ({PAIR_DOMAIN}) × ({PAIRS})",
)

GROUPS_STATEMENTS["GRe"] = (
    "グロタンディーク構成:代表元の演算は関係と両立する",
    (CM, *ABCD_M, *(f"{v} ∈ Car(M)" for v in ("e", "h", "n", "u")),
     f"{QUAD} ∈ GrRel(M)", "⟨,⟩(⟨,⟩(e, h), ⟨,⟩(n, u)) ∈ GrRel(M)"),
    "⟨,⟩(ev(GrOp(M), ⟨,⟩(⟨,⟩(a, b), ⟨,⟩(e, h))), "
    "ev(GrOp(M), ⟨,⟩(⟨,⟩(c, d), ⟨,⟩(n, u)))) ∈ GrRel(M)",
)

GROUPS_STATEMENTS["GRf"] = (
    "グロタンディーク構成:半群", (CM,), "IsSemigroup(Groth(M))",
)
GROUPS_STATEMENTS["GRg"] = (
    "グロタンディーク構成:モノイドと単位元", (CM,),
    f"IsMonoid(Groth(M)) ∧ unit(Groth(M)) = {gcls('unit(M)', 'unit(M)')}",
)
GROUPS_STATEMENTS["GRh"] = (
    "グロタンディーク構成:成分を入れ替えた類は逆元",
    (CM, *ABCD_M[:2]),
    f"{gcls('b', 'a')} ∈ Car(Groth(M)) ∧ ("
    f"op(Groth(M), {gcls('a', 'b')}, {gcls('b', 'a')}) = unit(Groth(M)) ∧ "
    f"op(Groth(M), {gcls('b', 'a')}, {gcls('a', 'b')}) = unit(Groth(M)))",
)
GROUPS_STATEMENTS["GRi"] = (
    "グロタンディーク構成:可換律", (CM,),
    "(∀ x. ∀ y. (x ∈ Car(Groth(M)) → (y ∈ Car(Groth(M)) → op(Groth(M), x, y) = op(Groth(M), y, x))))",
)

EMBEDDING_GRAPH = (
    "{|} q. (∃ x. ∃ y. (x ∈ Car(M) ∧ (y ∈ Car(Groth(M)) ∧ ("
    f"y = {gcls('x', 'unit(M)')} ∧ q = ⟨,⟩(x, y)))))"
)
GROUPS_STATEMENTS["GRj0"] = (
    "グロタンディーク構成:標準写像のグラフ", (CM,), f"GrMap(M) = ({EMBEDDING_GRAPH})",
)
GROUPS_STATEMENTS["GRj"] = (
    "グロタンディーク構成:標準写像は写像", (CM,), "IsMap(GrMap(M), Car(M), Car(Groth(M)))",
)

def factors_through_embedding(graph):
    return f"(∀ x. (x ∈ Car(M) → ev({graph}, ev(GrMap(M), x)) = ev(f, x)))"

GROUPS_STATEMENTS["GRn"] = (
    "グロタンディーク構成:延長の一意性",
    (CM, "IsGroup(H)", "IsGroupHom(g, Groth(M), H)", factors_through_embedding("g"),
     "IsGroupHom(h, Groth(M), H)", factors_through_embedding("h")),
    "g = h",
)

DESCENT_PREMISES = (CM, "IsGroup(H)", "IsMonoidHom(f, M, H)")


def difference(a, b):
    return f"op(H, ev(f, {a}), inv(H, ev(f, {b})))"


def desc_value(point, result):
    return (
        "(∃ a. ∃ b. (a ∈ Car(M) ∧ (b ∈ Car(M) ∧ ("
        f"{point} = ⟨,⟩(a, b) ∧ {result} = {difference('a', 'b')}))))"
    )


DESCENT_GRAPH_M = (
    f"({{|}} q. (∃ x. ∃ y. (x ∈ ({PAIRS}) ∧ (y ∈ Car(H) ∧ "
    f"({desc_value('x', 'y')} ∧ q = ⟨,⟩(x, y))))))"
)
GROUPS_STATEMENTS["GRk0"] = (
    "グロタンディーク構成:準同型の値の差の一意存在",
    DESCENT_PREMISES, f"(∀ x. (x ∈ ({PAIRS}) → (∃! y. (y ∈ Car(H) ∧ {desc_value('x', 'y')}))))",
)
GROUPS_STATEMENTS["GRk"] = (
    "グロタンディーク構成:準同型の値の差の写像",
    DESCENT_PREMISES, f"IsMap({DESCENT_GRAPH_M}, {PAIRS}, Car(H))",
)
GROUPS_STATEMENTS["GRk′"] = (
    "グロタンディーク構成:対での準同型の値の差",
    (*DESCENT_PREMISES, *ABCD_M[:2]),
    f"ev({DESCENT_GRAPH_M}, ⟨,⟩(a, b)) = {difference('a', 'b')}",
)

GROUPS_STATEMENTS["GRl"] = (
    "グロタンディーク構成:関係する対の値の差は等しい",
    (*DESCENT_PREMISES, *ABCD_M, f"{QUAD} ∈ GrRel(M)"),
    f"{difference('a', 'b')} = {difference('c', 'd')}",
)
GROUPS_STATEMENTS["GRl′"] = (
    "グロタンディーク構成:準同型の値の差は関係と両立する",
    DESCENT_PREMISES,
    f"(∀ x. ∀ y. (x ∈ ({PAIRS}) → (y ∈ ({PAIRS}) → (⟨,⟩(x, y) ∈ GrRel(M) → "
    f"ev({DESCENT_GRAPH_M}, x) = ev({DESCENT_GRAPH_M}, y)))))",
)

def factor_law(graph):
    return (
        f"(∀ x. (x ∈ ({PAIRS}) → "
        f"ev({graph}, EqClass(GrRel(M), x)) = ev({DESCENT_GRAPH_M}, x)))"
    )


GROUPS_STATEMENTS["GRm"] = (
    "グロタンディーク構成:値の差は積を保つ",
    (*DESCENT_PREMISES, *ABCD_M),
    f"{difference('op(M, a, c)', 'op(M, b, d)')} = op(H, {difference('a', 'b')}, {difference('c', 'd')})",
)
GROUPS_STATEMENTS["GRm′"] = (
    "グロタンディーク構成:商を通る写像は積を保つ",
    (*DESCENT_PREMISES, factor_law("g")),
    "(∀ x. ∀ y. (x ∈ Car(Groth(M)) → (y ∈ Car(Groth(M)) → "
    "ev(g, op(Groth(M), x, y)) = op(H, ev(g, x), ev(g, y)))))",
)
