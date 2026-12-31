"""Statements and definitions for the public real constructions package."""

from dem.db.seeds.public_reals_data import (
    SUCCESSORS, REAL_GRID, positive_terms, unbounded, reciprocal_of, CAUCHY_X, OFIELD, QC, QCOS, SR, const, limit, null_limit, order_law, qcs, qdiff, rcls,
)
from dem.types import FunctionDefinitionInput, PredicateDefinitionInput

DEFINITIONS = (
    ("IsConvergentSeq", PredicateDefinitionInput, ("x", "R"),
     "∃ a. IsSeqLimit(x, a, R)", r"#1 \mathrel{\mathsf{ConvergesIn}} #2"),
    ("lim", FunctionDefinitionInput, ("R", "x"),
     "{|} z. (∃ a. (IsSet(a) ∧ (IsSeqLimit(x, a, R) ∧ z ∈ a)))",
     r"\lim_{n\to\infty}^{#1}\left(#2\right)_{n}"),
)

CONV = "IsConvergentSeq(x, R)"
VALUE = "lim(R, x)"
BOTH = (OFIELD, CONV, "IsConvergentSeq(y, R)")
KERNEL = "R = KerRel(f, X)"
DESCENT = "(∀ x. (x ∈ X → ev(g, EqClass(R, x)) = ev(f, x)))"
BIJECTION = "IsBijection(g, Quot(X, R), Y)"
REPRESENTATIVES = "∀ x. ∀ y. (x ∈ X → (y ∈ X → {}))"
COMPARE = "(⟨,⟩(a, b) ∈ S ↔ ⟨,⟩(ev(g, a), ev(g, b)) ∈ T)"
STATEMENTS = {
    "LIM1": ("数列の極限値:収束の導入", (limit("x", "a"),), CONV),
    "LIM2": ("数列の極限値:収束列の極限の一意存在", (OFIELD, CONV), "∃! a. IsSeqLimit(x, a, R)"),
    "LIM3": ("数列の極限値:値の同定", (OFIELD, limit("x", "a")), f"{VALUE} = a"),
    "LIM4": ("数列の極限値:収束しなければ空集合", (f"¬({CONV})",), f"{VALUE} = ∅"),
    "LIM6": ("数列の極限値:収束列は極限値に収束する", (OFIELD, CONV), limit("x", VALUE)),
    "LIM5": ("数列の極限値:台集合への所属", (OFIELD, CONV), f"{VALUE} ∈ Car(R)"),
    "LIM7": ("数列の極限値:定数列", (OFIELD, "c ∈ Car(R)"), f"lim(R, {const('c')}) = c"),
    "LIM8": ("数列の極限値:和", BOTH, f"lim(R, add({SR}, x, y)) = add(R, {VALUE}, lim(R, y))"),
    "LIM9": ("数列の極限値:差", BOTH,
             f"lim(R, add({SR}, x, neg({SR}, y))) = add(R, {VALUE}, neg(R, lim(R, y)))"),
    "LIM10": ("数列の極限値:積", BOTH, f"lim(R, op({SR}, x, y)) = op(R, {VALUE}, lim(R, y))"),
    "LIM11": ("数列の極限値:完備順序体上のコーシー列の収束", CAUCHY_X, "IsConvergentSeq(x, F)"),
    "LIM12": ("数列の極限値:有理コーシー列の像の極限値", qcs("x"), f"lim(ℝ, ιℝ ∘ x) = {rcls('x')}"),
    "RC1": ("実数構成:評価の一致による核関係の同定",
            ("IsSet(X)", "IsRelation(R, X, X)",
             REPRESENTATIVES.format("(⟨,⟩(x, y) ∈ R ↔ ev(f, x) = ev(f, y))")), KERNEL),
    "RC2": ("実数構成:評価の核と一致する関係は同値関係",
            ("IsSet(X)", KERNEL), "IsEquivRel(R, X)"),
    "RC3": ("実数構成:全射が商に誘導する全単射の一意存在",
            ("IsSet(X)", "IsSet(Y)", "IsSurjection(f, X, Y)", KERNEL),
            f"∃! g. ({BIJECTION} ∧ {DESCENT})"),
    "RC4": ("実数構成:代表元での比較から商の順序同型へ",
            ("IsEquivRel(R, X)", BIJECTION, DESCENT,
             REPRESENTATIVES.format(
                 "(⟨,⟩(EqClass(R, x), EqClass(R, y)) ∈ S ↔ ⟨,⟩(ev(f, x), ev(f, y)) ∈ T)")),
            f"({BIJECTION} ∧ (∀ a. ∀ b. (a ∈ Quot(X, R) → (b ∈ Quot(X, R) → {COMPARE}))))"),
}

# Dedekind cuts are lower parts. In DEM ⊂ is non-strict, so exhibit an outsider.
def downward_closed(domain):
    return f"(∀ x. ∀ y. (x ∈ Car(ℚ) → (y ∈ {domain} → (lt(ℚ, x, y) → x ∈ {domain}))))"


def no_maximum(domain):
    return f"(∀ x. (x ∈ {domain} → (∃ y. (y ∈ {domain} ∧ lt(ℚ, x, y)))))"


CUT_FLAGS = (
    "IsSet(A)", "A ⊂ Car(ℚ)", "(∃ x. x ∈ A)", "(∃ y. (y ∈ Car(ℚ) ∧ ¬(y ∈ A)))",
    downward_closed("A"), no_maximum("A"),
)
CUT_BODY = " ∧ (".join(CUT_FLAGS) + ")" * (len(CUT_FLAGS) - 1)
CUT_IMAGE = "Image(ιℝ, A)"
CUT_SUP = f"sup(ℝ, {CUT_IMAGE})"
CUT_GRAPH = ("{|} z. (∃ x. ∃ y. (x ∈ DedCuts ∧ (y ∈ Car(ℝ) ∧ "
             "((y = sup(ℝ, Image(ιℝ, x))) ∧ z = ⟨,⟩(x, y)))))")
DEFINITIONS += (
    ("DedCuts", FunctionDefinitionInput, (), f"{{|}} A. ({CUT_BODY})", r"\mathsf{Ded}"),
    ("RealCut", FunctionDefinitionInput, ("r",),
     "{|} x. (x ∈ Car(ℚ) ∧ lt(ℝ, ev(ιℝ, x), r))", r"\mathsf{Cut}\left(#1\right)"),
    ("DedEval", FunctionDefinitionInput, (), CUT_GRAPH, r"\Phi_{\mathsf{Ded}}"),
)

CUT_A = "A ∈ DedCuts"
REAL_R = "r ∈ Car(ℝ)"
RAT_X = "x ∈ Car(ℚ)"
CUT_PAIR = (CUT_A, "X ∈ DedCuts")
EVAL_A = "ev(DedEval, A)"
EVAL_X = "ev(DedEval, X)"
CUT_MAP = "DedEval, DedCuts, Car(ℝ)"
STATEMENTS.update({
    "DC1": ("切断:下組全体の集合性", (), "IsSet(DedCuts)"),
    "DC2": ("切断:下組の条件", (), f"({CUT_A} ↔ ({CUT_BODY}))"),
    "DC3": ("切断:有理数の狭義順序の保存と反映", (RAT_X, "y ∈ Car(ℚ)"),
            "(lt(ℚ, x, y) ↔ lt(ℝ, ev(ιℝ, x), ev(ιℝ, y)))"),
    "DC4": ("切断:外部の有理数は下組の上界", (CUT_A, "y ∈ Car(ℚ)", "¬(y ∈ A)", "x ∈ A"), "le(ℚ, x, y)"),
    "DC5": ("切断:下組の像は空でない", (CUT_A,), f"∃ a. a ∈ {CUT_IMAGE}"),
    "DC6": ("切断:下組の像は上に有界", (CUT_A,), f"IsBoundedAbove({CUT_IMAGE}, ℝ)"),
    "DC7": ("切断:下組の像の上限", (CUT_A,), f"IsSupremum({CUT_SUP}, {CUT_IMAGE}, ℝ)"),
    "DC8": ("切断:上限は実数", (CUT_A,), f"{CUT_SUP} ∈ Car(ℝ)"),
    "DC9": ("切断:評価は写像", (), f"IsMap({CUT_MAP})"),
    "DC10": ("切断:評価は像の上限", (CUT_A,), f"{EVAL_A} = {CUT_SUP}"),
    "DC11": ("切断:実数の下組の集合性", (), "IsSet(RealCut(r))"),
    "DC12": ("切断:実数の下組への所属", (), "(x ∈ RealCut(r) ↔ (x ∈ Car(ℚ) ∧ lt(ℝ, ev(ιℝ, x), r)))"),
    "DC13": ("切断:下組の元は上限より真に小さい", (CUT_A, "x ∈ A"), f"lt(ℝ, ev(ιℝ, x), {CUT_SUP})"),
    "DC14": ("切断:上限未満の有理数は下組に属する", (CUT_A, RAT_X, f"lt(ℝ, ev(ιℝ, x), {CUT_SUP})"), "x ∈ A"),
    "DC15": ("切断:評価からの下組の復元", (CUT_A,), f"RealCut({EVAL_A}) = A"),
    "DC16": ("切断:実数の両側に有理数がある", (REAL_R,),
             "((∃ x. (x ∈ Car(ℚ) ∧ lt(ℝ, ev(ιℝ, x), r))) ∧ (∃ y. (y ∈ Car(ℚ) ∧ lt(ℝ, r, ev(ιℝ, y)))))"),
    "DC17": ("切断:実数の下組は空でない真部分集合", (REAL_R,),
             "((∃ x. x ∈ RealCut(r)) ∧ (∃ y. (y ∈ Car(ℚ) ∧ ¬(y ∈ RealCut(r)))))"),
    "DC18": ("切断:実数の下組は下方閉", (REAL_R,), downward_closed("RealCut(r)")),
    "DC19": ("切断:実数の下組に最大元はない", (REAL_R,), no_maximum("RealCut(r)")),
    "DC20": ("切断:実数の下組は切断", (REAL_R,), "RealCut(r) ∈ DedCuts"),
    "DC21": ("切断:実数の比較と下組の包含", (REAL_R, "s ∈ Car(ℝ)"),
             "(RealCut(r) ⊂ RealCut(s) ↔ le(ℝ, r, s))"),
    "DC22": ("切断:実数の下組の評価", (REAL_R,), "ev(DedEval, RealCut(r)) = r"),
    "DC23": ("切断:同値性と評価の一致", CUT_PAIR, f"(A = X ↔ {EVAL_A} = {EVAL_X})"),
    "DC24": ("切断:評価による順序の保存と反映", CUT_PAIR, f"(A ⊂ X ↔ le(ℝ, {EVAL_A}, {EVAL_X}))"),
    "DC25": ("切断:評価の全射性", (), f"IsSurjection({CUT_MAP})"),
    "DC26": ("切断:評価の全単射性", (), f"IsBijection({CUT_MAP})"),
    "DC27": ("切断:有理数の標準下組", (RAT_X, "y ∈ Car(ℚ)"),
             "(x ∈ RealCut(ev(ιℝ, y)) ↔ lt(ℚ, x, y))"),
    "DC28": ("切断:標準埋め込みと評価の整合性", (RAT_X,),
             "(RealCut(ev(ιℝ, x)) ∈ DedCuts ∧ ev(DedEval, RealCut(ev(ιℝ, x))) = ev(ιℝ, x))"),
    "DC29": ("切断:有理数の境界点は含まれない", (RAT_X,), "¬(x ∈ RealCut(ev(ιℝ, x)))"),
})

# Weierstrass representatives and their comparisons are defined without real evaluation.
WEIER_BODY = "IsSet(A) ∧ ((∃ x. x ∈ A) ∧ IsBoundedAbove(A, ℚ))"
UPPER_EQ = "RatUpper(x) = RatUpper(y)"
UPPER_LE = "RatUpper(y) ⊂ RatUpper(x)"


def weier_graph(condition, target="WeierSets"):
    return ("{|} z. (∃ x. ∃ y. (x ∈ WeierSets ∧ "
            f"(y ∈ {target} ∧ (({condition}) ∧ z = ⟨,⟩(x, y)))))")


DEFINITIONS += (
    ("WeierSets", FunctionDefinitionInput, (), f"{{|}} A. ({WEIER_BODY})", r"\mathsf{Wei}"),
    ("RatUpper", FunctionDefinitionInput, ("A",),
     "{|} y. (y ∈ Car(ℚ) ∧ IsUpperBound(y, A, ℚ))", r"\mathsf{UB}_{\mathbb{Q}}\left(#1\right)"),
    ("WeierEq", FunctionDefinitionInput, (), weier_graph(UPPER_EQ), r"\mathsf{Eq}_{\mathsf{Wei}}"),
    ("WeierLe", FunctionDefinitionInput, (), weier_graph(UPPER_LE), r"\mathsf{Le}_{\mathsf{Wei}}"),
    ("WeierEval", FunctionDefinitionInput, (), weier_graph("y = sup(ℝ, Image(ιℝ, x))", "Car(ℝ)"),
     r"\Phi_{\mathsf{Wei}}"),
)

WEIER_A = "A ∈ WeierSets"
WEIER_PAIR = (WEIER_A, "X ∈ WeierSets")
WEIER_MAP = "WeierEval, WeierSets, Car(ℝ)"
WA, WX = "ev(WeierEval, A)", "ev(WeierEval, X)"
UPPER_Y = "y ∈ RatUpper(A)"
W_EQ = "RatUpper(A) = RatUpper(X)"
W_LE = "RatUpper(X) ⊂ RatUpper(A)"
W_PAIR = "⟨,⟩(A, X)"
STATEMENTS.update({
    "WE1": ("ワイエルシュトラス:代表元全体の集合性", (), "IsSet(WeierSets)"),
    "WE2": ("ワイエルシュトラス:代表元の条件", (), f"({WEIER_A} ↔ ({WEIER_BODY}))"),
    "WE3": ("ワイエルシュトラス:有理上界全体の集合性", (), "IsSet(RatUpper(A))"),
    "WE4": ("ワイエルシュトラス:有理上界集合への所属", (),
            f"({UPPER_Y} ↔ (y ∈ Car(ℚ) ∧ IsUpperBound(y, A, ℚ)))"),
    "WE5": ("ワイエルシュトラス:元の埋め込みは像に属する", (WEIER_A, "x ∈ A"),
            f"ev(ιℝ, x) ∈ {CUT_IMAGE}"),
    "WE6": ("ワイエルシュトラス:像は空でない", (WEIER_A,), f"∃ a. a ∈ {CUT_IMAGE}"),
    "WE7": ("ワイエルシュトラス:有理上界の像は上界", ("IsUpperBound(y, A, ℚ)",),
            f"IsUpperBound(ev(ιℝ, y), {CUT_IMAGE}, ℝ)"),
    "WE8": ("ワイエルシュトラス:像は上に有界", (WEIER_A,), f"IsBoundedAbove({CUT_IMAGE}, ℝ)"),
    "WE9": ("ワイエルシュトラス:像の上限", (WEIER_A,), f"IsSupremum({CUT_SUP}, {CUT_IMAGE}, ℝ)"),
    "WE10": ("ワイエルシュトラス:上限は実数", (WEIER_A,), f"{CUT_SUP} ∈ Car(ℝ)"),
    "WE11": ("ワイエルシュトラス:評価は写像", (), f"IsMap({WEIER_MAP})"),
    "WE12": ("ワイエルシュトラス:評価は像の上限", (WEIER_A,), f"{WA} = {CUT_SUP}"),
    "WE13": ("ワイエルシュトラス:評価値は実数", (WEIER_A,), f"{WA} ∈ Car(ℝ)"),
    "WE14": ("ワイエルシュトラス:各元の像は評価値以下", (WEIER_A, "x ∈ A"),
             f"le(ℝ, ev(ιℝ, x), {WA})"),
    "WE15": ("ワイエルシュトラス:評価値による有理上界の特徴付け", (WEIER_A, "y ∈ Car(ℚ)"),
             f"({UPPER_Y} ↔ le(ℝ, {WA}, ev(ιℝ, y)))"),
    "WE16": ("ワイエルシュトラス:逆包含と評価値の順序", WEIER_PAIR, f"({W_LE} ↔ le(ℝ, {WA}, {WX}))"),
    "WE17": ("ワイエルシュトラス:上界集合の一致と評価値の一致", WEIER_PAIR, f"({W_EQ} ↔ {WA} = {WX})"),
    "WE18": ("ワイエルシュトラス:下切断は代表元", (CUT_A,), WEIER_A),
    "WE19": ("ワイエルシュトラス:下切断での評価の一致", (CUT_A,), f"{WA} = {EVAL_A}"),
    "WE20": ("ワイエルシュトラス:下切断による実数の復元", (REAL_R,),
             "(RealCut(r) ∈ WeierSets ∧ ev(WeierEval, RealCut(r)) = r)"),
    "WE21": ("ワイエルシュトラス:評価の全射性", (), f"IsSurjection({WEIER_MAP})"),
    "WE22": ("ワイエルシュトラス:有理数の単集合は代表元", (RAT_X,), "{}(x) ∈ WeierSets"),
    "WE23": ("ワイエルシュトラス:単集合の評価と有理数の埋め込み", (RAT_X,),
             "ev(WeierEval, {}(x)) = ev(ιℝ, x)"),
    "WE24": ("ワイエルシュトラス:上界集合の一致が定める関係", (), "IsRelation(WeierEq, WeierSets, WeierSets)"),
    "WE25": ("ワイエルシュトラス:同値条件", WEIER_PAIR, f"({W_PAIR} ∈ WeierEq ↔ {W_EQ})"),
    "WE26": ("ワイエルシュトラス:上界集合の逆包含が定める関係", (), "IsRelation(WeierLe, WeierSets, WeierSets)"),
    "WE27": ("ワイエルシュトラス:比較条件", WEIER_PAIR, f"({W_PAIR} ∈ WeierLe ↔ {W_LE})"),
    "WE28": ("ワイエルシュトラス:評価の順序保存と反映", WEIER_PAIR,
             f"({W_PAIR} ∈ WeierLe ↔ le(ℝ, {WA}, {WX}))"),
    "WE29": ("ワイエルシュトラス:評価の核との一致", (), "WeierEq = KerRel(WeierEval, WeierSets)"),
    "WE30": ("ワイエルシュトラス:同値関係性", (), "IsEquivRel(WeierEq, WeierSets)"),
    "WE31": ("ワイエルシュトラス:商から実数への全単射の一意存在", (),
             "∃! g. (IsBijection(g, Quot(WeierSets, WeierEq), Car(ℝ)) ∧ "
             "(∀ x. (x ∈ WeierSets → ev(g, EqClass(WeierEq, x)) = ev(WeierEval, x))))"),
    "WE32": ("ワイエルシュトラス:各代表元と評価値の下切断は同値", (WEIER_A,),
             f"⟨,⟩(A, RealCut({WA})) ∈ WeierEq"),
    "WE33": ("ワイエルシュトラス:単集合と厳密下切断は異なる同値な代表元", (RAT_X,),
             "(¬({}(x) = RealCut(ev(ιℝ, x))) ∧ ⟨,⟩({}(x), RealCut(ev(ιℝ, x))) ∈ WeierEq)"),
})

# The existing projection is the evaluation map. No second completion is needed.
CB_DOMAIN = f"Car({QC})"
CB_QUOTIENT = f"Quot({CB_DOMAIN}, {QCOS})"
CB_PROJECTION = f"QuotMap({CB_DOMAIN}, {QCOS})"
CB_LIMIT_MAP = (f"({{|}} q. (∃ x. ∃ y. (x ∈ {CB_DOMAIN} ∧ (y ∈ Car(ℝ) ∧ "
                "(IsSeqLimit(ιℝ ∘ x, y, ℝ) ∧ q = ⟨,⟩(x, y))))))")
CB_X, CB_Y = (f"ev({CB_PROJECTION}, {t})" for t in ("x", "y"))
CB_LX, CB_LY = (f"lim(ℝ, ιℝ ∘ {t})" for t in ("x", "y"))
CB_NULL = null_limit(qdiff("x", "y"))  # Phase 1 uses y - x.
CB_LIMIT = "IsSeqLimit(ιℝ ∘ x, r, ℝ)"
CB_LIMITS = (*qcs("x", "y"), CB_LIMIT, "IsSeqLimit(ιℝ ∘ y, s, ℝ)")
STATEMENTS.update({
    "CB1": ("コーシー列の対応:有理コーシー列の台", (),
            f"({qcs('x')[0]} ↔ IsCauchySeq(x, ℚ))"),
    "CB2": ("コーシー列の対応:零列による同値関係", (), f"IsEquivRel({QCOS}, {CB_DOMAIN})"),
    "CB3": ("コーシー列の対応:実数の台は既存の商集合", (), f"Car(ℝ) = {CB_QUOTIENT}"),
    "CB4": ("コーシー列の対応:標準射影の全射性", (),
            f"IsSurjection({CB_PROJECTION}, {CB_DOMAIN}, Car(ℝ))"),
    "CB5": ("コーシー列の対応:標準射影の値", qcs("x"), f"{CB_X} = {rcls('x')}"),
    "CB6": ("コーシー列の対応:埋め込んだ列の収束", qcs("x"), "IsConvergentSeq(ιℝ ∘ x, ℝ)"),
    "CB7": ("コーシー列の対応:標準射影と極限値", qcs("x"), f"{CB_X} = {CB_LX}"),
    "CB8": ("コーシー列の対応:極限と代表する実数の同定", qcs("x"), f"({CB_LIMIT} ↔ {rcls('x')} = r)"),
    "CB9": ("コーシー列の対応:有理コーシー列の極限項の判定", ("IsCauchySeq(x, ℚ)",),
            f"({CB_LIMIT} ↔ {CB_LX} = r)"),
    "CB10": ("コーシー列の対応:極限値の一致と差の零収束", qcs("x", "y"),
             f"({CB_LX} = {CB_LY} ↔ {CB_NULL})"),
    "CB11": ("コーシー列の対応:指定した極限の一致と差の零収束", CB_LIMITS, f"(r = s ↔ {CB_NULL})"),
    "CB12": ("コーシー列の対応:極限値の順序と末尾の比較", qcs("x", "y"),
             f"(le(ℝ, {CB_LX}, {CB_LY}) ↔ {order_law('x', 'y')})"),
    "CB13": ("コーシー列の対応:指定した極限の順序と末尾の比較", CB_LIMITS,
             f"(le(ℝ, r, s) ↔ {order_law('x', 'y')})"),
    "CB14": ("コーシー列の対応:標準射影の核", (), f"{QCOS} = KerRel({CB_PROJECTION}, {CB_DOMAIN})"),
    "CB15": ("コーシー列の対応:商から実数への全単射の一意存在", (),
             f"∃! g. (IsBijection(g, {CB_QUOTIENT}, Car(ℝ)) ∧ "
             f"(∀ x. (x ∈ {CB_DOMAIN} → ev(g, {rcls('x')}) = {CB_X})))"),
    "CB16": ("コーシー列の対応:有理定数列の標準射影", (RAT_X,),
             f"ev({CB_PROJECTION}, {const('x')}) = ev(ιℝ, x)"),
    "CB17": ("コーシー列の対応:有理定数列の像の極限", (RAT_X,),
             f"IsSeqLimit(ιℝ ∘ ({const('x')}), ev(ιℝ, x), ℝ)"),
    "CB18": ("コーシー列の対応:各実数を極限とする有理コーシー列の存在", (REAL_R,),
             f"∃ x. (IsCauchySeq(x, ℚ) ∧ {CB_LIMIT})"),
    "CB19": ("コーシー列の対応:極限写像と標準射影の一致", (), f"{CB_LIMIT_MAP} = {CB_PROJECTION}"),
    "CB20": ("コーシー列の対応:零列と零への収束", qcs("x"),
             f"(IsSeqLimit(ιℝ ∘ x, zero(ℝ), ℝ) ↔ {null_limit('x')})"),
    "CB21": ("コーシー列の対応:同値関係と差の零収束", qcs("x", "y"),
             f"(⟨,⟩(x, y) ∈ {QCOS} ↔ {CB_NULL})"),
})

# The bound and the comparison use the rational range, before evaluation.
MONO_MAP = "IsMap(x, ω, Car(ℚ))"
MONO_LAW = ("(∀ n. ∀ m. (n ∈ ω → (m ∈ ω → (le(ordN, n, m) → "
            "le(ℚ, ev(x, n), ev(x, m))))))")
MX, MY = "Image(x, ω)", "Image(y, ω)"
MONO_BODY = f"({MONO_MAP} ∧ ({MONO_LAW} ∧ IsBoundedAbove({MX}, ℚ)))"
MONO_ORDER = f"RatUpper({MY}) ⊂ RatUpper({MX})"
MONO_VALUE = f"ev(WeierEval, {MX})"


def mono_graph(condition, target="MonoSeqs"):
    return ("{|} z. (∃ x. ∃ y. (x ∈ MonoSeqs ∧ "
            f"(y ∈ {target} ∧ (({condition}) ∧ z = ⟨,⟩(x, y)))))")


DEFINITIONS += (
    ("MonoSeqs", FunctionDefinitionInput, (), f"{{|}} x. {MONO_BODY}", r"\mathsf{Mon}"),
    ("MonoEq", FunctionDefinitionInput, (), mono_graph(CB_NULL), r"\mathsf{Eq}_{\mathsf{Mon}}"),
    ("MonoLe", FunctionDefinitionInput, (), mono_graph(MONO_ORDER), r"\mathsf{Le}_{\mathsf{Mon}}"),
    ("MonoEval", FunctionDefinitionInput, (), mono_graph(f"y = {MONO_VALUE}", "Car(ℝ)"),
     r"\Phi_{\mathsf{Mon}}"),
)

MONO_X, MONO_Y = "x ∈ MonoSeqs", "y ∈ MonoSeqs"
MONO_PAIR = (MONO_X, MONO_Y)
MV, MW = "ev(MonoEval, x)", "ev(MonoEval, y)"
MONO_SUP = f"sup(ℝ, Image(ιℝ, {MX}))"
MONO_NEAR = f"le(ℝ, {MV}, add(ℝ, ev(ιℝ, ev(x, N)), e))"
MONO_EPS = (MONO_X, "e ∈ Car(ℝ)", "lt(ℝ, zero(ℝ), e)")
MONO_COMPARE = f"le(ℝ, {MV}, {MW})"
STATEMENTS.update({
    "BM1": ("有界単調列:代表元全体の集合性", (), "IsSet(MonoSeqs)"),
    "BM2": ("有界単調列:代表元の条件", (), f"({MONO_X} ↔ {MONO_BODY})"),
    "BM3": ("有界単調列:値域はワイエルシュトラスの代表元", (MONO_X,), f"{MX} ∈ WeierSets"),
    "BM4": ("有界単調列:評価は写像", (), "IsMap(MonoEval, MonoSeqs, Car(ℝ))"),
    "BM5": ("有界単調列:値域の評価との一致", (MONO_X,), f"{MV} = {MONO_VALUE}"),
    "BM6": ("有界単調列:評価は像の上限", (MONO_X,), f"{MV} = {MONO_SUP}"),
    "BM7": ("有界単調列:評価値の上限性", (MONO_X,), f"IsSupremum({MV}, Image(ιℝ, {MX}), ℝ)"),
    "BM8": ("有界単調列:評価値は実数", (MONO_X,), f"{MV} ∈ Car(ℝ)"),
    "BM9": ("有界単調列:各項の像は評価値以下", (MONO_X, "n ∈ ω"), f"le(ℝ, ev(ιℝ, ev(x, n)), {MV})"),
    "BM10": ("有界単調列:上限に近い項の存在", MONO_EPS, f"∃ N. (N ∈ ω ∧ {MONO_NEAR})"),
    "BM11": ("有界単調列:上限に近い項以降の評価", (*MONO_EPS, "N ∈ ω", MONO_NEAR, "n ∈ ω", "le(ordN, N, n)"),
             f"le(ℝ, abs(ℝ, add(ℝ, ev(ιℝ ∘ x, n), neg(ℝ, {MV}))), e)"),
    "BM12": ("有界単調列:像は評価値に収束する", (MONO_X,), f"IsSeqLimit(ιℝ ∘ x, {MV}, ℝ)"),
    "BM13": ("有界単調列:有理数列の像からのコーシー性の反映",
             (MONO_MAP, "IsCauchySeq(ιℝ ∘ x, ℝ)"), "IsCauchySeq(x, ℚ)"),
    "BM14": ("有界単調列:有理コーシー列である", (MONO_X,), "IsCauchySeq(x, ℚ)"),
    "BM15": ("有界単調列:評価値と極限値の一致", (MONO_X,), f"{MV} = {CB_LX}"),
    "BM16": ("有界単調列:評価値とコーシー列の類の一致", (MONO_X,), f"{MV} = {rcls('x')}"),
    "BM17": ("有界単調列:差の零収束と評価値の一致", MONO_PAIR, f"({CB_NULL} ↔ {MV} = {MW})"),
    "BM18": ("有界単調列:値域の上界集合の逆包含と評価値の順序", MONO_PAIR, f"({MONO_ORDER} ↔ {MONO_COMPARE})"),
    "BM19": ("有界単調列:評価値の順序と末尾の比較", MONO_PAIR, f"({MONO_COMPARE} ↔ {order_law('x', 'y')})"),
    "BM20": ("有界単調列:差の零収束が定める関係", (), "IsRelation(MonoEq, MonoSeqs, MonoSeqs)"),
    "BM21": ("有界単調列:同値条件", MONO_PAIR, f"(⟨,⟩(x, y) ∈ MonoEq ↔ {CB_NULL})"),
    "BM22": ("有界単調列:上界集合の逆包含が定める関係", (), "IsRelation(MonoLe, MonoSeqs, MonoSeqs)"),
    "BM23": ("有界単調列:比較条件", MONO_PAIR, f"(⟨,⟩(x, y) ∈ MonoLe ↔ {MONO_ORDER})"),
    "BM24": ("有界単調列:評価の順序保存と反映", MONO_PAIR, f"(⟨,⟩(x, y) ∈ MonoLe ↔ {MONO_COMPARE})"),
    "BM25": ("有界単調列:評価の核との一致", (), "MonoEq = KerRel(MonoEval, MonoSeqs)"),
    "BM26": ("有界単調列:同値関係性", (), "IsEquivRel(MonoEq, MonoSeqs)"),
    "BM27": ("有界単調列:有理定数列は代表元", (RAT_X,), f"{const('x')} ∈ MonoSeqs"),
    "BM28": ("有界単調列:定数列の評価と有理数の埋め込み", (RAT_X,),
             f"ev(MonoEval, {const('x')}) = ev(ιℝ, x)"),
})

# Each finite prefix includes the current term. Ties need no choice of index.
QSEQ = "IsMap(f, ω, Car(ℚ))"
NAT_N = "n ∈ ω"
NAT_PAIR = (NAT_N, "m ∈ ω", "le(ordN, n, m)")


def rational_graph(condition):
    return ("{|} q. (∃ x. ∃ y. (x ∈ ω ∧ (y ∈ Car(ℚ) ∧ "
            f"(({condition}) ∧ q = ⟨,⟩(x, y)))))")


def prefix_condition(index, value, maximum):
    term = "ev(f, i)"
    order = f"le(ℚ, {term}, {value})" if maximum else f"le(ℚ, {value}, {term})"
    return (f"((∃ k. (k ∈ ω ∧ (le(ordN, k, {index}) ∧ ev(f, k) = {value}))) ∧ "
            f"(∀ i. (i ∈ ω → (le(ordN, i, {index}) → {order}))))")


STATEMENTS.update({
    "IX1": ("有限区間の極値:自然数の比較の反射律", (NAT_N,), "le(ordN, n, n)"),
    "IX2": ("有限区間の極値:自然数の比較の推移律",
            ("k ∈ ω", *NAT_PAIR, "le(ordN, k, n)"), "le(ordN, k, m)"),
    "IX3": ("実数の格子近似:順序体の順序と環の構造", (OFIELD,),
            "IsOrderedRing(R) ∧ (IsPoset(R) ∧ IsRing(R))"),
    "IX4": ("実数の格子近似:実数への埋め込みと後続分母の条件", (),
            "(IsOrderedField(ℝ) ∧ (IsArchimedean(ℝ) ∧ (IsRingHom(ιℝ, ℚ, ℝ) ∧ "
            f"(IsMap({SUCCESSORS}, ω, Car(ℤ)) ∧ ({positive_terms(SUCCESSORS)} ∧ {unbounded(SUCCESSORS)})))))"),
    "PX1": ("有限区間の極値:零以下の自然数", (NAT_N, "le(ordN, n, 0)"), "n = 0"),
    "PX2": ("有限区間の極値:後続までの添字の分解", (NAT_N, "m ∈ ω", "le(ordN, m, succ(n))"),
            "le(ordN, m, n) ∨ m = succ(n)"),
    "PX3": ("有限区間の極値:添字の範囲の拡大", NAT_PAIR, "le(ordN, n, succ(m))"),
})
for _maximum, _prefix, _key, _label, _tex in (
    (True, "PrefixMax", "PX", "累積最大値", "max"),
    (False, "PrefixMin", "PN", "累積最小値", "min"),
):
    _condition = prefix_condition("x", "y", _maximum)
    _term = f"{_prefix}(f)"
    _at = f"ev({_term}, n)"
    _other = f"ev({_term}, m)"
    _order = f"le(ℚ, {_at}, {_other})" if _maximum else f"le(ℚ, {_other}, {_at})"
    _attain = f"(y ∈ Car(ℚ) ∧ {prefix_condition('n', 'y', _maximum)})"
    DEFINITIONS += ((_prefix, FunctionDefinitionInput, ("f",), rational_graph(_condition),
                     rf"\mathsf{{P{_tex}}}\left(#1\right)"),)
    STATEMENTS.update({
        _key + "4": (_label + ":有限区間での達成", (QSEQ, NAT_N), f"∃ y. {_attain}"),
        _key + "5": (_label + ":値の一意存在", (QSEQ,),
                     f"∀ x. (x ∈ ω → (∃! y. (y ∈ Car(ℚ) ∧ {_condition})))"),
        _key + "6": (_label + ":有理数列の構成", (QSEQ,), f"IsMap({_term}, ω, Car(ℚ))"),
        _key + "7": (_label + ":値の特徴付け", (QSEQ, NAT_N), prefix_condition("n", _at, _maximum)),
        _key + "8": (_label + ":現在の項との比較", (QSEQ, NAT_N),
                     f"le(ℚ, ev(f, n), {_at})" if _maximum else f"le(ℚ, {_at}, ev(f, n))"),
        _key + "9": (_label + ":単調性", (QSEQ, *NAT_PAIR), _order),
    })

GRID_G, GRID_H = "GridUp(r)", "GridLow(r)"
GRID_A, GRID_B = f"PrefixMax({GRID_H})", f"PrefixMin({GRID_G})"
STEP = reciprocal_of(f"ev({SUCCESSORS}, n)")


def lower_point(index):
    step = reciprocal_of(f"ev({SUCCESSORS}, {index})")
    return f"add(ℚ, ev({GRID_G}, {index}), neg(ℚ, {step}))"


DEFINITIONS += (
    ("GridUp", FunctionDefinitionInput, ("r",), REAL_GRID.replace(", A, ℝ)", ", {}(r), ℝ)"), r"\mathsf{G}^{+}\left(#1\right)"),
    ("GridLow", FunctionDefinitionInput, ("r",), rational_graph(f"y = {lower_point('x')}"),
     r"\mathsf{G}^{-}\left(#1\right)"),
)

def embedded_term(seq, index="n"):
    return f"ev(ιℝ, ev({seq}, {index}))"


def qmap(seq):
    return f"IsMap({seq}, ω, Car(ℚ))"


GRID_RN = (REAL_R, NAT_N)
AN, BN = f"ev({GRID_A}, n)", f"ev({GRID_B}, n)"
AM, BM = f"ev({GRID_A}, m)", f"ev({GRID_B}, m)"
JA, JB = embedded_term(GRID_A), embedded_term(GRID_B)
GRID_WIDTH = qdiff(GRID_A, GRID_B)
GRID_NEST = f"(le(ℚ, {AN}, {AM}) ∧ (le(ℚ, {AM}, {BM}) ∧ le(ℚ, {BM}, {BN})))"
GRID_BRACKET = f"(le(ℝ, {JA}, r) ∧ le(ℝ, r, {JB}))"
STATEMENTS.update({
    "GA1": ("実数の格子近似:刻み幅は正の有理数", (NAT_N,), f"({STEP} ∈ Car(ℚ) ∧ lt(ℚ, zero(ℚ), {STEP}))"),
    "GA2": ("実数の格子近似:上側格子列は有理数列", (REAL_R,), qmap(GRID_G)),
    "GA3": ("実数の格子近似:上側格子点による上界", GRID_RN, f"le(ℝ, r, {embedded_term(GRID_G)})"),
    "GA4": ("実数の格子近似:下側格子点は実数未満", GRID_RN, f"lt(ℝ, ev(ιℝ, {lower_point('n')}), r)"),
    "GA5": ("実数の格子近似:下側格子点の所属", GRID_RN, f"{lower_point('n')} ∈ Car(ℚ)"),
    "GA6": ("実数の格子近似:下側格子列は有理数列", (REAL_R,), qmap(GRID_H)),
    "GA7": ("実数の格子近似:下側格子列の値", GRID_RN, f"ev({GRID_H}, n) = {lower_point('n')}"),
    "GA8": ("実数の格子近似:左端点列は有理数列", (REAL_R,), qmap(GRID_A)),
    "GA9": ("実数の格子近似:右端点列は有理数列", (REAL_R,), qmap(GRID_B)),
    "GA10": ("実数の格子近似:左端点による下界", GRID_RN, f"le(ℝ, {JA}, r)"),
    "GA11": ("実数の格子近似:右端点による上界", GRID_RN, f"le(ℝ, r, {JB})"),
    "GA12": ("実数の格子近似:実数を挟む有理端点", GRID_RN, GRID_BRACKET),
    "GA13": ("実数の格子近似:左端点は右端点以下", GRID_RN, f"le(ℚ, {AN}, {BN})"),
    "GA14": ("実数の格子近似:左端点列の単調性", (REAL_R, *NAT_PAIR), f"le(ℚ, {AN}, {AM})"),
    "GA15": ("実数の格子近似:右端点列の単調性", (REAL_R, *NAT_PAIR), f"le(ℚ, {BM}, {BN})"),
    "GA16": ("実数の格子近似:閉区間の入れ子性", (REAL_R, *NAT_PAIR), GRID_NEST),
    "GA17": ("実数の格子近似:幅は刻み幅以下", GRID_RN, f"le(ℚ, {BN}, add(ℚ, {AN}, {STEP}))"),
    "GA18": ("実数の格子近似:幅の列は有理数列", (REAL_R,), qmap(GRID_WIDTH)),
    "GA19": ("実数の格子近似:幅の列の値", GRID_RN, f"ev({GRID_WIDTH}, n) = add(ℚ, {BN}, neg(ℚ, {AN}))"),
    "GA20": ("実数の格子近似:幅の評価", GRID_RN, f"le(ℚ, abs(ℚ, ev({GRID_WIDTH}, n)), {STEP})"),
    "GA21": ("実数の格子近似:幅の零収束", (REAL_R,), null_limit(GRID_WIDTH)),
    "GA22": ("実数の格子近似:左端点列の値域は上に有界", (REAL_R,),
             f"IsBoundedAbove(Image({GRID_A}, ω), ℚ)"),
    "GA23": ("実数の格子近似:左端点列は有界単調列", (REAL_R,), f"{GRID_A} ∈ MonoSeqs"),
})



def near_real(term):
    return f"le(ℝ, abs(ℝ, add(ℝ, {term}, neg(ℝ, r))), e)"


REAL_EPS = ("e ∈ Car(ℝ)", "lt(ℝ, zero(ℝ), e)")
STATEMENTS.update({
    "GA24": ("実数の格子近似:短い閉区間の両端と内部の点の距離",
             (REAL_R, "u ∈ Car(ℝ)", "v ∈ Car(ℝ)", *REAL_EPS, "le(ℝ, u, r)", "le(ℝ, r, v)",
              "le(ℝ, v, add(ℝ, u, e))"), f"({near_real('u')} ∧ {near_real('v')})"),
    "GA25": ("実数の格子近似:刻み幅による両端の誤差評価",
             (*GRID_RN, *REAL_EPS, f"le(ℝ, ev(ιℝ, {STEP}), e)"),
             f"({near_real(JA)} ∧ {near_real(JB)})"),
    "GA26": ("実数の格子近似:左端点列の像の収束", (REAL_R,), f"IsSeqLimit(ιℝ ∘ {GRID_A}, r, ℝ)"),
    "GA27": ("実数の格子近似:右端点列の像の収束", (REAL_R,), f"IsSeqLimit(ιℝ ∘ {GRID_B}, r, ℝ)"),
    "GA28": ("実数の格子近似:左端点列による実数の復元", (REAL_R,), f"ev(MonoEval, {GRID_A}) = r"),
    "GA29": ("実数の格子近似:指定した実数を含む縮小区間列", (REAL_R,),
             f"({qmap(GRID_A)} ∧ ({qmap(GRID_B)} ∧ "
             f"((∀ n. ∀ m. (n ∈ ω → (m ∈ ω → (le(ordN, n, m) → {GRID_NEST})))) ∧ "
             f"({null_limit(GRID_WIDTH)} ∧ (∀ n. (n ∈ ω → {GRID_BRACKET}))))))"),
})


# A representative is the ordered pair of its endpoint sequences.
IL, IR = "IntLeft(x)", "IntRight(x)"
ILN, IRN = f"ev({IL}, n)", f"ev({IR}, n)"
ILM, IRM = f"ev({IL}, m)", f"ev({IR}, m)"
IW = qdiff(IL, IR)
IN_NEST = f"(le(ℚ, {ILN}, {ILM}) ∧ (le(ℚ, {ILM}, {IRM}) ∧ le(ℚ, {IRM}, {IRN})))"
IN_LAW = f"(∀ n. ∀ m. (n ∈ ω → (m ∈ ω → (le(ordN, n, m) → {IN_NEST}))))"
IN_BODY = (f"(x = ⟨,⟩({IL}, {IR}) ∧ ({qmap(IL)} ∧ ({qmap(IR)} ∧ "
           f"({IN_LAW} ∧ {null_limit(IW)}))))")
IN_X = "x ∈ IntSeqs"
IN_PAIR = (IN_X, "y ∈ IntSeqs")
IN_VALUE = f"ev(MonoEval, {IL})"
IV, JV = "ev(IntEval, x)", "ev(IntEval, y)"


def bracket(value):
    return f"(le(ℝ, {embedded_term(IL)}, {value}) ∧ le(ℝ, {value}, {embedded_term(IR)}))"


def covers(value):
    return f"(∀ n. (n ∈ ω → {bracket(value)}))"


def between_q(lo, hi):
    return f"(le(ℚ, {lo}, q) ∧ le(ℚ, q, {hi}))"


def int_graph(condition, target="IntSeqs"):
    return ("{|} z. (∃ x. ∃ y. (x ∈ IntSeqs ∧ "
            f"(y ∈ {target} ∧ (({condition}) ∧ z = ⟨,⟩(x, y)))))")


JLN, JRN = "ev(IntLeft(y), n)", "ev(IntRight(y), n)"
MEET = f"(∃ q. (q ∈ Car(ℚ) ∧ ({between_q(ILN, IRN)} ∧ {between_q(JLN, JRN)})))"
IN_EQ = f"(∀ n. (n ∈ ω → {MEET}))"
IN_LE = f"(∀ n. (n ∈ ω → le(ℚ, {ILN}, {JRN})))"
IN_BACK = f"(∀ n. (n ∈ ω → le(ℚ, {JLN}, {IRN})))"
IN_COMPARE = f"le(ℝ, {IV}, {JV})"
IN_PAIR_TERM = "⟨,⟩(a, b)"
IN_SEQ = (qmap("a"), qmap("b"))
IN_GRID = f"⟨,⟩({GRID_A}, {GRID_B})"
IN_CONST = f"⟨,⟩({const('x')}, {const('x')})"

for _name, _var, _tex in (("IntLeft", "a", "L"), ("IntRight", "b", "U")):
    DEFINITIONS += ((_name, FunctionDefinitionInput, ("x",),
                     "{|} z. (∃ a. ∃ b. (IsSet(a) ∧ (IsSet(b) ∧ "
                     f"(x = ⟨,⟩(a, b) ∧ z ∈ {_var}))))", rf"\mathsf{{{_tex}}}\left(#1\right)"),)

DEFINITIONS += (
    ("IntSeqs", FunctionDefinitionInput, (), f"{{|}} x. {IN_BODY}", r"\mathsf{Nest}"),
    ("IntEq", FunctionDefinitionInput, (), int_graph(IN_EQ), r"\mathsf{Eq}_{\mathsf{Nest}}"),
    ("IntLe", FunctionDefinitionInput, (), int_graph(IN_LE), r"\mathsf{Le}_{\mathsf{Nest}}"),
    ("IntEval", FunctionDefinitionInput, (), int_graph(covers("y"), "Car(ℝ)"), r"\Phi_{\mathsf{Nest}}"),
)

IN_AT = (IN_X, NAT_N)
IN_LIM = f"IsSeqLimit(ιℝ ∘ {IL}, {IN_VALUE}, ℝ)"
IN_RIM = f"IsSeqLimit(ιℝ ∘ {IR}, {IN_VALUE}, ℝ)"
IN_UNIQUE = f"(∃! y. (y ∈ Car(ℝ) ∧ {covers('y')}))"
IN_NEAR = f"le(ℚ, abs(ℚ, add(ℚ, ev({IW}, n), neg(ℚ, zero(ℚ)))), q)"
IN_HIT = "⟨,⟩(x, y) ∈ IntEq"
IN_CMP = "⟨,⟩(x, y) ∈ IntLe"

STATEMENTS.update({
    "NI1": ("縮小区間列:左端列の取り出し", IN_SEQ, f"IntLeft({IN_PAIR_TERM}) = a"),
    "NI2": ("縮小区間列:右端列の取り出し", IN_SEQ, f"IntRight({IN_PAIR_TERM}) = b"),
    "NI3": ("縮小区間列:代表元全体の集合性", (), "IsSet(IntSeqs)"),
    "NI4": ("縮小区間列:代表元の条件", (), f"({IN_X} ↔ {IN_BODY})"),
    "NI5": ("縮小区間列:端点列からの構成",
            (*IN_SEQ, IN_LAW.replace(IL, "a").replace(IR, "b"), null_limit(qdiff("a", "b"))),
            f"{IN_PAIR_TERM} ∈ IntSeqs"),
    "NI6": ("縮小区間列:両端は有理数列", (IN_X,), f"({qmap(IL)} ∧ {qmap(IR)})"),
    "NI7": ("縮小区間列:入れ子性", (IN_X, *NAT_PAIR), IN_NEST),
    "NI8": ("縮小区間列:両端の項は有理数", IN_AT, f"({ILN} ∈ Car(ℚ) ∧ {IRN} ∈ Car(ℚ))"),
    "NI9": ("縮小区間列:左端は右端以下", IN_AT, f"le(ℚ, {ILN}, {IRN})"),
    "NI10": ("縮小区間列:異なる添字の端点の比較", (*IN_AT, "m ∈ ω"), f"le(ℚ, {ILN}, {IRM})"),
    "NI11": ("縮小区間列:左端列は有界単調列", (IN_X,), f"{IL} ∈ MonoSeqs"),
    "NI12": ("縮小区間列:左端の上限は実数", (IN_X,), f"{IN_VALUE} ∈ Car(ℝ)"),
    "NI13": ("縮小区間列:左端の像の収束", (IN_X,), IN_LIM),
    "NI14": ("縮小区間列:各右端の像は左端の上限以上", IN_AT,
             f"le(ℝ, {IN_VALUE}, {embedded_term(IR)})"),
    "NI15": ("縮小区間列:左端の上限は共通点", (IN_X,), covers(IN_VALUE)),
    "NI16": ("縮小区間列:幅の列の値", IN_AT, f"ev({IW}, n) = add(ℚ, {IRN}, neg(ℚ, {ILN}))"),
    "NI17": ("縮小区間列:幅の零収束", (IN_X,), null_limit(IW)),
    "NI18": ("縮小区間列:有理誤差による右端の評価", (*IN_AT, "q ∈ Car(ℚ)", IN_NEAR),
             f"le(ℚ, {IRN}, add(ℚ, {ILN}, q))"),
    "NI19": ("縮小区間列:実誤差による右端の評価",
             (*IN_AT, *REAL_EPS, "q ∈ Car(ℚ)", "le(ℝ, ev(ιℝ, q), e)", IN_NEAR),
             f"le(ℝ, abs(ℝ, add(ℝ, ev(ιℝ ∘ {IR}, n), neg(ℝ, {IN_VALUE}))), e)"),
    "NI20": ("縮小区間列:右端の像も左端の上限に収束", (IN_X,), IN_RIM),
    "NI21": ("縮小区間列:共通点の同定", (IN_X, REAL_R, covers("r")), f"r = {IN_VALUE}"),
    "NI22": ("縮小区間列:共通点の一意存在", (IN_X,), IN_UNIQUE),
    "NI23": ("縮小区間列:評価は写像", (), "IsMap(IntEval, IntSeqs, Car(ℝ))"),
    "NI24": ("縮小区間列:評価は左端列の評価に等しい", (IN_X,), f"{IV} = {IN_VALUE}"),
    "NI25": ("縮小区間列:評価値は共通点", (IN_X,), f"({IV} ∈ Car(ℝ) ∧ {covers(IV)})"),
    "NI26": ("縮小区間列:交差が定める関係", (), "IsRelation(IntEq, IntSeqs, IntSeqs)"),
    "NI27": ("縮小区間列:交差による同値条件", IN_PAIR, f"({IN_HIT} ↔ {IN_EQ})"),
    "NI28": ("縮小区間列:端点比較が定める関係", (), "IsRelation(IntLe, IntSeqs, IntSeqs)"),
    "NI29": ("縮小区間列:端点による比較条件", IN_PAIR, f"({IN_CMP} ↔ {IN_LE})"),
    "NI30": ("縮小区間列:端点比較と評価値の順序", IN_PAIR, f"({IN_LE} ↔ {IN_COMPARE})"),
    "NI31": ("縮小区間列:評価の順序保存と反映", IN_PAIR, f"({IN_CMP} ↔ {IN_COMPARE})"),
    "NI32": ("縮小区間列:有理閉区間の交差判定", (*IN_PAIR, NAT_N),
             f"({MEET} ↔ (le(ℚ, {ILN}, {JRN}) ∧ le(ℚ, {JLN}, {IRN})))"),
    "NI33": ("縮小区間列:交差と両方向の比較", IN_PAIR, f"({IN_EQ} ↔ ({IN_LE} ∧ {IN_BACK}))"),
    "NI34": ("縮小区間列:同値と評価値の一致", IN_PAIR, f"({IN_HIT} ↔ {IV} = {JV})"),
    "NI35": ("縮小区間列:評価の核との一致", (), "IntEq = KerRel(IntEval, IntSeqs)"),
    "NI36": ("縮小区間列:同値関係性", (), "IsEquivRel(IntEq, IntSeqs)"),
    "NI37": ("縮小区間列:格子近似は代表元", (REAL_R,), f"{IN_GRID} ∈ IntSeqs"),
    "NI38": ("縮小区間列:格子近似の評価", (REAL_R,), f"ev(IntEval, {IN_GRID}) = r"),
    "NI39": ("縮小区間列:有理定数区間列は代表元", (RAT_X,), f"{IN_CONST} ∈ IntSeqs"),
    "NI40": ("縮小区間列:定数区間列の評価と有理数の埋め込み", (RAT_X,),
             f"ev(IntEval, {IN_CONST}) = ev(ιℝ, x)"),
})



# M7. The quotient order only refers to representatives and their comparison.
def bounded_graph(domain, target, condition):
    return (f"{{|}} z. (∃ x. ∃ y. (x ∈ {domain} ∧ (y ∈ {target} ∧ "
            f"(({condition}) ∧ z = ⟨,⟩(x, y)))))")


def class_comparison(a, b):
    return (f"(∃ u. ∃ v. (u ∈ X ∧ (v ∈ X ∧ ({a} = EqClass(R, u) ∧ "
            f"({b} = EqClass(R, v) ∧ ⟨,⟩(u, v) ∈ S)))))")


def descent(domain, relation, evaluation, induced):
    return (f"(IsBijection({induced}, Quot({domain}, {relation}), Car(ℝ)) ∧ "
            f"(∀ x. (x ∈ {domain} → ev({induced}, EqClass({relation}, x)) = ev({evaluation}, x))))")


def comparison(domain, order, function):
    return (f"(∀ a. ∀ b. (a ∈ {domain} → (b ∈ {domain} → (⟨,⟩(a, b) ∈ {order} ↔ "
            f"⟨,⟩(ev({function}, a), ev({function}, b)) ∈ OrdRel(ℝ)))))")


def real_iso(domain, order, function):
    return f"(IsBijection({function}, {domain}, Car(ℝ)) ∧ {comparison(domain, order, function)})"


REAL_QUOT = "Quot(X, R)"
QUOT_LE = "QuotLe(X, R, S)"
LIFT = "RealLift(X, R, f)"
LIFT_BODY = descent("X", "R", "f", "g")
LIFT_ONLY = f"∃! g. {LIFT_BODY}"
ON_REPS = REPRESENTATIVES.format("(⟨,⟩(x, y) ∈ S ↔ le(ℝ, ev(f, x), ev(f, y)))")
ON_CLASSES = f"⟨,⟩(EqClass(R, x), EqClass(R, y)) ∈ {QUOT_LE}"
EQUIV = "IsEquivRel(R, X)"
LIFT_DATA = (EQUIV, KERNEL, ON_REPS)
ISO_DATA = ("IsSet(X)", "IsRelation(S, X, X)", real_iso("X", "S", "g"))
RAT_LAW = "(∀ x. (x ∈ Car(ℚ) → ev(g, ev(h, x)) = ev(ιℝ, x)))"
RAT_DATA = ("IsSet(X)", "IsBijection(g, X, Car(ℝ))", "IsMap(h, Car(ℚ), X)", RAT_LAW)
RAT_ORDER = "(le(ℚ, x, y) ↔ ⟨,⟩(ev(h, x), ev(h, y)) ∈ S)"

DEFINITIONS += (
    ("QuotLe", FunctionDefinitionInput, ("X", "R", "S"),
     bounded_graph(REAL_QUOT, REAL_QUOT, class_comparison("x", "y")),
     r"\mathsf{QLe}\left(#1,#2,#3\right)"),
    ("RealLift", FunctionDefinitionInput, ("X", "R", "f"),
     f"{{|}} z. (∃ g. (IsSet(g) ∧ ({LIFT_BODY} ∧ z ∈ g)))",
     r"\mathsf{Lift}\left(#1,#2,#3\right)"),
    ("DedLe", FunctionDefinitionInput, (), bounded_graph("DedCuts", "DedCuts", "x ⊂ y"),
     r"\mathsf{Le}_{\mathsf{Ded}}"),
)

STATEMENTS.update({
    "QD1": ("商の比較:代表元の比較から得る関係", (EQUIV,),
            f"IsRelation({QUOT_LE}, {REAL_QUOT}, {REAL_QUOT})"),
    "QD2": ("商の比較:比較できる代表元の存在", (EQUIV, f"a ∈ {REAL_QUOT}", f"b ∈ {REAL_QUOT}"),
            f"(⟨,⟩(a, b) ∈ {QUOT_LE} ↔ {class_comparison('a', 'b')})"),
    "QD3": ("商の比較:同値類が等しければ評価が等しい",
            (EQUIV, KERNEL, "x ∈ X", "y ∈ X", "EqClass(R, x) = EqClass(R, y)"), "ev(f, x) = ev(f, y)"),
    "QD4": ("商の比較:代表元からの独立性", (*LIFT_DATA, "x ∈ X", "y ∈ X"),
            f"({ON_CLASSES} ↔ ⟨,⟩(x, y) ∈ S)"),
    "QD5": ("商の比較:一意な誘導写像の取り出し", (LIFT_ONLY, LIFT_BODY), f"{LIFT} = g"),
    "QD6": ("商の比較:誘導全単射の特徴付け", (LIFT_ONLY,), descent("X", "R", "f", LIFT)),
    "QD7": ("商の比較:実数への順序同型", (*LIFT_DATA, LIFT_ONLY), real_iso(REAL_QUOT, QUOT_LE, LIFT)),
    "QD8": ("実数への順序同型:比較の移送", (real_iso("X", "S", "g"), "x ∈ X", "y ∈ X"),
            "(⟨,⟩(x, y) ∈ S ↔ le(ℝ, ev(g, x), ev(g, y)))"),
    "QD9": ("実数への順序同型:全順序の反映", ISO_DATA, "IsTotalOrder(S, X)"),
    "QD10": ("実数への順序同型:有理数の埋め込みと合成", RAT_DATA, "g ∘ h = ιℝ"),
    "QD11": ("実数への順序同型:有理数からの単射", RAT_DATA[2:], "IsInjection(h, Car(ℚ), X)"),
    "QD12": ("実数への順序同型:有理数の大小の保存と反映",
             (real_iso("X", "S", "g"), "IsSet(X)", "IsMap(h, Car(ℚ), X)", RAT_LAW, RAT_X, "y ∈ Car(ℚ)"),
             RAT_ORDER),
})

# Each row gives the representative set, equality, comparison, evaluation and
# the rational representative before passage to the quotient.
QUOTIENT_MODELS = {
    "WQ": ("ワイエルシュトラス商", "WeierSets", "WeierEq", "WeierLe", "WeierEval", "{}(x)"),
    "MQ": ("単調列商", "MonoSeqs", "MonoEq", "MonoLe", "MonoEval", const("x")),
    "IQ": ("縮小区間列商", "IntSeqs", "IntEq", "IntLe", "IntEval", IN_CONST),
}
REAL_MODELS = {
    "DQ": ("切断", "DedCuts", "DedLe", "DedEval", "DedRat", "RealCut(ev(ιℝ, x))"),
}
STATEMENTS.update({
    "DQ1": ("切断:包含で定めた関係", (), "IsRelation(DedLe, DedCuts, DedCuts)"),
    "DQ2": ("切断:比較関係と包含", ("x ∈ DedCuts", "y ∈ DedCuts"), "(⟨,⟩(x, y) ∈ DedLe ↔ x ⊂ y)"),
    "DQ3": ("切断:実数への順序同型", (), real_iso("DedCuts", "DedLe", "DedEval")),
})

for _code, (_title, _set, _eq, _le, _eval, _rep) in QUOTIENT_MODELS.items():
    _quot = f"Quot({_set}, {_eq})"
    _order = f"QuotLe({_set}, {_eq}, {_le})"
    _iso = f"RealLift({_set}, {_eq}, {_eval})"
    _rat = _eval.removesuffix("Eval") + "Rat"
    REAL_MODELS[_code] = (_title, _quot, _order, _iso, _rat, f"EqClass({_eq}, {_rep})")
    if _code != "WQ":  # WE21 and WE31 already provide these two statements.
        STATEMENTS[_code + "1"] = (_title + ":評価の全射性", (), f"IsSurjection({_eval}, {_set}, Car(ℝ))")
        STATEMENTS[_code + "2"] = (_title + ":誘導全単射の一意存在", (), f"∃! g. {descent(_set, _eq, _eval, 'g')}")
    STATEMENTS.update({
        _code + "3": (_title + ":同値類の比較と代表元の比較", (f"x ∈ {_set}", f"y ∈ {_set}"),
                      f"(⟨,⟩(EqClass({_eq}, x), EqClass({_eq}, y)) ∈ {_order} ↔ ⟨,⟩(x, y) ∈ {_le})"),
        _code + "4": (_title + ":同値類の評価", (f"x ∈ {_set}",), f"ev({_iso}, EqClass({_eq}, x)) = ev({_eval}, x)"),
        _code + "5": (_title + ":実数への順序同型", (), real_iso(_quot, _order, _iso)),
    })

REAL_MODELS["CQ"] = ("コーシー列商", "Car(ℝ)", "OrdRel(ℝ)", "id(Car(ℝ))", "ιℝ", "ev(ιℝ, x)")
STATEMENTS.update({
    "CQ1": ("コーシー列商:誘導写像は既存の実数の恒等写像",
            (), f"RealLift({CB_DOMAIN}, {QCOS}, {CB_PROJECTION}) = id(Car(ℝ))"),
    "CQ2": ("コーシー列商:定数列の類と標準埋め込み", (RAT_X,),
            f"ev(id(Car(ℝ)), {rcls(const('x'))}) = ev(ιℝ, x)"),
    "CQ3": ("コーシー列商:既存の実数への順序同型", (), real_iso("Car(ℝ)", "OrdRel(ℝ)", "id(Car(ℝ))")),
})

for _code, (_title, _domain, _order, _iso, _rat, _value) in REAL_MODELS.items():
    STATEMENTS[_code + "9"] = (
        _title + ":全順序性", (),
        f"(IsSet({_domain}) ∧ (IsTotalOrder({_order}, {_domain}) ∧ {real_iso(_domain, _order, _iso)}))",
    )
    if _code != "CQ":
        DEFINITIONS += ((_rat, FunctionDefinitionInput, (), bounded_graph("Car(ℚ)", _domain, f"y = {_value}"),
                         rf"\iota_{{\mathsf{{{_rat[:-3]}}}}}"),)
        STATEMENTS.update({
            _code + "6": (_title + ":有理数の標準代表元の所属", (RAT_X,), f"{_value} ∈ {_domain}"),
            _code + "7": (_title + ":有理数の埋め込みは写像", (), f"IsMap({_rat}, Car(ℚ), {_domain})"),
            _code + "8": (_title + ":有理数の埋め込みの値", (RAT_X,), f"ev({_rat}, x) = {_value}"),
        })
    STATEMENTS.update({
        _code + "10": (_title + ":有理数の像の評価", (RAT_X,), f"ev({_iso}, ev({_rat}, x)) = ev(ιℝ, x)"),
        _code + "11": (_title + ":標準埋め込みとの可換性", (), f"{_iso} ∘ {_rat} = ιℝ"),
    })
    if _code != "CQ":
        STATEMENTS[_code + "12"] = (
            _title + ":有理数の埋め込みの単射性", (), f"IsInjection({_rat}, Car(ℚ), {_domain})",
        )
    STATEMENTS.update({
        _code + "13": (_title + ":有理数の順序の保存と反映", (RAT_X, "y ∈ Car(ℚ)"),
                       f"(le(ℚ, x, y) ↔ ⟨,⟩(ev({_rat}, x), ev({_rat}, y)) ∈ {_order})"),
    })


# M8. Keep the comparison on each source independent of its real evaluation.
def rational_triangle(g, h):
    return f"(∀ x. (x ∈ Car(ℚ) → ev({g}, ev({h}, x)) = ev(ιℝ, x)))"


def rational_iso(X, S, h, Y, T, k, f="f"):
    order = (f"(∀ a. ∀ b. (a ∈ {X} → (b ∈ {X} → (⟨,⟩(a, b) ∈ {S} ↔ "
             f"⟨,⟩(ev({f}, a), ev({f}, b)) ∈ {T}))))")
    fixes = f"(∀ x. (x ∈ Car(ℚ) → ev({f}, ev({h}, x)) = ev({k}, x)))"
    return f"(IsBijection({f}, {X}, {Y}) ∧ ({order} ∧ {fixes}))"


def model_pair(left, right):
    _, X, S, _, h, _ = REAL_MODELS[left]
    _, Y, T, _, k, _ = REAL_MODELS[right]
    return rational_iso(X, S, h, Y, T, k)


def ordered_model(domain, order, iso, embedding):
    return (f"(IsSet({domain}) ∧ ({real_iso(domain, order, iso)} ∧ "
            f"(IsMap({embedding}, Car(ℚ), {domain}) ∧ {rational_triangle(iso, embedding)})))")


MODEL_PAIR = (ordered_model("X", "S", "g", "h"), ordered_model("Y", "T", "u", "k"))

ISO_BASE = ("IsSet(X)", "IsSet(Y)", real_iso("X", "S", "g"), real_iso("Y", "T", "u"))
ISO_MODELS = (*ISO_BASE, "IsMap(h, Car(ℚ), X)", "IsMap(k, Car(ℚ), Y)",
              rational_triangle("g", "h"), rational_triangle("u", "k"))
ISO_PROPERTY = rational_iso("X", "S", "h", "Y", "T", "k")
ISO_MATCH = "ev(u, y) = ev(g, x)"
ISO_TOTAL = f"(∀ x. (x ∈ X → (∃! y. (y ∈ Y ∧ {ISO_MATCH}))))"
ISO_GRAPH = "(" + bounded_graph("X", "Y", ISO_MATCH) + ")"
ISO_VALUES = "(∀ x. (x ∈ X → ev(u, ev(f, x)) = ev(g, x)))"
ISO_MAP = ("IsSet(X)", "IsSet(Y)", "IsBijection(g, X, Car(ℝ))", "IsBijection(u, Y, Car(ℝ))")
STATEMENTS.update({
    "UI1": ("実数の比較:有理上界による分離",
            ("r ∈ Car(ℝ)", "s ∈ Car(ℝ)"),
            "(r = s ↔ (∀ q. (q ∈ Car(ℚ) → (le(ℝ, r, ev(ιℝ, q)) ↔ le(ℝ, s, ev(ιℝ, q))))))"),
    "UI2": ("構成間の同型:有理数を保てば評価が一致",
            (*ISO_MODELS, ISO_PROPERTY, "x ∈ X"), "ev(u, ev(f, x)) = ev(g, x)"),
    "UI3": ("構成間の同型:評価による像の同定",
            (*MODEL_PAIR, ISO_PROPERTY, "x ∈ X", "y ∈ Y", ISO_MATCH), "ev(f, x) = y"),
    "UI4": ("構成間の同型:評価が一致する元の一意存在", (ISO_MAP[0], *ISO_MAP[2:]), ISO_TOTAL),
    "UI5": ("構成間の同型:評価が一致する写像の構成", ISO_MAP,
            f"(IsMap({ISO_GRAPH}, X, Y) ∧ (∀ x. (x ∈ X → ev(u, ev({ISO_GRAPH}, x)) = ev(g, x))))"),
    "UI6": ("構成間の同型:評価が一致する写像の全単射性",
            (*ISO_MAP, "IsMap(f, X, Y)", ISO_VALUES), "IsBijection(f, X, Y)"),
    "UI7": ("構成間の同型:評価の一致から順序と有理数の保存",
            (*ISO_MODELS, "IsMap(f, X, Y)", ISO_VALUES), ISO_PROPERTY),
    "UI8": ("構成間の同型:有理数を保つ順序同型の一意存在", MODEL_PAIR, f"∃! f. {ISO_PROPERTY}"),
})

for _code, (_title, _domain, _order, _iso, _rat, _) in REAL_MODELS.items():
    STATEMENTS[_code + "14"] = (
        _title + ":有理数の埋め込みを備えた実数のモデル", (), ordered_model(_domain, _order, _iso, _rat),
    )

for _left, (_a, *_) in REAL_MODELS.items():
    for _right, (_b, *_) in REAL_MODELS.items():
        STATEMENTS["UI" + _left[0] + _right[0]] = (
            f"{_a}から{_b}へ:有理数を保つ順序同型の一意存在", (), f"∃! f. {model_pair(_left, _right)}",
        )

CUT_FROM_SET = "RealCut(ev(WeierEval, A))"
INTERVAL_FROM_CUT = IN_GRID.replace("(r)", "(ev(DedEval, A))")
STATEMENTS.update({
    "PC1": ("上界と切断:下組は有理上界集合の補集合", ("A ∈ WeierSets", "y ∈ Car(ℚ)"),
            f"(y ∈ {CUT_FROM_SET} ↔ ¬(y ∈ RatUpper(A)))"),
    "PC2": ("上界と切断:上界集合の一致と下組の一致",
            ("A ∈ WeierSets", "X ∈ WeierSets"),
            f"(RatUpper(A) = RatUpper(X) ↔ {CUT_FROM_SET} = RealCut(ev(WeierEval, X)))"),
    "PC3": ("上界と切断:商から下組への対応", (model_pair("WQ", "DQ"), "A ∈ WeierSets"),
            f"ev(f, EqClass(WeierEq, A)) = {CUT_FROM_SET}"),
    "PC4": ("単調列と上界:値域の類への対応", (model_pair("MQ", "WQ"), "x ∈ MonoSeqs"),
            "ev(f, EqClass(MonoEq, x)) = EqClass(WeierEq, Image(x, ω))"),
    "PC5": ("区間列と単調列:左端列の類への対応", (model_pair("IQ", "MQ"), "x ∈ IntSeqs"),
            "ev(f, EqClass(IntEq, x)) = EqClass(MonoEq, IntLeft(x))"),
    "PC6": ("切断と区間列:格子近似の類への対応", (model_pair("DQ", "IQ"), "A ∈ DedCuts"),
            f"ev(f, A) = EqClass(IntEq, {INTERVAL_FROM_CUT})"),
    "PC7": ("単調列と実数:コーシー列の類への対応", (model_pair("MQ", "CQ"), "x ∈ MonoSeqs"),
            f"ev(f, EqClass(MonoEq, x)) = {rcls('x')}"),
})


THEOREM_NAMES = tuple(row[0] for row in STATEMENTS.values())
