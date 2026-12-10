"""Validated proofs of invertible elements, inverses and groups."""

from dem.db.seeds._variable_pool import ensure_variable, get_variable
from dem.db.seeds.public_algebra import AlgebraProofs, ONE_POINT
from dem.db.seeds.public_groups_data import (
    ABELIAN_DEFINITIONS, ABELIAN_STATEMENTS, DEFINITIONS, RELATION_AT_S, STATEMENTS,
    THEOREM_NAMES as LEGACY_THEOREM_NAMES,
)
from dem.db.seeds.public_grothendieck_data import GROTH_DEFINITIONS, GROUPS_STATEMENTS
from dem.db.seeds.public_quotient_groups_data import A_PROOFS, B_PROOFS, DEFINITIONS_A, DEFINITIONS_B
from dem.db.seeds.public_zfc import THEOREM_NAMES as ZF
from dem.db.seeds.public_set_tools import completed
from dem.errors import ValidationError
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService


THEOREM_NAMES = LEGACY_THEOREM_NAMES + tuple(
    row[0] for row in (ABELIAN_STATEMENTS | A_PROOFS | B_PROOFS | GROUPS_STATEMENTS).values()
)


def register_definitions(session, rows=None):
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    for name in ("N", "n", "M"):
        ensure_variable(session, name)
    rows = DEFINITIONS if rows is None else rows
    for name, kind, parameters, body, latex in rows:
        ids = tuple(get_variable(session, parameter).id for parameter in parameters)
        birth_package = "rings" if name == "IsAbelianGroup" else "groups"
        key = f"dem.public.{birth_package}::{name}"
        formula = formulas.register(formulas.parse_text(body)[0])
        definitions.register(
            kind(name, ids, formula.id, latex_template=latex),
            public_id_keys=DefinitionPublicIdKeys(key, key, key),
        )


def seed_public_groups(session):
    from dem.db.seeds.public_grothendieck import GrothendieckProofs
    from dem.db.seeds.public_quotient_groups import QuotientGroupProofs

    quotient_definitions = DEFINITIONS_A + DEFINITIONS_B
    names = tuple(name for name, *_ in DEFINITIONS + ABELIAN_DEFINITIONS + quotient_definitions + GROTH_DEFINITIONS)
    if completed(session, THEOREM_NAMES, tuple(f"{name} 定義公理" for name in names), (), names):
        return
    register_definitions(session)
    register_definitions(session, ABELIAN_DEFINITIONS + quotient_definitions + GROTH_DEFINITIONS)
    proofs = GroupProofs(session, "groups")
    proofs.seed()
    proofs.seed_abelian_groups()
    proofs.seed_abelian_normal_subgroup()
    QuotientGroupProofs(session, "groups").seed()
    GrothendieckProofs(session, "groups").seed()


class GroupProofs(AlgebraProofs):
    def group(self, key, *args, **terms):
        return self.cite(STATEMENTS[key][0], terms=terms, args=args)

    def begin_group(self, key):
        return self.start(tuple(map(self.parse, STATEMENTS[key][1])))

    def finish_group(self, key):
        name, premises, conclusion = STATEMENTS[key]
        if key in ("relation_set", "relation_membership"):
            conclusion = conclusion.replace(RELATION_AT_S, self.relation_dss())
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))
        self.start()

    def inverse(self, S, g):
        return self.op("inv", S, g)

    def invertible(self, S, g):
        return self.op("IsInvertible", S, g)

    def seed(self):
        self.seed_basic()
        self.seed_inverse_relation()
        self.seed_inverse_values()
        self.seed_inverse_calculations()
        self.seed_groups()
        self.seed_cancellation()
        self.seed_singleton()
        self.seed_homomorphisms()
        self.seed_subgroups()
        self.seed_normal_subgroups()
        self.seed_kernel_definition()
        self.seed_kernel_closure()
        self.seed_kernel_injectivity()
        self.seed_kernel_examples()

    def abelian(self, key, *args, **terms):
        return self.cite(ABELIAN_STATEMENTS[key][0], terms=terms, args=args)

    def begin_abelian(self, key):
        return self.start(tuple(map(self.parse, ABELIAN_STATEMENTS[key][1])))

    def finish_abelian(self, key):
        name, premises, conclusion = ABELIAN_STATEMENTS[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)),
                    public_id_key=f"dem.public.rings::{name}")
        self.start()

    def seed_abelian_groups(self):
        G, x, y, a = map(self.atom, ("G", "x", "y", "a"))
        given, = self.begin_abelian("AG1")
        self.left(self.iff_out(self.definition("IsAbelianGroup", G), given))
        self.finish_abelian("AG1")

        given, mx, my = self.begin_abelian("AG2")
        commutativity = self.right(self.iff_out(self.definition("IsAbelianGroup", G), given))
        self.apply(self.uis(commutativity, x, y), mx, my)
        self.finish_abelian("AG2")

        group, commutativity = self.begin_abelian("AG3")
        self.iff_out(self.definition("IsAbelianGroup", G), self.pair(group, commutativity), True)
        self.finish_abelian("AG3")

        sa, = self.begin_abelian("AG4")
        singleton, graph = self.parts(self.parse("mag({}(a), {}(⟨,⟩(⟨,⟩(a, a), a)))"))
        point = self.op("mag", singleton, graph)
        singleton_carrier = self.algebra(1, self.set_single(a), self.set_single(self.parts(graph)[0]),
                                         X=singleton, m=graph)
        commutativity = self.on_product(self.carrier(point), lambda mx, my: self.singleton_commutes(
            point, a, sa, singleton_carrier, x, y, mx, my))
        self.abelian("AG3", self.group(27, sa), commutativity, G=point)
        self.finish_abelian("AG4")

    def seed_abelian_normal_subgroup(self):
        G, S, g, n = map(self.atom, ("G", "S", "g", "n"))
        abelian, subgroup = self.begin_abelian("AG5")
        group = self.abelian("AG1", abelian)
        monoid = self.group(16, group)
        semigroup = self.algebra(12, monoid)

        def normal(mg, mn):
            in_carrier = self.group("SG6", subgroup, mn, x=n)
            inverse = self.inverse(G, g)
            inv_member = self.group(19, group, mg)
            value = self.chain(
                self.congruence(self.abelian("AG2", abelian, mg, in_carrier, x=g, y=n),
                                lambda t: self.multiply(G, t, inverse)),
                self.algebra(8, semigroup, in_carrier, mg, inv_member, x=n, y=g, z=inverse),
                self.congruence(self.group(20, group, mg), lambda t: self.multiply(G, n, t)),
                self.algebra(15, monoid, in_carrier, x=n),
            )
            return self.replace_equal(self.sym(value), mn, lambda t: self.member(t, S))

        self.group("NS3", subgroup, self.on_conjugates(G, S, normal), N=S)
        self.finish_abelian("AG5")

    def seed_basic(self):
        G, g, h, k = map(self.atom, ("S", "g", "h", "k"))
        for key, project in ((1, self.left), (2, self.right)):
            given, = self.begin_group(key)
            project(self.iff_out(self.definition("IsInvertible", G, g), given))
            self.finish_group(key)

        mg, mh, right, left = self.begin_group(3)
        definition = self.definition("IsInvertible", G, g)
        body = self.parts(self.parts(self.tokens(definition))[1])[1]
        witness = self.ei(self.pair(mh, self.pair(right, left)), "h", self.opened(body, "h"), h)
        self.iff_out(definition, self.pair(mg, witness), True)
        self.finish_group(3)

        monoid, mg, mh, mk, left, right = self.begin_group(4)
        semigroup = self.algebra(12, monoid, G=G)
        self.chain(
            self.sym(self.algebra(15, monoid, mh, x=h, G=G)),
            self.congruence(self.sym(right), lambda u: self.multiply(G, h, u)),
            self.sym(self.algebra(8, semigroup, mh, mg, mk, x=h, y=g, z=k, G=G)),
            self.congruence(left, lambda u: self.multiply(G, u, k)),
            self.algebra(14, monoid, mk, x=k, G=G),
        )
        self.finish_group(4)

    def relation_dss(self):
        return (DEFINITIONS[1][3].removeprefix("ev(").removesuffix(", g)")
                .replace("Car(G)", "Car(S)").replace("op(G,", "op(S,").replace("unit(G)", "unit(S)"))

    def relation_term(self):
        return self.parse(self.relation_dss())

    def relation_witness(self, witness):
        mx = self.left(witness)
        rest = self.right(witness)
        my = self.left(rest)
        rest = self.right(rest)
        right = self.left(rest)
        rest = self.right(rest)
        return mx, my, right, self.left(rest), self.right(rest)

    def seed_inverse_relation(self):
        G, q, x, y, a, b, v = map(self.atom, ("S", "q", "x", "y", "a", "b", "v"))
        S, e = self.op("Car", G), self.op("unit", G)
        relation = self.relation_term()
        body = self.opened(relation, "q")
        square = self.square(S)

        sS, = self.begin_group("relation_set")
        cartesian = self.named(10, sS, sS, X=S, Y=S)
        criterion = self.ui(cartesian, q)

        def bound(witness):
            mx, my, _, _, equal = self.relation_witness(witness)
            pair = self.relation_pair(equal, x, y)
            swapped = pair == self.ordered(y, x)
            first, second = (my, mx) if swapped else (mx, my)
            u, w = (y, x) if swapped else (x, y)
            cartesian_body = self.parts(self.tokens(criterion))[1]
            # A fresh outer binder avoids capturing a variable in the swapped case.
            inner = self.opened(cartesian_body, "a")
            fact = self.pair(first, self.pair(second, equal))
            second_exists = self.ei(fact, "b", self.conj(self.member(u, S), self.conj(
                                        self.member(b, S), self.eq(q, self.ordered(u, b)))), w)
            return self.iff_out(criterion, self.ei(second_exists, "a", inner, u), True)

        def restrict(condition):
            bounded = self.using_witness(condition, "x", lambda outer: self.using_witness(outer, "y", bound))
            return self.pair(bounded, condition)

        restricted = self.conj(self.member(q, square), body)
        pointwise = self.iff_in(self.by_assumption(body, restrict), self.by_assumption(restricted, self.right))
        equal = self.mp(self.ax("ZF内包項外延性公理図式", {
            "φ¹": (body, ("q",)), "ψ¹": (restricted, ("q",)),
        }), self.gen(pointwise, "q"))
        separated = self.mp(self.ui(self.ax("ZF分出公理図式", {"φ¹": (body, ("q",))}), square),
                            self.named(9, sS, sS, X=S, Y=S))
        self.transport(self.sym(equal), separated, "v", self.isset(v))
        self.finish_group("relation_set")

        sS, sx, sy = self.begin_group("relation_membership")
        square_set = self.group("relation_set", sS)
        ordered = self.ordered(x, y)
        criterion = self.comprehension("q", body, ordered, axiom="ZF内包項所属公理図式", sethood=square_set)
        exists = self.parts(self.parts(self.tokens(criterion))[1])[1]
        wanted = self.conj(self.member(x, S), self.conj(self.member(y, S), self.conj(
            self.eq(self.multiply(G, x, y), e), self.eq(self.multiply(G, y, x), e),
        )))

        def forward(member):
            witnesses = self.right(self.iff_out(criterion, member))

            def from_pair(witness):
                ma, mb, right, left, equal = self.relation_witness(witness)
                swapped = self.relation_pair(equal, a, b) == self.ordered(b, a)
                first, second = (b, a) if swapped else (a, b)
                mx, my = (mb, ma) if swapped else (ma, mb)
                if swapped:
                    right, left = left, right
                same = self.cite("ZF:順序対の成分一致",
                                 terms={"a": x, "b": y, "c": first, "d": second},
                                 args=(sx, sy, self.set_member(mx), self.set_member(my), equal))
                first_eq, second_eq = self.sym(self.left(same)), self.sym(self.right(same))
                mx = self.transport(first_eq, mx, "v", self.member(v, S))
                my = self.transport(second_eq, my, "v", self.member(v, S))
                right = self.transport(first_eq, right, "v", self.eq(self.multiply(G, v, second), e))
                right = self.transport(second_eq, right, "v", self.eq(self.multiply(G, x, v), e))
                left = self.transport(first_eq, left, "v", self.eq(self.multiply(G, second, v), e))
                left = self.transport(second_eq, left, "v", self.eq(self.multiply(G, v, x), e))
                return self.pair(mx, self.pair(my, self.pair(right, left)))

            return self.using_witness(witnesses, "a", lambda outer: self.using_witness(outer, "b", from_pair))

        def backward(condition):
            mx, tail = self.left(condition), self.right(condition)
            my, laws = self.left(tail), self.right(tail)
            right, left = self.left(laws), self.right(laws)
            inner = self.opened(exists, "a")
            candidate = self.opened(inner, "b")
            _, rest = self.parts(candidate)
            _, rest = self.parts(rest)
            _, rest = self.parts(rest)
            _, equality = self.parts(rest)
            _, pair = self.parts(equality)
            u, w = x, y
            if pair == self.ordered(b, a):
                u, w = y, x
                mx, my, right, left = my, mx, left, right
            inner_at_u = self.instantiate_outer(exists, u)
            candidate = self.opened(inner_at_u, "b")
            fact = self.pair(mx, self.pair(my, self.pair(right, self.pair(left, self.refl(ordered)))))
            witnessed = self.ei(self.ei(fact, "b", candidate, w), "a", inner, u)
            element = self.element(self.set_ordered(x, y))
            return self.iff_out(criterion, self.pair(element, witnessed), True)

        self.iff_in(self.by_assumption(self.member(ordered, relation), forward),
                    self.by_assumption(wanted, backward))
        self.finish_group("relation_membership")

    def relation_pair(self, equality, first, second):
        _, pair = self.parts(self.tokens(equality))
        if pair not in (self.ordered(first, second), self.ordered(second, first)):
            raise ValidationError("Unexpected coordinates of the inverse relation")
        return pair

    def instantiate_outer(self, formula, term):
        # Open the outer binder with a fresh variable, then substitute the term.
        from dem.services.proof import apply_substitution_pure
        return apply_substitution_pure(self.opened(formula, "a"), {},
                                       {self.symbols["a"].id: term}, self.meta)


    def inverse_witness(self, witness):
        mh = self.left(witness)
        laws = self.right(witness)
        return mh, self.left(laws), self.right(laws)

    def in_inverse_relation(self, sS, sg, sh, g, h):
        return self.group("relation_membership", sS, sg, sh, x=g, y=h)

    def coordinates(self, i):
        mg = self.left(i)
        rest = self.right(i)
        mh, laws = self.left(rest), self.right(rest)
        return mg, mh, self.left(laws), self.right(laws)

    def seed_inverse_values(self):
        G, g, h, w, v = map(self.atom, ("S", "g", "h", "w", "v"))
        S, e = self.op("Car", G), self.op("unit", G)
        relation = self.relation_term()

        monoid, mg, mh, right, left = self.begin_group(5)
        sS = self.algebra(5, self.algebra(12, monoid, G=G), G=G)
        sg, sh = self.set_member(mg), self.set_member(mh)
        entered = self.iff_out(self.in_inverse_relation(sS, sg, sh, g, h),
                               self.pair(mg, self.pair(mh, self.pair(right, left))), True)

        def unique(candidate):
            data = self.iff_out(self.in_inverse_relation(sS, sg, self.left(candidate), g, w),
                                self.right(candidate))
            _, mw, at_w, _ = self.coordinates(data)
            equal = self.group(4, monoid, mg, mh, mw, left, at_w, k=w)
            return self.sym(equal)

        candidates = self.conj(self.isset(w), self.member(self.ordered(g, w), relation))
        only = self.gen(self.by_assumption(candidates, unique), "w")
        value = self.named(31, sg, sh, entered, only, f=relation, x=g, y=h)
        self.trans(self.definition("inv", G, g), value)
        self.finish_group(5)

        sS, not_invertible = self.begin_group(6)
        candidate = lambda k: self.conj(self.isset(k), self.member(self.ordered(g, k), relation))
        defined = self.conj(self.isset(g), self.quant("∃!", "h", candidate(h)))

        def refute(assumption):
            sg, unique = self.left(assumption), self.right(assumption)
            exists = self.cite("一意存在:存在", {"φ¹": (candidate(h), ("h",))}, args=(unique,))

            def contradiction(witness):
                data = self.iff_out(self.in_inverse_relation(sS, sg, self.left(witness), g, h),
                                    self.right(witness))
                return self.not_out(not_invertible, self.group(3, *self.coordinates(data)))

            return self.using_witness(exists, "h", contradiction)

        empty = self.named(32, self.not_in(self.by_assumption(defined, refute)), f=relation, x=g)
        self.trans(self.definition("inv", G, g), empty)
        self.finish_group(6)

        targets = (self.member(v, S), self.eq(self.multiply(G, g, v), e), self.eq(self.multiply(G, v, g), e))
        for key, target in zip((7, 8, 9), targets, strict=True):
            monoid, invertible = self.begin_group(key)
            mg = self.group(1, invertible)
            exists = self.group(2, invertible)

            def transfer(witness):
                mh, right, left = self.inverse_witness(witness)
                equal = self.group(5, monoid, mg, mh, right, left)
                return self.transport(self.sym(equal), (mh, right, left)[key - 7], "v", target)

            self.using_witness(exists, "h", transfer)
            self.finish_group(key)

    def seed_inverse_calculations(self):
        G, g, h = map(self.atom, ("S", "g", "h"))
        e = self.op("unit", G)
        inverse_g, inverse_h = (self.inverse(G, variable) for variable in (g, h))
        for key in (10, 11):
            monoid, = self.begin_group(key)
            me = self.algebra(13, monoid, G=G)
            identity = self.algebra(14, monoid, me, x=e, G=G)
            if key == 10:
                self.group(3, me, me, identity, identity, g=e, h=e)
            else:
                self.group(5, monoid, me, me, identity, identity, g=e, h=e)
            self.finish_group(key)

        for key in (12, 13):
            monoid, given = self.begin_group(key)
            mg = self.group(1, given)
            inverse_in = self.group(7, monoid, given)
            right = self.group(9, monoid, given)
            left = self.group(8, monoid, given)
            if key == 12:
                self.group(3, inverse_in, mg, right, left, g=inverse_g, h=g)
            else:
                self.group(5, monoid, inverse_in, mg, right, left, g=inverse_g, h=g)
            self.finish_group(key)

        for key, reverse in (("right_law", False), ("left_law", True)):
            monoid, first, second = self.begin_group(key)
            terms = (g, h, inverse_h, inverse_g)
            members = (self.group(1, first), self.group(1, second, g=h),
                       self.group(7, monoid, second, g=h), self.group(7, monoid, first))
            if reverse:
                # (h⁻¹·g⁻¹)(g·h)
                terms = (inverse_h, inverse_g, g, h)
                members = (members[2], members[3], members[0], members[1])
                middle = self.group(9, monoid, first)
                ends = self.group(9, monoid, second, g=h)
            else:
                middle = self.group(8, monoid, second, g=h)
                ends = self.group(8, monoid, first)
            self.inverse_law(monoid, G, terms, members, middle, ends)
            self.finish_group(key)

        for key in (14, 15):
            monoid, first, second = self.begin_group(key)
            semigroup = self.algebra(12, monoid, G=G)
            xy = self.algebra(7, semigroup, self.group(1, first), self.group(1, second, g=h), G=G, x=g, y=h)
            opposite = self.algebra(7, semigroup, self.group(7, monoid, second, g=h),
                                    self.group(7, monoid, first), G=G, x=inverse_h, y=inverse_g)
            right = self.group("right_law", monoid, first, second)
            left = self.group("left_law", monoid, first, second)
            x, y = self.multiply(G, g, h), self.multiply(G, inverse_h, inverse_g)
            if key == 14:
                self.group(3, xy, opposite, right, left, g=x, h=y)
            else:
                self.group(5, monoid, xy, opposite, right, left, g=x, h=y)
            self.finish_group(key)

    def inverse_law(self, monoid, G, terms, members, middle, ends):
        a, b, c, d = terms
        ma, mb, mc, md = members
        semigroup = self.algebra(12, monoid, G=G)
        ab = self.multiply(G, a, b)
        mab = self.algebra(7, semigroup, ma, mb, x=a, y=b, G=G)
        reassociate = self.sym(self.algebra(8, semigroup, mab, mc, md, x=ab, y=c, z=d, G=G))
        shift = self.congruence(self.algebra(8, semigroup, ma, mb, mc, x=a, y=b, z=c, G=G),
                                lambda x: self.multiply(G, x, d))
        eliminate = self.congruence(middle, lambda x: self.multiply(G, self.multiply(G, a, x), d))
        unit = self.congruence(self.algebra(15, monoid, ma, x=a, G=G), lambda x: self.multiply(G, x, d))
        return self.chain(reassociate, shift, eliminate, unit, ends)

    def seed_groups(self):
        G, g, h = map(self.atom, ("G", "g", "h"))
        carrier = self.op("Car", G)
        given, = self.begin_group(16)
        self.left(self.iff_out(self.definition("IsGroup", G), given))
        self.finish_group(16)

        for key in (19, 20, 21):
            given, mg = self.begin_group(key)
            facts = self.iff_out(self.definition("IsGroup", G), given)
            values = self.mp(self.ui(self.right(facts), g), mg)
            if key == 19:
                self.left(values)
            elif key == 20:
                self.left(self.right(values))
            else:
                self.right(self.right(values))
            self.finish_group(key)

        given, mg = self.begin_group(17)
        self.group(3, mg, *(self.group(key, given, mg) for key in (19, 20, 21)),
                   S=G, h=self.inverse(G, g))
        self.finish_group(17)

        monoid, every = self.begin_group(18)
        self.iff_out(self.definition("IsGroup", G), self.pair(monoid, every), True)
        self.finish_group(18)

        monoid, every = self.begin_group("invertible_intro")
        mg = self.assume(self.member(g, carrier))
        invertible = self.mp(self.ui(every, g), mg)
        mi, right, left = (self.group(key, monoid, invertible, S=G) for key in (7, 8, 9))
        self.group(18, monoid, self.gen(self.close(mg, self.pair(mi, self.pair(right, left))), "g"))
        self.finish_group("invertible_intro")

        for key, source in ((22, 13), (23, 15)):
            given, mg, *other = self.begin_group(key)
            monoid = self.group(16, given)
            first = self.group(17, given, mg)
            extra = (self.group(17, given, other[0], g=h),) if other else ()
            self.group(source, monoid, first, *extra, S=G)
            self.finish_group(key)

    def undo_left(self, monoid, semigroup, g, inverse, mg, mi, x, mx, left_law, G):
        associativity = self.algebra(8, semigroup, mi, mg, mx, G=G, x=inverse, y=g, z=x)
        eliminate = self.congruence(left_law, lambda t: self.multiply(G, t, x))
        unit = self.algebra(14, monoid, mx, G=G, x=x)
        return self.chain(self.sym(unit), self.sym(eliminate), associativity)

    def undo_right(self, monoid, semigroup, g, inverse, mg, mi, x, mx, right_law, G):
        associativity = self.algebra(8, semigroup, mx, mg, mi, G=G, x=x, y=g, z=inverse)
        eliminate = self.congruence(right_law, lambda t: self.multiply(G, x, t))
        unit = self.algebra(15, monoid, mx, G=G, x=x)
        return self.chain(self.sym(unit), self.sym(eliminate), self.sym(associativity))

    def seed_cancellation(self):
        G, g, h, x, y = map(self.atom, ("G", "g", "h", "x", "y"))
        inverse = self.inverse(G, g)
        for key in (24, 25, 26):
            given, mg, mx, my, *equation = self.begin_group(key)
            monoid = self.group(16, given)
            semigroup = self.algebra(12, monoid, G=G)
            mi = self.group(19, given, mg)
            left = key != 25
            law = self.group(21 if left else 20, given, mg)
            undo = self.undo_left if left else self.undo_right
            context = (lambda u: self.multiply(G, inverse, u)) if left else (lambda u: self.multiply(G, u, inverse))
            if key != 26:
                first = undo(monoid, semigroup, g, inverse, mg, mi, x, mx, law, G)
                second = undo(monoid, semigroup, g, inverse, mg, mi, y, my, law, G)
                self.chain(first, self.congruence(equation[0], context), self.sym(second))
            else:
                mh, mx = mx, my
                forward_equation = self.eq(self.multiply(G, g, x), h)
                reverse_equation = self.eq(x, self.multiply(G, inverse, h))
                first = undo(monoid, semigroup, g, inverse, mg, mi, x, mx, law, G)
                forward = self.by_assumption(forward_equation, lambda p: self.trans(first, self.congruence(p, context)))

                def solve(equal):
                    right_law = self.group(20, given, mg)
                    expanded = self.congruence(equal, lambda t: self.multiply(G, g, t))
                    regrouped = self.sym(self.algebra(8, semigroup, mg, mi, mh, G=G, x=g, y=inverse, z=h))
                    eliminate = self.congruence(right_law, lambda t: self.multiply(G, t, h))
                    return self.chain(expanded, regrouped, eliminate, self.algebra(14, monoid, mh, G=G, x=h))

                self.iff_in(forward, self.by_assumption(reverse_equation, solve))
            self.finish_group(key)

    def seed_singleton(self):
        a, g, v = map(self.atom, ("a", "g", "v"))
        G = self.parse(ONE_POINT)
        singleton, graph = self.parts(G)
        carrier = self.op("Car", G)
        sa, = self.begin_group(27)
        monoid = self.algebra(18, sa)
        unit = self.algebra(19, sa)
        same = self.algebra(1, self.set_single(a), self.set_single(self.parts(graph)[0]), X=singleton, m=graph)
        invertible = self.group(10, monoid, S=G)
        invertible = self.transport(unit, invertible, "v", self.invertible(G, v))

        def at_member(mg):
            mg = self.transport(same, mg, "v", self.member(g, v))
            equal = self.iff_out(self.smem(sa, g), mg)
            return self.transport(self.sym(equal), invertible, "v", self.invertible(G, v))

        every = self.gen(self.by_assumption(self.member(g, carrier), at_member), "g")
        self.group("invertible_intro", monoid, every, G=G)
        self.finish_group(27)

    def seed_homomorphisms(self):
        G, H, K, f, fp, g, x, y = map(self.atom, ("G", "H", "K", "f", "f′", "g", "x", "y"))
        v = self.atom("v")
        X, Y, Z = (self.op("Car", structure) for structure in (G, H, K))
        eG, eH, eK = (self.op("unit", structure) for structure in (G, H, K))
        def ev(graph, term):
            return self.op("ev", graph, term)

        for key in ("H1", "H2", "H3"):
            given, *members = self.begin_group(key)
            expanded = self.iff_out(self.definition("IsGroupHom", f, G, H), given)
            if key == "H1":
                self.left(expanded)
            else:
                laws = self.right(expanded)
                if key == "H2":
                    self.left(laws)
                else:
                    self.apply(self.uis(self.right(laws), x, y), *members)
            self.finish_group(key)

        map_, unit, multiplicative = self.begin_group("H4")
        self.iff_out(self.definition("IsGroupHom", f, G, H), self.pair(map_, self.pair(unit, multiplicative)), True)
        self.finish_group("H4")

        given, mx = self.begin_group("H5")
        map_ = self.group("H1", given)
        self.left(self.named(34, self.carrier_is_set(G), self.carrier_is_set(H), map_, mx, X=X, Y=Y))
        self.finish_group("H5")

        groupG, groupH, map_, multiplicative = self.begin_group("H6")
        monoidG, monoidH = self.group(16, groupG), self.group(16, groupH, G=H)
        e_in_G, e_in_H = self.algebra(13, monoidG), self.algebra(13, monoidH, G=H)
        sX = self.algebra(5, self.algebra(12, monoidG))
        sY = self.algebra(5, self.algebra(12, monoidH, G=H), G=H)
        image_e = ev(f, eG)
        image_in = self.left(self.named(34, sX, sY, map_, e_in_G, X=X, Y=Y, x=eG))
        square = self.apply(self.uis(multiplicative, eG, eG), e_in_G, e_in_G)
        source = self.algebra(14, monoidG, e_in_G, x=eG)
        target = self.algebra(14, monoidH, image_in, G=H, x=image_e)
        equal = self.chain(self.sym(square), self.congruence(source, lambda t: ev(f, t)), self.sym(target))
        preserves_unit = self.group(25, groupH, image_in, image_in, e_in_H, equal, G=H,
                                    g=image_e, x=image_e, y=eH)
        self.group("H4", map_, preserves_unit, multiplicative)
        self.finish_group("H6")

        groupG, groupH, given, mg = self.begin_group("H7")
        ig = self.inverse(G, g)
        mig = self.group(19, groupG, mg)
        image, image_inverse = ev(f, g), ev(f, ig)
        image_in = self.group("H5", given, mg, x=g)
        image_inverse_in = self.group("H5", given, mig, x=ig)
        preserves_unit = self.group("H2", given)
        right = self.group("H3", given, mg, mig, x=g, y=ig)
        left = self.group("H3", given, mig, mg, x=ig, y=g)
        right = self.chain(self.sym(right), self.congruence(self.group(20, groupG, mg), lambda t: ev(f, t)),
                           preserves_unit)
        left = self.chain(self.sym(left), self.congruence(self.group(21, groupG, mg), lambda t: ev(f, t)),
                          preserves_unit)
        inverse = self.group(5, self.group(16, groupH, G=H), image_in, image_inverse_in, right, left,
                             S=H, g=image, h=image_inverse)
        self.sym(inverse)
        self.finish_group("H7")

        monoid, = self.begin_group("H8")
        semigroup = self.algebra(12, monoid)
        sX = self.algebra(5, semigroup)
        identity = self.op("id", X)
        map_ = self.named(47, sX, X=X)

        def identity_at(belongs, term):
            return self.named(48, sX, belongs, X=X, x=term)

        unit = identity_at(self.algebra(13, monoid), eG)

        def identity_product(mx, my):
            pair = self.multiply(G, x, y)
            at_pair = identity_at(self.algebra(7, semigroup, mx, my), pair)
            at_x, at_y = identity_at(mx, x), identity_at(my, y)
            first = self.congruence(self.sym(at_x), lambda t: self.multiply(G, t, y))
            second = self.congruence(self.sym(at_y), lambda t: self.multiply(G, ev(identity, x), t))
            return self.chain(at_pair, first, second)

        multiplicative = self.on_product(X, identity_product)
        self.group("H4", map_, unit, multiplicative, f=identity, H=G)
        self.finish_group("H8")

        monoid, first, second = self.begin_group("H9")
        semigroup = self.algebra(12, monoid)
        sX, sY, sZ = self.algebra(5, semigroup), self.carrier_is_set(H), self.carrier_is_set(K)
        map_f = self.group("H1", first)
        map_fp = self.group("H1", second, f=fp, G=H, H=K)
        composite = self.op("∘", fp, f)
        substitutions = {"X": X, "Y": Y, "Z": Z, "g": fp}
        maps = (sX, sY, sZ, map_f, map_fp)
        map_ = self.named(42, *maps, **substitutions)

        def composite_at(belongs, term):
            return self.named(43, *maps, belongs, x=term, **substitutions)

        unit_f = self.group("H2", first)
        unit_fp = self.group("H2", second, f=fp, G=H, H=K)
        unit = self.chain(composite_at(self.algebra(13, monoid), eG),
                          self.congruence(unit_f, lambda t: ev(fp, t)), unit_fp)

        def composite_product(mx, my):
            source_product = self.multiply(G, x, y)
            at_product = composite_at(self.algebra(7, semigroup, mx, my), source_product)
            product_f = self.group("H3", first, mx, my)
            fx = self.group("H5", first, mx)
            fy = self.group("H5", first, my, x=y)
            product_fp = self.group("H3", second, fx, fy, f=fp, G=H, H=K, x=ev(f, x), y=ev(f, y))
            at_x, at_y = composite_at(mx, x), composite_at(my, y)
            first_coordinate = self.congruence(self.sym(at_x), lambda t: self.multiply(K, t, ev(fp, ev(f, y))))
            second_coordinate = self.congruence(self.sym(at_y), lambda t: self.multiply(K, ev(composite, x), t))
            return self.chain(at_product, self.congruence(product_f, lambda t: ev(fp, t)),
                              product_fp, first_coordinate, second_coordinate)

        multiplicative = self.on_product(X, composite_product)
        self.group("H4", map_, unit, multiplicative, f=composite, H=K)
        self.finish_group("H9")

        self.seed_constant_map()
        self.seed_trivial_homomorphism()

    def seed_constant_map(self):
        G, H, x, y, w, q, v = map(self.atom, ("G", "H", "x", "y", "w", "q", "v"))
        X, Y = self.op("Car", G), self.op("Car", H)
        eH = self.op("unit", H)
        singleton = self.single(eH)
        graph = self.op("×", X, singleton)
        cartesian = self.op("×", X, Y)
        groupG, groupH = self.begin_group("constant_map")
        monoidG, monoidH = self.group(16, groupG), self.group(16, groupH, G=H)
        semigroupG, semigroupH = self.algebra(12, monoidG), self.algebra(12, monoidH, G=H)
        sX, sY = self.algebra(5, semigroupG), self.algebra(5, semigroupH, G=H)
        e_in = self.algebra(13, monoidH, G=H)
        se = self.set_member(e_in)
        ssingleton = self.set_single(eH)
        pset = self.named(9, sX, ssingleton, X=X, Y=singleton)
        pair_in_graph = self.named(10, sX, ssingleton, X=X, Y=singleton)
        pair_in_product = self.named(10, sX, sY, X=X, Y=Y)

        def into_product(belongs):
            exists = self.iff_out(self.ui(pair_in_graph, q), belongs)

            def coordinates(fact):
                mx, tail = self.left(fact), self.right(fact)
                my, equality = self.left(tail), self.right(tail)
                equal = self.iff_out(self.smem(se, y), my)
                in_Y = self.transport(self.sym(equal), e_in, "v", self.member(v, Y))
                witness = self.product_witness(q, X, Y, x, y, mx, in_Y, equality)
                return self.iff_out(self.ui(pair_in_product, q), witness, True)

            return self.using_witness(exists, "x", lambda outer: self.using_witness(outer, "y", coordinates))

        subset = self.subset_in(graph, cartesian,
                                self.gen(self.by_assumption(self.member(q, graph), into_product), "q"))
        relation = self.iff_out(self.definition("IsRelation", graph, X, Y), self.pair(pset, subset), True)
        e_in_singleton = self.iff_out(self.smem(se, eH), self.refl(eH), True)

        def constant_pair(belongs, argument):
            criterion = self.named(11, sX, ssingleton, self.set_member(belongs), se,
                                   X=X, Y=singleton, a=argument, b=eH)
            return self.iff_out(criterion, self.pair(belongs, e_in_singleton), True)

        def only_value(candidate):
            sw, hit = self.left(candidate), self.right(candidate)
            sx = self.set_member(mx)
            criterion = self.named(11, sX, ssingleton, sx, sw, X=X, Y=singleton, a=x, b=w)
            is_singleton = self.right(self.iff_out(criterion, hit))
            return self.iff_out(self.smem(se, w), is_singleton)

        mx = self.assume(self.member(x, X))
        hit = constant_pair(mx, x)

        def unique(candidate):
            my, edge = self.left(candidate), self.right(candidate)
            return self.mp(only, self.pair(self.set_member(my), edge))

        condition = self.conj(self.isset(w), self.member(self.ordered(x, w), graph))
        only = self.by_assumption(condition, only_value)
        value = self.value(graph, Y, x, w)
        unique = self.gen(self.by_assumption(value, unique), "w")
        exactly_one = self.cite("一意存在:導入", {"φ¹": (value, ("w",))}, {"t": eH},
                                args=(self.pair(e_in, hit), unique))
        self.iff_out(self.definition("IsMap", graph, X, Y),
                     self.pair(relation, self.gen(self.close(mx, exactly_one), "x")), True)
        self.finish_group("constant_map")

    def seed_trivial_homomorphism(self):
        G, H, x, y = map(self.atom, ("G", "H", "x", "y"))
        X, Y = self.op("Car", G), self.op("Car", H)
        eG, eH = self.op("unit", G), self.op("unit", H)
        singleton = self.single(eH)
        graph = self.op("×", X, singleton)
        groupG, groupH = self.begin_group("H10")
        monoidG, monoidH = self.group(16, groupG), self.group(16, groupH, G=H)
        semigroupG, semigroupH = self.algebra(12, monoidG), self.algebra(12, monoidH, G=H)
        sX, sY = self.algebra(5, semigroupG), self.algebra(5, semigroupH, G=H)
        e_in = self.algebra(13, monoidH, G=H)
        se = self.set_member(e_in)
        ssingleton = self.set_single(eH)
        e_in_singleton = self.iff_out(self.smem(se, eH), self.refl(eH), True)
        map_ = self.group("constant_map", groupG, groupH)

        def value_at(belongs, argument):
            criterion = self.named(11, sX, ssingleton, self.set_member(belongs), se,
                                   X=X, Y=singleton, a=argument, b=eH)
            hit = self.iff_out(criterion, self.pair(belongs, e_in_singleton), True)
            characteristic = self.named(35, sX, sY, map_, belongs, f=graph, X=X, Y=Y, x=argument, y=eH)
            return self.iff_out(characteristic, self.pair(e_in, hit))

        unit = value_at(self.algebra(13, monoidG), eG)

        def preserves_product(mx, my):
            xy = self.multiply(G, x, y)
            at_product = value_at(self.algebra(7, semigroupG, mx, my), xy)
            left_unit = self.algebra(14, monoidH, e_in, G=H, x=eH)
            at_x, at_y = value_at(mx, x), value_at(my, y)
            first_coordinate = self.congruence(self.sym(at_x), lambda t: self.multiply(H, t, eH))
            second_coordinate = self.congruence(self.sym(at_y), lambda t: self.multiply(H, self.op("ev", graph, x), t))
            return self.chain(at_product, self.sym(left_unit), first_coordinate, second_coordinate)

        multiplication = self.on_product(X, preserves_product)
        self.group("H4", map_, unit, multiplication, f=graph)
        self.finish_group("H10")

    def project_condition(self, conjunction, condition):
        def path(body):
            if body == condition:
                return ()
            if body[0] == self.atom("∧")[0]:
                for project, branch in zip((self.left, self.right), self.parts(body), strict=True):
                    route = path(branch)
                    if route is not None:
                        return (project, *route)
            return None

        route = path(self.tokens(conjunction))
        if route is None:
            raise ValidationError("Required clause is missing from the definition")
        for project in route:
            conjunction = project(conjunction)
        return conjunction

    def subgroup_closure(self, S, G, carrier, sethood, unit, multiply, inverse):
        return self.group("SG5", sethood, carrier, unit,
                          self.on_product(S, multiply), self.on_elements(S, inverse), S=S, G=G)

    def on_elements(self, S, result):
        x = self.atom("x")
        return self.gen(self.by_assumption(self.member(x, S), result), "x")

    def seed_subgroups(self):
        S, G, x, y, s = map(self.atom, ("S", "G", "x", "y", "s"))
        X, e = self.op("Car", G), self.op("unit", G)
        singleton = self.single(e)

        _, conditions, _ = STATEMENTS["SG5"]
        projections = (("SG7", 0, ()), ("SG1", 1, ()), ("SG2", 2, ()),
                       ("SG3", 3, (x, y)), ("SG4", 4, (x,)))
        for key, index, arguments in projections:
            given, *members = self.begin_group(key)
            expanded = self.iff_out(self.definition("IsSubgroup", S, G), given)
            clause = self.project_condition(expanded, self.parse(conditions[index]))
            self.apply(self.uis(clause, *arguments), *members)
            self.finish_group(key)

        sethood, subset, unit, mul, inv = self.begin_group("SG5")
        conditions = self.pair(sethood, self.pair(subset, self.pair(unit, self.pair(mul, inv))))
        self.iff_out(self.definition("IsSubgroup", S, G), conditions, True)
        self.finish_group("SG5")

        given, member = self.begin_group("SG6")
        self.subset_at(self.group("SG1", given), x, member)
        self.finish_group("SG6")

        group, sethood, subset, exists, test = self.begin_group("SG8")
        monoid = self.group(16, group)
        v = self.atom("v")

        def quotient(a, b, ma, mb):
            return self.apply(self.uis(test, a, b), ma, mb)

        def identity(ms):
            same = self.group(20, group, self.subset_at(subset, s, ms), g=s)
            return self.transport(same, quotient(s, s, ms, ms), "v", self.member(v, S))

        unit = self.using_witness(exists, "s", identity)

        def inverse(term, belongs):
            inv = self.inverse(G, term)
            in_carrier = self.group(19, group, self.subset_at(subset, term, belongs), g=term)
            equal = self.algebra(14, monoid, in_carrier, x=inv)
            return self.transport(equal, quotient(e, term, unit, belongs), "v", self.member(v, S))

        inverse_law = self.on_elements(S, lambda belongs: inverse(x, belongs))

        def multiply(mx, my):
            iy = self.inverse(G, y)
            twice = self.group(22, group, self.subset_at(subset, y, my), g=y)
            return self.transport(twice, quotient(x, iy, mx, inverse(y, my)), "v",
                                  self.member(self.multiply(G, x, v), S))

        self.group("SG5", sethood, subset, unit, self.on_product(S, multiply), inverse_law)
        self.finish_group("SG8")

        group, = self.begin_group("SG9")
        monoid = self.group(16, group)
        semigroup = self.algebra(12, monoid)
        self.subgroup_closure(
            X, G, self.named(5, a=X), self.algebra(5, semigroup), self.algebra(13, monoid),
            lambda mx, my: self.algebra(7, semigroup, mx, my),
            lambda mx: self.group(19, group, mx, g=x),
        )
        self.finish_group("SG9")

        group, = self.begin_group("SG10")
        monoid = self.group(16, group)
        unit = self.algebra(13, monoid)
        set_unit = self.set_member(unit)

        def from_singleton(term, fact):
            return self.iff_out(self.smem(set_unit, term), fact)

        def into_singleton(term, equality):
            return self.iff_out(self.smem(set_unit, term), equality, True)

        subset = self.subset_in(singleton, X, self.on_elements(
            singleton, lambda mx: self.transport(self.sym(from_singleton(x, mx)), unit, "v", self.member(v, X))))

        def multiply(mx, my):
            same = self.chain(
                self.congruence(from_singleton(x, mx), lambda t: self.multiply(G, t, y)),
                self.congruence(from_singleton(y, my), lambda t: self.multiply(G, e, t)),
                self.algebra(14, monoid, unit, x=e),
            )
            return into_singleton(self.multiply(G, x, y), same)

        def invert(mx):
            same = self.chain(self.congruence(from_singleton(x, mx), lambda t: self.inverse(G, t)),
                              self.group(11, monoid, S=G))
            return into_singleton(self.inverse(G, x), same)

        self.subgroup_closure(singleton, G, subset, self.set_single(e),
                              into_singleton(e, self.refl(e)), multiply, invert)
        self.finish_group("SG10")

    def conjugate(self, G, g, n):
        return self.multiply(G, self.multiply(G, g, n), self.inverse(G, g))

    def on_conjugates(self, G, N, result):
        g, n = map(self.atom, ("g", "n"))
        mg = self.assume(self.member(g, self.op("Car", G)))
        mn = self.assume(self.member(n, N))
        return self.gen(self.gen(self.close_many((mg, mn), result(mg, mn)), "n"), "g")

    def seed_normal_subgroups(self):
        G, N, g, n = map(self.atom, ("G", "N", "g", "n"))
        X, e = self.op("Car", G), self.op("unit", G)

        for key in ("NS1", "NS2"):
            given, *members = self.begin_group(key)
            expanded = self.iff_out(self.definition("IsNormalSubgroup", N, G), given)
            index = 0 if key == "NS1" else 1
            clause = self.project_condition(expanded, self.parse(STATEMENTS["NS3"][1][index]))
            if members:
                self.apply(self.uis(clause, g, n), *members)
            self.finish_group(key)

        subgroup, law = self.begin_group("NS3")
        self.iff_out(self.definition("IsNormalSubgroup", N, G), self.pair(subgroup, law), True)
        self.finish_group("NS3")

        group, = self.begin_group("NS4")
        semigroup = self.algebra(12, self.group(16, group))

        def stays_in_carrier(mg, mn):
            return self.algebra(7, semigroup, self.algebra(7, semigroup, mg, mn, x=g, y=n),
                                self.group(19, group, mg), x=self.multiply(G, g, n), y=self.inverse(G, g))

        self.group("NS3", self.group("SG9", group), self.on_conjugates(G, X, stays_in_carrier), N=X)
        self.finish_group("NS4")

        group, = self.begin_group("NS5")
        monoid = self.group(16, group)
        singleton = self.single(e)
        se = self.set_member(self.algebra(13, monoid))

        def stays_in_singleton(mg, mn):
            ne = self.iff_out(self.smem(se, n), mn)
            value = self.chain(
                self.congruence(ne, lambda t: self.conjugate(G, g, t)),
                self.congruence(self.algebra(15, monoid, mg, x=g),
                                lambda t: self.multiply(G, t, self.inverse(G, g))),
                self.group(20, group, mg),
            )
            return self.iff_out(self.smem(se, self.conjugate(G, g, n)), value, True)

        self.group("NS3", self.group("SG10", group), self.on_conjugates(G, singleton, stays_in_singleton), N=singleton)
        self.finish_group("NS5")


    def kernel_membership(self, definition, sethood, x):
        _, body = self.parts(self.tokens(definition))
        v = self.atom("v")
        condition = self.opened(body, "x")
        criterion = self.comprehension(
            "x", condition, x, axiom="ZF内包項所属公理図式",
            sethood=self.transport(definition, sethood, "v", self.isset(v)),
        )
        predicate = self.parts(self.parts(self.tokens(criterion))[1])[1]
        forward = self.by_assumption(self.member(x, body),
                                     lambda hit: self.right(self.iff_out(criterion, hit)))

        def backwards(fact):
            element = self.element(self.set_member(self.left(fact)))
            return self.iff_out(criterion, self.pair(element, fact), True)

        equivalent = self.iff_in(forward, self.by_assumption(predicate, backwards))
        return self.transport(self.sym(definition), equivalent, "v",
                              self.iff(self.member(x, v), predicate))

    def equal_by_membership(self, A, B, set_a, set_b, z, forward, backward):
        from_a = self.by_assumption(self.member(z, A), forward)
        from_b = self.by_assumption(self.member(z, B), backward)
        pointwise = self.gen(self.iff_in(from_a, from_b), "z")
        return self.apply(self.uis(self.ax("ZF外延性公理"), A, B), set_a, set_b, pointwise)

    def seed_kernel_definition(self):
        f, G, H, x, v = map(self.atom, ("f", "G", "H", "x", "v"))
        X, e = self.op("Car", G), self.op("unit", G)

        sX, = self.begin_group("K0")
        definition = self.definition("Ker", f, G, H)
        _, body = self.parts(self.tokens(definition))
        _, equation = self.parts(self.opened(body, "x"))
        separation = self.ax("ZF分出公理図式", {"φ¹": (equation, ("x",))})
        sethood = self.mp(self.ui(separation, X), sX)
        self.transport(self.sym(definition), sethood, "v", self.isset(v))
        self.finish_group("K0")

        monoid, hom = self.begin_group("K3")
        sX = self.algebra(5, self.algebra(12, monoid))
        membership = self.kernel_membership(self.definition("Ker", f, G, H), self.group("K0", sX), e)
        self.iff_out(membership, self.pair(self.algebra(13, monoid), self.group("H2", hom)), True)
        self.finish_group("K3")

        sX, = self.begin_group("K1")
        self.kernel_membership(self.definition("Ker", f, G, H), self.group("K0", sX), x)
        self.finish_group("K1")

        sX, = self.begin_group("K2")
        K = self.op("Ker", f, G, H)
        included = self.on_elements(K, lambda hit: self.left(self.iff_out(self.group("K1", sX), hit)))
        self.subset_in(K, X, included)
        self.finish_group("K2")

    def ev(self, f, x):
        return self.op("ev", f, x)

    def group_sets(self, group, G):
        monoid = self.group(16, group, G=G)
        semigroup = self.algebra(12, monoid, G=G)
        return monoid, semigroup, self.algebra(5, semigroup, G=G)

    def inverse_product_value(self, f, G, group, hom, x, mx, mix):
        image = self.group("H3", hom, mx, mix, x=x, y=self.inverse(G, x))
        inverse_law = self.group(20, group, mx, g=x)
        return self.chain(self.sym(image), self.congruence(inverse_law, lambda t: self.ev(f, t)),
                          self.group("H2", hom))

    def seed_kernel_closure(self):
        G, H, f, x, y, g, n, z = map(self.atom, ("G", "H", "f", "x", "y", "g", "n", "z"))
        X, Y = self.op("Car", G), self.op("Car", H)
        eH = self.op("unit", H)
        K, singleton = self.op("Ker", f, G, H), self.single(eH)

        groupG, groupH, hom = self.begin_group("K4")
        _, _, sX = self.group_sets(groupG, G)
        monoidH, _, sY = self.group_sets(groupH, H)
        se = self.set_member(self.algebra(13, monoidH, G=H))
        map_ = self.group("H1", hom)
        P = self.op("Preimage", f, singleton)
        preimage_set = self.named(37, sX, sY, map_, X=X, Y=Y, a=singleton)
        preimage_hit = self.named(38, sX, sY, map_, X=X, Y=Y, a=singleton, x=z)
        kernel_hit = self.group("K1", sX, x=z)
        singleton_hit = self.smem(se, self.ev(f, z))

        def to_preimage(hit):
            condition = self.iff_out(kernel_hit, hit)
            value = self.iff_out(singleton_hit, self.right(condition), True)
            return self.iff_out(preimage_hit, self.pair(self.left(condition), value), True)

        def to_kernel(hit):
            condition = self.iff_out(preimage_hit, hit)
            value = self.iff_out(singleton_hit, self.right(condition))
            return self.iff_out(kernel_hit, self.pair(self.left(condition), value), True)

        self.equal_by_membership(K, P, self.group("K0", sX), preimage_set, z, to_preimage, to_kernel)
        self.finish_group("K4")

        groupG, groupH, hom = self.begin_group("K5")
        monoidG, semigroupG, sX = self.group_sets(groupG, G)
        monoidH, _, sY = self.group_sets(groupH, H)
        map_ = self.group("H1", hom)
        unitH = self.algebra(13, monoidH, G=H)

        def multiply(hx, hy):
            cx = self.iff_out(self.group("K1", sX), hx)
            cy = self.iff_out(self.group("K1", sX, x=y), hy)
            mx, my = self.left(cx), self.left(cy)
            value = self.chain(
                self.group("H3", hom, mx, my),
                self.congruence(self.right(cx), lambda t: self.multiply(H, t, self.ev(f, y))),
                self.congruence(self.right(cy), lambda t: self.multiply(H, eH, t)),
                self.algebra(14, monoidH, unitH, G=H, x=eH),
            )
            return self.iff_out(self.group("K1", sX, x=self.multiply(G, x, y)),
                                self.pair(self.algebra(7, semigroupG, mx, my), value), True)

        def invert(hit):
            condition = self.iff_out(self.group("K1", sX), hit)
            mx = self.left(condition)
            ix = self.inverse(G, x)
            mix = self.group(19, groupG, mx, g=x)
            image_inv = self.ev(f, ix)
            in_target = self.left(self.named(34, sX, sY, map_, mix, X=X, Y=Y, x=ix))
            equal = self.congruence(self.right(condition), lambda t: self.multiply(H, t, image_inv))
            value = self.chain(
                self.sym(self.algebra(14, monoidH, in_target, G=H, x=image_inv)),
                self.sym(equal),
                self.inverse_product_value(f, G, groupG, hom, x, mx, mix),
            )
            return self.iff_out(self.group("K1", sX, x=ix), self.pair(mix, value), True)

        self.subgroup_closure(K, G, self.group("K2", sX), self.group("K0", sX),
                              self.group("K3", monoidG, hom), multiply, invert)
        self.finish_group("K5")

        groupG, groupH, hom = self.begin_group("K6")
        _, semigroupG, sX = self.group_sets(groupG, G)
        monoidH, _, sY = self.group_sets(groupH, H)
        map_ = self.group("H1", hom)

        def conjugate(mg, hit):
            f_g = self.ev(f, g)
            gn, ig = self.multiply(G, g, n), self.inverse(G, g)
            under = self.iff_out(self.group("K1", sX, x=n), hit)
            mn = self.left(under)
            mgn = self.algebra(7, semigroupG, mg, mn, x=g, y=n)
            mig = self.group(19, groupG, mg)
            image = self.left(self.named(34, sX, sY, map_, mg, X=X, Y=Y, x=g))
            right_unit = self.algebra(15, monoidH, image, G=H, x=f_g)
            value = self.chain(
                self.group("H3", hom, mgn, mig, x=gn, y=ig),
                self.congruence(self.group("H3", hom, mg, mn, x=g, y=n),
                                lambda t: self.multiply(H, t, self.ev(f, ig))),
                self.congruence(self.right(under),
                                lambda t: self.multiply(H, self.multiply(H, f_g, t), self.ev(f, ig))),
                self.congruence(right_unit, lambda t: self.multiply(H, t, self.ev(f, ig))),
                self.inverse_product_value(f, G, groupG, hom, g, mg, mig),
            )
            return self.iff_out(self.group("K1", sX, x=self.conjugate(G, g, n)),
                                self.pair(self.algebra(7, semigroupG, mgn, mig, x=gn, y=ig), value), True)

        self.group("NS3", self.group("K5", groupG, groupH, hom), self.on_conjugates(G, K, conjugate), N=K)
        self.finish_group("K6")


    def seed_kernel_injectivity(self):
        G, H, f, x, y, z, v = map(self.atom, ("G", "H", "f", "x", "y", "z", "v"))
        X, e, eH = self.op("Car", G), self.op("unit", G), self.op("unit", H)
        K, singleton = self.op("Ker", f, G, H), self.single(e)

        groupG, groupH, hom, injective = self.begin_group("K7")
        monoidG, _, sX = self.group_sets(groupG, G)
        unit = self.algebra(13, monoidG)
        unit_value = self.group("H2", hom)
        singleton_hit = self.smem(self.set_member(unit), z)
        kernel_hit = self.group("K1", sX, x=z)
        unit_hit = self.group("K3", monoidG, hom)

        def to_singleton(hit):
            facts = self.iff_out(kernel_hit, hit)
            matching = self.trans(self.right(facts), self.sym(unit_value))
            equal = self.apply(self.uis(injective, z, e), self.left(facts), unit, matching)
            return self.iff_out(singleton_hit, equal, True)

        def to_kernel(hit):
            equal = self.iff_out(singleton_hit, hit)
            return self.transport(self.sym(equal), unit_hit, "v", self.member(v, K))

        self.equal_by_membership(K, singleton, self.group("K0", sX), self.set_single(e), z, to_singleton, to_kernel)
        self.finish_group("K7")

        groupG, groupH, hom, trivial = self.begin_group("K8")
        monoidG, semigroupG, sX = self.group_sets(groupG, G)
        unit_set = self.set_member(self.algebra(13, monoidG))

        def inject(mx, my):
            iy = self.inverse(G, y)
            xy = self.multiply(G, x, iy)
            fy = self.ev(f, y)
            miy = self.group(19, groupG, my, g=y)

            def from_equal(equal):
                value = self.chain(
                    self.group("H3", hom, mx, miy, y=iy),
                    self.congruence(equal, lambda t: self.multiply(H, t, self.ev(f, iy))),
                    self.inverse_product_value(f, G, groupG, hom, y, my, miy),
                )
                hit = self.iff_out(self.group("K1", sX, x=xy),
                                   self.pair(self.algebra(7, semigroupG, mx, miy, y=iy), value), True)
                in_singleton = self.transport(trivial, hit, "v", self.member(xy, v))
                equal_unit = self.iff_out(self.smem(unit_set, xy), in_singleton)
                same = self.trans(equal_unit, self.sym(self.group(20, groupG, my, g=y)))
                return self.group(25, groupG, miy, mx, my, same, g=iy)

            return self.by_assumption(self.eq(self.ev(f, x), fy), from_equal)

        self.on_product(X, inject)
        self.finish_group("K8")

    def seed_kernel_examples(self):
        G, H, z, v = map(self.atom, ("G", "H", "z", "v"))
        X, Y = self.op("Car", G), self.op("Car", H)
        e, eH = self.op("unit", G), self.op("unit", H)
        singleton_h = self.single(eH)
        constant = self.op("×", X, singleton_h)
        K = self.op("Ker", constant, G, H)

        groupG, groupH = self.begin_group("K9")
        _, _, sX = self.group_sets(groupG, G)
        monoidH, _, sY = self.group_sets(groupH, H)
        unitH = self.algebra(13, monoidH, G=H)
        unit_set = self.set_member(unitH)
        unit_hit = self.iff_out(self.smem(unit_set, eH), self.refl(eH), True)
        singleton_set = self.set_single(eH)
        map_ = self.group("constant_map", groupG, groupH)
        criterion = self.group("K1", sX, f=constant, x=z)

        def to_kernel(mz):
            pair_hit = self.named(11, sX, singleton_set, self.set_member(mz), unit_set,
                                  X=X, Y=singleton_h, a=z, b=eH)
            edge = self.iff_out(pair_hit, self.pair(mz, unit_hit), True)
            graph_value = self.named(35, sX, sY, map_, mz, f=constant, X=X, Y=Y, x=z, y=eH)
            value = self.iff_out(graph_value, self.pair(unitH, edge))
            return self.iff_out(criterion, self.pair(mz, value), True)

        self.equal_by_membership(K, X, self.group("K0", sX, f=constant), sX, z,
                                 lambda hit: self.left(self.iff_out(criterion, hit)), to_kernel)
        self.finish_group("K9")

        groupG, = self.begin_group("K10")
        monoidG, _, sX = self.group_sets(groupG, G)
        identity = self.op("id", X)
        K = self.op("Ker", identity, G, G)
        singleton = self.single(e)
        unit = self.algebra(13, monoidG)
        unit_set = self.set_member(unit)
        singleton_hit = self.smem(unit_set, z)
        criterion = self.group("K1", sX, f=identity, H=G, x=z)

        def to_singleton(hit):
            facts = self.iff_out(criterion, hit)
            value = self.named(48, sX, self.left(facts), X=X, x=z)
            return self.iff_out(singleton_hit, self.trans(self.sym(value), self.right(facts)), True)

        hom = self.group("H8", monoidG)
        unit_hit = self.group("K3", monoidG, hom, f=identity, H=G)

        def to_kernel(hit):
            equal = self.iff_out(singleton_hit, hit)
            return self.transport(self.sym(equal), unit_hit, "v", self.member(v, K))

        self.equal_by_membership(K, singleton, self.group("K0", sX, f=identity, H=G),
                                 self.set_single(e), z, to_singleton, to_kernel)
        self.finish_group("K10")
