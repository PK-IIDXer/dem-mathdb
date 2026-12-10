"""Statements of the public equivalence relations and quotient theorems."""

FIRST_HALF = {
    "ER1": (
        "同値関係:台の集合性",
        (
            "IsEquivRel(R, X)",
        ),
        "IsSet(X)",
    ),
    "ER2": (
        "同値関係:関係である",
        (
            "IsEquivRel(R, X)",
        ),
        "IsRelation(R, X, X)",
    ),
    "ER3": (
        "同値関係:反射律",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
        ),
        "⟨,⟩(x, x) ∈ R",
    ),
    "ER4": (
        "同値関係:対称律",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
            "y ∈ X",
            "⟨,⟩(x, y) ∈ R",
        ),
        "⟨,⟩(y, x) ∈ R",
    ),
    "ER5": (
        "同値関係:推移律",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
            "y ∈ X",
            "z ∈ X",
            "⟨,⟩(x, y) ∈ R",
            "⟨,⟩(y, z) ∈ R",
        ),
        "⟨,⟩(x, z) ∈ R",
    ),
    "ER6": (
        "同値関係:導入",
        (
            "IsSet(X)",
            "IsRelation(R, X, X)",
            "(∀ x. (x ∈ X → ⟨,⟩(x, x) ∈ R))",
            "(∀ x. ∀ y. (x ∈ X → (y ∈ X → (⟨,⟩(x, y) ∈ R → ⟨,⟩(y, x) ∈ R))))",
            "(∀ x. ∀ y. ∀ z. (x ∈ X → (y ∈ X → (z ∈ X → (⟨,⟩(x, y) ∈ R → (⟨,⟩(y, z) ∈ R → ⟨,⟩(x, z) ∈ "
            "R))))))",
        ),
        "IsEquivRel(R, X)",
    ),
    "ER7": (
        "同値関係:恒等写像のグラフ",
        (
            "IsSet(X)",
        ),
        "IsEquivRel(id(X), X)",
    ),
    "ER8": (
        "同値関係:全体",
        (
            "IsSet(X)",
        ),
        "IsEquivRel(X × X, X)",
    ),
    "EC1": (
        "同値類:集合性",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
        ),
        "IsSet(EqClass(R, x))",
    ),
    "EC2": (
        "同値類:所属",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
        ),
        "(y ∈ EqClass(R, x) ↔ (y ∈ X ∧ ⟨,⟩(x, y) ∈ R))",
    ),
    "EC3": (
        "同値類:代表元の所属",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
        ),
        "x ∈ EqClass(R, x)",
    ),
    "EC4": (
        "同値類:台に含まれる",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
        ),
        "EqClass(R, x) ⊂ X",
    ),
    "EC5": (
        "同値類:等しい条件",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
            "y ∈ X",
        ),
        "(EqClass(R, x) = EqClass(R, y) ↔ ⟨,⟩(x, y) ∈ R)",
    ),
    "EC6": (
        "同値類:交われば等しい",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
            "y ∈ X",
            "z ∈ EqClass(R, x)",
            "z ∈ EqClass(R, y)",
        ),
        "EqClass(R, x) = EqClass(R, y)",
    ),
    "QT1": (
        "商集合:集合性",
        (
            "IsEquivRel(R, X)",
        ),
        "IsSet(Quot(X, R))",
    ),
    "QT2": (
        "商集合:所属",
        (
            "IsEquivRel(R, X)",
        ),
        "(c ∈ Quot(X, R) ↔ (∃ x. (x ∈ X ∧ c = EqClass(R, x))))",
    ),
    "QT3": (
        "商集合:同値類の所属",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
        ),
        "EqClass(R, x) ∈ Quot(X, R)",
    ),
    "QT4": (
        "商集合:元はただ 1 つの同値類に属する",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
        ),
        "(∃! c. (c ∈ Quot(X, R) ∧ x ∈ c))",
    ),
    "MP1": (
        "写像:条件による構成",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "(∀ x. (x ∈ X → (∃! y. (y ∈ Y ∧ φ²(x, y)))))",
        ),
        "IsMap(({|} q. (∃ x. ∃ y. (x ∈ X ∧ (y ∈ Y ∧ (φ²(x, y) ∧ q = ⟨,⟩(x, y)))))), X, Y)",
    ),
    "MP2": (
        "写像:条件で作った写像の値",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "(∀ x. (x ∈ X → (∃! y. (y ∈ Y ∧ φ²(x, y)))))",
            "x ∈ X",
            "y ∈ Y",
            "φ²(x, y)",
        ),
        "ev(({|} q. (∃ x. ∃ y. (x ∈ X ∧ (y ∈ Y ∧ (φ²(x, y) ∧ q = ⟨,⟩(x, y)))))), x) = y",
    ),
    "MP3": (
        "写像:値がすべて等しければ等しい",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "IsMap(f, X, Y)",
            "IsMap(g, X, Y)",
            "(∀ x. (x ∈ X → ev(f, x) = ev(g, x)))",
        ),
        "f = g",
    ),
    "PR1": (
        "標準射影:写像である",
        (
            "IsEquivRel(R, X)",
        ),
        "IsMap(QuotMap(X, R), X, Quot(X, R))",
    ),
    "PR2": (
        "標準射影:値",
        (
            "IsEquivRel(R, X)",
            "x ∈ X",
        ),
        "ev(QuotMap(X, R), x) = EqClass(R, x)",
    ),
    "UP1": (
        "商集合:両立する写像の分解",
        (
            "IsEquivRel(R, X)",
            "IsSet(Y)",
            "IsMap(f, X, Y)",
            "(∀ x. ∀ y. (x ∈ X → (y ∈ X → (⟨,⟩(x, y) ∈ R → ev(f, x) = ev(f, y)))))",
        ),
        "(∃! g. (IsMap(g, Quot(X, R), Y) ∧ (∀ x. (x ∈ X → ev(g, EqClass(R, x)) = ev(f, x)))))",
    ),
    "UP2": (
        "商集合:標準射影との合成",
        (
            "IsEquivRel(R, X)",
            "IsSet(Y)",
            "IsMap(f, X, Y)",
            "IsMap(g, Quot(X, R), Y)",
            "(∀ x. (x ∈ X → ev(g, EqClass(R, x)) = ev(f, x)))",
        ),
        "g ∘ QuotMap(X, R) = f",
    ),
    "CG1": (
        "合同関係:同値関係である",
        (
            "IsCongruence(R, f, X)",
        ),
        "IsEquivRel(R, X)",
    ),
    "CG2": (
        "合同関係:演算は写像",
        (
            "IsCongruence(R, f, X)",
        ),
        "IsMap(f, X × X, X)",
    ),
    "CG3": (
        "合同関係:演算と両立する",
        (
            "IsCongruence(R, f, X)",
            "x ∈ X",
            "y ∈ X",
            "z ∈ X",
            "w ∈ X",
            "⟨,⟩(x, y) ∈ R",
            "⟨,⟩(z, w) ∈ R",
        ),
        "⟨,⟩(ev(f, ⟨,⟩(x, z)), ev(f, ⟨,⟩(y, w))) ∈ R",
    ),
    "CG4": (
        "合同関係:導入",
        (
            "IsEquivRel(R, X)",
            "IsMap(f, X × X, X)",
            "(∀ x. ∀ y. ∀ z. ∀ w. (x ∈ X → (y ∈ X → (z ∈ X → (w ∈ X → (⟨,⟩(x, y) ∈ R → (⟨,⟩(z, w) ∈ R "
            "→ ⟨,⟩(ev(f, ⟨,⟩(x, z)), ev(f, ⟨,⟩(y, w))) ∈ R)))))))",
        ),
        "IsCongruence(R, f, X)",
    ),
    "QO1": (
        "商の演算:写像である",
        (
            "IsCongruence(R, f, X)",
        ),
        "IsMap(QuotOp(f, X, R), Quot(X, R) × Quot(X, R), Quot(X, R))",
    ),
    "QO2": (
        "商の演算:値",
        (
            "IsCongruence(R, f, X)",
            "x ∈ X",
            "y ∈ X",
        ),
        "ev(QuotOp(f, X, R), ⟨,⟩(EqClass(R, x), EqClass(R, y))) = EqClass(R, ev(f, ⟨,⟩(x, y)))",
    ),
}

SECOND_HALF = {
    "IJ1": (
        "単射:写像である",
        (
            "IsInjection(f, X, Y)",
        ),
        "IsMap(f, X, Y)",
    ),
    "IJ2": (
        "単射:値が等しければ等しい",
        (
            "IsInjection(f, X, Y)",
            "x ∈ X",
            "y ∈ X",
            "ev(f, x) = ev(f, y)",
        ),
        "x = y",
    ),
    "IJ3": (
        "単射:導入",
        (
            "IsMap(f, X, Y)",
            "(∀ x. ∀ y. (x ∈ X → (y ∈ X → (ev(f, x) = ev(f, y) → x = y))))",
        ),
        "IsInjection(f, X, Y)",
    ),
    "SJ1": (
        "全射:写像である",
        (
            "IsSurjection(f, X, Y)",
        ),
        "IsMap(f, X, Y)",
    ),
    "SJ2": (
        "全射:値をとる元の存在",
        (
            "IsSurjection(f, X, Y)",
            "y ∈ Y",
        ),
        "(∃ x. (x ∈ X ∧ ev(f, x) = y))",
    ),
    "SJ3": (
        "全射:導入",
        (
            "IsMap(f, X, Y)",
            "(∀ y. (y ∈ Y → (∃ x. (x ∈ X ∧ ev(f, x) = y))))",
        ),
        "IsSurjection(f, X, Y)",
    ),
    "BJ1": (
        "全単射:単射である",
        (
            "IsBijection(f, X, Y)",
        ),
        "IsInjection(f, X, Y)",
    ),
    "BJ2": (
        "全単射:全射である",
        (
            "IsBijection(f, X, Y)",
        ),
        "IsSurjection(f, X, Y)",
    ),
    "BJ3": (
        "全単射:導入",
        (
            "IsInjection(f, X, Y)",
            "IsSurjection(f, X, Y)",
        ),
        "IsBijection(f, X, Y)",
    ),
    "BJ4": (
        "全単射:恒等写像",
        (
            "IsSet(X)",
        ),
        "IsBijection(id(X), X, X)",
    ),
    "CO1": (
        "単射:合成",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "IsSet(Z)",
            "IsInjection(f, X, Y)",
            "IsInjection(g, Y, Z)",
        ),
        "IsInjection(g ∘ f, X, Z)",
    ),
    "CO2": (
        "全射:合成",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "IsSet(Z)",
            "IsSurjection(f, X, Y)",
            "IsSurjection(g, Y, Z)",
        ),
        "IsSurjection(g ∘ f, X, Z)",
    ),
    "CO3": (
        "全単射:合成",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "IsSet(Z)",
            "IsBijection(f, X, Y)",
            "IsBijection(g, Y, Z)",
        ),
        "IsBijection(g ∘ f, X, Z)",
    ),
    "PR3": (
        "標準射影:全射である",
        (
            "IsEquivRel(R, X)",
        ),
        "IsSurjection(QuotMap(X, R), X, Quot(X, R))",
    ),
    "IM1": (
        "写像:像の集合性",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "IsMap(f, X, Y)",
        ),
        "IsSet(Image(f, a))",
    ),
    "IM2": (
        "写像:像の所属",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "IsMap(f, X, Y)",
        ),
        "(y ∈ Image(f, a) ↔ (∃ x. (x ∈ X ∧ (x ∈ a ∧ ev(f, x) = y))))",
    ),
    "IM3": (
        "写像:像は行き先に含まれる",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "IsMap(f, X, Y)",
        ),
        "Image(f, a) ⊂ Y",
    ),
    "IM4": (
        "写像:像への全射",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "IsMap(f, X, Y)",
        ),
        "IsSurjection(f, X, Image(f, X))",
    ),
    "IM5": (
        "全射:像は行き先全体",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "IsSurjection(f, X, Y)",
        ),
        "Image(f, X) = Y",
    ),
    "KR1": (
        "写像の定める同値関係:同値関係である",
        (
            "IsSet(X)",
        ),
        "IsEquivRel(KerRel(f, X), X)",
    ),
    "KR2": (
        "写像の定める同値関係:所属",
        (
            "IsSet(X)",
            "x ∈ X",
            "y ∈ X",
        ),
        "(⟨,⟩(x, y) ∈ KerRel(f, X) ↔ ev(f, x) = ev(f, y))",
    ),
    "HT1": (
        "写像:商から像への全単射",
        (
            "IsSet(X)",
            "IsSet(Y)",
            "IsMap(f, X, Y)",
        ),
        "(∃! g. (IsBijection(g, Quot(X, KerRel(f, X)), Image(f, X)) ∧ (∀ x. (x ∈ X → ev(g, "
        "EqClass(KerRel(f, X), x)) = ev(f, x)))))",
    ),
}

CONDITION_GRAPH = (
    "{|} q. (∃ x. ∃ y. (x ∈ X ∧ (y ∈ Y ∧ (φ²(x, y) ∧ q = ⟨,⟩(x, y)))))"
)

GRAPH_HELPERS = {
    "MPa": ("写像:条件で作ったグラフは関係", ("IsSet(X)", "IsSet(Y)"),
            f"IsRelation(({CONDITION_GRAPH}), X, Y)"),
    "MPb": ("写像:条件で作ったグラフの所属", ("IsSet(X)", "IsSet(Y)", "x ∈ X", "y ∈ Y"),
            f"⟨,⟩(x, y) ∈ ({CONDITION_GRAPH}) ↔ φ²(x, y)"),
}

PROJECTION_HELPERS = {
    "PRa": ("標準射影:グラフは関係", ("IsEquivRel(R, X)",),
            "IsRelation(QuotMap(X, R), X, Quot(X, R))"),
    "PRb": ("標準射影:順序対の所属", ("IsEquivRel(R, X)", "x ∈ X", "y ∈ Quot(X, R)"),
            "⟨,⟩(x, y) ∈ QuotMap(X, R) ↔ y = EqClass(R, x)"),
}

DESCENT_VALUE = "∃ a. (a ∈ X ∧ (c = EqClass(R, a) ∧ ev(f, a) = y))"
DESCENT_GRAPH = (
    "{|} q. (∃ c. ∃ y. (c ∈ Quot(X, R) ∧ (y ∈ Y ∧ "
    f"(({DESCENT_VALUE}) ∧ q = ⟨,⟩(c, y)))))"
)
DESCENT_GUARDS = (
    "IsEquivRel(R, X)", "IsSet(Y)", "IsMap(f, X, Y)",
    "∀ x. ∀ y. (x ∈ X → (y ∈ X → (⟨,⟩(x, y) ∈ R → ev(f, x) = ev(f, y))))",
)
DESCENT_HELPERS = {
    "UPa": ("商集合:各同値類に対応する値",
            (*DESCENT_GUARDS, "c ∈ Quot(X, R)"),
            f"∃! y. (y ∈ Y ∧ ({DESCENT_VALUE}))"),
    "UPb": ("商集合:両立する写像の分解のグラフ",
            DESCENT_GUARDS,
            f"IsMap(({DESCENT_GRAPH}), Quot(X, R), Y)"),
    "UPc": ("商集合:分解のグラフの値",
            (*DESCENT_GUARDS, "x ∈ X"),
            f"ev(({DESCENT_GRAPH}), EqClass(R, x)) = ev(f, x)"),
    "UPd": ("商集合:同値類での値が一致する写像は等しい",
            ("IsEquivRel(R, X)", "IsSet(Y)", "IsMap(f, Quot(X, R), Y)", "IsMap(g, Quot(X, R), Y)",
             "∀ x. (x ∈ X → ev(f, EqClass(R, x)) = ev(g, EqClass(R, x)))"), "f = g"),
}

QO_RELATION = "IsCongruence(R, f, X)"
QO_DOMAIN = "Quot(X, R) × Quot(X, R)"
QO_ARGUMENT = "⟨,⟩(EqClass(R, x), EqClass(R, y))"
QO_VALUE = "EqClass(R, ev(f, ⟨,⟩(x, y)))"
QO_GRAPH = "QuotOp(f, X, R)"
QO_GUARDS = (QO_RELATION, "x ∈ X", "y ∈ X")
OPERATION_HELPERS = {
    "QOa": ("商の演算:グラフは関係", (QO_RELATION,),
            f"IsRelation({QO_GRAPH}, {QO_DOMAIN}, Quot(X, R))"),
    "QOb": ("商の演算:代表元で計算した順序対の所属", QO_GUARDS,
            f"⟨,⟩({QO_ARGUMENT}, {QO_VALUE}) ∈ {QO_GRAPH}"),
    "QOc": ("商の演算:引数の同値類が等しいときの値", (*QO_GUARDS, "a ∈ X", "b ∈ X",
            f"{QO_ARGUMENT} = ⟨,⟩(EqClass(R, a), EqClass(R, b))"),
            f"{QO_VALUE} = EqClass(R, ev(f, ⟨,⟩(a, b)))"),
    "QOd": ("商の演算:グラフの値の一意性",
            (*QO_GUARDS, "c ∈ Quot(X, R)", f"⟨,⟩({QO_ARGUMENT}, c) ∈ {QO_GRAPH}"),
            f"c = {QO_VALUE}"),
    "QOe": ("商の演算:代表元の組ごとの値の一意存在", QO_GUARDS,
            f"∃! c. (c ∈ Quot(X, R) ∧ ⟨,⟩({QO_ARGUMENT}, c) ∈ {QO_GRAPH})"),
}

IMAGE_HELPERS = {
    "IMa": ("写像:値は像に属する", ("IsSet(X)", "IsSet(Y)", "IsMap(f, X, Y)", "x ∈ X"),
            "ev(f, x) ∈ Image(f, X)"),
    "IMb": ("写像:像へのグラフは関係", ("IsSet(X)", "IsSet(Y)", "IsMap(f, X, Y)"),
            "IsRelation(f, X, Image(f, X))"),
}

KERNEL_HELPERS = {
    "KRa": ("写像の定める同値関係:グラフは関係", ("IsSet(X)",),
            "IsRelation(KerRel(f, X), X, X)"),
}
KERNEL = "KerRel(f, X)"
KERNEL_QUOTIENT = f"Quot(X, {KERNEL})"
KERNEL_IMAGE = "Image(f, X)"
KERNEL_VALUES = f"∀ x. (x ∈ X → ev(g, EqClass({KERNEL}, x)) = ev(f, x))"
KERNEL_FACTOR = f"IsMap(g, {KERNEL_QUOTIENT}, {KERNEL_IMAGE})"
FACTOR_ASSUMPTIONS = ("IsSet(X)", "IsSet(Y)", "IsMap(f, X, Y)", KERNEL_FACTOR, KERNEL_VALUES)
HOMOMORPHISM_HELPERS = {
    "HTa": ("写像:商から像への写像は単射", FACTOR_ASSUMPTIONS,
            f"IsInjection(g, {KERNEL_QUOTIENT}, {KERNEL_IMAGE})"),
    "HTb": ("写像:商から像への写像は全射", FACTOR_ASSUMPTIONS,
            f"IsSurjection(g, {KERNEL_QUOTIENT}, {KERNEL_IMAGE})"),
}


QUOTIENT_STATEMENTS = FIRST_HALF | GRAPH_HELPERS | PROJECTION_HELPERS | DESCENT_HELPERS | OPERATION_HELPERS
MAP_PROPERTY_STATEMENTS = SECOND_HALF | IMAGE_HELPERS | KERNEL_HELPERS | HOMOMORPHISM_HELPERS
