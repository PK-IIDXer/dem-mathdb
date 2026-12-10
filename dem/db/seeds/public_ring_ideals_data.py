"""Definitions and statements for ideals, subrings, and ring homomorphisms."""

from dem.types import PredicateDefinitionInput

CARRIER = "Car(R)"
ADDITIVE_R = "mag(Car(R), AddOpr(R))"
ADDITIVE_S = "mag(Car(S), AddOpr(S))"
RING = "IsRing(R)"
SOURCE_TARGET = (RING, "IsRing(S)", "IsRingHom(f, R, S)")
IDEAL = "IsIdeal(I, R)"
SUBRING = "IsSubring(S, R)"
IDEAL_GROUP = f"IsSubgroup(I, {ADDITIVE_R})"
SUBRING_GROUP = f"IsSubgroup(S, {ADDITIVE_R})"
ABSORPTION = (
    "∀ x. ∀ y. (x ∈ Car(R) → (y ∈ I → (op(R, x, y) ∈ I ∧ op(R, y, x) ∈ I)))"
)
MULTIPLICATION = "∀ x. ∀ y. (x ∈ S → (y ∈ S → op(R, x, y) ∈ S))"
KERNEL = f"Ker(f, {ADDITIVE_R}, {ADDITIVE_S})"
IMAGE = f"Image(f, {CARRIER})"

DEFINITIONS = (
    ("IsIdeal", PredicateDefinitionInput, ("I", "R"),
     f"{IDEAL_GROUP} ∧ ({ABSORPTION})", r"#1 \mathrel{\mathsf{IsIdealOf}} #2"),
    ("IsSubring", PredicateDefinitionInput, ("S", "R"),
     f"{SUBRING_GROUP} ∧ (unit(R) ∈ S ∧ ({MULTIPLICATION}))",
     r"#1 \mathrel{\mathsf{IsSubringOf}} #2"),
)

STATEMENTS = {
    "ID1": ("イデアル:加法の部分群", (IDEAL,), IDEAL_GROUP),
    "ID2": ("イデアル:左から掛けて閉じる", (IDEAL, "x ∈ Car(R)", "y ∈ I"),
            "op(R, x, y) ∈ I"),
    "ID3": ("イデアル:右から掛けて閉じる", (IDEAL, "x ∈ Car(R)", "y ∈ I"),
            "op(R, y, x) ∈ I"),
    "ID4": ("イデアル:導入", (IDEAL_GROUP, ABSORPTION), IDEAL),
    "ID5": ("イデアル:元は台の元", (RING, IDEAL, "x ∈ I"), "x ∈ Car(R)"),
    "ID6": ("イデアル:零元の所属", (RING, IDEAL), "zero(R) ∈ I"),
    "ID7": ("イデアル:和で閉じる", (RING, IDEAL, "x ∈ I", "y ∈ I"), "add(R, x, y) ∈ I"),
    "ID8": ("イデアル:加法の逆元で閉じる", (RING, IDEAL, "x ∈ I"), "neg(R, x) ∈ I"),
    "ID9": ("イデアル:全体", (RING,), f"IsIdeal({CARRIER}, R)"),
    "ID10": ("イデアル:零イデアル", (RING,), "IsIdeal({}(zero(R)), R)"),
    "ID11": ("イデアル:単位元を含めば全体", (RING, IDEAL, "unit(R) ∈ I"), "I = Car(R)"),
    "SR1": ("部分環:加法の部分群", (SUBRING,), SUBRING_GROUP),
    "SR2": ("部分環:単位元の所属", (SUBRING,), "unit(R) ∈ S"),
    "SR3": ("部分環:積で閉じる", (SUBRING, "x ∈ S", "y ∈ S"), "op(R, x, y) ∈ S"),
    "SR4": ("部分環:導入", (SUBRING_GROUP, "unit(R) ∈ S", MULTIPLICATION), SUBRING),
    "SR5": ("部分環:元は台の元", (RING, SUBRING, "x ∈ S"), "x ∈ Car(R)"),
    "SR6": ("部分環:零元の所属", (RING, SUBRING), "zero(R) ∈ S"),
    "SR7": ("部分環:和で閉じる", (RING, SUBRING, "x ∈ S", "y ∈ S"), "add(R, x, y) ∈ S"),
    "SR8": ("部分環:加法の逆元で閉じる", (RING, SUBRING, "x ∈ S"), "neg(R, x) ∈ S"),
    "SR9": ("部分環:全体", (RING,), f"IsSubring({CARRIER}, R)"),
    "SR10": ("部分環:イデアルである部分環は全体", (RING, "IsSubring(I, R)", IDEAL),
             "I = Car(R)"),
    "RK1": ("環準同型:核の所属", ("IsSet(Car(R))",),
            f"x ∈ {KERNEL} ↔ (x ∈ {CARRIER} ∧ ev(f, x) = zero(S))"),
    "RK2": ("環準同型:核はイデアル", SOURCE_TARGET, f"IsIdeal({KERNEL}, R)"),
    "RK3": ("環準同型:単射と核が零", SOURCE_TARGET,
            f"IsInjection(f, {CARRIER}, Car(S)) ↔ {KERNEL} = {{}}(zero(R))"),
    "RK4": ("環準同型:核が全体になる条件", SOURCE_TARGET,
            f"{KERNEL} = {CARRIER} ↔ zero(S) = unit(S)"),
    "RK5": ("環準同型:恒等写像の核", (RING,),
            f"Ker(id({CARRIER}), {ADDITIVE_R}, {ADDITIVE_R}) = {{}}(zero(R))"),
    "RK6": ("環準同型:像は部分環", SOURCE_TARGET, f"IsSubring({IMAGE}, S)"),
}

