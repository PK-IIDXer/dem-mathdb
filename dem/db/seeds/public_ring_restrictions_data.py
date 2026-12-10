"""Definitions and statements for induced rings and general factorization."""

from dem.db.seeds.public_quotient_rings_data import factorization
from dem.db.seeds.public_ring_ideals_data import ADDITIVE_R, IMAGE, KERNEL, RING, SOURCE_TARGET, SUBRING
from dem.types import FunctionDefinitionInput

RESTRICTED = "RingRes(R, S)"
IMAGE_RING = f"RingRes(S, {IMAGE})"
GUARDS = (RING, SUBRING)
ELEMENTS = (*GUARDS, "x ∈ S", "y ∈ S")
ADDITIVE_RESTRICTED = f"mag(Car({RESTRICTED}), AddOpr({RESTRICTED}))"


def graph(operator):
    return f"{{|}} q. (∃ x. ∃ y. (x ∈ S × S ∧ (y ∈ S ∧ (y = ev({operator}, x) ∧ q = ⟨,⟩(x, y)))))"


def raw_graph(operator):
    return f"{{|}} q. (∃ x. ∃ y. (x ∈ S ∧ (y ∈ S ∧ q = ⟨,⟩(⟨,⟩(x, y), {operator}(R, x, y)))))"


ADDITION = raw_graph("add")
MULTIPLICATION = raw_graph("op")
BOUNDED_ADDITION = graph("AddOpr(R)")
BOUNDED_MULTIPLICATION = graph("Opr(R)")
DEFINITIONS = (
    ("RingRes", FunctionDefinitionInput, ("R", "S"),
     f"ringStr(S, {ADDITION}, {MULTIPLICATION})", r"#1 \restriction_{\mathrm{ring}} #2"),
)

STATEMENTS = {
    "RR1": ("部分環:誘導される環の台", GUARDS, f"Car({RESTRICTED}) = S"),
    "RR2": ("部分環:誘導される環の和", ELEMENTS, f"add({RESTRICTED}, x, y) = add(R, x, y)"),
    "RR3": ("部分環:誘導される環の積", ELEMENTS, f"op({RESTRICTED}, x, y) = op(R, x, y)"),
    "RR4": ("部分環:誘導される環の加法の群", GUARDS,
            f"{ADDITIVE_RESTRICTED} = Res({ADDITIVE_R}, S)"),
    "RR5": ("部分環:誘導される環は環", GUARDS, f"IsRing({RESTRICTED})"),
    "RR6": ("部分環:誘導される環の単位元", GUARDS, f"unit({RESTRICTED}) = unit(R)"),
    "RR7": ("部分環:誘導される環の零元", GUARDS, f"zero({RESTRICTED}) = zero(R)"),
    "RR8": ("部分環:包含は環準同型", GUARDS, f"IsRingHom(id(S), {RESTRICTED}, R)"),
    "RT3": ("環の準同型定理", SOURCE_TARGET, factorization(IMAGE_RING)),
    "RRk": ("部分環:制限した加法のグラフの一致", GUARDS,
            f"({ADDITION}) = ({BOUNDED_ADDITION})"),
    "RRl": ("部分環:制限した乗法のグラフの一致", GUARDS,
            f"({MULTIPLICATION}) = ({BOUNDED_MULTIPLICATION})"),
    "RRa": ("部分環:制限した加法の値の一意存在", GUARDS,
            "∀ c. (c ∈ S × S → (∃! y. (y ∈ S ∧ y = ev(AddOpr(R), c))))"),
    "RRb": ("部分環:制限した乗法の値の一意存在", GUARDS,
            "∀ c. (c ∈ S × S → (∃! y. (y ∈ S ∧ y = ev(Opr(R), c))))"),
    "RRc": ("部分環:誘導される環の加法のグラフ", GUARDS, f"AddOpr({RESTRICTED}) = ({ADDITION})"),
    "RRd": ("部分環:誘導される環の乗法のグラフ", GUARDS, f"Opr({RESTRICTED}) = ({MULTIPLICATION})"),
    "RRe": ("部分環:誘導される環の乗法は半群である", GUARDS, f"IsSemigroup({RESTRICTED})"),
    "RRf": ("部分環:誘導される環の乗法はモノイドである", GUARDS, f"IsMonoid({RESTRICTED})"),
    "RRg": ("部分環:誘導される環の加法の可換群", GUARDS, f"IsAbelianGroup({ADDITIVE_RESTRICTED})"),
    "RRh": ("部分環:誘導される環の左分配律", (*GUARDS, "x ∈ S", "y ∈ S", "z ∈ S"),
            f"op({RESTRICTED}, x, add({RESTRICTED}, y, z)) = "
            f"add({RESTRICTED}, op({RESTRICTED}, x, y), op({RESTRICTED}, x, z))"),
    "RRi": ("部分環:誘導される環の右分配律", (*GUARDS, "x ∈ S", "y ∈ S", "z ∈ S"),
            f"op({RESTRICTED}, add({RESTRICTED}, x, y), z) = "
            f"add({RESTRICTED}, op({RESTRICTED}, x, z), op({RESTRICTED}, y, z))"),
    "RRj": ("部分環:誘導される環の単位元の候補", GUARDS,
            f"unit(R) ∈ Car({RESTRICTED}) ∧ (∀ x. (x ∈ Car({RESTRICTED}) → "
            f"(op({RESTRICTED}, unit(R), x) = x ∧ op({RESTRICTED}, x, unit(R)) = x)))"),
    "RTd": ("環の準同型定理:像への環準同型", SOURCE_TARGET, f"IsRingHom(f, R, {IMAGE_RING})"),
    "RTe": ("環の準同型定理:像への準同型の核", SOURCE_TARGET,
            f"Ker(f, {ADDITIVE_R}, mag(Car({IMAGE_RING}), AddOpr({IMAGE_RING}))) = {KERNEL}"),
}

