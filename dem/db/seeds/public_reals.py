"""Validated proofs for the reals as Cauchy sequences modulo null sequences.

Sequences, limits and the Cauchy ring are stated for an arbitrary ring, commutative
ring, ordered ring or ordered field R, so no particular coefficient structure is built
into them.  The reals themselves instantiate R at the rationals.
"""

from contextlib import contextmanager

from dem.db.seeds import (
    public_fields_data, public_groups_data, public_natural_numbers, public_ordered_rings_data,
    public_orders_data, public_quotient_rings_data, public_quotients_data, public_rationals_data,
    public_ring_ideals_data, public_ring_restrictions_data,
)
from dem.db.seeds._variable_pool import get_variable
from dem.db.seeds.public_integers_data import STATEMENTS as INTEGER_STATEMENTS
from dem.db.seeds.public_ordered_rings import OrderedRingProofs
from dem.db.seeds.public_reals_data import (
    ADD_GRAPH, ADDITIVE_CR, ADDITIVE_SR, CAU, DEFINITIONS, INV_SEQ, MUL_GRAPH, POSITIVE, QC,
    QCOS, QN, QUOT, RECIPROCAL, SEPARATED, SEQ, STATEMENTS, THEOREM_NAMES, cauchy_tail,
    limit_tail, order_tail, pointwise, pointwise_neg, right_inverse,
)
from dem.db.seeds.public_set_tools import completed
from dem.db.seeds.public_zfc import THEOREM_NAMES as ZF
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService


GROUPS = public_groups_data.STATEMENTS
ABELIAN = public_groups_data.ABELIAN_STATEMENTS
NATURALS = public_natural_numbers.STATEMENTS
QUOTIENTS = public_quotients_data.QUOTIENT_STATEMENTS
IDEALS = public_ring_ideals_data.STATEMENTS
RESTRICTIONS = public_ring_restrictions_data.STATEMENTS
FIELDS = public_fields_data.STATEMENTS
ORDERS = public_orders_data.STATEMENTS
ORDERED = public_ordered_rings_data.STATEMENTS
QUOTIENT_RINGS = public_quotient_rings_data.STATEMENTS
RATIONALS = public_rationals_data.STATEMENTS


def register_definitions(session):
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    for name, kind, parameters, body, latex in DEFINITIONS:
        ids = tuple(get_variable(session, parameter).id for parameter in parameters)
        key = f"dem.public.reals::{name}"
        formula = formulas.register(formulas.parse_text(body)[0])
        definitions.register(
            kind(name, ids, formula.id, latex_template=latex),
            public_id_keys=DefinitionPublicIdKeys(key, key, key),
        )


def seed_public_reals(session):
    names = tuple(name for name, *_ in DEFINITIONS)
    if completed(session, THEOREM_NAMES, tuple(f"{name} 定義公理" for name in names), (), names):
        return
    register_definitions(session)
    RealsProofs(session, "reals").seed()


class RealsProofs(OrderedRingProofs):
    """Ordinary DEM steps only; every helper below emits kernel-checked lines."""

    substitution_variables = tuple("rshkqwvndij")

    # ------------------------------------------------------------------
    # Builder helpers
    # ------------------------------------------------------------------
    @contextmanager
    def proving(self, key, base="R"):
        name, texts, target = STATEMENTS[key]
        self.base = self.atom(base)
        self.goal = self.parse(target)
        premises = tuple(map(self.parse, texts))
        yield self.start(premises)
        self.finish(name, self.goal, premises=premises)

    def lift(self, table, key, props=None, **terms):
        """Cite a theorem of any package; premises must be known or derivable."""
        name, texts = table[key][0], table[key][1]
        sigma = self.sigma(props, terms)
        args = [self.need(self.ps.compute_substituted_tokens(self.fid(self.parse(text)), sigma))
                for text in texts]
        return self.cite(name, props=props, terms=terms, args=args)

    def claim(self, key, props=None, **terms):
        return self.lift(STATEMENTS, key, props=props, **terms)

    def abelian(self, key, *args, **terms):
        return self.cite(ABELIAN[key][0], terms=terms, args=args)

    def tmpl(self, text, **terms):
        substitutions = {self.atom(v)[0].symbol_id: t for v, t in terms.items()}
        return [u for t in self.parse(text) for u in substitutions.get(t.symbol_id, [t])]

    def ev(self, f, x):
        return self.op("ev", f, x)

    def car(self, structure=None):
        return self.op("Car", structure or self.base)

    def plus(self, x, y, structure=None):
        return self.op("add", structure or self.base, x, y)

    def times(self, x, y, structure=None):
        return self.op("op", structure or self.base, x, y)

    def opp(self, x, structure=None):
        return self.op("neg", structure or self.base, x)

    def minus(self, x, y):
        return self.plus(x, self.opp(y))

    def norm(self, x):
        return self.op("abs", self.base, x)

    def nil(self, structure=None):
        return self.op("zero", structure or self.base)

    def one(self, structure=None):
        return self.op("unit", structure or self.base)

    def leq(self, x, y, structure=None):
        return self.op("le", structure or self.base, x, y)

    def gt0(self, x):
        return self.op("lt", self.base, self.nil(), x)

    def constant(self, value):
        return self.op("×", self.atom("ω"), self.single(value))

    def under(self, variables, guards, derive):
        """Assume the guards, derive, discharge them and generalize."""
        lines = [self.assume(guard) for guard in guards]
        result = derive(*lines)
        for line in reversed(lines):
            result = self.close(line, result)
        for variable in reversed(variables):
            result = self.gen(result, variable)
        return result

    def every_positive(self, derive):
        e = self.atom("e")
        return self.under(("e",), (self.member(e, self.car()), self.gt0(e)),
                          lambda *_: derive(e))

    def choose(self, existential, variable, derive):
        return self.using_witness(existential, variable,
                                  lambda line: derive(self.atom(variable), line))

    def threshold(self, tail, variable, derive):
        return self.choose(tail, variable,
                           lambda bound, line: derive(bound, self.left(line), self.right(line)))

    def cong(self, equality, context):
        return self.congruence(equality, context)

    def omega_set(self):
        return self.lift(NATURALS, 4)

    def set_of_map(self, map_line):
        tokens = self.tokens(map_line)
        graph, domain, codomain = self.parts(tokens)
        relation = self.left(self.iff_out(self.definition("IsMap", graph, domain, codomain), map_line))
        return self.left(self.iff_out(self.definition("IsRelation", graph, domain, codomain), relation))

    def same_comprehension(self, variable, first, second, forward, backward):
        pointwise_equal = self.gen(
            self.iff_in(self.by_assumption(first, forward), self.by_assumption(second, backward)), variable,
        )
        return self.mp(self.ax("ZF内包項外延性公理図式", {
            "φ¹": (first, (variable,)), "ψ¹": (second, (variable,)),
        }), pointwise_equal)

    def natural_order(self):
        """ω is linearly ordered and is the carrier of its order structure."""
        ordn = self.atom("ordN")
        self.lift(INTEGER_STATEMENTS, "NO7")
        self.use("LO1", base=ordn)
        return self.left(self.lift(INTEGER_STATEMENTS, "NO2"))

    def in_order(self, natural_line, car_equality):
        return self.rw(natural_line, self.sym(car_equality))

    def seed(self):
        self.sequences()
        self.binary_graphs()
        self.sequence_ring()
        self.coefficient_arithmetic()
        self.limit_basics()
        self.limit_laws()
        self.cauchy_bounds()
        self.cauchy_closure()
        self.cauchy_ring()
        self.null_sequences()
        self.field_arithmetic()
        self.real_construction()
        self.real_classes()
        self.separation_from_zero()
        self.reciprocals()
        self.real_field()
        self.order_arithmetic()
        self.representative_order()
        self.real_order()
        self.real_positivity()
        self.real_linearity()
        self.ordered_reals()

    # ------------------------------------------------------------------
    # M1: sequences
    # ------------------------------------------------------------------
    def sequences(self):
        R, c, n, u, x, y, q, w = map(self.atom, ("R", "c", "n", "u", "x", "y", "q", "w"))
        omega, C = self.atom("ω"), self.car(R)
        sequences = self.parse(SEQ)

        with self.proving("SE1"):
            somega, scar = self.omega_set(), self.carrier_is_set(R)
            product = self.op("×", omega, C)
            sproduct = self.named(9, somega, scar, X=omega, Y=C)
            power = self.mp(self.ui(self.ax("ZF冪集合公理"), product), sproduct)
            powerset, = self.parts(self.tokens(power))
            candidate = self.op("IsMap", u, omega, C)
            section = self.separation(powerset, "u", candidate)
            first, = self.parts(self.parts(self.tokens(section))[0] and self.tokens(section))
            bounded = self.opened(first, "u")

            def backward(h):
                graph_set = self.set_of_map(h)
                relation = self.left(self.iff_out(self.definition("IsMap", u, omega, C), h))
                inside = self.right(self.iff_out(self.definition("IsRelation", u, omega, C), relation))
                pointwise_inside = self.iff_out(self.definition("⊂", u, product), inside)
                member = self.iff_out(self.criterion(power, u), self.pair(
                    self.element(graph_set), self.pair(graph_set, pointwise_inside)), True)
                return self.pair(member, h)

            equality = self.same_comprehension("u", bounded, candidate, self.right, backward)
            self.replace_equal(equality, section, self.isset)

        with self.proving("SE2"):
            sethood = self.claim("SE1")
            rule = self.criterion(sethood, x)

            def backward(h):
                return self.iff_out(rule, self.pair(self.element(self.set_of_map(h)), h), True)

            self.both(lambda h: self.right(self.iff_out(rule, h)), backward)

        with self.proving("SE3") as (mapped, member):
            somega, scar = self.omega_set(), self.carrier_is_set(R)
            self.left(self.named(34, somega, scar, mapped, member, X=omega, Y=C, f=x, x=n))

        with self.proving("SE4") as (member,):
            somega, scar = self.omega_set(), self.carrier_is_set(R)
            graph = self.constant(c)
            single = self.single(c)
            cartesian = self.op("×", omega, C)
            se = self.set_member(member)
            ssingle = self.set_single(c)
            graph_set = self.named(9, somega, ssingle, X=omega, Y=single)
            in_graph = self.named(10, somega, ssingle, X=omega, Y=single)
            in_cartesian = self.named(10, somega, scar, X=omega, Y=C)

            def into_cartesian(belongs):
                exists = self.iff_out(self.ui(in_graph, q), belongs)

                def coordinates(fact):
                    mx, tail = self.left(fact), self.right(fact)
                    my, equality = self.left(tail), self.right(tail)
                    equal = self.iff_out(self.smem(se, y), my)
                    in_target = self.replace_equal(self.sym(equal), member, lambda t: self.member(t, C))
                    witness = self.product_witness(q, omega, C, x, y, mx, in_target, equality)
                    return self.iff_out(self.ui(in_cartesian, q), witness, True)

                return self.using_witness(exists, "x",
                                          lambda outer: self.using_witness(outer, "y", coordinates))

            included = self.subset_in(graph, cartesian, self.gen(
                self.by_assumption(self.member(q, graph), into_cartesian), "q"))
            relation = self.iff_out(self.definition("IsRelation", graph, omega, C),
                                    self.pair(graph_set, included), True)
            own = self.iff_out(self.smem(se, c), self.refl(c), True)

            def total(mx):
                sx = self.set_member(mx)
                criterion = self.named(11, somega, ssingle, sx, se, X=omega, Y=single, a=x, b=c)
                hit = self.iff_out(criterion, self.pair(mx, own), True)
                value = self.conj(self.member(w, C), self.member(self.ordered(x, w), graph))

                def only(candidate):
                    edge = self.right(candidate)
                    sw = self.set_member(self.left(candidate))
                    rule = self.named(11, somega, ssingle, sx, sw, X=omega, Y=single, a=x, b=w)
                    return self.iff_out(self.smem(se, w), self.right(self.iff_out(rule, edge)))

                unique = self.gen(self.by_assumption(value, only), "w")
                return self.cite("一意存在:導入", {"φ¹": (value, ("w",))}, {"t": c},
                                 args=(self.pair(member, hit), unique))

            mx = self.assume(self.member(x, omega))
            everywhere = self.gen(self.close(mx, total(mx)), "x")
            self.iff_out(self.definition("IsMap", graph, omega, C), self.pair(relation, everywhere), True)

        with self.proving("SE5") as (member, natural):
            somega, scar = self.omega_set(), self.carrier_is_set(R)
            single, graph = self.single(c), self.constant(c)
            se, ssingle = self.set_member(member), self.set_single(c)
            own = self.iff_out(self.smem(se, c), self.refl(c), True)
            edge = self.iff_out(
                self.named(11, somega, ssingle, self.set_member(natural), se, X=omega, Y=single, a=n, b=c),
                self.pair(natural, own), True)
            mapped = self.claim("SE4")
            criterion = self.named(35, somega, scar, mapped, natural, X=omega, Y=C, f=graph, x=n, y=c)
            self.iff_out(criterion, self.pair(member, edge))

        self.term_sequences()

    def term_total(self, value, membership):
        """∀ k. (k ∈ ω → ∃! z. (z ∈ Car(R) ∧ z = value(k)))."""
        k, z = self.atom("k"), self.atom("z")

        def at(hk):
            term = value(k)
            member = membership(k, hk)
            predicate = self.conj(self.member(z, self.car()), self.eq(z, term))
            candidate = self.assume(predicate)
            unique = self.gen(self.close(candidate, self.right(candidate)), "z")
            return self.cite("一意存在:導入", {"φ¹": (predicate, ("z",))}, {"t": term},
                             args=(self.pair(member, self.refl(term)), unique))

        return self.under(("k",), (self.member(k, self.atom("ω")),), at)

    def term_rule(self, value, membership, argument=None):
        """The graph of a term is a map; with an argument, evaluate it there."""
        omega, C, n, z = self.atom("ω"), self.car(), self.atom("n"), self.atom("z")
        somega, scar = self.omega_set(), self.carrier_is_set(self.base)
        total = self.term_total(value, membership)
        condition = {"φ²": (self.eq(z, value(n)), ("n", "z"))}
        if argument is None:
            return self.cite(QUOTIENTS["MP1"][0], condition, {"X": omega, "Y": C},
                             args=(somega, scar, total))
        natural = self.need(self.member(argument, omega))
        term = value(argument)
        member = membership(argument, natural)
        return self.cite(QUOTIENTS["MP2"][0], condition,
                         {"X": omega, "Y": C, "x": argument, "y": term},
                         args=(somega, scar, total, natural, member, self.refl(term)))

    def term_sequences(self):
        R, n, x, y = map(self.atom, ("R", "n", "x", "y"))
        self.base = R

        def binary(operation):
            def value(k):
                return self.op(operation, R, self.ev(x, k), self.ev(y, k))

            def membership(k, hk):
                self.claim("SE3", n=k)
                self.claim("SE3", x=y, n=k)
                return self.need(self.member(value(k), self.car()))

            return value, membership

        def opposite():
            def value(k):
                return self.opp(self.ev(x, k))

            def membership(k, hk):
                self.claim("SE3", n=k)
                return self.need(self.member(value(k), self.car()))

            return value, membership

        for key, rule in (("SE6", binary("add")), ("SE7", binary("op")), ("SE8", opposite())):
            with self.proving(key):
                self.term_rule(*rule)
        for key, rule in (("SE9", binary("add")), ("SE10", binary("op")), ("SE11", opposite())):
            with self.proving(key):
                self.term_rule(*rule, argument=n)

    # ------------------------------------------------------------------
    # M1: graphs of binary operations defined by a condition
    # ------------------------------------------------------------------
    def binary_graphs(self):
        X, a, b, c, d, f, q, v, w, z = map(self.atom, ("X", "a", "b", "c", "d", "e", "q", "y", "w", "z"))
        e = f
        square = self.op("×", X, X)

        def phi(first, second, third):
            return self.op("φ³", first, second, third)

        condition = self.tmpl("(∃ a. ∃ b. (a ∈ X ∧ (b ∈ X ∧ (z = ⟨,⟩(a, b) ∧ φ³(a, b, w)))))")
        pair_graph = self.parse(STATEMENTS["BG1"][2])
        first_graph, graph = self.parts(pair_graph)
        pair_body = self.opened(first_graph, "q")
        graph_body = self.opened(graph, "q")

        def cond(z_term, w_term, first, second, *facts):
            goal = self.tmpl("(∃ a. ∃ b. (a ∈ X ∧ (b ∈ X ∧ (z = ⟨,⟩(a, b) ∧ φ³(a, b, w)))))",
                             z=z_term, w=w_term)
            return self.introduce(goal, (first, second), self.join(*facts))

        with self.proving("BG1") as (sx,):
            def forward(h):
                def at_z(z_, wz):
                    def at_w(w_, line):
                        mz, mw, given, equal = self.unpack(line, 4)

                        def at_a(a_, la):
                            def at_b(b_, lb):
                                ma, mb, pair_eq, holds = self.unpack(lb, 4)
                                renamed = self.rw(equal, pair_eq)
                                return self.introduce(graph_body, (a_, b_, w_),
                                                      self.join(ma, mb, mw, holds, renamed))
                            return self.choose(la, "b", at_b)

                        return self.choose(given, "a", at_a)

                    return self.choose(wz, "w", at_w)

                return self.choose(h, "z", at_z)

            def backward(h):
                def at_a(a_, la):
                    def at_b(b_, lb):
                        def at_c(c_, lc):
                            ma, mb, mc, holds, equal = self.unpack(lc, 5)
                            pair = self.ordered(a_, b_)
                            mz = self.pair_in_square(sx, X, ma, mb, a_, b_)
                            given = cond(pair, c_, a_, b_, ma, mb, self.refl(pair), holds)
                            return self.introduce(pair_body, (pair, c_), self.join(mz, mc, given, equal))
                        return self.choose(lb, "c", at_c)
                    return self.choose(la, "b", at_b)

                return self.choose(h, "a", at_a)

            self.same_comprehension("q", pair_body, graph_body, forward, backward)

        with self.proving("BG2") as (sx, total):
            members = self.named(10, sx, sx, X=X, Y=X)

            def at(mz):
                exists = self.iff_out(self.ui(members, z), mz)

                def at_a(a_, la):
                    def at_b(b_, lb):
                        ma, mb, z_eq = self.unpack(lb, 3)
                        only = self.apply(self.uis(total, a_, b_), ma, mb)
                        chosen = self.conj(self.member(c, X), phi(a_, b_, c))
                        some = self.cite("一意存在:存在", {"φ¹": (chosen, ("c",))}, args=(only,))

                        def at_c(c_, lc):
                            mc, holds = self.left(lc), self.right(lc)
                            given = cond(z, c_, a_, b_, ma, mb, z_eq, holds)
                            predicate = self.conj(self.member(w, X), condition)
                            candidate = self.assume(predicate)
                            mw, other = self.left(candidate), self.right(candidate)

                            def at_d(d_, ld):
                                def at_e(e_, le):
                                    md, me, other_eq, other_holds = self.unpack(le, 4)
                                    same = self.trans(self.sym(z_eq), other_eq)
                                    sets = [self.set_member(line) for line in (ma, mb, md, me)]
                                    match = self.cite(ZF[10], terms={"a": a_, "b": b_, "c": d_, "d": e_},
                                                      args=(*sets, same))
                                    moved = self.rw(other_holds, self.sym(self.left(match)),
                                                    self.sym(self.right(match)))
                                    return self.cite(
                                        "一意存在:一意性", {"φ¹": (chosen, ("c",))}, {"y": w, "t": c_},
                                        args=(only, self.pair(mw, moved), self.pair(mc, holds)))
                                return self.choose(ld, "e", at_e)

                            equal = self.choose(other, "d", at_d)
                            unique = self.gen(self.close(candidate, equal), "w")
                            return self.cite("一意存在:導入", {"φ¹": (predicate, ("w",))}, {"t": c_},
                                             args=(self.pair(mc, given), unique))

                        return self.choose(some, "c", at_c)

                    return self.choose(la, "b", at_b)

                return self.choose(exists, "a", at_a)

            self.under(("z",), (self.member(z, square),), at)

        props = {"φ²": (condition, ("z", "w"))}
        with self.proving("BG3") as (sx, total):
            squared = self.named(9, sx, sx, X=X, Y=X)
            unique = self.claim("BG2")
            mapped = self.cite(QUOTIENTS["MP1"][0], props, {"X": square, "Y": X},
                               args=(squared, sx, unique))
            self.rw(mapped, self.claim("BG1"))

        with self.proving("BG4") as (sx, total, ma, mb, mc, holds):
            squared = self.named(9, sx, sx, X=X, Y=X)
            unique = self.claim("BG2")
            pair = self.ordered(a, b)
            inside = self.pair_in_square(sx, X, ma, mb, a, b)
            given = cond(pair, c, a, b, ma, mb, self.refl(pair), holds)
            value = self.cite(QUOTIENTS["MP2"][0], props, {"X": square, "Y": X, "x": pair, "y": c},
                              args=(squared, sx, unique, inside, mc, given))
            self.rw(value, self.claim("BG1"))

    # ------------------------------------------------------------------
    # M1: the sequence ring
    # ------------------------------------------------------------------
    def in_sequences(self, term_line, term):
        """From IsMap(term) to term ∈ SEQ."""
        return self.iff_out(self.claim("SE2", x=term), term_line, True)

    def graph_props(self, operation):
        a, b, c = map(self.atom, "abc")
        value = self.tmpl(pointwise(operation, "a", "b"))
        return {"φ³": (self.eq(c, value), ("a", "b", "c"))}

    def sequence_ring(self):
        self.operation_graphs()
        self.ring_record()
        self.ring_elements()
        self.ring_identities()
        self.ring_structure()

    def operation_graphs(self):
        R, a, b, c, x, y = map(self.atom, ("R", "a", "b", "c", "x", "y"))
        self.base = R
        sequences = self.parse(SEQ)
        for key, operation, closure in (("SR1", "add", "SE6"), ("SR2", "op", "SE7")):
            with self.proving(key):
                def at(ma, mb):
                    self.iff_out(self.claim("SE2", x=a), ma)
                    self.iff_out(self.claim("SE2", x=b), mb)
                    value = self.tmpl(pointwise(operation, "a", "b"))
                    mapped = self.claim(closure, x=a, y=b)
                    member = self.in_sequences(mapped, value)
                    predicate = self.conj(self.member(c, sequences), self.eq(c, value))
                    candidate = self.assume(predicate)
                    unique = self.gen(self.close(candidate, self.right(candidate)), "c")
                    return self.cite("一意存在:導入", {"φ¹": (predicate, ("c",))}, {"t": value},
                                     args=(self.pair(member, self.refl(value)), unique))

                self.under(("a", "b"), (self.member(a, sequences), self.member(b, sequences)), at)
        for key, total, operation in (("SR3", "SR1", "add"), ("SR4", "SR2", "op")):
            with self.proving(key):
                self.claim("SE1")
                self.claim(total)
                self.claim("BG3", props=self.graph_props(operation), X=sequences)

    def record_sets(self):
        sequences = self.parse(SEQ)
        return (self.claim("SE1"), self.set_of_map(self.claim("SR3")),
                self.set_of_map(self.claim("SR4"))), (sequences, self.parse(ADD_GRAPH), self.parse(MUL_GRAPH))

    def ring_record(self):
        R = self.atom("R")
        SR = self.op("SeqRing", R)
        for key, rule, projection, index in (("SR5", "RS1", "Car", 0), ("SR6", "RS3", "AddOpr", 1),
                                             ("SR7", "RS2", "Opr", 2)):
            with self.proving(key):
                sets, terms = self.record_sets()
                value = terms[index]
                record = self.cite(self.ring_rule(rule), terms=dict(zip("Xam", terms)), args=sets)
                self.replace_equal(self.sym(self.definition("SeqRing", R)), record,
                                   lambda t: self.eq(self.op(projection, t), value))

    def ring_rule(self, key):
        from dem.db.seeds.public_rings_data import STATEMENTS as RINGS
        return RINGS[key][0]

    def ring_elements(self):
        R, c, n, x, y, z = map(self.atom, ("R", "c", "n", "x", "y", "z"))
        self.base = R
        SR = self.op("SeqRing", R)
        omega, sequences = self.atom("ω"), self.parse(SEQ)

        with self.proving("SR8") as (_, member):
            moved = self.rw(member, self.claim("SR5"))
            self.iff_out(self.claim("SE2"), moved)

        with self.proving("SR9") as (_, mapped):
            inside = self.iff_out(self.claim("SE2"), mapped, True)
            self.rw(inside, self.sym(self.claim("SR5")))

        for key, operation, graph_rule, total, symbol, projection in (
                ("SR10", "add", "SR6", "SR1", "add", "AddOpr"),
                ("SR11", "op", "SR7", "SR2", "op", "Opr")):
            with self.proving(key):
                for v in (x, y):
                    self.claim("SR8", x=v)
                value = self.tmpl(pointwise(operation, "x", "y"))
                mx = self.iff_out(self.claim("SE2", x=x), self.claim("SR8", x=x), True)
                my = self.iff_out(self.claim("SE2", x=y), self.claim("SR8", x=y), True)
                mapped = self.claim("SE6" if operation == "add" else "SE7")
                mz = self.in_sequences(mapped, value)
                self.claim("SE1")
                self.claim(total)
                evaluated = self.claim("BG4", props=self.graph_props(operation), X=sequences,
                                       a=x, b=y, c=value) if self.refl(value) is not None else None
                pair = self.ordered(x, y)
                unfolded = self.definition(symbol, SR, x, y)
                unfolded = self.trans(unfolded, self.cong(
                    self.claim(graph_rule), lambda t: self.ev(t, pair)))
                self.trans(unfolded, evaluated)

        for key, rule, value_rule, symbol in (("SR12", "SR10", "SE9", "add"), ("SR13", "SR11", "SE10", "op")):
            with self.proving(key):
                for v in (x, y):
                    self.claim("SR8", x=v)
                value = self.claim(value_rule)
                self.rw(value, self.sym(self.claim(rule)))

        for key, rule, closure, operation in (("SR14", "SR10", "SE6", "add"), ("SR15", "SR11", "SE7", "op")):
            with self.proving(key):
                for v in (x, y):
                    self.claim("SR8", x=v)
                value = self.tmpl(pointwise(operation, "x", "y"))
                self.claim(closure)
                member = self.claim("SR9", x=value)
                self.rw(member, self.sym(self.claim(rule)))

        with self.proving("SR16") as (_, mx, my, agree):
            for v in (x, y):
                self.claim("SR8", x=v)
            somega, scar = self.omega_set(), self.carrier_is_set(R)
            self.cite(QUOTIENTS["MP3"][0], terms={"X": omega, "Y": self.car(), "f": x, "g": y},
                      args=(somega, scar, self.claim("SR8", x=x), self.claim("SR8", x=y), agree))

        with self.proving("SR17"):
            self.claim("SE4")
            self.claim("SR9", x=self.constant(c))

    # Pointwise evaluation of expressions in the sequence ring.
    def in_ring(self, term):
        """term ∈ Car(SeqRing(R)), built from the closure theorems."""
        SR = self.op("SeqRing", self.base)
        goal = self.member(term, self.car(SR))
        line = self.known(goal)
        if line is not None:
            return line
        head = self.head(term)
        if head in ("add", "op"):
            _, left, right = self.parts(term)
            self.in_ring(left)
            self.in_ring(right)
            return self.claim("SR14" if head == "add" else "SR15", x=left, y=right)
        if head == "×":
            _, singleton = self.parts(term)
            value, = self.parts(singleton)
            return self.claim("SR17", c=value)
        return self.need(goal)

    def point(self, term, n):
        """(equality ev(term, n) = value or None, value) in the coefficient ring."""
        SR = self.op("SeqRing", self.base)
        head = self.head(term)
        if head in ("add", "op") and self.parts(term)[0] == SR:
            _, left, right = self.parts(term)
            self.in_ring(left)
            self.in_ring(right)
            line = self.claim("SR12" if head == "add" else "SR13", x=left, y=right, n=n)
            join = self.plus if head == "add" else self.times
            left_eq, left_value = self.point(left, n)
            right_eq, right_value = self.point(right, n)
            if left_eq is not None:
                line = self.trans(line, self.cong(left_eq, lambda t: join(t, self.ev(right, n))))
            if right_eq is not None:
                line = self.trans(line, self.cong(right_eq, lambda t: join(left_value, t)))
            return line, join(left_value, right_value)
        if head == "×":
            _, singleton = self.parts(term)
            value, = self.parts(singleton)
            return self.claim("SE5", c=value, n=n), value
        return None, self.ev(term, n)

    def extensional(self, left, right, variables, law):
        """left = right in SeqRing(R) because their values agree at every n."""
        n, omega = self.atom("n"), self.atom("ω")
        self.in_ring(left)
        self.in_ring(right)

        def at(_):
            for variable in variables:
                self.claim("SR8", x=variable)
                self.claim("SE3", x=variable, n=n)
            left_eq, left_value = self.point(left, n)
            right_eq, right_value = self.point(right, n)
            line = law(n)
            if line is None:
                line = self.refl(left_value)
            if left_eq is not None:
                line = self.trans(left_eq, line)
            if right_eq is not None:
                line = self.trans(line, self.sym(right_eq))
            return line

        self.under(("n",), (self.member(n, omega),), at)
        return self.claim("SR16", x=left, y=right)

    def ring_identities(self):
        R, x, y, z, n = map(self.atom, ("R", "x", "y", "z", "n"))
        self.base = R
        SR = self.op("SeqRing", R)
        use = self.use
        zero_seq, unit_seq = self.constant(self.nil()), self.constant(self.one())

        def seq_add(a, b):
            return self.plus(a, b, SR)

        def seq_mul(a, b):
            return self.times(a, b, SR)

        def value(v):
            return self.ev(v, n)

        xv, yv, zv = value(x), value(y), value(z)
        for key, left, right, variables, rule, arguments in (
            ("SR18", seq_add(seq_add(x, y), z), seq_add(x, seq_add(y, z)), (x, y, z), "R7", (xv, yv, zv)),
            ("SR19", seq_mul(seq_mul(x, y), z), seq_mul(x, seq_mul(y, z)), (x, y, z), "A8", (xv, yv, zv)),
            ("SR20", seq_add(x, y), seq_add(y, x), (x, y), "R8", (xv, yv)),
            ("SR21", seq_mul(x, y), seq_mul(y, x), (x, y), "CR2", (xv, yv)),
            ("SR22", seq_mul(x, seq_add(y, z)), seq_add(seq_mul(x, y), seq_mul(x, z)), (x, y, z),
             "R3", (xv, yv, zv)),
            ("SR23", seq_mul(seq_add(x, y), z), seq_add(seq_mul(x, z), seq_mul(y, z)), (x, y, z),
             "R4", (xv, yv, zv)),
        ):
            with self.proving(key):
                self.extensional(left, right, variables, lambda _: use(rule, *arguments))

        for key, combine, unit_value, left_rule, right_rule in (
                ("SR24", seq_add, self.nil(), "R11", "R10"),
                ("SR25", seq_mul, self.one(), "A14", "A15")):
            with self.proving(key):
                unit = self.constant(unit_value)
                first = self.extensional(combine(unit, x), x, (x,), lambda _: use(left_rule, xv))
                second = self.extensional(combine(x, unit), x, (x,), lambda _: use(right_rule, xv))
                self.pair(first, second)

        with self.proving("SR26"):
            opposite = self.tmpl(pointwise_neg("x"))
            self.claim("SR8")
            self.claim("SE8")
            member = self.claim("SR9", x=opposite)

            def law(first, second, rule):
                n_ = self.atom("n")
                self.in_ring(self.plus(first, second, SR))
                self.in_ring(zero_seq)

                def at(_):
                    self.claim("SR8", x=x)
                    self.claim("SE3", x=x, n=n_)
                    total = self.claim("SR12", x=first, y=second, n=n_)
                    total = self.rw(total, self.claim("SE11", n=n_))
                    total = self.trans(total, use(rule, xv))
                    return self.trans(total, self.sym(self.claim("SE5", c=self.nil(), n=n_)))

                self.under(("n",), (self.member(n_, self.atom("ω")),), at)
                return self.claim("SR16", x=self.plus(first, second, SR), y=zero_seq)

            self.pair(member, self.pair(law(x, opposite, "R13"), law(opposite, x, "R14")))

    def additive_reduct(self, structure):
        """Carrier set, Car(G) = Car(S) and the operation graph of the additive reduct."""
        carrier_set = self.carrier_is_set(structure)
        same = self.use("AD2", base=structure)
        value = self.named(33, f=structure, x=self.atom("ℓadd"))
        graph_set = self.replace_equal(
            self.sym(self.definition("AddOpr", structure)), value, self.isset)
        graph = self.algebra(2, carrier_set, graph_set,
                             X=self.car(structure), m=self.op("AddOpr", structure))
        return carrier_set, same, graph

    def reduct_value(self, structure, a, b):
        return self.use("AD1", a, b, base=structure)

    def ring_structure(self):
        R, x, y, z, g, n = map(self.atom, ("R", "x", "y", "z", "g", "n"))
        self.base = R
        SR = self.op("SeqRing", R)
        G = self.op("mag", self.car(SR), self.op("AddOpr", SR))
        zero_seq, unit_seq = self.constant(self.nil()), self.constant(self.one())
        CG = self.car(G)

        def as_sequences(same, *lines):
            return [self.rw(line, same) for line in lines]

        with self.proving("SR27"):
            carrier_set, same, graph = self.additive_reduct(SR)
            mapped = self.rw(self.claim("SR3"), self.sym(self.claim("SR6")), self.sym(self.claim("SR5")))
            add_graph = self.op("AddOpr", SR)
            mapped = self.replace_equal(self.sym(same), mapped, lambda t: self.op(
                "IsMap", add_graph, self.op("×", t, t), t))
            mapped = self.replace_equal(self.sym(graph), mapped, lambda t: self.op(
                "IsMap", t, self.op("×", CG, CG), CG))
            group_set = self.replace_equal(self.sym(same), carrier_set, self.isset)

            def associate(mx, my, mz):
                sx, sy, sz = as_sequences(same, mx, my, mz)
                xy, yz = self.op("op", G, x, y), self.op("op", G, y, z)
                left = self.trans(self.reduct_value(SR, xy, z), self.cong(
                    self.reduct_value(SR, x, y), lambda t: self.plus(t, z, SR)))
                right = self.trans(self.reduct_value(SR, x, yz), self.cong(
                    self.reduct_value(SR, y, z), lambda t: self.plus(x, t, SR)))
                return self.trans(self.trans(left, self.claim("SR18")), self.sym(right))

            law = self.under(("x", "y", "z"), tuple(self.member(v, CG) for v in (x, y, z)), associate)
            self.algebra(9, group_set, mapped, law, G=G)

        with self.proving("SR28"):
            carrier_set, same, _ = self.additive_reduct(SR)
            member = self.rw(self.claim("SR17", c=self.nil()), self.sym(same))

            def identity(mx):
                sx, = as_sequences(same, mx)
                first, second = self.unpack(self.claim("SR24"), 2)
                left = self.trans(self.reduct_value(SR, zero_seq, x), first)
                right = self.trans(self.reduct_value(SR, x, zero_seq), second)
                return self.pair(left, right)

            self.pair(member, self.under(("x",), (self.member(x, CG),), identity))

        def unit_of_reduct():
            member, law = self.unpack(self.claim("SR28"), 2)
            semigroup = self.claim("SR27")
            return semigroup, member, law, self.algebra(16, semigroup, member, law, G=G, u=zero_seq)

        with self.proving("SR29"):
            *_, unit = unit_of_reduct()
            self.trans(self.definition("zero", SR), unit)

        with self.proving("SR30"):
            carrier_set, same, _ = self.additive_reduct(SR)
            semigroup, member, law, unit = unit_of_reduct()
            monoid = self.algebra(17, semigroup, member, law, G=G, u=zero_seq)

            def invertible(mg):
                sg, = as_sequences(same, mg)
                opposite = self.tmpl(pointwise_neg("g"))
                facts = self.claim("SR26", x=g)
                negative, both = self.left(facts), self.right(facts)
                first, second = self.left(both), self.right(both)
                inside = self.rw(negative, self.sym(same))
                left = self.chain(self.reduct_value(SR, g, opposite), first, self.sym(unit))
                right = self.chain(self.reduct_value(SR, opposite, g), second, self.sym(unit))
                return self.lift(GROUPS, 3, S=G, g=g, h=opposite)

            inverses = self.under(("g",), (self.member(g, CG),), invertible)
            group = self.cite(GROUPS["invertible_intro"][0], terms={"G": G}, args=(monoid, inverses))

            def commute(mx, my):
                sx, sy = as_sequences(same, mx, my)
                return self.chain(self.reduct_value(SR, x, y), self.claim("SR20"),
                                  self.sym(self.reduct_value(SR, y, x)))

            law_commute = self.under(("x", "y"), (self.member(x, CG), self.member(y, CG)), commute)
            self.abelian("AG3", group, law_commute, G=G)

        with self.proving("SR31"):
            carrier_set = self.carrier_is_set(SR)
            mapped = self.rw(self.claim("SR4"), self.sym(self.claim("SR7")), self.sym(self.claim("SR5")))
            law = self.under(("x", "y", "z"), tuple(self.member(v, self.car(SR)) for v in (x, y, z)),
                             lambda *_: self.claim("SR19"))
            self.algebra(9, carrier_set, mapped, law, G=SR)

        with self.proving("SR32"):
            member = self.claim("SR17", c=self.one())
            law = self.under(("x",), (self.member(x, self.car(SR)),), lambda _: self.claim("SR25"))
            self.pair(member, law)

        def multiplicative():
            member, law = self.unpack(self.claim("SR32"), 2)
            return self.claim("SR31"), member, law

        with self.proving("SR33"):
            self.algebra(16, *multiplicative(), G=SR, u=unit_seq)

        with self.proving("SR34"):
            monoid = self.algebra(17, *multiplicative(), G=SR, u=unit_seq)
            group = self.claim("SR30")
            law = self.under(("x", "y", "z"), tuple(self.member(v, self.car(SR)) for v in (x, y, z)),
                             lambda *_: self.pair(self.claim("SR22"), self.claim("SR23")))
            self.lift_rings("R5", R=SR)

        with self.proving("SR35"):
            self.claim("SR34")
            self.under(("x", "y"), (self.member(x, self.car(SR)), self.member(y, self.car(SR))),
                       lambda *_: self.claim("SR21"))
            self.lift_rings("CR3", R=SR)

        with self.proving("SR36"):
            self.claim("SR34")
            opposite = self.tmpl(pointwise_neg("x"))
            facts = self.claim("SR26")
            member, both = self.left(facts), self.right(facts)
            self.trans(self.left(both), self.sym(self.claim("SR29")))
            self.use("R16", x, opposite, base=SR)

        with self.proving("SR37"):
            member = self.left(self.claim("SR26"))
            self.rw(member, self.sym(self.claim("SR36")))

        with self.proving("SR38"):
            self.claim("SR8")
            value = self.claim("SE11")
            self.rw(value, self.sym(self.claim("SR36")))

        S = self.atom("S")
        restricted = self.op("RingRes", R, S)
        with self.proving("RC1") as (commutative, subring):
            self.use("CR1")
            ring = self.lift(RESTRICTIONS, "RR5")
            carrier = self.lift(RESTRICTIONS, "RR1")

            def commute(mx, my):
                sx, sy = as_sequences(carrier, mx, my)
                self.lift(IDEALS, "SR5", x=x)
                self.lift(IDEALS, "SR5", x=y)
                first = self.lift(RESTRICTIONS, "RR3")
                second = self.lift(RESTRICTIONS, "RR3", x=y, y=x)
                return self.chain(first, self.use("CR2", x, y), self.sym(second))

            self.under(("x", "y"), (self.member(x, self.car(restricted)), self.member(y, self.car(restricted))),
                       commute)
            self.lift_rings("CR3", R=restricted)

    def lift_rings(self, key, **terms):
        from dem.db.seeds.public_rings_data import STATEMENTS as RINGS
        return self.lift(RINGS, key, **terms)

    # ------------------------------------------------------------------
    # Arithmetic of the coefficient ring
    # ------------------------------------------------------------------
    def coefficient_arithmetic(self):
        R, a, b, c, d, e, p, q, w, x, y, z, M, N = map(
            self.atom, ("R", "a", "b", "c", "d", "e", "p", "q", "w", "x", "y", "z", "M", "N"))
        self.base = R
        use, rw, claim = self.use, self.rw, self.claim
        add, neg, mul, sub, norm = self.plus, self.opp, self.times, self.minus, self.norm
        zero, unit, le = self.nil(), self.one(), self.leq

        with self.proving("OA1"):
            use("ORG4", x, p, y)
            use("ORG7", y, q, p)
            use("PS2", add(x, y), add(p, y), add(p, q))

        with self.proving("OA2"):
            first = use("R7", x, y, add(z, w))
            first = self.trans(first, self.cong(self.sym(use("R7", y, z, w)), lambda t: add(x, t)))
            first = self.trans(first, self.cong(use("R8", y, z), lambda t: add(x, add(t, w))))
            first = self.trans(first, self.cong(use("R7", z, y, w), lambda t: add(x, t)))
            self.trans(first, self.sym(use("R7", x, z, add(y, w))))

        with self.proving("OA3"):
            total = claim("OA2", x=a, y=b, z=neg(a), w=neg(b))
            total = self.trans(total, self.cong(use("R13", a), lambda t: add(t, add(b, neg(b)))))
            total = self.trans(total, self.cong(use("R13", b), lambda t: add(zero, t)))
            total = self.trans(total, use("R10", zero))
            use("R16", add(a, b), add(neg(a), neg(b)))

        with self.proving("OA4"):
            first = self.cong(claim("OA3", a=a, b=b), lambda t: add(add(x, y), t))
            self.trans(first, claim("OA2", x=x, y=y, z=neg(a), w=neg(b)))

        with self.proving("OA5"):
            line = use("R7", a, neg(b), add(b, neg(c)))
            line = self.trans(line, self.cong(self.sym(use("R7", neg(b), b, neg(c))), lambda t: add(a, t)))
            line = self.trans(line, self.cong(use("R14", b), lambda t: add(a, add(t, neg(c)))))
            self.trans(line, self.cong(use("R11", neg(c)), lambda t: add(a, t)))

        with self.proving("OA6"):
            line = use("R7", a, neg(b), b)
            line = self.trans(line, self.cong(use("R14", b), lambda t: add(a, t)))
            self.trans(line, use("R10", a))

        with self.proving("OA7") as (*_, equal):
            line = self.sym(claim("OA6"))
            line = self.trans(line, self.cong(equal, lambda t: add(t, b)))
            self.trans(line, use("R11", b))

        with self.proving("OA8"):
            first = use("R3", x, y, neg(b))
            first = self.trans(first, self.cong(use("R21", x, b), lambda t: add(mul(x, y), t)))
            second = use("R4", x, neg(a), b)
            second = self.trans(second, self.cong(use("R20", a, b), lambda t: add(mul(x, b), t)))
            left, right = mul(x, sub(y, b)), mul(sub(x, a), b)
            line = self.cong(first, lambda t: add(t, right))
            line = self.trans(line, self.cong(second, lambda t: add(sub(mul(x, y), mul(x, b)), t)))
            line = self.trans(line, claim("OA5", a=mul(x, y), b=mul(x, b), c=mul(a, b)))
            self.sym(line)

        with self.proving("OA9"):
            opposite = claim("OA3", a=a, b=neg(b))
            opposite = self.trans(opposite, self.cong(use("R17", b), lambda t: add(neg(a), t)))
            opposite = self.trans(opposite, use("R8", neg(a), b))
            line = self.cong(self.sym(opposite), norm)
            self.sym(self.trans(line, use("AB6", sub(a, b))))

        with self.proving("OA10"):
            ab, bc = sub(a, b), sub(b, c)
            line = use("AB9", ab, bc)
            line = rw(line, claim("OA5"))
            claim("OA1", x=norm(ab), y=norm(bc), p=p, q=q)
            use("PS2", norm(sub(a, c)), add(norm(ab), norm(bc)), add(p, q))

        with self.proving("OA11") as (*_, positive, ordered):
            difference = self.iff_out(use("ORG9", a, b), ordered)
            product = use("ORG11", c, sub(b, a))
            product = rw(product, use("R3", c, b, neg(a)))
            product = rw(product, use("R21", c, a))
            left = self.iff_out(use("ORG9", mul(c, a), mul(c, b)), product, True)
            right = rw(left, use("CR2", c, a), use("CR2", c, b))
            self.pair(left, right)

        with self.proving("OA12") as (*_, mx, my, mp, mq, first, second):
            nx, ny = norm(x), norm(y)
            px, py = use("AB4", x), use("AB4", y)
            use("PS2", zero, nx, p)
            use("PS2", zero, ny, q)
            one_side = self.right(claim("OA11", a=nx, b=p, c=ny))
            other_side = self.left(claim("OA11", a=ny, b=q, c=p))
            line = use("PS2", mul(nx, ny), mul(p, ny), mul(p, q))
            rw(line, self.sym(use("AB8", x, y)))

        with self.proving("OA13") as (*_, bx, bb, bxa, byb):
            yb, xa = sub(y, b), sub(x, a)
            first, second = mul(x, yb), mul(xa, b)
            split = claim("OA8")
            triangle = use("AB9", first, second)
            one_side = claim("OA12", x=x, y=yb, p=M, q=d)
            other_side = claim("OA12", x=xa, y=b, p=d, q=M)
            other_side = rw(other_side, use("CR2", d, M))
            total = claim("OA1", x=norm(first), y=norm(second), p=mul(M, d), q=mul(M, d))
            line = use("PS2", norm(add(first, second)), add(norm(first), norm(second)),
                       add(mul(M, d), mul(M, d)))
            rw(line, self.sym(split))

        with self.proving("OA14") as (_, me, positive):
            two = add(unit, unit)
            half = self.op("inv", R, two)
            use("OF2")
            two_positive = use("ORG18")
            nonzero = self.opposite(self.unequal(two_positive))
            half_positive = use("OF4", two)
            use("FD7", two)
            value = mul(e, half)
            product = use("ORG5", e, half)
            total = self.sym(use("R4", e, e, half))
            total = self.trans(total, use("OFa", e))
            self.witness(self.goal, value, self.join(self.mem(value), product, total))

        with self.proving("OA15") as (_, mM, me, positive_M, positive_e):
            use("OF2")
            halved = claim("OA14")

            def derive(h, line):
                mh, positive_h, total = self.unpack(line, 3)
                nonzero = self.opposite(self.unequal(positive_M))
                inverse = self.op("inv", R, M)
                use("OF4", M)
                use("FD7", M)
                value = mul(inverse, h)
                product = use("ORG5", inverse, h)
                scaled = self.sym(use("A8", M, inverse, h))
                scaled = self.trans(scaled, self.cong(self.left(use("FD8", M)), lambda t: mul(t, h)))
                scaled = self.trans(scaled, use("A14", h))
                both = rw(total, self.sym(scaled))
                return self.witness(self.goal, value, self.join(self.mem(value), product, both))

            self.choose(halved, "c", derive)

        with self.proving("OA16") as (_, mc, law):
            use("OF1")

            def refute(not_below):
                positive = self.iff_out(use("LO4", c, zero), not_below)
                halved = claim("OA14", e=c)

                def derive(h, line):
                    mh, positive_h, total = self.unpack(line, 3)
                    below = self.mp(self.mp(self.ui(law, h), mh), positive_h)
                    smaller = use("ORG8", zero, h, h)
                    smaller = rw(smaller, use("R11", h))
                    smaller = rw(smaller, total)
                    return self.not_out(use("LT3", h, c), below)

                return self.choose(halved, "d", derive)

            self.by_contradiction(le(c, zero), refute)

        k, n = self.atom("k"), self.atom("n")
        ordn = self.atom("ordN")
        with self.proving("NB1") as (mN, mM):
            car_eq = self.natural_order()
            first, second = self.in_order(mN, car_eq), self.in_order(mM, car_eq)
            largest = self.op("max", ordn, N, M)
            inside = use("MX3", N, M, base=ordn)
            above = use("MX4", N, M, base=ordn)
            left, right = self.left(above), self.right(above)
            natural = self.rw(inside, car_eq)

            def later(mn, after):
                here = self.in_order(mn, car_eq)
                return self.pair(use("PS2", N, largest, n, base=ordn), use("PS2", M, largest, n, base=ordn))

            law = self.under(("n",), (self.member(n, self.atom("ω")), le(largest, n, ordn)), later)
            self.witness(self.goal, largest, self.pair(natural, law))

    # ------------------------------------------------------------------
    # M2: limits
    # ------------------------------------------------------------------
    def limit_formula(self, x, a, e):
        return self.tmpl(limit_tail("x", "a", "e"), x=x, a=a, e=e, R=self.base)

    def cauchy_formula(self, x, e):
        return self.tmpl(cauchy_tail("x", "e"), x=x, e=e, R=self.base)

    def limit_basics(self):
        R, a, e, x = map(self.atom, ("R", "a", "e", "x"))
        self.base = R

        def unfolded(line):
            return self.iff_out(self.definition("IsSeqLimit", x, a, R), line)

        with self.proving("LM1") as (limit,):
            body = unfolded(limit)
            self.pair(self.left(body), self.left(self.right(body)))

        with self.proving("LM2") as (limit, me, positive):
            law = self.right(self.right(unfolded(limit)))
            self.mp(self.mp(self.ui(law, e), me), positive)

        with self.proving("LM3") as (mapped, ma, law):
            self.iff_out(self.definition("IsSeqLimit", x, a, R), self.join(mapped, ma, law), True)

        with self.proving("CS1") as (cauchy,):
            self.left(self.iff_out(self.definition("IsCauchySeq", x, R), cauchy))

        with self.proving("CS2") as (cauchy, me, positive):
            law = self.right(self.iff_out(self.definition("IsCauchySeq", x, R), cauchy))
            self.mp(self.mp(self.ui(law, e), me), positive)

        with self.proving("CS3") as (mapped, law):
            self.iff_out(self.definition("IsCauchySeq", x, R), self.pair(mapped, law), True)

    def limit_parts(self, x, a):
        """(IsMap(x), a ∈ Car(R)) from a limit that is already known."""
        parts = self.claim("LM1", x=x, a=a)
        return self.left(parts), self.right(parts)

    def halve(self, e, derive, name="d"):
        return self.choose(self.claim("OA14", e=e), name,
                           lambda d, line: derive(d, *self.unpack(line, 3)))

    def later(self, first, second, derive):
        """Choose k beyond both thresholds; derive(k, k ∈ ω, law)."""
        return self.choose(self.claim("NB1", N=first, M=second), "k",
                           lambda k, line: derive(k, self.left(line), self.right(line)))

    def beyond(self, law, mn, after):
        """Instantiate a threshold law ∀ n. (n ∈ ω → (N ≤ n → ...))."""
        n = self.parts(self.tokens(mn))[0]
        return self.mp(self.mp(self.ui(law, n), mn), after)

    def pair_beyond(self, law, n, m, mn, mm, after_n, after_m):
        line = self.uis(law, n, m)
        return self.apply(line, mn, mm, after_n, after_m)

    def eventually(self, x, a, e, bound, natural, derive, variables=("n",)):
        """∃ N. (...) for a limit tail, witnessed by the given natural number."""
        n, omega, ordn = self.atom("n"), self.atom("ω"), self.atom("ordN")
        law = self.under(("n",), (self.member(n, omega), self.leq(bound, n, ordn)),
                         lambda mn, after: derive(n, mn, after))
        return self.witness(self.limit_formula(x, a, e), bound, self.pair(natural, law))

    def eventually_cauchy(self, x, e, bound, natural, derive):
        n, m, omega, ordn = self.atom("n"), self.atom("m"), self.atom("ω"), self.atom("ordN")
        guards = (self.member(n, omega), self.member(m, omega),
                  self.leq(bound, n, ordn), self.leq(bound, m, ordn))
        law = self.under(("n", "m"), guards, lambda *lines: derive(n, m, *lines))
        return self.witness(self.cauchy_formula(x, e), bound, self.pair(natural, law))

    def negated_distance(self, u, v):
        """abs((-u) - (-v)) = abs(u - v)."""
        line = self.sym(self.claim("OA3", a=u, b=self.opp(v)))
        return self.trans(self.cong(line, self.norm), self.use("AB6", self.minus(u, v)))

    def limit_laws(self):
        R, a, b, c, e, x, y, n, m, k, N, M = map(
            self.atom, ("R", "a", "b", "c", "e", "x", "y", "n", "m", "k", "N", "M"))
        self.base = R
        use, rw, claim = self.use, self.rw, self.claim
        add, neg, sub, norm, le = self.plus, self.opp, self.minus, self.norm, self.leq
        zero = self.nil()
        SR, omega, ordn = self.op("SeqRing", R), self.atom("ω"), self.atom("ordN")

        with self.proving("LM4"):
            use("OF1")
            mx, ma = self.limit_parts(x, a)
            _, mb = self.limit_parts(x, b)
            car_eq = self.natural_order()
            gap = norm(sub(a, b))

            def close_enough(e_):
                def with_half(d, md, pd, total):
                    def with_first(N_, mN, first):
                        def with_second(M_, mM, second):
                            def at(k_, mk, both):
                                reflexive = use("PS1", k_, base=ordn) if self.in_order(mk, car_eq) is not None else None
                                pair = self.beyond(both, mk, reflexive)
                                value = claim("SE3", n=k_)
                                near_a = self.beyond(first, mk, self.left(pair))
                                near_b = self.beyond(second, mk, self.right(pair))
                                xk = self.ev(x, k_)
                                near_a = rw(near_a, claim("OA9", a=xk, b=a))
                                line = claim("OA10", a=a, b=xk, c=b, p=d, q=d)
                                return rw(line, total)

                            return self.later(N_, M_, at)

                        return self.threshold(claim("LM2", a=b, e=d), "M", with_second)

                    return self.threshold(claim("LM2", e=d), "N", with_first)

                return self.halve(e_, with_half)

            self.every_positive(close_enough)
            small = claim("OA16", c=gap)
            use("AB4", sub(a, b))
            vanishes = use("PS3", gap, zero)
            difference = self.iff_out(use("AB5", sub(a, b)), vanishes)
            claim("OA7")

        with self.proving("LM5"):
            mapped = claim("SE4")
            start = self.atom("0")
            natural = self.lift(NATURALS, 7)
            constant = self.constant(c)

            def close_enough(e_):
                positive = self.weaken(self.need(self.gt0(e_)))

                def at(n_, mn, after):
                    value = claim("SE5", n=n_)
                    vanishes = self.iff_out(use("AB5", zero), self.refl(zero), True)
                    distance = self.cong(value, lambda t: norm(sub(t, c)))
                    distance = self.trans(distance, self.cong(use("R13", c), norm))
                    distance = self.trans(distance, vanishes)
                    return rw(positive, self.sym(distance))

                return self.eventually(constant, c, e_, start, natural, at)

            self.every_positive(close_enough)
            claim("LM3", x=constant, a=c)

        with self.proving("LM6"):
            use("OF1")
            mx, ma = self.limit_parts(x, a)
            my, mb = self.limit_parts(y, b)
            total_seq = add(x, y, SR)
            claim("SR9")
            claim("SR9", x=y)
            claim("SR14")
            mapped = claim("SR8", x=total_seq)
            target = add(a, b)

            def close_enough(e_):
                def with_half(d, md, pd, total):
                    def with_first(N_, mN, first):
                        def with_second(M_, mM, second):
                            def at_k(k_, mk, both):
                                def at(n_, mn, after):
                                    pair = self.beyond(both, mn, after)
                                    dx = self.beyond(first, mn, self.left(pair))
                                    dy = self.beyond(second, mn, self.right(pair))
                                    claim("SE3", n=n_)
                                    claim("SE3", x=y, n=n_)
                                    xn, yn = self.ev(x, n_), self.ev(y, n_)
                                    left, right = sub(xn, a), sub(yn, b)
                                    triangle = use("AB9", left, right)
                                    claim("OA1", x=norm(left), y=norm(right), p=d, q=d)
                                    line = use("PS2", norm(add(left, right)),
                                               add(norm(left), norm(right)), add(d, d))
                                    line = rw(line, self.sym(claim("OA4", x=xn, y=yn, a=a, b=b)))
                                    line = rw(line, total)
                                    return rw(line, self.sym(claim("SR12", n=n_)))

                                return self.eventually(total_seq, target, e_, k_, mk, at)

                            return self.later(N_, M_, at_k)

                        return self.threshold(claim("LM2", x=y, a=b, e=d), "M", with_second)

                    return self.threshold(claim("LM2", e=d), "N", with_first)

                return self.halve(e_, with_half)

            self.every_positive(close_enough)
            claim("LM3", x=total_seq, a=target)

        with self.proving("LM7"):
            mx, ma = self.limit_parts(x, a)
            use("CR1")
            claim("SR9")
            opposite = neg(x, SR)
            claim("SR37")
            mapped = claim("SR8", x=opposite)

            def close_enough(e_):
                def with_bound(N_, mN, first):
                    def at(n_, mn, after):
                        dx = self.beyond(first, mn, after)
                        claim("SE3", n=n_)
                        line = rw(dx, self.sym(self.negated_distance(self.ev(x, n_), a)))
                        return rw(line, self.sym(claim("SR38", n=n_)))

                    return self.eventually(opposite, neg(a), e_, N_, mN, at)

                return self.threshold(claim("LM2", e=e_), "N", with_bound)

            self.every_positive(close_enough)
            claim("LM3", x=opposite, a=neg(a))

        with self.proving("LM8"):
            use("OF1")
            claim("LM7", x=y, a=b)
            claim("LM6", y=neg(y, SR), b=neg(b))

        with self.proving("LM10"):
            use("OF1")
            mapped, ma = self.limit_parts(x, a)

            def close_enough(e_):
                def with_half(d, md, pd, total):
                    def with_bound(N_, mN, first):
                        def at(n_, m_, mn, mm, after_n, after_m):
                            dn = self.beyond(first, mn, after_n)
                            dm = self.beyond(first, mm, after_m)
                            claim("SE3", n=n_)
                            claim("SE3", n=m_)
                            xn, xm = self.ev(x, n_), self.ev(x, m_)
                            dm = rw(dm, claim("OA9", a=xm, b=a))
                            line = claim("OA10", a=xn, b=a, c=xm, p=d, q=d)
                            return rw(line, total)

                        return self.eventually_cauchy(x, e_, N_, mN, at)

                    return self.threshold(claim("LM2", e=d), "N", with_bound)

                return self.halve(e_, with_half)

            self.every_positive(close_enough)
            claim("CS3")

        with self.proving("LM9") as (*_, below):
            use("OF1")
            mx, ma = self.limit_parts(x, a)
            my, mb = self.limit_parts(y, b)
            car_eq = self.natural_order()
            gap = sub(a, b)

            def close_enough(e_):
                def with_half(d, md, pd, total):
                    def with_first(N_, mN, first):
                        def with_second(M_, mM, second):
                            def at(k_, mk, both):
                                reflexive = use("PS1", k_, base=ordn) if self.in_order(mk, car_eq) is not None else None
                                pair = self.beyond(both, mk, reflexive)
                                dx = self.beyond(first, mk, self.left(pair))
                                dy = self.beyond(second, mk, self.right(pair))
                                claim("SE3", n=k_)
                                claim("SE3", x=y, n=k_)
                                xk, yk = self.ev(x, k_), self.ev(y, k_)
                                first_gap, middle, last_gap = sub(a, xk), sub(xk, yk), sub(yk, b)
                                dx = rw(dx, claim("OA9", a=xk, b=a))
                                upper = self.right(use("AB7", first_gap))
                                use("PS2", first_gap, norm(first_gap), d)
                                ordered = self.mp(self.ui(below, k_), mk)
                                shifted = use("ORG4", xk, yk, neg(yk))
                                shifted = rw(shifted, use("R13", yk))
                                upper = self.right(use("AB7", last_gap))
                                use("PS2", last_gap, norm(last_gap), d)
                                line = claim("OA1", x=first_gap, y=middle, p=d, q=zero)
                                line = rw(line, claim("OA5", a=a, b=xk, c=yk))
                                line = rw(line, use("R10", d))
                                line = claim("OA1", x=sub(a, yk), y=last_gap, p=d, q=d)
                                line = rw(line, claim("OA5", a=a, b=yk, c=b))
                                return rw(line, total)

                            return self.later(N_, M_, at)

                        return self.threshold(claim("LM2", x=y, a=b, e=d), "M", with_second)

                    return self.threshold(claim("LM2", e=d), "N", with_first)

                return self.halve(e_, with_half)

            self.every_positive(close_enough)
            small = claim("OA16", c=gap)
            line = use("ORG4", gap, zero, b)
            line = rw(line, claim("OA6"))
            rw(line, use("R11", b))

    # ------------------------------------------------------------------
    # M2: boundedness of Cauchy sequences
    # ------------------------------------------------------------------
    def cauchy_bounds(self):
        R, a, b, e, x, y, n, m, k, N, M, j, z = map(
            self.atom, ("R", "a", "b", "e", "x", "y", "n", "m", "k", "N", "M", "j", "z"))
        self.base = R
        use, rw, claim = self.use, self.rw, self.claim
        add, sub, norm, le = self.plus, self.minus, self.norm, self.leq
        zero, unit = self.nil(), self.one()
        omega, ordn = self.atom("ω"), self.atom("ordN")
        start = self.atom("0")

        def below(set_term):
            return self.tmpl("(∃ M. (M ∈ Car(R) ∧ (∀ n. (n ∈ z → le(R, abs(R, ev(x, n)), M)))))", z=set_term)

        def bounded(set_term, bound, member, derive):
            law = self.under(("m",), (self.member(m, set_term),), lambda h: derive(m, h))
            return self.witness(below(set_term), bound, self.pair(member, law))

        with self.proving("CS4") as (_, mapped, mk):
            property_ = (below(z), ("z",))

            empty = self.definition("0")

            def nothing(n_, h):
                moved = self.rw(h, empty)
                no = self.ui(self.cite(ZF[12]), n_)
                return self.absurd(self.not_out(no, moved), le(norm(self.ev(x, n_)), zero))

            base = bounded(start, zero, self.mem(zero), nothing)

            mn = self.assume(self.member(n, omega))
            hypothesis = self.assume(below(n))
            successor = self.op("succ", n)

            def extend(M_, line):
                mM, previous = self.left(line), self.right(line)
                claim("SE3", n=n)
                last = norm(self.ev(x, n))
                self.need(self.member(last, self.car()))
                largest = self.op("max", R, M_, last)
                inside = use("MX3", M_, last)
                above = use("MX4", M_, last)
                left, right = self.left(above), self.right(above)
                is_set = self.lift(NATURALS, 9, n=n)
                members = self.lift(NATURALS, 2, a=n)
                included = self.lift(NATURALS, 16, n=n)

                def at(m_, h):
                    choice = self.iff_out(self.ui(members, m_), h)

                    def old(inside_n):
                        natural = self.subset_at(included, m_, inside_n)
                        claim("SE3", n=m_)
                        self.mp(self.ui(previous, m_), inside_n)
                        return use("PS2", norm(self.ev(x, m_)), M_, largest)

                    def new(equal):
                        return self.replace_equal(self.sym(equal), right,
                                                  lambda t: le(norm(self.ev(x, t)), largest))

                    return self.split(choice, old, new)

                return bounded(successor, largest, inside, at)

            grown = self.choose(hypothesis, "M", extend)
            step = self.gen(self.close(mn, self.close(hypothesis, grown)), "n")
            everywhere = self.lift(NATURALS, 10, props={"φ¹": property_}) if False else self.cite(
                NATURALS[10][0], props={"φ¹": property_}, args=(base, step))
            self.mp(self.ui(everywhere, k), mk)

        with self.proving("CS5") as (_, cauchy):
            mapped = claim("CS1")
            positive_one = use("ORG13")
            car_eq = self.natural_order()

            def with_threshold(N_, mN, close_law):
                prefix = claim("CS4", k=N_)

                def with_prefix(M_, line):
                    mM, early = self.left(line), self.right(line)
                    claim("SE3", n=N_)
                    pivot = norm(self.ev(x, N_))
                    self.need(self.member(pivot, self.car()))
                    top = add(pivot, unit)
                    largest = self.op("max", R, M_, top)
                    inside = use("MX3", M_, top)
                    above = use("MX4", M_, top)
                    left, right = self.left(above), self.right(above)
                    nonneg = use("AB4", self.ev(x, N_))
                    one_below = use("ORG4", zero, pivot, unit)
                    one_below = rw(one_below, use("R11", unit))
                    use("PS2", unit, top, largest)
                    positive = use("LT5", zero, unit, largest)
                    order_N = self.in_order(mN, car_eq)
                    reflexive = use("PS1", N_, base=ordn)

                    def at(mn):
                        value = claim("SE3", n=n)
                        order_n = self.in_order(mn, car_eq)
                        here = self.ev(x, n)
                        target = le(norm(here), largest)

                        def tail(after):
                            near = self.pair_beyond(close_law, n, N_, mn, mN, after, reflexive)
                            gap = sub(here, self.ev(x, N_))
                            triangle = use("AB9", gap, self.ev(x, N_))
                            triangle = rw(triangle, claim("OA6", a=here, b=self.ev(x, N_)))
                            summed = use("ORG4", norm(gap), unit, pivot)
                            summed = rw(summed, use("R8", unit, pivot))
                            use("PS2", norm(here), add(norm(gap), pivot), top)
                            return use("PS2", norm(here), top, largest)

                        def head(after):
                            rule = self.lift(INTEGER_STATEMENTS, "NO4", n=n, m=N_)
                            options = self.iff_out(rule, after)

                            def inside_prefix(h):
                                self.mp(self.ui(early, n), h)
                                return use("PS2", norm(here), M_, largest)

                            def at_pivot(equal):
                                after_N = self.replace_equal(self.sym(equal), reflexive,
                                                             lambda t: le(N_, t, ordn))
                                return tail(after_N)

                            return self.split(options, inside_prefix, at_pivot)

                        compare = use("LO2", N_, n, base=ordn)
                        return self.split(compare, tail, head)

                    law = self.under(("n",), (self.member(n, omega),), at)
                    return self.witness(self.goal, largest, self.join(inside, positive, law))

                return self.choose(prefix, "M", with_prefix)

            self.threshold(claim("CS2", e=unit), "N", with_threshold)

    # ------------------------------------------------------------------
    # M2: Cauchy sequences are closed under the ring operations
    # ------------------------------------------------------------------
    def bound_parts(self, x, name, derive):
        return self.choose(self.claim("CS5", x=x), name,
                           lambda bound, line: derive(bound, *self.unpack(line, 3)))

    def cauchy_closure(self):
        R, a, b, c, e, x, y, n, m, k, N, M, j, u = map(
            self.atom, ("R", "a", "b", "c", "e", "x", "y", "n", "m", "k", "N", "M", "j", "u"))
        self.base = R
        use, rw, claim = self.use, self.rw, self.claim
        add, neg, sub, norm, le, mul = self.plus, self.opp, self.minus, self.norm, self.leq, self.times
        zero = self.nil()
        SR, omega, ordn = self.op("SeqRing", R), self.atom("ω"), self.atom("ordN")
        cauchy_set = self.parse(CAU)

        def as_member(sequence):
            mapped = claim("CS1", x=sequence)
            return claim("SR9", x=sequence)

        with self.proving("CS6"):
            use("OF1")
            claim("LM5")
            claim("LM10", x=self.constant(c), a=c)

        with self.proving("CS7"):
            use("OF1")
            as_member(x)
            as_member(y)
            total_seq = add(x, y, SR)
            claim("SR14")
            mapped = claim("SR8", x=total_seq)

            def close_enough(e_):
                def with_half(d, md, pd, total):
                    def with_first(N_, mN, first):
                        def with_second(M_, mM, second):
                            def at_k(k_, mk, both):
                                def at(n_, m_, mn, mm, after_n, after_m):
                                    bn = self.beyond(both, mn, after_n)
                                    bm = self.beyond(both, mm, after_m)
                                    dx = self.pair_beyond(first, n_, m_, mn, mm, self.left(bn), self.left(bm))
                                    dy = self.pair_beyond(second, n_, m_, mn, mm, self.right(bn), self.right(bm))
                                    for s, i in ((x, n_), (x, m_), (y, n_), (y, m_)):
                                        claim("SE3", x=s, n=i)
                                    xn, xm = self.ev(x, n_), self.ev(x, m_)
                                    yn, ym = self.ev(y, n_), self.ev(y, m_)
                                    left, right = sub(xn, xm), sub(yn, ym)
                                    triangle = use("AB9", left, right)
                                    claim("OA1", x=norm(left), y=norm(right), p=d, q=d)
                                    line = use("PS2", norm(add(left, right)),
                                               add(norm(left), norm(right)), add(d, d))
                                    line = rw(line, self.sym(claim("OA4", x=xn, y=yn, a=xm, b=ym)))
                                    line = rw(line, total)
                                    line = rw(line, self.sym(claim("SR12", n=n_)))
                                    return rw(line, self.sym(claim("SR12", n=m_)))

                                return self.eventually_cauchy(total_seq, e_, k_, mk, at)

                            return self.later(N_, M_, at_k)

                        return self.threshold(claim("CS2", x=y, e=d), "M", with_second)

                    return self.threshold(claim("CS2", e=d), "N", with_first)

                return self.halve(e_, with_half)

            self.every_positive(close_enough)
            claim("CS3", x=total_seq)

        with self.proving("CS8"):
            use("CR1")
            as_member(x)
            opposite = neg(x, SR)
            claim("SR37")
            mapped = claim("SR8", x=opposite)

            def close_enough(e_):
                def with_bound(N_, mN, first):
                    def at(n_, m_, mn, mm, after_n, after_m):
                        near = self.pair_beyond(first, n_, m_, mn, mm, after_n, after_m)
                        claim("SE3", n=n_)
                        claim("SE3", n=m_)
                        same = self.negated_distance(self.ev(x, n_), self.ev(x, m_))
                        line = rw(near, self.sym(same))
                        line = rw(line, self.sym(claim("SR38", n=n_)))
                        return rw(line, self.sym(claim("SR38", n=m_)))

                    return self.eventually_cauchy(opposite, e_, N_, mN, at)

                return self.threshold(claim("CS2", e=e_), "N", with_bound)

            self.every_positive(close_enough)
            claim("CS3", x=opposite)

        with self.proving("CS9"):
            use("OF1")
            as_member(x)
            as_member(y)
            product_seq = mul(x, y, SR)
            claim("SR15")
            mapped = claim("SR8", x=product_seq)

            def with_x(M_, mM, positive_M, bound_x):
                def with_y(j_, mj, positive_j, bound_y):
                    top = self.op("max", R, M_, j_)
                    inside = use("MX3", M_, j_)
                    above = use("MX4", M_, j_)
                    left, right = self.left(above), self.right(above)
                    positive = use("LT5", zero, M_, top)

                    def close_enough(e_):
                        scaled = claim("OA15", M=top, e=e_)

                        def with_small(d, line):
                            md, pd, total = self.unpack(line, 3)

                            def with_first(N_, mN, first):
                                def with_second(i_, mi, second):
                                    def at_k(k_, mk, both):
                                        def at(n_, m_, mn, mm, after_n, after_m):
                                            bn = self.beyond(both, mn, after_n)
                                            bm = self.beyond(both, mm, after_m)
                                            dx = self.pair_beyond(first, n_, m_, mn, mm,
                                                                  self.left(bn), self.left(bm))
                                            dy = self.pair_beyond(second, n_, m_, mn, mm,
                                                                  self.right(bn), self.right(bm))
                                            for s, i in ((x, n_), (x, m_), (y, n_), (y, m_)):
                                                claim("SE3", x=s, n=i)
                                            xn, xm = self.ev(x, n_), self.ev(x, m_)
                                            yn, ym = self.ev(y, n_), self.ev(y, m_)
                                            self.mp(self.ui(bound_x, n_), mn)
                                            use("PS2", norm(xn), M_, top)
                                            self.mp(self.ui(bound_y, m_), mm)
                                            use("PS2", norm(ym), j_, top)
                                            estimate = claim("OA13", x=xn, y=yn, a=xm, b=ym, M=top, d=d)
                                            estimate = rw(estimate, total)
                                            estimate = rw(estimate, self.sym(claim("SR13", n=n_)))
                                            return rw(estimate, self.sym(claim("SR13", n=m_)))

                                        return self.eventually_cauchy(product_seq, e_, k_, mk, at)

                                    return self.later(N_, i_, at_k)

                                return self.threshold(claim("CS2", x=y, e=d), "i", with_second)

                            return self.threshold(claim("CS2", e=d), "N", with_first)

                        return self.choose(scaled, "d", with_small)

                    self.every_positive(close_enough)
                    return claim("CS3", x=product_seq)

                return self.bound_parts(y, "j", with_y)

            self.bound_parts(x, "M", with_x)

        with self.proving("CS10"):
            self.cauchy_set_is_set()

        with self.proving("CS11"):
            sethood = claim("CS10")
            rule = self.criterion(sethood, x)

            def backward(h):
                mapped = claim("CS1")
                return self.iff_out(rule, self.pair(self.element(self.set_of_map(mapped)), h), True)

            self.both(lambda h: self.right(self.iff_out(rule, h)), backward)

        with self.proving("LM11"):
            use("OF1")
            mx, ma = self.limit_parts(x, a)
            my, mb = self.limit_parts(y, b)
            claim("LM10")
            claim("SR9")
            claim("SR9", x=y)
            product_seq = mul(x, y, SR)
            target = mul(a, b)
            claim("SR15")
            mapped = claim("SR8", x=product_seq)
            size_b = norm(b)
            self.need(self.member(size_b, self.car()))

            def with_bound(M_, mM, positive_M, bound_x):
                top = self.op("max", R, M_, size_b)
                inside = use("MX3", M_, size_b)
                above = use("MX4", M_, size_b)
                left, right = self.left(above), self.right(above)
                positive = use("LT5", zero, M_, top)

                def close_enough(e_):
                    scaled = claim("OA15", M=top, e=e_)

                    def with_small(d, line):
                        md, pd, total = self.unpack(line, 3)

                        def with_first(N_, mN, first):
                            def with_second(j_, mj, second):
                                def at_k(k_, mk, both):
                                    def at(n_, mn, after):
                                        pair = self.beyond(both, mn, after)
                                        dx = self.beyond(first, mn, self.left(pair))
                                        dy = self.beyond(second, mn, self.right(pair))
                                        claim("SE3", n=n_)
                                        claim("SE3", x=y, n=n_)
                                        xn, yn = self.ev(x, n_), self.ev(y, n_)
                                        self.mp(self.ui(bound_x, n_), mn)
                                        use("PS2", norm(xn), M_, top)
                                        estimate = claim("OA13", x=xn, y=yn, a=a, b=b, M=top, d=d)
                                        estimate = rw(estimate, total)
                                        return rw(estimate, self.sym(claim("SR13", n=n_)))

                                    return self.eventually(product_seq, target, e_, k_, mk, at)

                                return self.later(N_, j_, at_k)

                            return self.threshold(claim("LM2", x=y, a=b, e=d), "j", with_second)

                        return self.threshold(claim("LM2", e=d), "N", with_first)

                    return self.choose(scaled, "d", with_small)

                self.every_positive(close_enough)
                return claim("LM3", x=product_seq, a=target)

            self.bound_parts(x, "M", with_bound)

        with self.proving("CS12"):
            self.cauchy_subgroup()

        with self.proving("CS13"):
            use("OF1")
            use("CR1")
            subgroup = claim("CS12")
            claim("CS6", c=self.one())
            unit_seq = self.constant(self.one())
            unit_member = self.iff_out(claim("CS11", x=unit_seq), self.need(
                self.op("IsCauchySeq", unit_seq, R)), True)
            unit_member = rw(unit_member, self.sym(claim("SR33")))

            def closed(mx, my):
                cx = self.iff_out(claim("CS11"), mx)
                cy = self.iff_out(claim("CS11", x=y), my)
                product = claim("CS9")
                return self.iff_out(claim("CS11", x=mul(x, y, SR)), product, True)

            law = self.under(("x", "y"), (self.member(x, cauchy_set), self.member(y, cauchy_set)), closed)
            self.lift(IDEALS, "SR4", R=SR, S=cauchy_set)

    def set_below_sequences(self, predicate, implies_map):
        """{u | P(u)} is a set when P(u) makes u a sequence."""
        u, R = self.atom("u"), self.base
        sequences = self.parse(SEQ)
        self.claim("SE1")
        section = self.separation(sequences, "u", predicate)
        first, = self.parts(self.tokens(section))
        bounded = self.opened(first, "u")

        def backward(h):
            mapped = implies_map(h)
            member = self.iff_out(self.claim("SE2", x=u), mapped, True)
            return self.pair(member, h)

        equality = self.same_comprehension("u", bounded, predicate, self.right, backward)
        return self.replace_equal(equality, section, self.isset)

    def cauchy_set_is_set(self):
        u = self.atom("u")
        predicate = self.op("IsCauchySeq", u, self.base)
        self.set_below_sequences(predicate, lambda h: self.claim("CS1", x=u))

    def cauchy_subgroup(self):
        R, q, s, x, y = map(self.atom, ("R", "q", "s", "x", "y"))
        use, rw, claim = self.use, self.rw, self.claim
        SR = self.op("SeqRing", R)
        cauchy_set = self.parse(CAU)
        G = self.op("mag", self.car(SR), self.op("AddOpr", SR))
        zero_seq = self.constant(self.nil())

        use("OF1")
        use("CR1")
        group = self.abelian("AG1", claim("SR30"), G=G)
        sethood = claim("CS10")
        carrier_set = self.carrier_is_set(SR)
        same = use("AD2", base=SR)

        def included(h):
            cauchy = self.iff_out(claim("CS11", x=q), h)
            claim("CS1", x=q)
            member = claim("SR9", x=q)
            return rw(member, self.sym(same))

        subset = self.subset_in(cauchy_set, self.car(G), self.gen(
            self.by_assumption(self.member(q, cauchy_set), included), "q"))

        claim("CS6", c=self.nil())
        zero_member = self.iff_out(claim("CS11", x=zero_seq), self.need(
            self.op("IsCauchySeq", zero_seq, R)), True)
        inhabited = self.ei(zero_member, "s", self.member(s, cauchy_set), zero_seq)

        def closed(mx, my):
            cx = self.iff_out(claim("CS11"), mx)
            cy = self.iff_out(claim("CS11", x=y), my)
            opposite = self.opp(y, SR)
            negative = claim("CS8", x=y)
            total = claim("CS7", y=opposite)
            member = self.iff_out(claim("CS11", x=self.plus(x, opposite, SR)), total, True)
            inverse = self.op("inv", G, y)
            first = self.reduct_value(SR, x, inverse)
            second = self.cong(self.sym(self.definition("neg", SR, y)), lambda t: self.plus(x, t, SR))
            equal = self.trans(first, second)
            return self.replace_equal(self.sym(equal), member, lambda t: self.member(t, cauchy_set))

        law = self.under(("x", "y"), (self.member(x, cauchy_set), self.member(y, cauchy_set)), closed)
        self.lift(GROUPS, "SG8", S=cauchy_set, G=G)

    # ------------------------------------------------------------------
    # M2: the Cauchy ring
    # ------------------------------------------------------------------
    def restricted_facts(self):
        """IsRing(SeqRing(R)) and the Cauchy subring, for the restriction rules."""
        self.use("OF1")
        self.use("CR1")
        self.claim("SR34")
        self.claim("CS13")
        SR = self.op("SeqRing", self.base)
        return SR, self.parse(CAU), self.definition("CauchyRing", self.base)

    def unrestricted(self, definition, line, context):
        """Rewrite RingRes(SeqRing(R), Cauchy sequences) as CauchyRing(R)."""
        return self.replace_equal(self.sym(definition), line, context)

    def cauchy_ring(self):
        R, c, n, x, y = map(self.atom, ("R", "c", "n", "x", "y"))
        self.base = R
        use, rw, claim = self.use, self.rw, self.claim
        SR, CR = self.op("SeqRing", R), self.op("CauchyRing", R)
        cauchy_set = self.parse(CAU)

        with self.proving("CR1"):
            SR_, S, definition = self.restricted_facts()
            line = self.lift(RESTRICTIONS, "RR1", R=SR, S=S)
            self.unrestricted(definition, line, lambda t: self.eq(self.car(t), S))

        with self.proving("CR2"):
            _, S, definition = self.restricted_facts()
            claim("SR35")
            line = claim("RC1", R=SR, S=S)
            self.unrestricted(definition, line, lambda t: self.op("IsCommRing", t))

        with self.proving("CR3"):
            rule = claim("CS11")
            rw(rule, self.sym(claim("CR1")))

        def cauchy_of(term):
            return self.iff_out(claim("CR3", x=term), self.need(self.member(term, self.car(CR))))

        def cauchy_member(term):
            cauchy_of(term)
            return self.iff_out(claim("CS11", x=term), self.need(
                self.op("IsCauchySeq", term, R)), True)

        with self.proving("CR4"):
            use("OF1")
            use("CR1")
            cauchy_of(x)
            claim("CS1")
            claim("SR9")

        for key, restriction, symbol in (("CR5", "RR2", "add"), ("CR6", "RR3", "op")):
            with self.proving(key):
                _, S, definition = self.restricted_facts()
                cauchy_member(x)
                cauchy_member(y)
                line = self.lift(RESTRICTIONS, restriction, R=SR, S=S)
                value = self.op(symbol, SR, x, y)
                self.unrestricted(definition, line, lambda t: self.eq(self.op(symbol, t, x, y), value))

        for key, restriction, symbol, rule in (("CR7", "RR7", "zero", "SR29"), ("CR8", "RR6", "unit", "SR33")):
            with self.proving(key):
                _, S, definition = self.restricted_facts()
                line = self.lift(RESTRICTIONS, restriction, R=SR, S=S)
                line = self.trans(line, claim(rule))
                value = self.parts(self.tokens(line))[1]
                self.unrestricted(definition, line, lambda t: self.eq(self.op(symbol, t), value))

        with self.proving("CR9"):
            use("OF1")
            use("CR1")
            claim("CR2")
            claim("SR34")
            claim("CR4")
            cauchy_of(x)
            opposite = self.opp(x, SR)
            claim("CS8")
            member = self.iff_out(claim("CR3", x=opposite), self.need(
                self.op("IsCauchySeq", opposite, R)), True)
            total = claim("CR5", y=opposite)
            total = self.trans(total, use("R13", x, base=SR))
            total = self.trans(total, claim("SR29"))
            total = self.trans(total, self.sym(claim("CR7")))
            use("R16", x, opposite, base=CR)

        def elements(*terms):
            use("OF1")
            use("CR1")
            for term in terms:
                claim("CR4", x=term)

        for key, rule, value_rule, symbol in (("CR10", "CR5", "SR12", "add"), ("CR11", "CR6", "SR13", "op")):
            with self.proving(key):
                elements(x, y)
                value = claim(value_rule)
                rw(value, self.sym(claim(rule)))

        with self.proving("CR12"):
            elements(x)
            value = claim("SR38")
            rw(value, self.sym(claim("CR9")))

        with self.proving("CR13"):
            claim("CS6")
            self.iff_out(claim("CR3", x=self.constant(c)), self.need(
                self.op("IsCauchySeq", self.constant(c), R)), True)

    # ------------------------------------------------------------------
    # M2: null sequences
    # ------------------------------------------------------------------
    def null_sequences(self):
        R, b, c, d, e, q, s, u, x, y, n, N, M = map(
            self.atom, ("R", "b", "c", "d", "e", "q", "s", "u", "x", "y", "n", "N", "M"))
        self.base = R
        use, rw, claim = self.use, self.rw, self.claim
        add, neg, sub, norm, le, mul = self.plus, self.opp, self.minus, self.norm, self.leq, self.times
        zero = self.nil()
        SR, CR = self.op("SeqRing", R), self.op("CauchyRing", R)
        null = self.op("NullIdeal", R)
        omega = self.atom("ω")
        zero_seq = self.constant(zero)

        def vanishing(term):
            return self.op("IsSeqLimit", term, zero, R)

        with self.proving("NL0"):
            section = self.set_below_sequences(
                vanishing(u), lambda h: self.left(claim("LM1", x=u, a=zero)))
            self.replace_equal(self.sym(self.definition("NullIdeal", R)), section, self.isset)

        with self.proving("NL1"):
            definition = self.definition("NullIdeal", R)
            comprehension = self.parts(self.tokens(definition))[1]
            sethood = self.replace_equal(definition, claim("NL0"), self.isset)
            rule = self.criterion(sethood, x)
            rule = self.replace_equal(self.sym(definition), rule, lambda t: self.iff(
                self.member(x, t), self.conj(self.exists_member(x), vanishing(x))))

            def backward(h):
                mapped = self.left(claim("LM1", a=zero))
                return self.iff_out(rule, self.pair(self.element(self.set_of_map(mapped)), h), True)

            self.both(lambda h: self.right(self.iff_out(rule, h)), backward)

        def limit_of(term):
            return self.iff_out(claim("NL1", x=term), self.need(self.member(term, null)))

        def into_null(term):
            return self.iff_out(claim("NL1", x=term), self.need(vanishing(term)), True)

        with self.proving("NL2"):
            use("OF1")
            use("CR1")

            def included(h):
                self.iff_out(claim("NL1", x=q), h)
                claim("LM10", x=q, a=zero)
                return self.iff_out(claim("CR3", x=q), self.need(self.op("IsCauchySeq", q, R)), True)

            self.subset_in(null, self.car(CR), self.gen(
                self.by_assumption(self.member(q, null), included), "q"))

        with self.proving("NL3"):
            use("OF1")
            use("CR1")
            claim("CR2")
            G = self.op("mag", self.car(CR), self.op("AddOpr", CR))
            group = self.abelian("AG1", use("R1", base=CR), G=G)
            sethood = claim("NL0")
            carrier_set = self.carrier_is_set(CR)
            same = use("AD2", base=CR)
            inside = claim("NL2")
            subset = rw(inside, self.sym(same))
            claim("LM5", c=zero)
            zero_member = into_null(zero_seq)
            inhabited = self.ei(zero_member, "s", self.member(s, null), zero_seq)

            def closed(mx, my):
                first, second = limit_of(x), limit_of(y)
                cx = self.subset_at(inside, x, mx)
                cy = self.subset_at(inside, y, my)
                opposite = neg(y, CR)
                self.need(self.member(opposite, self.car(CR)))
                difference = add(x, neg(y, SR), SR)
                limit = claim("LM8", a=zero, b=zero)
                limit = rw(limit, use("R13", zero))
                member = into_null(difference)
                inverse = self.op("inv", G, y)
                line = self.reduct_value(CR, x, inverse)
                line = self.trans(line, self.cong(
                    self.sym(self.definition("neg", CR, y)), lambda t: add(x, t, CR)))
                line = self.trans(line, claim("CR5", y=opposite))
                line = self.trans(line, self.cong(claim("CR9", x=y), lambda t: add(x, t, SR)))
                return self.replace_equal(self.sym(line), member, lambda t: self.member(t, null))

            law = self.under(("x", "y"), (self.member(x, null), self.member(y, null)), closed)
            self.lift(GROUPS, "SG8", S=null, G=G)

        with self.proving("NL4") as (_, mx, my):
            use("OF1")
            use("CR1")
            cauchy = self.iff_out(claim("CR3"), mx)
            vanishes = limit_of(y)
            member_y = self.subset_at(claim("NL2"), y, my)
            map_x = claim("CS1")
            map_y = self.left(claim("LM1", x=y, a=zero))
            claim("SR9")
            claim("SR9", x=y)
            product_seq = mul(x, y, SR)
            claim("SR15")
            mapped = claim("SR8", x=product_seq)

            def with_bound(M_, mM, positive_M, bound_x):
                def close_enough(e_):
                    scaled = claim("OA15", M=M_, e=e_)

                    def with_small(d_, line):
                        md, pd, total = self.unpack(line, 3)

                        def with_first(N_, mN, first):
                            def at(n_, mn, after):
                                near = self.beyond(first, mn, after)
                                claim("SE3", n=n_)
                                claim("SE3", x=y, n=n_)
                                xn, yn = self.ev(x, n_), self.ev(y, n_)
                                self.mp(self.ui(bound_x, n_), mn)
                                vanishing_norm = self.iff_out(use("AB5", zero), self.refl(zero), True)
                                weak_M = self.weaken(positive_M)
                                rw(weak_M, self.sym(vanishing_norm))
                                cancel = self.trans(self.cong(use("R13", xn), norm), vanishing_norm)
                                weak_d = self.weaken(pd)
                                rw(weak_d, self.sym(cancel))
                                estimate = claim("OA13", x=xn, y=yn, a=xn, b=zero, M=M_, d=d_)
                                estimate = rw(estimate, total)
                                estimate = rw(estimate, use("R19", xn))
                                return rw(estimate, self.sym(claim("SR13", n=n_)))

                            return self.eventually(product_seq, zero, e_, N_, mN, at)

                        return self.threshold(claim("LM2", x=y, a=zero, e=d_), "N", with_first)

                    return self.choose(scaled, "d", with_small)

                self.every_positive(close_enough)
                return claim("LM3", x=product_seq, a=zero)

            self.bound_parts(x, "M", with_bound)
            member = into_null(product_seq)
            claim("CR3", x=y)
            same = claim("CR6")
            self.replace_equal(self.sym(same), member, lambda t: self.member(t, null))

        with self.proving("NL5"):
            use("OF1")
            use("CR1")
            claim("CR2")
            subgroup = claim("NL3")
            inside = claim("NL2")

            def absorbs(mx, my):
                left = claim("NL4")
                member_y = self.subset_at(inside, y, my)
                commute = use("CR2", x, y, base=CR)
                right = self.replace_equal(commute, left, lambda t: self.member(t, null))
                return self.pair(left, right)

            law = self.under(("x", "y"), (self.member(x, self.car(CR)), self.member(y, null)), absorbs)
            self.lift(IDEALS, "ID4", I=null, R=CR)

        with self.proving("NL6"):
            use("OF1")
            use("CR1")
            claim("CR2")
            opposite = neg(x, CR)
            self.need(self.member(opposite, self.car(CR)))
            line = use("R8", opposite, y, base=CR)
            line = self.trans(line, claim("CR5", x=y, y=opposite))
            line = self.trans(line, self.cong(claim("CR9"), lambda t: add(y, t, SR)))
            difference = add(y, neg(x, SR), SR)
            rule = claim("NL1", x=difference)
            self.replace_equal(self.sym(line), rule, lambda t: self.iff(
                self.member(t, null), vanishing(difference)))

    # ------------------------------------------------------------------
    # M3 and M4: helpers over ℚ and ℝ
    # ------------------------------------------------------------------
    def rationals(self):
        """Record in the open proof that ℚ, the current base, is an ordered field."""
        self.lift(RATIONALS, "QO5")
        self.use("OF1")
        self.use("OF2")
        self.use("CR1")

    def q_claim(self, key, **terms):
        """Instantiate a theorem about an arbitrary coefficient ring at ℚ."""
        return self.claim(key, R=self.atom("ℚ"), **terms)

    def rclass(self, x):
        return self.op("EqClass", self.parse(QCOS), x)

    def cauchy_carrier(self):
        return self.op("Car", self.parse(QC))

    def quotient_facts(self):
        """The Cauchy ring of ℚ is a commutative ring and the null sequences an ideal."""
        self.rationals()
        self.q_claim("CR2")
        self.q_claim("NL5")
        C, I = self.parse(QC), self.parse(QN)
        self.use("CR1", base=C)
        return C, I

    def real_facts(self):
        """The quotient facts and the component equalities from the quotient ring to ℝ."""
        C, I = self.quotient_facts()
        for key in ("RE4", "RE5", "RE6"):
            self.sym(self.claim(key))
        return C, I, self.parse(QUOT), self.atom("ℝ")

    def cauchy_map(self, x):
        """A member of the Cauchy ring of ℚ is a Cauchy sequence and a map."""
        member = self.need(self.member(x, self.cauchy_carrier()))
        cauchy = self.iff_out(self.q_claim("CR3", x=x), member)
        return cauchy, self.q_claim("CS1", x=x)

    def halve_q(self, e, derive, name="d"):
        return self.choose(self.q_claim("OA14", e=e), name,
                           lambda d, line: derive(d, *self.unpack(line, 3)))

    def reflexive_index(self, k, mk):
        car_eq = self.natural_order()
        self.in_order(mk, car_eq)
        return self.use("PS1", k, base=self.atom("ordN"))

    def order_formula(self, x, y, e):
        return self.tmpl(order_tail("x", "y", "e"), x=x, y=y, e=e)

    def eventually_below(self, x, y, e, bound, natural, derive):
        """∃ N. (...) saying that x stays below y + e, witnessed by the given index."""
        n, omega, ordn = self.atom("n"), self.atom("ω"), self.atom("ordN")
        law = self.under(("n",), (self.member(n, omega), self.leq(bound, n, ordn)),
                         lambda mn, after: derive(n, mn, after))
        return self.witness(self.order_formula(x, y, e), bound, self.pair(natural, law))

    def representative(self, membership, name, derive):
        """Open z ∈ Car(ℝ) as z = [name]; derive(name, name ∈ Car(C), z = [name])."""
        z = self.parts(self.tokens(membership))[0]
        exists = self.iff_out(self.claim("RK2", z=z), membership)
        return self.choose(exists, name,
                           lambda a, line: derive(a, self.left(line), self.right(line)))

    def related(self, u, v):
        """le(ℝ, u, v) ↔ ⟨u, v⟩ ∈ LeqR."""
        real = self.atom("ℝ")
        rule = self.definition("le", real, u, v)
        return self.replace_equal(self.claim("RE7"), rule, lambda t: self.iff(
            self.leq(u, v, real), self.member(self.ordered(u, v), t)))

    # ------------------------------------------------------------------
    # M3: further arithmetic of the coefficient ring
    # ------------------------------------------------------------------
    def field_arithmetic(self):
        R, a, b, c, d = map(self.atom, ("R", "a", "b", "c", "d"))
        self.base = R
        use, rw, claim = self.use, self.rw, self.claim
        add, neg, mul, sub, norm, le = self.plus, self.opp, self.times, self.minus, self.norm, self.leq
        zero, one = self.nil(), self.one()

        def inv(t):
            return self.op("inv", R, t)

        with self.proving("OA17"):
            use("R10", zero)
            vanishes = use("R16", zero, zero)
            line = self.cong(vanishes, lambda t: add(a, t))
            self.trans(line, use("R10", a))

        with self.proving("OA18") as (_, ma, mc, positive, bound):
            use("OF2")

            def vanishing(h):
                size = self.iff_out(use("AB5", a), h, True)
                low = rw(bound, size)
                return self.not_out(use("LT3", zero, c), low)

            nonzero = self.deny(self.eq(a, zero), vanishing)
            inverse, k = inv(a), inv(c)
            use("FD7", a)
            self.opposite(self.unequal(positive))
            use("FD7", c)
            positive_k = use("OF4", c)
            size = norm(inverse)
            product = use("AB8", a, inverse)
            right_inverse = self.left(use("FD8", a))
            self.weaken(use("ORG13"))
            unity = self.chain(self.sym(product), self.cong(right_inverse, norm), use("AB1", one))
            use("AB4", inverse)
            line = self.right(claim("OA11", a=c, b=norm(a), c=size))
            line = rw(line, unity)
            self.weaken(positive_k)
            line = self.left(claim("OA11", a=mul(c, size), b=one, c=k))
            line = rw(line, self.sym(use("A8", k, c, size)))
            line = rw(line, self.right(use("FD8", c)))
            line = rw(line, use("A14", size), use("A15", k))
            self.pair(nonzero, line)

        with self.proving("OA19") as (_, ma, mb, na, nb):
            use("OF2")
            u, v = inv(a), inv(b)
            use("FD7", a)
            use("FD7", b)
            au = self.left(use("FD8", a))
            bv = self.left(use("FD8", b))
            uv = mul(u, v)
            split = use("R3", uv, b, neg(a))
            split = self.trans(split, self.cong(use("R21", uv, a), lambda t: add(mul(uv, b), t)))
            first = self.chain(
                use("A8", u, v, b),
                self.cong(use("CR2", v, b), lambda t: mul(u, t)),
                self.cong(bv, lambda t: mul(u, t)),
                use("A15", u))
            second = self.chain(
                self.cong(use("CR2", u, v), lambda t: mul(t, a)),
                use("A8", v, u, a),
                self.cong(use("CR2", u, a), lambda t: mul(v, t)),
                self.cong(au, lambda t: mul(v, t)),
                use("A15", v))
            split = self.trans(split, self.cong(first, lambda t: add(t, neg(mul(uv, a)))))
            split = self.trans(split, self.cong(second, lambda t: add(u, neg(t))))
            self.sym(split)

        with self.proving("OA20") as (_, ma, mb, mc, md, positive, low_a, low_b, near):
            use("OF2")
            u, v, k = inv(a), inv(b), inv(c)
            facts_a = claim("OA18")
            facts_b = claim("OA18", a=b)
            self.left(facts_a)
            self.right(facts_a)
            self.left(facts_b)
            self.right(facts_b)
            use("FD7", a)
            use("FD7", b)
            self.opposite(self.unequal(positive))
            use("FD7", c)
            claim("OA12", x=u, y=v, p=k, q=k)
            rw(near, claim("OA9", a=a, b=b))
            line = claim("OA12", x=mul(u, v), y=sub(b, a), p=mul(k, k), q=d)
            rw(line, self.sym(claim("OA19")))

        with self.proving("OA21") as (_, ma, positive):
            line = use("ORG4", zero, a, a)
            rw(line, use("R11", a))

    # ------------------------------------------------------------------
    # M3: the record of the reals
    # ------------------------------------------------------------------
    def record_parts(self):
        quot = self.parse(QUOT)
        sets = [self.carrier_is_set(quot)]
        for symbol, label in (("AddOpr", "ℓadd"), ("Opr", "ℓop")):
            value = self.named(33, f=quot, x=self.atom(label))
            sets.append(self.replace_equal(
                self.sym(self.definition(symbol, quot)), value, self.isset))
        sets.append(self.claim("RE3"))
        return tuple(sets), (self.car(quot), self.op("AddOpr", quot), self.op("Opr", quot),
                             self.atom("LeqR"))

    def real_construction(self):
        x, q = map(self.atom, ("x", "q"))

        with self.proving("RE1", "ℚ") as (mx,):
            C, I = self.quotient_facts()
            term = self.rclass(x)
            rule = self.lift(QUOTIENT_RINGS, "QR5", R=C, I=I, c=term)
            exists = self.parts(self.tokens(rule))[1]
            self.iff_out(rule, self.witness(exists, x, self.pair(mx, self.refl(term))), True)

        with self.proving("RE2", "ℚ") as (given,):
            quot = self.parse(QUOT)
            carrier = self.car(quot)
            sethood = self.carrier_is_set(quot)

            def with_x(a, line):
                def with_y(b, inner):
                    ma, mb, _, equal = self.unpack(inner, 4)
                    first = self.claim("RE1", x=a)
                    second = self.claim("RE1", x=b)
                    inside = self.pair_in_square(sethood, carrier, first, second,
                                                 self.rclass(a), self.rclass(b))
                    return self.replace_equal(self.sym(equal), inside,
                                              lambda t: self.member(t, self.square(carrier)))

                return self.choose(line, "y", with_y)

            self.choose(given, "x", with_x)

        with self.proving("RE3", "ℚ"):
            quot = self.parse(QUOT)
            carrier = self.car(quot)
            sethood = self.carrier_is_set(quot)
            square = self.square(carrier)
            self.named(9, sethood, sethood, X=carrier, Y=carrier)
            definition = self.definition("LeqR")
            comprehension = self.parts(self.tokens(definition))[1]
            body = self.opened(comprehension, "q")
            section = self.separation(square, "q", body)
            first, = self.parts(self.tokens(section))
            bounded = self.opened(first, "q")

            def backward(h):
                return self.pair(self.claim("RE2"), h)

            equality = self.same_comprehension("q", bounded, body, self.right, backward)
            described = self.replace_equal(equality, section, self.isset)
            self.replace_equal(self.sym(definition), described, self.isset)

        for key, rule, projection, index in (
                ("RE4", "ORS1", "Car", 0), ("RE5", "ORS3", "AddOpr", 1),
                ("RE6", "ORS2", "Opr", 2), ("RE7", "ORS4", "OrdRel", 3)):
            with self.proving(key, "ℚ"):
                _, terms = self.record_parts()
                record = self.lift(ORDERED, rule, X=terms[0], a=terms[1], m=terms[2], O=terms[3])
                self.replace_equal(self.sym(self.definition("ℝ")), record,
                                   lambda t: self.eq(self.op(projection, t), terms[index]))

        with self.proving("RE8", "ℚ"):
            C, I = self.quotient_facts()
            self.lift(QUOTIENT_RINGS, "QR14", R=C, I=I)
            for key in ("RE4", "RE5", "RE6"):
                self.sym(self.claim(key))
            self.lift(ORDERED, "CT7", R=self.parse(QUOT), T=self.atom("ℝ"))

    # ------------------------------------------------------------------
    # M3: evaluation rules on classes
    # ------------------------------------------------------------------
    def real_classes(self):
        x, y, z = map(self.atom, ("x", "y", "z"))

        with self.proving("RK1", "ℚ"):
            inside = self.claim("RE1")
            self.replace_equal(self.sym(self.claim("RE4")), inside,
                               lambda t: self.member(self.rclass(x), t))

        with self.proving("RK2", "ℚ"):
            C, I = self.quotient_facts()
            rule = self.lift(QUOTIENT_RINGS, "QR5", R=C, I=I, c=z)
            exists = self.parts(self.tokens(rule))[1]
            self.replace_equal(self.sym(self.claim("RE4")), rule,
                               lambda t: self.iff(self.member(z, t), exists))

        with self.proving("RK3", "ℚ"):
            C, I = self.quotient_facts()
            coset, carrier = self.parse(QCOS), self.car(C)
            self.lift(QUOTIENT_RINGS, "QR2", R=C, I=I)
            self.lift(QUOTIENTS, "CG1", R=coset, f=self.op("AddOpr", C), X=carrier)
            equal = self.lift(QUOTIENTS, "EC5", R=coset, X=carrier)
            self.carrier_is_set(C)
            member = self.lift(QUOTIENT_RINGS, "QR1", R=C, I=I)
            rule = self.q_claim("NL6")
            self.iff_trans(self.iff_trans(equal, member), rule)

        for key, rule, component, symbol in (("RK4", "QR7", "CT2", "add"), ("RK5", "QR8", "CT1", "op")):
            with self.proving(key, "ℚ"):
                C, I, quot, real = self.real_facts()
                line = self.lift(QUOTIENT_RINGS, rule, R=C, I=I)
                value = self.lift(ORDERED, component, R=quot, T=real,
                                  x=self.rclass(x), y=self.rclass(y))
                self.trans(self.sym(value), line)

        with self.proving("RK6", "ℚ"):
            C, I, quot, real = self.real_facts()
            line = self.lift(QUOTIENT_RINGS, "QR10", R=C, I=I)
            line = self.trans(line, self.cong(self.q_claim("CR7"), self.rclass))
            value = self.lift(ORDERED, "CT3", R=quot, T=real)
            self.trans(self.sym(value), line)

        with self.proving("RK7", "ℚ"):
            C, I, quot, real = self.real_facts()
            line = self.lift(QUOTIENT_RINGS, "QR11", R=C, I=I)
            line = self.trans(line, self.cong(self.q_claim("CR8"), self.rclass))
            self.lift(QUOTIENT_RINGS, "QR9", R=C, I=I)
            self.use("R2", base=quot)
            value = self.right(self.lift(ORDERED, "CT5", R=quot, T=real))
            self.trans(self.sym(value), line)

        with self.proving("RK8", "ℚ"):
            C, I, quot, real = self.real_facts()
            line = self.lift(QUOTIENT_RINGS, "QR12", R=C, I=I)
            value = self.lift(ORDERED, "CT4", R=quot, T=real, x=self.rclass(x))
            self.trans(self.sym(value), line)

        with self.proving("RK9", "ℚ"):
            C, I, quot, real = self.real_facts()
            rule = self.lift(QUOTIENT_RINGS, "QR13", R=C, I=I)
            value = self.lift(ORDERED, "CT3", R=quot, T=real)
            self.replace_equal(value, rule, lambda t: self.iff(
                self.eq(self.rclass(x), t), self.member(x, I)))

        with self.proving("RK10", "ℚ"):
            self.rationals()
            real = self.atom("ℝ")
            zero, one = self.nil(), self.one()
            constant = self.constant(one)

            def clash(equal):
                self.q_claim("CR13", c=one)
                unit = self.claim("RK7")
                same = self.trans(self.sym(unit), self.sym(equal))
                null = self.iff_out(self.claim("RK9", x=constant), same)
                self.iff_out(self.q_claim("NL1", x=constant), null)
                self.q_claim("LM5", c=one)
                collapse = self.q_claim("LM4", x=constant, a=zero, b=one)
                return self.not_out(self.use("ORG2"), collapse)

            self.deny(self.eq(self.nil(real), self.one(real)), clash)

    # ------------------------------------------------------------------
    # M3: non-null Cauchy sequences stay away from zero
    # ------------------------------------------------------------------
    def separation_from_zero(self):
        x, e, c, N, n, m = map(self.atom, ("x", "e", "c", "N", "n", "m"))
        omega, ordn = self.atom("ω"), self.atom("ordN")

        with self.proving("SZ1", "ℚ") as (mx, me, positive, unseparated):
            self.rationals()
            self.cauchy_map(x)
            zero, norm, minus, le = self.nil(), self.norm, self.minus, self.leq
            separated = self.parse(SEPARATED)

            def with_half(d, md, pd, total):
                def with_threshold(M_, mM, close_law):
                    def at(n_, mn, after):
                        self.q_claim("SE3", n=n_)
                        xn = self.ev(x, n_)
                        gap = norm(minus(xn, zero))

                        def refute(too_big):
                            def far(mm, after_m):
                                self.q_claim("SE3", n=m)
                                xm = self.ev(x, m)

                                def close(not_far):
                                    near = self.pair_beyond(close_law, n_, m, mn, mm, after, after_m)
                                    small = self.weaken(
                                        self.iff_out(self.use("LO4", d, norm(xm)), not_far))
                                    step = minus(xn, xm)
                                    triangle = self.use("AB9", step, xm)
                                    triangle = self.rw(triangle, self.q_claim("OA6", a=xn, b=xm))
                                    self.q_claim("OA1", x=norm(step), y=norm(xm), p=d, q=d)
                                    line = self.use("PS2", norm(xn), self.plus(norm(step), norm(xm)),
                                                    self.plus(d, d))
                                    line = self.rw(line, total, self.sym(self.q_claim("OA17", a=xn)))
                                    return self.not_out(too_big, line)

                                return self.by_contradiction(le(d, norm(xm)), close)

                            law = self.under(("m",), (self.member(m, omega), le(M_, m, ordn)), far)
                            found = self.introduce(separated, (d, M_), self.join(md, pd, mM, law))
                            return self.not_out(unseparated, found)

                        return self.by_contradiction(le(gap, e), refute)

                    return self.eventually(x, zero, e, M_, mM, at)

                return self.threshold(self.q_claim("CS2", e=d), "M", with_threshold)

            self.halve_q(e, with_half)

        with self.proving("SZ2", "ℚ") as (mx, outside):
            self.rationals()
            self.cauchy_map(x)
            zero = self.nil()

            def refute(unseparated):
                self.every_positive(lambda e_: self.claim("SZ1", e=e_))
                limit = self.q_claim("LM3", a=zero)
                null = self.iff_out(self.q_claim("NL1"), limit, True)
                return self.not_out(outside, null)

            self.by_contradiction(self.parse(SEPARATED), refute)

        with self.proving("SZ3", "ℚ") as (mx, mc, positive, mN, law):
            self.rationals()
            self.cauchy_map(x)

            def at(mn, after):
                self.q_claim("SE3")
                self.beyond(law, mn, after)
                return self.left(self.q_claim("OA18", a=self.ev(x, n), c=c))

            self.under(("n",), (self.member(n, omega), self.leq(N, n, ordn)), at)

    # ------------------------------------------------------------------
    # M3: the termwise reciprocal
    # ------------------------------------------------------------------
    def reciprocal_total(self):
        """∀ k. (k ∈ ω → ∃! z. (z ∈ Car(ℚ) ∧ z is the reciprocal term at k))."""
        x, k, z = map(self.atom, ("x", "k", "z"))
        omega, carrier, zero = self.atom("ω"), self.car(), self.nil()

        def at(_):
            self.q_claim("SE3", n=k)
            term = self.ev(x, k)
            vanishes = self.eq(term, zero)
            condition = self.tmpl(RECIPROCAL, n=k, z=z)
            predicate = self.conj(self.member(z, carrier), condition)

            def unique_at(value, member, holds, only):
                candidate = self.assume(predicate)
                result = only(self.right(candidate))
                unique = self.gen(self.close(candidate, result), "z")
                return self.cite("一意存在:導入", {"φ¹": (predicate, ("z",))}, {"t": value},
                                 args=(self.pair(member, holds), unique))

            def null(h):
                member = self.need(self.member(zero, carrier))
                other = self.conj(self.neg(vanishes),
                                  self.eq(zero, self.op("inv", self.base, term)))
                holds = self.or_in(self.pair(h, self.refl(zero)), other)

                def only(options):
                    return self.split(
                        options, lambda first: self.right(first),
                        lambda second: self.absurd(self.not_out(self.left(second), h),
                                                   self.eq(z, zero)))

                return unique_at(zero, member, holds, only)

            def proper(h):
                inverse = self.op("inv", self.base, term)
                member = self.use("FD7", term)
                other = self.conj(vanishes, self.eq(inverse, zero))
                holds = self.or_in(self.pair(h, self.refl(inverse)), other, True)

                def only(options):
                    return self.split(
                        options,
                        lambda first: self.absurd(self.not_out(h, self.left(first)),
                                                  self.eq(z, inverse)),
                        lambda second: self.right(second))

                return unique_at(inverse, member, holds, only)

            return self.split(self.em(vanishes), null, proper)

        return self.under(("k",), (self.member(k, omega),), at)

    def reciprocal(self, argument=None):
        """The reciprocal sequence is a map; with an argument, evaluate a nonzero term."""
        x = self.atom("x")
        omega, carrier, zero = self.atom("ω"), self.car(), self.nil()
        somega, scar = self.omega_set(), self.carrier_is_set(self.base)
        total = self.reciprocal_total()
        condition = {"φ²": (self.parse(RECIPROCAL), ("n", "z"))}
        if argument is None:
            return self.cite(QUOTIENTS["MP1"][0], condition, {"X": omega, "Y": carrier},
                             args=(somega, scar, total))
        natural = self.need(self.member(argument, omega))
        self.q_claim("SE3", n=argument)
        term = self.ev(x, argument)
        vanishes = self.eq(term, zero)
        nonzero = self.need(self.neg(vanishes))
        inverse = self.op("inv", self.base, term)
        member = self.use("FD7", term)
        holds = self.or_in(self.pair(nonzero, self.refl(inverse)),
                           self.conj(vanishes, self.eq(inverse, zero)), True)
        return self.cite(QUOTIENTS["MP2"][0], condition,
                         {"X": omega, "Y": carrier, "x": argument, "y": inverse},
                         args=(somega, scar, total, natural, member, holds))

    def reciprocals(self):
        x, e, c, d, N, n, m = map(self.atom, ("x", "e", "c", "d", "N", "n", "m"))
        M = self.atom("M")
        omega, ordn = self.atom("ω"), self.atom("ordN")

        with self.proving("IV1", "ℚ"):
            self.rationals()
            self.reciprocal()

        with self.proving("IV2", "ℚ"):
            self.rationals()
            self.reciprocal(n)

        with self.proving("IV3", "ℚ") as (mx, mc, positive, mN, law):
            self.rationals()
            self.cauchy_map(x)
            use, rw, mul, norm, minus = self.use, self.rw, self.times, self.norm, self.minus
            inverse_seq = self.parse(INV_SEQ)
            self.claim("IV1")
            k = self.op("inv", self.base, c)
            self.opposite(self.unequal(positive))
            use("FD7", c)
            use("OF4", c)
            scale = mul(k, k)
            use("ORG5", k, k)

            def inv(t):
                return self.op("inv", self.base, t)

            def close_enough(e_):
                def with_small(d_, line):
                    _, pd, total = self.unpack(line, 3)

                    def with_threshold(M_, mM, cauchy_law):
                        def at_k(k_, mk, both):
                            def at(n_, m_, mn, mm, after_n, after_m):
                                bn = self.beyond(both, mn, after_n)
                                bm = self.beyond(both, mm, after_m)
                                near = self.pair_beyond(cauchy_law, n_, m_, mn, mm,
                                                        self.right(bn), self.right(bm))
                                terms = []
                                for index, member, bounds in ((n_, mn, bn), (m_, mm, bm)):
                                    self.q_claim("SE3", n=index)
                                    self.beyond(law, member, self.left(bounds))
                                    term = self.ev(x, index)
                                    self.left(self.q_claim("OA18", a=term, c=c))
                                    terms.append(term)
                                xn, xm = terms
                                self.q_claim("OA20", a=xn, b=xm, c=c, d=d_)
                                product = mul(scale, d_)
                                self.weaken(use("ORG5", scale, d_))
                                twice = rw(self.q_claim("OA21", a=product), total)
                                bound = use("PS2", norm(minus(inv(xn), inv(xm))), product, e_)
                                first = self.claim("IV2", n=n_)
                                second = self.claim("IV2", n=m_)
                                return rw(bound, self.sym(first), self.sym(second))

                            return self.eventually_cauchy(inverse_seq, e_, k_, mk, at)

                        return self.later(N, M_, at_k)

                    return self.threshold(self.q_claim("CS2", e=d_), "M", with_threshold)

                return self.choose(self.q_claim("OA15", M=scale, e=e_), "d", with_small)

            self.every_positive(close_enough)
            self.q_claim("CS3", x=inverse_seq)

        with self.proving("IV4", "ℚ") as (mx, mc, positive, mN, law):
            self.rationals()
            self.cauchy_map(x)
            use, rw, cong = self.use, self.rw, self.cong
            add, neg, mul, norm, ev = self.plus, self.opp, self.times, self.norm, self.ev
            zero, one = self.nil(), self.one()
            SR = self.op("SeqRing", self.base)
            inverse_seq = self.parse(INV_SEQ)
            self.claim("IV1")
            self.q_claim("SR9")
            self.q_claim("SR9", x=inverse_seq)
            one_seq = self.constant(one)
            self.q_claim("SR17", c=one)
            product = mul(x, inverse_seq, SR)
            self.q_claim("SR15", y=inverse_seq)
            negated = neg(product, SR)
            self.q_claim("SR37", x=product)
            difference = add(one_seq, negated, SR)
            self.q_claim("SR14", x=one_seq, y=negated)
            self.q_claim("SR8", x=difference)

            def close_enough(e_):
                weak = self.weaken(self.need(self.gt0(e_)))

                def at(n_, mn, after):
                    self.beyond(law, mn, after)
                    self.q_claim("SE3", n=n_)
                    xn = ev(x, n_)
                    self.left(self.q_claim("OA18", a=xn, c=c))
                    reciprocal = self.claim("IV2", n=n_)
                    value = self.q_claim("SR12", x=one_seq, y=negated, n=n_)
                    value = self.trans(value, cong(self.q_claim("SE5", c=one, n=n_),
                                                   lambda t: add(t, ev(negated, n_))))
                    value = self.trans(value, cong(self.q_claim("SR38", x=product, n=n_),
                                                   lambda t: add(one, t)))
                    value = self.trans(value, cong(self.q_claim("SR13", y=inverse_seq, n=n_),
                                                   lambda t: add(one, neg(t))))
                    value = self.trans(value, cong(reciprocal, lambda t: add(one, neg(mul(xn, t)))))
                    value = self.trans(value, cong(self.left(use("FD8", xn)),
                                                   lambda t: add(one, neg(t))))
                    value = self.trans(value, use("R13", one))
                    vanishes = self.q_claim("OA17", a=zero)
                    size = cong(value, lambda t: norm(add(t, neg(zero))))
                    size = self.trans(size, cong(vanishes, norm))
                    size = self.trans(size, self.iff_out(use("AB5", zero), self.refl(zero), True))
                    return rw(weak, self.sym(size))

                return self.eventually(difference, zero, e_, N, mN, at)

            self.every_positive(close_enough)
            self.q_claim("LM3", x=difference, a=zero)

        with self.proving("IV5", "ℚ") as (mx, mc, positive, mN, law):
            C, I = self.quotient_facts()
            one = self.one()
            SR = self.op("SeqRing", self.base)
            inverse_seq = self.parse(INV_SEQ)
            cauchy = self.claim("IV3")
            self.iff_out(self.q_claim("CR3", x=inverse_seq), cauchy, True)
            value = self.rclass(inverse_seq)
            inside = self.claim("RK1", x=inverse_seq)
            product = self.claim("RK5", y=inverse_seq)
            step = self.q_claim("CR6", y=inverse_seq)
            product = self.trans(product, self.cong(step, self.rclass))
            one_seq = self.constant(one)
            self.q_claim("CR13", c=one)
            closed = self.use("A7", x, inverse_seq, base=C)
            self.rw(closed, step)
            product_seq = self.times(x, inverse_seq, SR)
            limit = self.claim("IV4")
            equal = self.iff_out(self.claim("RK3", x=product_seq, y=one_seq), limit, True)
            product = self.trans(product, equal)
            product = self.trans(product, self.sym(self.claim("RK7")))
            self.witness(self.goal, value, self.pair(inside, product))

    # ------------------------------------------------------------------
    # M3: ℝ is a field
    # ------------------------------------------------------------------
    def real_field(self):
        x, z = map(self.atom, ("x", "z"))

        with self.proving("RF1", "ℚ") as (mz, nonzero):
            self.rationals()
            real, I = self.atom("ℝ"), self.parse(QN)

            def with_representative(a, ma, equal):
                not_zero = self.replace_equal(
                    equal, nonzero, lambda t: self.neg(self.eq(t, self.nil(real))))

                def null(h):
                    return self.not_out(not_zero, self.iff_out(self.claim("RK9", x=a), h, True))

                self.deny(self.member(a, I), null)

                def with_bound(line):
                    self.unpack(line, 4)
                    inverse = self.claim("IV5", x=a)
                    return self.replace_equal(self.sym(equal), inverse, lambda t: self.tmpl(
                        right_inverse("z"), z=t))

                return self.witnesses(self.claim("SZ2", x=a), ("c", "N"), with_bound)

            self.representative(mz, "a", with_representative)

        with self.proving("RF2", "ℚ"):
            self.rationals()
            real = self.atom("ℝ")
            self.claim("RE8")
            self.claim("RK10")
            self.under(("z",), (self.member(z, self.car(real)),
                                self.neg(self.eq(z, self.nil(real)))),
                       lambda *_: self.claim("RF1"))
            self.lift(FIELDS, "FD5", F=real)

        with self.proving("RF3", "ℚ"):
            real = self.atom("ℝ")
            self.claim("RF2")
            self.claim("RK1")
            self.lift(FIELDS, "FD3", F=real, x=self.rclass(x))

    # ------------------------------------------------------------------
    # M4: order arithmetic of the coefficient ring
    # ------------------------------------------------------------------
    def order_arithmetic(self):
        R, a, b, c, d, e, f, p, q = map(self.atom, ("R", "a", "b", "c", "d", "e", "f", "p", "q"))
        self.base = R
        use, rw, claim = self.use, self.rw, self.claim
        add, neg, mul, sub, norm, le = self.plus, self.opp, self.times, self.minus, self.norm, self.leq
        zero = self.nil()

        with self.proving("OA22") as (*_, below):
            line = use("ORG4", sub(a, b), e, b)
            line = rw(line, claim("OA6"))
            rw(line, use("R8", e, b))

        with self.proving("OA23") as (*_, below):
            line = use("ORG4", a, add(b, e), neg(b))
            line = rw(line, use("R8", b, e))
            line = rw(line, use("R7", e, b, neg(b)))
            line = rw(line, use("R13", b))
            rw(line, use("R10", e))

        with self.proving("OA24") as (*_, near):
            difference = sub(a, b)
            rw(near, claim("OA17", a=difference))
            self.right(use("AB7", difference))
            use("PS2", difference, norm(difference), e)
            claim("OA22")

        with self.proving("OA25") as (*_, first, second):
            difference = sub(b, a)
            upper = claim("OA23", a=b, b=a)
            lower = claim("OA23")
            opposite = self.chain(
                claim("OA3", a=b, b=neg(a)),
                self.cong(use("R17", a), lambda t: add(neg(b), t)),
                use("R8", neg(b), a))
            flipped = rw(lower, self.sym(opposite))
            flipped = self.iff_out(use("ORGna", neg(difference), e), flipped)
            flipped = rw(flipped, use("R17", difference))
            line = self.iff_out(use("AB10", difference, e), self.pair(flipped, upper), True)
            rw(line, self.sym(claim("OA17", a=difference)))

        with self.proving("OA26") as (*_, ordered, positive):
            line = use("ORG4", zero, e, b)
            line = rw(line, use("R11", b), use("R8", e, b))
            use("PS2", a, b, add(b, e))

        with self.proving("OA27") as (*_, first, second):
            use("ORG4", b, add(c, q), p)
            line = use("PS2", a, add(b, p), add(add(c, q), p))
            rw(line, use("R7", c, q, p))

        with self.proving("OA28") as (*_, below):
            line = use("ORG4", a, add(b, e), f)
            moved = self.chain(
                use("R7", b, e, f),
                self.cong(use("R8", e, f), lambda t: add(b, t)),
                self.sym(use("R7", b, f, e)))
            rw(line, moved)

        with self.proving("OA29") as (_, ma, md, positive, large, above):
            twice = add(d, d)

            def nonnegative(h):
                return rw(large, use("AB1", a))

            def nonpositive(h):
                bound = rw(large, use("AB2", a))
                flipped = self.iff_out(use("ORGna", twice, neg(a)), bound)
                flipped = rw(flipped, use("R17", a))
                shifted = use("ORG4", a, neg(twice), d)
                opposite = self.chain(
                    self.cong(claim("OA3", a=d, b=d), lambda t: add(t, d)),
                    use("R7", neg(d), neg(d), d),
                    self.cong(use("R14", d), lambda t: add(neg(d), t)),
                    use("R10", neg(d)))
                shifted = rw(shifted, opposite)
                line = use("PS2", zero, add(a, d), neg(d))
                line = self.iff_out(use("ORGnb", d), line, True)
                return self.absurd(self.not_out(use("LT3", zero, d), line), self.goal)

            self.split(use("LO2", zero, a), nonnegative, nonpositive)

        with self.proving("OA30") as (_, ma, mb, md, large, near, positive):
            difference = sub(a, b)

            def cancel(z):
                return self.chain(use("R7", z, d, neg(d)),
                                  self.cong(use("R13", d), lambda t: add(z, t)), use("R10", z))

            rw(large, use("AB1", a))
            swapped = rw(near, claim("OA9", a=b, b=a))
            self.right(use("AB7", difference))
            use("PS2", difference, norm(difference), d)
            claim("OA22", e=d)
            use("PS2", add(d, d), a, add(b, d))
            line = use("ORG4", add(d, d), add(b, d), neg(d))
            rw(line, cancel(d), cancel(b))

        with self.proving("OA31") as (_, ma, mb, md, large, near, below):
            na, nb = neg(a), neg(b)
            rw(large, self.sym(use("AB6", a)))
            rw(near, self.sym(self.negated_distance(b, a)))
            self.iff_out(use("ORGnb", a), below)
            line = claim("OA30", a=na, b=nb)
            flipped = self.iff_out(use("ORGna", d, nb), line)
            rw(flipped, use("R17", b))

        with self.proving("OA32") as (*_, lc, ld, ca, db):
            self.right(claim("OA11", a=c, b=a, c=d))
            use("PS2", zero, c, a)
            self.left(claim("OA11", a=d, b=b, c=a))
            use("PS2", mul(c, d), mul(a, d), mul(a, b))

    # ------------------------------------------------------------------
    # M4: the order does not depend on representatives
    # ------------------------------------------------------------------
    def representative_order(self):
        x, y, a, b, d, n = map(self.atom, ("x", "y", "a", "b", "d", "n"))
        omega, ordn = self.atom("ω"), self.atom("ordN")

        with self.proving("DF1", "ℚ") as (mx, my):
            C, I = self.quotient_facts()
            SR = self.op("SeqRing", self.base)
            opposite = self.opp(x, C)
            self.use("R12", x, base=C)
            total = self.use("R6", y, opposite, base=C)
            line = self.q_claim("CR5", x=y, y=opposite)
            line = self.trans(line, self.cong(self.q_claim("CR9"), lambda t: self.plus(y, t, SR)))
            self.rw(total, line)

        with self.proving("DF2", "ℚ"):
            self.rationals()
            SR = self.op("SeqRing", self.base)
            self.q_claim("CR4")
            self.q_claim("CR4", x=y)
            self.q_claim("SR37")
            line = self.q_claim("SR12", x=y, y=self.opp(x, SR))
            self.trans(line, self.cong(self.q_claim("SR38"),
                                       lambda t: self.plus(self.ev(y, n), t)))

        def shift(key, left, right):
            """Replace one side of the eventual inequality by an equivalent sequence."""
            moved = a if left else b
            with self.proving(key, "ℚ") as (mx, my, mm, same, law):
                self.rationals()
                SR = self.op("SeqRing", self.base)
                zero = self.nil()
                old, new = (x, moved) if left else (moved, y)
                difference = self.plus(new, self.opp(old, SR), SR)
                if left:
                    limit = self.iff_out(self.claim("RK3", y=a), same)
                else:
                    limit = self.iff_out(self.claim("RK3", x=b), self.sym(same))
                for sequence in (x, y, moved):
                    self.cauchy_map(sequence)
                target = (a, y) if left else (x, b)

                def close_enough(e_):
                    def with_half(d_, md, pd, total):
                        def with_first(N_, mN, near):
                            def with_second(M_, mM, below):
                                def at_k(k_, mk, both):
                                    def at(n_, mn, after):
                                        pair = self.beyond(both, mn, after)
                                        close = self.beyond(near, mn, self.left(pair))
                                        low = self.beyond(below, mn, self.right(pair))
                                        for sequence in (x, y, moved):
                                            self.q_claim("SE3", x=sequence, n=n_)
                                        mv, xn, yn = (self.ev(s, n_) for s in (moved, x, y))
                                        value = self.claim("DF2", x=old, y=new, n=n_)
                                        self.rw(close, value)
                                        if left:
                                            self.q_claim("OA24", a=mv, b=xn, e=d_)
                                            line = self.q_claim(
                                                "OA27", a=mv, b=xn, c=yn, p=d_, q=d_)
                                        else:
                                            self.q_claim("OA24", a=yn, b=mv, e=d_)
                                            line = self.q_claim(
                                                "OA27", a=xn, b=yn, c=mv, p=d_, q=d_)
                                        return self.rw(line, total)

                                    return self.eventually_below(*target, e_, k_, mk, at)

                                return self.later(N_, M_, at_k)

                            tail = self.mp(self.mp(self.ui(law, d_), md), pd)
                            return self.threshold(tail, "M", with_second)

                        return self.threshold(self.q_claim("LM2", x=difference, a=zero, e=d_),
                                              "N", with_first)

                    return self.halve_q(e_, with_half)

                self.every_positive(close_enough)

        shift("LQa", True, False)
        shift("LQb", False, True)

        with self.proving("LQ1", "ℚ"):
            self.claim("LQa")
            self.claim("LQb", x=a)

    # ------------------------------------------------------------------
    # M4: the partial order on the reals
    # ------------------------------------------------------------------
    def real_order(self):
        x, y, z, a, b, d, e, n, N = map(self.atom, ("x", "y", "z", "a", "b", "d", "e", "n", "N"))
        omega, ordn = self.atom("ω"), self.atom("ordN")

        with self.proving("LQ2", "ℚ") as (mx, my):
            definition = self.definition("LeqR")
            comprehension = self.parts(self.tokens(definition))[1]
            sethood = self.replace_equal(definition, self.claim("RE3"), self.isset)
            first_class, second_class = self.rclass(x), self.rclass(y)
            pair = self.ordered(first_class, second_class)
            rule = self.criterion(sethood, pair)
            rhs = self.parts(self.tokens(rule))[1]
            rule = self.replace_equal(self.sym(definition), rule,
                                      lambda t: self.iff(self.member(pair, t), rhs))
            body = self.parts(rhs)[1]

            def forward(h):
                described = self.right(self.iff_out(rule, h))

                def with_first(a_, line):
                    def with_second(b_, inner):
                        _, _, law, equal = self.unpack(inner, 4)
                        sets = [self.set_member(self.claim("RK1", x=term))
                                for term in (x, y, a_, b_)]
                        match = self.cite(ZF[10], terms={
                            "a": first_class, "b": second_class,
                            "c": self.rclass(a_), "d": self.rclass(b_)}, args=(*sets, equal))
                        self.sym(self.left(match))
                        self.sym(self.right(match))
                        return self.claim("LQ1", x=a_, y=b_, a=x, b=y)

                    return self.choose(line, "b", with_second)

                return self.choose(described, "a", with_first)

            def backward(h):
                fact = self.join(mx, my, h, self.refl(pair))
                exists = self.introduce(body, (x, y), fact)
                element = self.element(self.set_ordered(first_class, second_class))
                return self.iff_out(rule, self.pair(element, exists), True)

            self.both(forward, backward)

        with self.proving("LQ3", "ℚ"):
            rule = self.claim("LQ2")
            link = self.related(self.rclass(x), self.rclass(y))
            self.iff_trans(link, rule)

        with self.proving("LQ4", "ℚ") as (mx, my, mN, law):
            self.rationals()
            self.cauchy_map(x)
            self.cauchy_map(y)

            def close_enough(e_):
                self.weaken(self.need(self.gt0(e_)))

                def at(n_, mn, after):
                    self.beyond(law, mn, after)
                    self.q_claim("SE3", n=n_)
                    self.q_claim("SE3", x=y, n=n_)
                    return self.q_claim("OA26", a=self.ev(x, n_), b=self.ev(y, n_), e=e_)

                return self.eventually_below(x, y, e_, N, mN, at)

            ordered = self.every_positive(close_enough)
            self.iff_out(self.claim("LQ3"), ordered, True)

        with self.proving("LQ5", "ℚ") as (mx,):
            self.rationals()
            self.cauchy_map(x)
            self.lift(NATURALS, 7)
            start = self.atom("0")

            def at(mn, after):
                self.q_claim("SE3")
                return self.use("PS1", self.ev(x, n))

            self.under(("n",), (self.member(n, omega), self.leq(start, n, ordn)), at)
            self.claim("LQ4", y=x, N=start)

        with self.proving("LQ6", "ℚ") as (mx, my, ma, lower, upper):
            self.rationals()
            first = self.iff_out(self.claim("LQ3"), lower)
            second = self.iff_out(self.claim("LQ3", x=y, y=a), upper)
            for sequence in (x, y, a):
                self.cauchy_map(sequence)

            def close_enough(e_):
                def with_half(d_, md, pd, total):
                    def with_first(N_, mN, near):
                        def with_second(M_, mM, far):
                            def at_k(k_, mk, both):
                                def at(n_, mn, after):
                                    pair = self.beyond(both, mn, after)
                                    self.beyond(near, mn, self.left(pair))
                                    self.beyond(far, mn, self.right(pair))
                                    for sequence in (x, y, a):
                                        self.q_claim("SE3", x=sequence, n=n_)
                                    xn, yn, an = (self.ev(s, n_) for s in (x, y, a))
                                    line = self.q_claim("OA27", a=xn, b=yn, c=an, p=d_, q=d_)
                                    return self.rw(line, total)

                                return self.eventually_below(x, a, e_, k_, mk, at)

                            return self.later(N_, M_, at_k)

                        tail = self.mp(self.mp(self.ui(second, d_), md), pd)
                        return self.threshold(tail, "M", with_second)

                    tail = self.mp(self.mp(self.ui(first, d_), md), pd)
                    return self.threshold(tail, "N", with_first)

                return self.halve_q(e_, with_half)

            ordered = self.every_positive(close_enough)
            self.iff_out(self.claim("LQ3", y=a), ordered, True)

        with self.proving("LQ7", "ℚ") as (mx, my, lower, upper):
            self.rationals()
            first = self.iff_out(self.claim("LQ3"), lower)
            second = self.iff_out(self.claim("LQ3", x=y, y=x), upper)
            self.cauchy_map(x)
            self.cauchy_map(y)
            zero = self.nil()
            SR = self.op("SeqRing", self.base)
            difference = self.plus(y, self.opp(x, SR), SR)
            self.claim("DF1")
            self.cauchy_map(difference)

            def close_enough(e_):
                me = self.need(self.member(e_, self.car()))
                pe = self.need(self.gt0(e_))

                def with_first(N_, mN, near):
                    def with_second(M_, mM, far):
                        def at_k(k_, mk, both):
                            def at(n_, mn, after):
                                pair = self.beyond(both, mn, after)
                                self.beyond(near, mn, self.left(pair))
                                self.beyond(far, mn, self.right(pair))
                                self.q_claim("SE3", n=n_)
                                self.q_claim("SE3", x=y, n=n_)
                                line = self.q_claim(
                                    "OA25", a=self.ev(x, n_), b=self.ev(y, n_), e=e_)
                                return self.rw(line, self.sym(self.claim("DF2", n=n_)))

                            return self.eventually(difference, zero, e_, k_, mk, at)

                        return self.later(N_, M_, at_k)

                    tail = self.mp(self.mp(self.ui(second, e_), me), pe)
                    return self.threshold(tail, "M", with_second)

                tail = self.mp(self.mp(self.ui(first, e_), me), pe)
                return self.threshold(tail, "N", with_first)

            self.every_positive(close_enough)
            limit = self.q_claim("LM3", x=difference, a=zero)
            self.iff_out(self.claim("RK3"), limit, True)

        with self.proving("LQ8", "ℚ") as (mz,):
            real = self.atom("ℝ")

            def at(a_, ma, equal):
                line = self.claim("LQ5", x=a_)
                return self.replace_equal(self.sym(equal), line, lambda t: self.leq(t, t, real))

            self.representative(mz, "a", at)

        with self.proving("LQ9", "ℚ") as (mx, my, mz, lower, upper):
            def at_x(a_, ma, ea):
                def at_y(b_, mb, eb):
                    def at_z(d_, md, ed):
                        self.rw(lower, ea, eb)
                        self.rw(upper, eb, ed)
                        line = self.claim("LQ6", x=a_, y=b_, a=d_)
                        return self.rw(line, self.sym(ea), self.sym(ed))

                    return self.representative(mz, "d", at_z)

                return self.representative(my, "b", at_y)

            self.representative(mx, "a", at_x)

        with self.proving("LQ10", "ℚ") as (mx, my, lower, upper):
            def at_x(a_, ma, ea):
                def at_y(b_, mb, eb):
                    self.rw(lower, ea, eb)
                    self.rw(upper, eb, ea)
                    line = self.claim("LQ7", x=a_, y=b_)
                    return self.chain(ea, line, self.sym(eb))

                return self.representative(my, "b", at_y)

            self.representative(mx, "a", at_x)

        with self.proving("LQ11", "ℚ"):
            relation, real = self.atom("LeqR"), self.atom("ℝ")
            quot = self.parse(QUOT)
            carrier = self.car(real)
            square = self.op("×", carrier, carrier)
            definition = self.definition("LeqR")
            comprehension = self.parts(self.tokens(definition))[1]
            relation_set = self.claim("RE3")
            sethood = self.replace_equal(definition, relation_set, self.isset)
            to_real = self.sym(self.claim("RE4"))

            def inside(h):
                described = self.replace_equal(definition, h, lambda t: self.member(z, t))
                self.right(self.iff_out(self.criterion(sethood, z), described))
                return self.rw(self.claim("RE2", q=z), to_real)

            included = self.subset_in(relation, square, self.gen(
                self.by_assumption(self.member(z, relation), inside), "z"))
            self.iff_out(self.definition("IsRelation", relation, carrier, carrier),
                         self.pair(relation_set, included), True)

        with self.proving("LQ12", "ℚ"):
            relation, real = self.atom("LeqR"), self.atom("ℝ")
            X = self.car(real)
            self.carrier_is_set(real)
            self.claim("LQ11")

            def held(u, v):
                return self.member(self.ordered(u, v), relation)

            def reflex(mx):
                line = self.claim("LQ8", z=x)
                return self.iff_out(self.related(x, x), line)

            self.under(("x",), (self.member(x, X),), reflex)

            def transit(mx, my, mz, lower, upper):
                self.iff_out(self.related(x, y), lower, True)
                self.iff_out(self.related(y, z), upper, True)
                line = self.claim("LQ9")
                return self.iff_out(self.related(x, z), line)

            self.under(("x", "y", "z"), (self.member(x, X), self.member(y, X), self.member(z, X),
                                         held(x, y), held(y, z)), transit)
            self.lift(ORDERS, "OR5", R=relation, X=X)

            def antisymmetric(mx, my, lower, upper):
                self.iff_out(self.related(x, y), lower, True)
                self.iff_out(self.related(y, x), upper, True)
                return self.claim("LQ10")

            self.under(("x", "y"), (self.member(x, X), self.member(y, X), held(x, y), held(y, x)),
                       antisymmetric)
            self.lift(ORDERS, "OR8", R=relation, X=X)

    # ------------------------------------------------------------------
    # M4: strict positivity
    # ------------------------------------------------------------------
    def real_positivity(self):
        x, c, N, n, k = map(self.atom, ("x", "c", "N", "n", "k"))
        omega, ordn = self.atom("ω"), self.atom("ordN")

        with self.proving("PT0", "ℚ") as (mx, mc, positive, mN, law):
            self.rationals()
            self.cauchy_map(x)
            zero, norm, use = self.nil(), self.norm, self.use

            def null(h):
                self.iff_out(self.q_claim("NL1"), h)

                def with_half(d, md, pd, total):
                    def with_threshold(M_, mM, near_law):
                        def at_k(k_, mk, both):
                            reflexive = self.reflexive_index(k_, mk)
                            pair = self.beyond(both, mk, reflexive)
                            self.beyond(law, mk, self.left(pair))
                            near = self.beyond(near_law, mk, self.right(pair))
                            self.q_claim("SE3", n=k_)
                            xk = self.ev(x, k_)
                            self.rw(near, self.q_claim("OA17", a=xk))
                            self.right(use("AB7", xk))
                            use("PS2", xk, norm(xk), d)
                            low = use("PS2", c, xk, d)
                            strict = use("ORG8", zero, d, d)
                            strict = self.rw(strict, use("R11", d), total)
                            return self.not_out(use("LT3", d, c), low)

                        return self.later(N, M_, at_k)

                    return self.threshold(self.q_claim("LM2", a=zero, e=d), "M", with_threshold)

                return self.halve_q(c, with_half)

            self.deny(self.member(x, self.parse(QN)), null)

        with self.proving("PT1", "ℚ") as (mx, positive):
            self.rationals()
            self.cauchy_map(x)
            zero, real = self.nil(), self.atom("ℝ")
            zero_seq = self.constant(zero)
            below, distinct = self.unpack(self.unfold(positive), 2)
            below = self.rw(below, self.claim("RK6"))
            self.q_claim("CR13", c=zero)
            ordered = self.iff_out(self.claim("LQ3", x=zero_seq, y=x), below)

            def vanishes(h):
                equal = self.iff_out(self.claim("RK9"), h, True)
                return self.not_out(distinct, self.sym(equal))

            self.deny(self.member(x, self.parse(QN)), vanishes)
            separated = self.claim("SZ2")

            def with_bound(line):
                mc, pc, mN, far = self.unpack(line, 4)

                def with_half(d, md, pd, total):
                    def with_threshold(M_, mM, low_law):
                        def at_k(k_, mk, both):
                            def at(n_, mn, after):
                                pair = self.beyond(both, mn, after)
                                large = self.beyond(far, mn, self.left(pair))
                                low = self.beyond(low_law, mn, self.right(pair))
                                self.rw(low, self.q_claim("SE5", c=zero, n=n_))
                                self.q_claim("SE3", n=n_)
                                self.rw(large, self.sym(total))
                                bounded = self.q_claim("OA29", a=self.ev(x, n_), d=d)
                                return self.rw(bounded, total)

                            law = self.under(
                                ("n",), (self.member(n, omega), self.leq(k_, n, ordn)),
                                lambda mn, after: at(n, mn, after))
                            return self.introduce(self.parse(POSITIVE), (c, k_),
                                                  self.join(mc, pc, mk, law))

                        return self.later(N, M_, at_k)

                    tail = self.mp(self.mp(self.ui(ordered, d), md), pd)
                    return self.threshold(tail, "M", with_threshold)

                return self.halve_q(c, with_half)

            self.witnesses(separated, ("c", "N"), with_bound)

        with self.proving("PT2", "ℚ") as (mx, mc, positive, mN, law):
            self.rationals()
            self.cauchy_map(x)
            zero, real = self.nil(), self.atom("ℝ")
            zero_seq = self.constant(zero)
            self.q_claim("CR13", c=zero)
            self.weaken(positive)

            def close_enough(e_):
                self.weaken(self.need(self.gt0(e_)))

                def at(n_, mn, after):
                    self.beyond(law, mn, after)
                    self.q_claim("SE3", n=n_)
                    xn = self.ev(x, n_)
                    self.use("PS2", zero, c, xn)
                    line = self.q_claim("OA26", a=zero, b=xn, e=e_)
                    return self.rw(line, self.sym(self.q_claim("SE5", c=zero, n=n_)))

                return self.eventually_below(zero_seq, x, e_, N, mN, at)

            ordered = self.every_positive(close_enough)
            below = self.iff_out(self.claim("LQ3", x=zero_seq, y=x), ordered, True)
            below = self.rw(below, self.sym(self.claim("RK6")))
            outside = self.claim("PT0")

            def equal(h):
                return self.not_out(outside, self.iff_out(self.claim("RK9"), self.sym(h)))

            distinct = self.deny(self.eq(self.nil(real), self.rclass(x)), equal)
            self.strict(below, distinct)

        with self.proving("PT3", "ℚ") as (mx,):
            def forward(h):
                return self.claim("PT1")

            def backward(h):
                def with_bound(line):
                    self.unpack(line, 4)
                    return self.claim("PT2")

                return self.witnesses(h, ("c", "N"), with_bound)

            self.both(forward, backward)

    # ------------------------------------------------------------------
    # M4: the order is linear
    # ------------------------------------------------------------------
    def real_linearity(self):
        x, y, z, a, b, c, d, n, N = map(self.atom, ("x", "y", "z", "a", "b", "c", "d", "n", "N"))
        omega, ordn = self.atom("ω"), self.atom("ordN")

        with self.proving("TL0a", "ℚ") as (mapped, md, positive, mN, large, close):
            self.rationals()
            zero, use = self.nil(), self.use
            pivot = self.ev(x, N)
            self.q_claim("SE3", n=N)
            upward, downward = self.parts(self.goal)

            def signed(derive):
                return self.under(
                    ("n",), (self.member(n, omega), self.leq(N, n, ordn)),
                    lambda mn, after: derive(mn, after))

            def nonnegative(h):
                def at(mn, after):
                    self.beyond(close, mn, after)
                    self.q_claim("SE3")
                    xn = self.ev(x, n)
                    self.q_claim("OA30", a=pivot, b=xn, d=d)
                    self.weaken(positive)
                    return use("PS2", zero, d, xn)

                return self.or_in(signed(at), downward)

            def nonpositive(h):
                def at(mn, after):
                    self.beyond(close, mn, after)
                    self.q_claim("SE3")
                    xn = self.ev(x, n)
                    self.q_claim("OA31", a=pivot, b=xn, d=d)
                    self.iff_out(use("ORG10", d), self.weaken(positive))
                    return use("PS2", xn, self.opp(d), zero)

                return self.or_in(signed(at), upward, True)

            self.split(use("LO2", zero, pivot), nonnegative, nonpositive)

        with self.proving("TL0", "ℚ") as (mx, outside):
            self.rationals()
            self.cauchy_map(x)
            separated = self.claim("SZ2")

            def with_bound(line):
                mc, pc, mN, far = self.unpack(line, 4)

                def with_half(d_, md, pd, total):
                    def with_threshold(M_, mM, close_law):
                        def at_k(k_, mk, both):
                            reflexive = self.reflexive_index(k_, mk)
                            pivot = self.beyond(both, mk, reflexive)
                            large = self.beyond(far, mk, self.left(pivot))
                            self.rw(large, self.sym(total))

                            def at(mn, after):
                                pair = self.beyond(both, mn, after)
                                return self.pair_beyond(close_law, n, k_, mn, mk,
                                                        self.right(pair), self.right(pivot))

                            self.under(("n",), (self.member(n, omega), self.leq(k_, n, ordn)), at)
                            signs = self.claim("TL0a", N=k_, d=d_)
                            return self.witness(self.goal, k_, self.pair(mk, signs))

                        return self.later(N, M_, at_k)

                    return self.threshold(self.q_claim("CS2", e=d_), "M", with_threshold)

                return self.halve_q(c, with_half)

            self.witnesses(separated, ("c", "N"), with_bound)

        with self.proving("TL1", "ℚ") as (mx, my, outside):
            self.rationals()
            zero, use = self.nil(), self.use
            SR = self.op("SeqRing", self.base)
            difference = self.plus(y, self.opp(x, SR), SR)
            self.claim("DF1")
            signs = self.claim("TL0", x=difference)
            self.cauchy_map(x)
            self.cauchy_map(y)
            forward, backward = self.parts(self.goal)

            def with_threshold(N_, mN, choice):
                def eventually_from(derive):
                    return self.under(
                        ("n",), (self.member(n, omega), self.leq(N_, n, ordn)), derive)

                def upward(h):
                    def at(mn, after):
                        sign = self.beyond(h, mn, after)
                        self.q_claim("SE3")
                        self.q_claim("SE3", x=y)
                        sign = self.rw(sign, self.claim("DF2"))
                        return self.iff_out(use("ORG9", self.ev(x, n), self.ev(y, n)), sign, True)

                    eventually_from(at)
                    return self.or_in(self.claim("LQ4", N=N_), backward)

                def downward(h):
                    def at(mn, after):
                        sign = self.beyond(h, mn, after)
                        self.q_claim("SE3")
                        self.q_claim("SE3", x=y)
                        self.rw(sign, self.claim("DF2"))
                        xn, yn = self.ev(x, n), self.ev(y, n)
                        bounded = self.q_claim("OA22", a=yn, b=xn, e=zero)
                        return self.rw(bounded, use("R10", xn))

                    eventually_from(at)
                    return self.or_in(self.claim("LQ4", x=y, y=x, N=N_), forward, True)

                return self.split(choice, upward, downward)

            self.threshold(signs, "N", with_threshold)

        with self.proving("TL2", "ℚ") as (mx, my):
            self.rationals()
            SR = self.op("SeqRing", self.base)
            difference = self.plus(y, self.opp(x, SR), SR)
            real = self.atom("ℝ")
            forward, backward = self.parts(self.goal)
            null_set = self.member(difference, self.parse(QN))

            def null(h):
                limit = self.iff_out(self.q_claim("NL1", x=difference), h)
                equal = self.iff_out(self.claim("RK3"), limit, True)
                line = self.claim("LQ5")
                line = self.replace_equal(
                    equal, line, lambda t: self.leq(self.rclass(x), t, real))
                return self.or_in(line, backward)

            def proper(h):
                return self.claim("TL1")

            self.split(self.em(null_set), null, proper)

        with self.proving("TL3", "ℚ") as (mx, my):
            def at_x(a_, ma, ea):
                def at_y(b_, mb, eb):
                    line = self.claim("TL2", x=a_, y=b_)
                    return self.rw(line, self.sym(ea), self.sym(eb))

                return self.representative(my, "b", at_y)

            self.representative(mx, "a", at_x)

        with self.proving("TL4", "ℚ"):
            relation, real = self.atom("LeqR"), self.atom("ℝ")
            X = self.car(real)
            self.claim("LQ12")
            first, second = (self.member(self.ordered(u, v), relation)
                             for u, v in ((x, y), (y, x)))

            def compare(mx, my):
                line = self.claim("TL3")
                return self.split(
                    line,
                    lambda h: self.or_in(self.iff_out(self.related(x, y), h), second),
                    lambda h: self.or_in(self.iff_out(self.related(y, x), h), first, True))

            self.under(("x", "y"), (self.member(x, X), self.member(y, X)), compare)
            total = self.lift(ORDERS, "OR11", R=relation, X=X)
            total = self.rw(total, self.sym(self.claim("RE7")))
            self.iff_out(self.definition("IsLinearOrder", real), total, True)

    # ------------------------------------------------------------------
    # M4: compatibility with the operations, and the ordered field
    # ------------------------------------------------------------------
    def ordered_reals(self):
        x, y, z, a, c, d, n = map(self.atom, ("x", "y", "z", "a", "c", "d", "n"))
        omega, ordn = self.atom("ω"), self.atom("ordN")

        with self.proving("AC1", "ℚ") as (mx, my, ma, given):
            ordered = self.iff_out(self.claim("LQ3"), given)
            C, I = self.quotient_facts()
            for sequence in (x, y, a):
                self.cauchy_map(sequence)
            first, second = self.plus(x, a, C), self.plus(y, a, C)
            self.use("R6", x, a, base=C)
            self.use("R6", y, a, base=C)

            def close_enough(e_):
                me = self.need(self.member(e_, self.car()))
                pe = self.need(self.gt0(e_))
                bound = self.mp(self.mp(self.ui(ordered, e_), me), pe)

                def with_threshold(N_, mN, below):
                    def at(n_, mn, after):
                        self.beyond(below, mn, after)
                        for sequence in (x, y, a):
                            self.q_claim("SE3", x=sequence, n=n_)
                        xn, yn, an = (self.ev(s, n_) for s in (x, y, a))
                        line = self.q_claim("OA28", a=xn, b=yn, f=an, e=e_)
                        line = self.rw(line, self.sym(self.q_claim("CR10", y=a, n=n_)))
                        return self.rw(line, self.sym(self.q_claim("CR10", x=y, y=a, n=n_)))

                    return self.eventually_below(first, second, e_, N_, mN, at)

                return self.threshold(bound, "N", with_threshold)

            shifted = self.every_positive(close_enough)
            line = self.iff_out(self.claim("LQ3", x=first, y=second), shifted, True)
            self.rw(line, self.sym(self.claim("RK4", y=a)),
                    self.sym(self.claim("RK4", x=y, y=a)))

        with self.proving("AC2", "ℚ") as (mx, my, mz, given):
            def at_x(a_, ma, ea):
                def at_y(b_, mb, eb):
                    def at_z(d_, md, ed):
                        self.rw(given, ea, eb)
                        line = self.claim("AC1", x=a_, y=b_, a=d_)
                        return self.rw(line, self.sym(ea), self.sym(eb), self.sym(ed))

                    return self.representative(mz, "d", at_z)

                return self.representative(my, "b", at_y)

            self.representative(mx, "a", at_x)

        with self.proving("PM1", "ℚ") as (mx, my, first, second):
            one = self.claim("PT1")
            two = self.claim("PT1", x=y)
            C, I = self.quotient_facts()
            self.cauchy_map(x)
            self.cauchy_map(y)
            product = self.times(x, y, C)
            self.use("A7", x, y, base=C)

            def with_first(line):
                mc, pc, mN, far = self.unpack(line, 4)

                def with_second(other):
                    md, pd, mM, far_second = self.unpack(other, 4)

                    def at_k(k_, mk, both):
                        amount = self.times(c, d)
                        self.use("ORG5", c, d)
                        self.weaken(pc)
                        self.weaken(pd)

                        def at(mn, after):
                            pair = self.beyond(both, mn, after)
                            self.beyond(far, mn, self.left(pair))
                            self.beyond(far_second, mn, self.right(pair))
                            self.q_claim("SE3")
                            self.q_claim("SE3", x=y)
                            bounded = self.q_claim(
                                "OA32", a=self.ev(x, n), b=self.ev(y, n), c=c, d=d)
                            return self.rw(bounded, self.sym(self.q_claim("CR11")))

                        self.under(("n",), (self.member(n, omega), self.leq(k_, n, ordn)), at)
                        return self.claim("PT2", x=product, c=amount, N=k_)

                    return self.later(self.atom("N"), self.atom("M"), at_k)

                return self.witnesses(two, ("d", "M"), with_second)

            line = self.witnesses(one, ("c", "N"), with_first)
            self.rw(line, self.sym(self.claim("RK5")))

        with self.proving("PM2", "ℚ") as (mx, my, first, second):
            def at_x(a_, ma, ea):
                def at_y(b_, mb, eb):
                    self.rw(first, ea)
                    self.rw(second, eb)
                    line = self.claim("PM1", x=a_, y=b_)
                    return self.rw(line, self.sym(ea), self.sym(eb))

                return self.representative(my, "b", at_y)

            self.representative(mx, "a", at_x)

        with self.proving("RO1", "ℚ"):
            real = self.atom("ℝ")
            X, zero = self.car(real), self.nil(real)
            self.claim("RE8")
            self.claim("RK10")
            self.claim("TL4")
            self.under(("x", "y", "z"), (self.member(x, X), self.member(y, X), self.member(z, X),
                                         self.leq(x, y, real)),
                       lambda *_: self.claim("AC2"))
            self.under(("x", "y"), (self.member(x, X), self.member(y, X),
                                    self.op("lt", real, zero, x), self.op("lt", real, zero, y)),
                       lambda *_: self.claim("PM2"))
            self.lift(ORDERED, "ORG6", R=real)

        with self.proving("RO2", "ℚ"):
            self.claim("RO1")
            self.claim("RF2")
            self.lift(ORDERED, "OF3", F=self.atom("ℝ"))
