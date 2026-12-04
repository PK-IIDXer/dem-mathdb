"""Validated proofs for the public rings package."""

from dem.db.seeds._variable_pool import ensure_variable, get_variable
from dem.db.seeds.public_groups import GroupProofs
from dem.db.seeds.public_rings_data import DEFINITIONS, STATEMENTS, THEOREM_NAMES
from dem.db.seeds.public_set_tools import completed
from dem.db.seeds.public_zfc import THEOREM_NAMES as ZF
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService


def register_definitions(session):
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    ensure_variable(session, "T")
    for name, kind, parameters, body, latex in DEFINITIONS:
        ids = tuple(get_variable(session, parameter).id for parameter in parameters)
        key = f"dem.public.rings::{name}"
        formula = formulas.register(formulas.parse_text(body)[0])
        definitions.register(
            kind(name, ids, formula.id, latex_template=latex),
            public_id_keys=DefinitionPublicIdKeys(key, key, key),
        )


def seed_public_rings(session):
    names = tuple(name for name, *_ in DEFINITIONS)
    if completed(session, THEOREM_NAMES, tuple(f"{name} 定義公理" for name in names), (), names):
        return
    register_definitions(session)
    RingProofs(session, "rings").seed()


class RingProofs(GroupProofs):
    def ring(self, key, *args, **terms):
        return self.cite(STATEMENTS[key][0], terms=terms, args=args)

    def begin_ring(self, key):
        return self.start(tuple(map(self.parse, STATEMENTS[key][1])))

    def finish_ring(self, key):
        name, premises, conclusion = STATEMENTS[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))
        self.start()

    def carrier(self, structure):
        return self.op("Car", structure)

    def additive_structure(self, ring):
        return self.op("mag", self.carrier(ring), self.op("AddOpr", ring))

    def add(self, ring, x, y):
        return self.op("add", ring, x, y)

    def negative(self, ring, x):
        return self.op("neg", ring, x)

    def zero(self, ring):
        return self.op("zero", ring)

    def replace_equal(self, equality, fact, context):
        return self.transport(equality, fact, "v", context(self.atom("v")))

    def seed(self):
        self.seed_labels()
        self.seed_projections()
        self.seed_reduct()
        self.seed_abelian_groups()
        self.seed_ring_rules()
        self.seed_additive_laws()
        self.seed_multiplication()
        self.seed_zero_ring()
        self.seed_commutative_rings()
        self.seed_ring_homomorphisms()

    def seed_labels(self):
        car, multiplication, addition, empty = map(self.atom, ("ℓcar", "ℓop", "ℓadd", "∅"))
        once = self.single(empty)

        self.begin_ring("RS0a")
        expanded = self.definition("ℓadd")
        car_value = self.definition("ℓcar")
        singleton = self.parts(self.tokens(expanded))[1]
        member = self.parts(singleton)[0]
        set_member = self.cite(ZF[11]) if member == empty else self.set_single(empty)
        distinct = self.cite(ZF[15], terms={"a": member}, args=(set_member,))
        collision = self.assume(self.eq(addition, car))
        opposite = self.chain(self.sym(car_value), self.sym(collision), expanded)
        self.not_in(self.close(collision, self.not_out(distinct, opposite)))
        self.finish_ring("RS0a")

        self.begin_ring("RS0b")
        expanded = self.definition("ℓadd")
        multiplication_value = self.definition("ℓop")
        distinct = self.cite(ZF[15], terms={"a": empty}, args=(self.cite(ZF[11]),))
        collision = self.assume(self.eq(addition, multiplication))
        collapsed = self.chain(self.sym(expanded), collision, multiplication_value)
        in_twice = self.iff_out(self.smem(self.set_single(empty), once), self.refl(once), True)
        in_once = self.replace_equal(collapsed, in_twice, lambda term: self.member(once, term))
        once_empty = self.iff_out(self.smem(self.cite(ZF[11]), once), in_once)
        self.not_in(self.close(collision, self.not_out(distinct, self.sym(once_empty))))
        self.finish_ring("RS0b")

    def seed_reduct(self):
        R, x, y = map(self.atom, ("R", "x", "y"))
        carrier, addition = self.carrier(R), self.op("AddOpr", R)
        reduct = self.additive_structure(R)

        def addition_is_set():
            value = self.named(33, f=R, x=self.atom("ℓadd"))
            return self.replace_equal(self.sym(self.definition("AddOpr", R)), value, self.isset)

        set_carrier, = self.begin_ring("AD1")
        projection = self.algebra(2, set_carrier, addition_is_set(), X=carrier, m=addition)
        self.chain(
            self.definition("op", reduct, x, y),
            self.congruence(projection, lambda term: self.op("ev", term, self.ordered(x, y))),
            self.sym(self.definition("add", R, x, y)),
        )
        self.finish_ring("AD1")

        set_carrier, = self.begin_ring("AD2")
        self.algebra(1, set_carrier, addition_is_set(), X=carrier, m=addition)
        self.finish_ring("AD2")

    def seed_abelian_groups(self):
        G, x, y, a = map(self.atom, ("G", "x", "y", "a"))
        given, = self.begin_ring("AG1")
        self.left(self.iff_out(self.definition("IsAbelianGroup", G), given))
        self.finish_ring("AG1")

        given, mx, my = self.begin_ring("AG2")
        commutativity = self.right(self.iff_out(self.definition("IsAbelianGroup", G), given))
        self.apply(self.uis(commutativity, x, y), mx, my)
        self.finish_ring("AG2")

        group, commutativity = self.begin_ring("AG3")
        self.iff_out(self.definition("IsAbelianGroup", G), self.pair(group, commutativity), True)
        self.finish_ring("AG3")

        sa, = self.begin_ring("AG4")
        singleton, graph = self.parts(self.parse("mag({}(a), {}(⟨,⟩(⟨,⟩(a, a), a)))"))
        point = self.op("mag", singleton, graph)
        singleton_carrier = self.algebra(1, self.set_single(a), self.set_single(self.parts(graph)[0]),
                                         X=singleton, m=graph)
        commutativity = self.on_product(self.carrier(point), lambda mx, my: self.singleton_commutes(
            point, a, sa, singleton_carrier, x, y, mx, my))
        self.ring("AG3", self.group(27, sa), commutativity, G=point)
        self.finish_ring("AG4")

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

    def seed_ring_rules(self):
        R, x, y, z = map(self.atom, ("R", "x", "y", "z"))
        given, = self.begin_ring("R1")
        self.left(self.iff_out(self.definition("IsRing", R), given))
        self.finish_ring("R1")

        given, = self.begin_ring("R2")
        self.left(self.right(self.iff_out(self.definition("IsRing", R), given)))
        self.finish_ring("R2")

        for key, side in (("R3", self.left), ("R4", self.right)):
            given, *members = self.begin_ring(key)
            distribution = self.right(self.right(self.iff_out(self.definition("IsRing", R), given)))
            side(self.apply(self.uis(distribution, x, y, z), *members))
            self.finish_ring(key)

        abelian, monoid, distribution = self.begin_ring("R5")
        self.iff_out(self.definition("IsRing", R), self.pair(abelian, self.pair(monoid, distribution)), True)
        self.finish_ring("R5")

    def seed_triple(self):
        a, b, c, q, w = map(self.atom, ("a", "b", "c", "q", "w"))
        sa, sb, sc = self.begin_ring("triple_set")
        first, rest = self.single(a), self.unordered(b, c)
        sf, sr = self.set_single(a), self.set_pair(b, c)
        family = self.unordered(first, rest)
        set_union = self.mp(self.ui(self.ax("ZF和集合公理"), family), self.set_pair(first, rest))
        union = self.parts(self.tokens(set_union))[0]
        union_body = self.opened(union, "q")
        witness_body = self.opened(union_body, "w")
        union_membership = self.comprehension(
            "q", union_body, q, axiom="ZF内包項所属公理図式", sethood=set_union,
        )
        choices = self.disj(self.eq(q, a), self.disj(self.eq(q, b), self.eq(q, c)))
        singleton_membership = self.smem(sa, q)
        pair_membership = self.pmem(sb, sc, q)

        def into_union(selected):
            def from_piece(belongs, piece, other, right=False):
                equality = self.or_in(self.refl(piece), self.eq(piece, other), right)
                member = self.iff_out(self.pmem(sf, sr, piece), equality, True)
                exists = self.ei(self.pair(member, belongs), "w", witness_body, piece)
                return self.iff_out(union_membership, self.pair(self.element(self.set_member(belongs)), exists), True)

            return self.cases(
                selected,
                self.by_assumption(self.eq(q, a), lambda equality: from_piece(
                    self.iff_out(singleton_membership, equality, True), first, rest)),
                self.by_assumption(self.disj(self.eq(q, b), self.eq(q, c)), lambda equality: from_piece(
                    self.iff_out(pair_membership, equality, True), rest, first, True)),
            )

        # Derive the sethood of the three-point comprehension by separation.
        bounded = self.by_assumption(choices, into_union)
        bounded_choices = self.conj(self.member(q, union), choices)
        to_section = self.by_assumption(choices, lambda selected: self.pair(self.mp(bounded, selected), selected))
        from_section = self.by_assumption(bounded_choices, self.right)
        predicates_agree = self.gen(self.iff_in(to_section, from_section), "q")
        equality = self.mp(self.ax("ZF内包項外延性公理図式", {
            "φ¹": (choices, ("q",)), "ψ¹": (bounded_choices, ("q",)),
        }), predicates_agree)
        section_is_set = self.mp(self.ui(self.ax("ZF分出公理図式", {"φ¹": (choices, ("q",))}), union), set_union)
        self.replace_equal(self.sym(equality), section_is_set, self.isset)
        self.finish_ring("triple_set")

    def seed_projections(self):
        self.seed_triple()
        X, a, m, q, w = map(self.atom, ("X", "a", "m", "q", "w"))
        labels = tuple(map(self.atom, ("ℓcar", "ℓop", "ℓadd")))
        values = X, m, a
        entries = tuple(self.ordered(label, value) for label, value in zip(labels, values, strict=True))
        structure = self.op("ringStr", X, a, m)

        self.begin_ring("record_membership")
        expanded = self.definition("ringStr", X, a, m)
        comprehension = self.parts(self.tokens(expanded))[1]
        body = self.opened(comprehension, "q")
        set_entries = tuple(self.set_ordered(*self.parts(entry)) for entry in entries)
        is_set = self.ring("triple_set", *set_entries, a=entries[0], b=entries[1], c=entries[2])
        belongs = self.comprehension("q", body, q, axiom="ZF内包項所属公理図式", sethood=is_set)
        belongs = self.replace_equal(self.sym(expanded), belongs, lambda t: self.iff(
            self.member(q, t), self.conj(self.exists_member(q), body),
        ))
        forward = self.by_assumption(self.member(q, structure), lambda hit: self.right(self.iff_out(belongs, hit)))

        def reverse(selected):
            equalities = tuple(self.eq(q, entry) for entry in entries)

            def member_of_some_set(index):
                return self.by_assumption(equalities[index], lambda eq: self.replace_equal(
                    self.sym(eq), self.element(set_entries[index]), self.exists_member))

            from_rest = self.by_assumption(self.disj(*equalities[1:]), lambda hit: self.cases(
                hit, member_of_some_set(1), member_of_some_set(2),
            ))
            element = self.cases(selected, member_of_some_set(0), from_rest)
            return self.iff_out(belongs, self.pair(element, selected), True)

        self.gen(self.iff_in(forward, self.by_assumption(body, reverse)), "q")
        self.finish_ring("record_membership")

        for selected, (key, name) in enumerate((("RS1", "Car"), ("RS2", "Opr"), ("RS3", "AddOpr"))):
            sX, sa, sm = self.begin_ring(key)
            value_sets = sX, sm, sa
            empty = self.atom("∅")
            label_values = empty, self.single(empty), self.single(self.single(empty))
            label_sets = tuple(self.replace_equal(self.sym(self.definition(label)), is_set, self.isset)
                               for label, is_set in zip(("ℓcar", "ℓop", "ℓadd"),
                               (self.cite(ZF[11]), self.set_single(empty), self.set_single(label_values[1])),
                               strict=True))
            label, value, entry = labels[selected], values[selected], entries[selected]
            theorem = self.ring("record_membership", sX, sa, sm)
            membership = self.ui(theorem, entry)
            equalities = tuple(self.eq(entry, other) for other in entries)
            hit = self.refl(entry)
            if selected == 0:
                hit = self.or_in(hit, self.disj(*equalities[1:]))
            else:
                hit = self.or_in(hit, equalities[3 - selected], selected == 2)
                hit = self.or_in(hit, equalities[0], True)
            hit = self.iff_out(membership, hit, True)
            candidate = self.ordered(label, w)

            def unique(given):
                sw, edge = self.left(given), self.right(given)
                choices = self.iff_out(self.ui(theorem, candidate), edge)
                equalities = tuple(self.eq(candidate, other) for other in entries)

                def compare(index):
                    def from_equal(equal):
                        match = self.cite(ZF[10], terms={"a": label, "b": w, "c": labels[index], "d": values[index]},
                                          args=(label_sets[selected], sw, label_sets[index], value_sets[index], equal))
                        if index == selected:
                            return self.right(match)
                        clash = self.left(match)
                        low, high = sorted((index, selected))
                        if high == 2:
                            different = self.ring("RS0a" if low == 0 else "RS0b")
                            clash = self.sym(clash) if selected < index else clash
                        else:
                            different = self.algebra(21)
                            clash = self.sym(clash) if selected > index else clash
                        bottom = self.not_out(different, clash)
                        return self.mp(self.ax("false", {"φ": self.eq(w, value)}), bottom)
                    return self.by_assumption(equalities[index], from_equal)

                left, mid, right = map(compare, range(3))
                tail = self.by_assumption(self.disj(*equalities[1:]), lambda d: self.cases(d, mid, right))
                return self.cases(choices, left, tail)

            all_candidates = self.gen(self.by_assumption(
                self.conj(self.isset(w), self.member(candidate, structure)), unique), "w")
            evaluated = self.named(31, label_sets[selected], value_sets[selected], hit, all_candidates,
                                   f=structure, x=label, y=value)
            self.trans(self.definition(name, structure), evaluated)
            self.finish_ring(key)


    def seed_additive_laws(self):
        R, x, y, z = map(self.atom, ("R", "x", "y", "z"))
        reduct, carrier = self.additive_structure(R), self.carrier(R)
        zero, unit = self.zero(R), self.op("unit", reduct)

        for key in (f"R{index}" for index in range(6, 18)):
            given, *premises = self.begin_ring(key)
            abelian = self.ring("R1", given)
            group = self.ring("AG1", abelian, G=reduct)
            monoid = self.group(16, group, G=reduct)
            s_carrier = self.carrier_is_set(R)
            same_carrier = self.ring("AD2", s_carrier)

            def in_reduct(member, term):
                return self.replace_equal(self.sym(same_carrier), member, lambda t: self.member(term, t))

            def in_ring(member, term):
                return self.replace_equal(same_carrier, member, lambda t: self.member(term, t))

            def operation(a, b):
                return self.ring("AD1", s_carrier, x=a, y=b)

            if key == "R6":
                mx, my = (in_reduct(member, term) for member, term in zip(premises, (x, y), strict=True))
                result = self.algebra(7, self.algebra(12, monoid, G=reduct), mx, my, G=reduct)
                result = in_ring(result, self.multiply(reduct, x, y))
                self.replace_equal(operation(x, y), result, lambda t: self.member(t, carrier))
            elif key == "R7":
                mx, my, mz = (in_reduct(member, term) for member, term in zip(premises, (x, y, z), strict=True))
                middle = self.algebra(8, self.algebra(12, monoid, G=reduct), mx, my, mz, G=reduct)
                left = self.chain(operation(self.multiply(reduct, x, y), z),
                                  self.congruence(operation(x, y), lambda t: self.add(R, t, z)))
                right = self.chain(operation(x, self.multiply(reduct, y, z)),
                                   self.congruence(operation(y, z), lambda t: self.add(R, x, t)))
                self.chain(self.sym(left), middle, right)
            elif key == "R8":
                mx, my = (in_reduct(member, term) for member, term in zip(premises, (x, y), strict=True))
                self.chain(self.sym(operation(x, y)), self.ring("AG2", abelian, mx, my, G=reduct), operation(y, x))
            elif key == "R9":
                self.zero_membership(R, reduct, monoid, same_carrier)
            elif key in ("R10", "R11"):
                mx = in_reduct(premises[0], x)
                right = key == "R10"
                left_term, right_term = (x, unit) if right else (unit, x)
                change_identity = self.congruence(self.sym(self.definition("zero", R)),
                                                  (lambda t: self.add(R, x, t)) if right else
                                                  (lambda t: self.add(R, t, x)))
                self.chain(self.sym(change_identity), self.sym(operation(left_term, right_term)),
                           self.algebra(15 if right else 14, monoid, mx, G=reduct))
            elif key == "R12":
                ix = self.inverse(reduct, x)
                result = in_ring(self.group(19, group, in_reduct(premises[0], x), G=reduct, g=x), ix)
                self.replace_equal(self.sym(self.definition("neg", R, x)), result, lambda t: self.member(t, carrier))
            elif key in ("R13", "R14"):
                ix = self.inverse(reduct, x)
                right = key == "R13"
                left_term, right_term = (x, ix) if right else (ix, x)
                change_inverse = self.congruence(self.sym(self.definition("neg", R, x)),
                                                 (lambda t: self.add(R, x, t)) if right else
                                                 (lambda t: self.add(R, t, x)))
                inverse_law = self.group(20 if right else 21, group, in_reduct(premises[0], x), G=reduct, g=x)
                self.chain(self.sym(change_inverse), self.sym(operation(left_term, right_term)), inverse_law,
                           self.sym(self.definition("zero", R)))
            elif key == "R15":
                mx, my, mz = (in_reduct(member, term) for member, term in zip(premises[:3], (x, y, z), strict=True))
                equal = self.chain(operation(x, z), premises[-1], self.sym(operation(y, z)))
                self.group(25, group, mz, mx, my, equal, G=reduct, g=z)
            elif key == "R16":
                mx, my = (in_reduct(member, term) for member, term in zip(premises[:2], (x, y), strict=True))
                zero_value = self.definition("zero", R)
                right = self.chain(operation(x, y), premises[-1], zero_value)
                left = self.chain(self.sym(self.ring("AG2", abelian, mx, my, G=reduct)), right)
                inverse = self.group(5, monoid, mx, my, right, left, S=reduct, g=x, h=y)
                self.trans(self.definition("neg", R, x), inverse)
            else:
                inverse = self.group(22, group, in_reduct(premises[0], x), G=reduct, g=x)
                self.chain(self.definition("neg", R, self.negative(R, x)),
                           self.congruence(self.definition("neg", R, x), lambda t: self.inverse(reduct, t)), inverse)
            self.finish_ring(key)

    def zero_membership(self, ring, reduct, monoid, same_carrier):
        unit = self.op("unit", reduct)
        result = self.algebra(13, monoid, G=reduct)
        result = self.replace_equal(same_carrier, result, lambda t: self.member(unit, t))
        return self.replace_equal(self.sym(self.definition("zero", ring)), result,
                                  lambda t: self.member(t, self.carrier(ring)))

    def seed_multiplication(self):
        R, x, y = map(self.atom, ("R", "x", "y"))
        zero = self.zero(R)
        for key, left in (("R18", True), ("R19", False)):
            given, mx = self.begin_ring(key)
            semigroup = self.algebra(12, self.ring("R2", given), G=R)
            mz = self.ring("R9", given)
            factors = (zero, zero, x) if left else (x, zero, zero)
            memberships = (mz, mz, mx) if left else (mx, mz, mz)
            term = self.multiply(R, *((zero, x) if left else (x, zero)))
            in_carrier = self.algebra(7, semigroup, *((mz, mx) if left else (mx, mz)),
                                      G=R, x=factors[0], y=factors[-1])
            distributivity = self.ring("R4" if left else "R3", given, *memberships,
                                      x=factors[0], y=factors[1], z=factors[2])
            sum_zero = self.ring("R10", given, mz, x=zero)
            simplify = self.congruence(sum_zero, (lambda t: self.multiply(R, t, x)) if left else
                                      (lambda t: self.multiply(R, x, t)))
            identity = self.ring("R11", given, in_carrier, x=term)
            equal = self.chain(self.sym(distributivity), simplify, self.sym(identity))
            self.ring("R15", given, in_carrier, mz, in_carrier, equal, x=term, y=zero, z=term)
            self.finish_ring(key)

        for key, left in (("R20", True), ("R21", False)):
            given, mx, my = self.begin_ring(key)
            semigroup = self.algebra(12, self.ring("R2", given), G=R)
            nx, ny = self.negative(R, x), self.negative(R, y)
            if left:
                inverse_member = self.ring("R12", given, mx)
                factors = x, nx, y
                memberships = mx, inverse_member, my
                other_term = self.multiply(R, nx, y)
                other_member = self.algebra(7, semigroup, inverse_member, my, G=R, x=nx)
                inverse_sum = self.ring("R13", given, mx)
                multiply_sum = lambda t: self.multiply(R, t, y)
                times_zero = self.ring("R18", given, my, x=y)
            else:
                inverse_member = self.ring("R12", given, my, x=y)
                factors = x, y, ny
                memberships = mx, my, inverse_member
                other_term = self.multiply(R, x, ny)
                other_member = self.algebra(7, semigroup, mx, inverse_member, G=R, y=ny)
                inverse_sum = self.ring("R13", given, my, x=y)
                multiply_sum = lambda t: self.multiply(R, x, t)
                times_zero = self.ring("R19", given, mx)
            term = self.multiply(R, x, y)
            in_carrier = self.algebra(7, semigroup, mx, my, G=R)
            distributivity = self.ring("R4" if left else "R3", given, *memberships,
                                      x=factors[0], y=factors[1], z=factors[2])
            equal = self.chain(self.sym(distributivity), self.congruence(inverse_sum, multiply_sum), times_zero)
            self.sym(self.ring("R16", given, in_carrier, other_member, equal, x=term, y=other_term))
            self.finish_ring(key)

        given, mx, my = self.begin_ring("R22")
        ny = self.negative(R, y)
        mny = self.ring("R12", given, my, x=y)
        term = self.multiply(R, x, y)
        semigroup = self.algebra(12, self.ring("R2", given), G=R)
        term_member = self.algebra(7, semigroup, mx, my, G=R)
        self.chain(self.ring("R20", given, mx, mny, y=ny),
                   self.congruence(self.ring("R21", given, mx, my), lambda t: self.negative(R, t)),
                   self.ring("R17", given, term_member, x=term))
        self.finish_ring("R22")

        given, mx = self.begin_ring("R23")
        identity = self.op("unit", R)
        monoid = self.ring("R2", given)
        identity_member = self.algebra(13, monoid, G=R)
        self.chain(self.ring("R20", given, identity_member, mx, x=identity, y=x),
                   self.congruence(self.algebra(14, monoid, mx, G=R), lambda t: self.negative(R, t)))
        self.finish_ring("R23")

        given, equal, mx = self.begin_ring("R24")
        self.chain(self.sym(self.algebra(15, self.ring("R2", given), mx, G=R)),
                   self.congruence(self.sym(equal), lambda t: self.multiply(R, x, t)),
                   self.ring("R19", given, mx))
        self.finish_ring("R24")


    def zero_ring_components(self, sa):
        a = self.atom("a")
        graph = self.op("{}", self.ordered(self.ordered(a, a), a))
        singleton = self.single(a)
        set_graph = self.set_single(self.parts(graph)[0])
        args = (self.set_single(a), set_graph, set_graph)
        terms = {"X": singleton, "a": graph, "m": graph}
        carrier, multiplication, addition = (self.ring(key, *args, **terms) for key in ("RS1", "RS2", "RS3"))
        return singleton, graph, carrier, multiplication, addition

    def seed_zero_ring(self):
        a, x, y, z = map(self.atom, ("a", "x", "y", "z"))
        sr = self.parse("ringStr({}(a), {}(⟨,⟩(⟨,⟩(a, a), a)), {}(⟨,⟩(⟨,⟩(a, a), a)))")
        carrier = self.carrier(sr)

        sa, mx, my = self.begin_ring("zero_values")
        singleton, graph, same_carrier, multiplication, addition = self.zero_ring_components(sa)
        point = self.op("mag", singleton, graph)
        point_args = (self.set_single(a), self.set_single(self.parts(graph)[0]))
        point_carrier = self.algebra(1, *point_args, X=singleton, m=graph)
        point_operation = self.algebra(2, *point_args, X=singleton, m=graph)
        right_carrier = self.trans(same_carrier, self.sym(point_carrier))
        px = self.replace_equal(right_carrier, mx, lambda t: self.member(x, t))
        py = self.replace_equal(right_carrier, my, lambda t: self.member(y, t))
        hit = self.algebra(7, self.algebra(10, sa), px, py, G=point)
        equal_a = self.singleton_member(sa, point_carrier, self.multiply(point, x, y), hit)
        pair = self.ordered(x, y)
        to_graph = lambda t: self.op("ev", t, pair)
        graph_result = self.chain(self.congruence(self.sym(point_operation), to_graph),
                                  self.sym(self.definition("op", point, x, y)), equal_a)
        product_value = self.chain(self.definition("op", sr, x, y), self.congruence(multiplication, to_graph), graph_result)
        sum_value = self.chain(self.definition("add", sr, x, y), self.congruence(addition, to_graph), graph_result)
        self.pair(product_value, sum_value)
        self.finish_ring("zero_values")

        sa, = self.begin_ring("zero_monoid")
        singleton, _, same_carrier, multiplication, _ = self.zero_ring_components(sa)
        in_carrier = self.iff_out(self.smem(sa, a), self.refl(a), True)
        a_in = self.replace_equal(self.sym(same_carrier), in_carrier, lambda t: self.member(a, t))
        set_carrier = self.replace_equal(self.sym(same_carrier), self.set_single(a), self.isset)
        graph_map = self.algebra(22, sa)
        graph_map = self.replace_equal(self.sym(multiplication), graph_map,
                                       lambda t: self.op("IsMap", t, self.square(singleton), singleton))
        graph_map = self.replace_equal(self.sym(same_carrier), graph_map,
                                       lambda t: self.op("IsMap", self.op("Opr", sr), self.square(t), t))

        def assoc(mx, my, mz):
            xy = self.left(self.ring("zero_values", sa, mx, my))
            yz = self.left(self.ring("zero_values", sa, my, mz, x=y, y=z))
            lvalue = self.left(self.ring("zero_values", sa, a_in, mz, x=a, y=z))
            rvalue = self.left(self.ring("zero_values", sa, mx, a_in, y=a))
            left = self.trans(self.congruence(xy, lambda t: self.multiply(sr, t, z)), lvalue)
            right = self.trans(self.congruence(yz, lambda t: self.multiply(sr, x, t)), rvalue)
            return self.trans(left, self.sym(right))

        law = self.on_triple(carrier, assoc)
        semigroup = self.algebra(9, set_carrier, graph_map, law, G=sr)

        def identity(mx):
            x_is_a = self.singleton_member(sa, same_carrier, x, mx)
            left = self.left(self.ring("zero_values", sa, a_in, mx, x=a, y=x))
            right = self.left(self.ring("zero_values", sa, mx, a_in, y=a))
            to_x = self.sym(x_is_a)
            return self.pair(self.trans(left, to_x), self.trans(right, to_x))

        identity_law = self.gen(self.by_assumption(self.member(x, carrier), identity), "x")
        self.algebra(17, semigroup, a_in, identity_law, G=sr, u=a)
        self.finish_ring("zero_monoid")

        sa, = self.begin_ring("R25")
        singleton, graph, same_carrier, _, addition = self.zero_ring_components(sa)
        reduct = self.additive_structure(sr)
        to_singleton = self.congruence(same_carrier, lambda t: self.op("mag", t, self.op("AddOpr", sr)))
        to_graph = self.congruence(addition, lambda t: self.op("mag", singleton, t))
        reduct_is_point = self.trans(to_singleton, to_graph)
        abelian = self.replace_equal(self.sym(reduct_is_point), self.ring("AG4", sa),
                                      lambda t: self.op("IsAbelianGroup", t))
        monoid = self.ring("zero_monoid", sa)
        a_in = self.replace_equal(self.sym(same_carrier), self.iff_out(self.smem(sa, a), self.refl(a), True),
                                  lambda t: self.member(a, t))

        def distributivity(mx, my, mz):
            xy = self.ring("zero_values", sa, mx, my)
            yz = self.ring("zero_values", sa, my, mz, x=y, y=z)
            xz = self.left(self.ring("zero_values", sa, mx, mz, y=z))
            a_times_z = self.left(self.ring("zero_values", sa, a_in, mz, x=a, y=z))
            x_times_a = self.left(self.ring("zero_values", sa, mx, a_in, y=a))
            aa = self.right(self.ring("zero_values", sa, a_in, a_in, x=a, y=a))
            left_value = self.trans(self.congruence(self.right(yz), lambda t: self.multiply(sr, x, t)), x_times_a)
            left_sum = self.chain(self.congruence(self.left(xy), lambda t: self.add(sr, t, self.multiply(sr, x, z))),
                                  self.congruence(xz, lambda t: self.add(sr, a, t)), aa)
            right_value = self.trans(self.congruence(self.right(xy), lambda t: self.multiply(sr, t, z)), a_times_z)
            right_sum = self.chain(self.congruence(xz, lambda t: self.add(sr, t, self.multiply(sr, y, z))),
                                   self.congruence(self.left(yz), lambda t: self.add(sr, a, t)), aa)
            return self.pair(self.trans(left_value, self.sym(left_sum)), self.trans(right_value, self.sym(right_sum)))

        self.ring("R5", abelian, monoid, self.on_triple(carrier, distributivity), R=sr)
        self.finish_ring("R25")

    def on_triple(self, carrier, derive):
        members = tuple(self.assume(self.member(self.atom(name), carrier)) for name in ("x", "y", "z"))
        result = self.close_many(members, derive(*members))
        for name in ("z", "y", "x"):
            result = self.gen(result, name)
        return result

    def seed_commutative_rings(self):
        R, x, y = map(self.atom, ("R", "x", "y"))
        given, = self.begin_ring("CR1")
        self.left(self.iff_out(self.definition("IsCommRing", R), given))
        self.finish_ring("CR1")

        given, mx, my = self.begin_ring("CR2")
        commutativity = self.right(self.iff_out(self.definition("IsCommRing", R), given))
        self.apply(self.uis(commutativity, x, y), mx, my)
        self.finish_ring("CR2")

        ring, commutativity = self.begin_ring("CR3")
        self.iff_out(self.definition("IsCommRing", R), self.pair(ring, commutativity), True)
        self.finish_ring("CR3")

        sa, = self.begin_ring("CR4")
        a = self.atom("a")
        sr = self.parse("ringStr({}(a), {}(⟨,⟩(⟨,⟩(a, a), a)), {}(⟨,⟩(⟨,⟩(a, a), a)))")
        _, _, same_carrier, _, _ = self.zero_ring_components(sa)
        commutativity = self.on_product(self.carrier(sr), lambda mx, my: self.singleton_commutes(
            sr, a, sa, same_carrier, x, y, mx, my))
        self.ring("CR3", self.ring("R25", sa), commutativity, R=sr)
        self.finish_ring("CR4")


    def seed_ring_homomorphisms(self):
        R, S, T, f, fp, x, y = map(self.atom, ("R", "S", "T", "f", "f′", "x", "y"))
        X, Y, Z = (self.carrier(ring) for ring in (R, S, T))
        reduct_R, reduct_S = self.additive_structure(R), self.additive_structure(S)
        eR = self.op("unit", R)

        def evaluate(graph, argument):
            return self.op("ev", graph, argument)

        for key in ("RH1", "RH2", "RH3", "RH4"):
            given, *members = self.begin_ring(key)
            expanded = self.iff_out(self.definition("IsRingHom", f, R, S), given)
            if key == "RH1":
                self.left(expanded)
            elif key == "RH2":
                self.left(self.right(expanded))
            else:
                laws = self.right(self.right(expanded))
                law = self.left(laws) if key == "RH3" else self.right(laws)
                self.apply(self.uis(law, x, y), *members)
            self.finish_ring(key)

        f_map, identity, additive, multiplicative = self.begin_ring("RH5")
        self.iff_out(self.definition("IsRingHom", f, R, S),
                     self.pair(f_map, self.pair(identity, self.pair(additive, multiplicative))), True)
        self.finish_ring("RH5")

        given, mx = self.begin_ring("RH6")
        f_map = self.ring("RH1", given)
        self.left(self.named(34, self.carrier_is_set(R), self.carrier_is_set(S), f_map, mx, X=X, Y=Y))
        self.finish_ring("RH6")

        ring_R, ring_S, given = self.begin_ring("RH7")
        group_R = self.ring("AG1", self.ring("R1", ring_R), G=reduct_R)
        group_S = self.ring("AG1", self.ring("R1", ring_S, R=S), G=reduct_S)
        sX, sY = self.carrier_is_set(R), self.carrier_is_set(S)
        same_R, same_S = self.ring("AD2", sX), self.ring("AD2", sY, R=S)
        f_map = self.ring("RH1", given)
        reduct_map = self.replace_equal(self.sym(same_R), f_map, lambda t: self.op("IsMap", f, t, Y))
        reduct_map = self.replace_equal(self.sym(same_S), reduct_map,
                                        lambda t: self.op("IsMap", f, self.carrier(reduct_R), t))

        def reduct_law(mx, my):
            mx = self.replace_equal(same_R, mx, lambda t: self.member(x, t))
            my = self.replace_equal(same_R, my, lambda t: self.member(y, t))
            fx, fy = evaluate(f, x), evaluate(f, y)
            return self.chain(
                self.congruence(self.ring("AD1", sX), lambda t: evaluate(f, t)),
                self.ring("RH3", given, mx, my),
                self.sym(self.ring("AD1", sY, R=S, x=fx, y=fy)),
            )

        reduct_additive = self.on_product(self.carrier(reduct_R), reduct_law)
        self.group("H6", group_R, group_S, reduct_map, reduct_additive, G=reduct_R, H=reduct_S)
        self.finish_ring("RH7")

        ring_R, ring_S, given = self.begin_ring("RH8")
        preserves_zero = self.group("H2", self.ring("RH7", ring_R, ring_S, given), G=reduct_R, H=reduct_S)
        self.chain(self.congruence(self.definition("zero", R), lambda t: evaluate(f, t)),
                   preserves_zero, self.sym(self.definition("zero", S)))
        self.finish_ring("RH8")

        ring_R, ring_S, given, mx = self.begin_ring("RH9")
        group_R = self.ring("AG1", self.ring("R1", ring_R), G=reduct_R)
        group_S = self.ring("AG1", self.ring("R1", ring_S, R=S), G=reduct_S)
        reduct_hom = self.ring("RH7", ring_R, ring_S, given)
        same_R = self.ring("AD2", self.carrier_is_set(R))
        mx = self.replace_equal(self.sym(same_R), mx, lambda t: self.member(x, t))
        preserves_inverse = self.group("H7", group_R, group_S, reduct_hom, mx, G=reduct_R, H=reduct_S, g=x)
        self.chain(self.congruence(self.definition("neg", R, x), lambda t: evaluate(f, t)),
                   preserves_inverse, self.sym(self.definition("neg", S, evaluate(f, x))))
        self.finish_ring("RH9")

        ring_R, = self.begin_ring("RH10")
        sX = self.carrier_is_set(R)
        monoid = self.ring("R2", ring_R)
        semigroup = self.algebra(12, monoid, G=R)
        identity = self.op("id", X)
        identity_map = self.named(47, sX, X=X)

        def identity_value(membership, term):
            return self.named(48, sX, membership, X=X, x=term)

        def identity_law(mx, my, operation, member):
            preserves = identity_value(member, operation(R, x, y))
            at_x = self.sym(identity_value(mx, x))
            at_y = self.sym(identity_value(my, y))
            return self.chain(preserves, self.congruence(at_x, lambda t: operation(R, t, y)),
                              self.congruence(at_y, lambda t: operation(R, evaluate(identity, x), t)))

        preserves_unit = identity_value(self.algebra(13, monoid, G=R), eR)
        additive = self.on_product(X, lambda mx, my: identity_law(
            mx, my, self.add, self.ring("R6", ring_R, mx, my)))
        multiplicative = self.on_product(X, lambda mx, my: identity_law(
            mx, my, self.multiply, self.algebra(7, semigroup, mx, my, G=R)))
        self.ring("RH5", identity_map, preserves_unit, additive, multiplicative, f=identity, S=R)
        self.finish_ring("RH10")

        ring_R, first, second = self.begin_ring("RH11")
        monoid = self.ring("R2", ring_R)
        semigroup = self.algebra(12, monoid, G=R)
        maps = (self.carrier_is_set(R), self.carrier_is_set(S), self.carrier_is_set(T),
                self.ring("RH1", first), self.ring("RH1", second, f=fp, R=S, S=T))
        map_terms = {"X": X, "Y": Y, "Z": Z, "g": fp}
        composite = self.op("∘", fp, f)
        composition_map = self.named(42, *maps, **map_terms)

        def composite_value(membership, term):
            return self.named(43, *maps, membership, x=term, **map_terms)

        preserves_unit = self.chain(composite_value(self.algebra(13, monoid, G=R), eR),
                                     self.congruence(self.ring("RH2", first), lambda t: evaluate(fp, t)),
                                     self.ring("RH2", second, f=fp, R=S, S=T))

        def composite_law(mx, my, operation, member, rule):
            fx, fy = evaluate(f, x), evaluate(f, y)
            cx = self.sym(composite_value(mx, x))
            cy = self.sym(composite_value(my, y))
            in_Sx = self.ring("RH6", first, mx)
            in_Sy = self.ring("RH6", first, my, x=y)
            return self.chain(
                composite_value(member, operation(R, x, y)),
                self.congruence(self.ring(rule, first, mx, my), lambda t: evaluate(fp, t)),
                self.ring(rule, second, in_Sx, in_Sy, f=fp, R=S, S=T, x=fx, y=fy),
                self.congruence(cx, lambda t: operation(T, t, evaluate(fp, fy))),
                self.congruence(cy, lambda t: operation(T, evaluate(composite, x), t)),
            )

        additive = self.on_product(X, lambda mx, my: composite_law(
            mx, my, self.add, self.ring("R6", ring_R, mx, my), "RH3"))
        multiplicative = self.on_product(X, lambda mx, my: composite_law(
            mx, my, self.multiply, self.algebra(7, semigroup, mx, my, G=R), "RH4"))
        self.ring("RH5", composition_map, preserves_unit, additive, multiplicative, f=composite, S=T)
        self.finish_ring("RH11")
