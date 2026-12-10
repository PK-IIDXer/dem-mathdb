"""Proofs for ideals, subrings, and the kernels and images of ring maps."""

from dem.db.seeds.public_quotient_groups import QuotientGroupProofs
from dem.db.seeds.public_ring_ideals_data import STATEMENTS
from dem.db.seeds.public_rings import RingProofs


class RingIdealProofs(RingProofs, QuotientGroupProofs):
    def begin_ideal(self, key):
        return self.start(tuple(map(self.parse, STATEMENTS[key][1])))

    def finish_ideal(self, key):
        name, premises, conclusion = STATEMENTS[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))
        self.start()

    def ideal(self, key, *args, **terms):
        return self.cite(STATEMENTS[key][0], terms=terms, args=args)

    def seed(self):
        self.seed_ideal_rules()
        self.seed_ideal_examples()
        self.seed_subring_rules()
        self.seed_subring_examples()
        self.seed_kernel_membership()
        self.seed_kernel_absorption()
        self.seed_kernel_injection()
        self.seed_kernel_full()
        self.seed_kernel_identity()
        self.seed_ring_image()

    def seed_ideal_rules(self):
        I, R, x, y = map(self.atom, ("I", "R", "x", "y"))
        for key in ("ID1", "ID2", "ID3"):
            given, *members = self.begin_ideal(key)
            expanded = self.iff_out(self.definition("IsIdeal", I, R), given)
            if key == "ID1":
                self.left(expanded)
            else:
                absorbed = self.apply(self.uis(self.right(expanded), x, y), *members)
                (self.left if key == "ID2" else self.right)(absorbed)
            self.finish_ideal(key)

        subgroup, absorption = self.begin_ideal("ID4")
        self.iff_out(self.definition("IsIdeal", I, R), self.pair(subgroup, absorption), True)
        self.finish_ideal("ID4")
        self.seed_additive_closure("ID", I)

    def seed_subring_rules(self):
        R, S, x, y = map(self.atom, ("R", "S", "x", "y"))
        for key in ("SR1", "SR2", "SR3"):
            given, *members = self.begin_ideal(key)
            expanded = self.iff_out(self.definition("IsSubring", S, R), given)
            if key == "SR1":
                self.left(expanded)
            elif key == "SR2":
                self.left(self.right(expanded))
            else:
                self.apply(self.uis(self.right(self.right(expanded)), x, y), *members)
            self.finish_ideal(key)

        subgroup, unit, closure = self.begin_ideal("SR4")
        self.iff_out(self.definition("IsSubring", S, R),
                     self.conjoin(subgroup, unit, closure), True)
        self.finish_ideal("SR4")
        self.seed_additive_closure("SR", S)

    def seed_additive_closure(self, prefix, subset):
        R, x, y = map(self.atom, ("R", "x", "y"))
        additive = self.additive_structure(R)
        in_subset = lambda term: self.member(term, subset)
        rules = (("SG6", "AD2", lambda carrier: self.member(x, carrier)),
                 ("SG2", "zero", in_subset),
                 ("SG3", "AD1", in_subset),
                 ("SG4", "neg", in_subset))
        for offset, (rule, translation, context) in enumerate(rules, 5):
            key = f"{prefix}{offset}"
            _, given, *members = self.begin_ideal(key)
            subgroup = self.ideal(f"{prefix}1", given)
            result = self.group(rule, subgroup, *members, G=additive, S=subset)
            if translation in ("AD1", "AD2"):
                same = self.ring(translation, self.carrier_is_set(R))
            else:
                args = (R,) if translation == "zero" else (R, x)
                same = self.sym(self.definition(translation, *args))
            self.replace_equal(same, result, context)
            self.finish_ideal(key)

    def additive_group(self, ring, structure):
        abelian = self.ring("R1", ring, R=structure)
        return self.abelian("AG1", abelian, G=self.additive_structure(structure))

    def additive_carrier(self, structure):
        return self.ring("AD2", self.carrier_is_set(structure), R=structure)

    def multiplicative_semigroup(self, ring, structure):
        return self.algebra(12, self.ring("R2", ring, R=structure), G=structure)

    def ideal_absorption(self, ring_carrier, subset, evidence):
        x, y = map(self.atom, ("x", "y"))
        mx = self.assume(self.member(x, ring_carrier))
        my = self.assume(self.member(y, subset))
        return self.gen(self.gen(self.close_many((mx, my), evidence(mx, my)), "y"), "x")

    def full_additive_subgroup(self, ring, R):
        additive = self.additive_structure(R)
        group = self.group("SG9", self.additive_group(ring, R), G=additive)
        return self.replace_equal(self.additive_carrier(R), group,
                                  lambda t: self.op("IsSubgroup", t, additive))

    def seed_ideal_examples(self):
        I, R, x, y, z = map(self.atom, ("I", "R", "x", "y", "z"))
        additive, carrier, zero = self.additive_structure(R), self.carrier(R), self.zero(R)
        singleton = self.single(zero)

        ring, = self.begin_ideal("ID9")
        subgroup = self.full_additive_subgroup(ring, R)
        semigroup = self.multiplicative_semigroup(ring, R)
        absorption = self.ideal_absorption(carrier, carrier, lambda mx, my: self.pair(
            self.algebra(7, semigroup, mx, my, G=R),
            self.algebra(7, semigroup, my, mx, G=R, x=y, y=x),
        ))
        self.ideal("ID4", subgroup, absorption, I=carrier)
        self.finish_ideal("ID9")

        ring, = self.begin_ideal("ID10")
        subgroup = self.group("SG10", self.additive_group(ring, R), G=additive)
        subgroup = self.replace_equal(self.sym(self.definition("zero", R)), subgroup,
                                      lambda t: self.op("IsSubgroup", self.single(t), additive))
        set_zero = self.set_member(self.ring("R9", ring))

        def absorb_zero(mx, my):
            equal = self.iff_out(self.smem(set_zero, y), my)
            left = self.chain(self.congruence(equal, lambda t: self.multiply(R, x, t)),
                              self.ring("R19", ring, mx))
            right = self.chain(self.congruence(equal, lambda t: self.multiply(R, t, x)),
                               self.ring("R18", ring, mx))
            return self.pair(
                self.iff_out(self.smem(set_zero, self.multiply(R, x, y)), left, True),
                self.iff_out(self.smem(set_zero, self.multiply(R, y, x)), right, True),
            )

        self.ideal("ID4", subgroup, self.ideal_absorption(carrier, singleton, absorb_zero),
                   I=singleton)
        self.finish_ideal("ID10")

        ring, given, unit_member = self.begin_ideal("ID11")
        set_I = self.group("SG7", self.ideal("ID1", given), S=I, G=additive)
        monoid = self.ring("R2", ring)
        unit = self.op("unit", R)

        def from_carrier(mz):
            absorbed = self.ideal("ID2", given, mz, unit_member, x=z, y=unit)
            equality = self.algebra(15, monoid, mz, G=R, x=z)
            return self.replace_equal(equality, absorbed, lambda t: self.member(t, I))

        self.equal_by_membership(I, carrier, set_I, self.carrier_is_set(R), z,
                                 lambda mz: self.ideal("ID5", ring, given, mz, x=z), from_carrier)
        self.finish_ideal("ID11")

    def seed_subring_examples(self):
        I, R = map(self.atom, ("I", "R"))
        ring, = self.begin_ideal("SR9")
        subgroup = self.full_additive_subgroup(ring, R)
        monoid = self.ring("R2", ring)
        semigroup = self.algebra(12, monoid, G=R)
        closure = self.on_product(self.carrier(R), lambda mx, my: self.algebra(7, semigroup, mx, my, G=R))
        self.ideal("SR4", subgroup, self.algebra(13, monoid, G=R), closure, S=self.carrier(R))
        self.finish_ideal("SR9")

        ring, subring, ideal = self.begin_ideal("SR10")
        self.ideal("ID11", ring, ideal, self.ideal("SR2", subring, S=I))
        self.finish_ideal("SR10")

    def ring_kernel(self, f, R, S):
        return self.op("Ker", f, self.additive_structure(R), self.additive_structure(S))

    def seed_kernel_membership(self):
        R, S, f, x = map(self.atom, ("R", "S", "f", "x"))
        G, H = self.additive_structure(R), self.additive_structure(S)
        kernel = self.ring_kernel(f, R, S)
        set_carrier, = self.begin_ideal("RK1")
        same = self.ring("AD2", set_carrier)
        set_reduct = self.replace_equal(self.sym(same), set_carrier, self.isset)
        membership = self.group("K1", set_reduct, G=G, H=H)
        membership = self.replace_equal(
            same, membership, lambda t: self.iff(self.member(x, kernel),
                self.conj(self.member(x, t), self.eq(self.ev(f, x), self.op("unit", H)))))
        self.replace_equal(
            self.sym(self.definition("zero", S)), membership,
            lambda t: self.iff(self.member(x, kernel),
                self.conj(self.member(x, self.carrier(R)), self.eq(self.ev(f, x), t))))
        self.finish_ideal("RK1")

    def seed_kernel_absorption(self):
        R, S, f, x, y = map(self.atom, ("R", "S", "f", "x", "y"))
        G, H = self.additive_structure(R), self.additive_structure(S)
        kernel = self.ring_kernel(f, R, S)
        ring_R, ring_S, hom = self.begin_ideal("RK2")
        subgroup = self.group("K5", self.additive_group(ring_R, R), self.additive_group(ring_S, S),
                              self.ring("RH7", ring_R, ring_S, hom), G=G, H=H)
        set_carrier = self.carrier_is_set(R)
        semigroup = self.multiplicative_semigroup(ring_R, R)

        def absorb_kernel(mx, in_kernel):
            facts = self.iff_out(self.ideal("RK1", set_carrier, x=y), in_kernel)
            my, fy_zero = self.left(facts), self.right(facts)
            fx_member = self.ring("RH6", hom, mx)

            def absorb(left, right, ml, mr, law, context):
                value = self.multiply(R, left, right)
                membership = self.algebra(7, semigroup, ml, mr, G=R, x=left, y=right)
                zero_value = self.chain(self.ring("RH4", hom, ml, mr, x=left, y=right),
                                        self.congruence(fy_zero, context),
                                        self.ring(law, ring_S, fx_member, R=S, x=self.ev(f, x)))
                return self.iff_out(self.ideal("RK1", set_carrier, x=value),
                                    self.pair(membership, zero_value), True)

            return self.pair(
                absorb(x, y, mx, my, "R19", lambda t: self.multiply(S, self.ev(f, x), t)),
                absorb(y, x, my, mx, "R18", lambda t: self.multiply(S, t, self.ev(f, x))),
            )

        absorption = self.ideal_absorption(self.carrier(R), kernel, absorb_kernel)
        self.ideal("ID4", subgroup, absorption, I=kernel)
        self.finish_ideal("RK2")

    def seed_kernel_injection(self):
        R, S, f, x, y = map(self.atom, ("R", "S", "f", "x", "y"))
        X, Y = self.carrier(R), self.carrier(S)
        G, H = self.additive_structure(R), self.additive_structure(S)
        zero = self.zero(R)
        kernel = self.ring_kernel(f, R, S)
        ring_R, ring_S, hom = self.begin_ideal("RK3")
        group_hom = self.ring("RH7", ring_R, ring_S, hom)
        group_R, group_S = self.additive_group(ring_R, R), self.additive_group(ring_S, S)
        same = self.additive_carrier(R)
        zero_def = self.definition("zero", R)
        collision = self.eq(self.ev(f, x), self.ev(f, y))

        def criterion(carrier):
            return self.all("x", self.all("y", self.imp(self.member(x, carrier),
                self.imp(self.member(y, carrier), self.imp(collision, self.eq(x, y))))))

        def injection_implies_kernel(injection):
            def injective(mx, my):
                equal = self.assume(collision)
                result = self.quote("IJ2", injection, mx, my, equal, X=X, Y=Y)
                return self.close(equal, result)

            rule = self.on_product(X, injective)
            rule = self.replace_equal(self.sym(same), rule, criterion)
            trivial = self.group("K7", group_R, group_S, group_hom, rule, G=G, H=H)
            return self.replace_equal(self.sym(zero_def), trivial,
                                      lambda t: self.eq(kernel, self.single(t)))

        def kernel_implies_injection(trivial):
            trivial = self.replace_equal(zero_def, trivial, lambda t: self.eq(kernel, self.single(t)))
            law = self.group("K8", group_R, group_S, group_hom, trivial, G=G, H=H)
            law = self.replace_equal(same, law, criterion)
            return self.quote("IJ3", self.ring("RH1", hom), law, X=X, Y=Y)

        forward = self.by_assumption(self.op("IsInjection", f, X, Y), injection_implies_kernel)
        reverse = self.by_assumption(self.eq(kernel, self.single(zero)), kernel_implies_injection)
        self.iff_in(forward, reverse)
        self.finish_ideal("RK3")

    def seed_kernel_full(self):
        R, S, f, z = map(self.atom, ("R", "S", "f", "z"))
        X, kernel = self.carrier(R), self.ring_kernel(f, R, S)
        unit_R, unit_S, zero_S = self.op("unit", R), self.op("unit", S), self.zero(S)
        ring_R, ring_S, hom = self.begin_ideal("RK4")
        set_carrier = self.carrier_is_set(R)

        def forward(equality):
            unit_member = self.algebra(13, self.ring("R2", ring_R), G=R)
            in_kernel = self.replace_equal(self.sym(equality), unit_member, lambda t: self.member(unit_R, t))
            fact = self.iff_out(self.ideal("RK1", set_carrier, x=unit_R), in_kernel)
            return self.chain(self.sym(self.right(fact)), self.ring("RH2", hom))

        def reverse(equality):
            G, H = self.additive_structure(R), self.additive_structure(S)
            set_reduct = self.replace_equal(self.sym(self.ring("AD2", set_carrier)),
                                            set_carrier, self.isset)
            set_kernel = self.group("K0", set_reduct, G=G, H=H)
            criterion = self.ideal("RK1", set_carrier, x=z)

            def in_kernel(mz):
                member = self.ring("RH6", hom, mz, x=z)
                zero_value = self.ring("R24", ring_S, equality, member, R=S, x=self.ev(f, z))
                return self.iff_out(criterion, self.pair(mz, zero_value), True)

            return self.equal_by_membership(kernel, X, set_kernel, set_carrier, z,
                    lambda mz: self.left(self.iff_out(criterion, mz)), in_kernel)

        self.iff_in(self.by_assumption(self.eq(kernel, X), forward),
                    self.by_assumption(self.eq(zero_S, unit_S), reverse))
        self.finish_ideal("RK4")

    def seed_kernel_identity(self):
        R = self.atom("R")
        G = self.additive_structure(R)
        ring, = self.begin_ideal("RK5")
        law = self.group("K10", self.additive_group(ring, R), G=G)
        law = self.replace_equal(self.additive_carrier(R), law,
            lambda t: self.eq(self.op("Ker", self.op("id", t), G, G), self.single(self.op("unit", G))))
        kernel = self.op("Ker", self.op("id", self.carrier(R)), G, G)
        self.replace_equal(self.sym(self.definition("zero", R)), law,
                           lambda t: self.eq(kernel, self.single(t)))
        self.finish_ideal("RK5")

    def seed_ring_image(self):
        R, S, f, x, y, a, b = map(self.atom, ("R", "S", "f", "x", "y", "a", "b"))
        X, Y = self.carrier(R), self.carrier(S)
        G, H = self.additive_structure(R), self.additive_structure(S)
        image = self.op("Image", f, X)
        ring_R, ring_S, hom = self.begin_ideal("RK6")
        subgroup = self.qg("IG1", self.additive_group(ring_R, R), self.additive_group(ring_S, S),
                           self.ring("RH7", ring_R, ring_S, hom), G=G, H=H)
        subgroup = self.replace_equal(self.additive_carrier(R), subgroup,
                                      lambda t: self.op("IsSubgroup", self.op("Image", f, t), H))
        map_f = self.ring("RH1", hom)
        sets = self.carrier_is_set(R), self.carrier_is_set(S), map_f
        monoid = self.ring("R2", ring_R)
        semigroup = self.algebra(12, monoid, G=R)

        def image_value(member, term):
            return self.quote("IMa", *sets, member, X=X, Y=Y, x=term)

        def has_preimage(member, term):
            return self.iff_out(self.quote("IM2", *sets, X=X, Y=Y, a=X, y=term), member)

        unit = self.op("unit", R)
        unit_image = self.replace_equal(self.ring("RH2", hom),
                    image_value(self.algebra(13, monoid, G=R), unit), lambda t: self.member(t, image))

        def closed(mx, my):
            def multiply_preimages(first, second):
                ma, mb = self.left(first), self.left(second)
                source_value = self.multiply(R, a, b)
                member = self.algebra(7, semigroup, ma, mb, G=R, x=a, y=b)
                equal = self.chain(
                    self.ring("RH4", hom, ma, mb, x=a, y=b),
                    self.congruence(self.right(self.right(first)),
                                    lambda t: self.multiply(S, t, self.ev(f, b))),
                    self.congruence(self.right(self.right(second)), lambda t: self.multiply(S, x, t)),
                )
                return self.replace_equal(equal, image_value(member, source_value),
                                          lambda t: self.member(t, image))
            return self.using_witness(has_preimage(mx, x), "a", lambda first:
                   self.using_witness(has_preimage(my, y), "b", lambda second:
                                      multiply_preimages(first, second)))

        self.ideal("SR4", subgroup, unit_image, self.on_product(image, closed), S=image, R=S)
        self.finish_ideal("RK6")

