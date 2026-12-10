"""Proofs for induced rings and the first isomorphism theorem."""

from dem.db.seeds.public_quotient_rings import QuotientRingProofs
from dem.db.seeds.public_ring_restrictions_data import (
    ADDITION, BOUNDED_ADDITION, BOUNDED_MULTIPLICATION, MULTIPLICATION, STATEMENTS,
)


class RingRestrictionProofs(QuotientRingProofs):
    def begin_restriction(self, key):
        return self.start(tuple(map(self.parse, STATEMENTS[key][1])))

    def finish_restriction(self, key):
        name, premises, conclusion = STATEMENTS[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))
        self.start()

    def rr(self, key, *args, **terms):
        return self.cite(STATEMENTS[key][0], terms=terms, args=args)

    def seed(self):
        self.seed_restriction_graph_equalities()
        self.seed_restriction_graphs()
        self.seed_restriction_operations()
        self.seed_restriction_additive_group()
        self.seed_restriction_monoid()
        self.seed_restriction_distribution()
        self.seed_restriction_inclusion()
        self.seed_image_factorization()

    def restriction(self, R, S):
        return self.op("RingRes", R, S)

    def subring_is_set(self, subring, R, S):
        subgroup = self.ideal("SR1", subring, R=R, S=S)
        return self.group("SG7", subgroup, G=self.additive_structure(R), S=S)

    def restricted_operation(self, add):
        return (self.add, "add", "AddOpr", "RRa", "RRc", "RR2", "SR7", ADDITION) if add else (
            self.multiply, "op", "Opr", "RRb", "RRd", "RR3", "SR3", MULTIPLICATION)


    def seed_restriction_graph_equalities(self):
        R, S, c, q, x, y, z = map(self.atom, ("R", "S", "c", "q", "x", "y", "z"))
        domain = self.square(S)
        for add, raw, bounded, key in (
            (True, ADDITION, BOUNDED_ADDITION, "RRk"),
            (False, MULTIPLICATION, BOUNDED_MULTIPLICATION, "RRl"),
        ):
            operation, symbol, opr, _, _, _, closure, _ = self.restricted_operation(add)
            ring, subring = self.begin_restriction(key)
            set_S = self.subring_is_set(subring, R, S)
            raw_body = self.opened(self.parse(raw), "q")
            bounds = self.opened(self.parse(bounded), "q")
            raw_exists = self.opened(raw_body, "x")
            bounded_exists = self.opened(bounds, "c")
            pairs = self.named(10, set_S, set_S, X=S, Y=S)
            value = lambda arg: self.ev(self.op(opr, R), arg)

            def forward(hit):
                def use(witness):
                    mx = self.left(witness)
                    my, equality = self.left(self.right(witness)), self.right(self.right(witness))
                    pair = self.ordered(x, y)
                    in_domain = self.pair_in_square(set_S, S, mx, my, x, y)
                    args = (ring, subring) if add else (subring,)
                    in_range = self.ideal(closure, *args, mx, my)
                    facts = self.conjoin(in_domain, in_range, self.definition(symbol, R, x, y), equality)
                    target = self.conj(self.member(pair, domain), self.conj(self.member(z, S), self.conj(
                        self.eq(z, value(pair)), self.eq(q, self.ordered(pair, z)))))
                    witnesses = self.ei(facts, "z", target, operation(R, x, y))
                    return self.ei(witnesses, "c", bounded_exists, pair)
                return self.using_witness(hit, "x", lambda first: self.using_witness(first, "y", use))

            def reverse(hit):
                def use(witness):
                    in_domain = self.left(witness)
                    value_eq = self.left(self.right(self.right(witness)))
                    q_eq = self.right(self.right(self.right(witness)))
                    coordinates = self.iff_out(self.ui(pairs, c), in_domain)

                    def convert(facts):
                        mx = self.left(facts)
                        my, pair_eq = self.left(self.right(facts)), self.right(self.right(facts))
                        pair = self.ordered(x, y)
                        equality = self.chain(value_eq, self.congruence(pair_eq, value),
                                              self.sym(self.definition(symbol, R, x, y)))
                        equal_q = self.chain(q_eq, self.congruence(pair_eq, lambda t: self.ordered(t, z)),
                                             self.congruence(equality, lambda t: self.ordered(pair, t)))
                        return self.ei(self.ei(self.conjoin(mx, my, equal_q), "y", self.opened(raw_exists, "y"), y),
                                       "x", raw_exists, x)
                    return self.using_witness(coordinates, "x", lambda first: self.using_witness(first, "y", convert))
                return self.using_witness(hit, "c", lambda first: self.using_witness(first, "z", use))

            law = self.gen(self.iff_in(self.by_assumption(raw_body, forward),
                                       self.by_assumption(bounds, reverse)), "q")
            self.mp(self.ax("ZF内包項外延性公理図式", {
                "φ¹": (raw_body, ("q",)), "ψ¹": (bounds, ("q",)),
            }), law)
            self.finish_restriction(key)

    def seed_restriction_graphs(self):
        R, S, c, x, y, z = map(self.atom, ("R", "S", "c", "x", "y", "z"))
        domain = self.square(S)

        for add in (True, False):
            operation, symbol, original, unique, _, _, closure, _ = self.restricted_operation(add)
            ring, subring = self.begin_restriction(unique)
            set_S = self.subring_is_set(subring, R, S)
            coordinates = self.named(10, set_S, set_S, X=S, Y=S)
            inside = self.assume(self.member(c, domain))
            value = lambda term: self.ev(self.op(original, R), term)

            def in_subset(witness):
                mx = self.left(witness)
                my, eq = self.left(self.right(witness)), self.right(self.right(witness))
                facts = (ring, subring) if add else (subring,)
                closed = self.ideal(closure, *facts, mx, my)
                equality = self.chain(self.definition(symbol, R, x, y),
                                      self.congruence(self.sym(eq), value))
                return self.replace_equal(equality, closed, lambda t: self.member(t, S))

            pieces = self.iff_out(self.ui(coordinates, c), inside)
            value_in_subset = self.using_witness(pieces, "x",
                lambda hit: self.using_witness(hit, "y", in_subset))
            predicate = self.conj(self.member(z, S), self.eq(z, value(c)))
            candidate = self.assume(predicate)
            unique_value = self.gen(self.close(candidate, self.right(candidate)), "z")
            witness = self.pair(value_in_subset, self.refl(value(c)))
            result = self.cite("一意存在:導入", {"φ¹": (predicate, ("z",))}, {"t": value(c)},
                               args=(witness, unique_value))
            self.gen(self.close(inside, result), "c")
            self.finish_restriction(unique)

        restricted = self.restriction(R, S)
        restricted_add, restricted_mul = (self.parse(item) for item in (ADDITION, MULTIPLICATION))
        for key, projection, symbol, value in (
            ("RR1", "RS1", "Car", S), ("RRc", "RS3", "AddOpr", restricted_add),
            ("RRd", "RS2", "Opr", restricted_mul),
        ):
            ring, subring = self.begin_restriction(key)
            set_S = self.subring_is_set(subring, R, S)
            set_domain = self.named(9, set_S, set_S, X=S, Y=S)
            sets = []
            for add, restricted_graph in ((True, restricted_add), (False, restricted_mul)):
                _, _, base_graph, unique, _, _, _, _ = self.restricted_operation(add)
                predicate = self.eq(y, self.ev(self.op(base_graph, R), c))
                is_map = self.condition_map("MP1", predicate, domain, S, set_domain, set_S,
                                            self.rr(unique, ring, subring))

                equal = self.rr("RRk" if add else "RRl", ring, subring)
                is_map = self.replace_equal(self.sym(equal), is_map, lambda t: self.op("IsMap", t, domain, S))
                sets.append(self.set_map_graph(restricted_graph, domain, S, is_map))
            equality = self.ring(projection, set_S, *sets, X=S, a=restricted_add, m=restricted_mul)
            self.replace_equal(self.sym(self.definition("RingRes", R, S)), equality,
                               lambda t: self.eq(self.op(symbol, t), value))
            self.finish_restriction(key)

    def seed_restriction_operations(self):
        R, S, c, x, y = map(self.atom, ("R", "S", "c", "x", "y"))
        domain = self.square(S)
        restricted = self.restriction(R, S)
        pair = self.ordered(x, y)
        for add in (True, False):
            operation, symbol, original, unique, projection, key, closure, _ = self.restricted_operation(add)
            ring, subring, mx, my = self.begin_restriction(key)
            set_S = self.subring_is_set(subring, R, S)
            set_domain = self.named(9, set_S, set_S, X=S, Y=S)
            in_domain = self.pair_in_square(set_S, S, mx, my, x, y)
            facts = (ring, subring) if add else (subring,)
            value_in_S = self.ideal(closure, *facts, mx, my)
            predicate = self.eq(y, self.ev(self.op(original, R), c))
            evaluated = self.condition_map(
                "MP2", predicate, domain, S, set_domain, set_S, self.rr(unique, ring, subring),
                in_domain, value_in_S, self.definition(symbol, R, x, y), x=pair, y=operation(R, x, y))
            self.chain(self.definition(symbol, restricted, x, y),
                       self.congruence(self.rr(projection, ring, subring), lambda t: self.ev(t, pair)),
                       self.congruence(self.rr("RRk" if add else "RRl", ring, subring), lambda t: self.ev(t, pair)),
                       evaluated)
            self.finish_restriction(key)

    def seed_restriction_additive_group(self):
        R, S, x, y = map(self.atom, ("R", "S", "x", "y"))
        restricted = self.restriction(R, S)
        base_group = self.additive_structure(R)
        group = self.op("Res", base_group, S)
        induced = self.additive_structure(restricted)
        ring, subring = self.begin_restriction("RR4")
        additive_group = self.additive_group(ring, R)
        subgroup = self.ideal("SR1", subring)
        group_graph = self.qg("RSa", additive_group, subgroup, G=base_group)
        normalized = self.congruence(self.additive_graph(R),
            lambda t: self.comp("q", self.some("x", self.some("y", self.conj(
                self.member(x, self.square(S)),
                self.conj(self.member(y, S), self.conj(self.eq(y, self.ev(t, x)),
                          self.eq(self.atom("q"), self.ordered(x, y)))))))))
        raw_same = self.chain(self.rr("RRk", ring, subring), self.sym(normalized), self.sym(group_graph))
        self.chain(
            self.congruence(self.rr("RR1", ring, subring), lambda t: self.op("mag", t, self.op("AddOpr", restricted))),
            self.congruence(self.rr("RRc", ring, subring), lambda t: self.op("mag", S, t)),
            self.congruence(raw_same, lambda t: self.op("mag", S, t)),
            self.sym(self.definition("Res", base_group, S)),
        )
        self.finish_restriction("RR4")

        ring, subring = self.begin_restriction("RRg")
        subgroup = self.ideal("SR1", subring)
        group_fact = self.qg("RS3", self.additive_group(ring, R), subgroup, G=base_group)
        same = self.rr("RR4", ring, subring)
        group_fact = self.replace_equal(self.sym(same), group_fact, lambda t: self.op("IsGroup", t))
        equal = self.chain(self.ring("AD2", self.carrier_is_set(restricted), R=restricted),
                           self.rr("RR1", ring, subring))

        def commute(mx, my):
            sx = self.replace_equal(equal, mx, lambda t: self.member(x, t))
            sy = self.replace_equal(equal, my, lambda t: self.member(y, t))
            rx = self.ideal("SR5", ring, subring, sx)
            ry = self.ideal("SR5", ring, subring, sy, x=y)
            set_carrier = self.carrier_is_set(restricted)
            return self.chain(
                self.ring("AD1", set_carrier, R=restricted),
                self.rr("RR2", ring, subring, sx, sy),
                self.ring("R8", ring, rx, ry),
                self.sym(self.rr("RR2", ring, subring, sy, sx, x=y, y=x)),
                self.sym(self.ring("AD1", set_carrier, R=restricted, x=y, y=x)),
            )

        self.abelian("AG3", group_fact, self.on_product(self.carrier(induced), commute), G=induced)
        self.finish_restriction("RRg")

        ring, subring = self.begin_restriction("RR7")
        self.chain(self.definition("zero", restricted),
                   self.congruence(self.rr("RR4", ring, subring), lambda t: self.op("unit", t)),
                   self.qg("RS4", self.additive_group(ring, R), self.ideal("SR1", subring), G=base_group),
                   self.sym(self.definition("zero", R)))
        self.finish_restriction("RR7")

    def seed_restriction_monoid(self):
        R, S, c, x, y, z = map(self.atom, ("R", "S", "c", "x", "y", "z"))
        restricted = self.restriction(R, S)
        carrier, domain = self.carrier(restricted), self.square(S)
        ring, subring = self.begin_restriction("RRe")
        semigroup = self.multiplicative_semigroup(ring, R)
        set_S = self.subring_is_set(subring, R, S)
        set_domain = self.named(9, set_S, set_S, X=S, Y=S)
        equal = self.rr("RR1", ring, subring)
        op_graph = self.op("Opr", restricted)
        condition = self.eq(y, self.ev(self.op("Opr", R), c))
        map_fact = self.condition_map("MP1", condition, domain, S, set_domain, set_S,
                                      self.rr("RRb", ring, subring))
        map_fact = self.replace_equal(self.sym(self.rr("RRl", ring, subring)), map_fact,
                                      lambda t: self.op("IsMap", t, domain, S))
        map_fact = self.replace_equal(self.sym(self.rr("RRd", ring, subring)), map_fact,
                                      lambda t: self.op("IsMap", t, domain, S))
        map_fact = self.replace_equal(self.sym(equal), map_fact, lambda t: self.op("IsMap", op_graph, self.square(t), t))
        terms = (x, y, z)
        guards = tuple(self.assume(self.member(t, carrier)) for t in terms)
        sx, sy, sz = (self.replace_equal(equal, mv, lambda t: self.member(v, t))
                      for v, mv in zip(terms, guards, strict=True))
        rx, ry, rz = (self.ideal("SR5", ring, subring, mv, x=v)
                      for v, mv in zip(terms, (sx, sy, sz), strict=True))
        xy, yz = self.multiply(R, x, y), self.multiply(R, y, z)
        left = self.chain(
            self.congruence(self.rr("RR3", ring, subring, sx, sy), lambda t: self.multiply(restricted, t, z)),
            self.rr("RR3", ring, subring, self.ideal("SR3", subring, sx, sy), sz, x=xy, y=z),
        )
        right = self.chain(
            self.congruence(self.rr("RR3", ring, subring, sy, sz, x=y, y=z),
                            lambda t: self.multiply(restricted, x, t)),
            self.rr("RR3", ring, subring, sx, self.ideal("SR3", subring, sy, sz, x=y, y=z), y=yz),
        )
        assoc = self.chain(left, self.algebra(8, semigroup, rx, ry, rz, G=R), self.sym(right))
        self.algebra(9, self.carrier_is_set(restricted), map_fact,
                    self.close_all(guards, assoc, ("x", "y", "z")), G=restricted)
        self.finish_restriction("RRe")

        ring, subring = self.begin_restriction("RRj")
        base_unit = self.op("unit", R)
        base_monoid = self.ring("R2", ring)
        unit_in_S = self.ideal("SR2", subring)
        equal = self.rr("RR1", ring, subring)
        unit_in_carrier = self.replace_equal(self.sym(equal), unit_in_S, lambda t: self.member(base_unit, t))
        guard = self.assume(self.member(x, carrier))
        in_S = self.replace_equal(equal, guard, lambda t: self.member(x, t))
        rx = self.ideal("SR5", ring, subring, in_S)
        left = self.chain(self.rr("RR3", ring, subring, unit_in_S, in_S, x=base_unit, y=x),
                          self.algebra(14, base_monoid, rx, G=R))
        right = self.chain(self.rr("RR3", ring, subring, in_S, unit_in_S, y=base_unit),
                           self.algebra(15, base_monoid, rx, G=R))
        law = self.close_all((guard,), self.pair(left, right), ("x",))
        self.pair(unit_in_carrier, law)
        self.finish_restriction("RRj")

        for key, number in (("RRf", 17), ("RR6", 16)):
            ring, subring = self.begin_restriction(key)
            facts = self.rr("RRj", ring, subring)
            self.algebra(number, self.rr("RRe", ring, subring), self.left(facts), self.right(facts),
                         G=restricted, u=base_unit)
            self.finish_restriction(key)

    def seed_restriction_distribution(self):
        R, S, x, y, z = map(self.atom, ("R", "S", "x", "y", "z"))
        restricted = self.restriction(R, S)
        for key, left in (("RRh", True), ("RRi", False)):
            ring, subring, *members = self.begin_restriction(key)
            terms = (x, y, z)
            outer, a, b = terms if left else (z, x, y)
            mo, ma, mb = members if left else (members[2], members[0], members[1])
            original = [self.ideal("SR5", ring, subring, member, x=term)
                        for term, member in zip(terms, members, strict=True)]

            def order(first, second):
                return (first, second) if left else (second, first)

            def mul(structure, inner):
                return self.multiply(structure, *order(outer, inner))

            def mul_rule(inner, membership):
                x1, y1 = order(outer, inner)
                return self.rr("RR3", ring, subring, *order(mo, membership), x=x1, y=y1)

            total = self.add(R, a, b)
            total_member = self.ideal("SR7", ring, subring, ma, mb, x=a, y=b)
            reduction_left = self.chain(
                self.congruence(self.rr("RR2", ring, subring, ma, mb, x=a, y=b), lambda t: mul(restricted, t)),
                mul_rule(total, total_member),
            )
            p1, p2 = mul(R, a), mul(R, b)
            p1_member = self.ideal("SR3", subring, *order(mo, ma),
                                   **dict(zip(("x", "y"), order(outer, a), strict=True)))
            p2_member = self.ideal("SR3", subring, *order(mo, mb),
                                   **dict(zip(("x", "y"), order(outer, b), strict=True)))
            reduction_right = self.chain(
                self.congruence(mul_rule(a, ma), lambda t: self.add(restricted, t, mul(restricted, b))),
                self.congruence(mul_rule(b, mb), lambda t: self.add(restricted, p1, t)),
                self.rr("RR2", ring, subring, p1_member, p2_member, x=p1, y=p2),
            )
            self.chain(reduction_left, self.ring("R3" if left else "R4", ring, *original),
                       self.sym(reduction_right))
            self.finish_restriction(key)

        ring, subring = self.begin_restriction("RR5")
        carrier = self.carrier(restricted)
        equal = self.rr("RR1", ring, subring)
        terms = (x, y, z)
        guards = tuple(self.assume(self.member(t, carrier)) for t in terms)
        members = [self.replace_equal(equal, mv, lambda t: self.member(v, t))
                   for v, mv in zip(terms, guards, strict=True)]
        laws = self.pair(self.rr("RRh", ring, subring, *members),
                         self.rr("RRi", ring, subring, *members))
        self.ring("R5", self.rr("RRg", ring, subring), self.rr("RRf", ring, subring),
                  self.close_all(guards, laws, ("x", "y", "z")), R=restricted)
        self.finish_restriction("RR5")

    def seed_restriction_inclusion(self):
        R, S, x, y = map(self.atom, ("R", "S", "x", "y"))
        restricted, identity = self.restriction(R, S), self.op("id", S)
        base_group = self.additive_structure(R)
        ring, subring = self.begin_restriction("RR8")
        set_S = self.subring_is_set(subring, R, S)
        subgroup = self.ideal("SR1", subring)
        map_fact = self.qg("RSf", self.additive_group(ring, R), subgroup, G=base_group)
        map_fact = self.replace_equal(self.additive_carrier(R), map_fact,
                                      lambda t: self.op("IsMap", identity, S, t))
        equal = self.rr("RR1", ring, subring)
        map_fact = self.replace_equal(self.sym(equal), map_fact,
                                      lambda t: self.op("IsMap", identity, t, self.carrier(R)))
        unit_value = self.chain(
            self.congruence(self.rr("RR6", ring, subring), lambda t: self.ev(identity, t)),
            self.named(48, set_S, self.ideal("SR2", subring), X=S, x=self.op("unit", R)),
        )

        def preserves(mx, my, add):
            operation, _, _, _, _, key, closure, _ = self.restricted_operation(add)
            sx = self.replace_equal(equal, mx, lambda t: self.member(x, t))
            sy = self.replace_equal(equal, my, lambda t: self.member(y, t))
            base_args = (ring, subring) if add else (subring,)
            member = self.ideal(closure, *base_args, sx, sy)
            return self.chain(
                self.congruence(self.rr(key, ring, subring, sx, sy), lambda t: self.ev(identity, t)),
                self.named(48, set_S, member, X=S, x=operation(R, x, y)),
                self.congruence(self.sym(self.named(48, set_S, sx, X=S)),
                                lambda t: operation(R, t, y)),
                self.congruence(self.sym(self.named(48, set_S, sy, X=S, x=y)),
                                lambda t: operation(R, self.ev(identity, x), t)),
            )

        additive, multiplicative = (self.on_product(self.carrier(restricted), lambda mx, my: preserves(mx, my, add))
                                    for add in (True, False))
        self.ring("RH5", map_fact, unit_value, additive, multiplicative, f=identity, R=restricted, S=R)
        self.finish_restriction("RR8")

    def on_image(self, R, S, f, ring_S, hom, subring):
        X, Y = self.carrier(R), self.carrier(S)
        image = self.op("Image", f, X)
        restricted = self.restriction(S, image)
        onto = self.quote("IM4", self.carrier_is_set(R), self.carrier_is_set(S), self.ring("RH1", hom), X=X, Y=Y)
        equal = self.rr("RR1", ring_S, subring, R=S, S=image)
        return self.replace_equal(self.sym(equal), onto, lambda t: self.op("IsSurjection", f, X, t))

    def seed_image_factorization(self):
        R, S, f, g, x, y, z = map(self.atom, ("R", "S", "f", "g", "x", "y", "z"))
        X = self.carrier(R)
        image = self.op("Image", f, X)
        restricted = self.restriction(S, image)
        carrier = self.carrier(restricted)
        kernel, new_kernel = self.ring_kernel(f, R, S), self.ring_kernel(f, R, restricted)

        ring_R, ring_S, hom = self.begin_restriction("RTd")
        subring = self.ideal("RK6", ring_R, ring_S, hom)
        onto = self.on_image(R, S, f, ring_S, hom, subring)
        map_fact = self.quote("SJ1", onto, X=X, Y=carrier)
        equal = self.rr("RR1", ring_S, subring, R=S, S=image)
        set_X, set_Y = self.carrier_is_set(R), self.carrier_is_set(restricted)
        unit_value = self.chain(self.ring("RH2", hom), self.sym(self.rr("RR6", ring_S, subring, R=S, S=image)))

        def preserves(mx, my, add):
            fx, fy = self.ev(f, x), self.ev(f, y)
            members = [self.left(self.named(34, set_X, set_Y, map_fact, member, X=X, Y=carrier, x=term))
                       for member, term in ((mx, x), (my, y))]
            into_image = [self.replace_equal(equal, member, lambda t: self.member(term, t))
                          for member, term in zip(members, (fx, fy), strict=True)]
            return self.chain(self.ring("RH3" if add else "RH4", hom, mx, my),
                        self.sym(self.rr("RR2" if add else "RR3", ring_S, subring, *into_image,
                                         R=S, S=image, x=fx, y=fy)))

        additive, multiplicative = (self.on_product(X, lambda mx, my: preserves(mx, my, add))
                                    for add in (True, False))
        self.ring("RH5", map_fact, unit_value, additive, multiplicative, S=restricted)
        self.finish_restriction("RTd")

        ring_R, ring_S, hom = self.begin_restriction("RTe")
        G = self.additive_structure(R)
        subring = self.ideal("RK6", ring_R, ring_S, hom)
        zero = self.rr("RR7", ring_S, subring, R=S, S=image)
        set_X = self.carrier_is_set(R)
        set_add = self.replace_equal(self.sym(self.ring("AD2", set_X)), set_X, self.isset)
        set_old = self.group("K0", set_add, G=G, H=self.additive_structure(S))
        set_new = self.group("K0", set_add, G=G, H=self.additive_structure(restricted))
        old_test = self.ideal("RK1", set_X, x=z)
        new_test = self.ideal("RK1", set_X, S=restricted, x=z)

        def transfer(hit, before, after, same):
            source = self.iff_out(before, hit)
            fact = self.pair(self.left(source), self.chain(self.right(source), same))
            return self.iff_out(after, fact, True)

        self.equal_by_membership(new_kernel, kernel, set_new, set_old, z,
            lambda hit: transfer(hit, new_test, old_test, zero),
            lambda hit: transfer(hit, old_test, new_test, self.sym(zero)))
        self.finish_restriction("RTe")

        ring_R, ring_S, hom = self.begin_restriction("RT3")
        subring = self.ideal("RK6", ring_R, ring_S, hom)
        onto = self.on_image(R, S, f, ring_S, hom, subring)
        target = self.rr("RR5", ring_S, subring, R=S, S=image)
        existence = self.qr("RT2", ring_R, target, self.rr("RTd", ring_R, ring_S, hom), onto, S=restricted)
        same = self.rr("RTe", ring_R, ring_S, hom)
        self.replace_equal(same, existence, lambda t: self.quant("∃!", "g", self.conj(
            self.op("IsRingIso", g, self.quotient_ring(R, t), restricted),
            self.all("x", self.imp(self.member(x, X),
                                   self.eq(self.ev(g, self.ring_class(R, t, x)), self.ev(f, x)))),
        )))
        self.finish_restriction("RT3")
