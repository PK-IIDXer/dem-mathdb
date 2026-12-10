"""Proofs for quotient rings and surjective ring homomorphisms."""

from dem.db.seeds.public_ring_ideals import RingIdealProofs
from dem.db.seeds.public_quotient_rings_data import STATEMENTS


class QuotientRingProofs(RingIdealProofs):
    def begin_quotient_ring(self, key):
        return self.start(tuple(map(self.parse, STATEMENTS[key][1])))

    def finish_quotient_ring(self, key):
        name, premises, conclusion = STATEMENTS[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))
        self.start()

    def qr(self, key, *args, **terms):
        return self.cite(STATEMENTS[key][0], terms=terms, args=args)

    def seed(self):
        self.seed_normal_ideal()
        self.seed_coset_membership()
        self.seed_additive_congruence()
        self.seed_multiplicative_congruence()
        self.seed_ring_projections()
        self.seed_additive_quotient()
        self.seed_quotient_operations()
        self.seed_quotient_associativity()
        self.seed_quotient_identity()
        self.seed_quotient_commutativity()
        self.seed_quotient_distributivity()
        self.seed_quotient_additive_values()
        self.seed_ring_projection()
        self.seed_ring_isomorphisms()
        self.seed_ring_factorization()

    def coset_relation(self, R, I):
        return self.op("Cos", I, self.additive_structure(R))

    def ring_class(self, R, I, term):
        return self.op("EqClass", self.coset_relation(R, I), term)

    def quotient_ring(self, R, I):
        return self.op("QuotRing", R, I)

    def seed_normal_ideal(self):
        R, I = map(self.atom, ("R", "I"))
        ring, ideal = self.begin_quotient_ring("ID12")
        self.abelian("AG5", self.ring("R1", ring), self.ideal("ID1", ideal),
                G=self.additive_structure(R), S=I)
        self.finish_quotient_ring("ID12")

    def additive_graph(self, R):
        graph = self.op("AddOpr", R)
        set_graph = self.named(33, f=R, x=self.atom("ℓadd"))
        set_graph = self.replace_equal(self.sym(self.definition("AddOpr", R)), set_graph, self.isset)
        return self.algebra(2, self.carrier_is_set(R), set_graph, X=self.carrier(R), m=graph)

    def seed_coset_membership(self):
        R, I, x, y = map(self.atom, ("R", "I", "x", "y"))
        carrier, G = self.carrier(R), self.additive_structure(R)
        set_carrier, mx, my = self.begin_quotient_ring("QR1")
        same = self.ring("AD2", set_carrier)

        def transfer(fact, context):
            return self.replace_equal(self.sym(same), fact, context)

        test = self.qg("CS2", transfer(set_carrier, self.isset),
                       transfer(mx, lambda t: self.member(x, t)),
                       transfer(my, lambda t: self.member(y, t)), N=I, G=G)
        difference = self.chain(
            self.sym(self.congruence(self.definition("neg", R, x), lambda t: self.multiply(G, t, y))),
            self.ring("AD1", set_carrier, x=self.negative(R, x)),
        )
        hit = self.member(self.ordered(x, y), self.coset_relation(R, I))
        self.replace_equal(difference, test, lambda t: self.iff(hit, self.member(t, I)))
        self.finish_quotient_ring("QR1")

    def seed_additive_congruence(self):
        R, I = map(self.atom, ("R", "I"))
        G = self.additive_structure(R)
        relation = self.coset_relation(R, I)
        ring, ideal = self.begin_quotient_ring("QR2")
        congruence = self.qg("CS4", self.additive_group(ring, R), self.qr("ID12", ring, ideal),
                             G=G, N=I)
        congruence = self.replace_equal(self.additive_graph(R), congruence,
                    lambda t: self.op("IsCongruence", relation, t, self.carrier(G)))
        self.replace_equal(self.additive_carrier(R), congruence,
                           lambda t: self.op("IsCongruence", relation, self.op("AddOpr", R), t))
        self.finish_quotient_ring("QR2")

    def seed_difference_cancellation(self):
        R, a, b, c = map(self.atom, ("R", "a", "b", "c"))
        ring, ma, mb, mc = self.begin_quotient_ring("QRa")
        neg = self.negative(R, a)
        mn = self.ring("R12", ring, ma, x=a)
        ab, ca = self.add(R, neg, b), self.add(R, c, a)
        mab = self.ring("R6", ring, mn, mb, x=neg, y=b)
        mca = self.ring("R6", ring, mc, ma, x=c, y=a)
        plus = lambda i, j: self.add(R, i, j)
        assoc = lambda i, j, k, mi, mj, mk: self.ring("R7", ring, mi, mj, mk, x=i, y=j, z=k)
        commute = lambda i, j, mi, mj: self.ring("R8", ring, mi, mj, x=i, y=j)
        self.chain(
            self.congruence(commute(neg, b, mn, mb), lambda t: plus(t, ca)),
            assoc(b, neg, ca, mb, mn, mca),
            self.congruence(commute(neg, ca, mn, mca), lambda t: plus(b, t)),
            self.congruence(assoc(c, a, neg, mc, ma, mn), lambda t: plus(b, t)),
            self.congruence(self.ring("R13", ring, ma, x=a), lambda t: plus(b, plus(c, t))),
            self.congruence(self.ring("R10", ring, mc, x=c), lambda t: plus(b, t)),
            commute(b, c, mb, mc),
        )
        self.finish_quotient_ring("QRa")

    def seed_multiplicative_difference(self):
        R, x, y, z, w = map(self.atom, ("R", "x", "y", "z", "w"))
        ring, mx, my, mz, mw = self.begin_quotient_ring("QRb")
        semigroup = self.multiplicative_semigroup(ring, R)
        mul = lambda a, b: self.multiply(R, a, b)
        plus = lambda a, b: self.add(R, a, b)
        neg = lambda a: self.negative(R, a)
        nx, nz = neg(x), neg(z)
        xw, yw, xz = mul(x, w), mul(y, w), mul(x, z)
        mxw = self.algebra(7, semigroup, mx, mw, G=R, x=x, y=w)
        myw = self.algebra(7, semigroup, my, mw, G=R, x=y, y=w)
        mxz = self.algebra(7, semigroup, mx, mz, G=R, x=x, y=z)
        mnxz = self.ring("R12", ring, mxz, x=xz)
        mnx = self.ring("R12", ring, mx)
        mnz = self.ring("R12", ring, mz, x=z)
        expanded_left = self.chain(
            self.ring("R4", ring, mnx, my, mw, x=nx, y=y, z=w),
            self.congruence(self.ring("R20", ring, mx, mw, x=x, y=w), lambda t: plus(t, yw)),
        )
        expanded_right = self.chain(
            self.ring("R3", ring, mx, mnz, mw, x=x, y=nz, z=w),
            self.congruence(self.ring("R21", ring, mx, mz, x=x, y=z), lambda t: plus(t, xw)),
        )
        self.chain(
            self.congruence(expanded_left, lambda t: plus(t, mul(x, plus(nz, w)))),
            self.congruence(expanded_right, lambda t: plus(plus(neg(xw), yw), t)),
            self.qr("QRa", ring, mxw, myw, mnxz, a=xw, b=yw, c=neg(xz)),
        )
        self.finish_quotient_ring("QRb")

    def seed_multiplicative_congruence(self):
        self.seed_difference_cancellation()
        self.seed_multiplicative_difference()
        R, I, x, y, z, w = map(self.atom, ("R", "I", "x", "y", "z", "w"))
        X, opr, relation = self.carrier(R), self.op("Opr", R), self.coset_relation(R, I)
        ring, ideal = self.begin_quotient_ring("QR3")
        equiv = self.quote("CG1", self.qr("QR2", ring, ideal), X=X, R=relation, f=self.op("AddOpr", R))
        set_carrier = self.carrier_is_set(R)
        semigroup = self.multiplicative_semigroup(ring, R)
        op_map = self.algebra(6, semigroup, G=R)
        mx, my, mz, mw = (self.assume(self.member(term, X)) for term in (x, y, z, w))
        xy = self.assume(self.member(self.ordered(x, y), relation))
        zw = self.assume(self.member(self.ordered(z, w), relation))
        in_left = self.iff_out(self.qr("QR1", set_carrier, mx, my), xy)
        in_right = self.iff_out(self.qr("QR1", set_carrier, mz, mw, x=z, y=w), zw)
        left = self.add(R, self.negative(R, x), y)
        right = self.add(R, self.negative(R, z), w)
        into_I = self.ideal("ID7", ring, ideal,
                             self.ideal("ID3", ideal, mw, in_left, x=w, y=left),
                             self.ideal("ID2", ideal, mx, in_right, y=right),
                             x=self.multiply(R, left, w), y=self.multiply(R, x, right))
        difference = self.qr("QRb", ring, mx, my, mz, mw)
        into_I = self.replace_equal(difference, into_I, lambda t: self.member(t, I))
        xz, yw = self.multiply(R, x, z), self.multiply(R, y, w)
        mxz = self.algebra(7, semigroup, mx, mz, G=R, x=x, y=z)
        myw = self.algebra(7, semigroup, my, mw, G=R, x=y, y=w)
        related = self.iff_out(self.qr("QR1", set_carrier, mxz, myw, x=xz, y=yw), into_I, True)
        related = self.replace_equal(self.definition("op", R, x, z), related,
                                     lambda t: self.member(self.ordered(t, yw), relation))
        related = self.replace_equal(self.definition("op", R, y, w), related,
                        lambda t: self.member(self.ordered(self.ev(opr, self.ordered(x, z)), t), relation))
        law = self.close_all((mx, my, mz, mw, xy, zw), related, ("x", "y", "z", "w"))
        self.quote("CG4", equiv, op_map, law, X=X, R=relation, f=opr)
        self.finish_quotient_ring("QR3")

    def ring_quotient_set(self, R, I):
        return self.op("Quot", self.carrier(R), self.coset_relation(R, I))

    def ring_congruences(self, ring, ideal, R, I):
        return (self.qr("QR2", ring, ideal, R=R, I=I), self.qr("QR3", ring, ideal, R=R, I=I))

    def quotient_equivalence(self, ring, ideal, R, I):
        additive = self.qr("QR2", ring, ideal, R=R, I=I)
        return self.quote("CG1", additive, X=self.carrier(R), R=self.coset_relation(R, I),
                          f=self.op("AddOpr", R))

    def set_map_graph(self, graph, domain, target, is_map):
        relation = self.left(self.iff_out(self.definition("IsMap", graph, domain, target), is_map))
        return self.left(self.iff_out(self.definition("IsRelation", graph, domain, target), relation))

    def seed_ring_projections(self):
        R, I, c = map(self.atom, ("R", "I", "c"))
        X, relation = self.carrier(R), self.coset_relation(R, I)
        XQ, Q = self.ring_quotient_set(R, I), self.quotient_ring(R, I)
        graphs = self.op("AddOpr", R), self.op("Opr", R)
        values = XQ, *(self.op("QuotOp", graph, X, relation) for graph in graphs)
        for key, existing, symbol, term in zip(
                ("QR4", "QRc", "QRd"), ("RS1", "RS3", "RS2"),
                ("Car", "AddOpr", "Opr"), values, strict=True):
            ring, ideal = self.begin_quotient_ring(key)
            add_cong, mul_cong = self.ring_congruences(ring, ideal, R, I)
            equiv = self.quote("CG1", add_cong, X=X, R=relation, f=graphs[0])
            set_XQ = self.quote("QT1", equiv, X=X, R=relation)
            sets = []
            for congruence, graph, q_graph in zip((add_cong, mul_cong), graphs, values[1:], strict=True):
                is_map = self.quote("QO1", congruence, X=X, R=relation, f=graph)
                sets.append(self.set_map_graph(q_graph, self.square(XQ), XQ, is_map))
            projection = self.ring(existing, set_XQ, *sets, X=XQ, a=values[1], m=values[2])
            self.replace_equal(self.sym(self.definition("QuotRing", R, I)), projection,
                               lambda t: self.eq(self.op(symbol, t), term))
            self.finish_quotient_ring(key)

        ring, ideal = self.begin_quotient_ring("QR5")
        members = self.quote("QT2", self.quotient_equivalence(ring, ideal, R, I), X=X, R=relation)
        _, witness = self.parts(self.tokens(members))
        self.replace_equal(self.sym(self.qr("QR4", ring, ideal)), members,
                           lambda t: self.iff(self.member(c, t), witness))
        self.finish_quotient_ring("QR5")

    def seed_additive_quotient(self):
        R, I = map(self.atom, ("R", "I"))
        G = self.additive_structure(R)
        XQ, Q = self.ring_quotient_set(R, I), self.quotient_ring(R, I)
        relation = self.coset_relation(R, I)
        group_Q = self.op("QuotGroup", G, I)
        ring, ideal = self.begin_quotient_ring("QR6")
        self.chain(
            self.congruence(self.qr("QR4", ring, ideal), lambda t: self.op("mag", t, self.op("AddOpr", Q))),
            self.congruence(self.qr("QRc", ring, ideal), lambda t: self.op("mag", XQ, t)),
            self.congruence(self.sym(self.additive_graph(R)),
                            lambda t: self.op("mag", XQ, self.op("QuotOp", t, self.carrier(R), relation))),
            self.congruence(self.sym(self.additive_carrier(R)),
                            lambda t: self.op("mag", self.op("Quot", t, relation),
                                              self.op("QuotOp", self.op("Opr", G), t, relation))),
            self.sym(self.definition("QuotGroup", G, I)),
        )
        self.finish_quotient_ring("QR6")

    def seed_quotient_operations(self):
        R, I, x, y = map(self.atom, ("R", "I", "x", "y"))
        X, relation, Q = self.carrier(R), self.coset_relation(R, I), self.quotient_ring(R, I)
        cx, cy = self.ring_class(R, I, x), self.ring_class(R, I, y)
        for key, congruence, projection, operator, graph in (
            ("QR7", "QR2", "QRc", "add", "AddOpr"),
            ("QR8", "QR3", "QRd", "op", "Opr"),
        ):
            ring, ideal, mx, my = self.begin_quotient_ring(key)
            self.chain(
                self.definition(operator, Q, cx, cy),
                self.congruence(self.qr(projection, ring, ideal),
                                 lambda t: self.ev(t, self.ordered(cx, cy))),
                self.quote("QO2", self.qr(congruence, ring, ideal), mx, my, X=X, R=relation, f=self.op(graph, R)),
                self.congruence(self.sym(self.definition(operator, R, x, y)),
                                lambda t: self.ring_class(R, I, t)),
            )
            self.finish_quotient_ring(key)

    def quotient_members(self, ring, ideal, R, I, elements, witnesses, conclusion, derive, guards=None):
        carrier = self.carrier(self.quotient_ring(R, I))
        if guards is None:
            guards = tuple(self.assume(self.member(self.atom(name), carrier)) for name in elements)
        terms = tuple(map(self.atom, elements))

        def find(index, representatives, memberships, classes):
            if index == len(terms):
                return derive(representatives, memberships, classes)
            term = terms[index]
            witness = witnesses[index]
            candidate = self.atom(witness)
            cls = self.ring_class(R, I, candidate)
            recognized = self.iff_out(self.qr("QR5", ring, ideal, R=R, I=I, c=term), guards[index])

            def use(fact):
                result = find(index + 1, (*representatives, candidate),
                              (*memberships, self.left(fact)), (*classes, cls))
                return self.replace_equal(self.sym(self.right(fact)), result,
                                           lambda t: conclusion(*classes, t, *terms[index + 1:]))
            return self.using_witness(recognized, witness, use)

        result = find(0, (), (), ())
        return self.close_all(guards, result, elements)

    def quotient_class_member(self, ring, ideal, R, I, term, membership):
        relation = self.coset_relation(R, I)
        hit = self.quote("QT3", self.quotient_equivalence(ring, ideal, R, I), membership,
                         X=self.carrier(R), R=relation, x=term)
        return self.replace_equal(self.sym(self.qr("QR4", ring, ideal, R=R, I=I)), hit,
                                  lambda t: self.member(self.ring_class(R, I, term), t))

    def quotient_agrees(self, ring, ideal, R, I, operation, x, y, mx, my):
        return self.qr("QR7" if operation == self.add else "QR8", ring, ideal,
                       mx, my, R=R, I=I, x=x, y=y)

    def seed_quotient_associativity(self):
        R, I = map(self.atom, ("R", "I"))
        Q = self.quotient_ring(R, I)
        XQ = self.ring_quotient_set(R, I)
        ring, ideal = self.begin_quotient_ring("QRe")
        semigroup = self.multiplicative_semigroup(ring, R)
        opr = self.op("Opr", R)
        graph = self.op("QuotOp", opr, self.carrier(R), self.coset_relation(R, I))
        congruence = self.qr("QR3", ring, ideal)
        map_graph = self.quote("QO1", congruence, X=self.carrier(R), R=self.coset_relation(R, I), f=opr)
        map_fact = self.replace_equal(self.sym(self.qr("QRd", ring, ideal)), map_graph,
                                     lambda t: self.op("IsMap", t, self.square(XQ), XQ))
        same_carrier = self.qr("QR4", ring, ideal)
        map_fact = self.replace_equal(self.sym(same_carrier), map_fact,
                                     lambda t: self.op("IsMap", self.op("Opr", Q), self.square(t), t))
        set_carrier = self.carrier_is_set(Q)
        mul = lambda a, b: self.multiply(Q, a, b)

        def target(a, b, c):
            return self.eq(mul(mul(a, b), c), mul(a, mul(b, c)))

        def on_representatives(terms, members, classes):
            x, y, z = terms
            mx, my, mz = members
            cx, _, cz = classes
            xy, yz = self.multiply(R, x, y), self.multiply(R, y, z)
            mxy = self.algebra(7, semigroup, mx, my, G=R, x=x, y=y)
            myz = self.algebra(7, semigroup, my, mz, G=R, x=y, y=z)
            left = self.chain(
                self.congruence(self.qr("QR8", ring, ideal, mx, my, x=x, y=y), lambda t: mul(t, cz)),
                self.qr("QR8", ring, ideal, mxy, mz, x=xy, y=z),
            )
            right = self.chain(
                self.congruence(self.qr("QR8", ring, ideal, my, mz, x=y, y=z), lambda t: mul(cx, t)),
                self.qr("QR8", ring, ideal, mx, myz, x=x, y=yz),
            )
            return self.chain(left, self.congruence(self.algebra(8, semigroup, mx, my, mz, G=R),
                                                    lambda t: self.ring_class(R, I, t)), self.sym(right))

        law = self.quotient_members(ring, ideal, R, I, ("c", "d", "w"), ("x", "y", "z"),
                                    target, on_representatives)
        self.algebra(9, set_carrier, map_fact, law, G=Q)
        self.finish_quotient_ring("QRe")

    def seed_quotient_identity(self):
        R, I, c, x = map(self.atom, ("R", "I", "c", "x"))
        Q = self.quotient_ring(R, I)
        unit_R = self.op("unit", R)
        unit_class = self.ring_class(R, I, unit_R)
        ring, ideal = self.begin_quotient_ring("QRf")
        base_monoid = self.ring("R2", ring)
        unit_member = self.algebra(13, base_monoid, G=R)
        class_member = self.quotient_class_member(ring, ideal, R, I, unit_R, unit_member)

        def target(a):
            return self.conj(self.eq(self.multiply(Q, unit_class, a), a),
                             self.eq(self.multiply(Q, a, unit_class), a))

        def on_representatives(_terms, members, _classes):
            mx, = members
            return self.pair(*(
                self.chain(self.qr("QR8", ring, ideal, *proofs, x=a, y=b),
                           self.congruence(self.algebra(side, base_monoid, mx, G=R),
                                           lambda t: self.ring_class(R, I, t)))
                for side, a, b, proofs in ((14, unit_R, x, (unit_member, mx)),
                                           (15, x, unit_R, (mx, unit_member)))
            ))

        law = self.quotient_members(ring, ideal, R, I, ("c",), ("x",), target, on_representatives)
        self.pair(class_member, law)
        self.finish_quotient_ring("QRf")

        for key, number in (("QRg", 17), ("QR11", 16)):
            ring, ideal = self.begin_quotient_ring(key)
            facts = self.qr("QRf", ring, ideal)
            self.algebra(number, self.qr("QRe", ring, ideal), self.left(facts), self.right(facts),
                         G=Q, u=unit_class)
            self.finish_quotient_ring(key)

    def seed_quotient_commutativity(self):
        R, I, x, y = map(self.atom, ("R", "I", "x", "y"))
        Q = self.quotient_ring(R, I)
        for key, operation in (("QRh", self.add), ("QRi", self.multiply)):
            given, ideal = self.begin_quotient_ring(key)
            ring = given if key == "QRh" else self.ring("CR1", given)

            def target(a, b):
                return self.eq(operation(Q, a, b), operation(Q, b, a))

            def on_representatives(terms, members, _classes):
                a, b = terms
                ma, mb = members
                commute = self.ring("R8" if key == "QRh" else "CR2", given, ma, mb)
                return self.chain(
                    self.quotient_agrees(ring, ideal, R, I, operation, a, b, ma, mb),
                    self.congruence(commute, lambda t: self.ring_class(R, I, t)),
                    self.sym(self.quotient_agrees(ring, ideal, R, I, operation, b, a, mb, ma)),
                )

            self.quotient_members(ring, ideal, R, I, ("c", "d"), ("x", "y"),
                                  target, on_representatives)
            self.finish_quotient_ring(key)

        ring, ideal = self.begin_quotient_ring("QRj")
        G, AQ = self.additive_structure(R), self.additive_structure(Q)
        same = self.qr("QR6", ring, ideal)
        group = self.qg("QG5", self.additive_group(ring, R), self.qr("ID12", ring, ideal), G=G, N=I)
        group = self.replace_equal(self.sym(same), group, lambda t: self.op("IsGroup", t))
        set_carrier = self.carrier_is_set(Q)
        same_carrier = self.ring("AD2", set_carrier, R=Q)
        commutes = self.qr("QRh", ring, ideal)

        def commutativity(mx, my):
            mx = self.replace_equal(same_carrier, mx, lambda t: self.member(x, t))
            my = self.replace_equal(same_carrier, my, lambda t: self.member(y, t))
            return self.chain(
                self.ring("AD1", set_carrier, R=Q),
                self.apply(self.uis(commutes, x, y), mx, my),
                self.sym(self.ring("AD1", set_carrier, R=Q, x=y, y=x)),
            )

        self.abelian("AG3", group, self.on_product(self.carrier(AQ), commutativity), G=AQ)
        self.finish_quotient_ring("QRj")

    def seed_quotient_distributivity(self):
        R, I = map(self.atom, ("R", "I"))
        Q = self.quotient_ring(R, I)
        for key, left in (("QRk", True), ("QRl", False)):
            ring, ideal = self.begin_quotient_ring(key)
            base_semigroup = self.multiplicative_semigroup(ring, R)

            def order(a, b, c):
                return (a, b, c) if left else (c, a, b)

            def sides(structure, a, b, c):
                outer, first, second = order(a, b, c)
                add = lambda x, y: self.add(structure, x, y)
                mul = lambda x, y: self.multiply(structure, x, y) if left else self.multiply(structure, y, x)
                return mul(outer, add(first, second)), add(mul(outer, first), mul(outer, second))

            def target(a, b, c):
                return self.eq(*sides(Q, a, b, c))

            def on_representatives(terms, members, classes):
                outer, first, second = order(*terms)
                mo, mf, ms = order(*members)
                co, cf, cs = order(*classes)
                as_pair = lambda a, b: (a, b) if left else (b, a)
                mul = lambda structure, a, b: self.multiply(structure, *as_pair(a, b))
                sum_member = self.ring("R6", ring, mf, ms, x=first, y=second)
                at_sum = self.qr("QR7", ring, ideal, mf, ms, x=first, y=second)
                left_value = self.chain(
                    self.congruence(at_sum, lambda t: mul(Q, co, t)),
                    self.qr("QR8", ring, ideal, *as_pair(mo, sum_member),
                            **dict(zip(("x", "y"), as_pair(outer, self.add(R, first, second)), strict=True))),
                )
                x1, y1 = as_pair(outer, first)
                x2, y2 = as_pair(outer, second)
                first_value = self.qr("QR8", ring, ideal, *as_pair(mo, mf), x=x1, y=y1)
                second_value = self.qr("QR8", ring, ideal, *as_pair(mo, ms), x=x2, y=y2)
                p1, p2 = self.multiply(R, x1, y1), self.multiply(R, x2, y2)
                p1_member = self.algebra(7, base_semigroup, *as_pair(mo, mf), G=R, x=x1, y=y1)
                p2_member = self.algebra(7, base_semigroup, *as_pair(mo, ms), G=R, x=x2, y=y2)
                right_value = self.chain(
                    self.congruence(first_value, lambda t: self.add(Q, t, mul(Q, co, cs))),
                    self.congruence(second_value, lambda t: self.add(Q, self.ring_class(R, I, p1), t)),
                    self.qr("QR7", ring, ideal, p1_member, p2_member, x=p1, y=p2),
                )
                distribute = self.ring("R3" if left else "R4", ring, *members)
                return self.chain(left_value, self.congruence(distribute, lambda t: self.ring_class(R, I, t)),
                                  self.sym(right_value))

            self.quotient_members(ring, ideal, R, I, ("c", "d", "w"), ("x", "y", "z"),
                                  target, on_representatives)
            self.finish_quotient_ring(key)

        ring, ideal = self.begin_quotient_ring("QR9")
        x, y, z = map(self.atom, ("x", "y", "z"))
        carrier = self.carrier(Q)
        mx, my, mz = (self.assume(self.member(term, carrier)) for term in (x, y, z))
        left_rule = self.apply(self.uis(self.qr("QRk", ring, ideal), x, y, z), mx, my, mz)
        right_rule = self.apply(self.uis(self.qr("QRl", ring, ideal), x, y, z), mx, my, mz)
        law = self.close_all((mx, my, mz), self.pair(left_rule, right_rule), ("x", "y", "z"))
        self.ring("R5", self.qr("QRj", ring, ideal), self.qr("QRg", ring, ideal), law, R=Q)
        self.finish_quotient_ring("QR9")

    def seed_quotient_additive_values(self):
        R, I, x = map(self.atom, ("R", "I", "x"))
        Q, G = self.quotient_ring(R, I), self.additive_structure(R)
        for key in ("QR10", "QR12"):
            ring, ideal, *members = self.begin_quotient_ring(key)
            ground_group = self.additive_group(ring, R)
            normal = self.qr("ID12", ring, ideal)
            reduct = self.qr("QR6", ring, ideal)
            if key == "QR10":
                self.chain(
                    self.definition("zero", Q),
                    self.congruence(reduct, lambda t: self.op("unit", t)),
                    self.qg("QG6", ground_group, normal, G=G, N=I),
                    self.congruence(self.sym(self.definition("zero", R)), lambda t: self.ring_class(R, I, t)),
                )
            else:
                cx = self.ring_class(R, I, x)
                mx = self.replace_equal(self.sym(self.additive_carrier(R)), members[0], lambda t: self.member(x, t))
                self.chain(
                    self.definition("neg", Q, cx),
                    self.congruence(reduct, lambda t: self.inverse(t, cx)),
                    self.qg("QG7", ground_group, normal, mx, G=G, N=I),
                    self.congruence(self.sym(self.definition("neg", R, x)), lambda t: self.ring_class(R, I, t)),
                )
            self.finish_quotient_ring(key)

        commutative, ideal = self.begin_quotient_ring("QR14")
        ring = self.ring("CR1", commutative)
        x, y = map(self.atom, ("x", "y"))
        commute = self.qr("QRi", commutative, ideal)
        law = self.on_product(self.carrier(Q), lambda mx, my: self.apply(self.uis(commute, x, y), mx, my))
        self.ring("CR3", self.qr("QR9", ring, ideal), law, R=Q)
        self.finish_quotient_ring("QR14")

    def projection_map(self, R, I):
        return self.op("QuotMap", self.carrier(R), self.coset_relation(R, I))

    def seed_ring_projection(self):
        R, I, f, x, y = map(self.atom, ("R", "I", "f", "x", "y"))
        X, relation = self.carrier(R), self.coset_relation(R, I)
        Q, projection = self.quotient_ring(R, I), self.projection_map(R, I)
        Y = self.carrier(Q)
        for key, theorem, predicate in (("RPa", "PR1", "IsMap"), ("RP2", "PR3", "IsSurjection")):
            ring, ideal = self.begin_quotient_ring(key)
            eqrel = self.quotient_equivalence(ring, ideal, R, I)
            fact = self.quote(theorem, eqrel, X=X, R=relation)
            self.replace_equal(self.sym(self.qr("QR4", ring, ideal)), fact,
                               lambda t: self.op(predicate, projection, X, t))
            self.finish_quotient_ring(key)

        for key, operation, closure in (("RPb", self.add, "R6"), ("RPc", self.multiply, None)):
            ring, ideal = self.begin_quotient_ring(key)
            eqrel = self.quotient_equivalence(ring, ideal, R, I)
            semigroup = self.multiplicative_semigroup(ring, R) if closure is None else None

            def preserves(mx, my):
                term = operation(R, x, y)
                if closure is None:
                    member = self.algebra(7, semigroup, mx, my, G=R)
                else:
                    member = self.ring(closure, ring, mx, my)
                px = self.quote("PR2", eqrel, mx, X=X, R=relation)
                py = self.quote("PR2", eqrel, my, X=X, R=relation, x=y)
                return self.chain(
                    self.quote("PR2", eqrel, member, X=X, R=relation, x=term),
                    self.sym(self.quotient_agrees(ring, ideal, R, I, operation, x, y, mx, my)),
                    self.congruence(self.sym(px), lambda t: operation(Q, t, self.ring_class(R, I, y))),
                    self.congruence(self.sym(py), lambda t: operation(Q, self.ev(projection, x), t)),
                )

            self.on_product(X, preserves)
            self.finish_quotient_ring(key)

        ring, ideal = self.begin_quotient_ring("RP1")
        e = self.op("unit", R)
        me = self.algebra(13, self.ring("R2", ring), G=R)
        eqrel = self.quotient_equivalence(ring, ideal, R, I)
        unit = self.chain(self.quote("PR2", eqrel, me, X=X, R=relation, x=e),
                          self.sym(self.qr("QR11", ring, ideal)))
        self.ring("RH5", self.qr("RPa", ring, ideal), unit,
                  self.qr("RPb", ring, ideal), self.qr("RPc", ring, ideal), f=projection, S=Q)
        self.finish_quotient_ring("RP1")

        ring, ideal = self.begin_quotient_ring("RP3")
        G, H = self.additive_structure(R), self.additive_structure(Q)
        kernel = self.qg("PJ3", self.additive_group(ring, R), self.qr("ID12", ring, ideal), G=G, N=I)
        kernel = self.replace_equal(self.additive_carrier(R), kernel,
                    lambda t: self.eq(self.op("Ker", self.op("QuotMap", t, relation), G,
                                               self.op("QuotGroup", G, I)), I))
        self.replace_equal(self.sym(self.qr("QR6", ring, ideal)), kernel,
                           lambda t: self.eq(self.op("Ker", projection, G, t), I))
        self.finish_quotient_ring("RP3")

        ring, ideal = self.begin_quotient_ring("RP4")
        witness = self.pair(self.qr("RP1", ring, ideal), self.qr("RP3", ring, ideal))
        conclusion = self.parse(STATEMENTS["RP4"][2])
        self.ei(witness, "f", self.opened(conclusion, "f"), projection)
        self.finish_quotient_ring("RP4")

        ring, ideal, mx = self.begin_quotient_ring("QR13")
        eqrel = self.quotient_equivalence(ring, ideal, R, I)
        px = self.quote("PR2", eqrel, mx, X=X, R=relation)
        kernel = self.ring_kernel(projection, R, Q)
        zero = self.zero(Q)
        test = self.ideal("RK1", self.carrier_is_set(R), f=projection, S=Q)
        same = self.qr("RP3", ring, ideal)

        def forward(equal):
            into_kernel = self.iff_out(test, self.pair(mx, self.chain(px, equal)), True)
            return self.replace_equal(same, into_kernel, lambda t: self.member(x, t))

        def reverse(member):
            into_kernel = self.replace_equal(self.sym(same), member, lambda t: self.member(x, t))
            return self.chain(self.sym(px), self.right(self.iff_out(test, into_kernel)))

        self.iff_in(self.by_assumption(self.eq(self.ring_class(R, I, x), zero), forward),
                    self.by_assumption(self.member(x, I), reverse))
        self.finish_quotient_ring("QR13")

        ring, = self.begin_quotient_ring("QR15")
        full_ideal = self.ideal("ID9", ring)
        me = self.algebra(13, self.ring("R2", ring), G=R)
        is_zero = self.iff_out(self.qr("QR13", ring, full_ideal, me, I=X, x=e), me, True)
        self.chain(self.sym(is_zero), self.sym(self.qr("QR11", ring, full_ideal, I=X)))
        self.finish_quotient_ring("QR15")

    def seed_ring_isomorphisms(self):
        R, S, T, f, fp = map(self.atom, ("R", "S", "T", "f", "f′"))
        X, Y, Z = self.carrier(R), self.carrier(S), self.carrier(T)
        for key, project in (("RI1", self.left), ("RI2", self.right)):
            iso, = self.begin_quotient_ring(key)
            project(self.iff_out(self.definition("IsRingIso", f, R, S), iso))
            self.finish_quotient_ring(key)

        hom, bijection = self.begin_quotient_ring("RI3")
        self.iff_out(self.definition("IsRingIso", f, R, S), self.pair(hom, bijection), True)
        self.finish_quotient_ring("RI3")

        ring, = self.begin_quotient_ring("RI4")
        self.qr("RI3", self.ring("RH10", ring), self.quote("BJ4", self.carrier_is_set(R), X=X),
                f=self.op("id", X), S=R)
        self.finish_quotient_ring("RI4")

        ring, _, _, first, second = self.begin_quotient_ring("RI5")
        hom = self.ring("RH11", ring, self.qr("RI1", first), self.qr("RI1", second, f=fp, R=S, S=T))
        bijection = self.quote("CO3", self.carrier_is_set(R), self.carrier_is_set(S), self.carrier_is_set(T),
                               self.qr("RI2", first), self.qr("RI2", second, f=fp, R=S, S=T),
                               X=X, Y=Y, Z=Z, g=fp)
        self.qr("RI3", hom, bijection, f=self.parse("f′ ∘ f"), S=T)
        self.finish_quotient_ring("RI5")

        ring, = self.begin_quotient_ring("RI6")
        trivial = self.single(self.zero(R))
        Q = self.quotient_ring(R, trivial)
        projection = self.projection_map(R, trivial)
        ideal = self.ideal("ID10", ring)
        quotient = self.qr("QR9", ring, ideal, I=trivial)
        hom = self.qr("RP1", ring, ideal, I=trivial)
        kernel = self.qr("RP3", ring, ideal, I=trivial)
        injection = self.iff_out(self.ideal("RK3", ring, quotient, hom, S=Q, f=projection), kernel, True)
        bijection = self.quote("BJ3", injection, self.qr("RP2", ring, ideal, I=trivial),
                               X=X, Y=self.carrier(Q), f=projection)
        self.qr("RI3", hom, bijection, S=Q, f=projection)
        self.finish_quotient_ring("RI6")

    def seed_ring_factorization(self):
        R, S, f, g, u, x = map(self.atom, ("R", "S", "f", "g", "u", "x"))
        X, Y = self.carrier(R), self.carrier(S)
        G, H = self.additive_structure(R), self.additive_structure(S)
        kernel = self.ring_kernel(f, R, S)
        relation, Q = self.coset_relation(R, kernel), self.quotient_ring(R, kernel)
        carrier = self.carrier(Q)

        def factors(graph, source=X, cosets=relation):
            return self.all("x", self.imp(self.member(x, source),
                self.eq(self.ev(graph, self.op("EqClass", cosets, x)), self.ev(f, x))))

        def bijective_factor(graph, domain=carrier, image=Y, cosets=relation):
            return self.conj(self.op("IsBijection", graph, domain, image), factors(graph, cosets=cosets))

        def ring_factor(graph):
            return self.conj(self.op("IsRingIso", graph, Q, S), factors(graph))

        ring_R, ring_S, hom = self.begin_quotient_ring("RT1")
        equality = self.qg("HG1", self.additive_group(ring_R, R), self.additive_group(ring_S, S),
                            self.ring("RH7", ring_R, ring_S, hom), G=G, H=H)
        self.replace_equal(self.additive_carrier(R), equality,
                           lambda t: self.eq(relation, self.op("KerRel", f, t)))
        self.finish_quotient_ring("RT1")

        for key, operation, closure, hom_law in (("RTb", self.add, "R6", "RH3"),
                                                 ("RTc", self.multiply, None, "RH4")):
            ring_R, ring_S, hom, fact = self.begin_quotient_ring(key)
            ideal = self.ideal("RK2", ring_R, ring_S, hom)
            semigroup = self.multiplicative_semigroup(ring_R, R) if closure is None else None

            def target(a, b):
                return self.eq(self.ev(g, operation(Q, a, b)), operation(S, self.ev(g, a), self.ev(g, b)))

            def on_representatives(terms, members, classes):
                a, b = terms
                ma, mb = members
                ca, cb = classes
                intermediate = operation(R, a, b)
                if closure is None:
                    member = self.algebra(7, semigroup, ma, mb, G=R, x=a, y=b)
                else:
                    member = self.ring(closure, ring_R, ma, mb, x=a, y=b)
                return self.chain(
                    self.congruence(self.quotient_agrees(ring_R, ideal, R, kernel, operation, a, b, ma, mb),
                                    lambda t: self.ev(g, t)),
                    self.mp(self.ui(fact, intermediate), member),
                    self.ring(hom_law, hom, ma, mb, x=a, y=b),
                    self.congruence(self.sym(self.mp(self.ui(fact, a), ma)),
                                    lambda t: operation(S, t, self.ev(f, b))),
                    self.congruence(self.sym(self.mp(self.ui(fact, b), mb)),
                                    lambda t: operation(S, self.ev(g, ca), t)),
                )

            self.quotient_members(ring_R, ideal, R, kernel, ("c", "d"), ("x", "y"),
                                  target, on_representatives)
            self.finish_quotient_ring(key)

        ring_R, ring_S, hom, bijection, fact = self.begin_quotient_ring("RTa")
        ideal = self.ideal("RK2", ring_R, ring_S, hom)
        unit = self.op("unit", R)
        unit_R = self.algebra(13, self.ring("R2", ring_R), G=R)
        unit_value = self.chain(
            self.congruence(self.qr("QR11", ring_R, ideal, I=kernel), lambda t: self.ev(g, t)),
            self.mp(self.ui(fact, unit), unit_R),
            self.ring("RH2", hom),
        )
        injection = self.quote("BJ1", bijection, X=carrier, Y=Y, f=g)
        map_graph = self.quote("IJ1", injection, X=carrier, Y=Y, f=g)
        add_law = self.qr("RTb", ring_R, ring_S, hom, fact)
        mul_law = self.qr("RTc", ring_R, ring_S, hom, fact)
        is_hom = self.ring("RH5", map_graph, unit_value, add_law, mul_law, f=g, R=Q)
        self.qr("RI3", is_hom, bijection, f=g, R=Q)
        self.finish_quotient_ring("RTa")

        ring_R, ring_S, hom, onto = self.begin_quotient_ring("RT2")
        ideal = self.ideal("RK2", ring_R, ring_S, hom)
        set_X, set_Y = self.carrier_is_set(R), self.carrier_is_set(S)
        image = self.op("Image", f, X)
        original = self.quote("HT1", set_X, set_Y, self.ring("RH1", hom), X=X, Y=Y)
        original = self.replace_equal(self.sym(self.qr("RT1", ring_R, ring_S, hom)), original,
                    lambda t: self.quant("∃!", "g", bijective_factor(g, self.op("Quot", X, t), image, t)))
        original = self.replace_equal(self.sym(self.qr("QR4", ring_R, ideal, I=kernel)), original,
                                      lambda t: self.quant("∃!", "g", bijective_factor(g, t, image)))
        same_image = self.quote("IM5", set_X, set_Y, onto, X=X, Y=Y)
        original = self.replace_equal(same_image, original, lambda t: self.quant("∃!", "g", bijective_factor(g, image=t)))
        bare = {"φ¹": (bijective_factor(g), ("g",))}
        witnesses = self.cite("一意存在:存在", bare, args=(original,))

        def upgrade(hit):
            def equal_to_witness(candidate):
                candidate_bijective = self.qr("RI2", self.left(candidate), f=u, R=Q)
                return self.cite("一意存在:一意性", bare, {"y": u, "t": g},
                                 args=(original, self.pair(candidate_bijective, self.right(candidate)), hit))

            formula = {"φ¹": (ring_factor(g), ("g",))}
            fact = self.right(hit)
            iso = self.qr("RTa", ring_R, ring_S, hom, self.left(hit), fact)
            unique = self.gen(self.by_assumption(ring_factor(u), equal_to_witness), "u")
            return self.cite("一意存在:導入", formula, {"t": g}, args=(self.pair(iso, fact), unique))

        self.using_witness(witnesses, "g", upgrade)
        self.finish_quotient_ring("RT2")
