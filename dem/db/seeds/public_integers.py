"""Verified construction of the integer ring from natural-number pairs."""

from dem.db.seeds.public_arithmetic import STATEMENTS as ARITHMETIC
from dem.db.seeds.public_grothendieck import GrothendieckProofs
from dem.db.seeds.public_natural_numbers import NaturalProofs, RECURSION_STATEMENTS
from dem.db.seeds.public_ordered_rings_data import STATEMENTS as ORDERED_RINGS
from dem.db.seeds.public_orders_data import STATEMENTS as ORDERS
from dem.db.seeds.public_rings import RingProofs
from dem.db.seeds.public_quotients_data import MAP_PROPERTY_STATEMENTS
from dem.db.seeds.public_set_tools import completed
from dem.db.seeds.public_integers_data import (
    ADDITIVE_T, EXTENSION_EXISTS, INTEGER_DEFINITIONS, NAT_HOM, ORDER_CANDIDATE,
    RSTR, STATEMENTS, STEP_GRAPH,
)
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService


ORDERED_KEYS = {"ℤ"}
THEOREM_NAMES = tuple(name for name, _, _ in STATEMENTS.values())


def register_definitions(session):
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    for name, kind, parameters, body, latex in INTEGER_DEFINITIONS:
        birth_name = f"ordered.{name}" if name in ORDERED_KEYS else name
        key = f"dem.public.integers::{birth_name}"
        formula = formulas.register(formulas.parse_text(body)[0])
        definitions.register(
            kind(name, parameters, formula.id, latex_template=latex),
            public_id_keys=DefinitionPublicIdKeys(key, key, key),
        )


def seed_public_integers(session):
    names = tuple(name for name, *_ in INTEGER_DEFINITIONS)
    if completed(session, THEOREM_NAMES, tuple(f"{name} 定義公理" for name in names), (), names):
        return
    register_definitions(session)
    IntegerProofs(session).seed()


class IntegerProofs(GrothendieckProofs, RingProofs):
    def __init__(self, session):
        super().__init__(session, "integers")
        self.omega, self.nzero, self.none, self.Z, self.iota, self.pair_mul = map(
            self.atom, ("ω", "0", "1", "ℤ", "ιℤ", "ZPairMul"),
        )
        self.N = self.op("mag", self.omega, self.atom("Add"))
        self.Nmul = self.op("mag", self.omega, self.atom("Mul"))
        self.gr = self.op("Groth", self.N)
        self.rel = self.op("GrRel", self.N)
        self.pairs = self.square(self.omega)
        self.car = self.carrier(self.Z)
        self.red = self.additive_structure(self.Z)
        self.qmul = self.op("QuotOp", self.pair_mul, self.pairs, self.rel)
        self.natural_lines = {}

    def seed(self):
        self.seed_natural_carriers()
        self.seed_natural_addition()
        self.seed_natural_multiplication()
        self.seed_zero_map()
        self.seed_natural_relation()
        self.seed_pair_mult_graph()
        self.seed_pair_mult_values()
        self.seed_four_sum()
        self.seed_pair_mult_compatibility()
        self.seed_pair_mult_congruence()
        self.seed_projections()
        self.seed_natural_order()
        self.seed_natural_comparisons()
        self.seed_natural_well_order()
        self.seed_natural_order_operations()
        self.seed_integer_order_membership()
        self.seed_class_operations()
        self.seed_commutation()
        self.seed_associativity_calculation()
        self.seed_integer_identity()
        self.seed_distributivity_calculation()
        self.seed_ring_laws()
        self.seed_embedding()
        self.seed_embedding_difference()
        self.seed_balanced_classes()
        self.seed_uniqueness_on_classes()
        self.seed_unique_multiplication()
        self.seed_unique_ring()
        self.seed_integer_comparisons()
        self.seed_integer_linear_order()
        self.seed_integer_positive_cone()
        self.seed_integer_naturals()
        self.seed_integer_discreteness()
        self.seed_integer_least()
        self.seed_integer_order_uniqueness()
        self.seed_ring_embedding_recursion()
        self.seed_ring_embedding_extension()
        self.seed_ordered_embedding()

    def begin(self, key):
        premises = self.start(tuple(map(self.parse, STATEMENTS[key][1])))
        self.natural_lines.clear()
        self.remember_naturals(*premises)
        return premises

    def end(self, key):
        name, premises, conclusion = STATEMENTS[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))

    def integer(self, key, *args, **terms):
        return self.cite(STATEMENTS[key][0], terms=terms, args=args)

    def order(self, key, *args, **terms):
        return self.cite(ORDERS[key][0], terms=terms, args=args)

    def ordered_ring(self, key, *args, **terms):
        return self.cite(ORDERED_RINGS[key][0], terms=terms, args=args)

    def arithmetic(self, key, *args, props=None, **terms):
        return self.cite(ARITHMETIC[key][0], props=props, terms=terms, args=args)

    def nat(self, key, *args, **terms):
        return NaturalProofs.nt(self, key, *args, **terms)

    def remember_naturals(self, *lines):
        for line in lines:
            tokens = self.tokens(line)
            if tokens[0] == self.atom("∈")[0]:
                term, carrier = self.parts(tokens)
                if carrier == self.omega:
                    self.natural_lines[tuple(term)] = line

    def natural(self, term):
        key = tuple(term)
        if key not in self.natural_lines:
            if term == self.nzero:
                line = self.nat(7)
            elif term == self.none:
                line = self.arithmetic("C0")
            else:
                left, right = self.parts(term)
                closure = {self.atom("+")[0]: "C1", self.atom("·")[0]: "C2"}[term[0]]
                line = self.arithmetic(closure, self.natural(left), self.natural(right), n=left, m=right)
            self.natural_lines[key] = line
        return self.natural_lines[key]

    def law(self, key, *terms, equation=None):
        bindings = dict(zip(("n", "m", "k"), terms))
        arguments = tuple(self.natural(term) for term in terms)
        if equation is not None:
            arguments += (equation,)
        return self.arithmetic(key, *arguments, **bindings)

    def nadd(self, a, b):
        return self.op("+", a, b)

    def nmul(self, a, b):
        return self.op("·", a, b)

    def zclass(self, a, b):
        return self.op("EqClass", self.rel, self.ordered(a, b))

    def pair_member(self, a, b, ma, mb):
        return self.pair_in_square(self.nat(4), self.omega, ma, mb, a, b)

    def nm_carrier(self, structure, term, membership, *, reverse=False):
        both = self.integer("Znat")
        same = self.left(both) if structure == self.N else self.right(both)
        return self.replace(self.sym(same) if reverse else same, membership,
                            lambda carrier: self.member(term, carrier))

    def graph_is_set(self, map_line, graph, domain, codomain):
        relation = self.named(16, map_line, f=graph, X=domain, Y=codomain)
        return self.left(self.predicate_body(relation))

    def n_comm_monoid(self, key, structure, monoid, value, commutes):
        self.begin(key)
        monoid_fact = self.arithmetic(monoid)
        x, y = map(self.atom, ("x", "y"))

        def prove(mx, my):
            self.remember_naturals(self.nm_carrier(structure, x, mx), self.nm_carrier(structure, y, my))
            return self.chain(self.law(value, x, y), self.law(commutes, x, y),
                              self.sym(self.law(value, y, x)))

        law = self.on_product(self.carrier(structure), prove)
        self.algebra("CM3", monoid_fact, law, G=structure)
        self.end(key)

    def seed_natural_addition(self):
        self.n_comm_monoid("IZ1", self.N, "G5", "G3", "A5")
        self.begin("IZ2")
        x, y, z = map(self.atom, ("x", "y", "z"))
        guards = tuple(self.assume(self.member(term, self.carrier(self.N))) for term in (x, y, z))
        self.remember_naturals(*(self.nm_carrier(self.N, term, guard)
                                 for term, guard in zip((x, y, z), guards, strict=True)))
        equation = self.assume(self.eq(self.multiply(self.N, x, z), self.multiply(self.N, y, z)))
        arithmetic_equality = self.chain(self.sym(self.law("G3", x, z)), equation, self.law("G3", y, z))
        result = self.law("A6", x, y, z, equation=arithmetic_equality)
        self.close_all((*guards, equation), result, ("x", "y", "z"))
        self.end("IZ2")

    def seed_natural_carriers(self):
        self.begin("Znat")
        sets = self.nat(4)
        projections = []
        for operation, map_key in (("Add", "G1"), ("Mul", "G2")):
            graph = self.atom(operation)
            set_graph = self.graph_is_set(self.arithmetic(map_key), graph, self.pairs, self.omega)
            projections.append(self.algebra(1, sets, set_graph, X=self.omega, m=graph))
        self.pair(*projections)
        self.end("Znat")

    def seed_natural_multiplication(self):
        self.n_comm_monoid("IZ3", self.Nmul, "G6", "G4", "M7")
        self.begin("IZ4")
        zero, one, monoid = self.nzero, self.none, self.Nmul
        unit = self.op("unit", monoid)
        commutes = self.integer("IZ3")
        unit_value = self.arithmetic("G8")
        n0, n1 = self.natural(zero), self.natural(one)
        m0 = self.nm_carrier(monoid, zero, n0, reverse=True)
        m1 = self.nm_carrier(monoid, one, n1, reverse=True)
        mu = self.algebra(13, self.arithmetic("G6"), G=monoid)
        criterion = self.completion("GR8", commutes, m0, mu, m1, mu,
                                    M=monoid, a=zero, b=unit, c=one, d=unit)

        def absorbed(term):
            return self.chain(
                self.congruence(unit_value, lambda u: self.multiply(monoid, self.multiply(monoid, term, u), zero)),
                self.congruence(self.law("G4", term, one), lambda t: self.multiply(monoid, t, zero)),
                self.law("G4", self.nmul(term, one), zero),
                self.law("D3", self.nmul(term, one)),
            )

        equation = self.trans(absorbed(zero), self.sym(absorbed(one)))
        _, exists = self.parts(self.tokens(criterion))
        witness = self.ei(self.pair(m0, equation), "k", self.opened(exists, "k"), zero)
        self.chain(self.completion("GR14", commutes, m0, M=monoid, x=zero),
                   self.iff_out(criterion, witness, True),
                   self.sym(self.completion("GR14", commutes, m1, M=monoid, x=one)))
        self.end("IZ4")

    def seed_zero_map(self):
        zero, one = self.nzero, self.none
        x, y, w = map(self.atom, "xyw")
        singleton = self.single(zero)
        graph = self.op("×", self.omega, singleton)
        mx, = self.begin("Zzero")
        sx = self.set_member(mx)
        sz = self.set_member(self.natural(zero))
        so = self.nat(4)
        ss = self.set_single(zero)
        point = self.iff_out(self.smem(sz, zero), self.refl(zero), True)
        hit = self.pair_in_cartesian((so, ss), self.omega, singleton, x, zero, mx, point)
        candidate = self.assume(self.conj(self.isset(w), self.member(self.ordered(x, w), graph)))
        in_singleton = self.right(self.iff_out(
            self.named(11, so, ss, sx, self.left(candidate), X=self.omega, Y=singleton, a=x, b=w),
            self.right(candidate),
        ))
        only = self.gen(self.close(candidate, self.iff_out(self.smem(sz, w), in_singleton)), "w")
        self.cite("値:特徴づけ", terms={"f": graph, "x": x, "y": zero}, args=(sx, sz, hit, only))
        self.end("Zzero")

        self.begin("IZ5")

        def preserves(mx, my):
            self.remember_naturals(mx, my)
            mult = self.nmul(x, y)
            return self.chain(
                self.integer("Zzero", self.natural(mult), x=mult),
                self.sym(self.law("D3", zero)),
                self.congruence(self.sym(self.integer("Zzero", mx)), lambda t: self.nmul(t, zero)),
                self.congruence(self.sym(self.integer("Zzero", my, x=y)), lambda t: self.nmul(self.ev(graph, x), t)),
            )

        multiplicative = self.on_product(self.omega, preserves)
        hom = self.assume(self.op("IsMonoidHom", graph, self.Nmul, self.Nmul))
        unit_eq = self.arithmetic("G8")
        zero_eq_one = self.chain(
            self.sym(self.integer("Zzero", self.natural(one), x=one)),
            self.congruence(self.sym(unit_eq), lambda t: self.ev(graph, t)),
            self.algebra("MH2", hom, f=graph, G=self.Nmul, H=self.Nmul),
            unit_eq,
        )
        contradiction = self.not_out(self.nat(11, self.natural(zero), n=zero),
                                     self.chain(self.sym(self.definition("1")), self.sym(zero_eq_one)))
        self.pair(multiplicative, self.not_in(self.close(hom, contradiction)))
        self.end("IZ5")

    def seed_natural_relation(self):
        a, b, c, d = map(self.atom, "abcd")
        members = self.begin("Z3")
        guards = tuple(self.nm_carrier(self.N, term, fact, reverse=True)
                       for term, fact in zip((a, b, c, d), members, strict=True))
        claim = self.completion("GR13", self.integer("IZ1"), self.integer("IZ2"), *guards, M=self.N)
        for first, second, other, left in ((a, d, self.multiply(self.N, c, b), True),
                                            (c, b, self.nadd(a, d), False)):
            claim = self.replace(self.law("G3", first, second), claim,
                                 lambda term: self.iff(self.parts(self.tokens(claim))[0],
                                                       self.eq(term, other) if left else self.eq(other, term)))
        self.end("Z3")

        members = self.begin("Z5")
        equiv = self.integer_equivalence()
        ab = self.pair_member(a, b, *members[:2])
        cd = self.pair_member(c, d, *members[2:])
        ec = self.quote("EC5", equiv, ab, cd, X=self.pairs, R=self.rel,
                        x=self.ordered(a, b), y=self.ordered(c, d))
        criterion = self.integer("Z3", *members)
        equal, cross = self.parts(self.parse(STATEMENTS["Z5"][2]))
        self.iff_in(
            self.by_assumption(equal, lambda fact: self.iff_out(criterion, self.iff_out(ec, fact))),
            self.by_assumption(cross, lambda fact: self.iff_out(ec, self.iff_out(criterion, fact, True), True)),
        )
        self.end("Z5")

    def integer_equivalence(self):
        equivalent = self.completion("GR2", self.integer("IZ1"), M=self.N)
        carrier_value = self.left(self.integer("Znat"))
        return self.replace(carrier_value, equivalent, lambda t: self.op("IsEquivRel", self.rel, self.square(t)))

    def pairs_are_set(self):
        sets = self.nat(4)
        return self.named(9, sets, sets, X=self.omega, Y=self.omega)

    def pairs_in_square(self, facts, a, b, c, d):
        return self.pair_in_square(self.pairs_are_set(), self.pairs,
                                   self.pair_member(a, b, *facts[:2]),
                                   self.pair_member(c, d, *facts[2:]),
                                   self.ordered(a, b), self.ordered(c, d))

    def pair_mult_coords(self, a, b, c, d):
        return (self.nadd(self.nmul(a, c), self.nmul(b, d)),
                self.nadd(self.nmul(a, d), self.nmul(b, c)))

    def components_in(self, carrier, set_carrier, membership, variables, derive):
        element, _ = self.parts(self.tokens(membership))
        statement = self.named(10, set_carrier, set_carrier, X=carrier, Y=carrier)
        witnesses = self.iff_out(self.ui(statement, element), membership)
        coords = tuple(map(self.atom, variables))
        return self.witness_many(witnesses, variables, lambda facts: derive(
            coords, self.ordered(*coords), *self.unpack(facts, 2),
        ))

    def seed_pair_mult_graph(self):
        variables = "abcd"
        terms = tuple(map(self.atom, variables))
        a, b, c, d = terms
        quad = self.ordered(self.ordered(a, b), self.ordered(c, d))
        coords = self.pair_mult_coords(*terms)
        output = self.ordered(*coords)
        domain = self.square(self.pairs)

        members = self.begin("Za0")
        sp = self.pairs_are_set()
        sd = self.named(9, sp, sp, X=self.pairs, Y=self.pairs)
        quad_member = self.pairs_in_square(members, *terms)
        output_member = self.pair_member(*coords, *(self.natural(term) for term in coords))
        self.pair_in_cartesian((sd, sp), domain, self.pairs, quad, output, quad_member, output_member)
        self.end("Za0")

        self.begin("Za")
        sp = self.pairs_are_set()
        sd = self.named(9, sp, sp, X=self.pairs, Y=self.pairs)
        definition = self.definition("ZPairMul")

        def bound(exists):
            def from_coords(witness):
                *members, equal = self.unpack(witness, 4)
                return self.replace(self.sym(equal), self.integer("Za0", *members),
                                    lambda term: self.member(term, self.op("×", domain, self.pairs)))

            return self.witness_many(exists, variables, from_coords)

        self.graph_relation(self.pair_mul, self.definition_predicate(definition, "q"),
                            domain, self.pairs, (sd, sp), bound, definition=definition)
        self.end("Za")

        y = self.atom("y")
        pair = self.ordered(quad, y)
        names = ("e", "h", "n", "u")
        fresh = tuple(map(self.atom, names))
        other_quad = self.ordered(self.ordered(*fresh[:2]), self.ordered(*fresh[2:]))
        other_output = self.ordered(*self.pair_mult_coords(*fresh))
        *members, set_y, equality = self.begin("Za″")
        equal = self.equal_coordinates(
            quad, y, other_quad, other_output,
            (self.set_ordered(*self.parts(quad)), set_y,
             self.set_ordered(*self.parts(other_quad)), self.set_ordered(*self.parts(other_output))),
            equality,
        )
        carrier = self.sym(self.left(self.integer("Znat")))
        groups = tuple(self.replace(carrier, member, lambda t: self.member(term, t))
                       for term, member in zip((*fresh, *terms), (*members[4:], *members[:4]), strict=True))
        components = self.completion("GRc", *groups, self.sym(self.left(equal)),
                                     M=self.N, **dict(zip("abcd", fresh, strict=True)),
                                     **dict(zip(names, terms, strict=True)))
        result = self.right(equal)
        for component, variable in zip(self.unpack(components, 3), names, strict=True):
            tokens = self.tokens(result)
            result = self.replace(component, result, lambda term: self.ps.compute_substituted_tokens(
                self.fid(tokens), self.sigma(terms={variable: term})))
        self.end("Za″")

        *members, set_y = self.begin("Za′")
        expansion = self.defined_membership(self.definition("ZPairMul"), "q", pair,
                                            self.left(self.predicate_body(self.integer("Za"))))
        _, condition = self.parts(self.tokens(expansion))
        _, witnesses = self.parts(condition)

        def forward(fact):
            def from_coords(witness):
                *other_members, equality = self.unpack(witness, 4)
                return self.integer("Za″", *members, *other_members, set_y, equality)

            return self.witness_many(self.right(self.iff_out(expansion, fact)), names, from_coords)

        def backward(equal):
            pair_equal = self.congruence(equal, lambda element: self.ordered(quad, element))
            exists = self.nested_witness(witnesses, tuple(zip(names, terms, strict=True)),
                                         self.conjoin(*members, pair_equal))
            return self.iff_out(expansion, self.pair(self.pair_element(quad, y), exists), True)

        self.iff_in(self.by_assumption(self.member(pair, self.pair_mul), forward),
                    self.by_assumption(self.eq(y, output), backward))
        self.end("Za′")

    def seed_pair_mult_values(self):
        self.begin("Z7")
        x, y = map(self.atom, "xy")
        so = self.nat(4)
        sp = self.pairs_are_set()
        domain = self.square(self.pairs)
        guard = self.assume(self.member(x, domain))

        def unique_at(point, coords, members):
            self.remember_naturals(*members)
            values = self.pair_mult_coords(*coords)
            output = self.ordered(*values)
            output_in = self.pair_member(*values, *(self.natural(term) for term in values))
            terms = dict(zip("abcd", coords, strict=True))
            condition = self.conj(self.member(y, self.pairs), self.member(self.ordered(point, y), self.pair_mul))
            hit = self.integer("Za′", *members, self.set_member(output_in), **terms, y=output)
            witness = self.pair(output_in, self.iff_out(hit, self.refl(output), True))

            def only(candidate):
                criterion = self.integer("Za′", *members, self.set_member(self.left(candidate)), **terms)
                return self.iff_out(criterion, self.right(candidate))

            law = self.gen(self.by_assumption(condition, only), "y")
            return self.cite("一意存在:導入", props={"φ¹": (condition, ("y",))},
                             terms={"t": output}, args=(witness, law))

        def decompose(coords, point, left_in, right_in, equality):
            def with_pairs(left, right):
                xy, xy_pair, ma, mb, eq_ab = left
                zw, zw_pair, mc, md, eq_cd = right
                argument = self.ordered(xy_pair, zw_pair)
                result = unique_at(argument, (*xy, *zw), (ma, mb, mc, md))
                both = self.chain(equality,
                                  self.congruence(eq_ab, lambda pair: self.ordered(pair, coords[1])),
                                  self.congruence(eq_cd, lambda pair: self.ordered(xy_pair, pair)))
                return self.replace(self.sym(both), result, lambda q: self.quant(
                    "∃!", "y", self.conj(self.member(y, self.pairs), self.member(self.ordered(q, y), self.pair_mul)),
                ))

            return self.components_in(self.omega, so, left_in, "ab", lambda *left:
                self.components_in(self.omega, so, right_in, "cd", lambda *right: with_pairs(left, right)))

        total = self.components_in(self.pairs, sp, guard, ("g", "h"), decompose)
        total = self.gen(self.close(guard, total), "x")
        self.iff_out(self.definition("IsMap", self.pair_mul, domain, self.pairs),
                     self.pair(self.integer("Za"), total), True)
        self.end("Z7")

        members = self.begin("Z8")
        a, b, c, d = terms = tuple(map(self.atom, "abcd"))
        quad = self.ordered(self.ordered(a, b), self.ordered(c, d))
        values = self.pair_mult_coords(*terms)
        output = self.ordered(*values)
        sp = self.pairs_are_set()
        sd = self.named(9, sp, sp, X=self.pairs, Y=self.pairs)
        quad_in = self.pairs_in_square(members, *terms)
        output_in = self.pair_member(*values, *(self.natural(term) for term in values))
        hit = self.integer("Za′", *members, self.set_member(output_in), y=output)
        graph = self.named(35, sd, sp, self.integer("Z7"), quad_in,
                           f=self.pair_mul, X=domain, Y=self.pairs, x=quad, y=output)
        self.iff_out(graph, self.pair(output_in, self.iff_out(hit, self.refl(output), True)))
        self.end("Z8")

    def seed_four_sum(self):
        members = self.begin("Zd")
        a, b, c, d = terms = tuple(map(self.atom, "abcd"))
        commutative = self.integer("IZ1")
        carrier = self.sym(self.left(self.integer("Znat")))
        in_carrier = tuple(self.replace(carrier, member, lambda t: self.member(term, t))
                           for term, member in zip(terms, members, strict=True))
        interchange = self.algebra("CM4", commutative, *in_carrier, G=self.N, **dict(zip("xyzw", terms)))

        def expanded(x, y, z, w):
            return self.chain(
                self.congruence(self.law("G3", x, y), lambda t: self.multiply(self.N, t, self.multiply(self.N, z, w))),
                self.congruence(self.law("G3", z, w), lambda t: self.multiply(self.N, self.nadd(x, y), t)),
                self.law("G3", self.nadd(x, y), self.nadd(z, w)),
            )

        self.chain(self.sym(expanded(a, b, c, d)), interchange, expanded(a, c, b, d))
        self.end("Zd")

    def four_sum(self, a, b, c, d):
        return self.integer("Zd", *(self.natural(t) for t in (a, b, c, d)), a=a, b=b, c=c, d=d)

    def pair_value(self, a, b, c, d):
        return self.integer("Z8", *(self.natural(t) for t in (a, b, c, d)), a=a, b=b, c=c, d=d)

    def pair_ev(self, x, y):
        return self.ev(self.pair_mul, self.ordered(x, y))

    def related(self, x, y):
        return self.member(self.ordered(x, y), self.rel)

    def seed_pair_mult_compatibility(self):
        a, b, c, d, e, h, n, u = map(self.atom, "abcdehnu")
        *_, cross = self.begin("Zb")
        ac, bd, ed, hc, ec, hd, ad, bc = (
            self.nmul(x, y) for x, y in ((a, c), (b, d), (e, d), (h, c), (e, c), (h, d), (a, d), (b, c))
        )
        left = self.chain(
            self.congruence(self.law("A5", ed, hc), lambda t: self.nadd(self.nadd(ac, bd), t)),
            self.four_sum(ac, bd, hc, ed),
        )
        right = self.chain(
            self.congruence(self.law("A5", ad, bc), lambda t: self.nadd(self.nadd(ec, hd), t)),
            self.four_sum(ec, hd, bc, ad),
        )
        cross_swapped = self.chain(self.law("A5", b, e), self.sym(cross), self.law("A5", a, h))

        def distribute(x, y, p, q, factor, same):
            return self.chain(self.sym(self.law("M5", x, y, factor)),
                              self.congruence(same, lambda t: self.nmul(t, factor)),
                              self.law("M5", p, q, factor))

        self.chain(left,
                   self.congruence(distribute(a, h, e, b, c, cross),
                                   lambda t: self.nadd(t, self.nadd(bd, ed))),
                   self.congruence(distribute(b, e, h, a, d, cross_swapped),
                                   lambda t: self.nadd(self.nadd(ec, bc), t)),
                   self.sym(right))
        self.end("Zb")

        *members, relation = self.begin("Zc")
        coords, other = self.pair_mult_coords(a, b, c, d), self.pair_mult_coords(e, h, c, d)
        criterion = self.integer("Z3", *members[:2], *members[4:], c=e, d=h)
        equal = self.integer("Zb", *members, self.iff_out(criterion, relation))
        target = self.integer("Z3", *(self.natural(t) for t in (*coords, *other)),
                              **dict(zip("abcd", (*coords, *other), strict=True)))
        related = self.iff_out(target, equal, True)
        second = self.pair_ev(self.ordered(e, h), self.ordered(c, d))
        result = self.replace(self.sym(self.pair_value(e, h, c, d)), related,
                              lambda t: self.related(self.ordered(*coords), t))
        self.replace(self.sym(self.pair_value(a, b, c, d)), result, lambda t: self.related(t, second))
        self.end("Zc")

        self.begin("Zc′")
        ad, bc = self.nmul(a, d), self.nmul(b, c)
        ca, db, cb, da = (self.nmul(x, y) for x, y in ((c, a), (d, b), (c, b), (d, a)))
        self.chain(
            self.pair_value(a, b, c, d),
            self.congruence(self.law("M7", a, c), lambda t: self.ordered(
                self.nadd(t, self.nmul(b, d)), self.nadd(ad, bc))),
            self.congruence(self.law("M7", b, d), lambda t: self.ordered(self.nadd(ca, t), self.nadd(ad, bc))),
            self.congruence(self.law("M7", a, d), lambda t: self.ordered(self.nadd(ca, db), self.nadd(t, bc))),
            self.congruence(self.law("M7", b, c), lambda t: self.ordered(self.nadd(ca, db), self.nadd(da, t))),
            self.congruence(self.law("A5", da, cb), lambda t: self.ordered(self.nadd(ca, db), t)),
            self.sym(self.pair_value(c, d, a, b)),
        )
        self.end("Zc′")

        self.begin("Zcp")
        coords = self.pair_mult_coords(a, b, c, d)
        output = self.pair_member(*coords, *(self.natural(t) for t in coords))
        self.replace(self.sym(self.pair_value(a, b, c, d)), output, lambda t: self.member(t, self.pairs))
        self.end("Zcp")

        *members, left, right = self.begin("Zc″")
        ab, cd, eh, nu = (self.ordered(*coords) for coords in ((a, b), (c, d), (e, h), (n, u)))
        first = self.integer("Zc", *members[:6], left)
        second = self.integer("Zc", *members[2:4], *members[4:6], *members[6:8], right,
                              a=c, b=d, c=e, d=h, e=n, h=u)
        backwards = self.integer("Zc′", *members[2:6], a=c, b=d, c=e, d=h)
        second = self.replace(backwards, second, lambda t: self.related(t, self.pair_ev(nu, eh)))
        backwards = self.integer("Zc′", *members[6:8], *members[4:6], a=n, b=u, c=e, d=h)
        second = self.replace(backwards, second, lambda t: self.related(self.pair_ev(eh, cd), t))
        self.quote("ER5", self.integer_equivalence(),
                   self.integer("Zcp", *members[:4]),
                   self.integer("Zcp", *members[4:6], *members[2:4], a=e, b=h),
                   self.integer("Zcp", *members[4:], a=e, b=h, c=n, d=u),
                   first, second, X=self.pairs, R=self.rel,
                   x=self.pair_ev(ab, cd), y=self.pair_ev(eh, cd), z=self.pair_ev(eh, nu))
        self.end("Zc″")

    def seed_pair_mult_congruence(self):
        self.begin("Z9")
        points = tuple(map(self.atom, "xyzw"))
        x, y, z, w = points
        guards = tuple(self.assume(self.member(point, self.pairs)) for point in points)
        xy, zw = self.assume(self.related(x, y)), self.assume(self.related(z, w))

        def replace_pairs(left, middle, right, last):
            _, ab, ma, mb, eq_a = left
            _, eh, me, mh, eq_b = middle
            _, cd, mc, md, eq_c = right
            _, nu, mn, mu, eq_d = last
            related_l = self.replace(eq_b, self.replace(eq_a, xy, lambda t: self.related(t, y)),
                                     lambda t: self.related(ab, t))
            related_r = self.replace(eq_d, self.replace(eq_c, zw, lambda t: self.related(t, w)),
                                     lambda t: self.related(cd, t))
            result = self.integer("Zc″", ma, mb, mc, md, me, mh, mn, mu, related_l, related_r)
            for equality, predicate in (
                (eq_a, lambda t: self.related(self.pair_ev(t, cd), self.pair_ev(eh, nu))),
                (eq_b, lambda t: self.related(self.pair_ev(x, cd), self.pair_ev(t, nu))),
                (eq_c, lambda t: self.related(self.pair_ev(x, t), self.pair_ev(y, nu))),
                (eq_d, lambda t: self.related(self.pair_ev(x, z), self.pair_ev(y, t))),
            ):
                result = self.replace(self.sym(equality), result, predicate)
            return result

        so = self.nat(4)
        variables = ("ab", "eh", "cd", "nu")

        def decompose(index, pairs):
            if index == len(points):
                return replace_pairs(*pairs)
            return self.components_in(self.omega, so, guards[index], variables[index],
                                      lambda *pair: decompose(index + 1, (*pairs, pair)))

        compatible = self.close_all((*guards, xy, zw), decompose(0, ()), "xyzw")
        self.quote("CG4", self.integer_equivalence(), self.integer("Z7"), compatible,
                   X=self.pairs, R=self.rel, f=self.pair_mul)
        self.end("Z9")

    def quotient_mult(self):
        return self.quote("QO1", self.integer("Z9"), X=self.pairs, R=self.rel, f=self.pair_mul)

    def seed_projections(self):
        group_car = self.carrier(self.gr)
        group_opr = self.op("Opr", self.gr)
        quotient = self.op("Quot", self.pairs, self.rel)
        self.begin("Zsets")
        group = self.abelian("AG1", self.completion("GR10", self.integer("IZ1"), M=self.N), G=self.gr)
        semigroup = self.algebra(12, self.group(16, group, G=self.gr), G=self.gr)
        set_car = self.algebra(5, semigroup, G=self.gr)
        set_add = self.graph_is_set(self.algebra(6, semigroup, G=self.gr), group_opr,
                                    self.square(group_car), group_car)
        set_mul = self.graph_is_set(self.quotient_mult(), self.qmul, self.square(quotient), quotient)
        self.conjoin(set_car, set_add, set_mul)
        self.end("Zsets")

        order = self.atom("LeqZ")
        self.seed_order_relation("LeqZ", group_car, "xy", "Zrel", "ZsetsOrd",
                                 lambda: self.left(self.integer("Zsets")))

        for key, rule, symbol, rhs in (
            ("Z1", "ORS1", "Car", group_car), ("Z10", "ORS2", "Opr", self.qmul),
            ("ZaddProjection", "ORS3", "AddOpr", group_opr), ("ZO2", "ORS4", "OrdRel", order),
        ):
            self.begin(key)
            sets = self.unpack(self.integer("Zsets"), 2)
            projection = self.ordered_ring(rule, *sets, self.integer("ZsetsOrd"),
                                           X=group_car, a=group_opr, m=self.qmul, O=order)
            self.replace(self.sym(self.definition("ℤ")), projection, lambda t: self.eq(self.op(symbol, t), rhs))
            self.end(key)

        self.begin("Z2")
        add_eq = self.integer("ZaddProjection")
        raw_car = self.carrier(self.N)
        raw_pairs = self.square(raw_car)
        gr_op = self.op("GrOp", self.N)
        raw_quot = self.op("Quot", raw_pairs, self.rel)
        raw_op = self.op("QuotOp", gr_op, raw_pairs, self.rel)
        congruence = self.completion("GR5", self.integer("IZ1"), M=self.N)
        mapped = self.quote("QO1", congruence, X=raw_pairs, R=self.rel, f=gr_op)
        raw_set_op = self.graph_is_set(mapped, raw_op, self.square(raw_quot), raw_quot)
        raw_set_car = self.quote("QT1", self.completion("GR2", self.integer("IZ1"), M=self.N),
                                 X=raw_pairs, R=self.rel)
        raw_eq = self.definition("Groth", self.N)
        opr_projection = self.algebra(2, raw_set_car, raw_set_op, X=raw_quot, m=raw_op)
        opr_projection = self.replace(self.sym(raw_eq), opr_projection, lambda t: self.eq(self.op("Opr", t), raw_op))
        self.chain(
            self.congruence(self.integer("Z1"), lambda t: self.op("mag", t, self.op("AddOpr", self.Z))),
            self.congruence(add_eq, lambda t: self.op("mag", group_car, t)),
            self.congruence(self.completion("GR6", self.integer("IZ1"), M=self.N),
                            lambda t: self.op("mag", t, group_opr)),
            self.congruence(opr_projection, lambda t: self.op("mag", raw_quot, t)),
            self.sym(raw_eq),
        )
        self.end("Z2")

        self.begin("Zred")
        x, y = map(self.atom, "xy")
        set_car = self.replace(self.sym(self.integer("Z1")), self.left(self.integer("Zsets")), self.isset)
        self.chain(self.congruence(self.sym(self.integer("Z2")), lambda t: self.multiply(t, x, y)),
                   self.ring("AD1", set_car, R=self.Z))
        self.end("Zred")

        self.begin("Zmulmap")
        graph = self.quotient_mult()
        graph = self.replace(self.sym(self.integer("Z10")), graph,
                             lambda t: self.op("IsMap", t, self.square(quotient), quotient))
        raw_carrier_eq = self.completion("GR6", self.integer("IZ1"), M=self.N)
        quotient_eq = self.replace(self.left(self.integer("Znat")), raw_carrier_eq,
                                   lambda t: self.eq(group_car, self.op("Quot", self.square(t), self.rel)))
        self.replace(self.sym(self.trans(self.integer("Z1"), quotient_eq)), graph,
                     lambda t: self.op("IsMap", self.op("Opr", self.Z), self.square(t), t))
        self.end("Zmulmap")

    def seed_class_operations(self):
        a, b, c, d, z = map(self.atom, "abcdz")
        self.begin("Z4")
        iff = self.completion("GR7", self.integer("IZ1"), M=self.N)
        _, body = self.parts(self.tokens(iff))
        iff = self.replace(self.sym(self.integer("Z1")), iff, lambda t: self.iff(self.member(z, t), body))
        def criteria(carrier):
            return self.iff(self.member(z, self.car), self.some("a", self.some("b", self.conj(
                self.member(a, carrier), self.conj(self.member(b, carrier), self.eq(z, self.zclass(a, b))),
            ))))

        self.replace(self.left(self.integer("Znat")), iff, criteria)
        self.end("Z4")

        ma, mb = self.begin("Zmember")
        element = self.zclass(a, b)
        criterion = self.integer("Z4", z=element)
        _, body = self.parts(self.tokens(criterion))
        exists = self.nested_witness(body, (("e", a), ("h", b)), self.conjoin(ma, mb, self.refl(element)))
        self.iff_out(criterion, exists, True)
        self.end("Zmember")

        members = self.begin("Z6")
        guards = tuple(self.nm_carrier(self.N, t, fact, reverse=True)
                       for t, fact in zip((a, b, c, d), members, strict=True))
        self.chain(
            self.sym(self.integer("Zred", x=self.zclass(a, b), y=self.zclass(c, d))),
            self.completion("GR9", self.integer("IZ1"), *guards, M=self.N),
            self.congruence(self.law("G3", a, c), lambda t: self.zclass(t, self.multiply(self.N, b, d))),
            self.congruence(self.law("G3", b, d), lambda t: self.zclass(self.nadd(a, c), t)),
        )
        self.end("Z6")

        ma, mb, mc, md = self.begin("Z11")
        ab, cd = self.zclass(a, b), self.zclass(c, d)
        self.chain(
            self.definition("op", self.Z, ab, cd),
            self.congruence(self.integer("Z10"), lambda t: self.ev(t, self.ordered(ab, cd))),
            self.quote("QO2", self.integer("Z9"), self.pair_member(a, b, ma, mb), self.pair_member(c, d, mc, md),
                       X=self.pairs, R=self.rel, f=self.pair_mul, x=self.ordered(a, b), y=self.ordered(c, d)),
            self.congruence(self.pair_value(a, b, c, d), lambda t: self.op("EqClass", self.rel, t)),
        )
        self.end("Z11")

        self.begin("Z12")
        unit = self.op("unit", self.N)
        unit_eq = self.arithmetic("G7")
        self.chain(
            self.definition("zero", self.Z),
            self.congruence(self.integer("Z2"), lambda t: self.op("unit", t)),
            self.completion("GR11", self.integer("IZ1"), M=self.N),
            self.congruence(unit_eq, lambda t: self.zclass(t, unit)),
            self.congruence(unit_eq, lambda t: self.zclass(self.nzero, t)),
        )
        self.end("Z12")

        ma, mb = self.begin("Z14")
        self.chain(
            self.definition("neg", self.Z, self.zclass(a, b)),
            self.congruence(self.integer("Z2"), lambda t: self.inverse(t, self.zclass(a, b))),
            self.completion("GR12", self.integer("IZ1"), self.nm_carrier(self.N, a, ma, reverse=True),
                            self.nm_carrier(self.N, b, mb, reverse=True), M=self.N),
        )
        self.end("Z14")

    def zadd(self, a, b):
        return self.add(self.Z, a, b)

    def zmul(self, a, b):
        return self.multiply(self.Z, a, b)

    def image(self, a):
        return self.ev(self.iota, a)

    def class_member(self, a, b):
        return self.integer("Zmember", self.natural(a), self.natural(b), a=a, b=b)

    def class_value(self, key, a, b, c, d):
        return self.integer(key, *(self.natural(t) for t in (a, b, c, d)),
                            a=a, b=b, c=c, d=d)

    def with_integer_classes(self, members, expression, derive, names=("ab", "cd", "eh")):
        """Prove an equation on classes, then transport it to the given integers."""
        points = tuple(self.parts(self.tokens(fact))[0] for fact in members)

        def use_next(index, coords, representatives, equalities):
            if index == len(points):
                result = derive(*coords)
                for pos, equal in enumerate(equalities):
                    result = self.replace(self.sym(equal), result,
                                          lambda t: expression(*points[:pos], t, *representatives[pos+1:]))
                return result

            variable_pair = names[index]
            a, b = map(self.atom, variable_pair)
            criterion = self.integer("Z4", z=points[index])

            def use(witness):
                ma, mb, equal = self.unpack(witness, 2)
                self.remember_naturals(ma, mb)
                return use_next(index + 1, (*coords, a, b), (*representatives, self.zclass(a, b)),
                                (*equalities, equal))

            return self.witness_many(self.iff_out(criterion, members[index]), variable_pair, use)

        return use_next(0, (), (), ())

    def seed_commutation(self):
        self.begin("ZcommClass")
        a, b, c, d = map(self.atom, "abcd")
        left_value = self.pair_value(a, b, c, d)
        right_value = self.pair_value(c, d, a, b)
        commutes = self.class_value("Zc′", a, b, c, d)
        out = self.chain(self.sym(left_value), commutes, right_value)
        self.chain(self.class_value("Z11", a, b, c, d),
                   self.congruence(out, lambda t: self.op("EqClass", self.rel, t)),
                   self.sym(self.class_value("Z11", c, d, a, b)))
        self.end("ZcommClass")

        members = self.begin("Zcomm")
        self.with_integer_classes(members, lambda x, y: self.eq(self.zmul(x, y), self.zmul(y, x)),
                                  lambda *terms: self.class_value("ZcommClass", *terms))
        self.end("Zcomm")

    def seed_integer_identity(self):
        a, b, x = map(self.atom, "abx")
        one, zero = self.none, self.nzero
        self.begin("Zidentity")
        zero_b = self.nmul(zero, b)
        one_b, zero_a = self.nmul(one, b), self.nmul(zero, a)

        def normalize(u, x, y):
            return self.chain(
                self.congruence(self.law("M2", x), lambda v: self.nadd(v, u)),
                self.congruence(self.law("M1", y), lambda v: self.nadd(x, v)),
                self.law("D1", x),
            )

        self.chain(
            self.class_value("Z11", one, zero, a, b),
            self.congruence(normalize(zero_b, a, b), lambda t: self.zclass(t, self.nadd(one_b, zero_a))),
            self.congruence(normalize(zero_a, b, a), lambda t: self.zclass(a, t)),
        )
        self.end("Zidentity")

        for key, rule in (("Z13", 16), ("Zf", 17)):
            self.begin(key)
            identity = self.zclass(one, zero)
            identity_in = self.class_member(one, zero)
            mx = self.assume(self.member(x, self.car))
            left = self.with_integer_classes((mx,), lambda t: self.eq(self.zmul(identity, t), t),
                                             lambda a, b: self.integer(
                                                 "Zidentity", self.natural(a), self.natural(b), a=a, b=b))
            right = self.trans(self.integer("Zcomm", mx, identity_in, y=identity), left)
            laws = self.gen(self.close(mx, self.pair(left, right)), "x")
            self.algebra(rule, self.integer("Ze"), identity_in, laws, G=self.Z, u=identity)
            self.end(key)

        self.begin("Znonzero")
        equal = self.assume(self.eq(one, zero))
        contradiction = self.not_out(self.nat(11, self.natural(zero), n=zero),
                                     self.trans(self.sym(self.definition("1")), equal))
        self.not_in(self.close(equal, contradiction))
        self.end("Znonzero")

        self.begin("Z17")
        equal_z = self.assume(self.eq(self.zero(self.Z), self.op("unit", self.Z)))
        representatives = self.chain(self.sym(self.integer("Z12")), equal_z, self.integer("Z13"))
        criterion = self.class_value("Z5", zero, zero, one, zero)
        cross = self.iff_out(criterion, representatives)
        bad = self.chain(self.sym(self.law("D1", zero)), cross, self.law("D1", one))
        self.not_in(self.close(equal_z, self.not_out(self.integer("Znonzero"), self.sym(bad))))
        self.end("Z17")

    def seed_embedding(self):
        n, m = map(self.atom, "nm")
        zero, one = self.nzero, self.none
        mn, = self.begin("E1")
        self.chain(
            self.congruence(self.definition("ιℤ"), lambda t: self.ev(t, n)),
            self.completion("GR14", self.integer("IZ1"), self.nm_carrier(self.N, n, mn, reverse=True),
                            M=self.N, x=n),
            self.congruence(self.arithmetic("G7"), lambda t: self.zclass(n, t)),
        )
        self.end("E1")

        self.begin("E2")
        injection = self.completion("GR16", self.integer("IZ1"), self.integer("IZ2"), M=self.N)
        injection = self.replace(self.sym(self.definition("ιℤ")), injection,
                                 lambda t: self.op("IsInjection", t, self.carrier(self.N), self.carrier(self.gr)))
        injection = self.replace(self.left(self.integer("Znat")), injection,
                                 lambda t: self.op("IsInjection", self.iota, t, self.carrier(self.gr)))
        self.replace(self.sym(self.integer("Z1")), injection,
                     lambda t: self.op("IsInjection", self.iota, self.omega, t))
        self.end("E2")

        for key, z_rule, operation, z_operation in (
            ("E3", "Z6", self.nadd, self.zadd), ("E4", "Z11", self.nmul, self.zmul),
        ):
            mn, mm = self.begin(key)
            i_n, i_m, i_value = (self.integer("E1", self.natural(t), n=t) for t in (n, m, operation(n, m)))
            if key == "E3":
                classes = self.congruence(self.law("D1", zero), lambda t: self.zclass(self.nadd(n, m), t))
            else:
                first, second = self.pair_mult_coords(n, zero, m, zero)
                value = self.nmul(n, m)
                left = self.chain(self.congruence(self.law("D3", zero), lambda t: self.nadd(value, t)),
                                  self.law("D1", value))
                right = self.chain(self.congruence(self.law("D3", n), lambda t: self.nadd(t, self.nmul(zero, m))),
                                   self.congruence(self.law("M1", m), lambda t: self.nadd(zero, t)),
                                   self.law("D1", zero))
                classes = self.chain(self.congruence(left, lambda t: self.zclass(t, second)),
                                     self.congruence(right, lambda t: self.zclass(value, t)))
            self.chain(
                i_value, self.sym(classes), self.sym(self.class_value(z_rule, n, zero, m, zero)),
                self.congruence(self.sym(i_n), lambda t: z_operation(t, self.zclass(m, zero))),
                self.congruence(self.sym(i_m), lambda t: z_operation(self.image(n), t)),
            )
            self.end(key)

        for key, t, projection in (("E5", zero, "Z12"), ("E6", one, "Z13")):
            self.begin(key)
            self.trans(self.integer("E1", self.natural(t), n=t), self.sym(self.integer(projection)))
            self.end(key)

        self.begin("E7")
        hom = self.completion("GR15", self.integer("IZ1"), M=self.N)
        hom = self.replace(self.sym(self.definition("ιℤ")), hom,
                           lambda t: self.op("IsMonoidHom", t, self.N, self.gr))
        self.replace(self.sym(self.integer("Z2")), hom, lambda t: self.op("IsMonoidHom", self.iota, self.N, t))
        self.end("E7")

        self.begin("E8")
        map_fact = self.quote("IJ1", self.integer("E2"), f=self.iota, X=self.omega, Y=self.car)
        map_fact = self.replace(self.sym(self.right(self.integer("Znat"))), map_fact,
                               lambda t: self.op("IsMap", self.iota, t, self.car))
        unit = self.replace(self.sym(self.arithmetic("G8")), self.integer("E6"),
                            lambda t: self.eq(self.image(t), self.op("unit", self.Z)))
        x, y = map(self.atom, "xy")

        def preserves(mx, my):
            self.remember_naturals(self.nm_carrier(self.Nmul, x, mx), self.nm_carrier(self.Nmul, y, my))
            return self.trans(self.congruence(self.law("G4", x, y), self.image),
                              self.integer("E4", self.natural(x), self.natural(y), n=x, m=y))

        law = self.on_product(self.carrier(self.Nmul), preserves)
        self.algebra("MH4", map_fact, unit, law, f=self.iota, G=self.Nmul, H=self.Z)
        self.end("E8")

    def seed_embedding_difference(self):
        z, a, b = map(self.atom, "zab")
        member, = self.begin("E9")
        target = self.parse(STATEMENTS["E9"][2])
        exists = self.iff_out(self.integer("Z4"), member)

        def use(witness):
            ma, mb, equivalent = self.unpack(witness, 2)
            difference = self.completion("GR17", self.integer("IZ1"),
                                         self.nm_carrier(self.N, a, ma, reverse=True),
                                         self.nm_carrier(self.N, b, mb, reverse=True), M=self.N)
            gr_map = self.op("GrMap", self.N)
            ia, ib = self.ev(gr_map, a), self.ev(gr_map, b)
            neg = self.negative(self.Z, ib)
            neg_eq = self.trans(self.definition("neg", self.Z, ib),
                                self.congruence(self.integer("Z2"), lambda t: self.inverse(t, ib)))
            definition = self.sym(self.definition("ιℤ"))
            equation = self.chain(
                equivalent, difference,
                self.integer("Zred", x=ia, y=self.inverse(self.gr, ib)),
                self.congruence(self.sym(neg_eq), lambda t: self.zadd(ia, t)),
                self.congruence(definition, lambda t: self.zadd(self.ev(t, a), neg)),
                self.congruence(definition, lambda t: self.zadd(self.image(a), self.negative(self.Z, self.ev(t, b)))),
            )
            return self.nested_witness(target, (("n", a), ("m", b)), self.conjoin(ma, mb, equation))

        self.witness_many(exists, "ab", use)
        self.end("E9")

        self.begin("E10")
        subset = self.assume(self.subset(self.omega, self.car))
        zero = self.nzero
        in_carrier = self.subset_at(subset, zero, self.natural(zero))
        exists = self.iff_out(self.integer("Z4", z=zero), in_carrier)

        def nonempty(witness):
            ma, mb, equal = self.unpack(witness, 2)
            representative = self.ordered(a, b)
            belongs = self.quote("EC3", self.integer_equivalence(), self.pair_member(a, b, ma, mb),
                                 X=self.pairs, R=self.rel, x=representative)
            empty = self.replace(self.trans(self.sym(equal), self.definition("0")), belongs,
                                 lambda t: self.member(representative, t))
            return self.not_out(self.ui(self.cite("ZF:空集合は元を持たない"), representative), empty)

        self.not_in(self.close(subset, self.witness_many(exists, "ab", nonempty)))
        self.end("E10")

    def seed_associativity_calculation(self):
        a, b, c, d, e, h = map(self.atom, "abcdeh")
        self.begin("Zi")
        ac, bd, ad, bc = (self.nmul(x, y) for x, y in ((a, c), (b, d), (a, d), (b, c)))
        ace, bde, adh, bch = (self.nmul(x, y) for x, y in ((ac, e), (bd, e), (ad, h), (bc, h)))
        ce, dh, ch, de = (self.nmul(x, y) for x, y in ((c, e), (d, h), (c, h), (d, e)))
        ace_r, adh_r, bch_r, bde_r = (self.nmul(x, y) for x, y in ((a, ce), (a, dh), (b, ch), (b, de)))
        self.chain(
            self.congruence(self.law("M5", ac, bd, e), lambda t: self.nadd(t, self.nmul(self.nadd(ad, bc), h))),
            self.congruence(self.law("M5", ad, bc, h), lambda t: self.nadd(self.nadd(ace, bde), t)),
            self.four_sum(ace, bde, adh, bch),
            self.congruence(self.law("A5", bde, bch), lambda t: self.nadd(self.nadd(ace, adh), t)),
            self.congruence(self.law("M6", a, c, e), lambda t: self.nadd(self.nadd(t, adh), self.nadd(bch, bde))),
            self.congruence(self.law("M6", a, d, h), lambda t: self.nadd(self.nadd(ace_r, t), self.nadd(bch, bde))),
            self.congruence(self.law("M6", b, c, h), lambda t: self.nadd(self.nadd(ace_r, adh_r), self.nadd(t, bde))),
            self.congruence(self.law("M6", b, d, e), lambda t: self.nadd(self.nadd(ace_r, adh_r), self.nadd(bch_r, t))),
            self.congruence(self.sym(self.law("M4", a, ce, dh)), lambda t: self.nadd(t, self.nadd(bch_r, bde_r))),
            self.congruence(self.sym(self.law("M4", b, ch, de)), lambda t: self.nadd(self.nmul(a, self.nadd(ce, dh)), t)),
        )
        self.end("Zi")

        members = self.begin("Zj")
        ab, eh = self.zclass(a, b), self.zclass(e, h)
        mid_l, mid_r = self.pair_mult_coords(a, b, c, d), self.pair_mult_coords(c, d, e, h)
        right_coords = self.pair_mult_coords(a, b, *mid_r)
        left_coords = self.pair_mult_coords(*mid_l, e, h)
        first = self.integer("Zi", *members)
        second = self.integer("Zi", *members[:4], *reversed(members[4:]), e=h, h=e)
        self.chain(
            self.congruence(self.class_value("Z11", a, b, c, d), lambda t: self.zmul(t, eh)),
            self.class_value("Z11", *mid_l, e, h),
            self.congruence(first, lambda t: self.zclass(t, left_coords[1])),
            self.congruence(second, lambda t: self.zclass(right_coords[0], t)),
            self.sym(self.class_value("Z11", a, b, *mid_r)),
            self.congruence(self.sym(self.class_value("Z11", c, d, e, h)), lambda t: self.zmul(ab, t)),
        )
        self.end("Zj")

        self.begin("Ze")

        def on_classes(mx, my, mz):
            return self.with_integer_classes(
                (mx, my, mz), lambda x, y, z: self.eq(self.zmul(self.zmul(x, y), z), self.zmul(x, self.zmul(y, z))),
                lambda *terms: self.integer("Zj", *(self.natural(t) for t in terms)),
            )

        assoc = self.on_triple(self.car, on_classes)
        set_carrier = self.replace(self.sym(self.integer("Z1")), self.left(self.integer("Zsets")), self.isset)
        self.algebra(9, set_carrier, self.integer("Zmulmap"), assoc, G=self.Z)
        self.end("Ze")

    def seed_distributivity_calculation(self):
        a, b, c, d, e, h = map(self.atom, "abcdeh")
        self.begin("Zk")
        ac, ae, bd, bh = (self.nmul(x, y) for x, y in ((a, c), (a, e), (b, d), (b, h)))
        self.chain(
            self.congruence(self.law("M4", a, c, e), lambda t: self.nadd(t, self.nmul(b, self.nadd(d, h)))),
            self.congruence(self.law("M4", b, d, h), lambda t: self.nadd(self.nadd(ac, ae), t)),
            self.four_sum(ac, ae, bd, bh),
        )
        self.end("Zk")

        members = self.begin("Zl")
        ab, cd = self.zclass(a, b), self.zclass(c, d)
        sum_yz = self.nadd(c, e), self.nadd(d, h)
        ac, ae = self.pair_mult_coords(a, b, c, d), self.pair_mult_coords(a, b, e, h)
        left = self.pair_mult_coords(a, b, *sum_yz)
        right_first = self.nadd(ac[0], ae[0])
        first = self.integer("Zk", *members)
        second = self.integer("Zk", *members[:2], members[3], members[2], members[5], members[4],
                              c=d, d=c, e=h, h=e)
        self.chain(
            self.congruence(self.class_value("Z6", c, d, e, h), lambda t: self.zmul(ab, t)),
            self.class_value("Z11", a, b, *sum_yz),
            self.congruence(first, lambda t: self.zclass(t, left[1])),
            self.congruence(second, lambda t: self.zclass(right_first, t)),
            self.sym(self.class_value("Z6", *ac, *ae)),
            self.congruence(self.sym(self.class_value("Z11", a, b, c, d)), lambda t: self.zadd(t, self.zclass(*ae))),
            self.congruence(self.sym(self.class_value("Z11", a, b, e, h)), lambda t: self.zadd(self.zmul(ab, cd), t)),
        )
        self.end("Zl")

    def seed_ring_laws(self):
        x, y, z = map(self.atom, "xyz")
        guards = self.begin("Zg")
        self.with_integer_classes(
            guards, lambda x, y, z: self.eq(self.zmul(x, self.zadd(y, z)), self.zadd(self.zmul(x, y), self.zmul(x, z))),
            lambda *terms: self.integer("Zl", *(self.natural(t) for t in terms)),
        )
        self.end("Zg")

        members = self.begin("Zaddclosed")

        def belongs(a, b, c, d):
            first, second = self.nadd(a, c), self.nadd(b, d)
            return self.replace(self.sym(self.class_value("Z6", a, b, c, d)), self.class_member(first, second),
                                lambda t: self.member(t, self.car))

        self.with_integer_classes(members, lambda x, y: self.member(self.zadd(x, y), self.car), belongs)
        self.end("Zaddclosed")

        mx, my, mz = self.begin("Zh")
        xy = self.zadd(x, y)
        self.chain(
            self.integer("Zcomm", self.integer("Zaddclosed", mx, my), mz, x=xy, y=z),
            self.integer("Zg", mz, mx, my, x=z, y=x, z=y),
            self.congruence(self.integer("Zcomm", mz, mx, x=z, y=x), lambda t: self.zadd(t, self.zmul(z, y))),
            self.congruence(self.integer("Zcomm", mz, my, x=z), lambda t: self.zadd(self.zmul(x, z), t)),
        )
        self.end("Zh")

        self.begin("Z15")
        abelian = self.replace(self.sym(self.integer("Z2")),
                               self.completion("GR10", self.integer("IZ1"), M=self.N),
                               lambda t: self.op("IsAbelianGroup", t))
        distribution = self.on_triple(self.car, lambda *members:
            self.pair(self.integer("Zg", *members), self.integer("Zh", *members)))
        self.ring("R5", abelian, self.integer("Zf"), distribution, R=self.Z)
        self.end("Z15")

        self.begin("Z16")
        commutes = self.on_product(self.car, lambda mx, my: self.integer("Zcomm", mx, my))
        self.ring("CR3", self.integer("Z15"), commutes, R=self.Z)
        self.end("Z16")

    def seed_balanced_classes(self):
        a, b = map(self.atom, "ab")
        zero = self.nzero
        ma, mb = self.begin("Zm")
        sum_ab, sum_b0 = self.nadd(a, b), self.nadd(b, zero)
        cross = self.chain(self.law("D1", sum_ab),
                           self.congruence(self.sym(self.law("D1", b)), lambda t: self.nadd(a, t)))
        equal = self.iff_out(self.class_value("Z5", sum_ab, sum_b0, a, zero), cross, True)
        self.chain(
            self.congruence(self.integer("E1", mb, n=b), lambda t: self.zadd(self.zclass(a, b), t)),
            self.class_value("Z6", a, b, b, zero), equal, self.sym(self.integer("E1", ma, n=a)),
        )
        self.end("Zm")

        n = self.atom("n")
        mn, = self.begin("Zimage")
        self.replace(self.sym(self.integer("E1", mn)), self.class_member(n, zero),
                     lambda t: self.member(t, self.car))
        self.end("Zimage")

        m, x, y = map(self.atom, "mxy")
        map_fact, mx, my = self.begin("ZmapValue")
        sc = self.integer_carrier_set()
        domain = self.square(self.car)
        sd = self.named(9, sc, sc, X=self.car, Y=self.car)
        pair = self.pair_in_square(sc, self.car, mx, my, x, y)
        self.left(self.cite("写像:値の所属", args=(sd, sc, map_fact, pair),
                            terms={"X": domain, "Y": self.car, "f": m, "x": self.ordered(x, y)}))
        self.end("ZmapValue")

    def integer_carrier_set(self):
        return self.replace(self.sym(self.integer("Z1")), self.left(self.integer("Zsets")), self.isset)

    def mult_graph_value(self, m, x, y):
        return self.ev(m, self.ordered(x, y))

    def graph_agreement(self, m, x, y):
        return self.eq(self.mult_graph_value(m, x, y), self.zmul(x, y))

    def cancel_via_balance(self, map_fact, distribution, agreed_sum, agreed_shift,
                           balance, fixed_in, variable_in, shift_in, *, left):
        m = self.atom("m")
        fixed, variable, shift = (self.parts(self.tokens(t))[0] for t in (fixed_in, variable_in, shift_in))
        x, y = (fixed, variable) if left else (variable, fixed)
        mx, my = (fixed_in, variable_in) if left else (variable_in, fixed_in)
        args = (fixed, variable, shift) if left else (variable, shift, fixed)
        guards = (fixed_in, variable_in, shift_in) if left else (variable_in, shift_in, fixed_in)
        graph_dist = self.apply(self.uis(distribution, *args), *guards)
        graph_dist = (self.left if left else self.right)(graph_dist)
        actual_dist = self.integer("Zg" if left else "Zh", *guards, **dict(zip("xyz", args, strict=True)))
        graph_application = (lambda t: self.mult_graph_value(m, fixed, t)) if left else (
            lambda t: self.mult_graph_value(m, t, fixed))
        actual_application = (lambda t: self.zmul(fixed, t)) if left else (lambda t: self.zmul(t, fixed))
        actual_value = self.zmul(x, y)
        graph_value = self.mult_graph_value(m, x, y)
        _, actual_shift = self.parts(self.tokens(agreed_shift))
        agreement = self.chain(
            self.sym(graph_dist), self.congruence(balance, graph_application), agreed_sum,
            self.congruence(self.sym(balance), actual_application), actual_dist,
        )
        agreement = self.replace(agreed_shift, agreement,
                                 lambda t: self.eq(self.zadd(graph_value, t), self.zadd(actual_value, actual_shift)))
        graph_in = self.integer("ZmapValue", map_fact, mx, my, x=x, y=y)
        actual_in = self.algebra(7, self.integer("Ze"), mx, my, G=self.Z, x=x, y=y)
        shift_x, shift_y = (fixed, shift) if left else (shift, fixed)
        shift_guards = (fixed_in, shift_in) if left else (shift_in, fixed_in)
        correction_in = self.algebra(7, self.integer("Ze"), *shift_guards, G=self.Z, x=shift_x, y=shift_y)
        return self.ring("R15", self.integer("Z15"), graph_in, actual_in, correction_in, agreement,
                         R=self.Z, x=graph_value, y=actual_value, z=actual_shift)

    def seed_uniqueness_on_classes(self):
        m, n, a, b, c, d, y = map(self.atom, "mnabcdy")
        map_fact, distribution, agree, mn, mc, md = self.begin("Zn0")

        def on_images(term, natural):
            return self.trans(self.apply(self.uis(agree, n, term), mn, natural),
                              self.integer("E4", mn, natural, n=n, m=term))

        self.cancel_via_balance(
            map_fact, distribution, on_images(c, mc), on_images(d, md),
            self.integer("Zm", mc, md, a=c, b=d), self.integer("Zimage", mn),
            self.class_member(c, d), self.integer("Zimage", md, n=d), left=True,
        )
        self.end("Zn0")

        *premises, my = self.begin("Zn")
        self.with_integer_classes(
            (my,), lambda t: self.graph_agreement(m, self.image(n), t),
            lambda c, d: self.integer("Zn0", *premises, self.natural(c), self.natural(d)),
            names=("cd",),
        )
        self.end("Zn")

        map_fact, distribution, agree, ma, mb, my = self.begin("Zo0")
        self.cancel_via_balance(
            map_fact, distribution, self.integer("Zn", map_fact, distribution, agree, ma, my, n=a),
            self.integer("Zn", map_fact, distribution, agree, mb, my, n=b),
            self.integer("Zm", ma, mb), my, self.class_member(a, b), self.integer("Zimage", mb, n=b),
            left=False,
        )
        self.end("Zo0")

        *premises, mx, my = self.begin("Zo")
        self.with_integer_classes(
            (mx,), lambda t: self.graph_agreement(m, t, y),
            lambda a, b: self.integer("Zo0", *premises, self.natural(a), self.natural(b), my),
        )
        self.end("Zo")

    def seed_unique_multiplication(self):
        m, x = map(self.atom, "mx")
        map_fact, *_ = hypotheses = self.begin("U1")
        domain = self.square(self.car)
        sc = self.integer_carrier_set()
        sd = self.named(9, sc, sc, X=self.car, Y=self.car)
        graph = self.op("Opr", self.Z)
        in_domain = self.assume(self.member(x, domain))

        def compare(_, pair, ma, mb, equality):
            a, b = self.parts(pair)
            result = self.trans(self.integer("Zo", *hypotheses, ma, mb, x=a, y=b),
                                self.definition("op", self.Z, a, b))
            return self.replace(self.sym(equality), result, lambda t: self.eq(self.ev(m, t), self.ev(graph, t)))

        pointwise = self.gen(self.close(in_domain, self.components_in(self.car, sc, in_domain, "ab", compare)), "x")
        self.quote("MP3", sd, sc, map_fact, self.integer("Zmulmap"), pointwise,
                   f=m, g=graph, X=domain, Y=self.car)
        self.end("U1")

    def seed_unique_ring(self):
        m, x, y, z, n, k = map(self.atom, "mxyznk")
        candidate = self.parse(RSTR)
        addition = self.op("AddOpr", self.Z)
        sm, = self.begin("Zu")
        sc = self.integer_carrier_set()
        actual_add = self.named(33, f=self.Z, x=self.atom("ℓadd"))
        set_add = self.replace(self.sym(self.definition("AddOpr", self.Z)), actual_add, self.isset)
        order = self.op("OrdRel", self.Z)
        so = self.replace(self.sym(self.integer("ZO2")), self.integer("ZsetsOrd"), self.isset)
        self.conjoin(*(self.ordered_ring(rule, sc, set_add, sm, so, X=self.car, a=addition, O=order)
                       for rule in ("ORS1", "ORS2", "ORS3")))
        self.end("Zu")

        def add_eq_at(left, right):
            return self.chain(
                self.definition("add", candidate, left, right),
                self.congruence(add_eq, lambda t: self.ev(t, self.ordered(left, right))),
                self.sym(self.definition("add", self.Z, left, right)),
            )

        def mult_eq_at(left, right):
            return self.trans(self.definition("op", candidate, left, right),
                              self.congruence(opr_eq, lambda t: self.ev(t, self.ordered(left, right))))

        for key, law in (("ZuL", "R3"), ("ZuR", "R4")):
            sm, ring, *members = self.begin(key)
            car_eq, opr_eq, add_eq = self.unpack(self.integer("Zu", sm), 2)
            member_in = tuple(self.replace(self.sym(car_eq), fact, lambda t: self.member(v, t))
                              for v, fact in zip((x, y, z), members, strict=True))
            result = self.ring(law, ring, *member_in, R=candidate)
            if law == "R3":
                u, v, a, b, c, d = y, z, x, y, x, z
                argument = x, self.add(candidate, u, v)
                context = lambda t: self.mult_graph_value(m, x, t)
            else:
                u, v, a, b, c, d = x, y, x, z, y, z
                argument = self.add(candidate, u, v), z
                context = lambda t: self.mult_graph_value(m, t, z)
            left, right = self.mult_graph_value(m, a, b), self.mult_graph_value(m, c, d)
            self.chain(
                self.congruence(self.sym(add_eq_at(u, v)), context),
                self.sym(mult_eq_at(*argument)), result,
                self.congruence(mult_eq_at(a, b), lambda t: self.add(candidate, t, self.multiply(candidate, c, d))),
                self.congruence(mult_eq_at(c, d), lambda t: self.add(candidate, left, t)),
                add_eq_at(left, right),
            )
            self.end(key)

        sm, ring = self.begin("Zu′")
        self.on_triple(self.car, lambda *members: self.pair(
            self.integer("ZuL", sm, ring, *members), self.integer("ZuR", sm, ring, *members),
        ))
        self.end("Zu′")

        sm, ring, agree = self.begin("U2")
        car_eq, tail = self.left(components := self.integer("Zu", sm)), self.right(components)
        opr_eq = self.left(tail)
        semigroup = self.algebra(12, self.ring("R2", ring, R=candidate), G=candidate)
        map_fact = self.algebra(6, semigroup, G=candidate)
        map_fact = self.replace(opr_eq, map_fact,
                               lambda t: self.op("IsMap", t, self.square(self.carrier(candidate)), self.carrier(candidate)))
        map_fact = self.replace(car_eq, map_fact, lambda t: self.op("IsMap", m, self.square(t), t))
        distribution = self.integer("Zu′", sm, ring)
        mn, mk = (self.assume(self.member(t, self.omega)) for t in (n, k))
        pointwise = self.apply(self.uis(agree, n, k), mn, mk)
        x, y = self.image(n), self.image(k)
        equality = self.trans(self.definition("op", candidate, x, y),
                              self.congruence(opr_eq, lambda t: self.ev(t, self.ordered(x, y))))
        pointwise = self.trans(self.sym(equality), pointwise)
        pointwise = self.close_all((mn, mk), pointwise, ("n", "k"))
        unique = self.integer("U1", map_fact, distribution, pointwise)
        definition = self.definition("ℤ")
        group_car, group_add, _, _ = self.parts(self.parts(self.tokens(definition))[1])
        multiplication = self.op("Opr", self.Z)
        self.chain(
            self.congruence(unique, lambda t: self.op("ordRingStr", self.car, addition, t, order)),
            self.congruence(self.integer("Z1"),
                            lambda t: self.op("ordRingStr", t, addition, multiplication, order)),
            self.congruence(self.integer("ZaddProjection"),
                            lambda t: self.op("ordRingStr", group_car, t, multiplication, order)),
            self.congruence(self.integer("Z10"),
                            lambda t: self.op("ordRingStr", group_car, group_add, t, order)),
            self.congruence(self.integer("ZO2"),
                            lambda t: self.op("ordRingStr", group_car, group_add, self.qmul, t)),
            self.sym(definition),
        )
        self.end("U2")

    def seed_order_relation(self, name, carrier, variables, relation_key, set_key, carrier_set):
        self.begin(relation_key)
        sc = carrier_set()
        term = self.atom(name)
        definition = self.definition(name)
        left, right = map(self.atom, variables)

        def include(exists):
            def pair_in_product(facts):
                ml, mr, _, equal = self.unpack(facts, 3)
                pair = self.pair_in_square(sc, carrier, ml, mr, left, right)
                return self.replace(self.sym(equal), pair, lambda t: self.member(t, self.square(carrier)))

            return self.witness_many(exists, variables, pair_in_product)

        self.graph_relation(term, self.definition_predicate(definition, "q"),
                            carrier, carrier, (sc, sc), include, definition)
        self.end(relation_key)

        self.begin(set_key)
        self.left(self.predicate_body(self.integer(relation_key)))
        self.end(set_key)

    def pair_difference(self, name, set_key, left, right, ml, mr, witnesses):
        pair = self.ordered(left, right)
        expansion = self.defined_membership(self.definition(name), "q", pair, self.integer(set_key))
        _, condition = self.parts(self.tokens(expansion))
        _, existence = self.parts(condition)
        a, b = map(self.atom, witnesses)
        body = self.opened(self.opened(existence, witnesses[0]), witnesses[1])
        _, tail = self.parts(body)
        _, tail = self.parts(tail)
        difference, _ = self.parts(tail)

        def forward(fact):
            def identify(facts):
                ma, mb, gap, equal = self.unpack(facts, 3)
                coords = self.equal_coordinates(
                    left, right, a, b, tuple(self.set_member(h) for h in (ml, mr, ma, mb)), equal,
                )
                moved = self.replace(self.sym(self.left(coords)), gap,
                                     lambda t: self.substitute_term(gap, witnesses[0], t))
                return self.replace(self.sym(self.right(coords)), moved,
                                    lambda t: self.substitute_term(moved, witnesses[1], t))

            return self.witness_many(self.right(self.iff_out(expansion, fact)), witnesses, identify)

        def backward(gap):
            exists = self.nested_witness(existence, tuple(zip(witnesses, (left, right), strict=True)),
                                         self.conjoin(ml, mr, gap, self.refl(pair)))
            return self.iff_out(expansion, self.pair(self.pair_element(left, right), exists), True)

        difference = self.ps.compute_substituted_tokens(
            self.fid(difference), self.sigma(terms=dict(zip(witnesses, (left, right), strict=True))),
        )
        return self.iff_in(self.by_assumption(self.member(pair, self.atom(name)), forward),
                           self.by_assumption(difference, backward))

    def substitute_term(self, fact, variable, term):
        return self.ps.compute_substituted_tokens(self.fid(self.tokens(fact)), self.sigma(terms={variable: term}))

    def seed_natural_order(self):
        omega, leqn, ordn = self.omega, self.atom("LeqN"), self.atom("ordN")
        self.seed_order_relation("LeqN", omega, "nm", "Nrel", "NsetsOrd", lambda: self.nat(4))
        n, m = map(self.atom, "nm")

        mn, mm = self.begin("NO1")
        self.pair_difference("LeqN", "NsetsOrd", n, m, mn, mm, "xy")
        self.end("NO1")

        self.begin("NO2")
        arguments = (self.nat(4), self.integer("NsetsOrd"))
        projections = self.pair(*(self.order(key, *arguments, X=omega, R=leqn) for key in ("OS1", "OS2")))
        self.replace(self.sym(self.definition("ordN")), projections, lambda t: self.conj(
            self.eq(self.carrier(t), omega), self.eq(self.op("OrdRel", t), leqn),
        ))
        self.end("NO2")

        mn, mm = self.begin("NO3")
        self.order_difference(ordn, n, m, self.right(self.integer("NO2")), self.integer("NO1", mn, mm))
        self.end("NO3")

    def order_difference(self, structure, left, right, relation, difference):
        expansion = self.definition("le", structure, left, right)
        pair = self.ordered(left, right)
        membership = self.replace(relation, expansion, lambda t: self.iff(
            self.op("le", structure, left, right), self.member(pair, t),
        ))
        le, _ = self.parts(self.tokens(membership))
        _, gap = self.parts(self.tokens(difference))
        return self.iff_in(
            self.by_assumption(le, lambda h: self.iff_out(difference, self.iff_out(membership, h))),
            self.by_assumption(gap, lambda h: self.iff_out(membership, self.iff_out(difference, h, True), True)),
        )

    def seed_integer_order_membership(self):
        x, y, n = map(self.atom, "xyn")
        mx, my = self.begin("ZO1")
        raw = tuple(self.replace(self.integer("Z1"), h, lambda t: self.member(v, t))
                    for v, h in ((x, mx), (y, my)))
        equivalence = self.pair_difference("LeqZ", "ZsetsOrd", x, y, *raw, "ab")
        pair_in, raw_gap = self.parts(self.tokens(equivalence))
        _, desired_gap = self.parts(self.parse(STATEMENTS["ZO1"][2]))
        added = self.integer("Zred", x=x, y=self.image(n))
        raw_to_add = self.by_assumption(raw_gap, lambda h: self.using_witness(
            h, "n", lambda facts: self.nested_witness(desired_gap, (("n", n),),
                self.pair(self.left(facts), self.trans(self.right(facts), added))),
        ))
        add_to_raw = self.by_assumption(desired_gap, lambda h: self.using_witness(
            h, "n", lambda facts: self.nested_witness(raw_gap, (("n", n),),
                self.pair(self.left(facts), self.trans(self.right(facts), self.sym(added)))),
        ))
        self.iff_in(
            self.by_assumption(pair_in, lambda h: self.mp(raw_to_add, self.iff_out(equivalence, h))),
            self.by_assumption(desired_gap, lambda h: self.iff_out(equivalence, self.mp(add_to_raw, h), True)),
        )
        self.end("ZO1")

        mx, my = self.begin("ZO3")
        self.order_difference(self.Z, x, y, self.integer("ZO2"), self.integer("ZO1", mx, my))
        self.end("ZO3")

    def split_cases(self, choice, left, right):
        a, b = self.parts(self.tokens(choice))
        return self.cases(choice, self.by_assumption(a, left), self.by_assumption(b, right))

    def iff_chain(self, first, second):
        a, _ = self.parts(self.tokens(first))
        _, c = self.parts(self.tokens(second))
        return self.iff_in(
            self.by_assumption(a, lambda h: self.iff_out(second, self.iff_out(first, h))),
            self.by_assumption(c, lambda h: self.iff_out(first, self.iff_out(second, h, True), True)),
        )

    def absurd(self, bottom, goal):
        return self.mp(self.ax("false", {"φ": goal}), bottom)

    def seed_natural_comparisons(self):
        n, m, k, j = map(self.atom, "nmkj")
        ordn, leqn = map(self.atom, ("ordN", "LeqN"))
        mn, mm = self.begin("NO4")
        le = self.op("le", ordn, n, m)
        rule = self.integer("NO3", mn, mm)
        difference = self.parts(self.tokens(rule))[1]
        member = self.member(n, m)
        equal = self.eq(n, m)
        strict = self.arithmetic("O1", mn, mm, m=n, n=m)
        strict_witness = self.parts(self.tokens(strict))[1]

        def from_difference(fact):
            def from_k(witness):
                mk, equation = self.left(witness), self.right(witness)
                alternatives = self.nat(12, mk, n=k)

                def zero(zero_k):
                    m_eq_n = self.trans(self.replace(zero_k, equation, lambda t: self.eq(m, self.nadd(n, t))),
                                        self.law("D1", n))
                    return self.or_in(self.sym(m_eq_n), member, right=True)

                def successor(exists):
                    def from_j(h):
                        mj, k_eq = self.left(h), self.right(h)
                        eq = self.trans(equation, self.congruence(k_eq, lambda t: self.nadd(n, t)))
                        converted = self.nested_witness(strict_witness, (("k", j),), self.pair(mj, eq))
                        return self.or_in(self.iff_out(strict, converted, True), equal)

                    return self.using_witness(exists, "j", from_j)

                return self.split_cases(alternatives, zero, successor)

            return self.using_witness(self.iff_out(rule, fact), "k", from_k)

        def to_order(fact):
            def from_member(h):
                def from_j(witness):
                    mj, eq = self.left(witness), self.right(witness)
                    ms = self.nat(8, mj, n=j)
                    return self.nested_witness(difference, (("k", self.op("succ", j)),), self.pair(ms, eq))

                return self.using_witness(self.iff_out(strict, h), "j", from_j)

            def from_equal(h):
                eq = self.sym(self.trans(self.law("D1", n), h))
                return self.nested_witness(difference, (("k", self.nzero),), self.pair(self.natural(self.nzero), eq))

            return self.iff_out(rule, self.split_cases(fact, from_member, from_equal), True)

        self.iff_in(self.by_assumption(le, from_difference), self.by_assumption(self.disj(member, equal), to_order))
        self.end("NO4")

        mn, mm = self.begin("NO5")
        lt = self.op("lt", ordn, n, m)
        rule = self.integer("NO4", mn, mm)
        definition = self.definition("lt", ordn, n, m)

        def forward(fact):
            l, ne = self.unpack(self.iff_out(definition, fact), 1)
            return self.split_cases(self.iff_out(rule, l), lambda h: h,
                                    lambda h: self.absurd(self.not_out(ne, h), member))

        def backward(fact):
            def contradict(eq):
                reflexive = self.replace(self.sym(eq), fact, lambda t: self.member(n, t))
                return self.not_out(self.nat(14, mn, n=n), reflexive)

            ne = self.not_in(self.by_assumption(equal, contradict))
            l = self.iff_out(rule, self.or_in(fact, equal), True)
            return self.iff_out(definition, self.pair(l, ne), True)

        self.iff_in(self.by_assumption(lt, forward), self.by_assumption(member, backward))
        self.end("NO5")

        self.begin("NOrel")
        self.replace(self.right(self.integer("NO2")), self.definition("le", ordn, n, m),
                     lambda t: self.iff(le, self.member(self.ordered(n, m), t)))
        self.end("NOrel")

        mn, mm = self.begin("NOle")
        rule = self.integer("NOrel")
        l, pair = self.parts(self.tokens(rule))
        self.iff_chain(self.iff_in(self.by_assumption(pair, lambda h: self.iff_out(rule, h, True)),
                                  self.by_assumption(l, lambda h: self.iff_out(rule, h))),
                       self.integer("NO4", mn, mm))
        self.end("NOle")

    def seed_natural_well_order(self):
        omega = self.omega
        ordn, relation, A, x, y, z, m, a = map(self.atom, ("ordN", "LeqN", "A", "x", "y", "z", "m", "a"))

        def raw(u, v):
            return self.member(self.ordered(u, v), relation)

        def rule(mu, mv, u, v):
            return self.integer("NOle", mu, mv, n=u, m=v)

        def reflexive(mx):
            equal = self.refl(x)
            return self.iff_out(rule(mx, mx, x, x), self.or_in(equal, self.member(x, x), right=True), True)

        self.begin("NOtotal")
        mx = self.assume(self.member(x, omega))
        refl = self.close_all((mx,), reflexive(mx), "x")

        mx, my, mz = (self.assume(self.member(v, omega)) for v in (x, y, z))
        rxy = self.assume(raw(x, y))
        ryz = self.assume(raw(y, z))
        xy = self.iff_out(rule(mx, my, x, y), rxy)
        yz = self.iff_out(rule(my, mz, y, z), ryz)
        xz_rule = rule(mx, mz, x, z)

        def transitive(hit_xy):
            def both_members(hit_yz):
                trans = self.nat(13, mz, n=z)
                xz = self.apply(self.uis(trans, x, y), hit_xy, hit_yz)
                return self.iff_out(xz_rule, self.or_in(xz, self.eq(x, z)), True)

            return self.split_cases(yz, both_members, lambda eq: self.replace(
                eq, rxy, lambda t: raw(x, t),
            ))

        trans = self.split_cases(xy, transitive, lambda eq: self.replace(
            self.sym(eq), ryz, lambda t: raw(t, z),
        ))
        trans = self.close_all((mx, my, mz, rxy, ryz), trans, "xyz")
        pre = self.order("OR5", self.nat(4), self.integer("Nrel"), refl, trans, R=relation, X=omega)

        mx, my = (self.assume(self.member(v, omega)) for v in (x, y))
        rxy = self.assume(raw(x, y))
        ryx = self.assume(raw(y, x))
        xy = self.iff_out(rule(mx, my, x, y), rxy)
        yx = self.iff_out(rule(my, mx, y, x), ryx)

        def no_cycle(xy_member):
            xx = self.nat(14, mx, n=x)

            def from_members(yx_member):
                trans = self.nat(13, mx, n=x)
                cycle = self.apply(self.uis(trans, x, y), xy_member, yx_member)
                return self.absurd(self.not_out(xx, cycle), self.eq(x, y))

            return self.split_cases(yx, from_members, self.sym)

        anti = self.split_cases(xy, no_cycle, lambda h: h)
        po = self.order("OR8", pre, self.close_all((mx, my, rxy, ryx), anti, "xy"), R=relation, X=omega)

        mx, my = (self.assume(self.member(v, omega)) for v in (x, y))
        xy, yx = rule(mx, my, x, y), rule(my, mx, y, x)
        tri = self.nat(19, mx, my, k=x, n=y)
        total = self.split_cases(
            tri, lambda h: self.or_in(self.iff_out(xy, self.or_in(h, self.eq(x, y)), True), raw(y, x)),
            lambda tail: self.split_cases(
                tail, lambda eq: self.or_in(self.iff_out(xy, self.or_in(eq, self.member(x, y), right=True), True), raw(y, x)),
                lambda h: self.or_in(self.iff_out(yx, self.or_in(h, self.eq(y, x)), True), raw(x, y), right=True),
            ),
        )
        self.order("OR11", po, self.close_all((mx, my), total, "xy"), R=relation, X=omega)
        self.end("NOtotal")

        self.begin("NO6")
        included = self.assume(self.subset(A, omega))
        inhabited = self.assume(self.some("x", self.member(x, A)))
        n = self.atom("n")
        restricted = self.some("n", self.conj(self.member(n, omega), self.member(n, A)))
        member_in_omega = self.using_witness(inhabited, "n", lambda h: self.nested_witness(
            restricted, (("n", n),), self.pair(self.subset_at(included, n, h), h),
        ))
        minimum = self.cite("自然数:最小元の存在", args=(member_in_omega,),
                            props={"φ¹": (self.member(n, A), ("n",))})
        exists_minimum = self.some("m", self.conj(
            self.member(m, A), self.all("a", self.imp(self.member(a, A), raw(m, a))),
        ))

        def least(facts):
            mm, in_A, no_smaller = self.unpack(facts, 2)
            ma_A = self.assume(self.member(a, A))
            ma = self.subset_at(included, a, ma_A)
            tri = self.nat(19, mm, ma, k=m, n=a)
            comparison = rule(mm, ma, m, a)

            def impossible(smaller):
                return self.absurd(self.not_out(self.mp(self.ui(no_smaller, a), smaller), ma_A), raw(m, a))

            ma_order = self.split_cases(
                tri, lambda h: self.iff_out(comparison, self.or_in(h, self.eq(m, a)), True),
                lambda tail: self.split_cases(tail, lambda eq: self.iff_out(
                    comparison, self.or_in(eq, self.member(m, a), right=True), True,
                ), impossible),
            )
            return self.nested_witness(exists_minimum, (("m", m),),
                                       self.pair(in_A, self.close_all((ma_A,), ma_order, "a")))

        extremum = self.using_witness(minimum, "m", least)
        self.order("OR14", self.integer("NOtotal"), self.close_all((included, inhabited), extremum, ("A",)),
                   R=relation, X=omega)
        self.end("NO6")

        self.begin("NO7")
        total = self.order("OR12", self.integer("NO6"), R=relation, X=omega)
        self.replace(self.sym(self.definition("ordN")), self.order("OS4", total, R=relation, X=omega),
                     lambda t: self.op("IsLinearOrder", t))
        self.end("NO7")

        included, inhabited = self.begin("NO13")
        ext = self.order("OR13", self.integer("NO6"), included, inhabited, R=relation, X=omega)
        target = self.parse(STATEMENTS["NO13"][2])

        def as_least(facts):
            in_A, raw_order = self.unpack(facts, 1)
            ma = self.assume(self.member(a, A))
            le = self.iff_out(self.integer("NOrel", n=m, m=a), self.mp(self.ui(raw_order, a), ma), True)
            least = self.iff_out(self.definition("IsLeast", m, A, ordn),
                                 self.pair(in_A, self.close_all((ma,), le, "a")), True)
            return self.nested_witness(target, (("m", m),), least)

        self.using_witness(ext, "m", as_least)
        self.end("NO13")

    def seed_natural_order_operations(self):
        n, m, k, j, u = map(self.atom, "nmkju")
        ordn = self.atom("ordN")
        for key, operation, law in (("NO8", self.nadd, "A4"), ("NO9", self.nmul, "M5")):
            mn, mm, mk, le = self.begin(key)
            difference = self.iff_out(self.integer("NO3", mn, mm), le)
            nk, mk_term = operation(n, k), operation(m, k)
            rule = self.integer("NO3", self.natural(nk), self.natural(mk_term), n=nk, m=mk_term)
            target = self.parts(self.tokens(rule))[1]

            def translate(witness):
                mj, eq_m = self.left(witness), self.right(witness)
                self.remember_naturals(mj)
                start = self.congruence(eq_m, lambda t: operation(t, k))
                if law == "M5":
                    gap = self.nmul(j, k)
                    eq = self.trans(start, self.law(law, n, j, k))
                else:
                    gap = j
                    eq = self.chain(
                        start, self.law(law, n, j, k),
                        self.congruence(self.law("A5", j, k), lambda t: self.nadd(n, t)),
                        self.sym(self.law(law, n, k, j)),
                    )
                result = self.nested_witness(target, (("w", gap),), self.pair(self.natural(gap), eq))
                return self.iff_out(rule, result, True)

            self.using_witness(difference, "j", translate)
            self.end(key)

        mn, = self.begin("NO10")
        rule = self.integer("NO3", self.natural(self.nzero), mn, n=self.nzero, m=n)
        witness = self.pair(mn, self.sym(self.law("A1", n)))
        self.iff_out(rule, self.nested_witness(self.parts(self.tokens(rule))[1], (("k", n),), witness), True)
        self.end("NO10")

        mn, mm = self.begin("NO11")
        succ = self.op("succ", n)
        ms = self.nat(8, mn, n=n)
        first = self.integer("NO5", mn, mm)
        second = self.integer("NO4", ms, mm, n=succ)
        l, _ = self.parts(self.tokens(first))
        r, _ = self.parts(self.tokens(second))

        def implies_successor(h):
            member = self.iff_out(first, h)
            return self.iff_out(second, self.nat(18, mn, mm, member, k=n, n=m), True)

        def implies_lt(h):
            bare = self.iff_out(second, h)
            n_in_succ = self.nat(3, self.set_member(mn), a=n)

            def transitive(in_m):
                return self.apply(self.uis(self.nat(13, mm, n=m), n, succ), n_in_succ, in_m)

            nm = self.split_cases(bare, transitive,
                                  lambda eq: self.replace(eq, n_in_succ, lambda t: self.member(n, t)))
            return self.iff_out(first, nm, True)

        self.iff_in(self.by_assumption(l, implies_successor), self.by_assumption(r, implies_lt))
        self.end("NO11")

        self.begin("NO12")
        bounded = self.assume(self.op("IsBoundedAbove", self.omega, ordn))
        expanded = self.predicate_body(bounded)
        car = self.left(self.integer("NO2"))

        def contradict(facts):
            mu_car, upper = self.unpack(facts, 1)
            mu = self.replace(car, mu_car, lambda t: self.member(u, t))
            succ = self.op("succ", u)
            ms = self.nat(8, mu, n=u)
            down = self.mp(self.ui(upper, succ), ms)
            leap = self.nat(3, self.set_member(mu), a=u)
            up = self.iff_out(self.integer("NO5", mu, ms, n=u, m=succ), leap, True)
            poset = self.order("LO1", self.integer("NO7"), P=ordn)
            ms_car = self.replace(self.sym(car), ms, lambda t: self.member(succ, t))
            ne = self.order("LT3", poset, mu_car, ms_car, up, P=ordn, x=u, y=succ)
            return self.not_out(ne, down)

        self.not_in(self.close(bounded, self.using_witness(self.right(expanded), "u", contradict)))
        self.end("NO12")

    def seed_integer_comparisons(self):
        a, b, c, d, n, m, x, y = map(self.atom, "abcdnmxy")
        ordn = self.atom("ordN")
        zero = self.zero(self.Z)
        *_, mn = self.begin("ZOgap")
        left, right = self.zclass(a, b), self.zclass(c, d)
        add_eq = self.chain(
            self.congruence(self.integer("E1", mn), lambda t: self.zadd(left, t)),
            self.class_value("Z6", a, b, n, self.nzero),
            self.congruence(self.law("D1", b), lambda t: self.zclass(self.nadd(a, n), t)),
        )
        same = self.class_value("Z5", self.nadd(a, n), b, c, d)
        rearrange = self.chain(
            self.law("A4", a, n, d),
            self.congruence(self.law("A5", n, d), lambda t: self.nadd(a, t)),
            self.sym(self.law("A4", a, d, n)),
        )
        lhs, rhs = self.parts(self.parse(STATEMENTS["ZOgap"][2]))
        self.iff_in(
            self.by_assumption(lhs, lambda h: self.trans(self.sym(self.iff_out(
                same, self.trans(self.sym(add_eq), h),
            )), rearrange)),
            self.by_assumption(rhs, lambda h: self.trans(add_eq, self.iff_out(
                same, self.trans(rearrange, self.sym(h)), True,
            ))),
        )
        self.end("ZOgap")

        members = self.begin("ZO4")
        l = self.integer("ZO3", self.class_member(a, b), self.class_member(c, d), x=left, y=right)
        ad, cb = self.nadd(a, d), self.nadd(c, b)
        r = self.integer("NO3", self.natural(ad), self.natural(cb), n=ad, m=cb)
        _, gap_z = self.parts(self.tokens(l))
        _, gap_n = self.parts(self.tokens(r))
        le_z, le_n = (self.parts(self.tokens(h))[0] for h in (l, r))

        def translate(h, source, destination, target, reverse):
            def witness(facts):
                mn, eq = self.unpack(facts, 1)
                test = self.integer("ZOgap", *members, mn)
                converted = self.iff_out(test, self.sym(eq) if not reverse else eq, reverse)
                output = self.sym(converted) if reverse else converted
                return self.nested_witness(target, (("n" if reverse else "k", n),), self.pair(mn, output))

            return self.iff_out(destination, self.using_witness(self.iff_out(source, h), "n", witness), True)

        self.iff_in(self.by_assumption(le_z, lambda h: translate(h, l, r, gap_n, False)),
                    self.by_assumption(le_n, lambda h: translate(h, r, l, gap_z, True)))
        self.end("ZO4")

        mx, = self.begin("ZO5")
        ring = self.integer("Z15")
        mz = self.ring("R9", ring, R=self.Z)
        z3 = self.integer("ZO3", mz, mx, x=zero, y=x)
        l, desired = self.parts(self.parse(STATEMENTS["ZO5"][2]))
        _, raw = self.parts(self.tokens(z3))

        def move(exists, reverse=False):
            def witness(facts):
                mn, eq = self.unpack(facts, 1)
                identity = self.ring("R11", ring, self.integer("Zimage", mn), R=self.Z, x=self.image(n))
                converted = self.trans(eq, self.sym(identity) if reverse else identity)
                return self.nested_witness(raw if reverse else desired, (("n", n),), self.pair(mn, converted))

            return self.using_witness(exists, "n", witness)

        self.iff_in(self.by_assumption(l, lambda h: move(self.iff_out(z3, h))),
                    self.by_assumption(desired, lambda h: self.iff_out(z3, move(h, True), True)))
        self.end("ZO5")

        ma, mb = self.begin("ZOa")
        relation = self.atom("LeqN")
        tri = self.order("OR10", self.integer("NOtotal"), ma, mb, R=relation, X=self.omega, x=a, y=b)
        target = self.parse(STATEMENTS["ZOa"][2])
        rep = self.zclass(a, b)
        ni = self.image(n)
        neg_ni = self.negative(self.Z, ni)

        def signed(h, reverse):
            u, v, mu, mv = (b, a, mb, ma) if reverse else (a, b, ma, mb)
            raw_to_le = self.integer("NOrel", n=u, m=v)
            gap = self.iff_out(self.integer("NO3", mu, mv, n=u, m=v), self.iff_out(raw_to_le, h, True))

            def witness(facts):
                mn, gap_eq = self.unpack(facts, 1)
                self.remember_naturals(mn)
                if reverse:
                    # a = b + n gives [a,b] = [n,0].
                    cross = self.chain(self.law("D1", a), gap_eq, self.law("A5", b, n))
                    eq = self.iff_out(self.class_value("Z5", a, b, n, self.nzero), cross, True)
                    value = self.trans(eq, self.sym(self.integer("E1", mn)))
                    disj = self.or_in(value, self.eq(rep, neg_ni))
                else:
                    # b = a + n gives [a,b] = [0,n].
                    cross = self.trans(self.sym(gap_eq), self.sym(self.law("A1", b)))
                    eq = self.iff_out(self.class_value("Z5", a, b, self.nzero, n), cross, True)
                    value = self.chain(
                        eq, self.sym(self.integer("Z14", mn, self.natural(self.nzero), a=n, b=self.nzero)),
                        self.congruence(self.sym(self.integer("E1", mn)), lambda t: self.negative(self.Z, t)),
                    )
                    disj = self.or_in(value, self.eq(rep, ni), right=True)
                return self.nested_witness(target, (("n", n),), self.pair(mn, disj))

            return self.using_witness(gap, "n", witness)

        self.split_cases(tri, lambda h: signed(h, False), lambda h: signed(h, True))
        self.end("ZOa")

        mx, = self.begin("ZO6")
        self.with_integer_classes(
            (mx,), lambda t: self.some("n", self.conj(self.member(n, self.omega), self.disj(
                self.eq(t, ni), self.eq(t, neg_ni),
            ))), lambda a, b: self.integer("ZOa", self.natural(a), self.natural(b), a=a, b=b),
        )
        self.end("ZO6")

        mn, mm = self.begin("ZO11")
        a, b = self.image(n), self.image(m)
        equivalence = self.integer("ZO4", mn, self.natural(self.nzero), mm, self.natural(self.nzero),
                                   a=n, b=self.nzero, c=m, d=self.nzero)
        equivalence = self.replace(self.law("D1", n), equivalence, lambda t: self.iff(
            self.op("le", self.Z, self.zclass(n, self.nzero), self.zclass(m, self.nzero)),
            self.op("le", ordn, t, self.nadd(m, self.nzero)),
        ))
        natural, integer = (self.op("le", ordn, n, m), self.op("le", self.Z, a, b))
        equivalence = self.replace(self.law("D1", m), equivalence, lambda t: self.iff(
            self.op("le", self.Z, self.zclass(n, self.nzero), self.zclass(m, self.nzero)),
            self.op("le", ordn, n, t),
        ))
        equivalence = self.replace(self.sym(self.integer("E1", mn)), equivalence, lambda t: self.iff(
            self.op("le", self.Z, t, self.zclass(m, self.nzero)), natural,
        ))
        equivalence = self.replace(self.sym(self.integer("E1", mm, n=m)), equivalence,
                                   lambda t: self.iff(self.op("le", self.Z, a, t), natural))
        self.iff_in(self.by_assumption(natural, lambda h: self.iff_out(equivalence, h, True)),
                    self.by_assumption(integer, lambda h: self.iff_out(equivalence, h)))
        self.end("ZO11")

    def seed_integer_linear_order(self):
        x, y, z, n, m = map(self.atom, "xyznm")
        ordn, leqz = map(self.atom, ("ordN", "LeqZ"))
        def le(a, b):
            return self.op("le", self.Z, a, b)

        def raw(a, b):
            return self.member(self.ordered(a, b), leqz)

        def gap_rule(a, b, ma, mb):
            return self.integer("ZO3", ma, mb, x=a, y=b)

        mx, = self.begin("ZOb")
        rule = gap_rule(x, x, mx, mx)
        ring = self.integer("Z15")
        equality = self.chain(self.sym(self.ring("R10", ring, mx, R=self.Z)),
                              self.congruence(self.sym(self.integer("E5")), lambda t: self.zadd(x, t)))
        exists = self.nested_witness(self.parts(self.tokens(rule))[1], (("n", self.nzero),),
                                     self.pair(self.natural(self.nzero), equality))
        self.iff_out(rule, exists, True)
        self.end("ZOb")

        mx, my, mz, xy, yz = self.begin("ZOc")
        ring = self.integer("Z15")
        first = self.iff_out(gap_rule(x, y, mx, my), xy)
        second = self.iff_out(gap_rule(y, z, my, mz), yz)
        rule = gap_rule(x, z, mx, mz)
        target = self.parts(self.tokens(rule))[1]

        def transitive(first_facts):
            mn, eq_y = self.unpack(first_facts, 1)
            mi = self.integer("Zimage", mn)

            def finish(second_facts):
                mm, eq_z = self.unpack(second_facts, 1)
                mj = self.integer("Zimage", mm, n=m)
                result = self.chain(
                    eq_z, self.congruence(eq_y, lambda t: self.zadd(t, self.image(m))),
                    self.ring("R7", ring, mx, mi, mj, R=self.Z, x=x, y=self.image(n), z=self.image(m)),
                    self.congruence(self.sym(self.integer("E3", mn, mm)), lambda t: self.zadd(x, t)),
                )
                sum_member = self.arithmetic("C1", mn, mm)
                exists = self.nested_witness(target, (("k", self.nadd(n, m)),), self.pair(sum_member, result))
                return self.iff_out(rule, exists, True)

            return self.using_witness(second, "m", finish)

        self.using_witness(first, "n", transitive)
        self.end("ZOc")

        def prove_on_classes(key):
            members = self.begin(key)
            mx, my, *rest = members
            if key == "ZOd":
                def goal(u, v):
                    return self.imp(le(u, v), self.imp(le(v, u), self.eq(u, v)))
            else:
                def goal(u, v):
                    return self.disj(le(u, v), le(v, u))

            def compare(a, b, c, d):
                ab, cd = self.zclass(a, b), self.zclass(c, d)
                left, right = self.nadd(a, d), self.nadd(c, b)
                facts = tuple(self.natural(t) for t in (a, b, c, d))
                forward = self.integer("ZO4", *facts, a=a, b=b, c=c, d=d)
                backward = self.integer("ZO4", *facts[2:], *facts[:2], a=c, b=d, c=a, d=b)
                if key == "ZOd":
                    xy = self.assume(le(ab, cd))
                    yx = self.assume(le(cd, ab))
                    nxy, nyx = self.iff_out(forward, xy), self.iff_out(backward, yx)
                    car = self.sym(self.left(self.integer("NO2")))
                    mx = self.replace(car, self.natural(left), lambda t: self.member(left, t))
                    my = self.replace(car, self.natural(right), lambda t: self.member(right, t))
                    po = self.order("LO1", self.integer("NO7"), P=ordn)
                    equal = self.order("PS3", po, mx, my, nxy, nyx, P=ordn, x=left, y=right)
                    return self.close_many((xy, yx), self.iff_out(self.class_value("Z5", a, b, c, d), equal, True))
                tri = self.order("OR10", self.integer("NOtotal"), self.natural(left), self.natural(right),
                                 R=self.atom("LeqN"), X=self.omega, x=left, y=right)
                return self.split_cases(
                    tri,
                    lambda h: self.or_in(self.iff_out(forward, self.iff_out(
                        self.integer("NOrel", n=left, m=right), h, True,
                    ), True), le(cd, ab)),
                    lambda h: self.or_in(self.iff_out(backward, self.iff_out(
                        self.integer("NOrel", n=right, m=left), h, True,
                    ), True), le(ab, cd), right=True),
                )

            result = self.with_integer_classes((mx, my), goal, compare)
            if rest:
                self.apply(result, *rest)
            self.end(key)

        prove_on_classes("ZOd")
        prove_on_classes("ZOe")

        self.begin("ZOrel")
        self.replace(self.integer("ZO2"), self.definition("le", self.Z, x, y),
                     lambda t: self.iff(le(x, y), self.member(self.ordered(x, y), t)))
        self.end("ZOrel")

        self.begin("ZO7")
        sc = self.integer_carrier_set()
        rel = self.replace(self.sym(self.integer("Z1")), self.integer("Zrel"),
                           lambda t: self.op("IsRelation", leqz, t, t))

        def to_le(a, b, h):
            return self.iff_out(self.integer("ZOrel", x=a, y=b), h, True)

        def to_pair(a, b, h):
            return self.iff_out(self.integer("ZOrel", x=a, y=b), h)

        mx = self.assume(self.member(x, self.car))
        refl = self.close_all((mx,), to_pair(x, x, self.integer("ZOb", mx)), "x")
        mx, my, mz = (self.assume(self.member(v, self.car)) for v in (x, y, z))
        xy, yz = self.assume(raw(x, y)), self.assume(raw(y, z))
        transit = self.integer("ZOc", mx, my, mz, to_le(x, y, xy), to_le(y, z, yz))
        trans = self.close_all((mx, my, mz, xy, yz), to_pair(x, z, transit), "xyz")
        pre = self.order("OR5", sc, rel, refl, trans, R=leqz, X=self.car)
        mx, my = (self.assume(self.member(v, self.car)) for v in (x, y))
        xy, yx = self.assume(raw(x, y)), self.assume(raw(y, x))
        anti = self.integer("ZOd", mx, my, to_le(x, y, xy), to_le(y, x, yx))
        po = self.order("OR8", pre, self.close_all((mx, my, xy, yx), anti, "xy"), R=leqz, X=self.car)
        mx, my = (self.assume(self.member(v, self.car)) for v in (x, y))
        choices = self.split_cases(self.integer("ZOe", mx, my),
                                   lambda h: self.or_in(to_pair(x, y, h), raw(y, x)),
                                   lambda h: self.or_in(to_pair(y, x, h), raw(x, y), right=True))
        total = self.order("OR11", po, self.close_all((mx, my), choices, "xy"), R=leqz, X=self.car)
        total = self.replace(self.sym(self.integer("ZO2")), total, lambda t: self.op("IsTotalOrder", t, self.car))
        self.iff_out(self.definition("IsLinearOrder", self.Z), total, True)
        self.end("ZO7")

    def seed_integer_positive_cone(self):
        x, y, z, n, m = map(self.atom, "xyznm")
        zero = self.zero(self.Z)
        self.begin("ZO8")
        ring = self.integer("Z15")
        mx, my, mz = (self.assume(self.member(v, self.car)) for v in (x, y, z))
        le = self.assume(self.op("le", self.Z, x, y))
        gap = self.iff_out(self.integer("ZO3", mx, my), le)
        xz, yz = self.zadd(x, z), self.zadd(y, z)
        m_xz = self.ring("R6", ring, mx, mz, R=self.Z, x=x, y=z)
        m_yz = self.ring("R6", ring, my, mz, R=self.Z, x=y, y=z)
        rule = self.integer("ZO3", m_xz, m_yz, x=xz, y=yz)

        def shift(facts):
            mn, eq = self.unpack(facts, 1)
            a = self.image(n)
            ma = self.integer("Zimage", mn)
            equality = self.chain(
                self.congruence(eq, lambda t: self.zadd(t, z)),
                self.ring("R7", ring, mx, ma, mz, R=self.Z, x=x, y=a, z=z),
                self.congruence(self.ring("R8", ring, ma, mz, R=self.Z, x=a, y=z), lambda t: self.zadd(x, t)),
                self.sym(self.ring("R7", ring, mx, mz, ma, R=self.Z, x=x, y=z, z=a)),
            )
            exists = self.nested_witness(self.parts(self.tokens(rule))[1], (("n", n),), self.pair(mn, equality))
            return self.iff_out(rule, exists, True)

        self.close_all((mx, my, mz, le), self.using_witness(gap, "n", shift), "xyz")
        self.end("ZO8")

        mx, strict = self.begin("ZOpos")
        nz_zero = self.integer("E5")
        le, ne = self.unpack(self.iff_out(self.definition("lt", self.Z, zero, x), strict), 1)
        exists = self.iff_out(self.integer("ZO5", mx), le)
        target = self.parse(STATEMENTS["ZOpos"][2])

        def nonzero(facts):
            mn, eq = self.unpack(facts, 1)
            assumed = self.assume(self.eq(n, self.nzero))
            bad = self.chain(eq, self.congruence(assumed, self.image), nz_zero)
            not_zero = self.not_in(self.close(assumed, self.not_out(ne, self.sym(bad))))
            return self.nested_witness(target, (("n", n),), self.conjoin(mn, not_zero, eq))

        self.using_witness(exists, "n", nonzero)
        self.end("ZOpos")

        self.begin("ZO9")
        ring = self.integer("Z15")
        mx, my = (self.assume(self.member(v, self.car)) for v in (x, y))
        px, py = (self.assume(self.op("lt", self.Z, zero, v)) for v in (x, y))
        ex = self.integer("ZOpos", mx, px)
        ey = self.integer("ZOpos", my, py, x=y)
        prod = self.zmul(x, y)
        monoid = self.ring("R2", ring, R=self.Z)
        semigroup = self.algebra(12, monoid, G=self.Z)
        mp = self.algebra(7, semigroup, mx, my, G=self.Z)
        rule = self.integer("ZO5", mp, x=prod)

        def with_n(facts):
            mn, nn, ex = self.unpack(facts, 2)

            def with_m(other):
                mm, nm, ey = self.unpack(other, 2)
                prod_n = self.nmul(n, m)
                member = self.arithmetic("C2", mn, mm)
                value = self.chain(
                    self.congruence(ex, lambda t: self.zmul(t, y)),
                    self.congruence(ey, lambda t: self.zmul(self.image(n), t)),
                    self.sym(self.integer("E4", mn, mm)),
                )
                witness = self.nested_witness(self.parts(self.tokens(rule))[1], (("k", prod_n),),
                                              self.pair(member, value))
                nonnegative = self.iff_out(rule, witness, True)
                zero_product = self.assume(self.eq(zero, prod))
                equal = self.chain(self.integer("E5"), zero_product, value)
                natural_zero = self.quote("IJ2", self.integer("E2"), self.natural(self.nzero), member, equal,
                                          f=self.iota, X=self.omega, Y=self.car, x=self.nzero, y=prod_n)
                factors = self.arithmetic("M8", mn, mm, self.sym(natural_zero))
                bottom = self.split_cases(factors, lambda h: self.not_out(nn, h), lambda h: self.not_out(nm, h))
                nonzero = self.not_in(self.close(zero_product, bottom))
                return self.iff_out(self.definition("lt", self.Z, zero, prod), self.pair(nonnegative, nonzero), True)

            return self.using_witness(ey, "m", with_m)

        self.close_all((mx, my, px, py), self.using_witness(ex, "n", with_n), "xy")
        self.end("ZO9")

        self.begin("ZO10")
        self.ordered_ring("ORG6", *(self.integer(k) for k in ("Z16", "Z17", "ZO7", "ZO8", "ZO9")), R=self.Z)
        self.end("ZO10")

    def seed_integer_naturals(self):
        n, x = map(self.atom, "nx")
        image = self.op("Image", self.iota, self.omega)
        naturals = self.op("NatIn", self.Z)
        zero, one = self.zero(self.Z), self.op("unit", self.Z)

        self.begin("ZOimg")
        sc, sw = self.integer_carrier_set(), self.nat(4)
        map_i = self.quote("IJ1", self.integer("E2"), f=self.iota, X=self.omega, Y=self.car)
        criterion = self.quote("IM2", sw, sc, map_i, f=self.iota, X=self.omega, Y=self.car, a=self.omega, y=x)
        source, right = self.parts(self.tokens(criterion))
        _, target = self.parts(self.parse(STATEMENTS["ZOimg"][2]))

        def forward(h):
            def witness(facts):
                mn, _, eq = self.unpack(facts, 2)
                return self.nested_witness(target, (("n", n),), self.pair(mn, self.sym(eq)))

            return self.using_witness(self.iff_out(criterion, h), "n", witness)

        def backward(h):
            def witness(facts):
                mn, eq = self.unpack(facts, 1)
                return self.nested_witness(right, (("n", n),), self.conjoin(mn, mn, self.sym(eq)))

            return self.iff_out(criterion, self.using_witness(h, "n", witness), True)

        self.iff_in(self.by_assumption(source, forward), self.by_assumption(target, backward))
        self.end("ZOimg")

        mn, = self.begin("ZOsucc")
        self.chain(
            self.congruence(self.sym(self.law("A3", n)), self.image),
            self.integer("E3", mn, self.natural(self.none), m=self.none),
            self.congruence(self.integer("E6"), lambda t: self.zadd(self.image(n), t)),
        )
        self.end("ZOsucc")

        self.begin("ZO12")
        ring = self.integer("Z15")
        criterion = self.integer("ZOimg")
        n_zero = self.ordered_ring("NI3", ring, R=self.Z)
        ni_body = self.member(self.image(n), naturals)
        ni_props = {"φ¹": (ni_body, ("n",))}
        base = self.replace(self.sym(self.integer("E5")), n_zero, lambda t: self.member(t, naturals))
        mn = self.assume(self.member(n, self.omega))
        ni = self.assume(ni_body)
        advanced = self.ordered_ring("NI4", ring, ni, R=self.Z, x=self.image(n))
        advanced = self.replace(self.sym(self.integer("ZOsucc", mn)), advanced, lambda t: self.member(t, naturals))
        all_n = self.cite("自然数:帰納法", props=ni_props, args=(base, self.close_all((mn, ni), advanced, "n")))

        def from_image(fact):
            def at_witness(facts):
                mn, eq = self.unpack(facts, 1)
                return self.replace(self.sym(eq), self.mp(self.ui(all_n, n), mn), lambda t: self.member(t, naturals))

            return self.using_witness(self.iff_out(criterion, fact), "n", at_witness)

        right_to_left = self.by_assumption(self.member(x, image), from_image)
        img_zero = self.integer("ZOimg", x=zero)
        eq_zero = self.sym(self.integer("E5"))
        base = self.iff_out(img_zero, self.nested_witness(
            self.parts(self.tokens(img_zero))[1], (("n", self.nzero),),
            self.pair(self.natural(self.nzero), eq_zero),
        ), True)

        h1 = self.assume(self.member(x, naturals))
        h2 = self.assume(self.member(x, image))
        succ = self.zadd(x, one)
        img_succ = self.integer("ZOimg", x=succ)

        def image_successor(facts):
            mn, eq = self.unpack(facts, 1)
            result = self.trans(self.congruence(eq, lambda t: self.zadd(t, one)), self.sym(self.integer("ZOsucc", mn)))
            ms = self.nat(8, mn, n=n)
            return self.iff_out(img_succ, self.nested_witness(
                self.parts(self.tokens(img_succ))[1], (("n", self.op("succ", n)),), self.pair(ms, result),
            ), True)

        step = self.using_witness(self.iff_out(criterion, h2), "n", image_successor)
        induct = self.cite(ORDERED_RINGS["NI5"][0], terms={"R": self.Z},
                           props={"φ¹": (self.member(x, image), ("x",))},
                           args=(ring, base, self.close_all((h1, h2), step, "x")))
        left_to_right = self.by_assumption(self.member(x, naturals), lambda h: self.mp(self.ui(induct, x), h))
        sc, sw = self.integer_carrier_set(), self.nat(4)
        set_img = self.quote("IM1", sw, sc, self.quote("IJ1", self.integer("E2"), f=self.iota, X=self.omega, Y=self.car),
                             f=self.iota, X=self.omega, Y=self.car, a=self.omega)
        self.apply(self.uis(self.ax("ZF外延性公理"), naturals, image),
                   self.ordered_ring("NI1", R=self.Z), set_img, self.gen(self.iff_in(left_to_right, right_to_left), "x"))
        self.end("ZO12")

        self.begin("ZO13")
        oring = self.integer("ZO10")
        ring = self.integer("Z15")
        mx0 = self.ring("R9", ring, R=self.Z)
        m_one = self.algebra(13, self.ring("R2", ring, R=self.Z), G=self.Z)
        bounded = self.assume(self.op("IsBoundedAbove", naturals, self.Z))
        bounds = self.iff_out(self.order("UB4", A=naturals, P=self.Z), bounded)
        u = self.atom("u")
        upper_exists = self.right(bounds)

        def no_upper(bound):
            mu = self.order("UB1", bound, P=self.Z, A=naturals)
            nonnegative = self.order("UB2", bound, self.ordered_ring("NI3", ring, R=self.Z),
                                     P=self.Z, A=naturals, a=zero)
            img = self.iff_out(self.integer("ZO5", mu, x=u), nonnegative)
            img = self.iff_out(self.integer("ZOimg", x=u), img, True)
            nat_member = self.replace(self.sym(self.integer("ZO12")), img, lambda t: self.member(u, t))
            succ_member = self.ordered_ring("NI4", ring, nat_member, R=self.Z, x=u)
            succ = self.zadd(u, one)
            down = self.order("UB2", bound, succ_member, P=self.Z, A=naturals, a=succ)
            rise = self.ordered_ring("ORG8", oring, mx0, m_one, mu,
                                     self.ordered_ring("ORG13", oring, R=self.Z),
                                     R=self.Z, x=zero, y=one, z=u)
            rise = self.replace(self.ring("R11", ring, mu, R=self.Z, x=u), rise,
                                lambda t: self.op("lt", self.Z, t, self.zadd(one, u)))
            rise = self.replace(self.ring("R8", ring, m_one, mu, R=self.Z, x=one, y=u), rise,
                                lambda t: self.op("lt", self.Z, u, t))
            po = self.order("LO1", self.integer("ZO7"), P=self.Z)
            ms = self.subset_at(self.ordered_ring("NI6", R=self.Z), succ, succ_member)
            return self.not_out(self.order("LT3", po, mu, ms, rise, P=self.Z, x=u, y=succ), down)

        not_bounded = self.not_in(self.close(bounded, self.using_witness(upper_exists, "u", no_upper)))
        self.ordered_ring("AR3", oring, not_bounded, R=self.Z)
        self.end("ZO13")

    def seed_integer_discreteness(self):
        x, n = map(self.atom, "xn")
        zero, unit = self.zero(self.Z), self.op("unit", self.Z)
        ordn = self.atom("ordN")

        mx, pos = self.begin("ZO14")
        positive = self.integer("ZOpos", mx, pos)

        def at_n(facts):
            mn, nonzero, eq = self.unpack(facts, 2)
            n_zero = self.nat(17, mn)
            membership = self.split_cases(n_zero, lambda h: self.absurd(
                self.not_out(nonzero, h), self.member(self.nzero, n),
            ), lambda h: h)
            m0 = self.natural(self.nzero)
            lt = self.iff_out(self.integer("NO5", m0, mn, n=self.nzero, m=n), membership, True)
            next_le = self.iff_out(self.integer("NO11", m0, mn, n=self.nzero, m=n), lt)
            le = self.replace(self.sym(self.definition("1")), next_le, lambda t: self.op("le", ordn, t, n))
            in_z = self.iff_out(self.integer("ZO11", self.natural(self.none), mn, n=self.none, m=n), le)
            from_one = self.replace(self.integer("E6"), in_z, lambda t: self.op("le", self.Z, t, self.image(n)))
            return self.replace(self.sym(eq), from_one, lambda t: self.op("le", self.Z, unit, t))

        self.using_witness(positive, "n", at_n)
        self.end("ZO14")

        self.begin("ZO17")
        dense = self.assume(self.op("IsDense", self.Z))
        ring = self.integer("Z15")
        oring = self.integer("ZO10")
        mu = self.algebra(13, self.ring("R2", ring, R=self.Z), G=self.Z)
        mz = self.ring("R9", ring, R=self.Z)
        one_positive = self.ordered_ring("ORG13", oring, R=self.Z)
        between = self.order("DN1", dense, mz, mu, one_positive, P=self.Z, x=zero, y=unit)

        def impossible(witness):
            mx, lo, hi = self.unpack(witness, 2)
            le = self.integer("ZO14", mx, lo)
            po = self.order("LO1", self.integer("ZO7"), P=self.Z)
            return self.not_out(self.order("LT3", po, mx, mu, hi, P=self.Z, x=x, y=unit), le)

        self.not_in(self.close(dense, self.using_witness(between, "x", impossible)))
        self.end("ZO17")

    def seed_integer_least(self):
        A, a, u, m, n, x = map(self.atom, "Aaumnx")

        def translated(v):
            return self.zadd(u, self.image(v))

        bound, sub, ma = self.begin("ZOshift")
        mu = self.order("LB1", bound, P=self.Z)
        lower = self.order("LB2", bound, ma, P=self.Z)
        self.iff_out(self.integer("ZO3", mu, self.subset_at(sub, a, ma), x=u, y=a), lower)
        self.end("ZOshift")

        bound, sub, mm, min_member, minimum = self.begin("ZOleast")
        ring = self.integer("Z15")
        mu = self.order("LB1", bound, P=self.Z)
        mi = self.integer("Zimage", mm, n=m)
        ma = self.assume(self.member(a, A))
        witness = self.integer("ZOshift", bound, sub, ma)

        def compare(facts):
            mn, equal = self.unpack(facts, 1)
            tri = self.nat(19, mm, mn, k=m, n=n)
            m_n = self.member(m, n)
            eq = self.eq(m, n)
            alternatives = self.disj(m_n, eq)

            def no_smaller(smaller):
                hit = self.replace(equal, ma, lambda t: self.member(t, A))
                bottom = self.not_out(self.mp(self.ui(minimum, n), smaller), hit)
                return self.absurd(bottom, alternatives)

            either = self.split_cases(tri, lambda h: self.or_in(h, eq),
                                      lambda tail: self.split_cases(tail, lambda h: self.or_in(h, m_n, right=True),
                                                                    no_smaller))
            le = self.iff_out(self.integer("NO4", mm, mn, n=m, m=n), either, True)
            le = self.iff_out(self.integer("ZO11", mm, mn, n=m, m=n), le)
            mj = self.integer("Zimage", mn)
            shifted = self.ordered_ring("ORG7", self.integer("ZO10"), mi, mj, mu, le,
                                        R=self.Z, x=self.image(m), y=self.image(n), z=u)
            return self.replace(self.sym(equal), shifted,
                                lambda t: self.op("le", self.Z, translated(m), t))

        least = self.close_all((ma,), self.using_witness(witness, "n", compare), "a")
        self.iff_out(self.definition("IsLeast", translated(m), A, self.Z), self.pair(min_member, least), True)
        self.end("ZOleast")

        bounded, inhabited = self.begin("ZO15")
        conditions = self.iff_out(self.order("LB4", P=self.Z), bounded)
        sub, lower = self.unpack(conditions, 1)
        target = self.parse(STATEMENTS["ZO15"][2])

        def choose_minimum(bound):
            predicate = self.member(translated(n), A)

            def inhabited_shift(h):
                def from_difference(facts):
                    mn, equal = self.unpack(facts, 1)
                    translated_in_A = self.replace(equal, h, lambda t: self.member(t, A))
                    return self.ei(self.pair(mn, translated_in_A), "n",
                                   self.conj(self.member(n, self.omega), predicate), n)

                gap = self.integer("ZOshift", bound, sub, h, a=x)
                return self.using_witness(gap, "n", from_difference)

            found = self.using_witness(inhabited, "x", inhabited_shift)
            minimum = self.cite("自然数:最小元の存在", props={"φ¹": (predicate, ("n",))}, args=(found,))

            def finish(facts):
                mm, mi, no_smaller = self.unpack(facts, 2)
                least = self.integer("ZOleast", bound, sub, mm, mi, no_smaller)
                return self.nested_witness(target, (("m", translated(m)),), least)

            return self.using_witness(minimum, "m", finish)

        self.using_witness(lower, "u", choose_minimum)
        self.end("ZO15")

    def seed_integer_order_uniqueness(self):
        T = self.parse(ORDER_CANDIDATE)
        O, n, x, y, q = map(self.atom, "Onxyq")
        z0, t0 = self.zero(self.Z), self.zero(T)
        unit_t, unit_z = self.op("unit", T), self.op("unit", self.Z)
        relation = self.atom("LeqZ")

        def le(structure, a, b):
            return self.op("le", structure, a, b)

        def parts(so):
            return self.unpack(self.integer("ZOringParts", so), 3)

        def in_candidate(car, h):
            a, _ = self.parts(self.tokens(h))
            return self.replace(self.sym(car), h, lambda t: self.member(a, t))

        so, = self.begin("ZOringParts")
        add, mul = self.op("AddOpr", self.Z), self.op("Opr", self.Z)
        sets = (self.carrier_is_set(self.Z),
                self.replace(self.sym(self.definition("AddOpr", self.Z)), self.named(33, f=self.Z, x=self.atom("ℓadd")),
                             self.isset),
                self.replace(self.sym(self.definition("Opr", self.Z)), self.named(33, f=self.Z, x=self.atom("ℓop")),
                             self.isset), so)
        self.conjoin(*(self.ordered_ring(f"ORS{i}", *sets, X=self.car, a=add, m=mul, O=O) for i in (1, 3, 2, 4)))
        self.end("ZOringParts")

        so, ordered = self.begin("ZOcandN")
        car, add, mul, _ = parts(so)
        zeros = self.ordered_ring("CT3", car, add, R=T, T=self.Z)
        one = self.right(self.ordered_ring(
            "CT5", self.sym(car), self.sym(mul), self.ring("R2", self.integer("Z15"), R=self.Z), R=self.Z, T=T,
        ))
        unit_pos = self.ordered_ring("ORG13", ordered, R=T)
        unit_nonnegative = self.left(self.predicate_body(unit_pos))
        poset = self.order("LO1", self.ordered_ring("ORG3", ordered, R=T), P=T)
        comm = self.ordered_ring("ORG1", ordered, R=T)
        ring = self.ring("CR1", comm, R=T)
        refl = self.order("PS1", poset, self.ring("R9", ring, R=T), P=T, x=t0)
        image_zero = self.trans(zeros, self.sym(self.integer("E5")))
        base = self.replace(image_zero, refl, lambda t: le(T, t0, t))

        mn = self.assume(self.member(n, self.omega))
        nonnegative = self.assume(le(T, t0, self.image(n)))
        mi = in_candidate(car, self.integer("Zimage", mn))
        mu = self.algebra(13, self.ring("R2", ring, R=T), G=T)
        next_ge = self.ordered_ring("ORG17", ordered, mi, mu, nonnegative, unit_nonnegative,
                                    R=T, x=self.image(n), y=unit_t)
        add_transfer = self.chain(
            self.ordered_ring("CT2", add, R=T, T=self.Z, x=self.image(n), y=unit_t),
            self.congruence(self.sym(one), lambda t: self.zadd(self.image(n), t)),
            self.sym(self.integer("ZOsucc", mn)),
        )
        step = self.replace(add_transfer, next_ge, lambda t: le(T, t0, t))
        self.cite("自然数:帰納法", props={"φ¹": (le(T, t0, self.image(n)), ("n",))},
                  args=(base, self.close_all((mn, nonnegative), step, "n")))
        self.end("ZOcandN")

        so, ordered, mx = self.begin("ZOcandSign")
        car, add, _, _ = parts(so)
        zeros = self.ordered_ring("CT3", car, add, R=T, T=self.Z)
        z5 = self.integer("ZO5", mx)
        images_nonnegative = self.integer("ZOcandN", so, ordered)
        mx_t = in_candidate(car, mx)

        def image_is_nonnegative(facts):
            mn, equal = self.unpack(facts, 1)
            nonnegative = self.mp(self.ui(images_nonnegative, n), mn)
            return self.replace(self.sym(equal), nonnegative, lambda t: le(T, t0, t))

        def to_z(nonnegative):
            def signed(facts):
                mn, choice = self.unpack(facts, 1)
                def on_positive(eq):
                    exists = self.nested_witness(self.parts(self.tokens(z5))[1], (("n", n),), self.pair(mn, eq))
                    return self.iff_out(z5, exists, True)

                def on_negative(eq):
                    mi_t = in_candidate(car, self.integer("Zimage", mn))
                    flipped = self.ordered_ring("ORG10", ordered, mi_t, R=T, x=self.image(n))
                    nonpositive = self.iff_out(flipped, self.mp(self.ui(images_nonnegative, n), mn))
                    neg_eq = self.ordered_ring("CT4", car, add, R=T, T=self.Z, x=self.image(n))
                    nonpositive = self.replace(self.trans(neg_eq, self.sym(eq)), nonpositive, lambda t: le(T, t, t0))
                    po = self.order("LO1", self.ordered_ring("ORG3", ordered, R=T), P=T)
                    ring = self.ring("CR1", self.ordered_ring("ORG1", ordered, R=T), R=T)
                    mzero = self.ring("R9", ring, R=T)
                    equal = self.order("PS3", po, mx_t, mzero, nonpositive, nonnegative, P=T, x=x, y=t0)
                    zz = self.ring("R9", self.integer("Z15"), R=self.Z)
                    return self.replace(self.sym(self.trans(equal, zeros)), self.integer("ZOb", zz, x=z0),
                                        lambda t: le(self.Z, z0, t))

                return self.split_cases(choice, on_positive, on_negative)

            return self.using_witness(self.integer("ZO6", mx), "n", signed)

        self.iff_in(self.by_assumption(le(T, t0, x), to_z),
                    self.by_assumption(le(self.Z, z0, x), lambda h: self.using_witness(
                        self.iff_out(z5, h), "n", image_is_nonnegative,
                    )))
        self.end("ZOcandSign")

        so, ordered, mx, my = self.begin("ZOcandLe")
        car, add, _, _ = parts(so)
        mx_t, my_t = (in_candidate(car, h) for h in (mx, my))
        zneg, tneg = self.negative(self.Z, x), self.negative(T, x)
        diff_z, diff_t = self.zadd(y, zneg), self.add(T, y, tneg)
        eq_neg = self.ordered_ring("CT4", car, add, R=T, T=self.Z)
        eq_diff = self.trans(self.ordered_ring("CT2", add, R=T, T=self.Z, x=y, y=tneg),
                             self.congruence(eq_neg, lambda t: self.zadd(y, t)))
        ring = self.integer("Z15")
        mn = self.ring("R12", ring, mx, R=self.Z)
        md = self.ring("R6", ring, my, mn, R=self.Z, x=y, y=zneg)
        sign = self.integer("ZOcandSign", so, ordered, md, x=diff_z)
        candidate_diff = self.ordered_ring("ORG9", ordered, mx_t, my_t, R=T)
        candidate_diff = self.replace(eq_diff, candidate_diff, lambda t: self.iff(le(T, x, y), le(T, t0, t)))
        integer_diff = self.ordered_ring("ORG9", self.integer("ZO10"), mx, my, R=self.Z)
        sign_link = self.iff_chain(candidate_diff, sign)
        self.iff_in(
            self.by_assumption(le(T, x, y), lambda h: self.iff_out(integer_diff, self.iff_out(sign_link, h), True)),
            self.by_assumption(le(self.Z, x, y), lambda h: self.iff_out(sign_link, self.iff_out(integer_diff, h), True)),
        )
        self.end("ZOcandLe")

        so, ordered = self.begin("ZOcandRel")
        car, _, _, order = parts(so)
        lo = self.ordered_ring("ORG3", ordered, R=T)
        total = self.predicate_body(lo)
        partial = self.order("OR9", total, R=self.op("OrdRel", T), X=self.carrier(T))
        pre = self.order("OR6", partial, R=self.op("OrdRel", T), X=self.carrier(T))
        is_relation = self.order("OR2", pre, R=self.op("OrdRel", T), X=self.carrier(T))
        is_relation = self.replace(car, is_relation, lambda t: self.op("IsRelation", self.op("OrdRel", T), t, t))
        self.replace(order, is_relation, lambda t: self.op("IsRelation", t, self.car, self.car))
        self.end("ZOcandRel")

        so, ordered, mx, my = self.begin("ZOcandPair")
        _, _, _, order = parts(so)
        pair = self.ordered(x, y)
        defn = self.replace(order, self.definition("le", T, x, y),
                            lambda t: self.iff(le(T, x, y), self.member(pair, t)))
        compare = self.integer("ZOcandLe", so, ordered, mx, my)
        equiv = self.iff_chain(compare, self.integer("ZOrel"))
        self.iff_in(
            self.by_assumption(self.member(pair, O), lambda h: self.iff_out(equiv, self.iff_out(defn, h, True))),
            self.by_assumption(self.member(pair, relation), lambda h: self.iff_out(defn, self.iff_out(equiv, h, True))),
        )
        self.end("ZOcandPair")

        so, ordered = self.begin("ZO16")
        sc = self.carrier_is_set(self.Z)
        cand_rel = self.integer("ZOcandRel", so, ordered)
        z_rel = self.replace(self.sym(self.integer("Z1")), self.integer("Zrel"),
                             lambda t: self.op("IsRelation", relation, t, t))

        def convert(fact, forward):
            rel = cand_rel if forward else z_rel
            target = relation if forward else O
            subset = self.right(self.predicate_body(rel))
            in_square = self.subset_at(subset, q, fact)

            def paired(terms, pair, mx, my, equal):
                x, y = terms
                agreement = self.integer("ZOcandPair", so, ordered, mx, my, x=x, y=y)
                member = self.replace(equal, fact, lambda t: self.member(t, O if forward else relation))
                return self.replace(self.sym(equal), self.iff_out(agreement, member, not forward),
                                    lambda t: self.member(t, target))

            return self.components_in(self.car, sc, in_square, "xy", paired)

        forward = self.by_assumption(self.member(q, O), lambda h: convert(h, True))
        backward = self.by_assumption(self.member(q, relation), lambda h: convert(h, False))
        self.apply(self.uis(self.ax("ZF外延性公理"), O, relation), so, self.integer("ZsetsOrd"),
                   self.gen(self.iff_in(forward, backward), "q"))
        self.end("ZO16")

    # ------------------------------------------------------------------
    # The ring homomorphism from ℤ into an arbitrary ring T
    # ------------------------------------------------------------------
    def bound(self, variables, conditions, derive):
        """∀ variables. condition₁ → … → derive(assumed conditions)."""
        guards = tuple(map(self.assume, conditions))
        result = self.close_many(guards, derive(*guards))
        for variable in reversed(variables):
            result = self.gen(result, variable)
        return result

    def map_property(self, key, *args, **terms):
        return self.cite(MAP_PROPERTY_STATEMENTS[key][0], terms=terms, args=args)

    def value_in(self, mapping, member, domain, codomain, graph, point, domain_set, codomain_set):
        value = self.cite("写像:値の所属", terms={"X": domain, "Y": codomain, "f": graph, "x": point},
                          args=(domain_set, codomain_set, mapping, member))
        return self.left(value)

    def seed_ring_embedding_recursion(self):
        T, x, y, z, v, n, m, k = map(self.atom, "Txyzvnmk")
        zero, one = self.nzero, self.none
        car = self.carrier(T)
        unit, nil = self.op("unit", T), self.zero(T)
        step = self.parse(STEP_GRAPH)
        hom = self.parse(NAT_HOM)
        successor_of = lambda t: self.add(T, t, unit)
        at = lambda t: self.ev(hom, t)
        condition = {"φ²": (self.eq(y, self.add(T, self.atom("c"), unit)), ("c", "y"))}
        graph_terms = {"X": car, "Y": car}
        recursion_terms = {"X": car, "a": nil, "g": step}

        def monoid(ring):
            return self.ring("R2", ring, R=T)

        def semigroup(ring):
            return self.algebra(12, monoid(ring), G=T)

        def unit_in(ring):
            return self.algebra(13, monoid(ring), G=T)

        def zero_in(ring):
            return self.ring("R9", ring, R=T)

        def add_in(ring, first, second, a, b):
            return self.ring("R6", ring, first, second, R=T, x=a, y=b)

        ring, = self.begin("ZH0")

        def unique(member):
            value = successor_of(x)
            value_in = add_in(ring, member, unit_in(ring), x, unit)
            predicate = lambda t: self.conj(self.member(t, car), self.eq(t, value))
            exists = self.ei(self.pair(value_in, self.refl(value)), "y", predicate(y), value)
            first, second = self.assume(predicate(y)), self.assume(predicate(z))
            same = self.trans(self.right(first), self.sym(self.right(second)))
            only = self.gen(self.gen(self.close(first, self.close(second, same)), "z"), "y")
            return self.cite("一意存在:存在と一意性から", {"φ¹": (predicate(v), ("v",))}, args=(exists, only))

        self.bound(("x",), (self.member(x, car),), unique)
        self.end("ZH0")

        ring, = self.begin("ZH1")
        total = self.integer("ZH0", ring)
        car_set = self.carrier_is_set(T)
        self.cite("写像:条件による構成", condition, graph_terms, args=(car_set, car_set, total))
        self.end("ZH1")

        ring, member = self.begin("ZH2")
        total = self.integer("ZH0", ring)
        car_set = self.carrier_is_set(T)
        value = successor_of(x)
        value_in = add_in(ring, member, unit_in(ring), x, unit)
        self.cite("写像:条件で作った写像の値", condition, {**graph_terms, "x": x, "y": value},
                  args=(car_set, car_set, total, member, value_in, self.refl(value)))
        self.end("ZH2")

        def recursion_facts(ring):
            return self.carrier_is_set(T), zero_in(ring), self.integer("ZH1", ring)

        for key, rule in (("ZH3", "R2"), ("ZH4", "R3")):
            ring, = self.begin(key)
            self.cite(RECURSION_STATEMENTS[rule][0], terms=recursion_terms, args=recursion_facts(ring))
            self.end(key)

        def natural_value(ring, term, member):
            return self.integer("ZH5", ring, member, n=term)

        ring, member = self.begin("ZH5")
        self.value_in(self.integer("ZH3", ring), member, self.omega, car, hom, n,
                      self.nat(4), self.carrier_is_set(T))
        self.end("ZH5")

        ring, member = self.begin("ZH6")
        recurrence = self.cite(RECURSION_STATEMENTS["R4"][0], terms=recursion_terms,
                               args=(*recursion_facts(ring), member))
        self.trans(recurrence, self.integer("ZH2", ring, natural_value(ring, n, member), x=at(n)))
        self.end("ZH6")

        def succ(term):
            return self.op("succ", term)

        def successor_value(ring, term, member):
            return self.integer("ZH6", ring, member, n=term)

        def induction(proposition, initial, successor):
            member = self.assume(self.member(k, self.omega))
            hypothesis = self.assume(proposition)
            step_line = self.gen(self.close(member, self.close(hypothesis, successor(member, hypothesis))), "k")
            return self.cite("自然数:帰納法", props={"φ¹": (proposition, ("k",))}, args=(initial, step_line))

        ring, mn, mm = self.begin("ZH7")
        hn = natural_value(ring, n, mn)
        initial = self.chain(
            self.congruence(self.arithmetic("D1", mn, n=n), at),
            self.sym(self.ring("R10", ring, hn, R=T, x=at(n))),
            self.congruence(self.sym(self.integer("ZH4", ring)), lambda t: self.add(T, at(n), t)),
        )

        def add_step(mk, ih):
            total_nk = self.arithmetic("C1", mn, mk, n=n, m=k)
            hk = natural_value(ring, k, mk)
            u = unit_in(ring)
            return self.chain(
                self.congruence(self.arithmetic("D2", mn, mk, n=n, m=k), at),
                successor_value(ring, self.nadd(n, k), total_nk),
                self.congruence(ih, successor_of),
                self.ring("R7", ring, hn, hk, u, R=T, x=at(n), y=at(k), z=unit),
                self.congruence(self.sym(successor_value(ring, k, mk)), lambda t: self.add(T, at(n), t)),
            )

        every = induction(self.eq(at(self.nadd(n, k)), self.add(T, at(n), at(k))), initial, add_step)
        self.mp(self.ui(every, m), mm)
        self.end("ZH7")

        def times(a, b):
            return self.multiply(T, a, b)

        ring, mn, mm = self.begin("ZH8")
        hn = natural_value(ring, n, mn)
        initial = self.chain(
            self.congruence(self.arithmetic("D3", mn, n=n), at),
            self.integer("ZH4", ring),
            self.sym(self.ring("R19", ring, hn, R=T, x=at(n))),
            self.congruence(self.sym(self.integer("ZH4", ring)), lambda t: times(at(n), t)),
        )

        def mul_step(mk, ih):
            product = self.arithmetic("C2", mn, mk, n=n, m=k)
            hk = natural_value(ring, k, mk)
            u = unit_in(ring)
            right_unit = self.algebra(15, monoid(ring), hn, G=T, x=at(n))
            return self.chain(
                self.congruence(self.arithmetic("D4", mn, mk, n=n, m=k), at),
                self.integer("ZH7", ring, product, mn, n=self.nmul(n, k), m=n),
                self.congruence(ih, lambda t: self.add(T, t, at(n))),
                self.congruence(self.sym(right_unit), lambda t: self.add(T, times(at(n), at(k)), t)),
                self.sym(self.ring("R3", ring, hn, hk, u, R=T, x=at(n), y=at(k), z=unit)),
                self.congruence(self.sym(successor_value(ring, k, mk)), lambda t: times(at(n), t)),
            )

        every = induction(self.eq(at(self.nmul(n, k)), times(at(n), at(k))), initial, mul_step)
        self.mp(self.ui(every, m), mm)
        self.end("ZH8")

        ring, = self.begin("ZH9")
        nat_zero = self.natural(zero)
        self.chain(
            self.congruence(self.definition("1"), at),
            successor_value(ring, zero, nat_zero),
            self.congruence(self.integer("ZH4", ring), successor_of),
            self.ring("R11", ring, unit_in(ring), R=T, x=unit),
        )
        self.end("ZH9")

        ring, = self.begin("ZH10")
        additive = self.parse(ADDITIVE_T)
        both = self.integer("Znat")
        mapping = self.integer("ZH3", ring)
        mapping = self.replace(self.sym(self.left(both)), mapping,
                               lambda t: self.op("IsMap", hom, t, car))
        car_set = self.carrier_is_set(T)
        reduced = self.ring("AD2", car_set, R=T)
        mapping = self.replace(self.sym(reduced), mapping,
                               lambda t: self.op("IsMap", hom, self.carrier(self.N), t))
        unit_value = self.chain(
            self.congruence(self.arithmetic("G7"), at),
            self.integer("ZH4", ring),
            self.definition("zero", T),
        )

        def preserves(mx, my):
            nx = self.nm_carrier(self.N, x, mx)
            ny = self.nm_carrier(self.N, y, my)
            hx, hy = natural_value(ring, x, nx), natural_value(ring, y, ny)
            return self.chain(
                self.congruence(self.arithmetic("G3", nx, ny, n=x, m=y), at),
                self.integer("ZH7", ring, nx, ny, n=x, m=y),
                self.sym(self.ring("AD1", car_set, R=T, x=at(x), y=at(y))),
            )

        law = self.on_product(self.carrier(self.N), preserves)
        self.algebra("MH4", mapping, unit_value, law, f=hom, G=self.N, H=additive)
        self.end("ZH10")

    def seed_ring_embedding_extension(self):
        T, g, x, y, n, m, a, b = map(self.atom, "Tgxynmab")
        zero, one = self.nzero, self.none
        car, zc = self.carrier(T), self.car
        hom = self.parse(NAT_HOM)
        additive = self.parse(ADDITIVE_T)
        at = lambda t: self.ev(g, t)
        plus = lambda p, q: self.add(T, p, q)
        minus = lambda p: self.negative(T, p)
        times = lambda p, q: self.multiply(T, p, q)
        zneg = lambda p: self.negative(self.Z, p)

        ring, = self.begin("ZH11")
        abelian = self.ring("R1", ring, R=T)
        group = self.abelian("AG1", abelian, G=additive)
        universal = self.completion("GR18", self.integer("IZ1"), group, self.integer("ZH10", ring),
                                    M=self.N, H=additive, f=hom)
        body = self.opened(self.tokens(universal), "g")
        exists = self.cite("一意存在:存在", props={"φ¹": (body, ("g",))}, args=(universal,))
        target = self.parse(EXTENSION_EXISTS)

        def extend(fact):
            group_hom, agree = self.left(fact), self.right(fact)
            car_set = self.carrier_is_set(T)
            carrier_z = self.integer("Z1")
            reduced = self.ring("AD2", car_set, R=T)
            mapping = self.group("H1", group_hom, f=g, G=self.gr, H=additive)
            mapping = self.replace(self.sym(carrier_z), mapping,
                                   lambda t: self.op("IsMap", g, t, self.carrier(additive)))
            mapping = self.replace(reduced, mapping, lambda t: self.op("IsMap", g, zc, t))

            def additive_law(mx, my):
                gx, gy = (self.replace(carrier_z, member, lambda t: self.member(point, t))
                          for point, member in ((x, mx), (y, my)))
                return self.chain(
                    self.congruence(self.sym(self.integer("Zred", x=x, y=y)), at),
                    self.group("H3", group_hom, gx, gy, f=g, G=self.gr, H=additive, x=x, y=y),
                    self.ring("AD1", car_set, R=T, x=at(x), y=at(y)),
                )

            def natural_law(mn):
                member = self.nm_carrier(self.N, n, mn, reverse=True)
                value = self.mp(self.ui(agree, n), member)
                return self.replace(self.sym(self.definition("ιℤ")), value,
                                    lambda t: self.eq(at(self.ev(t, n)), self.ev(hom, n)))

            additive_line = self.bound(("x", "y"), (self.member(x, zc), self.member(y, zc)), additive_law)
            natural_line = self.bound(("n",), (self.member(n, self.omega),), natural_law)
            found = self.pair(mapping, self.pair(additive_line, natural_line))
            return self.ei(found, "g", self.opened(target, "g"), g)

        self.using_witness(exists, "g", extend)
        self.end("ZH11")

        def natural_at(natural_law, term, member):
            return self.mp(self.ui(natural_law, term), member)

        def embedded(term, member):
            return self.integer("Zimage", member, n=term)

        def ring_z():
            return self.integer("Z15")

        def neg_in(point, member):
            return self.ring("R12", ring_z(), member, R=self.Z, x=point)

        def value(mapping, point, member, sets):
            return self.value_in(mapping, member, zc, car, g, point, *sets)

        def carrier_sets():
            return self.carrier_is_set(self.Z), self.carrier_is_set(T)

        ring, mapping, added, natural = self.begin("ZH12")
        nat_zero = self.natural(zero)
        self.chain(
            self.congruence(self.sym(self.integer("E5")), at),
            natural_at(natural, zero, nat_zero),
            self.integer("ZH4", ring),
        )
        self.end("ZH12")

        lines = self.begin("ZH13")
        premises, mx = lines[:4], lines[4]
        ring, mapping, added, natural = premises
        negx = zneg(x)
        mnx = neg_in(x, mx)
        sets = carrier_sets()
        split = self.apply(self.uis(added, x, negx), mx, mnx)
        cancel = self.ring("R13", ring_z(), mx, R=self.Z, x=x)
        total = self.chain(
            self.sym(split),
            self.congruence(cancel, at),
            self.integer("ZH12", *premises),
        )
        self.sym(self.ring("R16", ring, value(mapping, x, mx, sets), value(mapping, negx, mnx, sets), total,
                           R=T, x=at(x), y=at(negx)))
        self.end("ZH13")

        lines = self.begin("ZH14")
        premises, (mx, my) = lines[:4], lines[4:]
        added = premises[2]
        negy = zneg(y)
        split = self.apply(self.uis(added, x, negy), mx, neg_in(y, my))
        inverse = self.integer("ZH13", *premises, my, x=y)
        self.trans(split, self.congruence(inverse, lambda t: plus(at(x), t)))
        self.end("ZH14")

        lines = self.begin("ZH15")
        premises, (mn, mm) = lines[:4], lines[4:]
        ring, mapping, added, natural = premises
        product = self.arithmetic("C2", mn, mm, n=n, m=m)
        nm = self.nmul(n, m)
        at_nm = natural_at(natural, nm, product)
        at_n, at_m = natural_at(natural, n, mn), natural_at(natural, m, mm)
        hn, hm = self.ev(hom, n), self.ev(hom, m)
        self.chain(
            self.congruence(self.sym(self.integer("E4", mn, mm, n=n, m=m)), at),
            at_nm,
            self.integer("ZH8", ring, mn, mm, n=n, m=m),
            self.congruence(self.sym(at_n), lambda t: times(t, hm)),
            self.congruence(self.sym(at_m), lambda t: times(at(self.image(n)), t)),
        )
        self.end("ZH15")

        def times_t(ring, first, second, p, q):
            monoid = self.ring("R2", ring, R=T)
            return self.algebra(7, self.algebra(12, monoid, G=T), first, second, G=T, x=p, y=q)

        def times_z(first, second, p, q):
            monoid = self.ring("R2", ring_z(), R=self.Z)
            return self.algebra(7, self.algebra(12, monoid, G=self.Z), first, second, G=self.Z, x=p, y=q)

        lines = self.begin("ZH16")
        premises, (mn, my) = lines[:4], lines[4:]
        ring, mapping, added, natural = premises
        representation = self.integer("E9", my, z=y)
        image_n = self.image(n)

        def with_parts(witness):
            ma, mb, equal = self.unpack(witness, 2)
            ia, ib = self.image(a), self.image(b)
            nib = zneg(ib)
            min_, mia, mib = embedded(n, mn), embedded(a, ma), embedded(b, mb)
            mnib = neg_in(ib, mib)
            p, q = self.zmul(image_n, ia), self.zmul(image_n, ib)
            mp_, mq = times_z(min_, mia, image_n, ia), times_z(min_, mib, image_n, ib)
            expanded = self.chain(
                self.congruence(equal, lambda t: self.zmul(image_n, t)),
                self.ring("R3", ring_z(), min_, mia, mnib, R=self.Z, x=image_n, y=ia, z=nib),
                self.congruence(self.ring("R21", ring_z(), min_, mib, R=self.Z, x=image_n, y=ib),
                                lambda t: self.zadd(p, t)),
            )
            gn, ga, gb = at(image_n), at(ia), at(ib)
            left = self.chain(
                self.congruence(expanded, at),
                self.integer("ZH14", *premises, mp_, mq, x=p, y=q),
                self.congruence(self.integer("ZH15", *premises, mn, ma, n=n, m=a),
                                lambda t: plus(t, minus(at(q)))),
                self.congruence(self.integer("ZH15", *premises, mn, mb, n=n, m=b),
                                lambda t: plus(times(gn, ga), minus(t))),
            )
            sets = carrier_sets()
            vn, va, vb = (value(mapping, point, member, sets)
                          for point, member in ((image_n, min_), (ia, mia), (ib, mib)))
            vnb = self.ring("R12", ring, vb, R=T, x=gb)
            right = self.chain(
                self.congruence(self.chain(self.congruence(equal, at),
                                           self.integer("ZH14", *premises, mia, mib, x=ia, y=ib)),
                                lambda t: times(gn, t)),
                self.ring("R3", ring, vn, va, vnb, R=T, x=gn, y=ga, z=minus(gb)),
                self.congruence(self.ring("R21", ring, vn, vb, R=T, x=gn, y=gb),
                                lambda t: plus(times(gn, ga), t)),
            )
            return self.trans(left, self.sym(right))

        self.witness_many(representation, "ab", with_parts)
        self.end("ZH16")

        lines = self.begin("ZH17")
        premises, (mx, my) = lines[:4], lines[4:]
        ring, mapping, added, natural = premises
        representation = self.integer("E9", mx, z=x)

        def on_parts(witness):
            ma, mb, equal = self.unpack(witness, 2)
            ia, ib = self.image(a), self.image(b)
            nib = zneg(ib)
            mia, mib = embedded(a, ma), embedded(b, mb)
            mnib = neg_in(ib, mib)
            p, q = self.zmul(ia, y), self.zmul(ib, y)
            mp_, mq = times_z(mia, my, ia, y), times_z(mib, my, ib, y)
            expanded = self.chain(
                self.congruence(equal, lambda t: self.zmul(t, y)),
                self.ring("R4", ring_z(), mia, mnib, my, R=self.Z, x=ia, y=nib, z=y),
                self.congruence(self.ring("R20", ring_z(), mib, my, R=self.Z, x=ib, y=y),
                                lambda t: self.zadd(p, t)),
            )
            ga, gb, gy = at(ia), at(ib), at(y)
            left = self.chain(
                self.congruence(expanded, at),
                self.integer("ZH14", *premises, mp_, mq, x=p, y=q),
                self.congruence(self.integer("ZH16", *premises, ma, my, n=a),
                                lambda t: plus(t, minus(at(q)))),
                self.congruence(self.integer("ZH16", *premises, mb, my, n=b),
                                lambda t: plus(times(ga, gy), minus(t))),
            )
            sets = carrier_sets()
            va, vb, vy = (value(mapping, point, member, sets)
                          for point, member in ((ia, mia), (ib, mib), (y, my)))
            vnb = self.ring("R12", ring, vb, R=T, x=gb)
            right = self.chain(
                self.congruence(self.chain(self.congruence(equal, at),
                                           self.integer("ZH14", *premises, mia, mib, x=ia, y=ib)),
                                lambda t: times(t, gy)),
                self.ring("R4", ring, va, vnb, vy, R=T, x=ga, y=minus(gb), z=gy),
                self.congruence(self.ring("R20", ring, vb, vy, R=T, x=gb, y=gy),
                                lambda t: plus(times(ga, gy), t)),
            )
            return self.trans(left, self.sym(right))

        self.witness_many(representation, "ab", on_parts)
        self.end("ZH17")

        premises = self.begin("ZH18")
        ring, mapping, added, natural = premises
        unit_value = self.chain(
            self.congruence(self.sym(self.integer("E6")), at),
            natural_at(natural, one, self.natural(one)),
            self.integer("ZH9", ring),
        )
        multiplied = self.bound(
            ("x", "y"), (self.member(x, zc), self.member(y, zc)),
            lambda mx, my: self.integer("ZH17", *premises, mx, my, x=x, y=y),
        )
        self.ring("RH5", mapping, unit_value, added, multiplied, f=g, R=self.Z, S=T)
        self.end("ZH18")

        ring, = self.begin("ZH19")
        exists = self.integer("ZH11", ring)
        target = self.parse(STATEMENTS["ZH19"][2])
        f = self.atom("f")

        def found(fact):
            mapping, added, natural = self.unpack(fact, 2)
            ring_hom = self.integer("ZH18", ring, mapping, added, natural)
            return self.ei(ring_hom, "f", self.opened(target, "f"), g)

        self.using_witness(exists, "g", found)
        self.end("ZH19")

    # ------------------------------------------------------------------
    # Every ring homomorphism from ℤ into an ordered ring is an order embedding
    # ------------------------------------------------------------------
    def seed_ordered_embedding(self):
        T, f, x, y = map(self.atom, "Tfxy")
        zc, car = self.car, self.carrier(T)
        unit, nil = self.op("unit", T), self.zero(T)
        zunit, znil = self.op("unit", self.Z), self.zero(self.Z)
        at = lambda t: self.ev(f, t)
        le = lambda r, a, b: self.op("le", r, a, b)
        lt = lambda r, a, b: self.op("lt", r, a, b)
        plus = lambda p, q: self.add(T, p, q)
        zneg = lambda p: self.negative(self.Z, p)

        def ring_t(ordered):
            return self.ring("CR1", self.ordered_ring("ORG1", ordered, R=T), R=T)

        def ring_z():
            return self.integer("Z15")

        def poset_t(ordered):
            return self.order("LO1", self.ordered_ring("ORG3", ordered, R=T), P=T)

        def value(ring_hom, point, member):
            return self.ring("RH6", ring_hom, member, R=self.Z, S=T, f=f, x=point)

        def unit_z():
            return self.algebra(13, self.ring("R2", ring_z(), R=self.Z), G=self.Z)

        def zero_z():
            return self.ring("R9", ring_z(), R=self.Z)

        def neg_z(point, member):
            return self.ring("R12", ring_z(), member, R=self.Z, x=point)

        def add_z(first, second, p, q):
            return self.ring("R6", ring_z(), first, second, R=self.Z, x=p, y=q)

        ordered, ring_hom, mx, nonneg = self.begin("ZH20")
        natural = self.iff_out(self.integer("ZO5", mx, x=x), nonneg)
        image = self.iff_out(self.integer("ZOimg", x=x), natural, True)
        in_naturals = self.replace(self.sym(self.integer("ZO12")), image, lambda t: self.member(x, t))
        preserved = self.ordered_ring("NIa", ring_z(), ring_t(ordered), ring_hom, R=self.Z, S=T, f=f)
        self.ordered_ring("NI7", ordered, self.mp(self.ui(preserved, x), in_naturals), R=T, x=at(x))
        self.end("ZH20")

        ordered, ring_hom, mx, positive = self.begin("ZH21")
        above = self.integer("ZO14", mx, positive, x=x)
        ring = ring_t(ordered)
        rz = ring_z()
        nunit = zneg(zunit)
        mu = unit_z()
        mnu = neg_z(zunit, mu)
        w = self.zadd(x, nunit)
        mw = add_z(mx, mnu, x, nunit)
        shifted = self.iff_out(self.ordered_ring("ORG9", self.integer("ZO10"), mu, mx,
                                                 R=self.Z, x=zunit, y=x), above)
        fw_nonneg = self.integer("ZH20", ordered, ring_hom, mw, shifted, x=w)
        recombined = self.chain(
            self.ring("R7", rz, mx, mnu, mu, R=self.Z, x=x, y=nunit, z=zunit),
            self.congruence(self.ring("R14", rz, mu, R=self.Z, x=zunit), lambda t: self.zadd(x, t)),
            self.ring("R10", rz, mx, R=self.Z, x=x),
        )
        split = self.chain(
            self.congruence(self.sym(recombined), at),
            self.ring("RH3", ring_hom, mw, mu, R=self.Z, S=T, f=f, x=w, y=zunit),
            self.congruence(self.ring("RH2", ring_hom, R=self.Z, S=T, f=f), lambda t: plus(at(w), t)),
        )
        monoid = self.ring("R2", ring, R=T)
        u_in = self.algebra(13, monoid, G=T)
        nil_in = self.ring("R9", ring, R=T)
        fw_in = value(ring_hom, w, mw)
        below = self.ordered_ring("ORG4", ordered, nil_in, fw_in, u_in, fw_nonneg,
                                  R=T, x=nil, y=at(w), z=unit)
        below = self.replace(self.ring("R11", ring, u_in, R=T, x=unit), below,
                             lambda t: le(T, t, plus(at(w), unit)))
        below = self.replace(self.sym(split), below, lambda t: le(T, unit, t))
        self.order("LT5", poset_t(ordered), nil_in, u_in, value(ring_hom, x, mx),
                   self.ordered_ring("ORG13", ordered, R=T), below, P=T, x=nil, y=unit, z=at(x))
        self.end("ZH21")

        def difference(ring_hom, ring, p, q, mp_, mq):
            """f(p - q) = f(p) - f(q)."""
            nq = zneg(q)
            return self.chain(
                self.ring("RH3", ring_hom, mp_, neg_z(q, mq), R=self.Z, S=T, f=f, x=p, y=nq),
                self.congruence(self.ring("RH9", ring_z(), ring, ring_hom, mq, R=self.Z, S=T, f=f, x=q),
                                lambda t: plus(at(p), t)),
            )

        ordered, ring_hom, mx, my, below = self.begin("ZH22")
        ring = ring_t(ordered)
        ordered_z = self.integer("ZO10")
        d = self.zadd(y, zneg(x))
        md = add_z(my, neg_z(x, mx), y, zneg(x))
        gap = self.iff_out(self.ordered_ring("ORG9", ordered_z, mx, my, R=self.Z, x=x, y=y), below)
        positive = self.integer("ZH20", ordered, ring_hom, md, gap, x=d)
        positive = self.replace(difference(ring_hom, ring, y, x, my, mx), positive,
                                lambda t: le(T, nil, t))
        self.iff_out(self.ordered_ring("ORG9", ordered, value(ring_hom, x, mx), value(ring_hom, y, my),
                                       R=T, x=at(x), y=at(y)), positive, True)
        self.end("ZH22")

        ordered, ring_hom, mx, my, below = self.begin("ZH23")
        ring = ring_t(ordered)
        ordered_z = self.integer("ZO10")
        linear_z = self.integer("ZO7")
        goal = le(self.Z, x, y)
        denied = self.assume(self.neg(goal))
        strict = self.iff_out(self.order("LO4", linear_z, mx, my, P=self.Z, x=x, y=y), denied)
        ny = zneg(y)
        mny = neg_z(y, my)
        d = self.zadd(x, ny)
        md = add_z(mx, mny, x, ny)
        shifted = self.ordered_ring("ORG8", ordered_z, my, mx, mny, strict, R=self.Z, x=y, y=x, z=ny)
        shifted = self.replace(self.ring("R13", ring_z(), my, R=self.Z, x=y), shifted,
                               lambda t: lt(self.Z, t, d))
        positive = self.integer("ZH21", ordered, ring_hom, md, shifted, x=d)
        fx, fy = value(ring_hom, x, mx), value(ring_hom, y, my)
        nfy = self.negative(T, at(y))
        mnfy = self.ring("R12", ring, fy, R=T, x=at(y))
        above = self.ordered_ring("ORG4", ordered, fx, fy, mnfy, below, R=T, x=at(x), y=at(y), z=nfy)
        above = self.replace(self.ring("R13", ring, fy, R=T, x=at(y)), above,
                             lambda t: le(T, plus(at(x), nfy), t))
        above = self.replace(self.sym(difference(ring_hom, ring, x, y, mx, my)), above,
                             lambda t: le(T, t, nil))
        nil_in = self.ring("R9", ring, R=T)
        fd = value(ring_hom, d, md)
        impossible = self.order("LT3", poset_t(ordered), nil_in, fd, positive, P=T, x=nil, y=at(d))
        bottom = self.not_out(impossible, above)
        double = self.not_in(self.close(denied, bottom))
        self.mp(self.cite("二重否定除去", props={"φ": goal}), double)
        self.end("ZH23")

        ordered, ring_hom = self.begin("ZH24")

        def both(mx, my):
            forward = self.by_assumption(le(self.Z, x, y), lambda h: self.integer(
                "ZH22", ordered, ring_hom, mx, my, h, x=x, y=y))
            backward = self.by_assumption(le(T, at(x), at(y)), lambda h: self.integer(
                "ZH23", ordered, ring_hom, mx, my, h, x=x, y=y))
            return self.iff_in(forward, backward)

        order_line = self.bound(("x", "y"), (self.member(x, zc), self.member(y, zc)), both)
        mapping = self.ring("RH1", ring_hom, R=self.Z, S=T, f=f)
        poset = poset_t(ordered)

        def injective(mx, my, equal):
            fx = value(ring_hom, x, mx)
            same = self.order("PS1", poset, fx, P=T, x=at(x))
            forward = self.replace(equal, same, lambda t: le(T, at(x), t))
            backward = self.replace(equal, same, lambda t: le(T, t, at(x)))
            first = self.integer("ZH23", ordered, ring_hom, mx, my, forward, x=x, y=y)
            second = self.integer("ZH23", ordered, ring_hom, my, mx, backward, x=y, y=x)
            poset_z = self.order("LO1", self.integer("ZO7"), P=self.Z)
            return self.order("PS3", poset_z, mx, my, first, second, P=self.Z, x=x, y=y)

        law = self.bound(("x", "y"), (self.member(x, zc), self.member(y, zc), self.eq(at(x), at(y))),
                         injective)
        injection = self.map_property("IJ3", mapping, law, f=f, X=zc, Y=car)
        self.pair(injection, order_line)
        self.end("ZH24")

        ordered, = self.begin("ZH25")
        exists = self.integer("ZH19", ring_t(ordered))
        target = self.parse(STATEMENTS["ZH25"][2])

        def found(ring_hom):
            fact = self.pair(ring_hom, self.integer("ZH24", ordered, ring_hom))
            return self.ei(fact, "f", self.opened(target, "f"), f)

        self.using_witness(exists, "f", found)
        self.end("ZH25")

