"""Public binary operations, semigroups and monoids over set maps."""

from dem.db.seeds._variable_pool import ensure_variable, get_variable
from dem.db.seeds.public_relations import SetRelationProofs
from dem.db.seeds.public_set_tools import completed
from dem.db.seeds.public_zfc import THEOREM_NAMES as ZF
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService
from dem.types import FunctionDefinitionInput, PredicateDefinitionInput

PACKAGE = "algebra"
CARRIER = "Car(G)"
MAP = "IsMap(Opr(G), Car(G) × Car(G), Car(G))"
ASSOCIATIVITY = ("(∀ x. ∀ y. ∀ z. (x ∈ Car(G) → (y ∈ Car(G) → (z ∈ Car(G) → "
                 "op(G, op(G, x, y), z) = op(G, x, op(G, y, z))))))")
IDENTITY = "(∀ x. (x ∈ Car(G) → (op(G, u, x) = x ∧ op(G, x, u) = x)))"
UNIT_BODY = ("{|} z. (∃ e. (IsSet(e) ∧ (e ∈ Car(G) ∧ "
             "((∀ x. (x ∈ Car(G) → (op(G, e, x) = x ∧ op(G, x, e) = x))) ∧ z ∈ e))))")
MONOID_LAWS = "(∀ x. (x ∈ Car(G) → (op(G, x, unit(G)) = x ∧ op(G, unit(G), x) = x)))"
DEFINITIONS = (
    ("ℓcar", FunctionDefinitionInput, (), "∅", r"\mathsf{car}"),
    ("ℓop", FunctionDefinitionInput, (), "{}(∅)", r"\mathsf{op}"),
    ("mag", FunctionDefinitionInput, ("X", "m"), "{,}(⟨,⟩(ℓcar, X), ⟨,⟩(ℓop, m))", r"\left(#1, #2\right)"),
    ("Car", FunctionDefinitionInput, ("G",), "ev(G, ℓcar)", r"\left\|#1\right\|"),
    ("Opr", FunctionDefinitionInput, ("G",), "ev(G, ℓop)", r"\cdot_{#1}"),
    ("op", FunctionDefinitionInput, ("G", "x", "y"), "ev(Opr(G), ⟨,⟩(x, y))", r"#2 \cdot_{#1} #3"),
    ("unit", FunctionDefinitionInput, ("G",), UNIT_BODY, r"\mathrm{e}_{#1}"),
    ("IsSemigroup", PredicateDefinitionInput, ("G",),
     f"IsSet(Car(G)) ∧ ({MAP} ∧ {ASSOCIATIVITY})", r"#1 \mathrel{\mathsf{IsSemigroup}}"),
    ("IsMonoid", PredicateDefinitionInput, ("G",),
     f"IsSemigroup(G) ∧ (unit(G) ∈ Car(G) ∧ {MONOID_LAWS})", r"#1 \mathrel{\mathsf{IsMonoid}}"),
)
VARIABLES = ("G", "m", "e", "u", "H", "K", "f′")
BUNDLED_KEYS = {"op", "IsSemigroup", "IsMonoid"}
ONE_POINT = "mag({}(a), {}(⟨,⟩(⟨,⟩(a, a), a)))"
def forall_in(names, carrier, body):
    """∀ x. ∀ y. (x ∈ C → (y ∈ C → body)) in the public seed's style."""
    binders = " ".join(f"∀ {n}." for n in names)
    guarded = body
    for n in reversed(names):
        guarded = f"({n} ∈ {carrier} → {guarded})"
    return f"({binders} {guarded})"


COMM_G = forall_in(("x", "y"), "Car(G)", "op(G, x, y) = op(G, y, x)")
MAP_GH = "IsMap(f, Car(G), Car(H))"
UNIT_GH = "ev(f, unit(G)) = unit(H)"
MULTIPLICATIVE_LAW = forall_in(("x", "y"), "Car(G)", "ev(f, op(G, x, y)) = op(H, ev(f, x), ev(f, y))")
MHOM = "IsMonoidHom(f, G, H)"

MONOID_DEFINITIONS = (
    ("IsCommMonoid", PredicateDefinitionInput, ("G",), f"IsMonoid(G) ∧ {COMM_G}",
     r"#1 \mathrel{\mathsf{IsCommMonoid}}"),
    ("IsMonoidHom", PredicateDefinitionInput, ("f", "G", "H"), f"{MAP_GH} ∧ ({UNIT_GH} ∧ {MULTIPLICATIVE_LAW})",
     r"#1 \mathrel{\mathsf{IsMonoidHomFrom}} #2 \mathrel{\mathsf{To}} #3"),
)
X4 = tuple(f"{v} ∈ Car(G)" for v in ("x", "y", "z", "w"))
MONOID_STATEMENTS = {
    "CM1": ("可換モノイド:モノイドである", ("IsCommMonoid(G)",), "IsMonoid(G)"),
    "CM2": ("可換モノイド:可換律", ("IsCommMonoid(G)", X4[0], X4[1]), "op(G, x, y) = op(G, y, x)"),
    "CM3": ("可換モノイド:導入", ("IsMonoid(G)", COMM_G), "IsCommMonoid(G)"),
    "CM4": ("可換モノイド:四元の入れ替え", ("IsCommMonoid(G)", *X4),
            "op(G, op(G, x, y), op(G, z, w)) = op(G, op(G, x, z), op(G, y, w))"),
    "CM5": ("可換モノイド:一点モノイド", ("IsSet(a)",), f"IsCommMonoid({ONE_POINT})"),
    "MH1": ("モノイド準同型:写像である", (MHOM,), MAP_GH),
    "MH2": ("モノイド準同型:単位元を保つ", (MHOM,), UNIT_GH),
    "MH3": ("モノイド準同型:積を保つ", (MHOM, X4[0], X4[1]), "ev(f, op(G, x, y)) = op(H, ev(f, x), ev(f, y))"),
    "MH4": ("モノイド準同型:導入", (MAP_GH, UNIT_GH, MULTIPLICATIVE_LAW), MHOM),
    "MH5": ("モノイド準同型:値の所属", (MHOM, X4[0]), "ev(f, x) ∈ Car(H)"),
    "MH6": ("モノイド準同型:恒等写像", ("IsMonoid(G)",), "IsMonoidHom(id(Car(G)), G, G)"),
    "MH7": ("モノイド準同型:合成", ("IsMonoid(G)", MHOM, "IsMonoidHom(f′, H, K)"), "IsMonoidHom(f′ ∘ f, G, K)"),
}

UNIT_PREMISES = ("IsSemigroup(G)", "u ∈ Car(G)", IDENTITY)
STATEMENTS = (
    ("構造:台", ("IsSet(X)", "IsSet(m)"), "Car(mag(X, m)) = X"),
    ("構造:演算", ("IsSet(X)", "IsSet(m)"), "Opr(mag(X, m)) = m"),
    ("演算:値の所属", ("IsSet(Car(G))", MAP, "x ∈ Car(G)", "y ∈ Car(G)"), "op(G, x, y) ∈ Car(G)"),
    ("演算:グラフと値", ("IsSet(Car(G))", MAP, "x ∈ Car(G)", "y ∈ Car(G)", "z ∈ Car(G)"),
     "(⟨,⟩(⟨,⟩(x, y), z) ∈ Opr(G) ↔ op(G, x, y) = z)"),
    ("半群:台の集合性", ("IsSemigroup(G)",), "IsSet(Car(G))"),
    ("半群:演算は写像", ("IsSemigroup(G)",), MAP),
    ("半群:演算の所属", ("IsSemigroup(G)", "x ∈ Car(G)", "y ∈ Car(G)"), "op(G, x, y) ∈ Car(G)"),
    ("半群:結合律", ("IsSemigroup(G)", "x ∈ Car(G)", "y ∈ Car(G)", "z ∈ Car(G)"),
     "op(G, op(G, x, y), z) = op(G, x, op(G, y, z))"),
    ("半群:導入", ("IsSet(Car(G))", MAP, ASSOCIATIVITY), "IsSemigroup(G)"),
    ("半群:一点半群", ("IsSet(a)",), f"IsSemigroup({ONE_POINT})"),
    ("半群:空半群", (), "IsSemigroup(mag(∅, ∅))"),
    ("モノイド:半群である", ("IsMonoid(G)",), "IsSemigroup(G)"),
    ("モノイド:単位元の所属", ("IsMonoid(G)",), "unit(G) ∈ Car(G)"),
    ("モノイド:左単位律", ("IsMonoid(G)", "x ∈ Car(G)"), "op(G, unit(G), x) = x"),
    ("モノイド:右単位律", ("IsMonoid(G)", "x ∈ Car(G)"), "op(G, x, unit(G)) = x"),
    ("単位元:特徴づけ", UNIT_PREMISES, "unit(G) = u"),
    ("モノイド:導入", UNIT_PREMISES, "IsMonoid(G)"),
    ("モノイド:一点モノイド", ("IsSet(a)",), f"IsMonoid({ONE_POINT})"),
    ("モノイド:一点モノイドの単位元", ("IsSet(a)",), f"unit({ONE_POINT}) = a"),
    ("モノイド:台が空ならモノイドでない", ("Car(G) = ∅",), "¬(IsMonoid(G))"),
    ("構造:成分ラベルは相異なる", (), "¬(ℓcar = ℓop)"),
    ("半群:一点の演算グラフは写像", ("IsSet(a)",),
     "IsMap({}(⟨,⟩(⟨,⟩(a, a), a)), {}(a) × {}(a), {}(a))"),
    ("単位元:一点半群の台の元は単位元", ("IsSet(a)",),
     f"(∀ x. (x ∈ Car({ONE_POINT}) → (op({ONE_POINT}, a, x) = x ∧ op({ONE_POINT}, x, a) = x)))"),
)
THEOREM_NAMES = tuple(name for name, _, _ in (*STATEMENTS, *MONOID_STATEMENTS.values()))


def register_definitions(session, rows=None):
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    for name in VARIABLES:
        ensure_variable(session, name)
    rows = DEFINITIONS + MONOID_DEFINITIONS if rows is None else rows
    for name, kind, params, body, latex in rows:
        ids = tuple(get_variable(session, param).id for param in params)
        formula_id = formulas.register(formulas.parse_text(body)[0]).id
        birth_name = f"bundled.{name}" if name in BUNDLED_KEYS else name
        key = f"dem.public.{PACKAGE}::{birth_name}"
        definitions.register(kind(name, ids, formula_id, latex_template=latex),
                             public_id_keys=DefinitionPublicIdKeys(key, key, key))


def seed_public_algebra(session):
    names = tuple(name for name, *_ in DEFINITIONS + MONOID_DEFINITIONS)
    if completed(session, THEOREM_NAMES, tuple(f"{name} 定義公理" for name in names), (), names):
        return
    register_definitions(session)
    proofs = AlgebraProofs(session, PACKAGE)
    proofs.seed_projections()
    proofs.seed_operations()
    proofs.seed_semigroups()
    proofs.seed_examples()
    proofs.seed_monoids()
    proofs.seed_commutative_monoids()
    proofs.seed_monoid_homomorphisms()


class AlgebraProofs(SetRelationProofs):
    def statement(self, index):
        return STATEMENTS[index - 1] if isinstance(index, int) else MONOID_STATEMENTS[index]

    def algebra(self, index, *args, **terms):
        return self.cite(self.statement(index)[0], terms=terms, args=args)

    def open_statement(self, index):
        return self.start(tuple(self.parse(text) for text in self.statement(index)[1]))

    def close_statement(self, index):
        name, premises, conclusion = self.statement(index)
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))
        self.start()

    def multiply(self, structure, x, y):
        return self.op("op", structure, x, y)

    def congruence(self, equality, context):
        left, _ = self.parts(self.tokens(equality))
        return self.transport(equality, self.refl(context(left)), "v",
                              self.eq(context(left), context(self.atom("v"))))

    def chain(self, first, *rest):
        for equality in rest:
            first = self.trans(first, equality)
        return first

    def carrier(self, structure):
        return self.op("Car", structure)

    def replace_equal(self, equality, fact, context):
        return self.transport(equality, fact, "v", context(self.atom("v")))

    def singleton_commutes(self, structure, a, sa, singleton_carrier, x, y, mx, my):
        ex = self.singleton_member(sa, singleton_carrier, x, mx)
        ey = self.singleton_member(sa, singleton_carrier, y, my)
        forward = self.chain(self.congruence(ex, lambda t: self.multiply(structure, t, y)),
                             self.congruence(ey, lambda t: self.multiply(structure, a, t)))
        reverse = self.chain(self.congruence(ey, lambda t: self.multiply(structure, t, x)),
                             self.congruence(ex, lambda t: self.multiply(structure, a, t)))
        return self.trans(forward, self.sym(reverse))

    def singleton_member(self, sa, singleton_carrier, term, membership):
        membership = self.replace_equal(singleton_carrier, membership, lambda t: self.member(term, t))
        return self.iff_out(self.smem(sa, term), membership)

    def carrier_is_set(self, G):
        value = self.named(33, f=G, x=self.atom("ℓcar"))
        return self.transport(self.sym(self.definition("Car", G)), value, "v", self.isset(self.atom("v")))

    def on_product(self, carrier, result):
        x, y = map(self.atom, ("x", "y"))
        mx = self.assume(self.member(x, carrier))
        my = self.assume(self.member(y, carrier))
        return self.gen(self.gen(self.close_many((mx, my), result(mx, my)), "y"), "x")

    def square(self, S):
        return self.op("×", S, S)

    def pair_in_square(self, sS, S, mx, my, x, y):
        coordinates = self.named(11, sS, sS, self.set_member(mx), self.set_member(my), X=S, Y=S, a=x, b=y)
        return self.iff_out(coordinates, self.pair(mx, my), True)

    def seed_projections(self):
        empty, X, m, w, v = map(self.atom, ("∅", "X", "m", "w", "v"))
        labels = tuple(map(self.atom, ("ℓcar", "ℓop")))
        car, opr = labels

        self.open_statement(21)
        car_def, opr_def = self.definition("ℓcar"), self.definition("ℓop")
        different = self.cite(ZF[15], terms={"a": empty}, args=(self.cite(ZF[11]),))
        different = self.transport(self.sym(car_def), different, "v", self.neg(self.eq(v, self.single(empty))))
        self.transport(self.sym(opr_def), different, "v", self.neg(self.eq(car, v)))
        self.close_statement(21)

        record = self.op("mag", X, m)
        entries = self.ordered(car, X), self.ordered(opr, m)
        for index, name in ((1, "Car"), (2, "Opr")):
            values = X, m
            selected = index - 1
            label, value, entry = labels[selected], values[selected], entries[selected]
            sets = self.open_statement(index)
            empty_set = self.cite(ZF[11])
            label_sets = (
                self.transport(self.sym(self.definition("ℓcar")), empty_set, "v", self.isset(v)),
                self.transport(self.sym(self.definition("ℓop")), self.set_single(empty), "v", self.isset(v)),
            )
            entry_sets = tuple(self.set_ordered(*self.parts(term)) for term in entries)
            expanded = self.definition("mag", X, m)
            disjunction = self.or_in(self.refl(entry), self.eq(entry, entries[1 - selected]), bool(selected))
            belongs = self.iff_out(self.pmem(*entry_sets, entry), disjunction, True)
            belongs = self.transport(self.sym(expanded), belongs, "v", self.member(entry, v))

            def unique(candidate):
                sw, hit = self.left(candidate), self.right(candidate)
                given = self.ordered(label, w)
                hit = self.transport(expanded, hit, "v", self.member(given, v))
                choices = self.iff_out(self.pmem(*entry_sets, given), hit)

                def compare(i):
                    def derive(equal):
                        match = self.cite(ZF[10], terms={"a": label, "b": w, "c": labels[i], "d": values[i]},
                                          args=(label_sets[selected], sw, label_sets[i], sets[i], equal))
                        if i == selected:
                            return self.right(match)
                        mismatch = self.left(match)
                        if selected:
                            mismatch = self.sym(mismatch)
                        bottom = self.not_out(self.algebra(21), mismatch)
                        return self.mp(self.ax("false", {"φ": self.eq(w, value)}), bottom)
                    return self.by_assumption(self.eq(given, entries[i]), derive)

                return self.cases(choices, compare(0), compare(1))

            all_candidates = self.gen(self.by_assumption(
                self.conj(self.isset(w), self.member(self.ordered(label, w), record)), unique), "w")
            evaluated = self.named(31, label_sets[selected], sets[selected], belongs, all_candidates,
                                   f=record, x=label, y=value)
            self.trans(self.definition(name, record), evaluated)
            self.close_statement(index)

    def seed_operations(self):
        G, x, y, z, v = map(self.atom, ("G", "x", "y", "z", "v"))
        S, m = self.op("Car", G), self.op("Opr", G)
        square, pair = self.square(S), self.ordered(x, y)

        sS, map_, mx, my = self.open_statement(3)
        square_set = self.named(9, sS, sS, X=S, Y=S)
        belongs = self.pair_in_square(sS, S, mx, my, x, y)
        value = self.named(34, square_set, sS, map_, belongs, f=m, X=square, Y=S, x=pair)
        definition = self.definition("op", G, x, y)
        self.transport(self.sym(definition), self.left(value), "v", self.member(v, S))
        self.close_statement(3)

        sS, map_, mx, my, mz = self.open_statement(4)
        square_set = self.named(9, sS, sS, X=S, Y=S)
        belongs = self.pair_in_square(sS, S, mx, my, x, y)
        graph = self.named(35, square_set, sS, map_, belongs, f=m, X=square, Y=S, x=pair, y=z)
        definition = self.definition("op", G, x, y)
        in_graph = self.member(self.ordered(pair, z), m)
        forward = self.by_assumption(in_graph, lambda g: self.trans(definition, self.iff_out(graph, self.pair(mz, g))))
        reverse = self.by_assumption(self.eq(self.op("op", G, x, y), z), lambda e: self.right(
            self.iff_out(graph, self.trans(self.sym(definition), e), True)))
        self.iff_in(forward, reverse)
        self.close_statement(4)

    def semigroup_parts(self, given, G):
        return self.iff_out(self.definition("IsSemigroup", G), given)

    def seed_semigroups(self):
        G, x, y, z = map(self.atom, ("G", "x", "y", "z"))
        given, = self.open_statement(5)
        self.left(self.semigroup_parts(given, G))
        self.close_statement(5)

        given, = self.open_statement(6)
        self.left(self.right(self.semigroup_parts(given, G)))
        self.close_statement(6)

        given, mx, my = self.open_statement(7)
        self.algebra(3, self.algebra(5, given), self.algebra(6, given), mx, my)
        self.close_statement(7)

        given, mx, my, mz = self.open_statement(8)
        associative = self.right(self.right(self.semigroup_parts(given, G)))
        self.apply(self.uis(associative, x, y, z), mx, my, mz)
        self.close_statement(8)

        sS, map_, associative = self.open_statement(9)
        self.iff_out(self.definition("IsSemigroup", G), self.pair(sS, self.pair(map_, associative)), True)
        self.close_statement(9)

    def seed_examples(self):
        a, q, x, y, z, v = map(self.atom, ("a", "q", "x", "y", "z", "v"))
        S, point = self.single(a), self.ordered(a, a)
        graph = self.single(self.ordered(point, a))
        square = self.square(S)

        sa, = self.open_statement(22)
        sS = self.set_single(a)
        a_in = self.iff_out(self.smem(sa, a), self.refl(a), True)
        square_set = self.named(9, sS, sS, X=S, Y=S)
        point_in = self.pair_in_square(sS, S, a_in, a_in, a, a)
        only_point = self.square_member_is_point(sS, sa, S, a, q)
        triple = self.ordered(point, a)
        triple_in = self.iff_out(self.smem(self.set_ordered(point, a), triple), self.refl(triple), True)
        product_coordinates = self.named(11, square_set, sS, self.set_ordered(a, a), sa,
                                         X=square, Y=S, a=point, b=a)
        triple_in_product = self.iff_out(product_coordinates, self.pair(point_in, a_in), True)
        member = self.assume(self.member(q, graph))
        is_triple = self.iff_out(self.smem(self.set_ordered(point, a), q), member)
        target = self.op("×", square, S)
        in_product = self.transport(self.sym(is_triple), triple_in_product, "v", self.member(v, target))
        subset = self.subset_in(graph, target, self.gen(self.close(member, in_product), "q"))
        relation = self.iff_out(self.definition("IsRelation", graph, square, S),
                                self.pair(self.set_single(triple), subset), True)

        belongs = self.assume(self.member(x, square))
        is_point = self.mp(only_point(x), belongs)
        value = (self.value(graph, S, x, self.atom("w")), ("w",))
        holds = self.pair(a_in, self.transport(self.sym(is_point), triple_in, "v",
                                                 self.member(self.ordered(v, a), graph)))
        candidate = self.assume(self.value(graph, S, x, y))
        same = self.iff_out(self.smem(sa, y), self.left(candidate))
        unique = self.cite("一意存在:導入", {"φ¹": value}, {"t": a},
                           args=(holds, self.gen(self.close(candidate, same), "y")))
        total = self.gen(self.close(belongs, unique), "x")
        map_ = self.iff_out(self.definition("IsMap", graph, square, S), self.pair(relation, total), True)

        self.close_statement(22)

        G = self.op("mag", S, graph)
        C, m = self.op("Car", G), self.op("Opr", G)
        v = self.atom("v")
        sa, = self.open_statement(10)
        sS, sm = self.set_single(a), self.set_single(self.ordered(point, a))
        carrier = self.algebra(1, sS, sm, X=S, m=graph)
        operation = self.algebra(2, sS, sm, X=S, m=graph)
        sC = self.transport(self.sym(carrier), sS, "v", self.isset(v))
        map_ = self.algebra(22, sa)
        map_ = self.transport(self.sym(operation), map_, "v", self.op("IsMap", v, square, S))
        map_ = self.transport(self.sym(carrier), map_, "v", self.op("IsMap", m, self.square(v), v))

        def collapse(term_in):
            term = self.parts(self.tokens(term_in))[0]
            return self.iff_out(self.smem(sa, term), self.transport(carrier, term_in, "v", self.member(term, v)))

        mx, my, mz = (self.assume(self.member(t, C)) for t in (x, y, z))
        xy, yz = self.op("op", G, x, y), self.op("op", G, y, z)
        xy_in = self.algebra(3, sC, map_, mx, my, G=G)
        yz_in = self.algebra(3, sC, map_, my, mz, G=G, x=y, y=z)
        left = collapse(self.algebra(3, sC, map_, xy_in, mz, G=G, x=xy, y=z))
        right = collapse(self.algebra(3, sC, map_, mx, yz_in, G=G, y=yz))
        equal = self.trans(left, self.sym(right))
        associative = self.close_many((mx, my, mz), equal)
        for name in ("z", "y", "x"):
            associative = self.gen(associative, name)
        self.algebra(9, sC, map_, associative, G=G)
        self.close_statement(10)

        self.open_statement(11)
        empty = self.atom("∅")
        empty_set = self.cite(ZF[11])
        no_element = self.cite(ZF[12])
        square = self.square(empty)
        member = self.assume(self.member(q, square))
        exists = self.iff_out(self.ui(self.named(10, empty_set, empty_set, X=empty, Y=empty), q), member)
        in_empty = self.using_witness(exists, "x", lambda outer: self.using_witness(outer, "y", lambda witness: self.mp(
            self.ax("false", {"φ": self.member(q, empty)}),
            self.not_out(self.ui(no_element, x), self.left(witness)))))
        smaller = self.subset_in(square, empty, self.gen(self.close(member, in_empty), "q"))
        square_set = self.named(9, empty_set, empty_set, X=empty, Y=empty)
        equal = self.named(7, square_set, empty_set, smaller, self.named(8, a=square), a=square, b=empty)
        map_ = self.transport(self.sym(equal), self.named(20, Y=empty), "v", self.op("IsMap", empty, v, empty))
        G = self.op("mag", empty, empty)
        C, m = self.op("Car", G), self.op("Opr", G)
        carrier = self.algebra(1, empty_set, empty_set, X=empty, m=empty)
        operation = self.algebra(2, empty_set, empty_set, X=empty, m=empty)
        sC = self.transport(self.sym(carrier), empty_set, "v", self.isset(v))
        map_ = self.transport(self.sym(operation), map_, "v", self.op("IsMap", v, square, empty))
        map_ = self.transport(self.sym(carrier), map_, "v", self.op("IsMap", m, self.square(v), v))
        empty_carrier = self.transport(self.sym(carrier), self.ui(no_element, x), "v", self.neg(self.member(x, v)))
        expanded = self.definition("IsSemigroup", G)
        associative = self.parts(self.parts(self.parts(self.tokens(expanded))[1])[1])[1]
        body = self.opened(self.opened(self.opened(associative, "x"), "y"), "z")
        hypothesis, rest = self.parts(body)
        result = self.from_impossible_membership(hypothesis, empty_carrier, rest)
        for name in ("z", "y", "x"):
            result = self.gen(result, name)
        self.algebra(9, sC, map_, result, G=G)
        self.close_statement(11)

    def square_member_is_point(self, sS, sa, S, a, q):
        """For each term t, a derivation of t ∈ S × S → t = ⟨a, a⟩ for S = {a}."""
        # The witnesses are c and d, which never occur in the term being tested.
        c, d = self.atom("c"), self.atom("d")
        membership = self.named(10, sS, sS, X=S, Y=S)

        def at(term):
            belongs = self.assume(self.member(term, self.square(S)))
            exists = self.iff_out(self.ui(membership, term), belongs)

            def coordinates(witness):
                first, rest = self.left(witness), self.right(witness)
                second, equality = self.left(rest), self.right(rest)
                c_is = self.iff_out(self.smem(sa, c), first)
                d_is = self.iff_out(self.smem(sa, d), second)
                shifted = self.transport(c_is, equality, "v", self.eq(term, self.ordered(self.atom("v"), d)))
                return self.transport(d_is, shifted, "v", self.eq(term, self.ordered(a, self.atom("v"))))

            result = self.using_witness(exists, "c", lambda e: self.using_witness(e, "d", coordinates))
            return self.close(belongs, result)

        return at

    def monoid_parts(self, given, G):
        return self.iff_out(self.definition("IsMonoid", G), given)

    def seed_monoids(self):
        G, u, x, a, e, z, v = map(self.atom, ("G", "u", "x", "a", "e", "z", "v"))
        C, unit = self.op("Car", G), self.op("unit", G)
        given, = self.open_statement(12)
        self.left(self.monoid_parts(given, G))
        self.close_statement(12)

        given, = self.open_statement(13)
        self.left(self.right(self.monoid_parts(given, G)))
        self.close_statement(13)

        for index, side in ((14, self.right), (15, self.left)):
            given, mx = self.open_statement(index)
            identity = self.right(self.right(self.monoid_parts(given, G)))
            side(self.mp(self.ui(identity, x), mx))
            self.close_statement(index)

        _, mu, identity = self.open_statement(16)
        definition = self.definition("unit", G)
        comprehension = self.parts(self.tokens(definition))[1]
        condition = self.opened(comprehension, "z")
        witness_body = self.opened(condition, "e")
        member = self.member(z, u)
        su = self.set_member(mu)

        def from_witness(witness):
            rest = self.right(witness)
            me, tail = self.left(rest), self.right(rest)
            other, mz = self.left(tail), self.right(tail)
            lhs = self.left(self.mp(self.ui(identity, e), me))
            rhs = self.right(self.mp(self.ui(other, u), mu))
            equal = self.trans(self.sym(lhs), rhs)
            return self.transport(equal, mz, "v", self.member(z, v))

        def restrict(fact):
            bounded_member = self.using_witness(fact, "e", from_witness)
            return self.pair(bounded_member, bounded_member)

        bounded = self.conj(member, member)
        forward = self.by_assumption(condition, restrict)
        backward = self.by_assumption(bounded, lambda fact: self.ei(
            self.pair(su, self.pair(mu, self.pair(identity, self.left(fact)))), "e", witness_body, u))
        pointwise = self.gen(self.iff_in(forward, backward), "z")
        extensionality = self.ax("ZF内包項外延性公理図式",
                                 {"φ¹": (condition, ("z",)), "ψ¹": (bounded, ("z",))})
        separated = self.comp("z", bounded)
        same = self.mp(extensionality, pointwise)
        separation = self.ax("ZF分出公理図式", {"φ¹": (member, ("z",))})
        sethood = self.mp(self.ui(separation, u), su)
        criterion = self.comprehension("z", bounded, z, axiom="ZF内包項所属公理図式", sethood=sethood)
        forward = self.by_assumption(self.member(z, separated), lambda fact: self.left(self.right(
            self.iff_out(criterion, fact))))
        backward = self.by_assumption(member, lambda fact: self.iff_out(
            criterion, self.pair(self.element(self.set_member(fact)), self.pair(fact, fact)), True))
        ext = self.uis(self.ax("ZF外延性公理"), separated, u)
        equal = self.apply(ext, sethood, su, self.gen(self.iff_in(forward, backward), "z"))
        self.trans(self.trans(definition, same), equal)
        self.close_statement(16)

        semigroup, mu, identity = self.open_statement(17)
        equal = self.sym(self.algebra(16, semigroup, mu, identity))
        member_unit = self.transport(equal, mu, "v", self.member(v, C))
        mx = self.assume(self.member(x, C))
        eqs = self.mp(self.ui(identity, x), mx)
        lhs = self.transport(equal, self.left(eqs), "v", self.eq(self.op("op", G, v, x), x))
        rhs = self.transport(equal, self.right(eqs), "v", self.eq(self.op("op", G, x, v), x))
        laws = self.gen(self.close(mx, self.pair(rhs, lhs)), "x")
        self.iff_out(self.definition("IsMonoid", G), self.pair(semigroup, self.pair(member_unit, laws)), True)
        self.close_statement(17)

        singleton = self.parse(ONE_POINT)
        S, graph = self.parts(singleton)
        carrier = self.op("Car", singleton)
        sa, = self.open_statement(23)
        semigroup = self.algebra(10, sa)
        same = self.algebra(1, self.set_single(a), self.set_single(self.parts(graph)[0]), X=S, m=graph)
        a_in = self.iff_out(self.smem(sa, a), self.refl(a), True)
        a_in = self.transport(self.sym(same), a_in, "v", self.member(a, v))
        mx = self.assume(self.member(x, carrier))
        x_is = self.iff_out(self.smem(sa, x), self.transport(same, mx, "v", self.member(x, v)))

        def collapse(term_in):
            term = self.parts(self.tokens(term_in))[0]
            in_singleton = self.transport(same, term_in, "v", self.member(term, v))
            return self.trans(self.iff_out(self.smem(sa, term), in_singleton), self.sym(x_is))

        lhs = collapse(self.algebra(7, semigroup, a_in, mx, G=singleton, x=a, y=x))
        rhs = collapse(self.algebra(7, semigroup, mx, a_in, G=singleton, y=a))
        self.gen(self.close(mx, self.pair(lhs, rhs)), "x")
        self.close_statement(23)

        for index, introduction in ((18, 17), (19, 16)):
            sa, = self.open_statement(index)
            same = self.algebra(1, self.set_single(a), self.set_single(self.parts(graph)[0]), X=S, m=graph)
            a_in = self.iff_out(self.smem(sa, a), self.refl(a), True)
            a_in = self.transport(self.sym(same), a_in, "v", self.member(a, v))
            self.algebra(introduction, self.algebra(10, sa), a_in, self.algebra(23, sa), G=singleton, u=a)
            self.close_statement(index)

        same, = self.open_statement(20)
        given = self.assume(self.op("IsMonoid", G))
        e_in = self.algebra(13, given)
        empty, no_element = self.atom("∅"), self.cite(ZF[12])
        e_in = self.transport(same, e_in, "v", self.member(unit, v))
        contradiction = self.not_out(self.ui(no_element, unit), e_in)
        self.not_in(self.close(given, contradiction))
        self.close_statement(20)

    def seed_commutative_monoids(self):
        G, a, x, y, z, w = map(self.atom, ("G", "a", "x", "y", "z", "w"))

        given, = self.open_statement("CM1")
        self.left(self.iff_out(self.definition("IsCommMonoid", G), given))
        self.close_statement("CM1")

        given, mx, my = self.open_statement("CM2")
        law = self.right(self.iff_out(self.definition("IsCommMonoid", G), given))
        self.apply(self.uis(law, x, y), mx, my)
        self.close_statement("CM2")

        monoid, law = self.open_statement("CM3")
        self.iff_out(self.definition("IsCommMonoid", G), self.pair(monoid, law), True)
        self.close_statement("CM3")

        given, mx, my, mz, mw = self.open_statement("CM4")
        semigroup = self.algebra(12, self.algebra("CM1", given))

        def op(left, right):
            return self.multiply(G, left, right)

        def belongs(left, right, ml, mr):
            return self.algebra(7, semigroup, ml, mr, x=left, y=right)

        zw, yw = op(z, w), op(y, w)
        mzw = belongs(z, w, mz, mw)
        myw = belongs(y, w, my, mw)
        self.chain(
            self.algebra(8, semigroup, mx, my, mzw, z=zw),
            self.congruence(
                self.sym(self.algebra(8, semigroup, my, mz, mw, x=y, y=z, z=w)),
                lambda t: op(x, t),
            ),
            self.congruence(self.algebra("CM2", given, my, mz, x=y, y=z),
                            lambda t: op(x, op(t, w))),
            self.congruence(self.algebra(8, semigroup, mz, my, mw, x=z, y=y, z=w),
                            lambda t: op(x, t)),
            self.sym(self.algebra(8, semigroup, mx, mz, myw, y=z, z=yw)),
        )
        self.close_statement("CM4")

        sa, = self.open_statement("CM5")
        singleton, graph = self.parts(self.parse(ONE_POINT))
        point = self.op("mag", singleton, graph)
        singleton_carrier = self.algebra(1, self.set_single(a), self.set_single(self.parts(graph)[0]),
                                         X=singleton, m=graph)
        law = self.on_product(self.carrier(point), lambda mx, my: self.singleton_commutes(
            point, a, sa, singleton_carrier, x, y, mx, my))
        self.algebra("CM3", self.algebra(18, sa), law, G=point)
        self.close_statement("CM5")

    def seed_monoid_homomorphisms(self):
        G, H, K, f, fp, x, y = map(self.atom, ("G", "H", "K", "f", "f′", "x", "y"))
        X, Y, Z = (self.op("Car", structure) for structure in (G, H, K))
        eG, eH, eK = (self.op("unit", structure) for structure in (G, H, K))
        def ev(graph, term):
            return self.op("ev", graph, term)

        for key in ("MH1", "MH2", "MH3"):
            given, *members = self.open_statement(key)
            expanded = self.iff_out(self.definition("IsMonoidHom", f, G, H), given)
            if key == "MH1":
                self.left(expanded)
            else:
                laws = self.right(expanded)
                if key == "MH2":
                    self.left(laws)
                else:
                    self.apply(self.uis(self.right(laws), x, y), *members)
            self.close_statement(key)

        map_, unit, multiplicative = self.open_statement("MH4")
        self.iff_out(self.definition("IsMonoidHom", f, G, H), self.pair(map_, self.pair(unit, multiplicative)), True)
        self.close_statement("MH4")

        given, mx = self.open_statement("MH5")
        map_ = self.algebra("MH1", given)
        self.left(self.named(34, self.carrier_is_set(G), self.carrier_is_set(H), map_, mx, X=X, Y=Y))
        self.close_statement("MH5")

        monoid, = self.open_statement("MH6")
        semigroup = self.algebra(12, monoid)
        sX = self.algebra(5, semigroup)
        identity = self.op("id", X)
        map_ = self.named(47, sX, X=X)

        def identity_at(belongs, term):
            return self.named(48, sX, belongs, X=X, x=term)

        unit = identity_at(self.algebra(13, monoid), eG)

        def identity_product(mx, my):
            pair = self.multiply(G, x, y)
            at_pair = identity_at(self.algebra(7, semigroup, mx, my), pair)
            at_x, at_y = identity_at(mx, x), identity_at(my, y)
            first = self.congruence(self.sym(at_x), lambda t: self.multiply(G, t, y))
            second = self.congruence(self.sym(at_y), lambda t: self.multiply(G, ev(identity, x), t))
            return self.chain(at_pair, first, second)

        multiplicative = self.on_product(X, identity_product)
        self.algebra("MH4", map_, unit, multiplicative, f=identity, H=G)
        self.close_statement("MH6")

        monoid, first, second = self.open_statement("MH7")
        semigroup = self.algebra(12, monoid)
        sX, sY, sZ = self.algebra(5, semigroup), self.carrier_is_set(H), self.carrier_is_set(K)
        map_f = self.algebra("MH1", first)
        map_fp = self.algebra("MH1", second, f=fp, G=H, H=K)
        composite = self.op("∘", fp, f)
        substitutions = {"X": X, "Y": Y, "Z": Z, "g": fp}
        maps = (sX, sY, sZ, map_f, map_fp)
        map_ = self.named(42, *maps, **substitutions)

        def composite_at(belongs, term):
            return self.named(43, *maps, belongs, x=term, **substitutions)

        unit_f = self.algebra("MH2", first)
        unit_fp = self.algebra("MH2", second, f=fp, G=H, H=K)
        unit = self.chain(composite_at(self.algebra(13, monoid), eG),
                          self.congruence(unit_f, lambda t: ev(fp, t)), unit_fp)

        def composite_product(mx, my):
            source_product = self.multiply(G, x, y)
            at_product = composite_at(self.algebra(7, semigroup, mx, my), source_product)
            product_f = self.algebra("MH3", first, mx, my)
            fx = self.algebra("MH5", first, mx)
            fy = self.algebra("MH5", first, my, x=y)
            product_fp = self.algebra("MH3", second, fx, fy, f=fp, G=H, H=K, x=ev(f, x), y=ev(f, y))
            at_x, at_y = composite_at(mx, x), composite_at(my, y)
            first_coordinate = self.congruence(self.sym(at_x), lambda t: self.multiply(K, t, ev(fp, ev(f, y))))
            second_coordinate = self.congruence(self.sym(at_y), lambda t: self.multiply(K, ev(composite, x), t))
            return self.chain(at_product, self.congruence(product_f, lambda t: ev(fp, t)),
                              product_fp, first_coordinate, second_coordinate)

        multiplicative = self.on_product(X, composite_product)
        self.algebra("MH4", map_, unit, multiplicative, f=composite, H=K)
        self.close_statement("MH7")
