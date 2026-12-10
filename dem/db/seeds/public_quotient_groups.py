"""Validated proofs of the public quotient groups."""

from dem.db.seeds.public_groups import GroupProofs
from dem.db.seeds.public_map_properties import MapPropertyProofs
from dem.db.seeds.public_quotient_groups_data import A_PROOFS, B_PROOFS
from dem.errors import ValidationError


class QuotientGroupProofs(GroupProofs, MapPropertyProofs):
    """Reuse the public group and quotient proof-building rules."""

    quotient_groups = A_PROOFS | B_PROOFS

    def seed(self):
        self.seed_coset_relation()
        self.seed_coset_equivalence()
        self.seed_coset_congruence()
        self.seed_coset_membership()
        self.seed_coset_equality()
        self.seed_unit_coset()
        self.seed_quotient_projections()
        self.seed_quotient_group_laws()
        self.seed_isomorphism_rules()
        self.seed_quotient_projection()
        self.seed_quotient_examples()
        self.seed_kernel_relation_equality()
        self.seed_factor_isomorphism()
        self.seed_part_b()

    def seed_part_b(self):
        self.seed_restricted_graph()
        self.seed_restricted_group_laws()
        self.seed_inclusion()
        self.seed_image_group()
        self.seed_general_factorization()

    def begin_qg(self, key):
        return self.start(tuple(map(self.parse, self.quotient_groups[key][1])))

    def finish_qg(self, key):
        name, premises, conclusion = self.quotient_groups[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))
        self.start()

    def qg(self, key, *args, **terms):
        return self.cite(self.quotient_groups[key][0], terms=terms, args=args)

    def group_semigroup(self, group, structure):
        return self.algebra(12, self.group(16, group, G=structure), G=structure)

    def seed_coset_relation(self):
        G, N, c, x, y = map(self.atom, ("G", "N", "c", "x", "y"))
        carrier = self.op("Car", G)
        relation = self.op("Cos", N, G)

        def difference(a, b):
            return self.multiply(G, self.inverse(G, a), b)

        condition = self.member(difference(c, y), N)
        set_carrier, = self.begin_qg("CSa")
        bounded = self.condition_map("MPa", condition, carrier, carrier, set_carrier, set_carrier)
        self.replace(self.sym(self.definition("Cos", N, G)), bounded,
                     lambda term: self.op("IsRelation", term, carrier, carrier))
        self.finish_qg("CSa")

        set_carrier, = self.begin_qg("CS1")
        relation_fact = self.qg("CSa", set_carrier)
        self.left(self.iff_out(self.definition("IsRelation", relation, carrier, carrier), relation_fact))
        self.finish_qg("CS1")

        set_carrier, mx, my = self.begin_qg("CS2")
        bounded = self.condition_map("MPb", condition, carrier, carrier, set_carrier, set_carrier, mx, my)
        self.replace(self.sym(self.definition("Cos", N, G)), bounded,
                     lambda term: self.iff(self.member(self.ordered(x, y), term),
                                           self.member(difference(x, y), N)))
        self.finish_qg("CS2")

    def seed_coset_equivalence(self):
        G, N, x, y, z = map(self.atom, ("G", "N", "x", "y", "z"))
        carrier = self.op("Car", G)
        relation = self.op("Cos", N, G)

        def member_pair(a, b):
            return self.member(self.ordered(a, b), relation)

        def difference(a, b):
            return self.multiply(G, self.inverse(G, a), b)

        group, subgroup = self.begin_qg("CS3")
        monoid = self.group(16, group)
        semigroup = self.algebra(12, monoid)
        set_carrier = self.algebra(5, semigroup)
        relation_fact = self.qg("CSa", set_carrier)
        mx = self.assume(self.member(x, carrier))
        my = self.assume(self.member(y, carrier))
        mz = self.assume(self.member(z, carrier))

        xx = self.qg("CS2", set_carrier, mx, mx, y=x)
        e_in = self.group("SG2", subgroup, S=N)
        x_difference = self.group(21, group, mx, g=x)
        nn = self.replace(self.sym(x_difference), e_in, lambda term: self.member(term, N))
        reflexive = self.close_all((mx,), self.iff_out(xx, nn, True), ("x",))

        xy = self.assume(member_pair(x, y))
        xy_in = self.iff_out(self.qg("CS2", set_carrier, mx, my), xy)
        yx_in = self.group("SG4", subgroup, xy_in, S=N, x=difference(x, y))
        mx_inverse = self.group(19, group, mx, g=x)
        my_inverse = self.group(19, group, my, g=y)
        inverse_difference = self.chain(
            self.group(23, group, mx_inverse, my, g=self.inverse(G, x), h=y),
            self.congruence(self.group(22, group, mx, g=x), lambda term: self.multiply(G, self.inverse(G, y), term)),
        )
        yx_in = self.replace(inverse_difference, yx_in, lambda term: self.member(term, N))
        yx = self.iff_out(self.qg("CS2", set_carrier, my, mx, x=y, y=x), yx_in, True)
        symmetric = self.close_all((mx, my, xy), yx, ("x", "y"))

        yz = self.assume(member_pair(y, z))
        yz_in = self.iff_out(self.qg("CS2", set_carrier, my, mz, x=y, y=z), yz)
        multiplied = self.group("SG3", subgroup, xy_in, yz_in, S=N, x=difference(x, y), y=difference(y, z))
        mid_member = self.algebra(7, semigroup, my_inverse, mz, x=self.inverse(G, y), y=z)
        inv_x, inv_y = self.inverse(G, x), self.inverse(G, y)
        reduced = self.chain(
            self.algebra(8, semigroup, mx_inverse, my, mid_member, x=inv_x, y=y, z=difference(y, z)),
            self.congruence(self.sym(self.algebra(8, semigroup, my, my_inverse, mz, x=y, y=inv_y, z=z)),
                            lambda term: self.multiply(G, inv_x, term)),
            self.congruence(self.group(20, group, my, g=y),
                            lambda term: self.multiply(G, inv_x, self.multiply(G, term, z))),
            self.congruence(self.algebra(14, monoid, mz, x=z), lambda term: self.multiply(G, inv_x, term)),
        )
        xz_in = self.replace(reduced, multiplied, lambda term: self.member(term, N))
        xz = self.iff_out(self.qg("CS2", set_carrier, mx, mz, y=z), xz_in, True)
        transitive = self.close_all((mx, my, mz, xy, yz), xz, ("x", "y", "z"))
        self.quote("ER6", set_carrier, relation_fact, reflexive, symmetric, transitive, R=relation, X=carrier)
        self.finish_qg("CS3")

    def seed_coset_equality(self):
        G, N, x, y = map(self.atom, ("G", "N", "x", "y"))
        carrier = self.op("Car", G)
        relation = self.op("Cos", N, G)
        group, subgroup, mx, my = self.begin_qg("CS6")
        equivalence = self.qg("CS3", group, subgroup)
        set_carrier = self.quote("ER1", equivalence, R=relation, X=carrier)
        same_class = self.quote("EC5", equivalence, mx, my, R=relation, X=carrier)
        by_difference = self.qg("CS2", set_carrier, mx, my)
        equal, _ = self.parts(self.tokens(same_class))
        _, difference = self.parts(self.tokens(by_difference))
        forward = self.by_assumption(equal, lambda fact: self.iff_out(by_difference, self.iff_out(same_class, fact)))
        backward = self.by_assumption(difference, lambda fact: self.iff_out(same_class,
                                                                           self.iff_out(by_difference, fact, True), True))
        self.iff_in(forward, backward)
        self.finish_qg("CS6")

    def seed_isomorphism_rules(self):
        G, H, K, f, later = map(self.atom, ("G", "H", "K", "f", "f′"))
        for key, project in (("GI1", self.left), ("GI2", self.right)):
            given, = self.begin_qg(key)
            project(self.iff_out(self.definition("IsGroupIso", f, G, H), given))
            self.finish_qg(key)

        homomorphism, bijection = self.begin_qg("GI3")
        self.iff_out(self.definition("IsGroupIso", f, G, H), self.pair(homomorphism, bijection), True)
        self.finish_qg("GI3")

        group, = self.begin_qg("GI4")
        carrier = self.op("Car", G)
        identity = self.op("id", carrier)
        monoid = self.group(16, group)
        set_carrier = self.algebra(5, self.algebra(12, monoid))
        identity_hom = self.group("H8", monoid)
        identity_bij = self.quote("BJ4", set_carrier, X=carrier)
        self.qg("GI3", identity_hom, identity_bij, f=identity, H=G)
        self.finish_qg("GI4")

        source, middle, target, first, second = self.begin_qg("GI5")
        source_set, middle_set, target_set = (
            self.algebra(5, self.group_semigroup(group, structure), G=structure)
            for group, structure in ((source, G), (middle, H), (target, K))
        )
        hom = self.group("H9", self.group(16, source), self.qg("GI1", first),
                         self.qg("GI1", second, f=later, G=H, H=K))
        bij = self.quote("CO3", source_set, middle_set, target_set, self.qg("GI2", first),
                         self.qg("GI2", second, f=later, G=H, H=K),
                         X=self.op("Car", G), Y=self.op("Car", H), Z=self.op("Car", K), g=later)
        self.qg("GI3", hom, bij, f=self.op("∘", later, f), H=K)
        self.finish_qg("GI5")


    def seed_coset_membership(self):
        G, N, x, y, n = map(self.atom, ("G", "N", "x", "y", "n"))
        carrier = self.op("Car", G)
        relation = self.op("Cos", N, G)
        in_class = self.member(y, self.op("EqClass", relation, x))
        witnessed = self.some("n", self.conj(self.member(n, N), self.eq(y, self.multiply(G, x, n))))
        group, subgroup, mx = self.begin_qg("CS5")
        _, semigroup, set_carrier = self.group_sets(group, G)
        equivalence = self.qg("CS3", group, subgroup)
        membership = self.quote("EC2", equivalence, mx, R=relation, X=carrier)

        def forward(hit):
            bounds = self.iff_out(membership, hit)
            my, pair = self.left(bounds), self.right(bounds)
            difference = self.multiply(G, self.inverse(G, x), y)
            inside = self.iff_out(self.qg("CS2", set_carrier, mx, my), pair)
            mx_inverse = self.group(19, group, mx, g=x)
            member_difference = self.algebra(7, semigroup, mx_inverse, my, x=self.inverse(G, x))
            equation = self.group(26, group, mx, my, member_difference, g=x, h=y, x=difference)
            equal = self.iff_out(equation, self.refl(difference), True)
            return self.ei(self.pair(inside, self.sym(equal)), "n", self.opened(witnessed, "n"), difference)

        def backward(exists):
            def use(witness):
                inside, equal = self.left(witness), self.right(witness)
                mn = self.group("SG6", subgroup, inside, S=N, x=n)
                member_xn = self.algebra(7, semigroup, mx, mn, y=n)
                my = self.replace(self.sym(equal), member_xn, lambda term: self.member(term, carrier))
                equation = self.group(26, group, mx, my, mn, g=x, h=y, x=n)
                difference = self.iff_out(equation, self.sym(equal))
                inside_diff = self.replace(difference, inside, lambda term: self.member(term, N))
                pair = self.iff_out(self.qg("CS2", set_carrier, mx, my), inside_diff, True)
                return self.iff_out(membership, self.pair(my, pair), True)

            return self.using_witness(exists, "n", use)

        self.iff_in(self.by_assumption(in_class, forward), self.by_assumption(witnessed, backward))
        self.finish_qg("CS5")

    def seed_unit_coset(self):
        G, N, z, n = map(self.atom, ("G", "N", "z", "n"))
        unit = self.op("unit", G)
        relation = self.op("Cos", N, G)
        coset = self.op("EqClass", relation, unit)
        group, subgroup = self.begin_qg("CS7")
        monoid = self.group(16, group)
        unit_in = self.algebra(13, monoid)
        equivalence = self.qg("CS3", group, subgroup)
        set_class = self.quote("EC1", equivalence, unit_in, R=relation, X=self.op("Car", G), x=unit)
        set_subgroup = self.group("SG7", subgroup, S=N)
        membership = self.qg("CS5", group, subgroup, unit_in, x=unit, y=z)

        def forward(hit):
            def use(witness):
                mn = self.left(witness)
                in_carrier = self.group("SG6", subgroup, mn, S=N, x=n)
                equal = self.trans(self.right(witness), self.algebra(14, monoid, in_carrier, x=n))
                return self.replace(self.sym(equal), mn, lambda term: self.member(term, N))

            return self.using_witness(self.iff_out(membership, hit), "n", use)

        def backward(hit):
            in_carrier = self.group("SG6", subgroup, hit, S=N, x=z)
            equal = self.sym(self.algebra(14, monoid, in_carrier, x=z))
            _, exists = self.parts(self.tokens(membership))
            return self.iff_out(membership, self.ei(self.pair(hit, equal), "n", self.opened(exists, "n"), z), True)

        self.equal_by_membership(coset, N, set_class, set_subgroup, z, forward, backward)
        self.finish_qg("CS7")


    def seed_coset_congruence(self):
        G, N, x, y, z, w = map(self.atom, ("G", "N", "x", "y", "z", "w"))
        carrier, opr = self.op("Car", G), self.op("Opr", G)
        relation = self.op("Cos", N, G)

        def mul(a, b):
            return self.multiply(G, a, b)

        def inv(a):
            return self.inverse(G, a)

        group, normal = self.begin_qg("CS4")
        monoid, semigroup, set_carrier = self.group_sets(group, G)
        subgroup = self.group("NS1", normal)
        equivalence = self.qg("CS3", group, subgroup)
        op_map = self.algebra(6, semigroup)
        mx, my, mz, mw = (self.assume(self.member(t, carrier)) for t in (x, y, z, w))
        xy = self.assume(self.member(self.ordered(x, y), relation))
        zw = self.assume(self.member(self.ordered(z, w), relation))
        n, other = mul(inv(x), y), mul(inv(z), w)
        in_n = self.iff_out(self.qg("CS2", set_carrier, mx, my), xy)
        in_other = self.iff_out(self.qg("CS2", set_carrier, mz, mw, x=z, y=w), zw)
        mix, miz = self.group(19, group, mx, g=x), self.group(19, group, mz, g=z)
        conjugate = self.group("NS2", normal, miz, in_n, g=inv(z), n=n)
        conjugate = self.replace(self.group(22, group, mz, g=z), conjugate,
                                 lambda t: self.member(mul(mul(inv(z), n), t), N))
        inside = self.group("SG3", subgroup, conjugate, in_other, S=N,
                            x=mul(mul(inv(z), n), z), y=other)

        def closed(a, b, ma, mb):
            return self.algebra(7, semigroup, ma, mb, x=a, y=b)

        def assoc(a, b, c, ma, mb, mc):
            return self.algebra(8, semigroup, ma, mb, mc, x=a, y=b, z=c)

        mxz = closed(x, z, mx, mz)
        myw = closed(y, w, my, mw)
        m_left = closed(inv(z), inv(x), miz, mix)
        m_other = closed(inv(z), w, miz, mw)
        m_n = closed(inv(x), y, mix, my)
        m_conj_base = closed(inv(z), n, miz, m_n)
        simplified_left = self.chain(
            self.congruence(self.group(23, group, mx, mz, g=x, h=z), lambda t: mul(t, mul(y, w))),
            self.sym(assoc(mul(inv(z), inv(x)), y, w, m_left, my, mw)),
            self.congruence(assoc(inv(z), inv(x), y, miz, mix, my), lambda t: mul(t, w)),
        )
        simplified_right = self.chain(
            assoc(mul(inv(z), n), z, other, m_conj_base, mz, m_other),
            self.congruence(self.sym(assoc(z, inv(z), w, mz, miz, mw)), lambda t: mul(mul(inv(z), n), t)),
            self.congruence(self.group(20, group, mz, g=z), lambda t: mul(mul(inv(z), n), mul(t, w))),
            self.congruence(self.algebra(14, monoid, mw, x=w), lambda t: mul(mul(inv(z), n), t)),
        )
        inside = self.replace(self.trans(simplified_right, self.sym(simplified_left)), inside,
                              lambda term: self.member(term, N))
        hit = self.iff_out(self.qg("CS2", set_carrier, mxz, myw, x=mul(x, z), y=mul(y, w)), inside, True)
        xx_graph, yy_graph = self.definition("op", G, x, z), self.definition("op", G, y, w)
        hit = self.replace(xx_graph, hit, lambda t: self.member(self.ordered(t, mul(y, w)), relation))
        hit = self.replace(yy_graph, hit, lambda t: self.member(self.ordered(self.ev(opr, self.ordered(x, z)), t),
                                                                relation))
        compatible = self.close_all((mx, my, mz, mw, xy, zw), hit, ("x", "y", "z", "w"))
        self.quote("CG4", equivalence, op_map, compatible, X=carrier, R=relation, f=opr)
        self.finish_qg("CS4")

    def seed_quotient_projections(self):
        G, N, x, y, c = map(self.atom, ("G", "N", "x", "y", "c"))
        carrier, opr = self.op("Car", G), self.op("Opr", G)
        relation, group_quotient = self.op("Cos", N, G), self.op("QuotGroup", G, N)
        quotient, quotient_op = self.op("Quot", carrier, relation), self.op("QuotOp", opr, carrier, relation)
        for key, number, operation in (("QG1", 1, "Car"), ("QG2", 2, "Opr")):
            group, normal = self.begin_qg(key)
            congruent = self.qg("CS4", group, normal)
            equiv = self.quote("CG1", congruent, R=relation, f=opr, X=carrier)
            set_quotient = self.quote("QT1", equiv, X=carrier, R=relation)
            op_is_map = self.quote("QO1", congruent, R=relation, f=opr, X=carrier)
            map_body = self.iff_out(self.definition("IsMap", quotient_op, self.square(quotient), quotient), op_is_map)
            relation_body = self.iff_out(self.definition("IsRelation", quotient_op, self.square(quotient), quotient),
                                         self.left(map_body))
            set_op = self.left(relation_body)
            projection = self.algebra(number, set_quotient, set_op, X=quotient, m=quotient_op)
            projected = quotient if number == 1 else quotient_op
            self.replace(self.sym(self.definition("QuotGroup", G, N)), projection,
                         lambda term: self.eq(self.op(operation, term), projected))
            self.finish_qg(key)

        group, normal = self.begin_qg("QG3")
        equivalence = self.qg("CS3", group, self.group("NS1", normal))
        members = self.quote("QT2", equivalence, R=relation, X=carrier)
        _, exists = self.parts(self.tokens(members))
        self.replace(self.sym(self.qg("QG1", group, normal)), members,
                     lambda term: self.iff(self.member(c, term), exists))
        self.finish_qg("QG3")

        group, normal, mx, my = self.begin_qg("QG4")
        coset_x, coset_y = self.op("EqClass", relation, x), self.op("EqClass", relation, y)
        pair = self.ordered(coset_x, coset_y)
        definition = self.definition("op", group_quotient, coset_x, coset_y)
        op_graph = self.congruence(self.qg("QG2", group, normal), lambda term: self.ev(term, pair))
        value = self.quote("QO2", self.qg("CS4", group, normal), mx, my, X=carrier, R=relation, f=opr)
        original = self.congruence(self.sym(self.definition("op", G, x, y)),
                                   lambda term: self.op("EqClass", relation, term))
        self.chain(definition, op_graph, value, original)
        self.finish_qg("QG4")


    def with_representative(self, group, normal, membership, element, variable, prove):
        G, N = map(self.atom, ("G", "N"))
        relation = self.op("Cos", N, G)
        x = self.atom(variable)
        exists = self.iff_out(self.qg("QG3", group, normal, c=element), membership)
        return self.using_witness(exists, variable, lambda fact: prove(
            x, self.left(fact), self.right(fact), self.op("EqClass", relation, x),
        ))

    def class_member(self, group, normal, x, mx):
        G, N = map(self.atom, ("G", "N"))
        carrier = self.op("Car", G)
        relation = self.op("Cos", N, G)
        equivalence = self.qg("CS3", group, self.group("NS1", normal))
        member = self.quote("QT3", equivalence, mx, R=relation, X=carrier, x=x)
        return self.replace(self.sym(self.qg("QG1", group, normal)), member,
                            lambda term: self.member(self.op("EqClass", relation, x), term))

    def seed_quotient_group_laws(self):
        G, N, x, c, d, w = map(self.atom, ("G", "N", "x", "c", "d", "w"))
        source, quotient = self.op("Car", G), self.op("QuotGroup", G, N)
        relation, opr = self.op("Cos", N, G), self.op("Opr", G)
        carrier = self.op("Car", quotient)
        unit = self.op("unit", G)

        def cls(value):
            return self.op("EqClass", relation, value)

        def mul(structure, a, b):
            return self.multiply(structure, a, b)

        group, normal = self.begin_qg("QGa")
        _, semigroup, _ = self.group_sets(group, G)
        congruent = self.qg("CS4", group, normal)
        eqrel = self.quote("CG1", congruent, X=source, f=opr, R=relation)
        carrier_eq, opr_eq = self.qg("QG1", group, normal), self.qg("QG2", group, normal)
        set_carrier = self.replace(self.sym(carrier_eq), self.quote("QT1", eqrel, R=relation, X=source), self.isset)
        graph_map = self.quote("QO1", congruent, X=source, f=opr, R=relation)
        graph_map = self.replace(self.sym(opr_eq), graph_map,
                                 lambda term: self.op("IsMap", term, self.square(self.op("Quot", source, relation)),
                                                      self.op("Quot", source, relation)))
        graph_map = self.replace(self.sym(carrier_eq), graph_map,
                                 lambda term: self.op("IsMap", self.op("Opr", quotient), self.square(term), term))
        mc, md, mw = (self.assume(self.member(t, carrier)) for t in (c, d, w))

        def associativity(a, ma, c_eq, ca, b, mb, d_eq, cb, t, mt, w_eq, ct):
            ab, bt = mul(G, a, b), mul(G, b, t)
            mab = self.algebra(7, semigroup, ma, mb, x=a, y=b)
            mbt = self.algebra(7, semigroup, mb, mt, x=b, y=t)
            left = self.chain(
                self.congruence(self.qg("QG4", group, normal, ma, mb, x=a, y=b),
                                lambda val: mul(quotient, val, ct)),
                self.qg("QG4", group, normal, mab, mt, x=ab, y=t),
            )
            right = self.chain(
                self.congruence(self.qg("QG4", group, normal, mb, mt, x=b, y=t),
                                lambda val: mul(quotient, ca, val)),
                self.qg("QG4", group, normal, ma, mbt, x=a, y=bt),
            )
            equal = self.chain(left, self.congruence(self.algebra(8, semigroup, ma, mb, mt, x=a, y=b, z=t), cls),
                               self.sym(right))
            equal = self.replace(self.sym(c_eq), equal, lambda val: self.eq(
                mul(quotient, mul(quotient, val, cb), ct), mul(quotient, val, mul(quotient, cb, ct))))
            equal = self.replace(self.sym(d_eq), equal, lambda val: self.eq(
                mul(quotient, mul(quotient, c, val), ct), mul(quotient, c, mul(quotient, val, ct))))
            return self.replace(self.sym(w_eq), equal, lambda val: self.eq(
                mul(quotient, mul(quotient, c, d), val), mul(quotient, c, mul(quotient, d, val))))

        equal = self.with_representative(group, normal, mc, c, "x", lambda *a: self.with_representative(
            group, normal, md, d, "y", lambda *b: self.with_representative(
                group, normal, mw, w, "z", lambda *t: associativity(*a, *b, *t),
            ),
        ))
        law = self.close_all((mc, md, mw), equal, ("c", "d", "w"))
        self.algebra(9, set_carrier, graph_map, law, G=quotient)
        self.finish_qg("QGa")

        for key, number in (("QGb", 17), ("QG6", 16)):
            group, normal = self.begin_qg(key)
            monoid = self.group(16, group)
            semigroup = self.qg("QGa", group, normal)
            me = self.algebra(13, monoid)
            me_class = self.class_member(group, normal, unit, me)
            mc = self.assume(self.member(c, carrier))

            def identities(t, mt, equal, ct):
                left = self.chain(self.qg("QG4", group, normal, me, mt, x=unit, y=t),
                                  self.congruence(self.algebra(14, monoid, mt, x=t), cls))
                right = self.chain(self.qg("QG4", group, normal, mt, me, x=t, y=unit),
                                   self.congruence(self.algebra(15, monoid, mt, x=t), cls))
                return self.replace(self.sym(equal), self.pair(left, right), lambda val: self.conj(
                    self.eq(mul(quotient, cls(unit), val), val), self.eq(mul(quotient, val, cls(unit)), val)))

            law = self.close_all((mc,), self.with_representative(group, normal, mc, c, "x", identities), ("c",))
            self.algebra(number, semigroup, me_class, law, G=quotient, u=cls(unit))
            self.finish_qg(key)

        group, normal, mx = self.begin_qg("QGc")
        ix = self.inverse(G, x)
        mix = self.group(19, group, mx, g=x)
        mem = self.class_member(group, normal, ix, mix)
        unit_eq = self.sym(self.qg("QG6", group, normal))
        right = self.chain(self.qg("QG4", group, normal, mx, mix, y=ix),
                           self.congruence(self.group(20, group, mx, g=x), cls), unit_eq)
        left = self.chain(self.qg("QG4", group, normal, mix, mx, x=ix, y=x),
                          self.congruence(self.group(21, group, mx, g=x), cls), unit_eq)
        self.pair(mem, self.pair(right, left))
        self.finish_qg("QGc")

        group, normal, mx = self.begin_qg("QG7")
        mem = self.class_member(group, normal, x, mx)
        facts = self.qg("QGc", group, normal, mx)
        self.group(5, self.qg("QGb", group, normal), mem, self.left(facts),
                   self.left(self.right(facts)), self.right(self.right(facts)),
                   S=quotient, g=cls(x), h=cls(self.inverse(G, x)))
        self.finish_qg("QG7")

        group, normal = self.begin_qg("QG5")
        mc = self.assume(self.member(c, carrier))

        def invertible(t, mt, equal, ct):
            facts = self.qg("QGc", group, normal, mt, x=t)
            member = self.replace(equal, mc, lambda val: self.member(val, carrier))
            inv = self.group(3, member, self.left(facts), self.left(self.right(facts)), self.right(self.right(facts)),
                             S=quotient, g=ct, h=cls(self.inverse(G, t)))
            return self.replace(self.sym(equal), inv, lambda val: self.op("IsInvertible", quotient, val))

        law = self.close_all((mc,), self.with_representative(group, normal, mc, c, "x", invertible), ("c",))
        self.group("invertible_intro", self.qg("QGb", group, normal), law, G=quotient)
        self.finish_qg("QG5")


    def seed_quotient_projection(self):
        G, N, x, y, z = map(self.atom, ("G", "N", "x", "y", "z"))
        source, quotient = self.op("Car", G), self.op("QuotGroup", G, N)
        carrier = self.op("Car", quotient)
        relation, unit = self.op("Cos", N, G), self.op("unit", G)
        projection = self.op("QuotMap", source, relation)
        kernel = self.op("Ker", projection, G, quotient)

        def cls(t):
            return self.op("EqClass", relation, t)

        group, normal = self.begin_qg("PJ1")
        monoid, semigroup, _ = self.group_sets(group, G)
        equiv = self.qg("CS3", group, self.group("NS1", normal))
        projected = self.quote("PR1", equiv, R=relation, X=source)
        projected = self.replace(self.sym(self.qg("QG1", group, normal)), projected,
                                 lambda term: self.op("IsMap", projection, source, term))
        unit_value = self.trans(self.quote("PR2", equiv, self.algebra(13, monoid), X=source, R=relation, x=unit),
                                self.sym(self.qg("QG6", group, normal)))

        def respects(mx, my):
            xy = self.multiply(G, x, y)
            mxy = self.algebra(7, semigroup, mx, my)
            first = self.quote("PR2", equiv, mx, X=source, R=relation)
            second = self.quote("PR2", equiv, my, X=source, R=relation, x=y)
            return self.chain(
                self.quote("PR2", equiv, mxy, X=source, R=relation, x=xy),
                self.sym(self.qg("QG4", group, normal, mx, my)),
                self.congruence(self.sym(first), lambda t: self.multiply(quotient, t, cls(y))),
                self.congruence(self.sym(second), lambda t: self.multiply(quotient, self.ev(projection, x), t)),
            )

        self.group("H4", projected, unit_value, self.on_product(source, respects), f=projection, H=quotient)
        self.finish_qg("PJ1")

        group, normal = self.begin_qg("PJ2")
        equiv = self.qg("CS3", group, self.group("NS1", normal))
        onto = self.quote("PR3", equiv, X=source, R=relation)
        self.replace(self.sym(self.qg("QG1", group, normal)), onto,
                     lambda term: self.op("IsSurjection", projection, source, term))
        self.finish_qg("PJ2")

        group, normal = self.begin_qg("PJ3")
        monoid, _, set_source = self.group_sets(group, G)
        subgroup = self.group("NS1", normal)
        equiv = self.qg("CS3", group, subgroup)
        set_kernel = self.group("K0", set_source, f=projection, H=quotient)
        set_subgroup = self.group("SG7", subgroup, S=N)
        kernel_hit = self.group("K1", set_source, f=projection, H=quotient, x=z)
        quotient_unit = self.qg("QG6", group, normal)
        unit_member = self.algebra(13, monoid)
        unit_class = self.qg("CS7", group, subgroup)

        def z_value(mz):
            return self.quote("PR2", equiv, mz, X=source, R=relation, x=z)

        def forward(hit):
            evidence = self.iff_out(kernel_hit, hit)
            equal = self.chain(self.sym(z_value(self.left(evidence))), self.right(evidence), quotient_unit)
            inside = self.quote("EC3", equiv, self.left(evidence), X=source, R=relation, x=z)
            inside_unit_class = self.replace(equal, inside, lambda t: self.member(z, t))
            return self.replace(unit_class, inside_unit_class, lambda t: self.member(z, t))

        def backward(hit):
            mz = self.group("SG6", subgroup, hit, x=z, S=N)
            inside = self.replace(self.sym(unit_class), hit, lambda t: self.member(z, t))
            pair = self.right(self.iff_out(self.quote("EC2", equiv, unit_member, X=source, R=relation, x=unit, y=z),
                                           inside))
            classes = self.iff_out(self.quote("EC5", equiv, unit_member, mz, X=source, R=relation, x=unit, y=z), pair, True)
            equal = self.chain(z_value(mz), self.sym(classes), self.sym(quotient_unit))
            return self.iff_out(kernel_hit, self.pair(mz, equal), True)

        self.equal_by_membership(kernel, N, set_kernel, set_subgroup, z, forward, backward)
        self.finish_qg("PJ3")

        group, normal = self.begin_qg("PJ4")
        self.ei(self.pair(self.qg("PJ1", group, normal), self.qg("PJ3", group, normal)),
                "f", self.opened(self.parse(self.quotient_groups["PJ4"][2]), "f"), projection)
        self.finish_qg("PJ4")

    def seed_quotient_examples(self):
        G, x, z = map(self.atom, ("G", "x", "z"))
        source, unit = self.op("Car", G), self.op("unit", G)
        quotient = self.op("QuotGroup", G, source)
        relation = self.op("Cos", source, G)
        carrier, one = self.op("Car", quotient), self.single(source)
        group, = self.begin_qg("QG8")
        monoid, semigroup, set_source = self.group_sets(group, G)
        normal = self.group("NS4", group)
        subgroup = self.group("NS1", normal, N=source)
        equiv = self.qg("CS3", group, subgroup, N=source)
        me = self.algebra(13, monoid)
        eq_car = self.qg("QG1", group, normal, N=source)
        set_car = self.replace(self.sym(eq_car), self.quote("QT1", equiv, X=source, R=relation), self.isset)
        singleton_hit = self.smem(set_source, z)
        unit_class = self.qg("CS7", group, subgroup, N=source)
        class_e = self.op("EqClass", relation, unit)
        e_in_quot = self.quote("QT3", equiv, me, X=source, R=relation, x=unit)
        e_in_car = self.replace(self.sym(eq_car), e_in_quot, lambda t: self.member(class_e, t))
        source_in_car = self.replace(unit_class, e_in_car, lambda t: self.member(t, carrier))
        q_member = self.qg("QG3", group, normal, N=source, c=z)

        def forward(hit):
            def use(witness):
                mx = self.left(witness)
                difference = self.algebra(7, semigroup, self.group(19, group, mx, g=x), me, x=self.inverse(G, x), y=unit)
                same = self.iff_out(self.qg("CS6", group, subgroup, mx, me, N=source, y=unit), difference, True)
                return self.iff_out(singleton_hit, self.chain(self.right(witness), same, unit_class), True)

            return self.using_witness(self.iff_out(q_member, hit), "x", use)

        def backward(hit):
            equal = self.iff_out(singleton_hit, hit)
            return self.replace(self.sym(equal), source_in_car, lambda t: self.member(t, carrier))

        self.equal_by_membership(carrier, one, set_car, self.set_single(source), z, forward, backward)
        self.finish_qg("QG8")

        group, = self.begin_qg("GI6")
        trivial = self.single(unit)
        quotient = self.op("QuotGroup", G, trivial)
        carrier = self.op("Car", quotient)
        projection = self.op("QuotMap", source, self.op("Cos", trivial, G))
        normal = self.group("NS5", group)
        quotient_group = self.qg("QG5", group, normal, N=trivial)
        hom = self.qg("PJ1", group, normal, N=trivial)
        surjection = self.qg("PJ2", group, normal, N=trivial)
        kernel = self.qg("PJ3", group, normal, N=trivial)
        injective_law = self.group("K8", group, quotient_group, hom, kernel, H=quotient, f=projection)
        map_fact = self.group("H1", hom, H=quotient, f=projection)
        injection = self.quote("IJ3", map_fact, injective_law, f=projection, X=source, Y=carrier)
        bijection = self.quote("BJ3", injection, surjection, f=projection, X=source, Y=carrier)
        self.qg("GI3", hom, bijection, f=projection, H=quotient)
        self.finish_qg("GI6")


    def seed_kernel_relation_equality(self):
        G, H, f, x, y, z = map(self.atom, ("G", "H", "f", "x", "y", "z"))
        source = self.op("Car", G)
        kernel = self.op("Ker", f, G, H)
        coset_rel = self.op("Cos", kernel, G)
        set_rel = self.op("KerRel", f, source)
        pair = self.ordered(x, y)
        a, b = self.ev(f, x), self.ev(f, y)
        ix, unit = self.inverse(G, x), self.op("unit", H)
        difference = self.multiply(G, ix, y)

        group, target, hom, mx, my = self.begin_qg("HGa")
        _, semigroup, set_source = self.group_sets(group, G)
        monoid_h = self.group(16, target, G=H)
        set_result = self.algebra(13, monoid_h, G=H)
        ma, mb = self.group("H5", hom, mx), self.group("H5", hom, my, x=y)
        mix = self.group(19, group, mx, g=x)
        m_difference = self.algebra(7, semigroup, mix, my, x=ix)
        value = self.chain(
            self.group("H3", hom, mix, my, x=ix),
            self.congruence(self.group("H7", group, target, hom, mx, g=x), lambda t: self.multiply(H, t, b)),
        )
        equation = self.group(26, target, ma, mb, set_result, G=H, g=a, h=b, x=unit)
        unit_law = self.algebra(15, monoid_h, ma, G=H, x=a)
        ker_member = self.group("K1", set_source, x=difference)
        cos_member = self.qg("CS2", set_source, mx, my, N=kernel)
        set_member = self.quote("KR2", set_source, mx, my, X=source)

        def forward(hit):
            inside = self.iff_out(cos_member, hit)
            result = self.right(self.iff_out(ker_member, inside))
            result = self.trans(self.sym(result), value)
            return self.iff_out(set_member, self.trans(self.sym(unit_law), self.iff_out(equation, result, True)), True)

        def backward(hit):
            equal = self.iff_out(set_member, hit)
            result = self.iff_out(equation, self.trans(unit_law, equal))
            equal_unit = self.trans(value, self.sym(result))
            inside = self.iff_out(ker_member, self.pair(m_difference, equal_unit), True)
            return self.iff_out(cos_member, inside, True)

        self.iff_in(self.by_assumption(self.member(pair, coset_rel), forward),
                    self.by_assumption(self.member(pair, set_rel), backward))
        self.finish_qg("HGa")

        group, target, hom = self.begin_qg("HG1")
        _, _, set_source = self.group_sets(group, G)
        rel_1 = self.qg("CSa", set_source, N=kernel)
        rel_2 = self.quote("KRa", set_source, X=source)
        set_1 = self.qg("CS1", set_source, N=kernel)
        set_2 = self.left(self.predicate_body(rel_2))

        def bridge(hit, rel, dest, backwards):
            represented = self.mp(self.ui(self.named(12, set_source, set_source, rel, X=source, Y=source,
                                                      R=set_rel if backwards else coset_rel), z), hit)

            def coordinates(fact):
                mx = self.left(fact)
                my, equal = self.left(self.right(fact)), self.right(self.right(fact))
                original = self.replace(equal, hit, lambda t: self.member(t, set_rel if backwards else coset_rel))
                transferred = self.iff_out(self.qg("HGa", group, target, hom, mx, my), original, backwards)
                return self.replace(self.sym(equal), transferred, lambda t: self.member(t, dest))

            return self.using_witness(represented, "x", lambda inner: self.using_witness(inner, "y", coordinates))

        self.equal_by_membership(coset_rel, set_rel, set_1, set_2, z,
                                 lambda hit: bridge(hit, rel_1, set_rel, False),
                                 lambda hit: bridge(hit, rel_2, coset_rel, True))
        self.finish_qg("HG1")

    def seed_factor_isomorphism(self):
        G, H, f, g, u, x, y, c, d = map(self.atom, ("G", "H", "f", "g", "u", "x", "y", "c", "d"))
        source, target = self.op("Car", G), self.op("Car", H)
        kernel = self.op("Ker", f, G, H)
        rel = self.op("Cos", kernel, G)
        quotient = self.op("QuotGroup", G, kernel)
        carrier = self.op("Car", quotient)

        def factor_at(graph, a):
            return self.eq(self.ev(graph, self.op("EqClass", rel, a)), self.ev(f, a))

        def factoring(graph):
            return self.all("x", self.imp(self.member(x, source), factor_at(graph, x)))

        def isomorphism_result(graph):
            return self.conj(self.op("IsGroupIso", graph, quotient, H), factoring(graph))

        def bijection_result(graph):
            return self.conj(self.op("IsBijection", graph, carrier, target), factoring(graph))

        source_group, target_group, hom, bijection, factors = self.begin_qg("HGb")
        _, semigroup, _ = self.group_sets(source_group, G)
        normal = self.group("K6", source_group, target_group, hom)
        quotient_group = self.qg("QG5", source_group, normal, N=kernel)
        injection = self.quote("BJ1", bijection, f=g, X=carrier, Y=target)
        graph = self.quote("IJ1", injection, f=g, X=carrier, Y=target)

        def respects(mc, md):
            def prove(mx, c_eq, my, d_eq):
                xy = self.multiply(G, x, y)
                ax, ay = self.op("EqClass", rel, x), self.op("EqClass", rel, y)
                mxy = self.algebra(7, semigroup, mx, my)
                left = self.chain(
                    self.congruence(self.qg("QG4", source_group, normal, mx, my, N=kernel),
                                    lambda t: self.ev(g, t)),
                    self.mp(self.ui(factors, xy), mxy),
                    self.group("H3", hom, mx, my),
                    self.congruence(self.sym(self.mp(self.ui(factors, x), mx)),
                                    lambda t: self.multiply(H, t, self.ev(f, y))),
                    self.congruence(self.sym(self.mp(self.ui(factors, y), my)),
                                    lambda t: self.multiply(H, self.ev(g, ax), t)),
                )
                left = self.replace(self.sym(c_eq), left, lambda t: self.eq(
                    self.ev(g, self.multiply(quotient, t, ay)), self.multiply(H, self.ev(g, t), self.ev(g, ay))))
                return self.replace(self.sym(d_eq), left, lambda t: self.eq(
                    self.ev(g, self.multiply(quotient, c, t)), self.multiply(H, self.ev(g, c), self.ev(g, t))))

            exists_c = self.iff_out(self.qg("QG3", source_group, normal, N=kernel, c=c), mc)
            exists_d = self.iff_out(self.qg("QG3", source_group, normal, N=kernel, c=d), md)
            return self.using_witness(exists_c, "x", lambda first: self.using_witness(
                exists_d, "y", lambda second: prove(self.left(first), self.right(first),
                                                    self.left(second), self.right(second)),
            ))

        mc, md = self.assume(self.member(c, carrier)), self.assume(self.member(d, carrier))
        operation = self.close_all((mc, md), respects(mc, md), ("c", "d"))
        structure = self.group("H6", quotient_group, target_group, graph, operation, G=quotient, f=g)
        self.qg("GI3", structure, bijection, G=quotient, f=g)
        self.finish_qg("HGb")

        source_group, target_group, hom, onto = self.begin_qg("HG2")
        _, _, set_source = self.group_sets(source_group, G)
        _, _, set_target = self.group_sets(target_group, H)
        normal = self.group("K6", source_group, target_group, hom)
        image = self.quote("IM5", set_source, set_target, onto, X=source, Y=target)
        original = self.quote("HT1", set_source, set_target, self.group("H1", hom), X=source, Y=target)
        original = self.replace(self.sym(self.qg("HG1", source_group, target_group, hom)), original,
                                lambda t: self.quant("∃!", "g", self.conj(
                                    self.op("IsBijection", g, self.op("Quot", source, t), self.op("Image", f, source)),
                                    self.all("x", self.imp(self.member(x, source), self.eq(
                                        self.ev(g, self.op("EqClass", t, x)), self.ev(f, x)))),
                                )))
        original = self.replace(self.sym(self.qg("QG1", source_group, normal, N=kernel)), original,
                                lambda t: self.quant("∃!", "g", self.conj(
                                    self.op("IsBijection", g, t, self.op("Image", f, source)), factoring(g))))
        original = self.replace(image, original, lambda t: self.quant("∃!", "g", self.conj(
            self.op("IsBijection", g, carrier, t), factoring(g))))
        witnesses = self.cite("一意存在:存在", {"φ¹": (bijection_result(g), ("g",))}, args=(original,))

        def upgrade(hit):
            def unique_attempt(candidate):
                bijective = self.qg("GI2", self.left(candidate), f=u, G=quotient)
                bare_candidate = self.pair(bijective, self.right(candidate))
                return self.cite("一意存在:一意性", {"φ¹": (bijection_result(g), ("g",))},
                                 {"y": u, "t": g}, args=(original, bare_candidate, hit))

            factor = self.right(hit)
            iso = self.qg("HGb", source_group, target_group, hom, self.left(hit), factor)
            equal = self.gen(self.by_assumption(isomorphism_result(u), unique_attempt), "u")
            return self.cite("一意存在:導入", {"φ¹": (isomorphism_result(g), ("g",))},
                             {"t": g}, args=(self.pair(iso, factor), equal))

        self.using_witness(witnesses, "g", upgrade)
        self.finish_qg("HG2")


    def seed_restricted_graph(self):
        from dem.db.seeds.public_quotients_data import CONDITION_GRAPH

        G, S, x, y, z, c, q = map(self.atom, ("G", "S", "x", "y", "z", "c", "q"))
        domain = self.square(S)
        opr = self.op("Opr", G)
        restricted = self.op("Res", G, S)

        def value(term):
            return self.ev(opr, term)

        def mul(a, b):
            return self.multiply(G, a, b)

        group, subgroup = self.begin_qg("RSa")
        set_S = self.group("SG7", subgroup)
        set_domain = self.named(9, set_S, set_S, X=S, Y=S)
        definition = self.definition("Res", G, S)
        _, record = self.parts(self.tokens(definition))
        _, graph = self.parts(record)
        if graph[0].symbol_id != self.symbols["{|}"].id:
            raise ValidationError("Expected a comprehension for the restricted operation graph")
        body = self.opened(graph, "q")
        # Express the same graph by its value on a pair in the restricted domain.
        condition_graph = self.parse(CONDITION_GRAPH.replace("φ²(x, y)", "y = ev(Opr(G), x)")
                                                     .replace("x ∈ X", "x ∈ S × S").replace("y ∈ Y", "y ∈ S"))
        condition_body = self.opened(condition_graph, "q")
        forward_x = self.opened(body, "x")
        condition_x = self.opened(condition_body, "c")
        pairs = self.named(10, set_S, set_S, X=S, Y=S)

        def forward(hit):
            def use(witness):
                mx = self.left(witness)
                my, equal = self.left(self.right(witness)), self.right(self.right(witness))
                coordinates = self.ordered(x, y)
                in_domain = self.pair_in_square(set_S, S, mx, my, x, y)
                in_range = self.group("SG3", subgroup, mx, my)
                op_def = self.definition("op", G, x, y)
                facts = self.conjoin(in_domain, in_range, op_def, equal)
                expected_z = self.conj(
                    self.member(coordinates, domain), self.conj(self.member(z, S), self.conj(
                        self.eq(z, value(coordinates)), self.eq(q, self.ordered(coordinates, z)))))
                witnessed = self.ei(facts, "z", expected_z, mul(x, y))
                return self.ei(witnessed, "c", condition_x, coordinates)

            return self.using_witness(hit, "x", lambda first: self.using_witness(first, "y", use))

        def reverse(hit):
            def use(witness):
                in_domain = self.left(witness)
                value_eq = self.left(self.right(self.right(witness)))
                q_eq = self.right(self.right(self.right(witness)))
                coordinates = self.iff_out(self.ui(pairs, c), in_domain)

                def convert(pair_facts):
                    mx = self.left(pair_facts)
                    my, pair_eq = self.left(self.right(pair_facts)), self.right(self.right(pair_facts))
                    pair = self.ordered(x, y)
                    formula = self.trans(value_eq, self.congruence(pair_eq, value))
                    formula = self.trans(formula, self.sym(self.definition("op", G, x, y)))
                    equality = self.chain(q_eq, self.congruence(pair_eq, lambda t: self.ordered(t, z)),
                                          self.congruence(formula, lambda t: self.ordered(pair, t)))
                    fact = self.conjoin(mx, my, equality)
                    return self.ei(self.ei(fact, "y", self.opened(forward_x, "y"), y), "x", forward_x, x)

                return self.using_witness(coordinates, "x", lambda first: self.using_witness(first, "y", convert))

            return self.using_witness(hit, "c", lambda first: self.using_witness(first, "z", use))

        pointwise = self.gen(self.iff_in(self.by_assumption(body, forward),
                                        self.by_assumption(condition_body, reverse)), "q")
        self.mp(self.ax("ZF内包項外延性公理図式", {
            "φ¹": (body, ("q",)), "ψ¹": (condition_body, ("q",)),
        }), pointwise)
        self.finish_qg("RSa")

        group, subgroup = self.begin_qg("RSb")
        set_S = self.group("SG7", subgroup)
        set_domain = self.named(9, set_S, set_S, X=S, Y=S)
        mc = self.assume(self.member(c, domain))
        coordinates = self.iff_out(self.ui(self.named(10, set_S, set_S, X=S, Y=S), c), mc)

        def value_member(witness):
            mx = self.left(witness)
            my, c_eq = self.left(self.right(witness)), self.right(self.right(witness))
            inside = self.group("SG3", subgroup, mx, my)
            equal = self.chain(self.definition("op", G, x, y), self.congruence(self.sym(c_eq), value))
            return self.replace(equal, inside, lambda t: self.member(t, S))

        in_S = self.using_witness(coordinates, "x", lambda inner: self.using_witness(inner, "y", value_member))

        def has_value(term):
            return self.conj(self.member(term, S), self.eq(term, value(c)))

        candidate = self.assume(has_value(z))
        unique = self.gen(self.close(candidate, self.right(candidate)), "z")
        exactly_one = self.cite("一意存在:導入", {"φ¹": (has_value(z), ("z",))}, {"t": value(c)},
                                args=(self.pair(in_S, self.refl(value(c))), unique))
        total = self.gen(self.close(mc, exactly_one), "c")
        condition = self.eq(y, value(c))
        map_fact = self.condition_map("MP1", condition, domain, S, set_domain, set_S, total)
        equality = self.qg("RSa", group, subgroup)
        self.replace(self.sym(equality), map_fact, lambda t: self.op("IsMap", t, domain, S))
        self.finish_qg("RSb")

        for key, number, projection in (("RS1", 1, "Car"), ("RSc", 2, "Opr")):
            group, subgroup = self.begin_qg(key)
            set_S = self.group("SG7", subgroup)
            map_fact = self.qg("RSb", group, subgroup)
            set_graph = self.left(self.predicate_body(self.left(self.predicate_body(map_fact))))
            equal = self.algebra(number, set_S, set_graph, X=S, m=graph)
            result = S if number == 1 else graph
            self.replace(self.sym(self.definition("Res", G, S)), equal,
                         lambda t: self.eq(self.op(projection, t), result))
            self.finish_qg(key)

        group, subgroup, mx, my = self.begin_qg("RS2")
        set_S = self.group("SG7", subgroup)
        set_domain = self.named(9, set_S, set_S, X=S, Y=S)
        pair = self.ordered(x, y)
        domain_in = self.pair_in_square(set_S, S, mx, my, x, y)
        range_in = self.group("SG3", subgroup, mx, my)
        predicate = self.eq(y, value(c))
        original = self.definition("op", G, x, y)
        map_fact = self.qg("RSb", group, subgroup)
        graph_member = self.condition_map("MPb", predicate, domain, S, set_domain, set_S, domain_in, range_in,
                                          x=pair, y=mul(x, y))
        pair_hit = self.iff_out(graph_member, original, True)
        pair_hit = self.replace(self.sym(self.qg("RSa", group, subgroup)), pair_hit,
                                lambda t: self.member(self.ordered(pair, mul(x, y)), t))
        evaluated = self.iff_out(self.named(35, set_domain, set_S, map_fact, domain_in, f=graph,
                                            X=domain, Y=S, x=pair, y=mul(x, y)),
                                 self.pair(range_in, pair_hit))
        self.chain(self.definition("op", restricted, x, y),
                   self.congruence(self.qg("RSc", group, subgroup), lambda t: self.ev(t, pair)), evaluated)
        self.finish_qg("RS2")


    def seed_restricted_group_laws(self):
        G, S, x, y, z = map(self.atom, ("G", "S", "x", "y", "z"))
        restricted = self.op("Res", G, S)
        carrier, opr = self.op("Car", restricted), self.op("Opr", restricted)
        unit = self.op("unit", G)

        def on_carrier(equal, evidence, element):
            return self.replace(equal, evidence, lambda t: self.member(element, t))

        group, subgroup = self.begin_qg("RSd")
        _, semigroup, _ = self.group_sets(group, G)
        set_S = self.group("SG7", subgroup)
        equal = self.qg("RS1", group, subgroup)
        set_carrier = self.replace(self.sym(equal), set_S, self.isset)
        map_fact = self.qg("RSb", group, subgroup)
        map_fact = self.replace(self.sym(self.qg("RSc", group, subgroup)), map_fact,
                                lambda t: self.op("IsMap", t, self.square(S), S))
        map_fact = self.replace(self.sym(equal), map_fact, lambda t: self.op("IsMap", opr, self.square(t), t))
        mx, my, mz = (self.assume(self.member(t, carrier)) for t in (x, y, z))
        sx, sy, sz = (on_carrier(equal, guard, t) for guard, t in zip((mx, my, mz), (x, y, z), strict=True))

        def nested(a, b, c, sa, sb, sc, on_left):
            inner = self.multiply(G, a, b)
            inner_set = self.group("SG3", subgroup, sa, sb, x=a, y=b)
            inner_eq = self.qg("RS2", group, subgroup, sa, sb, x=a, y=b)
            if on_left:
                congruent = self.congruence(inner_eq, lambda t: self.multiply(restricted, t, c))
                outside = self.qg("RS2", group, subgroup, inner_set, sc, x=inner, y=c)
            else:
                congruent = self.congruence(inner_eq, lambda t: self.multiply(restricted, c, t))
                outside = self.qg("RS2", group, subgroup, sc, inner_set, x=c, y=inner)
            return self.trans(congruent, outside)

        gx, gy, gz = (
            self.group("SG6", subgroup, guard, x=t) for guard, t in zip((sx, sy, sz), (x, y, z), strict=True)
        )
        assoc = self.chain(nested(x, y, z, sx, sy, sz, True), self.algebra(8, semigroup, gx, gy, gz),
                           self.sym(nested(y, z, x, sy, sz, sx, False)))
        self.algebra(9, set_carrier, map_fact, self.close_all((mx, my, mz), assoc, ("x", "y", "z")), G=restricted)
        self.finish_qg("RSd")

        for key, number in (("RSe", 17), ("RS4", 16)):
            group, subgroup = self.begin_qg(key)
            semigroup = self.qg("RSd", group, subgroup)
            monoid = self.group(16, group)
            equality = self.qg("RS1", group, subgroup)
            unit_S = self.group("SG2", subgroup)
            unit_member = on_carrier(self.sym(equality), unit_S, unit)
            mx = self.assume(self.member(x, carrier))
            sx = on_carrier(equality, mx, x)
            gx = self.group("SG6", subgroup, sx)
            left = self.trans(self.qg("RS2", group, subgroup, unit_S, sx, x=unit, y=x), self.algebra(14, monoid, gx))
            right = self.trans(self.qg("RS2", group, subgroup, sx, unit_S, y=unit), self.algebra(15, monoid, gx))
            laws = self.close_all((mx,), self.pair(left, right), ("x",))
            self.algebra(number, semigroup, unit_member, laws, G=restricted, u=unit)
            self.finish_qg(key)

        def inverse_evidence(group, subgroup, sx):
            ix = self.inverse(G, x)
            six = self.group("SG4", subgroup, sx)
            gx = self.group("SG6", subgroup, sx)
            eq_carrier = self.qg("RS1", group, subgroup)
            eq_unit = self.sym(self.qg("RS4", group, subgroup))
            right = self.chain(self.qg("RS2", group, subgroup, sx, six, y=ix), self.group(20, group, gx, g=x), eq_unit)
            left = self.chain(self.qg("RS2", group, subgroup, six, sx, x=ix, y=x), self.group(21, group, gx, g=x), eq_unit)
            return on_carrier(self.sym(eq_carrier), six, ix), right, left

        group, subgroup = self.begin_qg("RS3")
        mx = self.assume(self.member(x, carrier))
        sx = on_carrier(self.qg("RS1", group, subgroup), mx, x)
        candidate = self.group(3, mx, *inverse_evidence(group, subgroup, sx), S=restricted, g=x, h=self.inverse(G, x))
        self.group("invertible_intro", self.qg("RSe", group, subgroup),
                   self.close_all((mx,), candidate, ("x",)), G=restricted)
        self.finish_qg("RS3")

        group, subgroup, sx = self.begin_qg("RS5")
        member = on_carrier(self.sym(self.qg("RS1", group, subgroup)), sx, x)
        self.group(5, self.qg("RSe", group, subgroup), member, *inverse_evidence(group, subgroup, sx),
                   S=restricted, g=x, h=self.inverse(G, x))
        self.finish_qg("RS5")

    def seed_inclusion(self):
        G, S, x, y, q = map(self.atom, ("G", "S", "x", "y", "q"))
        original, restricted = self.op("Car", G), self.op("Res", G, S)
        carrier, identity = self.op("Car", restricted), self.op("id", S)
        group, subgroup = self.begin_qg("RSf")
        set_S = self.group("SG7", subgroup)
        _, _, set_original = self.group_sets(group, G)
        old_relation = self.named(45, set_S, X=S)
        represented = self.named(12, set_S, set_S, old_relation, X=S, Y=S, R=identity)

        def widen(hit):
            def use(witness):
                mx = self.left(witness)
                my, equal = self.left(self.right(witness)), self.right(self.right(witness))
                actual_y = self.group("SG6", subgroup, my, x=y)
                point = self.pair_in_cartesian((set_S, set_original), S, original, x, y, mx, actual_y)
                return self.replace(self.sym(equal), point, lambda t: self.member(t, self.op("×", S, original)))

            return self.using_witness(self.mp(self.ui(represented, q), hit), "x",
                                      lambda inner: self.using_witness(inner, "y", use))

        inclusion = self.subset_in(identity, self.op("×", S, original),
                                   self.close_all((), self.by_assumption(self.member(q, identity), widen), ("q",)))
        set_id = self.left(self.predicate_body(old_relation))
        relation = self.iff_out(self.definition("IsRelation", identity, S, original), self.pair(set_id, inclusion), True)

        def criterion(mx, my, value):
            point = self.ordered(x, value)
            prove = self.named(46, set_S, self.set_member(mx), self.set_member(my), X=S, y=value)
            target = self.eq(value, x)
            forward = self.by_assumption(self.member(point, identity), lambda hit: self.right(self.iff_out(prove, hit)))
            backward = self.by_assumption(target, lambda eq: self.iff_out(prove, self.pair(mx, eq), True))
            return self.iff_in(forward, backward)

        self.map_with_values(identity, S, original, relation, "x", x,
                             lambda mx: self.group("SG6", subgroup, mx), criterion)
        self.finish_qg("RSf")

        group, subgroup = self.begin_qg("RS6")
        set_S = self.group("SG7", subgroup)
        eq_carrier = self.qg("RS1", group, subgroup)
        identity_map = self.replace(self.sym(eq_carrier), self.qg("RSf", group, subgroup),
                                    lambda t: self.op("IsMap", identity, t, original))
        unit_eq = self.qg("RS4", group, subgroup)
        unit = self.op("unit", G)
        unit_member = self.group("SG2", subgroup)
        preserves_unit = self.trans(self.congruence(unit_eq, lambda t: self.ev(identity, t)),
                                    self.named(48, set_S, unit_member, X=S, x=unit))

        def respects(mx, my):
            sx = self.replace(eq_carrier, mx, lambda t: self.member(x, t))
            sy = self.replace(eq_carrier, my, lambda t: self.member(y, t))
            mul = self.multiply(G, x, y)
            m_mul = self.group("SG3", subgroup, sx, sy)
            return self.chain(
                self.congruence(self.qg("RS2", group, subgroup, sx, sy), lambda t: self.ev(identity, t)),
                self.named(48, set_S, m_mul, X=S, x=mul),
                self.congruence(self.sym(self.named(48, set_S, sx, X=S)), lambda t: self.multiply(G, t, y)),
                self.congruence(self.sym(self.named(48, set_S, sy, X=S, x=y)),
                                lambda t: self.multiply(G, self.ev(identity, x), t)),
            )

        self.group("H4", identity_map, preserves_unit, self.on_product(carrier, respects), G=restricted, H=G, f=identity)
        self.finish_qg("RS6")

    def seed_image_group(self):
        G, H, f, x, y, a, b = map(self.atom, ("G", "H", "f", "x", "y", "a", "b"))
        source, target = self.op("Car", G), self.op("Car", H)
        image = self.op("Image", f, source)
        unit_g, unit_h = self.op("unit", G), self.op("unit", H)
        group, target_group, hom = self.begin_qg("IG1")
        monoid, semigroup, set_source = self.group_sets(group, G)
        _, _, set_target = self.group_sets(target_group, H)
        is_map = self.group("H1", hom)
        sets = set_source, set_target, is_map
        set_image = self.quote("IM1", *sets, X=source, Y=target, a=source)
        subset = self.quote("IM3", *sets, X=source, Y=target, a=source)

        def image_test(term):
            return self.quote("IM2", *sets, X=source, Y=target, a=source, y=term)

        def in_image(value, source_value, membership, equal):
            criterion = image_test(value)
            _, exists = self.parts(self.tokens(criterion))
            evidence = self.conjoin(membership, membership, equal)
            return self.iff_out(criterion, self.ei(evidence, "v", self.opened(exists, "v"), source_value), True)

        unit_member = in_image(unit_h, unit_g, self.algebra(13, monoid), self.group("H2", hom))

        def close_under_multiplication(mx, my):
            def use(first, second):
                ma, mb = self.left(first), self.left(second)
                mul = self.multiply(G, a, b)
                member = self.algebra(7, semigroup, ma, mb, x=a, y=b)
                value = self.chain(
                    self.group("H3", hom, ma, mb, x=a, y=b),
                    self.congruence(self.right(self.right(first)), lambda t: self.multiply(H, t, self.ev(f, b))),
                    self.congruence(self.right(self.right(second)), lambda t: self.multiply(H, x, t)),
                )
                return in_image(self.multiply(H, x, y), mul, member, value)

            return self.using_witness(self.iff_out(image_test(x), mx), "a", lambda first: self.using_witness(
                self.iff_out(image_test(y), my), "b", lambda second: use(first, second)))

        def close_under_inversion(mx):
            def use(witness):
                ma = self.left(witness)
                inverse = self.inverse(G, a)
                member = self.group(19, group, ma, g=a)
                value = self.trans(self.group("H7", group, target_group, hom, ma, g=a),
                                   self.congruence(self.right(self.right(witness)), lambda t: self.inverse(H, t)))
                return in_image(self.inverse(H, x), inverse, member, value)

            return self.using_witness(self.iff_out(image_test(x), mx), "a", use)

        self.subgroup_closure(image, H, subset, set_image, unit_member, close_under_multiplication, close_under_inversion)
        self.finish_qg("IG1")

    def seed_general_factorization(self):
        G, H, f, g, x, y, z = map(self.atom, ("G", "H", "f", "g", "x", "y", "z"))
        source, target = self.op("Car", G), self.op("Car", H)
        image = self.op("Image", f, source)
        restricted = self.op("Res", H, image)
        carrier = self.op("Car", restricted)
        source_group, target_group, hom = self.begin_qg("HG3")
        _, _, set_source = self.group_sets(source_group, G)
        _, _, set_target = self.group_sets(target_group, H)
        image_subgroup = self.qg("IG1", source_group, target_group, hom)
        restriction_group = self.qg("RS3", target_group, image_subgroup, G=H, S=image)
        car_eq = self.qg("RS1", target_group, image_subgroup, G=H, S=image)
        unit_eq = self.qg("RS4", target_group, image_subgroup, G=H, S=image)
        original_map = self.group("H1", hom)
        onto = self.quote("IM4", set_source, set_target, original_map, X=source, Y=target)
        onto = self.replace(self.sym(car_eq), onto, lambda t: self.op("IsSurjection", f, source, t))
        restricted_map = self.quote("SJ1", onto, X=source, Y=carrier)
        set_image = self.quote("IM1", set_source, set_target, original_map, X=source, Y=target, a=source)
        set_restricted = self.replace(self.sym(car_eq), set_image, self.isset)

        def respects(mx, my):
            fx, fy = self.ev(f, x), self.ev(f, y)
            image_members = (
                self.replace(car_eq, self.left(self.named(34, set_source, set_restricted, restricted_map, member,
                                                          X=source, Y=carrier, x=t)),
                             lambda a: self.member(self.ev(f, t), a))
                for member, t in ((mx, x), (my, y))
            )
            equal = self.qg("RS2", target_group, image_subgroup, *image_members, G=H, S=image, x=fx, y=fy)
            return self.trans(self.group("H3", hom, mx, my), self.sym(equal))

        restricted_hom = self.group("H6", source_group, restriction_group, restricted_map,
                                    self.on_product(source, respects), H=restricted)
        original_kernel, new_kernel = self.op("Ker", f, G, H), self.op("Ker", f, G, restricted)
        original_test = self.group("K1", set_source, x=z)
        new_test = self.group("K1", set_source, H=restricted, x=z)

        def kernel_hits(test_a, test_b, equal):
            def transfer(hit):
                facts = self.iff_out(test_a, hit)
                return self.iff_out(test_b, self.pair(self.left(facts), self.trans(self.right(facts), equal)), True)
            return transfer

        kernel_eq = self.equal_by_membership(
            new_kernel, original_kernel, self.group("K0", set_source, H=restricted), self.group("K0", set_source), z,
            kernel_hits(new_test, original_test, unit_eq), kernel_hits(original_test, new_test, self.sym(unit_eq)),
        )
        theorem = self.qg("HG2", source_group, restriction_group, restricted_hom, onto, H=restricted)
        self.replace(kernel_eq, theorem, lambda t: self.quant("∃!", "g", self.conj(
            self.op("IsGroupIso", g, self.op("QuotGroup", G, t), restricted),
            self.all("x", self.imp(self.member(x, source), self.eq(
                self.ev(g, self.op("EqClass", self.op("Cos", t, G), x)), self.ev(f, x),
            ))))))
        self.finish_qg("HG3")
