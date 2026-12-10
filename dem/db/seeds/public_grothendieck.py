"""Proofs of the group completion of a commutative monoid."""

from dem.db.seeds.public_groups import GroupProofs
from dem.db.seeds.public_map_properties import MapPropertyProofs
from dem.db.seeds.public_grothendieck_data import DESCENT_GRAPH_M, GROUPS_STATEMENTS, desc_value


class GrothendieckProofs(GroupProofs, MapPropertyProofs):
    def seed(self):
        self.seed_group_bridges()
        self.seed_completion_relation()
        self.seed_transitive_calculation()
        self.seed_equivalence(transitive_only=True)
        self.seed_equivalence()
        self.seed_cancellation_relation()
        self.seed_pair_operation_relation()
        self.seed_pair_operation()
        self.seed_pair_compatibility()
        self.seed_congruence()
        self.seed_quotient_values()
        self.seed_completion_semigroup()
        self.seed_completion_identities()
        self.seed_abelian_completion()
        self.seed_embedding_graph()
        self.seed_embedding_properties()
        self.seed_extension_uniqueness()
        self.seed_descent_map()
        self.seed_descent_compatibility()
        self.seed_descent_multiplication()
        self.seed_universal_property()

    def completion(self, key, *args, **terms):
        return self.cite(GROUPS_STATEMENTS[key][0], terms=terms, args=args)

    def begin_completion(self, key):
        return self.start(tuple(map(self.parse, GROUPS_STATEMENTS[key][1])))

    def finish_completion(self, key):
        name, premises, conclusion = GROUPS_STATEMENTS[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))
        self.start()

    def seed_group_bridges(self):
        G, H, f, x, y, g, h = map(self.atom, ("G", "H", "f", "x", "y", "g", "h"))
        abelian, = self.begin_completion("AG6")
        monoid = self.group(16, self.abelian("AG1", abelian))
        law = self.on_product(self.carrier(G), lambda mx, my: self.abelian("AG2", abelian, mx, my))
        self.algebra("CM3", monoid, law)
        self.finish_completion("AG6")

        self.begin_completion("GH0")
        group = self.definition("IsGroupHom", f, G, H)
        monoid = self.definition("IsMonoidHom", f, G, H)
        ghom, body = self.parts(self.tokens(group))
        mhom, _ = self.parts(self.tokens(monoid))
        forward = self.by_assumption(ghom, lambda fact: self.iff_out(monoid, self.iff_out(group, fact), True))
        reverse = self.by_assumption(mhom, lambda fact: self.iff_out(group, self.iff_out(monoid, fact), True))
        self.iff_in(forward, reverse)
        self.finish_completion("GH0")

        group, mg, mh, commute = self.begin_completion("GC1")
        monoid = self.group(16, group)
        semigroup = self.algebra(12, monoid)
        inverse = self.inverse(G, g)
        mi = self.group(19, group, mg)
        right_inverse = self.group(20, group, mg)
        gh = self.multiply(G, g, h)
        left, right = self.multiply(G, inverse, h), self.multiply(G, h, inverse)
        left_belongs = self.algebra(7, semigroup, mi, mh, x=inverse, y=h)
        right_belongs = self.algebra(7, semigroup, mh, mi, x=h, y=inverse)
        cancellation = self.chain(
            self.sym(self.algebra(8, semigroup, mg, mi, mh, x=g, y=inverse, z=h)),
            self.congruence(right_inverse, lambda e: self.multiply(G, e, h)),
            self.algebra(14, monoid, mh, x=h),
            self.sym(self.algebra(15, monoid, mh, x=h)),
            self.congruence(self.sym(right_inverse), lambda e: self.multiply(G, h, e)),
            self.sym(self.algebra(8, semigroup, mh, mg, mi, x=h, y=g, z=inverse)),
            self.congruence(self.sym(commute), lambda t: self.multiply(G, t, inverse)),
            self.algebra(8, semigroup, mg, mh, mi, x=g, y=h, z=inverse),
        )
        self.group(24, group, mg, left_belongs, right_belongs, cancellation, x=left, y=right)
        self.finish_completion("GC1")
    def witness_many(self, exists, variables, derive):
        if not variables:
            return derive(exists)
        return self.using_witness(exists, variables[0], lambda fact: self.witness_many(fact, variables[1:], derive))

    def nested_witness(self, existential, bindings, fact):
        if not bindings:
            return fact
        variable, value = bindings[0]
        opened = self.opened(existential, variable)
        instance = self.ps.compute_substituted_tokens(
            self.fid(opened), self.sigma(terms={variable: value}),
        )
        inner = self.nested_witness(instance, bindings[1:], fact)
        return self.ei(inner, variable, opened, value)

    def unpack(self, fact, count):
        items = []
        for _ in range(count):
            items.append(self.left(fact))
            fact = self.right(fact)
        return (*items, fact)

    def carrier_pair(self, set_carrier, left, right, left_in, right_in):
        carrier = self.carrier(self.atom("M"))
        return self.pair_in_cartesian((set_carrier, set_carrier), carrier, carrier,
                                      left, right, left_in, right_in)

    def seed_completion_relation(self):
        M, q, a, b, c, d = map(self.atom, ("M", "q", "a", "b", "c", "d"))
        carrier = self.carrier(M)
        pairs = self.square(carrier)
        relation = self.op("GrRel", M)
        variables = ("e", "h", "n", "u")
        e, h, n, u = map(self.atom, variables)
        left, right = self.ordered(a, b), self.ordered(c, d)
        other_left, other_right = self.ordered(e, h), self.ordered(n, u)
        quad = self.ordered(left, right)

        *members, equal = self.begin_completion("GRc")
        set_a, set_b, set_c, set_d, set_e, set_h, set_n, set_u = map(self.set_member, members)
        split = self.equal_coordinates(left, right, other_left, other_right,
                                       tuple(self.set_ordered(*self.parts(pair))
                                             for pair in (left, right, other_left, other_right)), equal)
        first = self.equal_coordinates(a, b, e, h, (set_a, set_b, set_e, set_h), self.left(split))
        second = self.equal_coordinates(c, d, n, u, (set_c, set_d, set_n, set_u), self.right(split))
        self.conjoin(self.left(first), self.right(first), self.left(second), self.right(second))
        self.finish_completion("GRc")

        sets, = self.begin_completion("GRa")
        defn = self.definition("GrRel", M)
        condition = self.definition_predicate(defn, "q")
        set_pairs = self.named(9, sets, sets, X=carrier, Y=carrier)
        bound = self.square(pairs)
        set_bound = self.named(9, set_pairs, set_pairs, X=pairs, Y=pairs)

        def into_bound(fact):
            def explicit(witness):
                me, mh, mn, mu, _, equal = self.unpack(witness, 5)
                p = self.carrier_pair(sets, e, h, me, mh)
                q = self.carrier_pair(sets, n, u, mn, mu)
                joined = self.pair_in_cartesian((set_pairs, set_pairs), pairs, pairs,
                                                other_left, other_right, p, q)
                return self.replace(self.sym(equal), joined, lambda term: self.member(term, bound))
            return self.witness_many(fact, variables, explicit)

        bound_rule = self.by_assumption(condition, into_bound)

        def apply_bound(fact):
            return self.mp(bound_rule, fact)

        set_term = self.bounded_comprehension("q", bound, set_bound, condition, apply_bound)
        set_rel = self.replace(self.sym(defn), set_term, self.isset)
        char = self.defined_membership(defn, "q", q, set_rel)
        subset = self.subset_in(relation, bound, self.close_all(
            (guard := self.assume(self.member(q, relation)),),
            apply_bound(self.right(self.iff_out(char, guard))), ("q",),
        ))
        self.iff_out(self.definition("IsRelation", relation, pairs, pairs),
                     self.pair(set_rel, subset), True)
        self.finish_completion("GRa")

        sets, ma, mb, mc, md = self.begin_completion("GR1")
        defn = self.definition("GrRel", M)
        rel = self.completion("GRa", sets)
        set_rel = self.left(self.iff_out(self.definition("IsRelation", relation, pairs, pairs), rel))
        char = self.defined_membership(defn, "q", quad, set_rel)
        membership, condition = self.parts(self.tokens(char))
        _, witnesses = self.parts(condition)
        _, target = self.parts(self.parse(GROUPS_STATEMENTS["GR1"][2]))
        set_quad = self.set_ordered(left, right)

        def forward(belongs):
            body = self.right(self.iff_out(char, belongs))

            def project(witness):
                me, mh, mn, mu, equality_witness, equal = self.unpack(witness, 5)
                equalities = self.completion("GRc", me, mh, mn, mu, ma, mb, mc, md, self.sym(equal),
                                             a=e, b=h, c=n, d=u, e=a, h=b, n=c, u=d)
                for equality, variable in zip(self.unpack(equalities, 3), variables, strict=True):
                    value = self.tokens(equality_witness)
                    equality_witness = self.replace(equality, equality_witness, lambda term: self.ps.compute_substituted_tokens(
                        self.fid(value), self.sigma(terms={variable: term})))
                return equality_witness

            return self.witness_many(body, variables, project)

        def backward(witness):
            condition = self.conjoin(ma, mb, mc, md, witness, self.refl(quad))
            witnesses_hold = self.nested_witness(witnesses, tuple(zip(variables, (a, b, c, d), strict=True)),
                                                  condition)
            return self.iff_out(char, self.pair(self.element(set_quad), witnesses_hold), True)

        self.iff_in(self.by_assumption(membership, forward), self.by_assumption(target, backward))
        self.finish_completion("GR1")

    def seed_cancellation_relation(self):
        M, a, b, c, d, k = map(self.atom, ("M", "a", "b", "c", "d", "k"))
        monoid, cancel, *members = self.begin_completion("GR13")
        monoid_fact = self.algebra("CM1", monoid, G=M)
        semigroup = self.algebra(12, monoid_fact, G=M)
        sets = self.algebra(5, semigroup, G=M)
        criterion = self.completion("GR1", sets, *members)
        related, exists = self.parts(self.tokens(criterion))
        ad, cb = self.multiply(M, a, d), self.multiply(M, c, b)
        ad_in = self.algebra(7, semigroup, members[0], members[3], G=M, x=a, y=d)
        cb_in = self.algebra(7, semigroup, members[2], members[1], G=M, x=c, y=b)

        def cancel_witness(membership):
            def derive(fact):
                return self.apply(self.uis(cancel, ad, cb, k), ad_in, cb_in, self.left(fact), self.right(fact))

            return self.using_witness(self.iff_out(criterion, membership), "k", derive)

        def introduce_witness(equal):
            unit = self.op("unit", M)
            unit_in = self.algebra(13, monoid_fact, G=M)
            witnessed = self.ei(self.pair(unit_in, self.congruence(equal, lambda t: self.multiply(M, t, unit))),
                                "k", self.opened(exists, "k"), unit)
            return self.iff_out(criterion, witnessed, True)

        self.iff_in(self.by_assumption(related, cancel_witness),
                    self.by_assumption(self.eq(ad, cb), introduce_witness))
        self.finish_completion("GR13")

    def components(self, set_carrier, membership, variables, derive):
        M = self.atom("M")
        carrier = self.carrier(M)
        element, _ = self.parts(self.tokens(membership))
        domain = self.named(10, set_carrier, set_carrier, X=carrier, Y=carrier)
        witnesses = self.iff_out(self.ui(domain, element), membership)
        coords = tuple(map(self.atom, variables))
        pair = self.ordered(*coords)
        return self.witness_many(witnesses, variables, lambda facts: derive(
            coords, pair, *self.unpack(facts, 2),
        ))

    def relation_criterion(self, set_carrier, terms, memberships):
        subs = dict(zip(("a", "b", "c", "d"), terms, strict=True))
        return self.completion("GR1", set_carrier, *memberships, **subs)

    def relation_from_witness(self, criterion, witness, member, equality):
        _, exists = self.parts(self.tokens(criterion))
        fact = self.ei(self.pair(member, equality), "k", self.opened(exists, "k"), witness)
        return self.iff_out(criterion, fact, True)

    def seed_transitive_calculation(self):
        M = self.atom("M")
        given, *rest = self.begin_completion("GRb")
        *members, first, second = rest
        a, b, c, d, e, s, k, l = (tuple(self.atom(name)) for name in ("a", "b", "c", "d", "e", "s", "k", "l"))
        semigroup = self.algebra(12, self.algebra("CM1", given, G=M), G=M)
        known = dict(zip((a, b, c, d, e, s, k, l), members, strict=True))

        def op(x, y):
            return tuple(self.multiply(M, list(x), list(y)))

        def belongs(term):
            if term not in known:
                x, y = map(tuple, self.parts(list(term))[1:])
                known[term] = self.algebra(7, semigroup, belongs(x), belongs(y), G=M, x=list(x), y=list(y))
            return known[term]

        def assoc(x, y, z):
            return self.algebra(8, semigroup, belongs(x), belongs(y), belongs(z),
                                G=M, x=list(x), y=list(y), z=list(z))

        def swap(x, y):
            return self.algebra("CM2", given, belongs(x), belongs(y), G=M, x=list(x), y=list(y))

        def cross(x, y, z, w):
            return self.algebra("CM4", given, belongs(x), belongs(y), belongs(z), belongs(w),
                                G=M, x=list(x), y=list(y), z=list(z), w=list(w))

        def right_by_l(term):
            return list(op(tuple(term), l))

        ad, cb, af, dk, bk, cf, ed = op(a, d), op(c, b), op(a, s), op(d, k), op(b, k), op(c, s), op(e, d)
        self.chain(
            self.sym(assoc(af, dk, l)),
            self.congruence(cross(a, s, d, k), right_by_l),
            self.congruence(swap(s, k), lambda t: list(op(op(ad, tuple(t)), l))),
            self.congruence(self.sym(assoc(ad, k, s)), right_by_l),
            self.congruence(first, lambda t: list(op(op(tuple(t), s), l))),
            self.congruence(assoc(cb, k, s), right_by_l),
            self.congruence(swap(k, s), lambda t: list(op(op(cb, tuple(t)), l))),
            self.congruence(cross(c, b, s, k), right_by_l),
            assoc(cf, bk, l),
            self.congruence(swap(bk, l), lambda t: list(op(cf, tuple(t)))),
            self.sym(assoc(cf, l, bk)),
            self.congruence(second, lambda t: list(op(tuple(t), bk))),
            assoc(ed, l, bk),
            self.congruence(swap(l, bk), lambda t: list(op(ed, tuple(t)))),
            self.sym(assoc(ed, bk, l)),
            self.congruence(cross(e, d, b, k), right_by_l),
            assoc(op(e, b), dk, l),
        )
        self.finish_completion("GRb")

    def seed_equivalence(self, *, transitive_only=False):
        M, x, y, z, k, l = map(self.atom, ("M", "x", "y", "z", "k", "l"))
        carrier = self.carrier(M)
        pairs = self.square(carrier)
        relation = self.op("GrRel", M)
        key = "GRb′" if transitive_only else "GR2"
        given, = self.begin_completion(key)
        monoid = self.algebra("CM1", given, G=M)
        semigroup = self.algebra(12, monoid, G=M)
        sets = self.algebra(5, semigroup, G=M)
        set_pairs = self.named(9, sets, sets, X=carrier, Y=carrier)
        set_relation = self.completion("GRa", sets)
        unit = self.op("unit", M)
        unit_in = self.algebra(13, monoid, G=M)
        mx, my, mz = (self.assume(self.member(term, pairs)) for term in (x, y, z))
        xy = self.assume(self.member(self.ordered(x, y), relation))
        yz = self.assume(self.member(self.ordered(y, z), relation))

        def related(left, right):
            return self.member(self.ordered(left, right), relation)

        def reflexive(coords, pair, ma, mb, equal):
            a, b = coords
            match = self.relation_criterion(sets, (*coords, *coords), (ma, mb, ma, mb))
            at_pair = self.relation_from_witness(
                match, unit, unit_in, self.refl(self.multiply(M, self.multiply(M, a, b), unit)),
            )
            return self.replace(self.sym(equal), at_pair, lambda term: related(term, term))

        if not transitive_only:
            reflexivity = self.close_all((mx,), self.components(sets, mx, ("a", "b"), reflexive), ("x",))

        def compare(left, right, source):
            coords_a, pair_a, ma, mb, ea = left
            coords_b, pair_b, mc, md, eb = right
            criterion = self.relation_criterion(sets, (*coords_a, *coords_b), (ma, mb, mc, md))
            hit_a = self.replace(ea, source, lambda term: related(term, self.parts(self.parts(self.tokens(source))[0])[1]))
            hit_b = self.replace(eb, hit_a, lambda term: related(pair_a, term))
            return self.iff_out(criterion, hit_b)

        def symmetric(left, right):
            coords_a, pair_a, ma, mb, ea = left
            coords_b, pair_b, mc, md, eb = right
            witness = compare(left, right, xy)
            criterion = self.relation_criterion(sets, (*coords_b, *coords_a), (mc, md, ma, mb))

            def reverse(fact):
                return self.relation_from_witness(criterion, k, self.left(fact), self.sym(self.right(fact)))

            at_pair = self.using_witness(witness, "k", reverse)
            at_y = self.replace(self.sym(eb), at_pair, lambda term: related(term, pair_a))
            return self.replace(self.sym(ea), at_y, lambda term: related(y, term))

        if not transitive_only:
            symmetry = self.close_all((mx, my, xy), self.components(sets, mx, ("a", "b"), lambda *left:
                self.components(sets, my, ("c", "d"), lambda *right: symmetric(left, right))), ("x", "y"))

        def transitive(left, middle, right):
            coords_a, pair_a, ma, mb, ea = left
            coords_b, pair_b, mc, md, eb = middle
            coords_c, pair_c, me, ms, ec = right
            a, b = coords_a
            c, d = coords_b
            e, s = coords_c
            first, second = compare(left, middle, xy), compare(middle, right, yz)
            criterion = self.relation_criterion(sets, (*coords_a, *coords_c), (ma, mb, me, ms))

            def build(witness_k, witness_l):
                mk, ek = self.left(witness_k), self.right(witness_k)
                ml, el = self.left(witness_l), self.right(witness_l)
                dk = self.multiply(M, d, k)
                mdk = self.algebra(7, semigroup, md, mk, x=d, y=k, G=M)
                value = self.multiply(M, dk, l)
                member = self.algebra(7, semigroup, mdk, ml, x=dk, y=l, G=M)
                equal = self.completion("GRb", given, ma, mb, mc, md, me, ms, mk, ml, ek, el)
                return self.relation_from_witness(criterion, value, member, equal)

            at_pair = self.using_witness(first, "k", lambda left:
                self.using_witness(second, "l", lambda right: build(left, right)))
            at_x = self.replace(self.sym(ea), at_pair, lambda term: related(term, pair_c))
            return self.replace(self.sym(ec), at_x, lambda term: related(x, term))

        if transitive_only:
            transitivity = self.close_all((mx, my, mz, xy, yz), self.components(sets, mx, ("a", "b"), lambda *left:
                self.components(sets, my, ("c", "d"), lambda *middle:
                    self.components(sets, mz, ("e", "s"), lambda *right: transitive(left, middle, right)))),
                ("x", "y", "z"))
        else:
            transitivity = self.completion("GRb′", given)
            self.quote("ER6", set_pairs, set_relation, reflexivity, symmetry, transitivity, X=pairs, R=relation)
        self.finish_completion(key)

    def pair_operation(self, *terms):
        M = self.atom("M")
        a, b, c, d = terms
        return self.ordered(self.multiply(M, a, c), self.multiply(M, b, d))

    def pair_operation_member(self, semigroup, sets, terms, members):
        M = self.atom("M")
        ma, mb, mc, md = members
        a, b, c, d = terms
        left = self.algebra(7, semigroup, ma, mc, G=M, x=a, y=c)
        right = self.algebra(7, semigroup, mb, md, G=M, x=b, y=d)
        return self.carrier_pair(sets, self.multiply(M, a, c), self.multiply(M, b, d), left, right)

    def pair_quad_member(self, sets, set_pairs, terms, members):
        a, b, c, d = terms
        ma, mb, mc, md = members
        pairs = self.square(self.carrier(self.atom("M")))
        return self.pair_in_cartesian(
            (set_pairs, set_pairs), pairs, pairs, self.ordered(a, b), self.ordered(c, d),
            self.carrier_pair(sets, a, b, ma, mb), self.carrier_pair(sets, c, d, mc, md),
        )

    def seed_pair_operation_relation(self):
        M = self.atom("M")
        carrier = self.carrier(M)
        pairs = self.square(carrier)
        domain = self.square(pairs)
        graph = self.op("GrOp", M)
        variables = ("a", "b", "c", "d")
        terms = tuple(map(self.atom, variables))
        a, b, c, d = terms
        monoid, *members = self.begin_completion("GRd0")
        semigroup = self.algebra(12, monoid, G=M)
        sets = self.algebra(5, semigroup, G=M)
        set_pairs = self.named(9, sets, sets, X=carrier, Y=carrier)
        set_domain = self.named(9, set_pairs, set_pairs, X=pairs, Y=pairs)
        quad_member = self.pair_quad_member(sets, set_pairs, terms, members)
        value_member = self.pair_operation_member(semigroup, sets, terms, members)
        quad = self.ordered(self.ordered(a, b), self.ordered(c, d))
        value = self.pair_operation(a, b, c, d)
        self.pair_in_cartesian((set_domain, set_pairs), domain, pairs,
                               quad, value, quad_member, value_member)
        self.finish_completion("GRd0")

        monoid, = self.begin_completion("GRd")
        semigroup = self.algebra(12, monoid, G=M)
        sets = self.algebra(5, semigroup, G=M)
        set_pairs = self.named(9, sets, sets, X=carrier, Y=carrier)
        set_domain = self.named(9, set_pairs, set_pairs, X=pairs, Y=pairs)
        definition = self.definition("GrOp", M)

        def into_cartesian(exists):
            def bound(witness):
                *members, equal = self.unpack(witness, 4)
                pair_in = self.completion("GRd0", monoid, *members)
                return self.replace(self.sym(equal), pair_in,
                                    lambda term: self.member(term, self.op("×", domain, pairs)))

            return self.witness_many(exists, variables, bound)

        self.graph_relation(graph, self.definition_predicate(definition, "q"),
                            domain, pairs, (set_domain, set_pairs), into_cartesian, definition=definition)
        self.finish_completion("GRd")

        monoid, *premises = self.begin_completion("GRd′")
        *members, set_y = premises
        y = self.atom("y")
        relation = self.completion("GRd", monoid)
        set_graph = self.left(self.predicate_body(relation))
        quad = self.ordered(self.ordered(a, b), self.ordered(c, d))
        out = self.pair_operation(a, b, c, d)
        pair = self.ordered(quad, y)
        value_eq = self.eq(y, out)
        definition = self.definition("GrOp", M)
        membership = self.defined_membership(definition, "q", pair, set_graph)
        _, condition = self.parts(self.tokens(membership))
        _, witnesses = self.parts(condition)
        other_variables = ("e", "h", "n", "u")
        others = tuple(map(self.atom, other_variables))
        e, h, n, u = others
        other_out = self.pair_operation(*others)
        other_quad = self.ordered(self.ordered(e, h), self.ordered(n, u))

        def forward(fact):
            def extract(witness):
                *other_members, pair_equal = self.unpack(witness, 4)
                equal = self.equal_coordinates(
                    quad, y, other_quad, other_out,
                    (self.set_ordered(*self.parts(quad)), set_y,
                     self.set_ordered(*self.parts(other_quad)), self.set_ordered(*self.parts(other_out))),
                    pair_equal,
                )
                components = self.completion("GRc", *other_members, *members, self.sym(self.left(equal)),
                                             a=e, b=h, c=n, d=u, e=a, h=b, n=c, u=d)
                equality = self.right(equal)
                for component, variable in zip(self.unpack(components, 3), other_variables, strict=True):
                    tokens = self.tokens(equality)
                    equality = self.replace(component, equality, lambda term: self.ps.compute_substituted_tokens(
                        self.fid(tokens), self.sigma(terms={variable: term})))
                return equality

            return self.witness_many(self.right(self.iff_out(membership, fact)), other_variables, extract)

        def backward(equal):
            pair_equal = self.congruence(equal, lambda value: self.ordered(quad, value))
            combined = self.conjoin(*members, pair_equal)
            exists = self.nested_witness(witnesses, tuple(zip(other_variables, terms, strict=True)), combined)
            return self.iff_out(membership, self.pair(self.pair_element(quad, y), exists), True)

        self.iff_in(self.by_assumption(self.member(pair, graph), forward), self.by_assumption(value_eq, backward))
        self.finish_completion("GRd′")

    def seed_pair_operation(self):
        M, x, y, z = map(self.atom, ("M", "x", "y", "z"))
        carrier = self.carrier(M)
        pairs = self.square(carrier)
        domain = self.square(pairs)
        graph = self.op("GrOp", M)
        monoid, = self.begin_completion("GR3")
        semigroup = self.algebra(12, monoid, G=M)
        sets = self.algebra(5, semigroup, G=M)
        set_pairs = self.named(9, sets, sets, X=carrier, Y=carrier)
        relation = self.completion("GRd", monoid)
        set_domain = self.named(9, set_pairs, set_pairs, X=pairs, Y=pairs)
        mx = self.assume(self.member(x, domain))
        domain_components = self.iff_out(self.ui(self.named(10, set_pairs, set_pairs, X=pairs, Y=pairs), x), mx)

        def unique_value(quad, terms, members):
            output = self.pair_operation(*terms)
            output_in = self.pair_operation_member(semigroup, sets, terms, members)

            def graph_char(value, belongs):
                return self.completion("GRd′", monoid, *members, self.set_member(belongs),
                                       **dict(zip(("a", "b", "c", "d"), terms, strict=True)), y=value)

            pair_hits = self.iff_out(graph_char(output, output_in), self.refl(output), True)
            value_fact = self.pair(output_in, pair_hits)
            condition = self.conj(self.member(y, pairs), self.member(self.ordered(quad, y), graph))
            unique = self.close_all(
                (guard := self.assume(condition),),
                self.iff_out(graph_char(y, self.left(guard)), self.right(guard)), ("y",),
            )
            correct = self.cite("一意存在:導入", props={"φ¹": (condition, ("y",))}, terms={"t": output},
                                args=(value_fact, unique))
            return correct

        def decompose(outer_witness):
            m_g, m_h, equal = self.unpack(outer_witness, 2)

            def from_pairs(left, right):
                ab, pair_ab, ma, mb, eq_ab = left
                cd, pair_cd, mc, md, eq_cd = right
                quad = self.ordered(pair_ab, pair_cd)
                calculation = unique_value(quad, (*ab, *cd), (ma, mb, mc, md))
                insides = self.chain(equal,
                                     self.congruence(eq_ab, lambda item: self.ordered(item, self.atom("g"))),
                                     self.congruence(eq_cd, lambda item: self.ordered(pair_ab, item)))
                return self.replace(self.sym(insides), calculation, lambda arg: self.quant(
                    "∃!", "y", self.conj(self.member(y, pairs), self.member(self.ordered(arg, y), graph)),
                ))

            return self.components(sets, m_g, ("a", "b"), lambda *left:
                self.components(sets, m_h, ("c", "d"), lambda *right: from_pairs(left, right)))

        # Abstract the argument of the unique-value predicate before transporting it along the decomposition.
        complete = self.witness_many(domain_components, ("h", "g"), decompose)
        total = self.close_all((mx,), complete, ("x",))
        self.iff_out(self.definition("IsMap", graph, domain, pairs), self.pair(relation, total), True)
        self.finish_completion("GR3")

        monoid, *members = self.begin_completion("GR4")
        a, b, c, d = terms = tuple(map(self.atom, ("a", "b", "c", "d")))
        semigroup = self.algebra(12, monoid, G=M)
        sets = self.algebra(5, semigroup, G=M)
        set_pairs = self.named(9, sets, sets, X=carrier, Y=carrier)
        set_domain = self.named(9, set_pairs, set_pairs, X=pairs, Y=pairs)
        map_ = self.completion("GR3", monoid)
        quad = self.ordered(self.ordered(a, b), self.ordered(c, d))
        output = self.pair_operation(*terms)
        quad_in = self.pair_quad_member(sets, set_pairs, terms, members)
        output_in = self.pair_operation_member(semigroup, sets, terms, members)
        criterion = self.completion("GRd′", monoid, *members, self.set_member(output_in), y=output)
        pair_hits = self.iff_out(criterion, self.refl(output), True)
        graph_value = self.named(35, set_domain, set_pairs, map_, quad_in, f=graph, X=domain, Y=pairs, x=quad, y=output)
        self.iff_out(graph_value, self.pair(output_in, pair_hits))
        self.finish_completion("GR4")

    def seed_pair_compatibility(self):
        M, a, b, c, d, e, h, n, u, k, l = map(self.atom, ("M", "a", "b", "c", "d", "e", "h", "n", "u", "k", "l"))
        relation, graph = self.op("GrRel", M), self.op("GrOp", M)

        def related(x, y):
            return self.member(self.ordered(x, y), relation)

        given, *rest = self.begin_completion("GRe")
        *members, related_ab_cd, related_eh_nu = rest
        ma, mb, mc, md, me, mh, mn, mu = members
        monoid = self.algebra("CM1", given, G=M)
        semigroup = self.algebra(12, monoid, G=M)
        sets = self.algebra(5, semigroup, G=M)
        first = self.iff_out(self.relation_criterion(sets, (a, b, c, d), (ma, mb, mc, md)), related_ab_cd)
        second = self.iff_out(self.relation_criterion(sets, (e, h, n, u), (me, mh, mn, mu)), related_eh_nu)
        pair_a, pair_b, pair_c, pair_d = (self.ordered(*coords) for coords in ((a, b), (c, d), (e, h), (n, u)))
        input_left, input_right = self.ordered(pair_a, pair_c), self.ordered(pair_b, pair_d)
        value_left, value_right = self.pair_operation(a, b, e, h), self.pair_operation(c, d, n, u)
        v_a, v_b = self.parts(value_left)
        v_c, v_d = self.parts(value_right)

        def op(x, y):
            return self.multiply(M, x, y)

        def closed(x, y, first, second):
            return self.algebra(7, semigroup, first, second, G=M, x=x, y=y)

        def cross(coords, members):
            return self.algebra("CM4", given, *members, G=M, **dict(zip(("x", "y", "z", "w"), coords, strict=True)))

        def build(first, second):
            mk, same_k = self.left(first), self.right(first)
            ml, same_l = self.left(second), self.right(second)
            witness = op(k, l)
            witness_in = closed(k, l, mk, ml)

            def regroup(coords, members):
                x, y, z, w = coords
                mx, my, mz, mw = members
                xz, yw = op(x, z), op(y, w)
                inner = self.congruence(cross(coords, members), lambda t: op(t, witness))
                return self.trans(inner, cross((xz, yw, k, l),
                                               (closed(x, z, mx, mz), closed(y, w, my, mw), mk, ml)))

            dxz, dyw = op(c, b), op(e, u)
            lhs = regroup((a, e, d, u), (ma, me, md, mu))
            rhs = regroup((c, n, b, h), (mc, mn, mb, mh))
            comparison = self.chain(
                lhs,
                self.congruence(same_k, lambda t: op(t, op(dyw, l))),
                self.congruence(same_l, lambda t: op(op(dxz, k), t)),
                self.sym(rhs),
            )
            hit = self.relation_criterion(
                sets, (v_a, v_b, v_c, v_d),
                (closed(a, e, ma, me), closed(b, h, mb, mh), closed(c, n, mc, mn), closed(d, u, md, mu)),
            )
            return self.relation_from_witness(hit, witness, witness_in, comparison)

        related_values = self.using_witness(first, "k", lambda fact:
            self.using_witness(second, "l", lambda other: build(fact, other)))
        eval_left = self.completion("GR4", monoid, ma, mb, me, mh, c=e, d=h)
        eval_right = self.completion("GR4", monoid, mc, md, mn, mu, a=c, b=d, c=n, d=u)
        left = self.replace(self.sym(eval_left), related_values, lambda t: related(t, value_right))
        self.replace(self.sym(eval_right), left, lambda t: related(self.ev(graph, input_left), t))
        self.finish_completion("GRe")

    def seed_congruence(self):
        M, x, y, z, w = map(self.atom, ("M", "x", "y", "z", "w"))
        carrier = self.carrier(M)
        pairs = self.square(carrier)
        relation = self.op("GrRel", M)
        graph = self.op("GrOp", M)

        def related(a, b):
            return self.member(self.ordered(a, b), relation)

        def value(a, b):
            return self.ev(graph, self.ordered(a, b))

        given, = self.begin_completion("GR5")
        monoid = self.algebra("CM1", given, G=M)
        semigroup = self.algebra(12, monoid, G=M)
        sets = self.algebra(5, semigroup, G=M)
        equiv = self.completion("GR2", given)
        pair_map = self.completion("GR3", monoid)
        guards = tuple(self.assume(self.member(t, pairs)) for t in (x, y, z, w))
        xy = self.assume(related(x, y))
        zw = self.assume(related(z, w))

        def calculation(left, middle, right, last):
            _, pair_a, ma, mb, eq_a = left
            _, pair_b, mc, md, eq_b = middle
            _, pair_c, me, mh, eq_c = right
            _, pair_d, mn, mu, eq_d = last
            same_l = self.replace(eq_a, xy, lambda t: related(t, y))
            same_l = self.replace(eq_b, same_l, lambda t: related(pair_a, t))
            same_r = self.replace(eq_c, zw, lambda t: related(t, w))
            same_r = self.replace(eq_d, same_r, lambda t: related(pair_c, t))
            image = self.completion("GRe", given, ma, mb, mc, md, me, mh, mn, mu, same_l, same_r)
            for equality, predicate in (
                (eq_a, lambda t: related(value(t, pair_c), value(pair_b, pair_d))),
                (eq_b, lambda t: related(value(x, pair_c), value(t, pair_d))),
                (eq_c, lambda t: related(value(x, t), value(y, pair_d))),
                (eq_d, lambda t: related(value(x, z), value(y, t))),
            ):
                image = self.replace(self.sym(equality), image, predicate)
            return image

        def components_at(position, previous):
            if position == len(guards):
                return calculation(*previous)
            variables = (("a", "b"), ("c", "d"), ("e", "h"), ("n", "u"))
            return self.components(sets, guards[position], variables[position], lambda *value:
                components_at(position + 1, (*previous, value)))

        compatible = self.close_all((*guards, xy, zw), components_at(0, ()), ("x", "y", "z", "w"))
        self.quote("CG4", equiv, pair_map, compatible, R=relation, f=graph, X=pairs)
        self.finish_completion("GR5")

    def pair_space(self):
        M = self.atom("M")
        carrier = self.carrier(M)
        pairs = self.square(carrier)
        relation, operation = self.op("GrRel", M), self.op("GrOp", M)
        quotient = self.op("Quot", pairs, relation)
        quotient_operation = self.op("QuotOp", operation, pairs, relation)
        return carrier, pairs, relation, operation, quotient, quotient_operation

    def completion_class(self, a, b):
        return self.op("EqClass", self.op("GrRel", self.atom("M")), self.ordered(a, b))

    def completion_projections(self, key, given):
        M = self.atom("M")
        _, pairs, relation, operation, quotient, quotient_operation = self.pair_space()
        congruence = self.completion("GR5", given)
        equivalence = self.completion("GR2", given)
        set_quotient = self.quote("QT1", equivalence, X=pairs, R=relation)
        quotient_map = self.quote("QO1", congruence, X=pairs, R=relation, f=operation)
        graph_relation = self.named(16, quotient_map, X=self.square(quotient), Y=quotient, f=quotient_operation)
        set_operation = self.left(self.predicate_body(graph_relation))
        name, value = ("Car", quotient) if key == 1 else ("Opr", quotient_operation)
        projection = self.algebra(key, set_quotient, set_operation, X=quotient, m=quotient_operation)
        return self.replace(self.sym(self.definition("Groth", M)), projection,
                            lambda t: self.eq(self.op(name, t), value))

    def seed_quotient_values(self):
        M, a, b, c, d, z, q = map(self.atom, ("M", "a", "b", "c", "d", "z", "q"))
        carrier, pairs, relation, operation, quotient, quotient_operation = self.pair_space()
        group = self.op("Groth", M)
        group_carrier = self.carrier(group)
        given, = self.begin_completion("GR6")
        self.completion_projections(1, given)
        self.finish_completion("GR6")

        given, = self.begin_completion("GR7")
        equivalence = self.completion("GR2", given)
        monoid = self.algebra("CM1", given, G=M)
        sets = self.algebra(5, self.algebra(12, monoid, G=M), G=M)
        in_quotient = self.quote("QT2", equivalence, X=pairs, R=relation, c=z)
        same_carrier = self.completion("GR6", given)
        in_carrier, desired = self.parts(self.parse(GROUPS_STATEMENTS["GR7"][2]))
        _, witnessed = self.parts(self.tokens(in_quotient))

        def forward(member):
            in_pairs = self.replace(same_carrier, member, lambda t: self.member(z, t))
            exists = self.iff_out(in_quotient, in_pairs)

            def expand(witness):
                guard, equal = self.left(witness), self.right(witness)

                def package(coords, pair, ma, mb, pair_eq):
                    same = self.congruence(pair_eq, lambda term: self.op("EqClass", relation, term))
                    explicit = self.trans(equal, same)
                    return self.nested_witness(desired, (("e", coords[0]), ("h", coords[1])),
                                               self.conjoin(ma, mb, explicit))

                return self.components(sets, guard, ("a", "b"), package)

            return self.using_witness(exists, "q", expand)

        def backward(exists):
            def from_pair(witness):
                ma, mb, equal = self.unpack(witness, 2)
                belongs = self.carrier_pair(sets, a, b, ma, mb)
                result = self.ei(self.pair(belongs, equal), "q", self.opened(witnessed, "q"), self.ordered(a, b))
                member = self.iff_out(in_quotient, result, True)
                return self.replace(self.sym(same_carrier), member, lambda t: self.member(z, t))

            return self.witness_many(exists, ("a", "b"), from_pair)

        self.iff_in(self.by_assumption(in_carrier, forward), self.by_assumption(desired, backward))
        self.finish_completion("GR7")

        given, ma, mb, mc, md = self.begin_completion("GR8")
        equivalence = self.completion("GR2", given)
        monoid = self.algebra("CM1", given, G=M)
        sets = self.algebra(5, self.algebra(12, monoid, G=M), G=M)
        first = self.carrier_pair(sets, a, b, ma, mb)
        second = self.carrier_pair(sets, c, d, mc, md)
        same = self.quote("EC5", equivalence, first, second, X=pairs, R=relation,
                          x=self.ordered(a, b), y=self.ordered(c, d))
        witness = self.completion("GR1", sets, ma, mb, mc, md)
        equal, desired = self.parts(self.parse(GROUPS_STATEMENTS["GR8"][2]))
        self.iff_in(
            self.by_assumption(equal, lambda fact: self.iff_out(witness, self.iff_out(same, fact))),
            self.by_assumption(desired, lambda fact: self.iff_out(same, self.iff_out(witness, fact, True), True)),
        )
        self.finish_completion("GR8")

        given, ma, mb, mc, md = self.begin_completion("GR9")
        monoid = self.algebra("CM1", given, G=M)
        sets = self.algebra(5, self.algebra(12, monoid, G=M), G=M)
        first = self.carrier_pair(sets, a, b, ma, mb)
        second = self.carrier_pair(sets, c, d, mc, md)
        congruent = self.completion("GR5", given)
        left, right = self.completion_class(a, b), self.completion_class(c, d)
        quotient_eq = self.completion_projections(2, given)
        self.chain(
            self.definition("op", group, left, right),
            self.congruence(quotient_eq, lambda term: self.ev(term, self.ordered(left, right))),
            self.quote("QO2", congruent, first, second, X=pairs, R=relation, f=operation,
                       x=self.ordered(a, b), y=self.ordered(c, d)),
            self.congruence(self.completion("GR4", monoid, ma, mb, mc, md),
                            lambda term: self.op("EqClass", relation, term)),
        )
        self.finish_completion("GR9")

    def with_class(self, given, membership, variables, derive):
        element, _ = self.parts(self.tokens(membership))
        exists = self.iff_out(self.completion("GR7", given, z=element), membership)
        coords = tuple(map(self.atom, variables))
        return self.witness_many(exists, variables, lambda witness: derive(
            coords, self.completion_class(*coords), *self.unpack(witness, 2),
        ))

    def class_membership(self, given, semigroup, terms, members):
        M = self.atom("M")
        carrier, pairs, relation, _, quotient, _ = self.pair_space()
        sets = self.algebra(5, semigroup, G=M)
        equivalence = self.completion("GR2", given)
        a, b = terms
        representative = self.ordered(a, b)
        pair_in = self.carrier_pair(sets, a, b, *members)
        hit = self.quote("QT3", equivalence, pair_in, R=relation, X=pairs, x=representative)
        return self.replace(self.sym(self.completion("GR6", given)), hit,
                            lambda term: self.member(self.completion_class(a, b), term))

    def seed_completion_semigroup(self):
        M, x, y, z = map(self.atom, ("M", "x", "y", "z"))
        group = self.op("Groth", M)
        carrier = self.carrier(group)
        _, pairs, relation, operation, quotient, quotient_operation = self.pair_space()
        given, = self.begin_completion("GRf")
        semigroup = self.algebra(12, self.algebra("CM1", given, G=M), G=M)
        equiv = self.completion("GR2", given)
        same = self.sym(self.completion("GR6", given))
        set_quotient = self.quote("QT1", equiv, X=pairs, R=relation)
        set_carrier = self.replace(same, set_quotient, self.isset)
        congruent = self.completion("GR5", given)
        map_ = self.quote("QO1", congruent, X=pairs, R=relation, f=operation)
        graph_relation = self.named(16, map_, X=self.square(quotient), Y=quotient, f=quotient_operation)
        set_operation = self.left(self.predicate_body(graph_relation))
        projection = self.algebra(2, set_quotient, set_operation, X=quotient, m=quotient_operation)
        projection = self.replace(self.sym(self.definition("Groth", M)), projection,
                                  lambda t: self.eq(self.op("Opr", t), quotient_operation))
        map_ = self.replace(self.sym(projection), map_, lambda t: self.op("IsMap", t, self.square(quotient), quotient))
        map_ = self.replace(same, map_, lambda t: self.op("IsMap", self.op("Opr", group), self.square(t), t))
        guards = tuple(self.assume(self.member(t, carrier)) for t in (x, y, z))

        def mul(first, second):
            return self.multiply(group, first, second)

        def op(first, second):
            return self.multiply(M, first, second)

        def coords_belong(terms, members, other, other_members):
            return tuple(self.algebra(7, semigroup, first, second, G=M, x=a, y=b)
                         for a, b, first, second in zip(terms, other, members, other_members, strict=True))

        def op_class(terms, members, other, other_members):
            return self.completion("GR9", given, *members, *other_members, a=terms[0], b=terms[1],
                                   c=other[0], d=other[1])

        def law_at(first, second, third):
            ab, class_ab, ma, mb, ex = first
            cd, class_cd, mc, md, ey = second
            eh, class_eh, me, mh, ez = third
            members_ab, members_cd, members_eh = (ma, mb), (mc, md), (me, mh)
            first_value = tuple(map(op, ab, cd))
            second_value = tuple(map(op, cd, eh))
            left = self.chain(
                self.congruence(op_class(ab, members_ab, cd, members_cd), lambda v: mul(v, class_eh)),
                op_class(first_value, coords_belong(ab, members_ab, cd, members_cd), eh, members_eh),
            )
            right = self.chain(
                self.congruence(op_class(cd, members_cd, eh, members_eh), lambda v: mul(class_ab, v)),
                op_class(ab, members_ab, second_value, coords_belong(cd, members_cd, eh, members_eh)),
            )
            coord_eq = tuple(self.algebra(8, semigroup, m1, m2, m3, G=M, x=a, y=c, z=e)
                             for a, c, e, m1, m2, m3 in zip(ab, cd, eh, members_ab, members_cd, members_eh, strict=True))
            equal = self.chain(
                left,
                self.congruence(coord_eq[0], lambda t: self.completion_class(t, op(first_value[1], eh[1]))),
                self.congruence(coord_eq[1], lambda t: self.completion_class(op(ab[0], second_value[0]), t)),
                self.sym(right),
            )
            for equality, law in (
                (ex, lambda t: self.eq(mul(mul(t, class_cd), class_eh), mul(t, mul(class_cd, class_eh)))),
                (ey, lambda t: self.eq(mul(mul(x, t), class_eh), mul(x, mul(t, class_eh)))),
                (ez, lambda t: self.eq(mul(mul(x, y), t), mul(x, mul(y, t)))),
            ):
                equal = self.replace(self.sym(equality), equal, law)
            return equal

        assoc = self.with_class(given, guards[0], ("a", "b"), lambda *left:
            self.with_class(given, guards[1], ("c", "d"), lambda *middle:
                self.with_class(given, guards[2], ("e", "h"), lambda *right: law_at(left, middle, right))))
        law = self.close_all(guards, assoc, ("x", "y", "z"))
        self.algebra(9, set_carrier, map_, law, G=group)
        self.finish_completion("GRf")

    def seed_completion_identities(self):
        M, x, a, b, k = map(self.atom, ("M", "x", "a", "b", "k"))
        group = self.op("Groth", M)
        carrier = self.carrier(group)
        unit = self.op("unit", M)
        unit_class = self.completion_class(unit, unit)

        def mul(left, right):
            return self.multiply(group, left, right)

        given, = self.begin_completion("GRg")
        monoid = self.algebra("CM1", given, G=M)
        semigroup = self.algebra(12, monoid, G=M)
        quotient_semigroup = self.completion("GRf", given)
        member_e = self.algebra(13, monoid, G=M)
        member_class = self.class_membership(given, semigroup, (unit, unit), (member_e, member_e))
        member_x = self.assume(self.member(x, carrier))

        def at_class(coords, cls, ma, mb, equivalent):
            a, b = coords
            left = self.chain(
                self.completion("GR9", given, member_e, member_e, ma, mb, a=unit, b=unit, c=a, d=b),
                self.congruence(self.algebra(14, monoid, ma, G=M, x=a),
                                lambda t: self.completion_class(t, self.multiply(M, unit, b))),
                self.congruence(self.algebra(14, monoid, mb, G=M, x=b), lambda t: self.completion_class(a, t)),
            )
            right = self.chain(
                self.completion("GR9", given, ma, mb, member_e, member_e, a=a, b=b, c=unit, d=unit),
                self.congruence(self.algebra(15, monoid, ma, G=M, x=a),
                                lambda t: self.completion_class(t, self.multiply(M, b, unit))),
                self.congruence(self.algebra(15, monoid, mb, G=M, x=b), lambda t: self.completion_class(a, t)),
            )
            return self.replace(self.sym(equivalent), self.pair(left, right), lambda t: self.conj(
                self.eq(mul(unit_class, t), t), self.eq(mul(t, unit_class), t)))

        identity_law = self.close_all((member_x,),
            self.with_class(given, member_x, ("a", "b"), at_class), ("x",))
        monoid_of_group = self.algebra(17, quotient_semigroup, member_class, identity_law, G=group, u=unit_class)
        identity = self.algebra(16, quotient_semigroup, member_class, identity_law, G=group, u=unit_class)
        self.pair(monoid_of_group, identity)
        self.finish_completion("GRg")

        given, = self.begin_completion("GR11")
        self.right(self.completion("GRg", given))
        self.finish_completion("GR11")

        given, ma, mb = self.begin_completion("GRh")
        monoid = self.algebra("CM1", given, G=M)
        semigroup = self.algebra(12, monoid, G=M)
        member_e = self.algebra(13, monoid, G=M)
        member_inverse = self.class_membership(given, semigroup, (b, a), (mb, ma))
        unit_eq = self.sym(self.completion("GR11", given))

        def unit_product(b1, b2, m1, m2):
            ab, ba = self.multiply(M, b1, b2), self.multiply(M, b2, b1)
            mab = self.algebra(7, semigroup, m1, m2, G=M, x=b1, y=b2)
            mba = self.algebra(7, semigroup, m2, m1, G=M, x=b2, y=b1)
            equal = self.chain(
                self.algebra(15, monoid, mab, G=M, x=ab),
                self.algebra("CM2", given, m1, m2, G=M, x=b1, y=b2),
                self.sym(self.algebra(14, monoid, mba, G=M, x=ba)),
            )
            law = self.completion("GR8", given, mab, mba, member_e, member_e, a=ab, b=ba, c=unit, d=unit)
            _, exists = self.parts(self.tokens(law))
            witness = self.ei(self.pair(member_e, self.congruence(equal, lambda t: self.multiply(M, t, unit))),
                              "k", self.opened(exists, "k"), unit)
            return self.chain(self.completion("GR9", given, m1, m2, m2, m1, a=b1, b=b2, c=b2, d=b1),
                              self.iff_out(law, witness, True), unit_eq)

        self.conjoin(member_inverse, unit_product(a, b, ma, mb), unit_product(b, a, mb, ma))
        self.finish_completion("GRh")

        given, ma, mb = self.begin_completion("GR12")
        semigroup = self.algebra(12, self.algebra("CM1", given, G=M), G=M)
        source = self.class_membership(given, semigroup, (a, b), (ma, mb))
        inverse, left, right = self.unpack(self.completion("GRh", given, ma, mb), 2)
        self.group(5, self.left(self.completion("GRg", given)), source, inverse, left, right,
                   S=group, g=self.completion_class(a, b), h=self.completion_class(b, a))
        self.finish_completion("GR12")

    def seed_abelian_completion(self):
        M, x, y, g = map(self.atom, ("M", "x", "y", "g"))
        group = self.op("Groth", M)
        carrier = self.carrier(group)

        def commutes(first, second):
            return self.eq(self.multiply(group, first, second), self.multiply(group, second, first))

        given, = self.begin_completion("GRi")
        mx = self.assume(self.member(x, carrier))
        my = self.assume(self.member(y, carrier))

        def commute(left, right):
            terms_ab, cls_ab, ma, mb, ex = left
            terms_cd, cls_cd, mc, md, ey = right
            a, b = terms_ab
            c, d = terms_cd
            equal = self.chain(
                self.completion("GR9", given, ma, mb, mc, md),
                self.congruence(self.algebra("CM2", given, ma, mc, G=M, x=a, y=c),
                                lambda t: self.completion_class(t, self.multiply(M, b, d))),
                self.congruence(self.algebra("CM2", given, mb, md, G=M, x=b, y=d),
                                lambda t: self.completion_class(self.multiply(M, c, a), t)),
                self.sym(self.completion("GR9", given, mc, md, ma, mb, a=c, b=d, c=a, d=b)),
            )
            equal = self.replace(self.sym(ex), equal, lambda t: commutes(t, cls_cd))
            return self.replace(self.sym(ey), equal, lambda t: commutes(x, t))

        law = self.with_class(given, mx, ("a", "b"), lambda *left:
            self.with_class(given, my, ("c", "d"), lambda *right: commute(left, right)))
        self.close_all((mx, my), law, ("x", "y"))
        self.finish_completion("GRi")

        given, = self.begin_completion("GR10")
        monoid = self.left(self.completion("GRg", given))
        guard = self.assume(self.member(g, carrier))

        def invertible(coords, cls, ma, mb, equal):
            a, b = coords
            at_class = self.replace(equal, guard, lambda t: self.member(t, carrier))
            inverse, left, right = self.unpack(self.completion("GRh", given, ma, mb), 2)
            inverted = self.group(3, at_class, inverse, left, right, S=group, g=cls, h=self.completion_class(b, a))
            return self.replace(self.sym(equal), inverted, lambda t: self.op("IsInvertible", group, t))

        all_invertible = self.close_all((guard,), self.with_class(given, guard, ("a", "b"), invertible), ("g",))
        is_group = self.group("invertible_intro", monoid, all_invertible, G=group)
        self.abelian("AG3", is_group, self.completion("GRi", given), G=group)
        self.finish_completion("GR10")

    def unique_graph_value(self, domain, codomain, value, member_of_value):
        x, y = map(self.atom, ("x", "y"))
        guard = self.assume(self.member(x, domain))
        output = value(x)
        known = member_of_value(guard)
        condition = self.conj(self.member(y, codomain), self.eq(y, output))
        unique = self.close_all((candidate := self.assume(condition),), self.right(candidate), ("y",))
        instance = self.pair(known, self.refl(output))
        exists = self.cite("一意存在:導入", props={"φ¹": (condition, ("y",))}, terms={"t": output},
                           args=(instance, unique))
        return self.close_all((guard,), exists, ("x",))

    def seed_embedding_graph(self):
        M, x, y, q, c = map(self.atom, ("M", "x", "y", "q", "c"))
        carrier = self.carrier(M)
        group = self.op("Groth", M)
        target = self.carrier(group)
        unit = self.op("unit", M)
        graph = self.op("GrMap", M)

        def at(term):
            return self.completion_class(term, unit)

        given, = self.begin_completion("GRj0")
        monoid = self.algebra("CM1", given, G=M)
        semigroup = self.algebra(12, monoid, G=M)
        e_in = self.algebra(13, monoid, G=M)
        defn = self.definition("GrMap", M)
        direct = self.definition_predicate(defn, "q")
        _, graph_body = self.parts(self.parse(GROUPS_STATEMENTS["GRj0"][2]))
        bound = self.opened(graph_body, "q")

        def forward(fact):
            def insert(witness):
                member, pair_eq = self.left(witness), self.right(witness)
                at_x = at(x)
                member_target = self.class_membership(given, semigroup, (x, unit), (member, e_in))
                value = self.conjoin(member, member_target, self.refl(at_x), pair_eq)
                return self.nested_witness(bound, (("a", x), ("b", at_x)), value)

            return self.using_witness(fact, "x", insert)

        def backward(fact):
            def extract(witness):
                member, _, equals, pair_eq = self.unpack(witness, 3)
                direct_pair = self.replace(equals, pair_eq, lambda term: self.eq(q, self.ordered(x, term)))
                return self.ei(self.pair(member, direct_pair), "x", self.opened(direct, "x"), x)

            return self.witness_many(fact, ("x", "y"), extract)

        both = self.iff_in(self.by_assumption(direct, forward), self.by_assumption(bound, backward))
        equal = self.mp(self.ax("ZF内包項外延性公理図式",
                                {"φ¹": (direct, ("q",)), "ψ¹": (bound, ("q",))}), self.gen(both, "q"))
        self.trans(defn, equal)
        self.finish_completion("GRj0")

        for key in ("GRj", "GR14"):
            given, *members = self.begin_completion(key)
            monoid = self.algebra("CM1", given, G=M)
            semigroup = self.algebra(12, monoid, G=M)
            set_carrier = self.algebra(5, semigroup, G=M)
            set_target = self.algebra(5, self.completion("GRf", given), G=group)
            e_in = self.algebra(13, monoid, G=M)

            def belongs(fact):
                return self.class_membership(given, semigroup, (x, unit), (fact, e_in))

            total = self.unique_graph_value(carrier, target, at, belongs)
            condition = self.eq(y, at(c))
            graph_eq = self.completion("GRj0", given)
            if key == "GRj":
                new_map = self.condition_map("MP1", condition, carrier, target, set_carrier, set_target, total)
                self.replace(self.sym(graph_eq), new_map, lambda t: self.op("IsMap", t, carrier, target))
            else:
                member, = members
                new_value = self.condition_map("MP2", condition, carrier, target,
                                               set_carrier, set_target, total, member, belongs(member), self.refl(at(x)),
                                               x=x, y=at(x))
                self.replace(self.sym(graph_eq), new_value, lambda t: self.eq(self.ev(t, x), at(x)))
            self.finish_completion(key)

    def seed_embedding_properties(self):
        M, x, y, a, b = map(self.atom, ("M", "x", "y", "a", "b"))
        carrier = self.carrier(M)
        group = self.op("Groth", M)
        target = self.carrier(group)
        unit = self.op("unit", M)
        graph = self.op("GrMap", M)

        def ev(t):
            return self.ev(graph, t)

        def cls(t):
            return self.completion_class(t, unit)

        given, = self.begin_completion("GR15")
        monoid = self.algebra("CM1", given, G=M)
        semigroup = self.algebra(12, monoid, G=M)
        me = self.algebra(13, monoid, G=M)
        map_ = self.completion("GRj", given)
        unit_preserved = self.trans(self.completion("GR14", given, me, x=unit), self.sym(self.completion("GR11", given)))
        mx = self.assume(self.member(x, carrier))
        my = self.assume(self.member(y, carrier))
        xy = self.multiply(M, x, y)
        mxy = self.algebra(7, semigroup, mx, my, G=M)
        mult = self.chain(
            self.completion("GR14", given, mxy, x=xy),
            self.congruence(self.sym(self.algebra(15, monoid, me, G=M, x=unit)),
                            lambda t: self.completion_class(xy, t)),
            self.sym(self.completion("GR9", given, mx, me, my, me, a=x, b=unit, c=y, d=unit)),
            self.congruence(self.sym(self.completion("GR14", given, mx)),
                            lambda t: self.multiply(group, t, cls(y))),
            self.congruence(self.sym(self.completion("GR14", given, my, x=y)),
                            lambda t: self.multiply(group, ev(x), t)),
        )
        law = self.close_all((mx, my), mult, ("x", "y"))
        self.algebra("MH4", map_, unit_preserved, law, f=graph, G=M, H=group)
        self.finish_completion("GR15")

        given, cancel = self.begin_completion("GR16")
        monoid = self.algebra("CM1", given, G=M)
        sets = self.algebra(5, self.algebra(12, monoid, G=M), G=M)
        me = self.algebra(13, monoid, G=M)
        map_ = self.completion("GRj", given)
        mx = self.assume(self.member(x, carrier))
        my = self.assume(self.member(y, carrier))
        equal = self.assume(self.eq(ev(x), ev(y)))
        representations = self.chain(self.sym(self.completion("GR14", given, mx)), equal,
                                     self.completion("GR14", given, my, x=y))
        witnessed = self.iff_out(self.completion("GR8", given, mx, me, my, me, a=x, b=unit, c=y, d=unit),
                                 representations)
        relation = self.iff_out(self.completion("GR1", sets, mx, me, my, me, a=x, b=unit, c=y, d=unit),
                                witnessed, True)
        cross = self.iff_out(self.completion("GR13", given, cancel, mx, me, my, me, a=x, b=unit, c=y, d=unit),
                             relation)
        directly = self.chain(self.sym(self.algebra(15, monoid, mx, G=M)),
                              cross, self.algebra(15, monoid, my, G=M, x=y))
        injective = self.close_all((mx, my, equal), directly, ("x", "y"))
        self.quote("IJ3", map_, injective, f=graph, X=carrier, Y=target)
        self.finish_completion("GR16")

        given, ma, mb = self.begin_completion("GR17")
        monoid = self.algebra("CM1", given, G=M)
        me = self.algebra(13, monoid, G=M)
        inverse_b = self.chain(
            self.congruence(self.completion("GR14", given, mb, x=b), lambda t: self.inverse(group, t)),
            self.completion("GR12", given, mb, me, a=b, b=unit),
        )
        self.sym(self.chain(
            self.congruence(self.completion("GR14", given, ma, x=a),
                            lambda t: self.multiply(group, t, self.inverse(group, ev(b)))),
            self.congruence(inverse_b, lambda t: self.multiply(group, cls(a), t)),
            self.completion("GR9", given, ma, me, me, mb, a=a, b=unit, c=unit, d=b),
            self.congruence(self.algebra(15, monoid, ma, G=M, x=a), lambda t:
                            self.completion_class(t, self.multiply(M, unit, b))),
            self.congruence(self.algebra(14, monoid, mb, G=M, x=b), lambda t: self.completion_class(a, t)),
        ))
        self.finish_completion("GR17")

    def group_difference(self, target, graph, a, b):
        return self.multiply(target, self.ev(graph, a), self.inverse(target, self.ev(graph, b)))

    def seed_extension_uniqueness(self):
        M, H, f, g, h, x = map(self.atom, ("M", "H", "f", "g", "h", "x"))
        completion = self.op("Groth", M)
        domain, codomain = self.carrier(completion), self.carrier(H)
        iota = self.op("GrMap", M)
        given, group_H, first, ext_first, second, ext_second = self.begin_completion("GRn")
        group_completion = self.abelian("AG1", self.completion("GR10", given), G=completion)
        embedding = self.completion("GR15", given)
        set_domain = self.algebra(5, self.completion("GRf", given), G=completion)
        set_codomain = self.algebra(5, self.algebra(12, self.group(16, group_H, G=H), G=H), G=H)
        map_g = self.group("H1", first, G=completion, f=g)
        map_h = self.group("H1", second, G=completion, f=h)
        guard = self.assume(self.member(x, domain))

        def on_classes(coords, cls, ma, mb, equal):
            a, b = coords
            ia, ib = self.ev(iota, a), self.ev(iota, b)
            inverse = self.inverse(completion, ib)
            mia = self.algebra("MH5", embedding, ma, f=iota, G=M, H=completion, x=a)
            mib = self.algebra("MH5", embedding, mb, f=iota, G=M, H=completion, x=b)
            mi = self.group(19, group_completion, mib, g=ib, G=completion)
            split = self.completion("GR17", given, ma, mb)

            def forced(graph, hom, extension):
                a_value = self.mp(self.ui(extension, a), ma)
                b_value = self.mp(self.ui(extension, b), mb)
                return self.chain(
                    self.congruence(split, lambda t: self.ev(graph, t)),
                    self.group("H3", hom, mia, mi, f=graph, G=completion, x=ia, y=inverse),
                    self.congruence(self.group("H7", group_completion, group_H, hom, mib, f=graph, G=completion, g=ib),
                                    lambda t: self.multiply(H, self.ev(graph, ia), t)),
                    self.congruence(a_value, lambda t: self.multiply(H, t, self.inverse(H, self.ev(graph, ib)))),
                    self.congruence(b_value, lambda t: self.multiply(H, self.ev(f, a), self.inverse(H, t))),
                )

            at_class = self.trans(forced(g, first, ext_first), self.sym(forced(h, second, ext_second)))
            return self.replace(self.sym(equal), at_class, lambda t: self.eq(self.ev(g, t), self.ev(h, t)))

        pointwise = self.close_all((guard,), self.with_class(given, guard, ("a", "b"), on_classes), ("x",))
        self.quote("MP3", set_domain, set_codomain, map_g, map_h, pointwise, f=g, g=h, X=domain, Y=codomain)
        self.finish_completion("GRn")

    def descent_sets(self, given, group_H):
        M, H = map(self.atom, ("M", "H"))
        source, pairs = self.pair_space()[:2]
        source_monoid = self.algebra("CM1", given, G=M)
        set_source = self.algebra(5, self.algebra(12, source_monoid, G=M), G=M)
        set_pairs = self.named(9, set_source, set_source, X=source, Y=source)
        monoid_H = self.group(16, group_H, G=H)
        semigroup_H = self.algebra(12, monoid_H, G=H)
        set_H = self.algebra(5, semigroup_H, G=H)
        return set_source, set_pairs, semigroup_H, set_H

    def difference_in(self, group_H, semigroup_H, hom, ma, mb, a, b):
        M, H, f = map(self.atom, ("M", "H", "f"))
        fa, fb = self.ev(f, a), self.ev(f, b)
        mfa = self.algebra("MH5", hom, ma, G=M, H=H, x=a)
        mfb = self.algebra("MH5", hom, mb, G=M, H=H, x=b)
        inverse = self.group(19, group_H, mfb, G=H, g=fb)
        return self.algebra(7, semigroup_H, mfa, inverse, G=H, x=fa, y=self.inverse(H, fb))

    def seed_descent_map(self):
        M, H, f, a, b, x, y, c = map(self.atom, ("M", "H", "f", "a", "b", "x", "y", "c"))
        source, pairs = self.pair_space()[:2]
        target = self.carrier(H)
        graph = self.parse(DESCENT_GRAPH_M)
        condition = self.parse(desc_value("c", "y"))
        given, group_H, hom = self.begin_completion("GRk0")
        sets, set_pairs, semigroup_H, set_H = self.descent_sets(given, group_H)
        x_in = self.assume(self.member(x, pairs))

        def from_pair(coords, pair, ma, mb, equal):
            a, b = coords
            output = self.group_difference(H, f, a, b)
            output_in = self.difference_in(group_H, semigroup_H, hom, ma, mb, a, b)

            def property_of(result):
                props = self.parse(desc_value("x", "y"))
                return self.ps.compute_substituted_tokens(self.fid(props), self.sigma(terms={"y": result}))

            holds = self.nested_witness(
                property_of(output), (("s", a), ("t", b)),
                self.conjoin(ma, mb, equal, self.refl(output)),
            )
            condition = self.conj(self.member(y, target), property_of(y))
            guard = self.assume(condition)

            def unique(witness):
                ms, mt, input_equal, value_equal = self.unpack(witness, 3)
                s, t = map(self.atom, ("s", "t"))
                coordinates = self.equal_coordinates(
                    self.atom("s"), self.atom("t"), a, b, tuple(map(self.set_member, (ms, mt, ma, mb))),
                    self.trans(self.sym(input_equal), equal),
                )
                p = self.replace(self.left(coordinates), value_equal, lambda term: self.eq(
                    y, self.group_difference(H, f, term, t)))
                return self.replace(self.right(coordinates), p, lambda term: self.eq(
                    y, self.group_difference(H, f, a, term)))

            equality = self.witness_many(self.right(guard), ("s", "t"), unique)
            law = self.close_all((guard,), equality, ("y",))
            return self.cite("一意存在:導入", props={"φ¹": (condition, ("y",))}, terms={"t": output},
                             args=(self.pair(output_in, holds), law))

        total = self.components(sets, x_in, ("a", "b"), from_pair)
        self.close_all((x_in,), total, ("x",))
        self.finish_completion("GRk0")

        given, group_H, hom = self.begin_completion("GRk")
        sets, set_pairs, semigroup_H, set_H = self.descent_sets(given, group_H)
        total = self.completion("GRk0", given, group_H, hom)
        self.condition_map("MP1", condition, pairs, target, set_pairs, set_H, total)
        self.finish_completion("GRk")

        given, group_H, hom, ma, mb = self.begin_completion("GRk′")
        sets, set_pairs, semigroup_H, set_H = self.descent_sets(given, group_H)
        total = self.completion("GRk0", given, group_H, hom)
        input_pair = self.ordered(a, b)
        input_in = self.carrier_pair(sets, a, b, ma, mb)
        output = self.group_difference(H, f, a, b)
        output_in = self.difference_in(group_H, semigroup_H, hom, ma, mb, a, b)
        tested = self.ps.compute_substituted_tokens(
            self.fid(condition), self.sigma(terms={"c": input_pair, "y": output}),
        )
        witnesses = self.nested_witness(tested, (("s", a), ("t", b)),
                                         self.conjoin(ma, mb, self.refl(input_pair), self.refl(output)))
        self.condition_map("MP2", condition, pairs, target, set_pairs, set_H, total, input_in, output_in,
                           witnesses, x=input_pair, y=output)
        self.finish_completion("GRk′")

    def image_commutes(self, given, hom, ma, mb, a, b):
        M, H, f = map(self.atom, ("M", "H", "f"))
        return self.chain(
            self.sym(self.algebra("MH3", hom, ma, mb, G=M, H=H, x=a, y=b)),
            self.congruence(self.algebra("CM2", given, ma, mb, G=M, x=a, y=b), lambda t: self.ev(f, t)),
            self.algebra("MH3", hom, mb, ma, G=M, H=H, x=b, y=a),
        )

    def seed_descent_compatibility(self):
        M, H, f, a, b, c, d, k, x, y = map(self.atom, ("M", "H", "f", "a", "b", "c", "d", "k", "x", "y"))
        carrier, pairs, relation = self.pair_space()[:3]
        graph = self.parse(DESCENT_GRAPH_M)
        given, group_H, hom, ma, mb, mc, md, related = self.begin_completion("GRl")
        sets, set_pairs, target_semigroup, set_H = self.descent_sets(given, group_H)
        target_monoid = self.group(16, group_H, G=H)
        source_semigroup = self.algebra(12, self.algebra("CM1", given, G=M), G=M)
        law = self.completion("GR1", sets, ma, mb, mc, md)
        witness = self.iff_out(law, related)

        def op(lhs, rhs):
            return self.multiply(H, lhs, rhs)

        def in_image(term, membership):
            return self.algebra("MH5", hom, membership, G=M, H=H, x=term)

        def close(lhs, rhs, member_l, member_r):
            return self.algebra(7, target_semigroup, member_l, member_r, G=H, x=lhs, y=rhs)

        def assoc(a, b, c, ma, mb, mc):
            return self.algebra(8, target_semigroup, ma, mb, mc, G=H, x=a, y=b, z=c)

        fa, fb, fc, fd, fk = (self.ev(f, term) for term in (a, b, c, d, k))
        ia, ib, ic, id_ = (in_image(term, membership) for term, membership in zip((a, b, c, d), (ma, mb, mc, md), strict=True))
        ib_inverse, id_inverse = self.inverse(H, fb), self.inverse(H, fd)
        mi_b = self.group(19, group_H, ib, G=H, g=fb)
        mi_d = self.group(19, group_H, id_, G=H, g=fd)
        lhs, rhs = self.group_difference(H, f, a, b), self.group_difference(H, f, c, d)
        lhs_in, rhs_in = close(fa, ib_inverse, ia, mi_b), close(fc, id_inverse, ic, mi_d)
        ad, cb = self.multiply(M, a, d), self.multiply(M, c, b)
        m_ad = self.algebra(7, source_semigroup, ma, md, G=M, x=a, y=d)
        m_cb = self.algebra(7, source_semigroup, mc, mb, G=M, x=c, y=b)

        def uncross(guard):
            mk, same = self.left(guard), self.right(guard)
            cancel_in_H = self.chain(
                self.congruence(self.sym(self.algebra("MH3", hom, ma, md, G=M, H=H, x=a, y=d)),
                                lambda t: op(t, fk)),
                self.sym(self.algebra("MH3", hom, m_ad, mk, G=M, H=H, x=ad, y=k)),
                self.congruence(same, lambda t: self.ev(f, t)),
                self.algebra("MH3", hom, m_cb, mk, G=M, H=H, x=cb, y=k),
                self.congruence(self.algebra("MH3", hom, mc, mb, G=M, H=H, x=c, y=b),
                                lambda t: op(t, fk)),
            )
            return self.group(25, group_H, in_image(k, mk), close(fa, fd, ia, id_), close(fc, fb, ic, ib),
                              cancel_in_H, G=H, g=fk, x=op(fa, fd), y=op(fc, fb))

        cross = self.using_witness(witness, "k", uncross)
        inverse_commutes = self.completion("GC1", group_H, ib, id_,
                                           self.image_commutes(given, hom, mb, md, b, d), G=H, g=fb, h=fd)
        equation = self.chain(
            assoc(fa, ib_inverse, fd, ia, mi_b, id_),
            self.congruence(inverse_commutes, lambda t: op(fa, t)),
            self.sym(assoc(fa, fd, ib_inverse, ia, id_, mi_b)),
            self.congruence(cross, lambda t: op(t, ib_inverse)),
            assoc(fc, fb, ib_inverse, ic, ib, mi_b),
            self.congruence(self.group(20, group_H, ib, G=H, g=fb), lambda t: op(fc, t)),
            self.algebra(15, target_monoid, ic, G=H, x=fc),
            self.sym(self.algebra(15, target_monoid, ic, G=H, x=fc)),
            self.congruence(self.sym(self.group(21, group_H, id_, G=H, g=fd)), lambda t: op(fc, t)),
            self.sym(assoc(fc, id_inverse, fd, ic, mi_d, id_)),
        )
        self.group(25, group_H, id_, lhs_in, rhs_in, equation, G=H, g=fd, x=lhs, y=rhs)
        self.finish_completion("GRl")

        given, group_H, hom = self.begin_completion("GRl′")
        sets, *_ = self.descent_sets(given, group_H)
        mx = self.assume(self.member(x, pairs))
        my = self.assume(self.member(y, pairs))
        xy = self.assume(self.member(self.ordered(x, y), relation))

        def compatible(first, second):
            _, ab, ma, mb, ex = first
            _, cd, mc, md, ey = second
            related = self.replace(ex, xy, lambda t: self.member(self.ordered(t, y), relation))
            related = self.replace(ey, related, lambda t: self.member(self.ordered(ab, t), relation))
            value = self.chain(
                self.completion("GRk′", given, group_H, hom, ma, mb),
                self.completion("GRl", given, group_H, hom, ma, mb, mc, md, related),
                self.sym(self.completion("GRk′", given, group_H, hom, mc, md, a=c, b=d)),
            )
            value = self.replace(self.sym(ex), value, lambda t: self.eq(self.ev(graph, t), self.ev(graph, cd)))
            return self.replace(self.sym(ey), value, lambda t: self.eq(self.ev(graph, x), self.ev(graph, t)))

        equal = self.components(sets, mx, ("a", "b"), lambda *first:
            self.components(sets, my, ("c", "d"), lambda *second: compatible(first, second)))
        self.close_all((mx, my, xy), equal, ("x", "y"))
        self.finish_completion("GRl′")

    def seed_descent_multiplication(self):
        M, H, f, a, b, c, d, x, y = map(self.atom, ("M", "H", "f", "a", "b", "c", "d", "x", "y"))
        completion = self.op("Groth", M)
        _, pairs, relation = self.pair_space()[:3]

        def op(left, right):
            return self.multiply(H, left, right)

        given, group_H, hom, ma, mb, mc, md = self.begin_completion("GRm")
        _, _, semigroup, _ = self.descent_sets(given, group_H)
        fa, fb, fc, fd = (self.ev(f, t) for t in (a, b, c, d))
        ia, ib, ic, id_ = (self.algebra("MH5", hom, membership, G=M, H=H, x=t)
                            for t, membership in zip((a, b, c, d), (ma, mb, mc, md), strict=True))
        bi, di = self.inverse(H, fb), self.inverse(H, fd)
        mib = self.group(19, group_H, ib, G=H, g=fb)
        mid = self.group(19, group_H, id_, G=H, g=fd)

        def assoc(a, b, c, ma, mb, mc):
            return self.algebra(8, semigroup, ma, mb, mc, G=H, x=a, y=b, z=c)

        def closed(a, b, ma, mb):
            return self.algebra(7, semigroup, ma, mb, G=H, x=a, y=b)

        bic = self.completion("GC1", group_H, ib, ic, self.image_commutes(given, hom, mb, mc, b, c),
                              G=H, g=fb, h=fc)
        bid = self.completion("GC1", group_H, ib, id_, self.image_commutes(given, hom, mb, md, b, d),
                              G=H, g=fb, h=fd)
        bidi = self.sym(self.completion("GC1", group_H, id_, mib, self.sym(bid), G=H, g=fd, h=bi))
        cdi = op(fc, di)
        cdi_in = closed(fc, di, ic, mid)
        commuted = self.chain(
            self.sym(assoc(bi, fc, di, mib, ic, mid)),
            self.congruence(bic, lambda v: op(v, di)),
            assoc(fc, bi, di, ic, mib, mid),
            self.congruence(bidi, lambda v: op(fc, v)),
            self.sym(assoc(fc, di, bi, ic, mid, mib)),
        )
        value_bd = self.ev(f, self.multiply(M, b, d))
        self.chain(
            self.congruence(self.algebra("MH3", hom, ma, mc, G=M, H=H, x=a, y=c),
                            lambda t: op(t, self.inverse(H, value_bd))),
            self.congruence(self.algebra("MH3", hom, mb, md, G=M, H=H, x=b, y=d),
                            lambda t: op(op(fa, fc), self.inverse(H, t))),
            self.congruence(self.group(23, group_H, ib, id_, G=H, g=fb, h=fd), lambda t: op(op(fa, fc), t)),
            assoc(fa, fc, op(di, bi), ia, ic, closed(di, bi, mid, mib)),
            self.congruence(self.sym(assoc(fc, di, bi, ic, mid, mib)), lambda t: op(fa, t)),
            self.congruence(self.sym(commuted), lambda t: op(fa, t)),
            self.sym(assoc(fa, bi, cdi, ia, mib, cdi_in)),
        )
        self.finish_completion("GRm")

        given, group_H, hom, factor = self.begin_completion("GRm′")
        g = self.atom("g")
        source_semigroup = self.algebra(12, self.algebra("CM1", given, G=M), G=M)
        sets, *_ = self.descent_sets(given, group_H)
        mx = self.assume(self.member(x, self.carrier(completion)))
        my = self.assume(self.member(y, self.carrier(completion)))

        def factor_value(terms, members):
            a, b = terms
            pair = self.ordered(a, b)
            pair_in = self.carrier_pair(sets, a, b, *members)
            return self.trans(self.mp(self.ui(factor, pair), pair_in),
                              self.completion("GRk′", given, group_H, hom, *members, a=a, b=b))

        def preserves(first, second):
            ab, cls_ab, ma, mb, ex = first
            cd, cls_cd, mc, md, ey = second
            ac, bd = (self.multiply(M, a, c) for a, c in zip(ab, cd, strict=True))
            ac_in = self.algebra(7, source_semigroup, ma, mc, G=M, x=ab[0], y=cd[0])
            bd_in = self.algebra(7, source_semigroup, mb, md, G=M, x=ab[1], y=cd[1])
            value = self.chain(
                self.congruence(self.completion("GR9", given, ma, mb, mc, md), lambda t: self.ev(g, t)),
                factor_value((ac, bd), (ac_in, bd_in)),
                self.completion("GRm", given, group_H, hom, ma, mb, mc, md),
                self.congruence(self.sym(factor_value(ab, (ma, mb))),
                                lambda t: op(t, self.group_difference(H, f, *cd))),
                self.congruence(self.sym(factor_value(cd, (mc, md))), lambda t: op(self.ev(g, cls_ab), t)),
            )

            def equation(left, right):
                return self.eq(self.ev(g, self.multiply(completion, left, right)),
                               op(self.ev(g, left), self.ev(g, right)))

            value = self.replace(self.sym(ex), value, lambda t: equation(t, cls_cd))
            return self.replace(self.sym(ey), value, lambda t: equation(x, t))

        preservation = self.with_class(given, mx, ("a", "b"), lambda *first:
            self.with_class(given, my, ("c", "d"), lambda *second: preserves(first, second)))
        self.close_all((mx, my), preservation, ("x", "y"))
        self.finish_completion("GRm′")

    def seed_universal_property(self):
        M, H, f, g, h, x = map(self.atom, ("M", "H", "f", "g", "h", "x"))
        completion = self.op("Groth", M)
        source, pairs, relation, _, quotient, _ = self.pair_space()
        target = self.carrier(H)
        iota = self.op("GrMap", M)
        graph = self.parse(DESCENT_GRAPH_M)
        given, group_H, hom = self.begin_completion("GR18")
        sets, _, _, set_H = self.descent_sets(given, group_H)
        monoid_H = self.group(16, group_H, G=H)
        source_monoid = self.algebra("CM1", given, G=M)
        group_completion = self.abelian("AG1", self.completion("GR10", given), G=completion)
        eM, eH = self.op("unit", M), self.op("unit", H)
        e_in = self.algebra(13, source_monoid, G=M)
        equivalence = self.completion("GR2", given)
        compatible = self.completion("GRl′", given, group_H, hom)
        pair_map = self.completion("GRk", given, group_H, hom)
        descent = self.quote("UP1", equivalence, set_H, pair_map, compatible, X=pairs, Y=target, R=relation, f=graph)
        target_exists = self.parse(GROUPS_STATEMENTS["GR18"][2])
        law_g = self.opened(target_exists, "g")
        law_h = self.opened(target_exists, "h")
        found = self.cite("一意存在:存在",
                          props={"φ¹": (self.opened(self.tokens(descent), "g"), ("g",))}, args=(descent,))
        same = self.completion("GR6", given)

        def make_group_hom(witness):
            map_, factor = self.left(witness), self.right(witness)
            type_g = self.replace(self.sym(same), map_, lambda t: self.op("IsMap", g, t, target))
            multiplication = self.completion("GRm′", given, group_H, hom, factor)
            group_hom = self.group("H6", group_completion, group_H, type_g, multiplication, f=g, G=completion)
            mx = self.assume(self.member(x, source))
            representative = self.ordered(x, eM)
            belongs = self.carrier_pair(sets, x, eM, mx, e_in)
            f_in_H = self.algebra("MH5", hom, mx, G=M, H=H)
            value = self.chain(
                self.congruence(self.completion("GR14", given, mx), lambda t: self.ev(g, t)),
                self.mp(self.ui(factor, representative), belongs),
                self.completion("GRk′", given, group_H, hom, mx, e_in, a=x, b=eM),
                self.congruence(self.algebra("MH2", hom, G=M, H=H),
                                lambda t: self.multiply(H, self.ev(f, x), self.inverse(H, t))),
                self.congruence(self.group(11, monoid_H, S=H), lambda t: self.multiply(H, self.ev(f, x), t)),
                self.algebra(15, monoid_H, f_in_H, G=H, x=self.ev(f, x)),
            )
            extends = self.close_all((mx,), value, ("x",))
            return self.ei(self.pair(group_hom, extends), "g", law_g, g)

        exists = self.using_witness(found, "g", make_group_hom)
        left, right = self.assume(law_g), self.assume(law_h)
        unique = self.completion("GRn", given, group_H, self.left(left), self.right(left),
                                 self.left(right), self.right(right))
        unique = self.close_all((left, right), unique, ("g", "h"))
        self.cite("一意存在:存在と一意性から", props={"φ¹": (law_g, ("g",))}, args=(exists, unique))
        self.finish_completion("GR18")
