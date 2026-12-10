"""Statements and notation for the public quotient groups."""

from dem.types import FunctionDefinitionInput, PredicateDefinitionInput

CARRIER = "Car(G)"
GROUP = "IsGroup(G)"
SUBGROUP = "IsSubgroup(N, G)"
NORMAL = "IsNormalSubgroup(N, G)"
COSET = "Cos(N, G)"
QUOTIENT = "QuotGroup(G, N)"
PROJECTION = f"QuotMap({CARRIER}, {COSET})"
HOM = "IsGroupHom(f, G, H)"
KERNEL = "Ker(f, G, H)"
IMAGE = "Image(f, Car(G))"

COSET_CONDITION = "op(G, inv(G, x), y) ∈ N"
DEFINITIONS_A = (
    ("Cos", FunctionDefinitionInput, ("N", "G"),
     f"{{|}} q. (∃ x. ∃ y. (x ∈ {CARRIER} ∧ (y ∈ {CARRIER} ∧ ({COSET_CONDITION} ∧ q = ⟨,⟩(x, y)))))",
     r"{\equiv}_{#1}^{#2}"),
    ("QuotGroup", FunctionDefinitionInput, ("G", "N"),
     f"mag(Quot({CARRIER}, {COSET}), QuotOp(Opr(G), {CARRIER}, {COSET}))", r"#1 /_{\mathrm{group}} #2"),
    ("IsGroupIso", PredicateDefinitionInput, ("f", "G", "H"),
     f"{HOM} ∧ IsBijection(f, Car(G), Car(H))",
     r"#1 \mathrel{\mathsf{IsGroupIsoFrom}} #2 \mathrel{\mathsf{To}} #3"),
)
DEFINITIONS_B = (
    ("Res", FunctionDefinitionInput, ("G", "S"),
     "mag(S, {|} q. (∃ x. ∃ y. (x ∈ S ∧ (y ∈ S ∧ q = ⟨,⟩(⟨,⟩(x, y), op(G, x, y))))))",
     r"#1 \restriction_{\mathrm{group}} #2"),
)

SET_CARRIER = (f"IsSet({CARRIER})",)
GROUP_SUBGROUP = (GROUP, SUBGROUP)
GROUP_NORMAL = (GROUP, NORMAL)
GROUP_HOM = (GROUP, "IsGroup(H)", HOM)
GROUP_RESTRICTED = (GROUP, "IsSubgroup(S, G)")
X_IN = f"x ∈ {CARRIER}"
Y_IN = f"y ∈ {CARRIER}"
CLASS_X = f"EqClass({COSET}, x)"
CLASS_Y = f"EqClass({COSET}, y)"
CLASS_UNIT = f"EqClass({COSET}, unit(G))"


def factorization(target):
    quotient_class = f"EqClass(Cos({KERNEL}, G), x)"
    return (f"∃! g. (IsGroupIso(g, QuotGroup(G, {KERNEL}), {target}) ∧ "
            f"(∀ x. ({X_IN} → ev(g, {quotient_class}) = ev(f, x))))")


STATEMENTS_A = {
    "CS1": ("剰余の関係:集合性", SET_CARRIER, f"IsSet({COSET})"),
    "CS2": ("剰余の関係:所属", (*SET_CARRIER, X_IN, Y_IN),
            f"⟨,⟩(x, y) ∈ {COSET} ↔ {COSET_CONDITION}"),
    "CS3": ("剰余の関係:同値関係である", GROUP_SUBGROUP, f"IsEquivRel({COSET}, {CARRIER})"),
    "CS4": ("剰余の関係:正規部分群なら合同関係", GROUP_NORMAL,
            f"IsCongruence({COSET}, Opr(G), {CARRIER})"),
    "CS5": ("剰余類:所属", (*GROUP_SUBGROUP, X_IN),
            f"y ∈ {CLASS_X} ↔ (∃ n. (n ∈ N ∧ y = op(G, x, n)))"),
    "CS6": ("剰余類:等しい条件", (*GROUP_SUBGROUP, X_IN, Y_IN),
            f"{CLASS_X} = {CLASS_Y} ↔ {COSET_CONDITION}"),
    "CS7": ("剰余類:単位元の剰余類", GROUP_SUBGROUP, f"{CLASS_UNIT} = N"),
    "QG1": ("商群:台", GROUP_NORMAL, f"Car({QUOTIENT}) = Quot({CARRIER}, {COSET})"),
    "QG2": ("商群:演算", GROUP_NORMAL, f"Opr({QUOTIENT}) = QuotOp(Opr(G), {CARRIER}, {COSET})"),
    "QG3": ("商群:所属", GROUP_NORMAL, f"c ∈ Car({QUOTIENT}) ↔ (∃ x. ({X_IN} ∧ c = {CLASS_X}))"),
    "QG4": ("商群:積", (*GROUP_NORMAL, X_IN, Y_IN),
            f"op({QUOTIENT}, {CLASS_X}, {CLASS_Y}) = EqClass({COSET}, op(G, x, y))"),
    "QG5": ("商群:群である", GROUP_NORMAL, f"IsGroup({QUOTIENT})"),
    "QG6": ("商群:単位元", GROUP_NORMAL, f"unit({QUOTIENT}) = {CLASS_UNIT}"),
    "QG7": ("商群:逆元", (*GROUP_NORMAL, X_IN),
            f"inv({QUOTIENT}, {CLASS_X}) = EqClass({COSET}, inv(G, x))"),
    "QG8": ("商群:全体による商は一点", (GROUP,), "Car(QuotGroup(G, Car(G))) = {}(Car(G))"),
    "PJ1": ("商群:標準射影は準同型", GROUP_NORMAL, f"IsGroupHom({PROJECTION}, G, {QUOTIENT})"),
    "PJ2": ("商群:標準射影は全射", GROUP_NORMAL,
            f"IsSurjection({PROJECTION}, {CARRIER}, Car({QUOTIENT}))"),
    "PJ3": ("商群:標準射影の核", GROUP_NORMAL, f"Ker({PROJECTION}, G, {QUOTIENT}) = N"),
    "PJ4": ("正規部分群:準同型の核になる", GROUP_NORMAL,
            f"∃ f. (IsGroupHom(f, G, {QUOTIENT}) ∧ Ker(f, G, {QUOTIENT}) = N)"),
    "GI1": ("群同型:準同型である", ("IsGroupIso(f, G, H)",), HOM),
    "GI2": ("群同型:全単射である", ("IsGroupIso(f, G, H)",), "IsBijection(f, Car(G), Car(H))"),
    "GI3": ("群同型:導入", (HOM, "IsBijection(f, Car(G), Car(H))"), "IsGroupIso(f, G, H)"),
    "GI4": ("群同型:恒等写像", (GROUP,), "IsGroupIso(id(Car(G)), G, G)"),
    "GI5": ("群同型:合成", (GROUP, "IsGroup(H)", "IsGroup(K)", "IsGroupIso(f, G, H)",
                       "IsGroupIso(f′, H, K)"), "IsGroupIso(f′ ∘ f, G, K)"),
    "GI6": ("商群:自明な部分群による商", (GROUP,),
            "IsGroupIso(QuotMap(Car(G), Cos({}(unit(G)), G)), G, QuotGroup(G, {}(unit(G))))"),
    "HG1": ("準同型定理:核による剰余の関係", GROUP_HOM, f"Cos({KERNEL}, G) = KerRel(f, {CARRIER})"),
    "HG2": ("準同型定理:全射の場合", (*GROUP_HOM, "IsSurjection(f, Car(G), Car(H))"), factorization("H")),
}
STATEMENTS_B = {
    "RS1": ("部分群:誘導される群の台", GROUP_RESTRICTED, "Car(Res(G, S)) = S"),
    "RS2": ("部分群:誘導される群の積", (*GROUP_RESTRICTED, "x ∈ S", "y ∈ S"),
            "op(Res(G, S), x, y) = op(G, x, y)"),
    "RS3": ("部分群:誘導される群は群", GROUP_RESTRICTED, "IsGroup(Res(G, S))"),
    "RS4": ("部分群:誘導される群の単位元", GROUP_RESTRICTED, "unit(Res(G, S)) = unit(G)"),
    "RS5": ("部分群:誘導される群の逆元", (*GROUP_RESTRICTED, "x ∈ S"), "inv(Res(G, S), x) = inv(G, x)"),
    "RS6": ("部分群:包含は準同型", GROUP_RESTRICTED, "IsGroupHom(id(S), Res(G, S), G)"),
    "IG1": ("群準同型:像は部分群", GROUP_HOM, f"IsSubgroup({IMAGE}, H)"),
    "HG3": ("準同型定理", GROUP_HOM, factorization(f"Res(H, {IMAGE})")),
}

A_PROOFS = {
    **STATEMENTS_A,
    "CSa": ("剰余の関係:台の上の関係", ("IsSet(Car(G))",),
            "IsRelation(Cos(N, G), Car(G), Car(G))"),
    "QGa": ("商群:半群である", ("IsGroup(G)", "IsNormalSubgroup(N, G)"), "IsSemigroup(QuotGroup(G, N))"),
    "QGb": ("商群:モノイドである", ("IsGroup(G)", "IsNormalSubgroup(N, G)"), "IsMonoid(QuotGroup(G, N))"),
    "QGc": ("商群:逆元の候補", ("IsGroup(G)", "IsNormalSubgroup(N, G)", "x ∈ Car(G)"),
            "EqClass(Cos(N, G), inv(G, x)) ∈ Car(QuotGroup(G, N)) ∧ "
            "(op(QuotGroup(G, N), EqClass(Cos(N, G), x), EqClass(Cos(N, G), inv(G, x))) = unit(QuotGroup(G, N)) ∧ "
            "op(QuotGroup(G, N), EqClass(Cos(N, G), inv(G, x)), EqClass(Cos(N, G), x)) = unit(QuotGroup(G, N)))"),
    "HGa": ("準同型定理:核の関係の所属", ("IsGroup(G)", "IsGroup(H)", "IsGroupHom(f, G, H)",
                                               "x ∈ Car(G)", "y ∈ Car(G)"),
            "⟨,⟩(x, y) ∈ Cos(Ker(f, G, H), G) ↔ ⟨,⟩(x, y) ∈ KerRel(f, Car(G))"),
    "HGb": ("準同型定理:商からの全単射は同型", ("IsGroup(G)", "IsGroup(H)", "IsGroupHom(f, G, H)",
             "IsBijection(g, Car(QuotGroup(G, Ker(f, G, H))), Car(H))",
             "∀ x. (x ∈ Car(G) → ev(g, EqClass(Cos(Ker(f, G, H), G), x)) = ev(f, x))"),
            "IsGroupIso(g, QuotGroup(G, Ker(f, G, H)), H)"),
}
B_PROOFS = {
    **STATEMENTS_B,
    "RSa": ("部分群:制限の演算グラフ", ("IsGroup(G)", "IsSubgroup(S, G)"),
            "({|} q. (∃ x. ∃ y. (x ∈ S ∧ (y ∈ S ∧ q = ⟨,⟩(⟨,⟩(x, y), op(G, x, y)))))) = "
            "{|} q. (∃ x. ∃ y. (x ∈ S × S ∧ (y ∈ S ∧ (y = ev(Opr(G), x) ∧ q = ⟨,⟩(x, y)))))"),
    "RSb": ("部分群:制限された演算は写像", ("IsGroup(G)", "IsSubgroup(S, G)"),
            "IsMap({|} q. (∃ x. ∃ y. (x ∈ S ∧ (y ∈ S ∧ q = ⟨,⟩(⟨,⟩(x, y), op(G, x, y))))), S × S, S)"),
    "RSc": ("部分群:誘導される群の演算", ("IsGroup(G)", "IsSubgroup(S, G)"),
            "Opr(Res(G, S)) = ({|} q. (∃ x. ∃ y. (x ∈ S ∧ (y ∈ S ∧ q = ⟨,⟩(⟨,⟩(x, y), op(G, x, y))))))"),
    "RSd": ("部分群:誘導される群は半群", ("IsGroup(G)", "IsSubgroup(S, G)"), "IsSemigroup(Res(G, S))"),
    "RSe": ("部分群:誘導される群はモノイド", ("IsGroup(G)", "IsSubgroup(S, G)"), "IsMonoid(Res(G, S))"),
    "RSf": ("部分群:包含は写像", ("IsGroup(G)", "IsSubgroup(S, G)"), "IsMap(id(S), S, Car(G))"),
}
