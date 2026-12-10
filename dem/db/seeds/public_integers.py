"""Verified construction of the integer ring from natural-number pairs."""

from dem.db.seeds.public_arithmetic import STATEMENTS as ARITHMETIC
from dem.db.seeds.public_grothendieck import GrothendieckProofs
from dem.db.seeds.public_natural_numbers import NaturalProofs
from dem.db.seeds.public_rings import RingProofs
from dem.db.seeds.public_set_tools import completed
from dem.db.seeds.public_integers_data import INTEGER_DEFINITIONS, RSTR, STATEMENTS
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService


THEOREM_NAMES = tuple(name for name, _, _ in STATEMENTS.values())


def register_definitions(session):
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    for name, kind, parameters, body, latex in INTEGER_DEFINITIONS:
        key = f"dem.public.integers::{name}"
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

        for key, rule, symbol, rhs in (
            ("Z1", "RS1", "Car", group_car), ("Z10", "RS2", "Opr", self.qmul),
            ("ZaddProjection", "RS3", "AddOpr", group_opr),
        ):
            self.begin(key)
            sets = self.unpack(self.integer("Zsets"), 2)
            projection = self.ring(rule, *sets, X=group_car, a=group_opr, m=self.qmul)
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
        self.conjoin(*(self.ring(rule, sc, set_add, sm, X=self.car, a=addition)
                       for rule in ("RS1", "RS2", "RS3")))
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
        rhs = self.parts(self.tokens(self.definition("ℤ")))[1]
        group_car, group_add, _ = self.parts(rhs)
        self.chain(
            self.congruence(self.integer("Z1"), lambda t: self.op("ringStr", t, addition, m)),
            self.congruence(self.integer("ZaddProjection"), lambda t: self.op("ringStr", group_car, t, m)),
            self.congruence(self.trans(unique, self.integer("Z10")), lambda t: self.op("ringStr", group_car, group_add, t)),
            self.sym(self.definition("ℤ")),
        )
        self.end("U2")
