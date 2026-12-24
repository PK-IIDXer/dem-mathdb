"""Ordered rings, ordered fields and their fractions."""

from dem.types import FunctionDefinitionInput, PredicateDefinitionInput


def add_compat(r):
    return (f"(∀ x. ∀ y. ∀ z. (x ∈ Car({r}) → (y ∈ Car({r}) → (z ∈ Car({r}) → "
            f"(le({r}, x, y) → le({r}, add({r}, x, z), add({r}, y, z)))))))")


def pos_mul(r):
    return (f"(∀ x. ∀ y. (x ∈ Car({r}) → (y ∈ Car({r}) → (lt({r}, zero({r}), x) → "
            f"(lt({r}, zero({r}), y) → lt({r}, zero({r}), op({r}, x, y)))))))")

ADD_COMPAT = add_compat("R")
POS_MUL = pos_mul("R")
FRAC_REL = "LocRel(R, NonZero(R))"
FRAC_ORD_BODY = (
    "{|} q. (∃ a. ∃ s. ∃ b. ∃ t. (a ∈ Car(R) ∧ (s ∈ NonZero(R) ∧ (b ∈ Car(R) ∧ (t ∈ NonZero(R) ∧ "
    "(le(R, zero(R), op(R, add(R, op(R, b, s), neg(R, op(R, a, t))), op(R, s, t))) ∧ "
    f"q = ⟨,⟩(EqClass({FRAC_REL}, ⟨,⟩(a, s)), EqClass({FRAC_REL}, ⟨,⟩(b, t)))))))))"
)
ISO_ORDER = ("(∀ x. ∀ y. (x ∈ Car(R) → (y ∈ Car(R) → "
             "(le(R, x, y) ↔ le(S, ev(f, x), ev(f, y))))))")
ORDERED_RING_ISO_BODY = f"IsRingIso(f, R, S) ∧ {ISO_ORDER}"
NATIN_BODY = ("{|} x. (x ∈ Car(R) ∧ (∀ u. (IsSet(u) → ((zero(R) ∈ u ∧ "
              "(∀ y. (y ∈ u → add(R, y, unit(R)) ∈ u))) → x ∈ u))))")

DEFINITIONS = (
    ("ordRingStr", FunctionDefinitionInput, ("X", "a", "m", "O"),
     "{|} p. (p = ⟨,⟩(ℓcar, X) ∨ (p = ⟨,⟩(ℓop, m) ∨ (p = ⟨,⟩(ℓadd, a) ∨ p = ⟨,⟩(ℓord, O))))",
     r"\left(#1, #2, #3, #4\right)"),
    ("IsOrderedRing", PredicateDefinitionInput, ("R",),
     f"IsCommRing(R) ∧ (¬(zero(R) = unit(R)) ∧ (IsLinearOrder(R) ∧ ({ADD_COMPAT} ∧ {POS_MUL})))",
     r"#1 \mathrel{\mathsf{IsOrderedRing}}"),
    ("IsOrderedField", PredicateDefinitionInput, ("F",), "IsOrderedRing(F) ∧ IsField(F)",
     r"#1 \mathrel{\mathsf{IsOrderedField}}"),
    ("abs", FunctionDefinitionInput, ("R", "x"), "max(R, x, neg(R, x))", r"\left|#2\right|_{#1}"),
    ("NatIn", FunctionDefinitionInput, ("R",), NATIN_BODY, r"\mathbb{N}_{#1}"),
    ("IsArchimedean", PredicateDefinitionInput, ("R",), "IsOrderedRing(R) ∧ ¬(IsBoundedAbove(NatIn(R), R))",
     r"#1 \mathrel{\mathsf{IsArchimedean}}"),
    ("IsCompleteOrderedField", PredicateDefinitionInput, ("F",), "IsOrderedField(F) ∧ HasLubProperty(F)",
     r"#1 \mathrel{\mathsf{IsCompleteOrderedField}}"),
    ("FracOrd", FunctionDefinitionInput, ("R",), FRAC_ORD_BODY, r"\operatorname{FracOrd}\left(#1\right)"),
    ("ordFrac", FunctionDefinitionInput, ("R",),
     "ordRingStr(Car(Frac(R)), AddOpr(Frac(R)), Opr(Frac(R)), FracOrd(R))",
     r"\operatorname{Frac}_{\leq}\left(#1\right)"),
    ("IsOrderedRingIso", PredicateDefinitionInput, ("f", "R", "S"), ORDERED_RING_ISO_BODY,
     r"#1 \mathrel{\mathsf{IsOrderedRingIsoFrom}} #2 \mathrel{\mathsf{To}} #3"),
)
VARIABLES = ("O",)

SETS4 = ("IsSet(X)", "IsSet(a)", "IsSet(m)", "IsSet(O)")
ORS = "ordRingStr(X, a, m, O)"
SAME = ("Car(R) = Car(T)", "AddOpr(R) = AddOpr(T)", "Opr(R) = Opr(T)")
OR_R, OF_F = "IsOrderedRing(R)", "IsOrderedField(F)"
R2 = ("x ∈ Car(R)", "y ∈ Car(R)")
R3 = (*R2, "z ∈ Car(R)")
TWO_F = "add(F, unit(F), unit(F))"
FMAP = "LocMap(R, NonZero(R))"


def fcls(a, s):
    return f"EqClass(LocRel(R, NonZero(R)), ⟨,⟩({a}, {s}))"


def frac_diff(a, s, b, t):
    return f"op(R, add(R, op(R, {b}, {s}), neg(R, op(R, {a}, {t}))), op(R, {s}, {t}))"


AST_NZ = ("a ∈ Car(R)", "s ∈ NonZero(R)", "b ∈ Car(R)", "t ∈ NonZero(R)")

STATEMENTS = {
    "ORS0": ("順序環の構造:順序のラベルは加法のラベルと異なる", (),
            "¬(ℓord = ℓadd)"),
    "ORS1": ("順序環の構造:台", (*SETS4,),
            "Car(ordRingStr(X, a, m, O)) = X"),
    "ORS2": ("順序環の構造:乗法", (*SETS4,),
            "Opr(ordRingStr(X, a, m, O)) = m"),
    "ORS3": ("順序環の構造:加法", (*SETS4,),
            "AddOpr(ordRingStr(X, a, m, O)) = a"),
    "ORS4": ("順序環の構造:順序", (*SETS4,),
            "OrdRel(ordRingStr(X, a, m, O)) = O"),
    "ORS5": ("順序環の構造:環の部分", (*SETS4,),
            "Car(ordRingStr(X, a, m, O)) = Car(ringStr(X, a, m)) ∧ (AddOpr(ordRingStr(X, a, m, O)) = AddOpr(ringStr(X, a, m)) ∧ Opr(ordRingStr(X, a, m, O)) = Opr(ringStr(X, a, m)))"),
    "CT1": ("成分が等しい構造:乗法の値", ("Opr(R) = Opr(T)",),
            "op(R, x, y) = op(T, x, y)"),
    "CT2": ("成分が等しい構造:加法の値", ("AddOpr(R) = AddOpr(T)",),
            "add(R, x, y) = add(T, x, y)"),
    "CT3": ("成分が等しい構造:零元", ("Car(R) = Car(T)", "AddOpr(R) = AddOpr(T)",),
            "zero(R) = zero(T)"),
    "CT4": ("成分が等しい構造:加法の逆元", ("Car(R) = Car(T)", "AddOpr(R) = AddOpr(T)",),
            "neg(R, x) = neg(T, x)"),
    "CT5": ("成分が等しい構造:モノイドと単位元", ("Car(R) = Car(T)", "Opr(R) = Opr(T)", "IsMonoid(R)",),
            "IsMonoid(T) ∧ unit(R) = unit(T)"),
    "CT6": ("成分が等しい構造:環", (*SAME, "IsRing(R)",),
            "IsRing(T)"),
    "CT7": ("成分が等しい構造:可換環", (*SAME, "IsCommRing(R)",),
            "IsCommRing(T)"),
    "CT8": ("成分が等しい構造:可逆元と逆元", ("Car(R) = Car(T)", "Opr(R) = Opr(T)", "IsMonoid(R)", "IsInvertible(R, x)",),
            "IsInvertible(T, x) ∧ inv(R, x) = inv(T, x)"),
    "CT9": ("成分が等しい構造:整域", (*SAME, "IsIntegralDomain(R)",),
            "IsIntegralDomain(T)"),
    "CT10": ("成分が等しい構造:体", (*SAME, "IsField(R)",),
            "IsField(T)"),
    "CT11": ("成分が等しい構造:始域の環準同型", (*SAME, "IsMonoid(R)",),
            "(IsRingHom(f, R, S) ↔ IsRingHom(f, T, S))"),
    "CT12": ("成分が等しい構造:終域の環準同型", (*SAME, "IsMonoid(R)",),
            "(IsRingHom(f, S, R) ↔ IsRingHom(f, S, T))"),
    "CT13": ("成分が等しい構造:始域の環同型", (*SAME, "IsMonoid(R)",),
            "(IsRingIso(f, R, S) ↔ IsRingIso(f, T, S))"),
    "CT14": ("成分が等しい構造:終域のモノイド準同型", ("Car(R) = Car(T)", "Opr(R) = Opr(T)", "IsMonoid(R)",),
            "(IsMonoidHom(f, G, R) ↔ IsMonoidHom(f, G, T))"),
    "ORG1": ("順序環:可換環である", (OR_R,),
            "IsCommRing(R)"),
    "ORG2": ("順序環:零元と単位元は異なる", (OR_R,),
            "¬(zero(R) = unit(R))"),
    "ORG3": ("順序環:全順序", (OR_R,),
            "IsLinearOrder(R)"),
    "ORG4": ("順序環:加法と両立", (OR_R, *R3, "le(R, x, y)",),
            "le(R, add(R, x, z), add(R, y, z))"),
    "ORG5": ("順序環:正の元の積は正", (OR_R, *R2, "lt(R, zero(R), x)", "lt(R, zero(R), y)",),
            "lt(R, zero(R), op(R, x, y))"),
    "ORG6": ("順序環:導入", ("IsCommRing(R)", "¬(zero(R) = unit(R))", "IsLinearOrder(R)", ADD_COMPAT, POS_MUL,),
            OR_R),
    "ORG7": ("順序環:左からの加法と両立", (OR_R, *R3, "le(R, x, y)",),
            "le(R, add(R, z, x), add(R, z, y))"),
    "ORG8": ("順序環:狭義の加法と両立", (OR_R, *R3, "lt(R, x, y)",),
            "lt(R, add(R, x, z), add(R, y, z))"),
    "ORG9": ("順序環:差が非負", (OR_R, *R2,),
            "(le(R, x, y) ↔ le(R, zero(R), add(R, y, neg(R, x))))"),
    "ORG10": ("順序環:非負の元の符号反転", (OR_R, "x ∈ Car(R)",),
            "(le(R, zero(R), x) ↔ le(R, neg(R, x), zero(R)))"),
    "ORG11": ("順序環:非負の元の積は非負", (OR_R, *R2, "le(R, zero(R), x)", "le(R, zero(R), y)",),
            "le(R, zero(R), op(R, x, y))"),
    "ORG12": ("順序環:平方は非負", (OR_R, "x ∈ Car(R)",),
            "le(R, zero(R), op(R, x, x))"),
    "ORG13": ("順序環:単位元は正", (OR_R,),
            "lt(R, zero(R), unit(R))"),
    "ORG14": ("順序環:正の元を掛けても大小は保たれる", (OR_R, *R3, "lt(R, zero(R), z)", "le(R, x, y)",),
            "le(R, op(R, z, x), op(R, z, y))"),
    "ORG15": ("順序環:正の元を掛けても狭義の大小は保たれる", (OR_R, *R3, "lt(R, zero(R), z)", "lt(R, x, y)",),
            "lt(R, op(R, z, x), op(R, z, y))"),
    "ORG16": ("順序環:整域である", (OR_R,),
            "IsIntegralDomain(R)"),
    "ORG17": ("順序環:非負の元の和は非負", (OR_R, *R2, "le(R, zero(R), x)", "le(R, zero(R), y)",),
            "le(R, zero(R), add(R, x, y))"),
    "ORG18": ("順序環:二は正", (OR_R,),
            "lt(R, zero(R), add(R, unit(R), unit(R)))"),
    "ORG19": ("順序環:非零の元の平方は正", (OR_R, "x ∈ Car(R)", "¬(x = zero(R))",),
            "lt(R, zero(R), op(R, x, x))"),
    "OF1": ("順序体:順序環である", (OF_F,),
            "IsOrderedRing(F)"),
    "OF2": ("順序体:体である", (OF_F,),
            "IsField(F)"),
    "OF3": ("順序体:導入", ("IsOrderedRing(F)", "IsField(F)",),
            OF_F),
    "OF4": ("順序体:正の元の逆元は正", (OF_F, "x ∈ Car(F)", "lt(F, zero(F), x)",),
            "lt(F, zero(F), inv(F, x))"),
    "OF5": ("順序体:中点は間にある", (OF_F, "x ∈ Car(F)", "y ∈ Car(F)", "lt(F, x, y)",),
            f"lt(F, x, op(F, add(F, x, y), inv(F, {TWO_F}))) ∧ lt(F, op(F, add(F, x, y), inv(F, {TWO_F})), y)"),
    "OF6": ("順序体:稠密である", (OF_F,),
            "IsDense(F)"),
    "AB1": ("絶対値:非負の元", (OR_R, "x ∈ Car(R)", "le(R, zero(R), x)",),
            "abs(R, x) = x"),
    "AB2": ("絶対値:非正の元", (OR_R, "x ∈ Car(R)", "le(R, x, zero(R))",),
            "abs(R, x) = neg(R, x)"),
    "AB3": ("絶対値:台の元", (OR_R, "x ∈ Car(R)",),
            "abs(R, x) ∈ Car(R)"),
    "AB4": ("絶対値:非負", (OR_R, "x ∈ Car(R)",),
            "le(R, zero(R), abs(R, x))"),
    "AB5": ("絶対値:零となる条件", (OR_R, "x ∈ Car(R)",),
            "(abs(R, x) = zero(R) ↔ x = zero(R))"),
    "AB6": ("絶対値:符号を変えても同じ", (OR_R, "x ∈ Car(R)",),
            "abs(R, neg(R, x)) = abs(R, x)"),
    "AB7": ("絶対値:元を挟む", (OR_R, "x ∈ Car(R)",),
            "le(R, neg(R, abs(R, x)), x) ∧ le(R, x, abs(R, x))"),
    "AB8": ("絶対値:積", (OR_R, *R2,),
            "abs(R, op(R, x, y)) = op(R, abs(R, x), abs(R, y))"),
    "AB9": ("絶対値:三角不等式", (OR_R, *R2,),
            "le(R, abs(R, add(R, x, y)), add(R, abs(R, x), abs(R, y)))"),
    "AB10": ("絶対値:上からの評価の言い換え", (OR_R, *R2,),
            "(le(R, abs(R, x), y) ↔ (le(R, neg(R, y), x) ∧ le(R, x, y)))"),
    "AB11": ("絶対値:逆三角不等式", (OR_R, *R2,),
            "le(R, add(R, abs(R, x), neg(R, abs(R, y))), abs(R, add(R, x, neg(R, y))))"),
    "NI1": ("環内自然数:集合性", (),
            "IsSet(NatIn(R))"),
    "NI2": ("環内自然数:所属", (),
            "(x ∈ NatIn(R) ↔ (x ∈ Car(R) ∧ (∀ u. (IsSet(u) → ((zero(R) ∈ u ∧ (∀ y. (y ∈ u → add(R, y, unit(R)) ∈ u))) → x ∈ u)))))"),
    "NI3": ("環内自然数:零", ("IsRing(R)",),
            "zero(R) ∈ NatIn(R)"),
    "NI4": ("環内自然数:一を足す", ("IsRing(R)", "x ∈ NatIn(R)",),
            "add(R, x, unit(R)) ∈ NatIn(R)"),
    "NI5": ("環内自然数:帰納法", ("IsRing(R)", "φ¹(zero(R))", "(∀ x. (x ∈ NatIn(R) → (φ¹(x) → φ¹(add(R, x, unit(R))))))",),
            "(∀ x. (x ∈ NatIn(R) → φ¹(x)))"),
    "NI6": ("環内自然数:台に含まれる", (),
            "NatIn(R) ⊂ Car(R)"),
    "NI7": ("環内自然数:非負", (OR_R, "x ∈ NatIn(R)",),
            "le(R, zero(R), x)"),
    "NI8": ("環内自然数:和で閉じる", ("IsRing(R)", "x ∈ NatIn(R)", "y ∈ NatIn(R)",),
            "add(R, x, y) ∈ NatIn(R)"),
    "NI9": ("環内自然数:積で閉じる", ("IsRing(R)", "x ∈ NatIn(R)", "y ∈ NatIn(R)",),
            "op(R, x, y) ∈ NatIn(R)"),
    "NI10": ("環内自然数:環準同型の像", ("IsRing(R)", "IsRing(S)", "IsRingHom(f, R, S)",),
            "Image(f, NatIn(R)) = NatIn(S)"),
    "AR1": ("アルキメデス性:順序環である", ("IsArchimedean(R)",),
            OR_R),
    "AR2": ("アルキメデス性:環内自然数は上に有界でない", ("IsArchimedean(R)",),
            "¬(IsBoundedAbove(NatIn(R), R))"),
    "AR3": ("アルキメデス性:導入", (OR_R, "¬(IsBoundedAbove(NatIn(R), R))",),
            "IsArchimedean(R)"),
    "AR4": ("アルキメデス性:どの元より大きい環内自然数がある", ("IsArchimedean(R)", "x ∈ Car(R)",),
            "(∃ n. (n ∈ NatIn(R) ∧ lt(R, x, n)))"),
    "AR5": ("アルキメデス性:完備順序体はアルキメデス的", ("IsCompleteOrderedField(F)",),
            "IsArchimedean(F)"),
    "AR6": ("アルキメデス性:正の元より小さい逆数", ("IsArchimedean(F)", "IsField(F)", "x ∈ Car(F)", "lt(F, zero(F), x)",),
            "(∃ n. (n ∈ NatIn(F) ∧ (lt(F, zero(F), n) ∧ lt(F, inv(F, n), x))))"),
    "AR7": ("アルキメデス性:倍数はどの元も超える", ("IsArchimedean(F)", "IsField(F)", "x ∈ Car(F)", "y ∈ Car(F)", "lt(F, zero(F), x)",),
            "(∃ n. (n ∈ NatIn(F) ∧ lt(F, y, op(F, n, x))))"),
    "CF1": ("完備順序体:除去", ("IsCompleteOrderedField(F)",),
            f"{OF_F} ∧ HasLubProperty(F)"),
    "CF2": ("完備順序体:導入", (OF_F, "HasLubProperty(F)",),
            "IsCompleteOrderedField(F)"),
    "SQ1": ("完備順序体:二の正の平方根", ("IsCompleteOrderedField(F)",),
            "(∃ s. (s ∈ Car(F) ∧ (lt(F, zero(F), s) ∧ op(F, s, s) = add(F, unit(F), unit(F)))))"),
    "FO1": ("商体の順序:関係の所属", (OR_R, *AST_NZ,),
            f"(⟨,⟩({fcls('a', 's')}, {fcls('b', 't')}) ∈ FracOrd(R) ↔ le(R, zero(R), {frac_diff('a', 's', 'b', 't')}))"),
    "FO2a": ("商体の順序:第一引数の代表元によらない", (OR_R, *AST_NZ, "e ∈ Car(R)", "h ∈ NonZero(R)", "op(R, a, h) = op(R, e, s)",),
            f"(le(R, zero(R), {frac_diff('a', 's', 'b', 't')}) ↔ le(R, zero(R), {frac_diff('e', 'h', 'b', 't')}))"),
    "FO2b": ("商体の順序:第二引数の代表元によらない", (OR_R, *AST_NZ, "e ∈ Car(R)", "h ∈ NonZero(R)", "op(R, b, h) = op(R, e, t)",),
            f"(le(R, zero(R), {frac_diff('a', 's', 'b', 't')}) ↔ le(R, zero(R), {frac_diff('a', 's', 'e', 'h')}))"),
    "FO3": ("商体の順序:環の部分", ("IsIntegralDomain(R)",),
            "Car(ordFrac(R)) = Car(Frac(R)) ∧ (AddOpr(ordFrac(R)) = AddOpr(Frac(R)) ∧ Opr(ordFrac(R)) = Opr(Frac(R)))"),
    "FO4": ("商体の順序:順序の成分", ("IsIntegralDomain(R)",),
            "OrdRel(ordFrac(R)) = FracOrd(R)"),
    "FO5": ("商体の順序:体である", ("IsIntegralDomain(R)",),
            "IsField(ordFrac(R))"),
    "FO6": ("商体の順序:全順序", (OR_R,),
            "IsLinearOrder(ordFrac(R))"),
    "FO7": ("商体の順序:差の符号", (OR_R, *AST_NZ,),
            f"(le(ordFrac(R), {fcls('a', 's')}, {fcls('b', 't')}) ↔ le(ordFrac(R), zero(ordFrac(R)), add(ordFrac(R), {fcls('b', 't')}, neg(ordFrac(R), {fcls('a', 's')}))))"),
    "FO8": ("商体の順序:順序体である", (OR_R,),
            "IsOrderedField(ordFrac(R))"),
    "FO9": ("商体の順序:標準写像は大小を保ち反映する", (OR_R, *R2,),
            f"(le(R, x, y) ↔ le(ordFrac(R), ev({FMAP}, x), ev({FMAP}, y)))"),
    "FO10": ("商体の順序:標準写像は単射な環準同型", (OR_R,),
            f"IsRingHom({FMAP}, R, ordFrac(R)) ∧ IsInjection({FMAP}, Car(R), Car(ordFrac(R)))"),
    "FO11": ("商体の順序:正の分母による表示", (OR_R, "z ∈ Car(ordFrac(R))",),
            f"(∃ a. ∃ s. (a ∈ Car(R) ∧ (s ∈ Car(R) ∧ (lt(R, zero(R), s) ∧ z = {fcls('a', 's')}))))"),
    "FO12": ("商体の順序:正の分母での大小", (OR_R, "a ∈ Car(R)", "s ∈ Car(R)", "b ∈ Car(R)", "t ∈ Car(R)", "lt(R, zero(R), s)", "lt(R, zero(R), t)",),
            f"(le(ordFrac(R), {fcls('a', 's')}, {fcls('b', 't')}) ↔ le(R, op(R, a, t), op(R, b, s)))"),
    "FO13": ("商体の順序:環内自然数は標準写像の像", (OR_R,),
            f"NatIn(ordFrac(R)) = Image({FMAP}, NatIn(R))"),
}

STATEMENTS.update({
    "ORSa": ("順序環の構造:四点の集合性", tuple(f"IsSet({v})" for v in "abcd"),
             "IsSet(({|} q. (q = a ∨ (q = b ∨ (q = c ∨ q = d)))))"),
    "ORSb": ("順序環の構造:所属", (),
             f"∀ q. (q ∈ {ORS} ↔ (q = ⟨,⟩(ℓcar, X) ∨ (q = ⟨,⟩(ℓop, m) ∨ (q = ⟨,⟩(ℓadd, a) ∨ q = ⟨,⟩(ℓord, O)))))"),
})
for key, source, dest in (("CT11", "IsRingHom(f, R, S)", "IsRingHom(f, T, S)"),
                          ("CT12", "IsRingHom(f, S, R)", "IsRingHom(f, S, T)"),
                          ("CT14", "IsMonoidHom(f, G, R)", "IsMonoidHom(f, G, T)")):
    label, premises, _ = STATEMENTS[key]
    STATEMENTS[key + "a"] = (label + "の移送", (*premises, source), dest)

STATEMENTS.update({
    "ORGna": ("順序環:符号反転による大小の逆転", (OR_R, *R2),
              "(le(R, x, y) ↔ le(R, neg(R, y), neg(R, x)))"),
    "ORGnb": ("順序環:非正の元の符号反転", (OR_R, R2[0]),
              "(le(R, x, zero(R)) ↔ le(R, zero(R), neg(R, x)))"),
    "ORGnc": ("順序環:負の元の加法逆元は正", (OR_R, R2[0], "lt(R, x, zero(R))"),
              "lt(R, zero(R), neg(R, x))"),
    "ORGd": ("順序環:正の因子の消去", (OR_R, *R2, "lt(R, zero(R), x)", "op(R, x, y) = zero(R)"),
             "y = zero(R)"),
    "ORGp": ("順序環:正の因子と積の非負性", (OR_R, *R2, "lt(R, zero(R), y)"),
             "(le(R, zero(R), op(R, x, y)) ↔ le(R, zero(R), x))"),
    "ORGq": ("順序環:一は二より小さい", (OR_R,), "lt(R, unit(R), add(R, unit(R), unit(R)))"),
})
STATEMENTS.update({
    "OFa": ("順序体:二倍して二で割る", (OF_F, "x ∈ Car(F)"),
            f"op(F, add(F, x, x), inv(F, {TWO_F})) = x"),
    "ABa": ("絶対値:非負の二元の積", (OR_R, *R2, "le(R, zero(R), x)", "le(R, zero(R), y)"),
            "abs(R, op(R, x, y)) = op(R, abs(R, x), abs(R, y))"),
    "ABb": ("絶対値:非負の左因子", (OR_R, *R2, "le(R, zero(R), x)"),
            "abs(R, op(R, x, y)) = op(R, abs(R, x), abs(R, y))"),
})
HOM = ("IsRing(R)", "IsRing(S)", "IsRingHom(f, R, S)")
STATEMENTS.update({
    "NIa": ("環内自然数:準同型による保存", HOM, "∀ x. (x ∈ NatIn(R) → ev(f, x) ∈ NatIn(S))"),
    "NIb": ("環内自然数:像への所属", HOM, "∀ y. (y ∈ NatIn(S) → y ∈ Image(f, NatIn(R)))"),
})
D = TWO_F
ROOT_CUT = f"({{|}} x. (x ∈ Car(F) ∧ lt(F, op(F, x, x), {D})))"
SQ_BASE = (OF_F, "s ∈ Car(F)", "lt(F, zero(F), s)")
SQ_STEP = f"op(F, t, add(F, s, {D})) = add(F, op(F, {D}, s), {D})"
SQ_PAIR = (*SQ_BASE, "t ∈ Car(F)", f"lt(F, t, {D})", SQ_STEP)
SQ_SUP = f"IsSupremum(s, {ROOT_CUT}, F)"
STATEMENTS.update({
    "SQset": ("順序体:平方が二未満の元の集合性", (), f"IsSet({ROOT_CUT})"),
    "SQmem": ("順序体:平方が二未満の元の集合への所属", (),
              f"(x ∈ {ROOT_CUT} ↔ (x ∈ Car(F) ∧ lt(F, op(F, x, x), {D})))"),
    "SQub": ("順序体:正で平方が二以上の上界", (*SQ_BASE, f"le(F, {D}, op(F, s, s))"),
             f"IsUpperBound(s, {ROOT_CUT}, F)"),
    "SQa": ("順序体:平方根の近似値の存在", SQ_BASE,
            f"∃ t. (t ∈ Car(F) ∧ (lt(F, zero(F), t) ∧ (lt(F, t, {D}) ∧ {SQ_STEP})))"),
    "SQb": ("順序体:近似値と二の平方根の比較", SQ_PAIR,
            f"(lt(F, s, t) → lt(F, op(F, t, t), {D})) ∧ (lt(F, t, s) → lt(F, {D}, op(F, t, t)))"),
    "SQc": ("完備順序体:平方が二未満の元の正の上限", (OF_F, "HasLubProperty(F)"),
            f"∃ s. (s ∈ Car(F) ∧ (lt(F, zero(F), s) ∧ {SQ_SUP}))"),
    "SQeq": ("順序体:上限と近似値の一致", (*SQ_PAIR, "lt(F, zero(F), t)", SQ_SUP), "s = t"),
})
DOM = ("IsIntegralDomain(R)",)
K = "ordFrac(R)"
C = f"Car({K})"
FC = "Car(Frac(R))"
REL = "FracOrd(R)"
A, B = fcls("a", "s"), fcls("b", "t")
PAIR = f"⟨,⟩({A}, {B})"
DIFF = frac_diff("a", "s", "b", "t")
SIGN = f"le(R, zero(R), {DIFF})"
STATEMENTS.update({
    "FOclass": ("商体の順序:類の所属", (*DOM, *AST_NZ[:2]), f"{A} ∈ {FC}"),
    "FObound": ("商体の順序:関係の元は商体の元の対", (*DOM, FRAC_ORD_BODY.split(" q. ", 1)[1]),
                f"q ∈ {FC} × {FC}"),
    "FOset": ("商体の順序:関係の集合性", DOM, f"IsSet({REL})"),
    "FOrel": ("商体の順序:商体上の関係", DOM, f"IsRelation({REL}, {FC}, {FC})"),
    "FOraw": ("商体の順序:関係の元の表示", DOM,
              f"(q ∈ {REL} ↔ {FRAC_ORD_BODY.split(' q. ', 1)[1]})"),
    "FOle": ("商体の順序:類の大小", (OR_R, *AST_NZ), f"(le({K}, {A}, {B}) ↔ {SIGN})"),
    "FOpair": ("商体の順序:類の対の等しさから交差積の等式",
               (*DOM, *AST_NZ, "c ∈ Car(R)", "u ∈ NonZero(R)", "d ∈ Car(R)", "v ∈ NonZero(R)",
                f"{PAIR} = ⟨,⟩({fcls('c','u')}, {fcls('d','v')})"),
               "op(R, a, u) = op(R, c, s) ∧ op(R, b, v) = op(R, d, t)"),
    "FOswap": ("商体の順序:積の因子の交換", (OR_R, *R3),
               "op(R, op(R, x, y), z) = op(R, op(R, x, z), y)"),
})
for side, label in (("L", "第一"), ("R", "第二")):
    ah, sh, bh, th = (f"op(R, {v}, h)" for v in "asbt")
    scaled = frac_diff(ah, sh, "b", "t") if side == "L" else frac_diff("a", "s", bh, th)
    STATEMENTS["FOscale" + side] = (
        f"商体の順序:{label}引数の分子と分母の同時倍",
        (OR_R, *AST_NZ, "h ∈ NonZero(R)"),
        f"(le(R, zero(R), {scaled}) ↔ {SIGN})")

def positive(v):
    return f"lt(R, zero(R), {v})"


def in_ring(*vs):
    return tuple(f"{v} ∈ Car(R)" for v in vs)


POS2 = (*in_ring("a", "s", "b", "t"), positive("s"), positive("t"))
MEM = tuple(f"{v} ∈ {C}" for v in "xyz")
POS_DEN = (*in_ring("a", "s"), positive("s"))
SAME_DEN = (*POS_DEN, *in_ring("b"))
BS = fcls("b", "s")
ZERO = f"zero({K})"
STATEMENTS.update({
    "FOmem": ("商体の順序:正の分母の類の所属", (OR_R, *POS_DEN), f"{A} ∈ {C}"),
    "FOextend": ("商体の順序:分子と分母の同時倍は同じ類", (OR_R, *POS_DEN, *in_ring("t"), positive("t")),
                 f"{A} = {fcls('op(R, a, t)', 'op(R, s, t)')}"),
    "FOcmp": ("商体の順序:正の共通分母での大小", (OR_R, *SAME_DEN),
              f"(le({K}, {A}, {BS}) ↔ le(R, a, b))"),
    "FOtwo": ("商体の順序:二元の正の共通分母", (OR_R, *MEM[:2]),
              f"∃ a. ∃ b. ∃ s. (a ∈ Car(R) ∧ (b ∈ Car(R) ∧ (s ∈ Car(R) ∧ ({positive('s')} ∧ "
              f"(x = {A} ∧ y = {BS})))))"),
    "FOthree": ("商体の順序:三元の正の共通分母", (OR_R, *MEM),
                f"∃ a. ∃ b. ∃ c. ∃ s. (a ∈ Car(R) ∧ (b ∈ Car(R) ∧ (c ∈ Car(R) ∧ (s ∈ Car(R) ∧ "
                f"({positive('s')} ∧ (x = {A} ∧ (y = {BS} ∧ z = {fcls('c','s')})))))))"),
    "FOa": ("商体の順序:反射律", (OR_R, MEM[0]), f"le({K}, x, x)"),
    "FOb": ("商体の順序:推移律", (OR_R, *MEM, f"le({K}, x, y)", f"le({K}, y, z)"), f"le({K}, x, z)"),
    "FOc": ("商体の順序:反対称律", (OR_R, *MEM[:2], f"le({K}, x, y)", f"le({K}, y, x)"), "x = y"),
    "FOd": ("商体の順序:比較可能性", (OR_R, *MEM[:2]), f"le({K}, x, y) ∨ le({K}, y, x)"),
    "FOadd": ("商体の順序:加法との両立", (OR_R, *MEM, f"le({K}, x, y)"),
              f"le({K}, add({K}, x, z), add({K}, y, z))"),
    "FOsum": ("商体の順序:類の和", (OR_R, *POS2),
              f"add({K}, {A}, {B}) = {fcls('add(R, op(R, a, t), op(R, b, s))', 'op(R, s, t)')}"),
    "FOmul": ("商体の順序:類の積", (OR_R, *POS2),
              f"op({K}, {A}, {B}) = {fcls('op(R, a, b)', 'op(R, s, t)')}"),
    "FOzero": ("商体の順序:正の分母での零", (OR_R, *in_ring("s"), positive("s")),
               f"{ZERO} = {fcls('zero(R)', 's')}"),
    "FOpos": ("商体の順序:正の分母の類が正となる条件", (OR_R, *POS_DEN),
              f"(lt({K}, {ZERO}, {A}) ↔ {positive('a')})"),
    "FOe": ("商体の順序:正の元の積は正", (OR_R, *MEM[:2], f"lt({K}, {ZERO}, x)", f"lt({K}, {ZERO}, y)"),
            f"lt({K}, {ZERO}, op({K}, x, y))"),
})
# Inverse of a ring isomorphism, built as the graph of {(y, x) | f(x) = y}.
INVERSE = ("({|} q. (∃ x. ∃ y. (x ∈ Car(S) ∧ (y ∈ Car(R) ∧ "
           "(ev(f, y) = x ∧ q = ⟨,⟩(x, y))))))")
RING_ISO = ("IsRing(R)", "IsRing(S)", "IsRingIso(f, R, S)")
INVERSE_TOTAL = "(∀ x. (x ∈ Car(S) → (∃! y. (y ∈ Car(R) ∧ ev(f, y) = x))))"
LEFT_INVERSE = f"(∀ x. (x ∈ Car(R) → ev({INVERSE}, ev(f, x)) = x))"
RIGHT_INVERSE = f"(∀ y. (y ∈ Car(S) → ev(f, ev({INVERSE}, y)) = y))"
ORDERED_INVERSE = (
    "(∃ g. (IsOrderedRingIso(g, S, R) ∧ ((∀ x. (x ∈ Car(R) → ev(g, ev(f, x)) = x)) ∧ "
    "(∀ y. (y ∈ Car(S) → ev(f, ev(g, y)) = y)))))"
)
ORDERED_ISO = "IsOrderedRingIso(f, R, S)"
STATEMENTS.update({
    "RIV0": ("環同型:逆向きの値の一意存在", RING_ISO, INVERSE_TOTAL),
    "RIV1": ("環同型:逆向きのグラフは写像", RING_ISO, f"IsMap({INVERSE}, Car(S), Car(R))"),
    "RIV2": ("環同型:逆写像は右逆", RING_ISO, RIGHT_INVERSE),
    "RIV3": ("環同型:逆写像は左逆", RING_ISO, LEFT_INVERSE),
    "RIV4": ("環同型:逆写像は環準同型", RING_ISO, f"IsRingHom({INVERSE}, S, R)"),
    "RIV5": ("環同型:逆写像は環同型", RING_ISO, f"IsRingIso({INVERSE}, S, R)"),
    "ORI1": ("順序環同型:環同型である", (ORDERED_ISO,), "IsRingIso(f, R, S)"),
    "ORI2": ("順序環同型:大小を保ち反映する", (ORDERED_ISO, *R2),
             "(le(R, x, y) ↔ le(S, ev(f, x), ev(f, y)))"),
    "ORI3": ("順序環同型:導入", ("IsRingIso(f, R, S)", ISO_ORDER), ORDERED_ISO),
    "ORI4": ("順序環同型:恒等写像", (OR_R,), "IsOrderedRingIso(id(Car(R)), R, R)"),
    "ORI5": ("順序環同型:合成", (OR_R, "IsOrderedRing(S)", "IsOrderedRing(T)", ORDERED_ISO,
                          "IsOrderedRingIso(f′, S, T)"), "IsOrderedRingIso(f′ ∘ f, R, T)"),
    "ORI6": ("順序環同型:逆向きの同型の存在", (OR_R, "IsOrderedRing(S)", ORDERED_ISO), ORDERED_INVERSE),
})

THEOREM_NAMES = tuple(name for name, _, _ in STATEMENTS.values())
