"""Proofs for images, map properties, and the quotient by a kernel relation."""

from dem.db.seeds.public_quotients import QuotientProofs
from dem.db.seeds.public_quotients_data import MAP_PROPERTY_STATEMENTS
from dem.db.seeds.public_relations_data import STATEMENTS


class MapPropertyProofs(QuotientProofs):
    statements = QuotientProofs.statements | MAP_PROPERTY_STATEMENTS

    def seed(self):
        self.seed_map_rules()
        self.seed_bijection_identity()
        self.seed_map_compositions()
        self.seed_projection_surjectivity()
        self.seed_image_membership()
        self.seed_image_maps()
        self.seed_kernel_relation()
        self.seed_kernel_factor_properties()
        self.seed_set_homomorphism()

    def seed_map_rules(self):
        self.eliminate("IJ1", "L")
        self.eliminate("IJ2", "R", ("x", "y"))
        self.introduce("IJ3")
        self.eliminate("SJ1", "L")
        self.eliminate("SJ2", "R", ("y",))
        self.introduce("SJ3")
        self.eliminate("BJ1", "L")
        self.eliminate("BJ2", "R")
        self.introduce("BJ3")

    def seed_bijection_identity(self):
        X, x, y = map(self.atom, ("X", "x", "y"))
        identity = self.op("id", X)
        sx, = self.begin_quotient("BJ4")
        mf = self.named(47, sx)
        mx = self.assume(self.member(x, X))
        my = self.assume(self.member(y, X))
        value_x = self.named(48, sx, mx)
        equal_value = self.assume(self.eq(self.op("ev", identity, x), self.op("ev", identity, y)))
        equal = self.trans(self.sym(value_x), self.trans(equal_value, self.named(48, sx, my, x=y)))
        injective = self.close_all((mx, my, equal_value), equal, ("x", "y"))
        injection = self.quote("IJ3", mf, injective, f=identity, Y=X)

        witness = self.ei(self.pair(my, self.named(48, sx, my, x=y)), "x",
                          self.conj(self.member(x, X), self.eq(self.op("ev", identity, x), y)), y)
        surjective = self.close_all((my,), witness, ("y",))
        surjection = self.quote("SJ3", mf, surjective, f=identity, Y=X)
        self.quote("BJ3", injection, surjection, f=identity, Y=X)
        self.finish_quotient("BJ4")

    def seed_map_compositions(self):
        X, Y, Z, f, g, x, y, z, a, b = map(self.atom, ("X", "Y", "Z", "f", "g", "x", "y", "z", "a", "b"))
        composition = self.op("∘", g, f)

        def value(map_term, arg):
            return self.op("ev", map_term, arg)

        sx, sy, sz, inj_f, inj_g = self.begin_quotient("CO1")
        mf = self.quote("IJ1", inj_f)
        mg = self.quote("IJ1", inj_g, f=g, X=Y, Y=Z)
        map_composite = self.named(42, sx, sy, sz, mf, mg)
        mx = self.assume(self.member(x, X))
        my = self.assume(self.member(y, X))
        same = self.assume(self.eq(value(composition, x), value(composition, y)))
        value_x, value_y = self.named(43, sx, sy, sz, mf, mg, mx), self.named(43, sx, sy, sz, mf, mg, my, x=y)
        equal_results = self.trans(self.sym(value_x), self.trans(same, value_y))
        in_Y_x = self.left(self.named(34, sx, sy, mf, mx))
        in_Y_y = self.left(self.named(34, sx, sy, mf, my, x=y))
        agree_f = self.quote("IJ2", inj_g, in_Y_x, in_Y_y, equal_results,
                             f=g, X=Y, Y=Z, x=value(f, x), y=value(f, y))
        equal_args = self.quote("IJ2", inj_f, mx, my, agree_f)
        injective = self.close_all((mx, my, same), equal_args, ("x", "y"))
        self.quote("IJ3", map_composite, injective, f=composition, Y=Z)
        self.finish_quotient("CO1")

        sx, sy, sz, sur_f, sur_g = self.begin_quotient("CO2")
        mf = self.quote("SJ1", sur_f)
        mg = self.quote("SJ1", sur_g, f=g, X=Y, Y=Z)
        map_composite = self.named(42, sx, sy, sz, mf, mg)
        mz = self.assume(self.member(z, Z))
        g_reaches = self.quote("SJ2", sur_g, mz, f=g, X=Y, Y=Z, y=z)

        def reach_intermediate(witness):
            ma, g_equal = self.left(witness), self.right(witness)
            f_reaches = self.quote("SJ2", sur_f, ma, y=a)

            def reach_target(chosen):
                mb, f_equal = self.left(chosen), self.right(chosen)
                composite_value = self.named(43, sx, sy, sz, mf, mg, mb, x=b)
                relabeled = self.replace(f_equal, composite_value,
                                         lambda term: self.eq(value(composition, b), value(g, term)))
                result = self.pair(mb, self.trans(relabeled, g_equal))
                return self.ei(result, "x", self.conj(self.member(x, X), self.eq(value(composition, x), z)), b)

            return self.using_witness(f_reaches, "b", reach_target)

        reaches = self.using_witness(g_reaches, "a", reach_intermediate)
        surjective = self.close_all((mz,), reaches, ("z",))
        self.quote("SJ3", map_composite, surjective, f=composition, Y=Z)
        self.finish_quotient("CO2")

        sx, sy, sz, bij_f, bij_g = self.begin_quotient("CO3")
        inj_g = self.quote("BJ1", bij_g, f=g, X=Y, Y=Z)
        sur_g = self.quote("BJ2", bij_g, f=g, X=Y, Y=Z)
        injection = self.quote("CO1", sx, sy, sz, self.quote("BJ1", bij_f), inj_g)
        surjection = self.quote("CO2", sx, sy, sz, self.quote("BJ2", bij_f), sur_g)
        self.quote("BJ3", injection, surjection, f=composition, Y=Z)
        self.finish_quotient("CO3")

    def seed_projection_surjectivity(self):
        X, R, x, y = map(self.atom, ("X", "R", "x", "y"))
        quotient, graph = self.op("Quot", X, R), self.op("QuotMap", X, R)
        eqrel, = self.begin_quotient("PR3")
        my = self.assume(self.member(y, quotient))
        represented = self.iff_out(self.quote("QT2", eqrel, c=y), my)

        def find_original(witness):
            mx, equal = self.left(witness), self.right(witness)
            value = self.trans(self.quote("PR2", eqrel, mx), self.sym(equal))
            body = self.conj(self.member(x, X), self.eq(self.op("ev", graph, x), y))
            return self.ei(self.pair(mx, value), "x", body, x)

        surjective = self.close_all((my,), self.using_witness(represented, "x", find_original), ("y",))
        self.quote("SJ3", self.quote("PR1", eqrel), surjective, f=graph, Y=quotient)
        self.finish_quotient("PR3")

    def seed_image_membership(self):
        f, X, Y, a, x, y = map(self.atom, ("f", "X", "Y", "a", "x", "y"))
        image = self.op("Image", f, a)
        map_value = self.op("ev", f, x)

        def coordinate_rule(sx, sy, mf):
            subset = self.graph_subset(mf, f, X, Y)

            def coordinates(set_y, witness):
                member_a, pair = self.left(witness), self.right(witness)
                return self.pair_coordinates((sx, sy), subset, x, y, self.set_member(member_a), set_y, pair, X, Y)

            return coordinates

        sx, sy, mf = self.begin_quotient("IM1")
        definition = self.definition("Image", f, a)
        coordinates = coordinate_rule(sx, sy, mf)
        term_set = self.bounded_comprehension(
            "y", Y, sy, self.definition_predicate(definition, "y"),
            lambda fact: self.using_witness(self.right(fact), "x",
                                            lambda w: self.right(coordinates(self.left(fact), w))),
        )
        self.replace(self.sym(definition), term_set, self.isset)
        self.finish_quotient("IM1")

        sx, sy, mf = self.begin_quotient("IM2")
        coordinates = coordinate_rule(sx, sy, mf)
        criterion = self.defined_membership(self.definition("Image", f, a), "y", y, self.quote("IM1", sx, sy, mf))
        rhs = self.some("x", self.conj(self.member(x, X), self.conj(self.member(x, a), self.eq(map_value, y))))

        def forward(member):
            condition = self.right(self.iff_out(criterion, member))
            set_y = self.left(condition)

            def from_pair(witness):
                mx_and_my = coordinates(set_y, witness)
                mx = self.left(mx_and_my)
                value = self.iff_out(self.named(35, sx, sy, mf, mx),
                                     self.pair(self.right(mx_and_my), self.right(witness)))
                return self.ei(self.conjoin(mx, self.left(witness), value), "x", self.opened(rhs, "x"), x)

            return self.using_witness(self.right(condition), "x", from_pair)

        witness_formula = self.parts(self.parts(self.parts(self.tokens(criterion))[1])[1])[1]

        def reverse(condition):
            def from_value(witness):
                mx = self.left(witness)
                in_graph = self.iff_out(self.named(35, sx, sy, mf, mx), self.branch(witness, "RR"), True)
                set_y = self.set_member(self.left(in_graph))
                exists = self.ei(self.pair(self.branch(witness, "RL"), self.right(in_graph)), "x",
                                 self.opened(witness_formula, "x"), x)
                return self.iff_out(criterion, self.conjoin(self.element(set_y), set_y, exists), True)

            return self.using_witness(condition, "x", from_value)

        self.iff_in(self.by_assumption(self.member(y, image), forward), self.by_assumption(rhs, reverse))
        self.finish_quotient("IM2")

        sx, sy, mf = self.begin_quotient("IM3")
        criterion = self.quote("IM2", sx, sy, mf)
        belongs = self.assume(self.member(y, image))
        exists = self.iff_out(criterion, belongs)

        def value_in_Y(witness):
            result = self.left(self.named(34, sx, sy, mf, self.left(witness)))
            return self.replace(self.branch(witness, "RR"), result, lambda term: self.member(term, Y))

        pointwise = self.close_all((belongs,), self.using_witness(exists, "x", value_in_Y), ("y",))
        self.subset_in(image, Y, pointwise)
        self.finish_quotient("IM3")

    def seed_image_maps(self):
        f, X, Y, x, y, q, a, b = map(self.atom, ("f", "X", "Y", "x", "y", "q", "a", "b"))
        image = self.op("Image", f, X)
        value = self.op("ev", f, x)

        sx, sy, mf, mx = self.begin_quotient("IMa")
        rhs = self.some("a", self.conj(self.member(a, X),
                        self.conj(self.member(a, X), self.eq(self.op("ev", f, a), value))))
        witnessed = self.ei(self.conjoin(mx, mx, self.refl(value)), "a", self.opened(rhs, "a"), x)
        self.iff_out(self.quote("IM2", sx, sy, mf, a=X, y=value), witnessed, True)
        self.finish_quotient("IMa")

        sx, sy, mf = self.begin_quotient("IMb")
        si = self.quote("IM1", sx, sy, mf, a=X)
        cartesian = self.op("×", X, image)
        relation = self.named(16, mf)
        set_f = self.left(self.predicate_body(relation))
        member_q = self.assume(self.member(q, f))
        exists = self.mp(self.ui(self.named(12, sx, sy, relation, R=f), q), member_q)

        def to_image(witness):
            ma, mb, equal = self.left(witness), self.branch(witness, "RL"), self.branch(witness, "RR")
            in_pair = self.replace(equal, member_q, lambda term: self.member(term, f))
            value_a = self.op("ev", f, a)
            value_equals = self.iff_out(self.named(35, sx, sy, mf, ma, x=a, y=b), self.pair(mb, in_pair))
            image_b = self.replace(value_equals, self.quote("IMa", sx, sy, mf, ma, x=a),
                                   lambda term: self.member(term, image))
            pair_in = self.pair_in_cartesian((sx, si), X, image, a, b, ma, image_b)
            return self.replace(self.sym(equal), pair_in, lambda term: self.member(term, cartesian))

        member_cartesian = self.using_witness(exists, "a", lambda inner: self.using_witness(inner, "b", to_image))
        subset = self.subset_in(f, cartesian, self.close_all((member_q,), member_cartesian, ("q",)))
        self.iff_out(self.definition("IsRelation", f, X, image), self.pair(set_f, subset), True)
        self.finish_quotient("IMb")

        sx, sy, mf = self.begin_quotient("IM4")
        included = self.quote("IM3", sx, sy, mf, a=X)
        restricted_map = self.map_with_values(
            f, X, image, self.quote("IMb", sx, sy, mf), "x", value,
            lambda mx: self.quote("IMa", sx, sy, mf, mx),
            lambda mx, my, term: self.image_map_graph_criterion(sx, sy, mf, included, mx, my, x, term),
        )
        my = self.assume(self.member(y, image))
        recognized = self.iff_out(self.quote("IM2", sx, sy, mf, a=X), my)

        def exists_in_domain(witness):
            result = self.pair(self.left(witness), self.branch(witness, "RR"))
            return self.ei(result, "x", self.conj(self.member(x, X), self.eq(value, y)), x)

        reached = self.using_witness(recognized, "x", exists_in_domain)
        self.quote("SJ3", restricted_map, self.close_all((my,), reached, ("y",)), Y=image)
        self.finish_quotient("IM4")

        sx, sy, surjective = self.begin_quotient("IM5")
        mf = self.quote("SJ1", surjective)
        si = self.quote("IM1", sx, sy, mf, a=X)
        included = self.quote("IM3", sx, sy, mf, a=X)
        my = self.assume(self.member(y, Y))
        reached = self.quote("SJ2", surjective, my)

        def inside_image(witness):
            return self.replace(self.right(witness), self.quote("IMa", sx, sy, mf, self.left(witness)),
                                lambda term: self.member(term, image))

        includes = self.subset_in(Y, image, self.close_all((my,), self.using_witness(reached, "x", inside_image), ("y",)))
        self.named(7, si, sy, included, includes, a=image, b=Y)
        self.finish_quotient("IM5")

    def image_map_graph_criterion(self, sx, sy, mf, included, mx, member_image, x, y):
        f = self.atom("f")
        pair = self.member(self.ordered(x, y), f)
        valued = self.named(35, sx, sy, mf, mx, y=y)
        member_Y = self.subset_at(included, y, member_image)
        return self.iff_in(
            self.by_assumption(pair, lambda assumed: self.sym(self.iff_out(valued, self.pair(member_Y, assumed)))),
            self.by_assumption(self.eq(y, self.op("ev", f, x)),
                               lambda assumed: self.right(self.iff_out(valued, self.sym(assumed), True))),
        )

    def seed_kernel_relation(self):
        X, f, c, x, y, z = map(self.atom, ("X", "f", "c", "x", "y", "z"))
        kernel = self.op("KerRel", f, X)

        def value(term):
            return self.op("ev", f, term)

        condition = self.eq(value(c), value(y))
        sx, = self.begin_quotient("KRa")
        relation = self.condition_map("MPa", condition, X, X, sx, sx)
        self.replace(self.sym(self.definition("KerRel", f, X)), relation,
                     lambda term: self.op("IsRelation", term, X, X))
        self.finish_quotient("KRa")

        sx, mx, my = self.begin_quotient("KR2")
        membership = self.condition_map("MPb", condition, X, X, sx, sx, mx, my)
        self.replace(self.sym(self.definition("KerRel", f, X)), membership,
                     lambda term: self.iff(self.member(self.ordered(x, y), term), self.eq(value(x), value(y))))
        self.finish_quotient("KR2")

        sx, = self.begin_quotient("KR1")
        relation = self.quote("KRa", sx)
        mx = self.assume(self.member(x, X))
        my = self.assume(self.member(y, X))
        mz = self.assume(self.member(z, X))
        xx = self.quote("KR2", sx, mx, mx, y=x)
        reflexive = self.close_all((mx,), self.iff_out(xx, self.refl(value(x)), True), ("x",))
        xy_iff = self.quote("KR2", sx, mx, my)
        xy = self.assume(self.member(self.ordered(x, y), kernel))
        eq_xy = self.iff_out(xy_iff, xy)
        yx = self.iff_out(self.quote("KR2", sx, my, mx, x=y, y=x), self.sym(eq_xy), True)
        symmetric = self.close_all((mx, my, xy), yx, ("x", "y"))
        yz = self.assume(self.member(self.ordered(y, z), kernel))
        eq_yz = self.iff_out(self.quote("KR2", sx, my, mz, x=y, y=z), yz)
        xz = self.iff_out(self.quote("KR2", sx, mx, mz, y=z), self.trans(eq_xy, eq_yz), True)
        transitive = self.close_all((mx, my, mz, xy, yz), xz, ("x", "y", "z"))
        self.quote("ER6", sx, relation, reflexive, symmetric, transitive, R=kernel)
        self.finish_quotient("KR1")

    def seed_kernel_factor_properties(self):
        X, f, g, c, d, x, y = map(self.atom, ("X", "f", "g", "c", "d", "x", "y"))
        kernel = self.op("KerRel", f, X)
        quotient, image = self.op("Quot", X, kernel), self.op("Image", f, X)
        class_x = self.op("EqClass", kernel, x)

        def value(term, argument):
            return self.op("ev", term, argument)

        sx, sy, mf, mg, factors = self.begin_quotient("HTa")
        eqrel = self.quote("KR1", sx)
        mc = self.assume(self.member(c, quotient))
        md = self.assume(self.member(d, quotient))
        equals = self.assume(self.eq(value(g, c), value(g, d)))
        rep_c = self.iff_out(self.quote("QT2", eqrel, R=kernel), mc)
        rep_d = self.iff_out(self.quote("QT2", eqrel, R=kernel, c=d), md)

        def compare_representatives(first, second):
            mx, my = self.left(first), self.left(second)
            eq_c, eq_d = self.right(first), self.right(second)
            factor_x = self.mp(self.ui(factors, x), mx)
            factor_y = self.mp(self.ui(factors, y), my)
            value_c = self.replace(self.sym(eq_c), factor_x, lambda term: self.eq(value(g, term), value(f, x)))
            value_d = self.replace(self.sym(eq_d), factor_y, lambda term: self.eq(value(g, term), value(f, y)))
            same = self.trans(self.sym(value_c), self.trans(equals, value_d))
            relation = self.iff_out(self.quote("KR2", sx, mx, my), same, True)
            same_class = self.iff_out(self.quote("EC5", eqrel, mx, my, R=kernel), relation, True)
            return self.trans(eq_c, self.trans(same_class, self.sym(eq_d)))

        equal_classes = self.using_witness(rep_c, "x", lambda first: self.using_witness(
            rep_d, "y", lambda second: compare_representatives(first, second),
        ))
        injective = self.close_all((mc, md, equals), equal_classes, ("c", "d"))
        self.quote("IJ3", mg, injective, f=g, X=quotient, Y=image)
        self.finish_quotient("HTa")

        sx, sy, mf, mg, factors = self.begin_quotient("HTb")
        eqrel = self.quote("KR1", sx)
        my = self.assume(self.member(y, image))
        represented = self.iff_out(self.quote("IM2", sx, sy, mf, a=X), my)

        def choose_class(witness):
            mx = self.left(witness)
            matched = self.trans(self.mp(self.ui(factors, x), mx), self.branch(witness, "RR"))
            body = self.conj(self.member(c, quotient), self.eq(value(g, c), y))
            return self.ei(self.pair(self.quote("QT3", eqrel, mx, R=kernel), matched), "c", body, class_x)

        reached = self.using_witness(represented, "x", choose_class)
        self.quote("SJ3", mg, self.close_all((my,), reached, ("y",)), f=g, X=quotient, Y=image)
        self.finish_quotient("HTb")

    def seed_set_homomorphism(self):
        X, f, g, x, y, a, v = map(self.atom, ("X", "f", "g", "x", "y", "a", "v"))
        kernel = self.op("KerRel", f, X)
        quotient, image = self.op("Quot", X, kernel), self.op("Image", f, X)
        class_x = self.op("EqClass", kernel, x)
        value_x = self.op("ev", f, x)
        sx, sy, mf = self.begin_quotient("HT1")
        eqrel = self.quote("KR1", sx)
        si = self.quote("IM1", sx, sy, mf, a=X)
        maps_to_image = self.quote("SJ1", self.quote("IM4", sx, sy, mf), Y=image)
        mx = self.assume(self.member(x, X))
        my = self.assume(self.member(y, X))
        pair = self.assume(self.member(self.ordered(x, y), kernel))
        equality = self.iff_out(self.quote("KR2", sx, mx, my), pair)
        agreement = self.close_all((mx, my, pair), equality, ("x", "y"))
        descent = self.quote("UP1", eqrel, si, maps_to_image, agreement, R=kernel, Y=image)

        def commutes(term):
            return self.all("x", self.imp(self.member(x, X), self.eq(self.op("ev", term, class_x), value_x)))

        def as_map(term):
            return self.conj(self.op("IsMap", term, quotient, image), commutes(term))

        def as_bijection(term):
            return self.conj(self.op("IsBijection", term, quotient, image), commutes(term))

        exist = self.cite(STATEMENTS[1][0], {"φ¹": (as_map(v), ("v",))}, args=(descent,))

        def upgrade(witness):
            graph, factors = self.left(witness), self.right(witness)
            injection = self.quote("HTa", sx, sy, mf, graph, factors, g=g)
            surjection = self.quote("HTb", sx, sy, mf, graph, factors, g=g)
            bijection = self.quote("BJ3", injection, surjection, f=g, X=quotient, Y=image)
            candidate = self.assume(as_bijection(a))
            injection_a = self.quote("BJ1", self.left(candidate), f=a, X=quotient, Y=image)
            map_a = self.quote("IJ1", injection_a, f=a, X=quotient, Y=image)
            equal = self.cite(STATEMENTS[2][0], {"φ¹": (as_map(v), ("v",))}, {"y": a, "t": g},
                              args=(descent, self.pair(map_a, self.right(candidate)), witness))
            unique = self.gen(self.close(candidate, equal), "a")
            return self.cite(STATEMENTS[0][0], {"φ¹": (as_bijection(v), ("v",))}, {"t": g},
                             args=(self.pair(bijection, factors), unique))

        self.using_witness(exist, "g", upgrade)
        self.finish_quotient("HT1")
