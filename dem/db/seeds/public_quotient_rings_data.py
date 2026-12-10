"""Definitions and statements for quotient rings and the surjective factorization."""

from dem.db.seeds.public_ring_ideals_data import ADDITIVE_R, CARRIER, IDEAL, KERNEL, RING, SOURCE_TARGET
from dem.types import FunctionDefinitionInput, PredicateDefinitionInput

COSET = f"Cos(I, {ADDITIVE_R})"
QUOTIENT = "QuotRing(R, I)"
QUOTIENT_SET = f"Quot({CARRIER}, {COSET})"
ADDITION = f"QuotOp(AddOpr(R), {CARRIER}, {COSET})"
MULTIPLICATION = f"QuotOp(Opr(R), {CARRIER}, {COSET})"
RECORD = f"ringStr({QUOTIENT_SET}, {ADDITION}, {MULTIPLICATION})"
PROJECTION = f"QuotMap({CARRIER}, {COSET})"
X_IN, Y_IN = "x ∈ Car(R)", "y ∈ Car(R)"
RING_IDEAL = (RING, IDEAL)
TWO_MEMBERS = (*RING_IDEAL, X_IN, Y_IN)
HOM = SOURCE_TARGET[-1]
ISO = "IsRingIso(f, R, S)"
BIJECTION = "IsBijection(f, Car(R), Car(S))"

DEFINITIONS = (
    ("QuotRing", FunctionDefinitionInput, ("R", "I"), RECORD, r"#1 /_{\mathrm{ring}} #2"),
    ("IsRingIso", PredicateDefinitionInput, ("f", "R", "S"), f"{HOM} ∧ {BIJECTION}",
     r"#1 \mathrel{\mathsf{IsRingIsoFrom}} #2 \mathrel{\mathsf{To}} #3"),
)


def coset_class(term):
    return f"EqClass({COSET}, {term})"


def factorization(target):
    value = f"EqClass(Cos({KERNEL}, {ADDITIVE_R}), x)"
    return (f"∃! g. (IsRingIso(g, QuotRing(R, {KERNEL}), {target}) ∧ "
            f"(∀ x. ({X_IN} → ev(g, {value}) = ev(f, x))))")


CLASS_X, CLASS_Y = coset_class("x"), coset_class("y")
ZERO_CLASS, UNIT_CLASS = coset_class("zero(R)"), coset_class("unit(R)")
KERNEL_QUOTIENT = f"QuotRing(R, {KERNEL})"
FACTOR = f"∀ x. ({X_IN} → ev(g, EqClass(Cos({KERNEL}, {ADDITIVE_R}), x)) = ev(f, x))"
FACTOR_BIJECTION = f"IsBijection(g, Car({KERNEL_QUOTIENT}), Car(S))"
STATEMENTS = {
    "RTa": ("環の準同型定理:商からの全単射は環同型", (*SOURCE_TARGET, FACTOR_BIJECTION, FACTOR),
            f"IsRingIso(g, {KERNEL_QUOTIENT}, S)"),
    "RTb": ("環の準同型定理:商からの写像は和を保つ", (*SOURCE_TARGET, FACTOR),
            f"∀ c. ∀ d. (c ∈ Car({KERNEL_QUOTIENT}) → (d ∈ Car({KERNEL_QUOTIENT}) → "
            f"ev(g, add({KERNEL_QUOTIENT}, c, d)) = add(S, ev(g, c), ev(g, d))))"),
    "RTc": ("環の準同型定理:商からの写像は積を保つ", (*SOURCE_TARGET, FACTOR),
            f"∀ c. ∀ d. (c ∈ Car({KERNEL_QUOTIENT}) → (d ∈ Car({KERNEL_QUOTIENT}) → "
            f"ev(g, op({KERNEL_QUOTIENT}, c, d)) = op(S, ev(g, c), ev(g, d))))"),
    "RPa": ("商環:標準射影は写像", RING_IDEAL,
            f"IsMap({PROJECTION}, Car(R), Car({QUOTIENT}))"),
    "RPb": ("商環:標準射影は和を保つ", RING_IDEAL,
            f"∀ x. ∀ y. ({X_IN} → ({Y_IN} → ev({PROJECTION}, add(R, x, y))"
            f" = add({QUOTIENT}, ev({PROJECTION}, x), ev({PROJECTION}, y))))"),
    "RPc": ("商環:標準射影は積を保つ", RING_IDEAL,
            f"∀ x. ∀ y. ({X_IN} → ({Y_IN} → ev({PROJECTION}, op(R, x, y))"
            f" = op({QUOTIENT}, ev({PROJECTION}, x), ev({PROJECTION}, y))))"),
    "QRe": ("商環:乗法は半群である", RING_IDEAL, f"IsSemigroup({QUOTIENT})"),
    "QRf": ("商環:乗法の単位元の候補", RING_IDEAL,
            f"{UNIT_CLASS} ∈ Car({QUOTIENT}) ∧ (∀ c. (c ∈ Car({QUOTIENT}) → "
            f"(op({QUOTIENT}, {UNIT_CLASS}, c) = c ∧ op({QUOTIENT}, c, {UNIT_CLASS}) = c)))"),
    "QRg": ("商環:乗法はモノイドである", RING_IDEAL, f"IsMonoid({QUOTIENT})"),
    "QRh": ("商環:加法の可換律", RING_IDEAL,
            f"∀ c. ∀ d. (c ∈ Car({QUOTIENT}) → (d ∈ Car({QUOTIENT}) → "
            f"add({QUOTIENT}, c, d) = add({QUOTIENT}, d, c)))"),
    "QRi": ("商環:乗法の可換律", ("IsCommRing(R)", IDEAL),
            f"∀ c. ∀ d. (c ∈ Car({QUOTIENT}) → (d ∈ Car({QUOTIENT}) → "
            f"op({QUOTIENT}, c, d) = op({QUOTIENT}, d, c)))"),
    "QRj": ("商環:加法の可換群", RING_IDEAL,
            f"IsAbelianGroup(mag(Car({QUOTIENT}), AddOpr({QUOTIENT})))"),
    "QRk": ("商環:左分配律", RING_IDEAL,
            f"∀ c. ∀ d. ∀ w. (c ∈ Car({QUOTIENT}) → (d ∈ Car({QUOTIENT}) → (w ∈ Car({QUOTIENT}) → "
            f"op({QUOTIENT}, c, add({QUOTIENT}, d, w)) = "
            f"add({QUOTIENT}, op({QUOTIENT}, c, d), op({QUOTIENT}, c, w)))))"),
    "QRl": ("商環:右分配律", RING_IDEAL,
            f"∀ c. ∀ d. ∀ w. (c ∈ Car({QUOTIENT}) → (d ∈ Car({QUOTIENT}) → (w ∈ Car({QUOTIENT}) → "
            f"op({QUOTIENT}, add({QUOTIENT}, c, d), w) = "
            f"add({QUOTIENT}, op({QUOTIENT}, c, w), op({QUOTIENT}, d, w)))))"),
    "QRa": ("環:加法の四項の消去", (RING, "a ∈ Car(R)", "b ∈ Car(R)", "c ∈ Car(R)"),
            "add(R, add(R, neg(R, a), b), add(R, c, a)) = add(R, c, b)"),
    "QRb": ("環:積の差の展開",
            (RING, "x ∈ Car(R)", "y ∈ Car(R)", "z ∈ Car(R)", "w ∈ Car(R)"),
            "add(R, op(R, add(R, neg(R, x), y), w), op(R, x, add(R, neg(R, z), w)))"
            " = add(R, neg(R, op(R, x, z)), op(R, y, w))"),
    "QRc": ("商環:加法のグラフ", RING_IDEAL, f"AddOpr({QUOTIENT}) = {ADDITION}"),
    "QRd": ("商環:乗法のグラフ", RING_IDEAL, f"Opr({QUOTIENT}) = {MULTIPLICATION}"),
    "ID12": ("イデアル:加法の正規部分群", RING_IDEAL, f"IsNormalSubgroup(I, {ADDITIVE_R})"),
    "QR1": ("イデアルの剰余の関係:所属", ("IsSet(Car(R))", X_IN, Y_IN),
            f"⟨,⟩(x, y) ∈ {COSET} ↔ add(R, neg(R, x), y) ∈ I"),
    "QR2": ("イデアルの剰余の関係:加法と両立する", RING_IDEAL,
            f"IsCongruence({COSET}, AddOpr(R), {CARRIER})"),
    "QR3": ("イデアルの剰余の関係:乗法と両立する", RING_IDEAL,
            f"IsCongruence({COSET}, Opr(R), {CARRIER})"),
    "QR4": ("商環:台", RING_IDEAL, f"Car({QUOTIENT}) = {QUOTIENT_SET}"),
    "QR5": ("商環:所属", RING_IDEAL,
            f"c ∈ Car({QUOTIENT}) ↔ (∃ x. ({X_IN} ∧ c = {CLASS_X}))"),
    "QR6": ("商環:加法の群は商群", RING_IDEAL,
            f"mag(Car({QUOTIENT}), AddOpr({QUOTIENT})) = QuotGroup({ADDITIVE_R}, I)"),
    "QR7": ("商環:和", TWO_MEMBERS,
            f"add({QUOTIENT}, {CLASS_X}, {CLASS_Y}) = {coset_class('add(R, x, y)')}"),
    "QR8": ("商環:積", TWO_MEMBERS,
            f"op({QUOTIENT}, {CLASS_X}, {CLASS_Y}) = {coset_class('op(R, x, y)')}"),
    "QR9": ("商環:環である", RING_IDEAL, f"IsRing({QUOTIENT})"),
    "QR10": ("商環:零元", RING_IDEAL, f"zero({QUOTIENT}) = {ZERO_CLASS}"),
    "QR11": ("商環:単位元", RING_IDEAL, f"unit({QUOTIENT}) = {UNIT_CLASS}"),
    "QR12": ("商環:加法の逆元", (*RING_IDEAL, X_IN),
             f"neg({QUOTIENT}, {CLASS_X}) = {coset_class('neg(R, x)')}"),
    "QR13": ("商環:零元になる条件", (*RING_IDEAL, X_IN),
             f"{CLASS_X} = zero({QUOTIENT}) ↔ x ∈ I"),
    "QR14": ("商環:可換環の商は可換環", ("IsCommRing(R)", IDEAL), f"IsCommRing({QUOTIENT})"),
    "QR15": ("商環:全体による商は零環", (RING,),
             "zero(QuotRing(R, Car(R))) = unit(QuotRing(R, Car(R)))"),
    "RP1": ("商環:標準射影は環準同型", RING_IDEAL, f"IsRingHom({PROJECTION}, R, {QUOTIENT})"),
    "RP2": ("商環:標準射影は全射", RING_IDEAL,
            f"IsSurjection({PROJECTION}, {CARRIER}, Car({QUOTIENT}))"),
    "RP3": ("商環:標準射影の核", RING_IDEAL,
            f"Ker({PROJECTION}, {ADDITIVE_R}, mag(Car({QUOTIENT}), AddOpr({QUOTIENT}))) = I"),
    "RP4": ("イデアル:環準同型の核になる", RING_IDEAL,
            f"∃ f. (IsRingHom(f, R, {QUOTIENT}) ∧ "
            f"Ker(f, {ADDITIVE_R}, mag(Car({QUOTIENT}), AddOpr({QUOTIENT}))) = I)"),
    "RI1": ("環同型:環準同型である", (ISO,), HOM),
    "RI2": ("環同型:全単射である", (ISO,), BIJECTION),
    "RI3": ("環同型:導入", (HOM, BIJECTION), ISO),
    "RI4": ("環同型:恒等写像", (RING,), "IsRingIso(id(Car(R)), R, R)"),
    "RI5": ("環同型:合成", (RING, "IsRing(S)", "IsRing(T)", ISO, "IsRingIso(f′, S, T)"),
            "IsRingIso(f′ ∘ f, R, T)"),
    "RI6": ("商環:零イデアルによる商", (RING,),
            f"IsRingIso(QuotMap(Car(R), Cos({{}}(zero(R)), {ADDITIVE_R})), "
            "R, QuotRing(R, {}(zero(R))))"),
    "RT1": ("環の準同型定理:核による剰余の関係", SOURCE_TARGET,
            f"Cos({KERNEL}, {ADDITIVE_R}) = KerRel(f, {CARRIER})"),
    "RT2": ("環の準同型定理:全射の場合",
            (*SOURCE_TARGET, "IsSurjection(f, Car(R), Car(S))"), factorization("S")),
}
