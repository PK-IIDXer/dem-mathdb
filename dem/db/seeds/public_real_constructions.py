"""Kernel-checked proofs for real constructions."""

from contextlib import contextmanager

from dem.db.seeds._variable_pool import get_variable
from dem.db.seeds.public_orders_data import STATEMENTS as ORDERS
from dem.db.seeds.public_quotient_rings_data import STATEMENTS as QUOTIENT_RINGS
from dem.db.seeds.public_quotients_data import MAP_PROPERTY_STATEMENTS as MAPS, QUOTIENT_STATEMENTS
from dem.db.seeds.public_real_constructions_data import (
    ISO_GRAPH, ISO_PROPERTY, INTERVAL_FROM_CUT, CUT_FROM_SET,
    CB_DOMAIN, LIFT, LIFT_BODY, ON_REPS, QUOTIENT_MODELS, REAL_MODELS,
    class_comparison,
    IL, IR, IN_BODY, IN_VALUE, IW, IN_EQ, IN_LE, IN_GRID, IV, JV, covers,
    GRID_A, GRID_B, GRID_G, GRID_H, GRID_WIDTH, STEP, lower_point, prefix_condition,
    CB_PROJECTION, COMPARE, CUT_BODY, CUT_IMAGE, CUT_SUP, DEFINITIONS, STATEMENTS, THEOREM_NAMES,
    CB_NULL, MONO_BODY, MONO_ORDER, MONO_VALUE, MV, MX, MY, UPPER_EQ, UPPER_LE, WA, WEIER_BODY, WX,
)
from dem.db.seeds.public_rationals_data import STATEMENTS as RATIONALS
from dem.db.seeds.public_reals import INTEGER_STATEMENTS, NATURALS, RealsProofs
from dem.db.seeds.public_reals_data import QC, QCOS, QN, SUCCESSORS
from dem.db.seeds.public_set_tools import completed
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService


def seed_public_real_constructions(session):
    names = tuple(row[0] for row in DEFINITIONS)
    if completed(session, THEOREM_NAMES, tuple(f"{name} 定義公理" for name in names), (), names):
        return
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    for name, kind, parameters, body, latex in DEFINITIONS:
        ids = tuple(get_variable(session, p).id for p in parameters)
        key = f"dem.public.real-constructions::{name}"
        formula = formulas.register(formulas.parse_text(body)[0])
        definitions.register(kind(name, ids, formula.id, latex_template=latex),
                             public_id_keys=DefinitionPublicIdKeys(key, key, key))
    ConstructionProofs(session, "real-constructions").seed()


class ConstructionProofs(RealsProofs):
    @contextmanager
    def statement(self, key):
        name, texts, target = STATEMENTS[key]
        self.base = self.atom("R")
        self.goal = self.parse(target)
        premises = tuple(map(self.parse, texts))
        yield self.start(premises)
        self.finish(name, self.goal, premises=premises)

    def seed(self):
        R, x, y, a, b, z = map(self.atom, "Rxyabz")

        def prop(value):
            return self.op("IsSeqLimit", x, value, R)

        with self.statement("LIM1") as (given,):
            self.fold("IsConvergentSeq", x, R, fact=self.ei(given, "a", prop(a), a))

        with self.statement("LIM2") as (_, conv):
            def unique(given):
                candidate = self.assume(prop(a))
                same = self.claim("LM4")
                rule = self.gen(self.close(candidate, same), "a")
                return self.cite("一意存在:導入", {"φ¹": (prop(a), ("a",))}, {"t": b}, args=(given, rule))

            self.using_witness(self.unfold(conv), "b", unique)

        # Like sup, lim is the union of all set-valued witnesses.
        with self.statement("LIM3") as (_, given):
            sa = self.set_member(self.right(self.claim("LM1")))
            body = self.conj(self.isset(b), self.conj(prop(b), self.member(z, b)))

            def identify(witness):
                pair = self.right(witness)
                other = self.left(pair)
                same = self.claim("LM4")
                return self.rewrite(self.sym(same), self.right(pair), lambda t: self.member(z, t))

            self.comprehension_value(self.definition("lim", R, x), sa,
                                     lambda h: self.using_witness(h, "b", identify),
                                     lambda h: self.ei(self.pair(sa, self.pair(given, h)), "b", body, a))

        with self.statement("LIM4") as (denied,):
            definition = self.definition("lim", R, x)
            condition = self.opened(self.parts(self.tokens(definition))[1], "z")
            bottom = self.atom("⊥")

            def impossible(witness):
                given = self.left(self.right(witness))
                return self.not_out(denied, self.lift(STATEMENTS, "LIM1"))

            forward = self.by_assumption(condition, lambda h: self.using_witness(h, "a", impossible))
            reverse = self.by_assumption(bottom, lambda h: self.absurd(h, condition))
            ext = self.ax("ZF内包項外延性公理図式", {"φ¹": (condition, ("z",)), "ψ¹": (bottom, ("z",))})
            same = self.mp(ext, self.gen(self.iff_in(forward, reverse), "z"))
            self.chain(definition, same, self.sym(self.definition("∅")))

        with self.statement("LIM6") as (_, conv):
            self.using_witness(self.unfold(conv), "a", lambda h: self.rewrite(
                self.sym(self.lift(STATEMENTS, "LIM3")), h, prop))

        with self.statement("LIM5"):
            self.lift(STATEMENTS, "LIM6")
            self.right(self.claim("LM1", a=self.op("lim", R, x)))

        def value_of(fact):
            seq, value, field = self.parts(self.tokens(fact))
            return self.lift(STATEMENTS, "LIM3", x=seq, a=value, R=field)

        with self.statement("LIM7"):
            self.use("OF1", base=R)
            value_of(self.claim("LM5"))

        for key, law in (("LIM8", "LM6"), ("LIM9", "LM8"), ("LIM10", "LM11")):
            with self.statement(key):
                self.lift(STATEMENTS, "LIM6")
                self.lift(STATEMENTS, "LIM6", x=y)
                value_of(self.claim(law, a=self.op("lim", R, x), b=self.op("lim", R, y)))

        with self.statement("LIM11"):
            self.fold("IsConvergentSeq", x, self.atom("F"), fact=self.claim("CC6"))

        with self.statement("LIM12"):
            self.claim("RO2")
            value_of(self.claim("EM8"))

        self.quotient_comparison()
        self.dedekind()
        self.weierstrass()
        self.cauchy_bridge()
        self.monotone()
        self.prefix_indices()
        self.prefix_extrema(True)
        self.prefix_extrema(False)
        self.grid_points()
        self.grid_intervals()
        self.grid_width()
        self.grid_monotone()
        self.grid_convergence()
        self.intervals()
        self.interval_limits()
        self.interval_comparison()
        self.interval_representatives()
        self.quotient_order()
        self.order_transport()
        self.construction_isomorphisms()
        self.rational_embeddings()
        self.unique_isomorphisms()
        self.model_correspondences()

    def quotient_comparison(self):
        X, R, f, x, y, a, b = map(self.atom, "XRfxyab")
        kernel = self.op("KerRel", f, X)
        with self.statement("RC1") as (sx, relation, criterion):
            self.lift(MAPS, "KR1")
            typed = self.lift(QUOTIENT_STATEMENTS, "ER2", R=kernel)
            mx = self.assume(self.member(x, X))
            my = self.assume(self.member(y, X))
            left = self.apply(self.uis(criterion, x, y), mx, my)
            right = self.lift(MAPS, "KR2")

            def direction(source, target):
                premise = self.parts(self.tokens(source))[0]
                return self.by_assumption(premise, lambda h: self.iff_out(
                    target, self.iff_out(source, h), reverse=True))

            same = self.iff_in(direction(left, right), direction(right, left))
            law = self.gen(self.gen(self.close(mx, self.close(my, same)), "y"), "x")
            self.cite("関係:外延性", terms={"Y": X, "S": kernel}, args=(sx, sx, relation, typed, law))

        with self.statement("RC2") as (_, equal):
            self.rewrite(self.sym(equal), self.lift(MAPS, "KR1"), lambda t: self.op("IsEquivRel", t, X))

        with self.statement("RC3") as (_, _, _, equal):
            self.lift(MAPS, "SJ1")
            image = self.lift(MAPS, "IM5")
            unique = self.lift(MAPS, "HT1")
            target = STATEMENTS["RC3"][2]
            onto = self.rewrite(image, unique, lambda t: self.tmpl(target, R=kernel, Y=t))
            self.rewrite(self.sym(equal), onto, lambda t: self.tmpl(target, R=t))

        with self.statement("RC4") as (_, bijection, descent, comparison):
            def prove(_, ma, mb):
                def representative(value, membership):
                    return self.iff_out(self.lift(QUOTIENT_STATEMENTS, "QT2", c=value), membership)

                def compare(wx, wy):
                    mx, my = self.left(wx), self.left(wy)
                    cx, cy = (self.op("EqClass", R, t) for t in (x, y))
                    dx = self.mp(self.ui(descent, x), mx)
                    dy = self.mp(self.ui(descent, y), my)
                    fact = self.apply(self.uis(comparison, x, y), mx, my)
                    first = self.rewrite(self.sym(dx), fact, lambda t: self.tmpl(
                        "(⟨,⟩(a, b) ∈ S ↔ ⟨,⟩(z, ev(f, y)) ∈ T)", a=cx, b=cy, z=t))
                    both = self.rewrite(self.sym(dy), first, lambda t: self.tmpl(
                        "(⟨,⟩(a, b) ∈ S ↔ ⟨,⟩(ev(g, a), z) ∈ T)", a=cx, b=cy, z=t))
                    at_a = self.rewrite(self.sym(self.right(wx)), both, lambda t: self.tmpl(COMPARE, a=t, b=cy))
                    return self.rewrite(self.sym(self.right(wy)), at_a, lambda t: self.tmpl(COMPARE, b=t))

                # Eliminate representatives locally. No section of the quotient map is needed.
                ra, rb = representative(a, ma), representative(b, mb)
                return self.using_witness(ra, "x", lambda wx: self.using_witness(
                    rb, "y", lambda wy: compare(wx, wy)))

            self.pair(bijection, self.law(self.parts(self.goal)[1], "ab", prove))

    def dc(self, number, **terms):
        return self.lift(STATEMENTS, f"DC{number}", **terms)

    def cut_conditions(self, member):
        return self.unpack(self.iff_out(self.dc(2), member), 6)

    def comprehension_membership(self, sethood, definition, term, as_set):
        # Comprehension membership also requires the candidate to be an element.
        # Derive this from sethood or rational membership in the reverse direction.
        raw = self.rw(sethood, definition)
        rule = self.rw(self.criterion(raw, term), self.sym(definition))
        self.both(lambda h: self.right(self.iff_out(rule, h)),
                  lambda h: self.iff_out(rule, self.pair(self.element(as_set(h)), h), True))

    def dedekind(self):
        A, x, y, a, r = map(self.atom, "Axyar")
        Q, R, j, cuts, evaluation = map(self.atom, ("ℚ", "ℝ", "ιℝ", "DedCuts", "DedEval"))
        CQ, CR = self.car(Q), self.car(R)
        image, sup = self.parse(CUT_IMAGE), self.parse(CUT_SUP)
        jx, jy = self.ev(j, x), self.ev(j, y)

        with self.statement("DC1"):
            self.record_q()
            power = self.mp(self.ui(self.ax("ZF冪集合公理"), CQ), self.need(self.isset(CQ)))
            powerset, = self.parts(self.tokens(power))
            body = self.parse(CUT_BODY)
            section = self.separation(powerset, "A", body)
            bounded = self.opened(self.parts(self.tokens(section))[0], "A")

            def restrict(h):
                sa = self.left(h)
                inclusion = self.unfold(self.left(self.right(h)))
                facts = self.join(self.element(sa), sa, inclusion)
                return self.pair(self.iff_out(self.criterion(power, A), facts, True), h)

            same = self.same_comprehension("A", bounded, body, self.right, restrict)
            self.rw(section, same, self.sym(self.definition("DedCuts")))

        with self.statement("DC2"):
            self.comprehension_membership(self.dc(1), self.definition("DedCuts"), A, self.left)

        with self.statement("DC3"):
            self.record_q()
            self.real_field_facts()
            self.claim("EM3")
            self.image(j, R, x)
            self.image(j, R, y)
            comparison = self.claim("EM5", x=y, y=x)

            # In a linear order x < y iff not y ≤ x. Transport the latter by EM5.
            rational = self.use("LO4", y, x, base=Q)
            real = self.use("LO4", jy, jx, base=R)

            def transfer(h, source, target, reverse):
                denied = self.iff_out(source, h, True)
                contrary = self.parts(self.tokens(comparison))[int(not reverse)]
                no = self.deny(contrary, lambda k: self.not_out(denied, self.iff_out(comparison, k, not reverse)))
                return self.iff_out(target, no)

            self.both(lambda h: transfer(h, rational, real, False),
                      lambda h: transfer(h, real, rational, True))

        with self.statement("DC4") as (cut, my, outside, mx):
            self.record_q()
            _, subset, _, _, closed, _ = self.cut_conditions(cut)
            self.subset_at(subset, x, mx)

            def contradict(no):
                lt = self.iff_out(self.use("LO4", x, y, base=Q), no)
                return self.not_out(outside, self.apply(self.uis(closed, y, x), my, mx, lt))

            self.by_contradiction(self.goal, contradict)

        def image_facts():
            self.record_q()
            self.real_field_facts()
            self.claim("EM1")
            self.claim("EM3")

        def image_rule(key, **terms):
            return self.lift(MAPS, key, X=CQ, Y=CR, f=j, a=A, **terms)

        def in_image(t, mt, rational):
            value = self.ev(j, t)
            rule = image_rule("IM2", y=value)
            goal = self.parts(self.tokens(rule))[1]
            return self.iff_out(rule, self.witness(goal, t, self.join(rational, mt, self.refl(value))), True)

        with self.statement("DC5") as (cut,):
            image_facts()
            _, subset, exists, *_ = self.cut_conditions(cut)

            def inhabited(mx):
                hit = in_image(x, mx, self.subset_at(subset, x, mx))
                return self.witness(self.goal, jx, hit)

            self.using_witness(exists, "x", inhabited)

        with self.statement("DC6") as (cut,):
            image_facts()
            subset = image_rule("IM3")
            outside = self.cut_conditions(cut)[3]

            def upper(w):
                self.unpack(w, 2)
                self.image(j, R, y)

                def compare(h):
                    def at(line):
                        _, _, same = self.unpack(line, 3)
                        le = self.dc(4)
                        return self.rw(self.iff_out(self.claim("EM5"), le), same)

                    return self.using_witness(self.iff_out(image_rule("IM2", y=a), h), "x", at)

                self.under("a", (self.member(a, image),), compare)
                return self.bounded_above(subset, jy, self.use("UB3", base=R, u=jy, A=image))

            self.using_witness(outside, "y", upper)

        with self.statement("DC7"):
            self.real_field_facts()
            self.claim("CO3")
            self.dc(5)
            self.dc(6)
            self.use("LUB1", base=R, A=image)

        with self.statement("DC8"):
            self.dc(7)
            self.use("SP1", base=R, A=image, s=sup)
            self.use("UB1", base=R, A=image, u=sup)

        self.supremum_map(cuts, "DedEval", "DC9", "DC10", self.dc, 8)

        with self.statement("DC11"):
            self.record_q()
            self.need(self.isset(CQ))
            raw = self.separation(CQ, "x", self.op("lt", R, jx, r))
            self.rw(raw, self.sym(self.definition("RealCut", r)))

        with self.statement("DC12"):
            self.comprehension_membership(self.dc(11), self.definition("RealCut", r), x,
                                lambda h: self.set_member(self.left(h)))

        with self.statement("DC13") as (cut, mx):
            image_facts()
            self.dc(7)
            self.dc(8)
            self.use("SP1", base=R, A=image, s=sup)
            _, subset, _, _, _, higher = self.cut_conditions(cut)
            self.subset_at(subset, x, mx)
            self.image(j, R, x)

            def larger(w):
                my, lt = self.unpack(w, 2)
                in_image(y, my, self.subset_at(subset, y, my))
                self.image(j, R, y)
                self.iff_out(self.dc(3), lt)
                self.use("UB2", base=R, u=sup, A=image, a=jy)
                return self.use("LT5", jx, jy, sup, base=R)

            self.using_witness(self.mp(self.ui(higher, x), mx), "y", larger)

        with self.statement("DC14") as (cut, mx, _):
            image_facts()
            self.image(j, R, x)
            self.dc(7)
            closed = self.cut_conditions(cut)[4]
            above = self.use("SP7", jx, base=R, s=sup, A=image)

            def intermediate(line):
                member, less = self.unpack(line, 2)

                def rational(w):
                    _, my, same = self.unpack(w, 3)
                    lt = self.iff_out(self.dc(3), self.rw(less, self.sym(same)), True)
                    return self.apply(self.uis(closed, x, y), mx, my, lt)

                return self.using_witness(self.iff_out(image_rule("IM2", y=a), member), "y", rational)

            self.using_witness(above, "a", intermediate)

        with self.statement("DC15") as (cut,):
            value = self.ev(evaluation, A)
            sa, subset, *_ = self.cut_conditions(cut)
            rule = self.rw(self.dc(12, r=value), self.dc(10))

            def forward(h):
                self.unpack(self.iff_out(rule, h), 2)
                return self.dc(14)

            def reverse(h):
                return self.iff_out(rule, self.pair(self.subset_at(subset, x, h), self.dc(13)), True)

            pointwise = self.gen(self.iff_in(self.by_assumption(self.member(x, self.op("RealCut", sup)), forward),
                                              self.by_assumption(self.member(x, A), reverse)), "x")
            ext = self.uis(self.ax("ZF外延性公理"), self.op("RealCut", sup), A)
            same = self.apply(ext, self.dc(11, r=sup), sa, pointwise)
            self.rw(same, self.sym(self.dc(10)))

        self.real_cuts()

    def real_cuts(self):
        A, X, r, s, x, y = map(self.atom, "AXrsxy")
        R, j, cuts, evaluation = map(self.atom, ("ℝ", "ιℝ", "DedCuts", "DedEval"))
        CR = self.car(R)

        def cut(t):
            return self.op("RealCut", t)

        def value(t):
            return self.ev(evaluation, t)

        lower = cut(r)
        jx, jy = self.ev(j, x), self.ev(j, y)

        def embed(t):
            return self.image(j, R, t)

        def member(h, t=x, bound=r):
            return self.unpack(self.iff_out(self.dc(12, x=t, r=bound), h), 2)

        def include(t, rational, less, bound=r):
            return self.iff_out(self.dc(12, x=t, r=bound), self.pair(rational, less), True)

        with self.statement("DC16"):
            self.real_field_facts()
            zero, one = self.nil(R), self.one(R)
            neg = self.opp(one, R)
            self.use("ORG13", base=R)
            self.rw(self.use("ORG8", zero, one, neg, base=R),
                    self.use("R11", neg, base=R), self.use("R13", one, base=R))
            identity = self.use("R11", r, base=R)
            self.rw(self.use("ORG8", neg, zero, r, base=R), identity)
            self.rw(self.use("ORG8", zero, one, r, base=R), identity)
            left, right = self.parts(self.goal)

            def between(goal, u, v, side):
                def keep(w):
                    mx, bounds = self.unpack(w, 2)
                    return self.witness(goal, x, self.pair(mx, side(bounds)))

                return self.using_witness(self.claim("EM9", u=u, v=v), "x", keep)

            self.pair(between(left, self.plus(neg, r, R), r, self.right),
                      between(right, r, self.plus(one, r, R), self.left))

        with self.statement("DC17"):
            self.real_field_facts()
            self.claim("EM3")
            left, right = self.parts(self.goal)
            below, above = self.unpack(self.dc(16), 2)

            def inside(w):
                return self.witness(left, x, include(x, *self.unpack(w, 2)))

            def outside(w):
                my, _ = self.unpack(w, 2)
                embed(y)
                no = self.use("LT3", r, jy, base=R)
                excluded = self.deny(self.member(y, lower),
                                     lambda h: self.not_out(no, self.weaken(member(h, y)[1])))
                return self.witness(right, y, self.pair(my, excluded))

            self.pair(self.using_witness(below, "x", inside), self.using_witness(above, "y", outside))

        with self.statement("DC18"):
            self.real_field_facts()
            self.claim("EM3")

            def downward(_, mx, my, less):
                member(my, y)
                embed(x)
                embed(y)
                self.iff_out(self.dc(3), less)
                return include(x, mx, self.use("LT2", jx, jy, r, base=R))

            self.law(self.goal, "xy", downward)

        with self.statement("DC19"):
            self.claim("EM3")

            def higher(goal, h):
                member(h)
                embed(x)

                def intermediate(w):
                    my, first, second = self.unpack(w, 3)
                    gt = self.iff_out(self.dc(3), first, True)
                    return self.witness(goal, y, self.pair(include(y, my, second), gt))

                return self.using_witness(self.claim("EM9", u=jx, v=r), "y", intermediate)

            self.law(self.goal, "x", higher)

        with self.statement("DC20"):
            all_rational = self.under("x", (self.member(x, lower),), lambda h: member(h)[0])
            subset = self.subset_in(lower, self.car(self.atom("ℚ")), all_rational)
            flags = self.join(self.dc(11), subset, *self.unpack(self.dc(17), 2), self.dc(18), self.dc(19))
            self.iff_out(self.dc(2, A=lower), flags, True)

        with self.statement("DC21"):
            self.real_field_facts()
            self.claim("EM3")

            def reflect(subset):
                def impossible(no):
                    self.iff_out(self.use("LO4", r, s, base=R), no)

                    def separate(w):
                        mx, _, lt = self.unpack(w, 3)
                        embed(x)
                        denied = self.use("LT3", s, jx, base=R)
                        hit = self.subset_at(subset, x, include(x, mx, lt))
                        return self.not_out(denied, self.weaken(member(hit, bound=s)[1]))

                    return self.using_witness(self.claim("EM9", u=s, v=r), "x", separate)

                return self.by_contradiction(self.leq(r, s, R), impossible)

            def preserve(_):
                def at(h):
                    mx, _ = member(h)
                    embed(x)
                    return include(x, mx, self.use("LT5", jx, r, s, base=R), s)

                return self.subset_in(lower, cut(s), self.under("x", (self.member(x, lower),), at))

            self.both(reflect, preserve)

        def evaluated(t):
            return self.rw(self.dc(8, A=t), self.sym(self.dc(10, A=t)))

        with self.statement("DC22"):
            self.real_field_facts()
            self.dc(20)
            evaluated(lower)
            same = self.dc(15, A=lower)
            inclusion = self.subset_in(lower, lower, self.under("x", (self.member(x, lower),), lambda h: h))
            v = value(lower)
            for a, b in ((v, r), (r, v)):
                rule = self.dc(21, r=a, s=b)
                self.iff_out(self.rw(rule, same), inclusion)
            self.use("PS3", v, r, base=R)

        with self.statement("DC23"):
            def recover(eq):
                return self.chain(self.sym(self.dc(15)), self.cong(eq, cut), self.dc(15, A=X))

            self.both(lambda eq: self.cong(eq, value), recover)

        with self.statement("DC24"):
            evaluated(A)
            evaluated(X)
            self.rw(self.dc(21, r=value(A), s=value(X)), self.dc(15), self.dc(15, A=X))

        terms = dict(f=evaluation, X=cuts, Y=CR)
        with self.statement("DC25"):
            self.dc(9)
            target = self.tmpl(MAPS["SJ3"][1][1], **terms)

            def preimage(goal, _):
                return self.witness(goal, cut(y), self.pair(self.dc(20, r=y), self.dc(22, r=y)))

            self.law(target, "y", preimage)
            self.lift(MAPS, "SJ3", **terms)

        with self.statement("DC26"):
            self.dc(9)
            target = self.tmpl(MAPS["IJ3"][1][1], **terms)
            self.law(target, "xy", lambda _, mx, my, eq: self.iff_out(self.dc(23, A=x, X=y), eq, True))
            self.lift(MAPS, "IJ3", **terms)
            self.dc(25)
            self.lift(MAPS, "BJ3", **terms)

        with self.statement("DC27") as (mx, _):
            self.both(lambda h: self.iff_out(self.dc(3), member(h, bound=jy)[1], True),
                      lambda lt: include(x, mx, self.iff_out(self.dc(3), lt), jy))

        with self.statement("DC28"):
            self.claim("EM3")
            embed(x)
            self.pair(self.dc(20, r=jx), self.dc(22, r=jx))

        with self.statement("DC29"):
            excluded = self.use("LT1", x, base=self.atom("ℚ"))
            self.deny(self.member(x, cut(jx)), lambda h: self.not_out(excluded, self.iff_out(self.dc(27, y=x), h)))

    def supremum_map(self, domain, name, map_key, value_key, theorem, membership_key):
        """Build the evaluation graph after proving that the supremum belongs to ℝ."""
        A, x, y = map(self.atom, "Axy")
        target = self.car(self.atom("ℝ"))

        def value(t):
            return self.tmpl(CUT_SUP, A=t)

        for key in (map_key, value_key):
            with self.statement(key):
                self.real_field_facts()
                sets = theorem(1), self.need(self.isset(target))
                total = self.function_total(domain, target, value, lambda t, _: theorem(membership_key, A=t))
                condition = self.eq(y, value(x))
                if key == map_key:
                    fact = self.map_from_total(condition, domain, target, sets, total)
                else:
                    theorem(membership_key)
                    fact = self.map_value(condition, domain, target, sets, total, A, value(A), self.refl(value(A)))
                self.rw(fact, self.sym(self.definition(name)))

    def we(self, number, **terms):
        return self.lift(STATEMENTS, f"WE{number}", **terms)

    def weierstrass(self):
        A, x, y, a = map(self.atom, "Axya")
        Q, R, j, domain = map(self.atom, ("ℚ", "ℝ", "ιℝ", "WeierSets"))
        CQ, CR = self.car(Q), self.car(R)
        image, sup = self.parse(CUT_IMAGE), self.parse(CUT_SUP)
        jx, jy = self.ev(j, x), self.ev(j, y)

        with self.statement("WE1"):
            self.record_q()
            power = self.mp(self.ui(self.ax("ZF冪集合公理"), CQ), self.need(self.isset(CQ)))
            powerset, = self.parts(self.tokens(power))
            body = self.parse(WEIER_BODY)
            section = self.separation(powerset, "A", body)
            bounded = self.opened(self.parts(self.tokens(section))[0], "A")

            def restrict(h):
                sa, _, _ = self.unpack(h, 3)
                inclusion = self.unfold(self.use("UB5", A=A, base=Q))
                facts = self.join(self.element(sa), sa, inclusion)
                return self.pair(self.iff_out(self.criterion(power, A), facts, True), h)

            same = self.same_comprehension("A", bounded, body, self.right, restrict)
            self.rw(section, same, self.sym(self.definition("WeierSets")))

        with self.statement("WE2"):
            self.comprehension_membership(self.we(1), self.definition("WeierSets"), A, self.left)

        with self.statement("WE3"):
            self.record_q()
            self.need(self.isset(CQ))
            raw = self.separation(CQ, "y", self.op("IsUpperBound", y, A, Q))
            self.rw(raw, self.sym(self.definition("RatUpper", A)))

        with self.statement("WE4"):
            self.comprehension_membership(self.we(3), self.definition("RatUpper", A), y,
                                lambda h: self.set_member(self.left(h)))

        def image_rule(key, **terms):
            self.record_q()
            self.real_field_facts()
            self.claim("EM1")
            return self.lift(MAPS, key, X=CQ, Y=CR, f=j, a=A, **terms)

        def conditions(h):
            return self.unpack(self.iff_out(self.we(2), h), 3)

        with self.statement("WE5") as (h, mx):
            conditions(h)
            rational = self.subset_at(self.use("UB5", A=A, base=Q), x, mx)
            rule = image_rule("IM2", y=jx)
            goal = self.parts(self.tokens(rule))[1]
            self.iff_out(rule, self.witness(goal, x, self.join(rational, mx, self.refl(jx))), True)

        with self.statement("WE6") as (h,):
            exists = conditions(h)[1]
            self.using_witness(exists, "x", lambda _: self.witness(self.goal, jx, self.we(5)))

        with self.statement("WE7"):
            self.use("UB1", u=y, A=A, base=Q)
            self.claim("EM3")
            self.image(j, R, y)

            def compare(h):
                def at(line):
                    _, _, same = self.unpack(line, 3)
                    le = self.use("UB2", u=y, A=A, a=x, base=Q)
                    return self.rw(self.iff_out(self.claim("EM5"), le), same)

                return self.using_witness(self.iff_out(image_rule("IM2", y=a), h), "x", at)

            self.under("a", (self.member(a, image),), compare)
            self.use("UB3", base=R, u=jy, A=image)

        with self.statement("WE8") as (h,):
            subset = image_rule("IM3")
            bounded = conditions(h)[2]
            exists = self.right(self.iff_out(self.use("UB4", base=Q, A=A), bounded))
            self.using_witness(exists, "y", lambda _: self.bounded_above(subset, jy, self.we(7)))

        with self.statement("WE9"):
            self.real_field_facts()
            self.claim("CO3")
            self.we(6)
            self.we(8)
            self.use("LUB1", base=R, A=image)

        with self.statement("WE10"):
            self.we(9)
            self.use("SP1", base=R, A=image, s=sup)
            self.use("UB1", base=R, A=image, u=sup)

        self.supremum_map(domain, "WeierEval", "WE11", "WE12", self.we, 10)

        with self.statement("WE13"):
            self.rw(self.we(10), self.sym(self.we(12)))

        with self.statement("WE14"):
            self.we(9)
            self.use("SP1", base=R, A=image, s=sup)
            self.we(5)
            self.rw(self.use("UB2", base=R, u=sup, A=image, a=jx), self.sym(self.we(12)))

        with self.statement("WE15") as (h, my):
            self.real_field_facts()
            self.claim("EM3")
            self.image(j, R, y)
            self.we(13)
            rule = self.we(4)

            def forward(hit):
                self.right(self.iff_out(rule, hit))
                self.we(7)
                self.we(9)
                return self.rw(self.use("SP2", base=R, A=image, s=sup, u=jy), self.sym(self.we(12)))

            def reverse(_):
                conditions(h)
                subset = self.use("UB5", A=A, base=Q)

                def at(mx):
                    self.subset_at(subset, x, mx)
                    self.image(j, R, x)
                    self.we(14)
                    le = self.use("PS2", jx, self.parse(WA), jy, base=R)
                    return self.iff_out(self.claim("EM5"), le, True)

                self.under("x", (self.member(x, A),), at)
                upper = self.use("UB3", base=Q, A=A, u=y)
                return self.iff_out(rule, self.pair(my, upper), True)

            self.both(forward, reverse)

        self.weier_comparison()
        self.weier_representatives()
        self.weier_quotient()

    def weier_comparison(self):
        A, X, y, R, j = map(self.atom, ("A", "X", "y", "ℝ", "ιℝ"))
        u, v = self.parse(WA), self.parse(WX)
        U, V = self.op("RatUpper", A), self.op("RatUpper", X)
        jy = self.ev(j, y)

        with self.statement("WE16"):
            self.real_field_facts()
            self.claim("EM3")
            self.we(13)
            self.we(13, A=X)

            # If v < u, a rational strictly between them bounds X but cannot bound A.
            def reflect(inclusion):
                def impossible(no):
                    self.iff_out(self.use("LO4", u, v, base=R), no)

                    def separate(w):
                        _, below, _ = self.unpack(w, 3)
                        self.image(j, R, y)
                        bound = self.iff_out(self.we(15, A=X), self.weaken(below), True)
                        hit = self.subset_at(inclusion, y, bound)
                        return self.not_out(self.use("LT3", jy, u, base=R), self.iff_out(self.we(15), hit))

                    return self.using_witness(self.claim("EM9", u=v, v=u), "y", separate)

                return self.by_contradiction(self.leq(u, v, R), impossible)

            def preserve(_):
                def upper(hit):
                    self.left(self.iff_out(self.we(4, A=X), hit))
                    self.image(j, R, y)
                    self.iff_out(self.we(15, A=X), hit)
                    return self.iff_out(self.we(15), self.use("PS2", u, v, jy, base=R), True)

                return self.subset_in(V, U, self.under("y", (self.member(y, V),), upper))

            self.both(reflect, preserve)

        with self.statement("WE17"):
            self.real_field_facts()
            self.we(13)
            self.we(13, A=X)
            forward, backward = self.we(16), self.we(16, A=X, X=A)

            def equal_values(eq):
                refl = self.cite("包含:反射律", terms={"a": U})
                self.iff_out(forward, self.rewrite(eq, refl, lambda t: self.subset(t, U)))
                self.iff_out(backward, self.rewrite(eq, refl, lambda t: self.subset(U, t)))
                return self.use("PS3", u, v, base=R)

            def equal_bounds(eq):
                refl = self.use("PS1", u, base=R)
                vu = self.iff_out(forward, self.rewrite(eq, refl, lambda t: self.leq(u, t, R)), True)
                uv = self.iff_out(backward, self.rewrite(eq, refl, lambda t: self.leq(t, u, R)), True)
                return self.cite("包含:反対称律", terms={"a": U, "b": V},
                                 args=(self.we(3), self.we(3, A=X), uv, vu))

            self.both(equal_values, equal_bounds)

    def weier_representatives(self):
        A, x, y, r = map(self.atom, "Axyr")
        Q, R, j, domain, evaluation = map(self.atom, ("ℚ", "ℝ", "ιℝ", "WeierSets", "WeierEval"))
        CQ, CR = self.car(Q), self.car(R)
        singleton, jx = self.single(x), self.ev(j, x)

        with self.statement("WE18") as (cut,):
            sa, subset, inhabited, outside, _, _ = self.cut_conditions(cut)

            def bounded(w):
                self.unpack(w, 2)
                self.under("x", (self.member(x, A),), lambda _: self.dc(4))
                return self.bounded_above(subset, y, self.use("UB3", u=y, A=A, base=Q))

            bound = self.using_witness(outside, "y", bounded)
            self.iff_out(self.we(2), self.join(sa, inhabited, bound), True)

        with self.statement("WE19"):
            self.we(18)
            self.trans(self.we(12), self.sym(self.dc(10)))

        with self.statement("WE20"):
            lower = self.op("RealCut", r)
            self.dc(20)
            self.pair(self.we(18, A=lower), self.trans(self.we(19, A=lower), self.dc(22)))

        with self.statement("WE21"):
            self.we(11)
            terms = dict(f=evaluation, X=domain, Y=CR)

            def preimage(goal, _):
                return self.witness(goal, self.op("RealCut", y), self.we(20, r=y))

            self.law(self.tmpl(MAPS["SJ3"][1][1], **terms), "y", preimage)
            self.lift(MAPS, "SJ3", **terms)

        def singleton_facts(mx):
            self.record_q()
            sx = self.set_member(mx)
            own = self.iff_out(self.smem(sx, x), self.refl(x), True)
            refl = self.use("PS1", x, base=Q)

            def at(h):
                same = self.iff_out(self.smem(sx, y), h)
                return self.rewrite(self.sym(same), refl, lambda t: self.leq(t, x, Q))

            self.under("y", (self.member(y, singleton),), at)
            return sx, own, self.use("UB3", u=x, A=singleton, base=Q)

        with self.statement("WE22") as (mx,):
            sx, own, upper = singleton_facts(mx)

            def rational(h):
                return self.rw(mx, self.sym(self.iff_out(self.smem(sx, y), h)))

            subset = self.subset_in(singleton, CQ, self.under("y", (self.member(y, singleton),), rational))
            bound = self.bounded_above(subset, x, upper)
            inhabited = self.ei(own, "y", self.member(y, singleton), x)
            self.iff_out(self.we(2, A=singleton), self.join(self.set_single(x), inhabited, bound), True)

        with self.statement("WE23") as (mx,):
            self.real_field_facts()
            self.claim("EM3")
            self.image(j, R, x)
            _, _, upper = singleton_facts(mx)
            self.we(22)
            self.we(13, A=singleton)
            self.we(14, A=singleton)
            hit = self.iff_out(self.we(4, A=singleton, y=x), self.pair(mx, upper), True)
            self.iff_out(self.we(15, A=singleton, y=x), hit)
            self.use("PS3", self.ev(evaluation, singleton), jx, base=R)

    def compose_iff(self, first, second, goal):
        return self.both(lambda h: self.iff_out(second, self.iff_out(first, h)),
                         lambda h: self.iff_out(first, self.iff_out(second, h, True), True), goal)

    def weier_quotient(self):
        A, X, x, y = map(self.atom, "AXxy")
        R, j, domain, evaluation, relation = map(self.atom, ("ℝ", "ιℝ", "WeierSets", "WeierEval", "WeierEq"))
        for name, condition, start in (("WeierEq", UPPER_EQ, 24), ("WeierLe", UPPER_LE, 26)):
            props = {"φ²": (self.parse(condition), ("x", "y"))}
            for offset, key in enumerate(("MPa", "MPb")):
                with self.statement(f"WE{start + offset}"):
                    self.we(1)
                    terms = dict(X=domain, Y=domain)
                    if offset:
                        terms.update(x=A, y=X)
                    fact = self.lift(QUOTIENT_STATEMENTS, key, props=props, **terms)
                    self.rw(fact, self.sym(self.definition(name)))

        with self.statement("WE28"):
            self.compose_iff(self.we(27), self.we(16), self.goal)

        terms = dict(R=relation, f=evaluation, X=domain)
        with self.statement("WE29"):
            self.we(1)
            self.we(24)

            def kernel(goal, mx, my):
                return self.compose_iff(self.we(25, A=x, X=y), self.we(17, A=x, X=y), goal)

            self.law(self.tmpl(STATEMENTS["RC1"][1][2], **terms), "xy", kernel)
            self.lift(STATEMENTS, "RC1", **terms)

        with self.statement("WE30"):
            self.we(1)
            self.we(29)
            self.lift(STATEMENTS, "RC2", **terms)

        with self.statement("WE31"):
            self.real_field_facts()
            self.we(1)
            self.we(21)
            self.we(29)
            self.lift(STATEMENTS, "RC3", Y=self.car(R), **terms)

        with self.statement("WE32"):
            self.we(13)
            value = self.parse(WA)
            lower = self.op("RealCut", value)
            _, same = self.unpack(self.we(20, r=value), 2)
            bounds = self.iff_out(self.we(17, X=lower), self.sym(same), True)
            self.iff_out(self.we(25, X=lower), bounds, True)

        with self.statement("WE33") as (mx,):
            singleton = self.single(x)
            lower = self.op("RealCut", self.ev(j, x))
            own = self.iff_out(self.smem(self.set_member(mx), x), self.refl(x), True)
            excluded = self.dc(29)
            distinct = self.deny(self.eq(singleton, lower), lambda eq: self.not_out(
                excluded, self.rewrite(eq, own, lambda t: self.member(x, t))))
            self.we(22)
            self.pair(distinct, self.rw(self.we(32, A=singleton), self.we(23)))

    def cb(self, number, **terms):
        return self.lift(STATEMENTS, f"CB{number}", **terms)

    def cauchy_bridge(self):
        R, j, x, y, r, s = map(self.atom, ("ℝ", "ιℝ", "x", "y", "r", "s"))
        domain, target = self.cauchy_carrier(), self.car(R)
        relation, projection = self.parse(QCOS), self.parse(CB_PROJECTION)
        quotient = dict(X=domain, R=relation)
        evaluation = dict(X=domain, Y=target, f=projection)

        def rational_quotient():
            # QR2 and QR4 only need the Cauchy ring and its null ideal.
            self.lift(RATIONALS, "QO5")
            self.q_claim("CR2")
            self.q_claim("NL5")
            return self.parse(QC), self.parse(QN)

        def quotient_sets():
            self.cb(2)
            self.lift(QUOTIENT_STATEMENTS, "ER1", **quotient)
            self.rw(self.lift(QUOTIENT_STATEMENTS, "QT1", **quotient), self.sym(self.cb(3)))

        with self.statement("CB1"):
            self.lift(RATIONALS, "QO5")
            self.q_claim("CR3")

        with self.statement("CB2"):
            ring, ideal = rational_quotient()
            self.lift(QUOTIENT_RINGS, "QR2", R=ring, I=ideal)
            self.lift(QUOTIENT_STATEMENTS, "CG1", f=self.op("AddOpr", ring), **quotient)

        with self.statement("CB3"):
            ring, ideal = rational_quotient()
            self.trans(self.claim("RE4"), self.lift(QUOTIENT_RINGS, "QR4", R=ring, I=ideal))

        with self.statement("CB4"):
            self.cb(2)
            self.rw(self.lift(MAPS, "PR3", **quotient), self.sym(self.cb(3)))

        with self.statement("CB5"):
            self.cb(2)
            self.lift(QUOTIENT_STATEMENTS, "PR2", **quotient)

        with self.statement("CB6"):
            self.claim("EM8")
            self.lift(STATEMENTS, "LIM1", x=self.op("∘", j, x), a=self.rclass(x), R=R)

        def limit_value(t):
            return self.lift(STATEMENTS, "LIM12", x=t)

        with self.statement("CB7"):
            self.trans(self.cb(5), self.sym(limit_value(x)))

        with self.statement("CB8"):
            self.claim("RO2")
            convergence = self.claim("EM8")
            self.both(lambda _: self.claim("LM4", R=R, x=self.op("∘", j, x), a=self.rclass(x), b=r),
                      lambda same: self.rw(convergence, same))

        with self.statement("CB9") as (cauchy,):
            # The reverse implication uses EM8 via CB8, even if the limit term equals ∅.
            self.iff_out(self.cb(1), cauchy, True)
            self.rw(self.cb(8), self.sym(limit_value(x)))

        for key, rule in (("CB10", "RK3"), ("CB12", "LQ3")):
            with self.statement(key):
                self.rw(self.claim(rule), self.sym(limit_value(x)), self.sym(limit_value(y)))

        for key, rule in (("CB11", "RK3"), ("CB13", "LQ3")):
            with self.statement(key) as (_, _, first, second):
                left = self.iff_out(self.cb(8), first)
                right = self.iff_out(self.cb(8, x=y, r=s), second)
                self.rw(self.claim(rule), left, right)

        with self.statement("CB14"):
            self.cb(2)
            self.lift(QUOTIENT_STATEMENTS, "ER1", **quotient)
            self.lift(QUOTIENT_STATEMENTS, "ER2", **quotient)

            def criterion(goal, mx, my):
                classes = self.lift(QUOTIENT_STATEMENTS, "EC5", **quotient)
                values = self.rw(classes, self.sym(self.cb(5)), self.sym(self.cb(5, x=y)))
                return self.both(lambda h: self.iff_out(values, h, True),
                                 lambda h: self.iff_out(values, h), goal)

            terms = dict(**quotient, f=projection)
            self.law(self.tmpl(STATEMENTS["RC1"][1][2], **terms), "xy", criterion)
            self.lift(STATEMENTS, "RC1", **terms)

        with self.statement("CB15"):
            quotient_sets()
            self.cb(4)
            self.cb(14)
            self.lift(STATEMENTS, "RC3", R=relation, **evaluation)

        with self.statement("CB16"):
            self.lift(RATIONALS, "QO5")
            self.q_claim("CR13", c=x)
            self.trans(self.cb(5, x=self.constant(x)), self.sym(self.claim("EM2")))

        with self.statement("CB17"):
            self.lift(RATIONALS, "QO5")
            self.q_claim("CR13", c=x)
            self.rw(self.claim("EM8", x=self.constant(x)), self.sym(self.claim("EM2")))

        with self.statement("CB18") as (real,):
            def represent(t, member, same):
                cauchy = self.iff_out(self.cb(1, x=t), member)
                limit = self.iff_out(self.cb(8, x=t), self.sym(same), True)
                return self.witness(self.goal, t, self.pair(cauchy, limit))

            self.representative(real, "x", represent)

        with self.statement("CB19"):
            # Specialize the Phase 1 limit graph to the actual rational embedding.
            self.claim("CO4")
            self.claim("EM3")
            quotient_sets()
            self.cb(4)
            self.lift(MAPS, "SJ1", **evaluation)
            self.claim("LH3", F=R, j=j)
            graph, _ = self.parts(self.goal)

            def agree(_):
                limit = self.claim("LH5", F=R, j=j)
                same = self.iff_out(self.cb(8, r=self.ev(graph, x)), limit)
                return self.trans(self.sym(same), self.sym(self.cb(5)))

            self.under("x", (self.member(x, domain),), agree)
            self.lift(QUOTIENT_STATEMENTS, "MP3", X=domain, Y=target, f=graph, g=projection)

        with self.statement("CB20"):
            zero = self.cb(8, r=self.nil(R))
            self.iff_trans(self.iff_trans(zero, self.claim("RK9")), self.q_claim("NL1"))

        with self.statement("CB21"):
            self.cb(2)
            classes = self.lift(QUOTIENT_STATEMENTS, "EC5", **quotient)
            same = self.claim("RK3")
            self.both(lambda h: self.iff_out(same, self.iff_out(classes, h, True)),
                      lambda h: self.iff_out(classes, self.iff_out(same, h, True)))

    def bm(self, number, **terms):
        return self.lift(STATEMENTS, f"BM{number}", **terms)

    def monotone(self):
        Q, R, j, omega, domain = map(self.atom, ("ℚ", "ℝ", "ιℝ", "ω", "MonoSeqs"))
        x, y, n = map(self.atom, "xyn")
        X, value = self.parse(MX), self.parse(MV)
        target = self.car(R)

        with self.statement("BM1"):
            self.claim("SE1", R=Q)
            sequences = self.parse("({|} u. IsMap(u, ω, Car(ℚ)))")
            body = self.parse(MONO_BODY)
            section = self.separation(sequences, "x", body)
            bounded = self.opened(self.parts(self.tokens(section))[0], "x")

            def restrict(h):
                member = self.iff_out(self.claim("SE2", R=Q), self.left(h), True)
                return self.pair(member, h)

            same = self.same_comprehension("x", bounded, body, self.right, restrict)
            self.rw(section, same, self.sym(self.definition("MonoSeqs")))

        with self.statement("BM2"):
            self.comprehension_membership(self.bm(1), self.definition("MonoSeqs"), x,
                                          lambda h: self.set_of_map(self.left(h)))

        def range_data(h):
            _, _, bounded = self.unpack(self.iff_out(self.bm(2), h), 3)
            self.omega_set()
            self.carrier_is_set(Q)
            return bounded

        seq = dict(X=omega, Y=self.car(Q), f=x)
        with self.statement("BM3") as (h,):
            bounded = range_data(h)
            sx = self.lift(MAPS, "IM1", a=omega, **seq)
            self.lift(NATURALS, 7)
            zero = self.atom("0")
            hit = self.lift(MAPS, "IMa", x=zero, **seq)
            inhabited = self.ei(hit, "y", self.member(y, X), self.ev(x, zero))
            self.iff_out(self.we(2, A=X), self.join(sx, inhabited, bounded), True)

        for key in ("BM4", "BM5"):
            with self.statement(key):
                sets = self.bm(1), self.carrier_is_set(R)

                def evaluated(t, _):
                    self.bm(3, x=t)
                    return self.we(13, A=self.tmpl(MX, x=t))

                total = self.function_total(domain, target, lambda t: self.tmpl(MONO_VALUE, x=t), evaluated)
                v = self.parse(MONO_VALUE)
                condition = self.eq(y, v)
                if key == "BM4":
                    fact = self.map_from_total(condition, domain, target, sets, total)
                else:
                    evaluated(x, None)
                    fact = self.map_value(condition, domain, target, sets, total, x, v, self.refl(v))
                self.rw(fact, self.sym(self.definition("MonoEval")))

        with self.statement("BM6"):
            self.bm(3)
            self.trans(self.bm(5), self.we(12, A=X))

        with self.statement("BM7"):
            self.bm(3)
            self.rw(self.we(9, A=X), self.sym(self.bm(6)))

        with self.statement("BM8"):
            self.bm(7)
            image = self.op("Image", j, X)
            self.use("SP1", base=R, A=image, s=value)
            self.use("UB1", base=R, A=image, u=value)

        with self.statement("BM9") as (h, _):
            range_data(h)
            self.lift(MAPS, "IMa", x=n, **seq)
            self.bm(3)
            self.rw(self.we(14, A=X, x=self.ev(x, n)), self.sym(self.bm(5)))

        self.monotone_limit()
        self.monotone_cauchy()
        self.monotone_comparison()

    def monotone_limit(self):
        x, a, b, e, N, n = map(self.atom, "xabeNn")
        Q, R, j, omega = map(self.atom, ("ℚ", "ℝ", "ιℝ", "ω"))
        X, s = self.parse(MX), self.parse(MV)
        image = self.op("Image", j, X)
        embedded = self.op("∘", j, x)
        seq = dict(X=omega, Y=self.car(Q), f=x, a=omega)
        hom = dict(F=R, j=j, f=x)

        with self.statement("BM10") as (h, _, _):
            self.left(self.iff_out(self.bm(2), h))
            self.real_field_facts()
            embedding = self.claim("EM1")
            self.omega_set()
            sq, sr = self.carrier_is_set(Q), self.carrier_is_set(R)
            self.bm(7)
            self.bm(8)
            zero, neg = self.nil(R), self.opp(e, R)
            low = self.plus(s, neg, R)
            self.use("R12", e, base=R)
            self.use("R6", s, neg, base=R)
            self.rw(self.use("ORG8", zero, e, neg, base=R),
                    self.use("R11", neg, base=R), self.use("R13", e, base=R))
            self.rw(self.use("ORG8", neg, zero, s, base=R),
                    self.use("R8", neg, s, base=R), self.use("R11", s, base=R))
            above = self.use("SP7", low, base=R, s=s, A=image)

            def near(line):
                member, lt = self.unpack(line, 2)
                rule = self.lift(MAPS, "IM2", X=self.car(Q), Y=self.car(R), f=j, a=X, y=a)

                def rational(facts):
                    rational_b, hit, same = self.unpack(facts, 3)
                    self.left(self.named(34, sq, sr, embedding, rational_b,
                                         X=self.car(Q), Y=self.car(R), f=j, x=b))
                    self.rw(self.weaken(lt), self.sym(same))
                    jb = self.ev(j, b)
                    bound = self.claim("OA22", R=R, a=s, b=e, e=jb)
                    bound = self.rw(bound, self.use("R8", e, jb, base=R))

                    def index(found):
                        natural, _, eq = self.unpack(found, 3)
                        return self.witness(self.goal, N, self.pair(natural, self.rw(bound, self.sym(eq))))

                    return self.using_witness(self.iff_out(self.lift(MAPS, "IM2", y=b, **seq), hit), "N", index)

                return self.using_witness(self.iff_out(rule, member), "b", rational)

            self.using_witness(above, "a", near)

        with self.statement("BM11") as (h, _, pos, mN, _, mn, after):
            _, mono, _ = self.unpack(self.iff_out(self.bm(2), h), 3)
            self.real_field_facts()
            self.claim("EM3")
            self.bm(8)
            self.bm(9)
            self.apply(self.uis(mono, N, n), mN, mn, after)
            self.value_in(x, Q, N)
            self.value_in(x, Q, n)
            u, v = self.ev(x, N), self.ev(x, n)
            ju, jv = self.image(j, R, u), self.image(j, R, v)
            self.iff_out(self.claim("EM5", x=u, y=v), self.need(self.leq(u, v, Q)))
            self.use("ORG4", ju, jv, e, base=R)
            self.use("PS2", s, self.plus(ju, e, R), self.plus(jv, e, R), base=R)
            self.weaken(pos)
            self.claim("OA26", R=R, a=jv, b=s, e=e)
            gap = self.claim("OA25", R=R, a=s, b=jv, e=e)
            self.rw(gap, self.claim("OA17", R=R, a=self.plus(jv, self.opp(s, R), R)),
                    self.sym(self.claim("GC2", **hom)))

        with self.statement("BM12") as (h,):
            self.base = R
            self.left(self.iff_out(self.bm(2), h))
            self.claim("RO2")
            self.claim("EM3")
            self.claim("GC1", **hom)
            self.bm(8)

            def close(e_):
                def tail(index, natural, near):
                    return self.eventually(embedded, s, e_, index, natural, lambda *_: self.bm(11))

                return self.threshold(self.bm(10), "N", tail)

            self.every_positive(close)
            self.claim("LM3", R=R, x=embedded, a=s)

    def monotone_cauchy(self):
        Q, R, j, x = map(self.atom, ("ℚ", "ℝ", "ιℝ", "x"))
        embedded = self.op("∘", j, x)
        s = self.parse(MV)

        # Pull the two-index estimate back through the ordered ring embedding.
        with self.statement("BM13"):
            self.base = Q
            self.record_q()
            self.claim("RO2")
            self.claim("EM3")

            def close(e):
                je = self.image(j, R, e)
                self.claim("OH2", j=j, F=R, x=e)
                tail = self.claim("CS2", R=R, x=embedded, e=je)

                def beyond(index, natural, law):
                    def reflect(n, m, *guards):
                        near = self.pair_beyond(law, n, m, *guards)
                        for k in (n, m):
                            self.value_in(x, Q, k)
                            near = self.rw(near, self.claim("GC2", F=R, j=j, f=x, n=k))
                        u, v = self.ev(x, n), self.ev(x, m)
                        neg, gap = self.opp(v), self.minus(u, v)
                        self.use("R12", v)
                        self.use("R6", u, neg)
                        self.use("AB3", gap)
                        split = self.use("RH3", u, neg, base=Q, f=j, S=R)
                        flip = self.use("RH9", v, base=Q, f=j, S=R)
                        near = self.rw(near, self.sym(self.rw(split, flip)), self.claim("EM6", x=gap))
                        return self.iff_out(self.claim("EM5", x=self.norm(gap), y=e), near, True)

                    return self.eventually_cauchy(x, e, index, natural, reflect)

                return self.threshold(tail, "N", beyond)

            self.every_positive(close)
            self.claim("CS3", R=Q)

        with self.statement("BM14") as (h,):
            self.left(self.iff_out(self.bm(2), h))
            self.claim("RO2")
            self.bm(12)
            self.claim("LM10", R=R, x=embedded, a=s)
            self.bm(13)

        with self.statement("BM15"):
            self.claim("RO2")
            self.bm(12)
            self.sym(self.lift(STATEMENTS, "LIM3", R=R, x=embedded, a=s))

        with self.statement("BM16"):
            self.iff_out(self.cb(1), self.bm(14), True)
            self.sym(self.iff_out(self.cb(8, r=s), self.bm(12)))

    def monotone_comparison(self):
        x, y, n, m, a = map(self.atom, "xynma")
        Q, R, omega = map(self.atom, ("ℚ", "ℝ", "ω"))
        domain, evaluation = self.atom("MonoSeqs"), self.atom("MonoEval")
        s, t = self.ev(evaluation, x), self.ev(evaluation, y)

        for key, rule in (("BM17", 11), ("BM19", 13)):
            with self.statement(key):
                for seq in (x, y):
                    self.iff_out(self.cb(1, x=seq), self.bm(14, x=seq), True)
                    self.bm(12, x=seq)
                criterion = self.cb(rule, r=s, s=t)
                if key == "BM17":
                    self.both(lambda h: self.iff_out(criterion, h, True), lambda h: self.iff_out(criterion, h))

        with self.statement("BM18"):
            self.bm(3)
            self.bm(3, x=y)
            self.rw(self.we(16, A=self.parse(MX), X=self.parse(MY)),
                    self.sym(self.bm(5)), self.sym(self.bm(5, x=y)))

        for name, condition, start in (("MonoEq", CB_NULL, 20), ("MonoLe", MONO_ORDER, 22)):
            props = {"φ²": (self.parse(condition), ("x", "y"))}
            for offset, key in enumerate(("MPa", "MPb")):
                with self.statement(f"BM{start + offset}"):
                    self.bm(1)
                    fact = self.lift(QUOTIENT_STATEMENTS, key, props=props, X=domain, Y=domain)
                    self.rw(fact, self.sym(self.definition(name)))

        with self.statement("BM24"):
            self.compose_iff(self.bm(23), self.bm(18), self.goal)

        terms = dict(R=self.atom("MonoEq"), f=evaluation, X=domain)
        with self.statement("BM25"):
            self.bm(1)
            self.bm(20)
            self.law(self.tmpl(STATEMENTS["RC1"][1][2], **terms), "xy",
                     lambda goal, *_: self.compose_iff(self.bm(21), self.bm(17), goal))
            self.lift(STATEMENTS, "RC1", **terms)

        with self.statement("BM26"):
            self.bm(1)
            self.bm(25)
            self.lift(STATEMENTS, "RC2", **terms)

        c = self.parse("ω × {}(x)")
        X = self.op("Image", c, omega)
        with self.statement("BM27"):
            self.lift(RATIONALS, "QO5")
            self.omega_set()
            self.carrier_is_set(Q)
            mapped = self.claim("SE4", R=Q, c=x)
            refl = self.use("PS1", x, base=Q)
            criterion = self.bm(2, x=c)
            body = self.parts(self.tokens(criterion))[1]
            law = self.parts(self.parts(body)[1])[0]

            def constant(_, *guards):
                left = self.sym(self.claim("SE5", R=Q, c=x, n=n))
                right = self.sym(self.claim("SE5", R=Q, c=x, n=m))
                first = self.rewrite(left, refl, lambda z: self.leq(z, x, Q))
                return self.rewrite(right, first, lambda z: self.leq(self.ev(c, n), z, Q))

            mono = self.law(law, "nm", constant)
            seq = dict(f=c, X=omega, Y=self.car(Q), a=omega)
            subset = self.lift(MAPS, "IM3", **seq)

            def upper(h):
                def at(found):
                    _, _, eq = self.unpack(found, 3)
                    same = self.trans(self.sym(self.claim("SE5", R=Q, c=x)), eq)
                    return self.rewrite(same, refl, lambda z: self.leq(z, x, Q))

                return self.using_witness(self.iff_out(self.lift(MAPS, "IM2", y=a, **seq), h), "n", at)

            self.under("a", (self.member(a, X),), upper)
            bound = self.bounded_above(subset, x, self.use("UB3", u=x, A=X, base=Q))
            self.iff_out(criterion, self.join(mapped, mono, bound), True)

        with self.statement("BM28"):
            self.bm(27)
            self.bm(12, x=c)
            self.cb(17)
            self.claim("RO2")
            j = self.atom("ιℝ")
            self.claim("LM4", R=R, x=self.op("∘", j, c), a=self.ev(evaluation, c), b=self.ev(j, x))

    def prefix_indices(self):
        n, m, zero, order = map(self.atom, ("n", "m", "0", "ordN"))
        with self.statement("IX1"):
            case = self.or_in(self.refl(n), self.member(n, n), True)
            self.iff_out(self.lift(INTEGER_STATEMENTS, "NO4", m=n), case, True)

        with self.statement("IX2") as (mk, mn, mm, *_):
            car = self.natural_order()
            for natural in (mk, mn, mm):
                self.in_order(natural, car)
            self.use("PS2", self.atom("k"), n, m, base=order)

        with self.statement("IX3"):
            ring = self.use("OF1")
            self.join(ring, self.need(self.op("IsPoset", self.base)), self.need(self.op("IsRing", self.base)))

        with self.statement("IX4"):
            self.join(*(self.claim(key) for key in ("RO2", "AF1", "EM3", "DS2", "DS4", "DS5")))

        with self.statement("PX1") as (mn, _):
            car = self.natural_order()
            self.in_order(mn, car)
            self.in_order(self.lift(NATURALS, 7), car)
            self.lift(INTEGER_STATEMENTS, "NO10")
            self.use("PS3", n, zero, base=order)

        with self.statement("PX2") as (_, _, le):
            sn = self.op("succ", n)
            self.lift(NATURALS, 8)
            self.lift(NATURALS, 9)
            rule = self.lift(INTEGER_STATEMENTS, "NO4", n=m, m=sn)
            left, right = self.parts(self.goal)

            def inside(h):
                choice = self.iff_out(self.ui(self.lift(NATURALS, 2, a=n), m), h)
                old = self.iff_out(self.lift(INTEGER_STATEMENTS, "NO4", n=m, m=n), choice, True)
                return self.or_in(old, right)

            self.split(self.iff_out(rule, le), inside, lambda h: self.or_in(h, left, True))

        with self.statement("PX3"):
            sm = self.op("succ", m)
            self.lift(NATURALS, 8, n=m)
            self.lift(NATURALS, 9, n=m)
            hit = self.lift(NATURALS, 3, a=m)
            rule = self.lift(INTEGER_STATEMENTS, "NO4", n=m, m=sm)
            self.iff_out(rule, self.or_in(hit, self.eq(m, sm)), True)
            self.lift(STATEMENTS, "IX2", k=n, n=m, m=sm)

    def prefix_extrema(self, maximum):
        Q, omega, order, zero = map(self.atom, ("ℚ", "ω", "ordN", "0"))
        f, n, m, k, i, x, y, u = map(self.atom, "fnmkixyu")
        cq = self.car(Q)
        prefix = "PX" if maximum else "PN"
        name = "PrefixMax" if maximum else "PrefixMin"

        def rule(number, **terms):
            return self.lift(STATEMENTS, prefix + str(number), **terms)

        def compare(a, b):
            return self.leq(a, b, Q) if maximum else self.leq(b, a, Q)

        def chain(a, b, c):
            args = (a, b, c) if maximum else (c, b, a)
            return self.use("PS2", *args, base=Q)

        def at_index(law, index, natural, le):
            return self.apply(self.ui(law, index), natural, le)

        def attained(index, value, member, witness, natural, le, equal, bound):
            cond = self.tmpl(prefix_condition("n", "y", maximum), n=index, y=value)
            some, _ = self.parts(cond)
            hit = self.witness(some, witness, self.join(natural, le, equal))
            goal = self.tmpl(STATEMENTS[prefix + "4"][2], n=index)
            return self.witness(goal, value, self.join(member, hit, bound))

        with self.statement(prefix + "4") as (_, mn):
            self.lift(RATIONALS, "QO5")
            z = self.lift(NATURALS, 7)
            le0 = self.lift(STATEMENTS, "IX1", n=zero)
            f0 = self.ev(f, zero)
            first = self.value_in(f, Q, zero)
            refl = self.use("PS1", f0, base=Q)

            def start(mi, le):
                eq = self.lift(STATEMENTS, "PX1", n=i)
                return self.rewrite(self.sym(eq), refl, lambda t: compare(self.ev(f, t), f0))

            initial = self.under("i", (self.member(i, omega), self.leq(i, zero, order)), start)
            base = attained(zero, f0, first, zero, z, le0, self.refl(f0), initial)
            sn = self.op("succ", n)
            last = self.ev(f, sn)

            def extend(natural, hypothesis):
                nxt = self.lift(NATURALS, 8)
                same = self.lift(STATEMENTS, "IX1", n=sn)
                member = self.value_in(f, Q, sn)

                def old(facts):
                    mu, hit, bound = self.unpack(facts, 3)

                    def choose_new(take_last):
                        value = last if take_last else u

                        def check(mi, before):
                            choice = self.lift(STATEMENTS, "PX2", m=i)

                            def earlier(le):
                                old_le = at_index(bound, i, mi, le)
                                if not take_last:
                                    return old_le
                                self.value_in(f, Q, i)
                                return chain(self.ev(f, i), u, last)

                            def final(eq):
                                fact = (self.use("PS1", last, base=Q) if take_last
                                        else self.need(compare(last, u)))
                                return self.rewrite(self.sym(eq), fact, lambda t: compare(self.ev(f, t), value))

                            return self.split(choice, earlier, final)

                        law = self.under("i", (self.member(i, omega), self.leq(i, sn, order)), check)
                        if take_last:
                            return attained(sn, last, member, sn, nxt, same, self.refl(last), law)

                        def previous(found):
                            mk, _, eq = self.unpack(found, 3)
                            larger = self.lift(STATEMENTS, "PX3", n=k, m=n)
                            return attained(sn, u, mu, k, mk, larger, eq, law)

                        return self.using_witness(hit, "k", previous)

                    return self.split(self.use("LO2", u, last, base=Q),
                                      lambda _: choose_new(maximum), lambda _: choose_new(not maximum))

                return self.using_witness(hypothesis, "u", old)

            step = self.under("n", (self.member(n, omega), self.goal), extend)
            all_n = self.cite(NATURALS[10][0], {"φ¹": (self.goal, ("n",))}, args=(base, step))
            self.mp(self.ui(all_n, n), mn)

        condition = self.parse(prefix_condition("x", "y", maximum))
        with self.statement(prefix + "5"):
            self.lift(RATIONALS, "QO5")

            def total(mx):
                predicate = self.conj(self.member(y, cq), condition)

                def found(holds):
                    _, hit, bound = self.unpack(holds, 3)
                    candidate = self.assume(predicate)
                    _, second, other = self.unpack(candidate, 3)

                    def dominated(exists, law):
                        def at(w):
                            mk, before, eq = self.unpack(w, 3)
                            return self.rw(at_index(law, k, mk, before), eq)

                        return self.using_witness(exists, "k", at)

                    dominated(hit, other)
                    dominated(second, bound)
                    eq = self.use("PS3", y, u, base=Q)
                    unique = self.gen(self.close(candidate, eq), "y")
                    return self.cite("一意存在:導入", {"φ¹": (predicate, ("y",))}, {"t": u},
                                     args=(holds, unique))

                return self.using_witness(rule(4, n=x), "u", found)

            self.under("x", (self.member(x, omega),), total)

        with self.statement(prefix + "6"):
            sets = self.omega_set(), self.carrier_is_set(Q)
            mapped = self.map_from_total(condition, omega, cq, sets, rule(5))
            self.rw(mapped, self.sym(self.definition(name, f)))

        with self.statement(prefix + "7") as (_, mn):
            sets = self.omega_set(), self.carrier_is_set(Q)
            total = rule(5)

            def value(facts):
                law = self.right(facts)
                self.left(facts)
                eq = self.map_value(condition, omega, cq, sets, total, n, u, law)
                eq = self.rw(eq, self.sym(self.definition(name, f)))
                return self.rw(law, self.sym(eq))

            self.using_witness(rule(4), "u", value)

        with self.statement(prefix + "8") as (_, mn):
            at_index(self.right(rule(7)), n, mn, self.lift(STATEMENTS, "IX1"))

        with self.statement(prefix + "9"):
            hit = self.left(rule(7))
            bound = self.right(rule(7, n=m))

            def earlier(facts):
                mk, _, eq = self.unpack(facts, 3)
                le = self.lift(STATEMENTS, "IX2")
                return self.rw(at_index(bound, k, mk, le), eq)

            self.using_witness(hit, "k", earlier)

    def ga(self, number, **terms):
        return self.lift(STATEMENTS, f"GA{number}", **terms)

    def grid_field(self, field):
        if field == self.atom("ℚ"):
            self.lift(RATIONALS, "QO5")
        else:
            self.claim("RO2")
        self.unpack(self.lift(STATEMENTS, "IX3", R=field), 3)

    def grid_points(self):
        Q, R, Z, j, omega = map(self.atom, ("ℚ", "ℝ", "ℤ", "ιℝ", "ω"))
        r, n, x, y = map(self.atom, "rnxy")
        g, h, step, d = map(self.parse, (GRID_G, GRID_H, STEP, SUCCESSORS))
        single, low = self.single(r), self.parse(lower_point("n"))

        with self.statement("GA1") as (mn,):
            self.claim("DS2")
            self.value_in(d, Z, n)
            self.mp(self.ui(self.claim("DS4"), n), mn)
            *_, positive, member = self.denominator(self.ev(d, n))
            self.pair(member, positive)

        def grid_fact(key):
            self.claim("CO4")
            self.unpack(self.lift(STATEMENTS, "IX4"), 6)
            self.unpack(self.claim("LH8a", F=R, s=r), 3)
            fact = self.claim(key, F=R, j=j, A=single, d=d)
            return self.rw(fact, self.sym(self.definition("GridUp", r)))

        with self.statement("GA2"):
            grid_fact("GL8")

        with self.statement("GA3") as (mr, _):
            grid_fact("GL10")
            self.iff_out(self.smem(self.set_member(mr), r), self.refl(r), True)
            self.use("UB2", u=self.ev(j, self.ev(g, n)), a=r, A=single, base=R)

        with self.statement("GA5"):
            self.grid_field(Q)
            self.ga(2)
            self.value_in(g, Q, n)
            self.left(self.ga(1))
            self.use("R6", self.ev(g, n), self.opp(step, Q), base=Q)

        with self.statement("GA4"):
            missing = grid_fact("GL11")
            self.ga(5)
            jl = self.image(j, R, low)
            self.use("SP1", s=r, A=single, base=R)
            self.named(33, f=j, x=low)
            forbidden = self.deny(self.leq(r, jl, R), lambda _: self.not_out(
                missing, self.use("UB6", base=R, A=single, u=r, v=jl)))
            self.iff_out(self.use("LO4", r, jl, base=R), forbidden)

        def point(t):
            return self.tmpl(lower_point("n"), n=t)

        for key in ("GA6", "GA7"):
            with self.statement(key):
                sets = self.omega_set(), self.carrier_is_set(Q)
                total = self.function_total(omega, self.car(Q), point, lambda t, _: self.ga(5, n=t))
                condition = self.eq(y, point(x))
                if key == "GA6":
                    fact = self.map_from_total(condition, omega, self.car(Q), sets, total)
                else:
                    self.ga(5)
                    fact = self.map_value(condition, omega, self.car(Q), sets, total, n, low, self.refl(low))
                self.rw(fact, self.sym(self.definition("GridLow", r)))

        for key, source, rule, prefix in (("GA8", h, 6, "PX6"), ("GA9", g, 2, "PN6")):
            with self.statement(key):
                self.ga(rule)
                self.lift(STATEMENTS, prefix, f=source)

    def grid_intervals(self):
        Q, R, j = map(self.atom, ("ℚ", "ℝ", "ιℝ"))
        n, k = map(self.atom, "nk")
        a, b, g, h, step = map(self.parse, (GRID_A, GRID_B, GRID_G, GRID_H, STEP))
        an, bn, gn = (self.ev(t, n) for t in (a, b, g))

        for key, source, mapped, prefix in (("GA10", h, 6, "PX7"), ("GA11", g, 2, "PN7")):
            with self.statement(key):
                self.ga(mapped)
                hit = self.left(self.lift(STATEMENTS, prefix, f=source))

                def endpoint(found):
                    _, _, eq = self.unpack(found, 3)
                    if key == "GA10":
                        below = self.weaken(self.ga(4, n=k))
                        return self.rw(below, self.sym(self.ga(7, n=k)), eq)
                    return self.rw(self.ga(3, n=k), eq)

                self.using_witness(hit, "k", endpoint)

        with self.statement("GA12"):
            self.pair(self.ga(10), self.ga(11))

        with self.statement("GA13"):
            self.grid_field(R)
            self.claim("EM3")
            self.ga(8)
            self.ga(9)
            self.value_in(a, Q, n)
            self.value_in(b, Q, n)
            self.ga(10)
            self.ga(11)
            ja, jb = self.image(j, R, an), self.image(j, R, bn)
            order = self.use("PS2", ja, self.atom("r"), jb, base=R)
            self.iff_out(self.claim("EM5", x=an, y=bn), order, True)

        for key, source, mapped, prefix in (("GA14", h, 6, "PX9"), ("GA15", g, 2, "PN9")):
            with self.statement(key):
                self.ga(mapped)
                self.lift(STATEMENTS, prefix, f=source)

        with self.statement("GA16"):
            self.join(self.ga(14), self.ga(13, n=self.atom("m")), self.ga(15))

        with self.statement("GA17"):
            self.grid_field(Q)
            for rule, seq in ((2, g), (8, a), (9, b)):
                self.ga(rule)
                self.value_in(seq, Q, n)
            self.ga(6)
            self.left(self.ga(1))
            self.rw(self.lift(STATEMENTS, "PX8", f=h), self.ga(7))
            upper = self.q_claim("OA22", a=gn, b=step, e=an)
            self.rw(upper, self.use("R8", step, an, base=Q))
            self.lift(STATEMENTS, "PN8", f=g)
            self.use("PS2", bn, gn, self.plus(an, step, Q), base=Q)

    def grid_width(self):
        Q, n = self.atom("ℚ"), self.atom("n")
        a, b, width, step, d = map(self.parse, (GRID_A, GRID_B, GRID_WIDTH, STEP, SUCCESSORS))
        an, bn = self.ev(a, n), self.ev(b, n)
        negative = self.opp(a, self.parse("SeqRing(ℚ)"))

        for key in ("GA18", "GA19"):
            with self.statement(key):
                self.grid_field(Q)
                self.ga(8)
                self.ga(9)
                self.q_claim("SR9", x=a)
                self.q_claim("SR9", x=b)
                self.q_claim("SR37", x=a)
                if key == "GA18":
                    self.q_claim("SR14", x=b, y=negative)
                    self.q_claim("SR8", x=width)
                else:
                    self.rw(self.q_claim("SR12", x=b, y=negative), self.q_claim("SR38", x=a))

        with self.statement("GA20"):
            self.base = Q
            self.grid_field(Q)
            self.ga(8)
            self.ga(9)
            self.value_in(a, Q, n)
            self.value_in(b, Q, n)
            self.left(self.ga(1))
            self.ga(17)
            bound = self.q_claim("OA23", a=bn, b=an, e=step)
            self.iff_out(self.use("ORG9", an, bn), self.ga(13))
            absolute = self.use("AB1", self.minus(bn, an))
            self.rw(bound, self.sym(absolute), self.sym(self.ga(19)))

        with self.statement("GA21"):
            self.base = Q
            self.grid_field(Q)
            self.ga(18)
            self.claim("DS2")
            self.claim("DS5")

            def close(e):
                def tail(index, natural, law):
                    def near(index_n, mn, after):
                        self.beyond(law, mn, after)
                        self.left(self.ga(1))
                        self.value_in(width, Q, n)
                        self.ga(20)
                        value = self.ev(width, n)
                        bound = self.use("PS2", self.norm(value), step, e)
                        return self.rw(bound, self.sym(self.q_claim("OA17", a=value)))

                    return self.eventually(width, self.nil(), e, index, natural, near)

                return self.threshold(self.claim("DS1", d=d, x=e), "N", tail)

            self.every_positive(close)
            self.q_claim("LM3", x=width, a=self.nil())

    def grid_monotone(self):
        Q, omega, zero, x, n = map(self.atom, ("ℚ", "ω", "0", "x", "n"))
        a, b = self.parse(GRID_A), self.parse(GRID_B)
        X, upper = self.op("Image", a, omega), self.ev(b, zero)
        with self.statement("GA22"):
            self.grid_field(Q)
            self.omega_set()
            self.carrier_is_set(Q)
            self.ga(8)
            self.ga(9)
            self.lift(NATURALS, 7)
            self.value_in(b, Q, zero)
            seq = dict(f=a, X=omega, Y=self.car(Q), a=omega)
            subset = self.lift(MAPS, "IM3", **seq)

            def compare(h):
                def term(found):
                    _, _, eq = self.unpack(found, 3)
                    self.lift(INTEGER_STATEMENTS, "NO10")
                    self.ga(15, n=zero, m=n)
                    self.ga(13)
                    self.value_in(a, Q, n)
                    self.value_in(b, Q, n)
                    return self.rw(self.use("PS2", self.ev(a, n), self.ev(b, n), upper, base=Q), eq)

                return self.using_witness(self.iff_out(self.lift(MAPS, "IM2", y=x, **seq), h), "n", term)

            self.under("x", (self.member(x, X),), compare)
            self.bounded_above(subset, upper, self.use("UB3", A=X, u=upper, base=Q))

        with self.statement("GA23"):
            criterion = self.bm(2, x=a)
            body = self.parts(self.tokens(criterion))[1]
            law = self.parts(self.parts(body)[1])[0]
            mono = self.law(law, "nm", lambda *_: self.ga(14))
            self.iff_out(criterion, self.join(self.ga(8), mono, self.ga(22)), True)

    def grid_convergence(self):
        R, Q, j = map(self.atom, ("ℝ", "ℚ", "ιℝ"))
        u, v, r, e, n = map(self.atom, "uvren")
        a, b, step, d = map(self.parse, (GRID_A, GRID_B, STEP, SUCCESSORS))
        an, bn = self.ev(a, n), self.ev(b, n)

        with self.statement("GA24") as (_, _, _, _, positive, *_):
            self.base = R
            self.grid_field(R)
            self.weaken(positive)
            self.use("PS2", r, v, self.plus(u, e))
            self.use("ORG4", u, r, e)
            self.use("PS2", v, self.plus(u, e), self.plus(r, e))
            self.claim("OA26", R=R, a=u, b=r, e=e)
            self.claim("OA26", R=R, a=r, b=v, e=e)

            def near(t):
                bound = self.claim("OA25", R=R, a=r, b=t, e=e)
                return self.rw(bound, self.claim("OA17", R=R, a=self.minus(t, r)))

            self.pair(near(u), near(v))

        with self.statement("GA25"):
            self.grid_field(R)
            self.grid_field(Q)
            self.claim("EM3")
            self.ga(8)
            self.ga(9)
            self.value_in(a, Q, n)
            self.value_in(b, Q, n)
            self.left(self.ga(1))
            ja, jb, delta = (self.image(j, R, t) for t in (an, bn, step))
            total = self.plus(an, step, Q)
            self.use("R6", an, step, base=Q)
            width = self.iff_out(self.claim("EM5", x=bn, y=total), self.ga(17))
            self.rw(width, self.use("RH3", an, step, base=Q, f=j, S=R))
            self.use("ORG7", delta, e, ja, base=R)
            self.use("PS2", jb, self.plus(ja, delta, R), self.plus(ja, e, R), base=R)
            self.unpack(self.ga(12), 2)
            self.ga(24, u=ja, v=jb)

        for key, seq, mapped, side in (("GA26", a, 8, self.left), ("GA27", b, 9, self.right)):
            with self.statement(key):
                self.base = R
                embedded = self.op("∘", j, seq)
                self.unpack(self.lift(STATEMENTS, "IX4"), 6)
                self.ga(mapped)
                self.claim("GC1", F=R, j=j, f=seq)

                def close(epsilon):
                    def smaller(q, facts):
                        self.unpack(facts, 3)
                        jq = self.image(j, R, q)

                        def tail(index, natural, law):
                            def near_term(i, mi, after):
                                fine = self.beyond(law, mi, after)
                                self.left(self.ga(1))
                                delta = self.image(j, R, step)
                                self.iff_out(self.claim("EM5", x=step, y=q), fine)
                                self.use("PS2", delta, jq, epsilon, base=R)
                                bound = side(self.ga(25))
                                return self.rw(bound, self.sym(self.claim("GC2", F=R, j=j, f=seq, n=i)))

                            return self.eventually(embedded, r, epsilon, index, natural, near_term)

                        return self.threshold(self.claim("DS1", d=d, x=q), "N", tail)

                    return self.choose(self.claim("AF4", F=R, j=j, x=epsilon), "q", smaller)

                self.every_positive(close)
                self.claim("LM3", R=R, x=embedded, a=r)

        with self.statement("GA28"):
            self.claim("RO2")
            self.ga(23)
            self.bm(12, x=a)
            self.ga(26)
            self.claim("LM4", R=R, x=self.op("∘", j, a), a=self.ev(self.atom("MonoEval"), a), b=r)

        with self.statement("GA29"):
            nested, rest = self.parts(self.parts(self.parts(self.goal)[1])[1])
            covers = self.parts(rest)[1]
            nesting = self.law(nested, "nm", lambda *_: self.ga(16))
            inclusion = self.law(covers, "n", lambda *_: self.ga(12))
            self.join(self.ga(8), self.ga(9), nesting, self.ga(21), inclusion)

    def ni(self, number, **terms):
        return self.lift(STATEMENTS, f"NI{number}", **terms)

    def intervals(self):
        Q, x, a, b, c, d, z = map(self.atom, "ℚxabcdz")
        l, u = map(self.parse, (IL, IR))
        pair = self.ordered(a, b)
        for key, symbol, side in (("NI1", "IntLeft", self.left), ("NI2", "IntRight", self.right)):
            with self.statement(key) as (ma, mb):
                sa, sb = self.set_of_map(ma), self.set_of_map(mb)
                definition = self.definition(symbol, pair)
                exists = self.opened(self.parts(self.tokens(definition))[1], "z")

                def extract(found):
                    sc, sd, eq, hit = self.unpack(found, 4)
                    same = self.cite("ZF:順序対の成分一致", terms=dict(a=a, b=b, c=c, d=d),
                                     args=(sa, sb, sc, sd, eq))
                    return self.rw(hit, self.sym(side(same)))

                def include(hit):
                    facts = self.join(sa, sb, self.refl(pair), hit)
                    return self.witness(exists, a, self.witness(self.opened(exists, "a"), b, facts))

                self.comprehension_value(definition, sa if key == "NI1" else sb,
                                         lambda h: self.using_witness(h, "c", lambda k:
                                             self.using_witness(k, "d", extract)), include)

        def pair_set(h):
            eq, ml, mu, _ = self.unpack(h, 4)
            self.set_of_map(ml)
            self.set_of_map(mu)
            return self.rw(self.set_ordered(l, u), self.sym(eq))

        with self.statement("NI3"):
            seq = self.parse("({|} v. IsMap(v, ω, Car(ℚ)))")
            sequences = self.claim("SE1", R=Q)
            square = self.op("×", seq, seq)
            self.cite("直積:集合性", terms=dict(X=seq, Y=seq), args=(sequences, sequences))
            body = self.parse(IN_BODY)
            section = self.separation(square, "x", body)
            bounded = self.opened(self.parts(self.tokens(section))[0], "x")

            def restrict(h):
                eq, ml, mu, _ = self.unpack(h, 4)
                rule = self.cite("直積:順序対の所属", terms=dict(X=seq, Y=seq, a=l, b=u),
                                 args=(sequences, sequences, self.set_of_map(ml), self.set_of_map(mu)))
                left = self.iff_out(self.claim("SE2", R=Q, x=l), ml, True)
                right = self.iff_out(self.claim("SE2", R=Q, x=u), mu, True)
                return self.pair(self.rw(self.iff_out(rule, self.pair(left, right), True), self.sym(eq)), h)

            same = self.same_comprehension("x", bounded, body, self.right, restrict)
            self.rw(section, same, self.sym(self.definition("IntSeqs")))

        with self.statement("NI4"):
            self.comprehension_membership(self.ni(3), self.definition("IntSeqs"), x, pair_set)

        with self.statement("NI5") as guards:
            rule = self.ni(4, x=pair)
            body = self.rw(rule, self.ni(1), self.ni(2))
            self.iff_out(body, self.join(self.refl(pair), *guards), True)

        with self.statement("NI6") as (h,):
            _, ml, mu, _ = self.unpack(self.iff_out(self.ni(4), h), 4)
            self.pair(ml, mu)

        n, m, zero = map(self.atom, "nm0")
        ln, un, lm, um = self.ev(l, n), self.ev(u, n), self.ev(l, m), self.ev(u, m)
        with self.statement("NI7") as (h, mn, mm, after):
            _, _, _, law, _ = self.unpack(self.iff_out(self.ni(4), h), 5)
            self.apply(self.uis(law, n, m), mn, mm, after)

        with self.statement("NI8"):
            self.unpack(self.ni(6), 2)
            self.omega_set()
            self.carrier_is_set(Q)
            self.pair(self.value_in(l, Q, n), self.value_in(u, Q, n))

        with self.statement("NI9"):
            self.lift(STATEMENTS, "IX1")
            self.left(self.right(self.ni(7, m=n)))

        with self.statement("NI10") as (_, mn, mm):
            self.grid_field(Q)
            car = self.natural_order()
            self.in_order(mn, car)
            self.in_order(mm, car)
            self.unpack(self.ni(8), 2)
            self.unpack(self.ni(8, n=m), 2)

            def compare(i, k, middle):
                self.unpack(self.ni(7, n=i, m=k), 3)
                return self.use("PS2", ln, middle, um, base=Q)

            self.split(self.use("LO2", n, m, base=self.atom("ordN")),
                       lambda _: compare(n, m, lm), lambda _: compare(m, n, un))

        with self.statement("NI11"):
            self.grid_field(Q)
            omega = self.atom("ω")
            self.omega_set()
            self.carrier_is_set(Q)
            ml, _ = self.unpack(self.ni(6), 2)
            self.lift(NATURALS, 7)
            self.unpack(self.ni(8, n=zero), 2)
            X, upper = self.op("Image", l, omega), self.ev(u, zero)
            seq = dict(f=l, X=omega, Y=self.car(Q), a=omega)
            subset = self.lift(MAPS, "IM3", **seq)

            def compare(h):
                def term(found):
                    _, _, eq = self.unpack(found, 3)
                    return self.rw(self.ni(10, m=zero), eq)

                return self.using_witness(self.iff_out(self.lift(MAPS, "IM2", y=a, **seq), h), "n", term)

            self.under("a", (self.member(a, X),), compare)
            bounded = self.bounded_above(subset, upper, self.use("UB3", A=X, u=upper, base=Q))
            rule = self.bm(2, x=l)
            law = self.parts(self.parts(self.parts(self.tokens(rule))[1])[1])[0]
            mono = self.law(law, "nm", lambda *_: self.left(self.ni(7)))
            self.iff_out(rule, self.join(ml, mono, bounded), True)

        for key, number in (("NI12", 8), ("NI13", 12)):
            with self.statement(key):
                self.ni(11)
                self.bm(number, x=l)

    def interval_limits(self):
        R, Q, j, omega = map(self.atom, ("ℝ", "ℚ", "ιℝ", "ω"))
        x, y, n, m, r, q, e = map(self.atom, "xynmrqe")
        l, u, value, width = map(self.parse, (IL, IR, IN_VALUE, IW))
        ln, un = self.ev(l, n), self.ev(u, n)
        jl, ju = self.op("∘", j, l), self.op("∘", j, u)

        def composed(f, i):
            return self.claim("GC2", F=R, j=j, f=f, n=i)

        with self.statement("NI14"):
            self.grid_field(R)
            self.claim("EM3")
            self.unpack(self.ni(6), 2)
            self.unpack(self.ni(8), 2)
            upper = self.image(j, R, un)
            self.ni(13)
            self.claim("LM5", R=R, c=upper)

            def at(_):
                self.unpack(self.ni(8, n=m), 2)
                compare = self.ni(10, n=m, m=n)
                embedded = self.iff_out(self.claim("EM5", x=self.ev(l, m), y=un), compare)
                return self.rw(embedded, self.sym(composed(l, m)), self.sym(self.claim("SE5", R=R, c=upper, n=m)))

            self.under("m", (self.member(m, omega),), at)
            self.claim("LM9", R=R, x=jl, y=self.constant(upper), a=value, b=upper)

        with self.statement("NI15"):
            self.ni(11)
            self.under("n", (self.member(n, omega),), lambda _: self.pair(self.bm(9, x=l), self.ni(14)))

        with self.statement("NI16"):
            self.grid_field(Q)
            self.unpack(self.ni(6), 2)
            self.q_claim("SR9", x=l)
            self.q_claim("SR9", x=u)
            self.q_claim("SR37", x=l)
            negative = self.opp(l, self.parse("SeqRing(ℚ)"))
            self.rw(self.q_claim("SR12", x=u, y=negative), self.q_claim("SR38", x=l))

        with self.statement("NI17") as (h,):
            self.unpack(self.iff_out(self.ni(4), h), 5)

        with self.statement("NI18") as (*_, near):
            self.grid_field(Q)
            self.unpack(self.ni(8), 2)
            self.rw(near, self.ni(16))
            self.q_claim("OA24", a=un, b=ln, e=q)

        with self.statement("NI19") as (_, mn, *_):
            self.grid_field(R)
            self.grid_field(Q)
            self.claim("EM3")
            self.unpack(self.ni(6), 2)
            self.unpack(self.ni(8), 2)
            self.ni(12)
            a, b, delta = (self.image(j, R, t) for t in (ln, un, q))
            total = self.plus(ln, q, Q)
            self.use("R6", ln, q, base=Q)
            bound = self.iff_out(self.claim("EM5", x=un, y=total), self.ni(18))
            self.rw(bound, self.use("RH3", ln, q, base=Q, f=j, S=R))
            self.use("ORG7", delta, e, a, base=R)
            self.use("PS2", b, self.plus(a, delta, R), self.plus(a, e, R), base=R)
            self.unpack(self.mp(self.ui(self.ni(15), n), mn), 2)
            near = self.right(self.ga(24, r=value, u=a, v=b))
            self.rw(near, self.sym(composed(u, n)))

        with self.statement("NI20"):
            self.base = R
            self.claim("RO2")
            self.claim("AF1")
            self.claim("EM3")
            self.unpack(self.ni(6), 2)
            self.claim("GC1", F=R, j=j, f=u)
            self.ni(12)
            self.ni(17)

            def close(epsilon):
                def smaller(t, facts):
                    self.unpack(facts, 3)

                    def tail(index, natural, law):
                        def near(i, mi, after):
                            self.beyond(law, mi, after)
                            return self.ni(19, q=t, e=epsilon, n=i)

                        return self.eventually(ju, value, epsilon, index, natural, near)

                    return self.threshold(self.q_claim("LM2", x=width, a=self.nil(Q), e=t), "N", tail)

                return self.choose(self.claim("AF4", F=R, j=j, x=epsilon), "q", smaller)

            self.every_positive(close)
            self.claim("LM3", R=R, x=ju, a=value)

        with self.statement("NI21") as (_, _, law):
            self.grid_field(R)
            self.claim("EM3")
            self.unpack(self.ni(6), 2)
            self.ni(12)
            self.ni(13)
            self.ni(20)
            self.claim("LM5", R=R, c=r)
            for seq, side in ((l, self.left), (u, self.right)):
                def at(mn):
                    bound = side(self.mp(self.ui(law, n), mn))
                    return self.rw(bound, self.sym(composed(seq, n)), self.sym(self.claim("SE5", R=R, c=r)))

                self.under("n", (self.member(n, omega),), at)
            self.claim("LM9", R=R, x=jl, y=self.constant(r), a=value, b=r)
            self.claim("LM9", R=R, x=self.constant(r), y=ju, a=r, b=value)
            self.use("PS3", r, value, base=R)

        with self.statement("NI22"):
            predicate = self.conj(self.member(y, self.car(R)), self.parse(covers("y")))
            given = self.assume(predicate)
            self.unpack(given, 2)
            unique = self.gen(self.close(given, self.ni(21, r=y)), "y")
            self.cite("一意存在:導入", {"φ¹": (predicate, ("y",))}, {"t": value},
                      args=(self.pair(self.ni(12), self.ni(15)), unique))

        domain, target = self.atom("IntSeqs"), self.car(R)
        condition = self.parse(covers("y"))
        for key in ("NI23", "NI24"):
            with self.statement(key):
                sets = self.ni(3), self.carrier_is_set(R)
                total = self.under("x", (self.member(x, domain),), lambda _: self.ni(22))
                if key == "NI23":
                    fact = self.map_from_total(condition, domain, target, sets, total)
                else:
                    self.ni(12)
                    fact = self.map_value(condition, domain, target, sets, total, x, value, self.ni(15))
                self.rw(fact, self.sym(self.definition("IntEval")))

        with self.statement("NI25"):
            self.rw(self.pair(self.ni(12), self.ni(15)), self.sym(self.ni(24)))

    def interval_comparison(self):
        Q, R, j, omega = map(self.atom, ("ℚ", "ℝ", "ιℝ", "ω"))
        x, y, n, q = map(self.atom, "xynq")
        domain = self.atom("IntSeqs")
        l, u, s, t = map(self.parse, (IL, IR, IV, JV))
        v, w = self.tmpl(IL, x=y), self.tmpl(IR, x=y)
        a, b, c, d = (self.ev(seq, n) for seq in (l, u, v, w))
        for name, condition, start in (("IntEq", IN_EQ, 26), ("IntLe", IN_LE, 28)):
            props = {"φ²": (self.parse(condition), ("x", "y"))}
            for offset, key in enumerate(("MPa", "MPb")):
                with self.statement(f"NI{start + offset}"):
                    self.ni(3)
                    fact = self.lift(QUOTIENT_STATEMENTS, key, props=props, X=domain, Y=domain)
                    self.rw(fact, self.sym(self.definition(name)))

        with self.statement("NI30"):
            self.grid_field(R)
            self.claim("EM3")
            for seq in (x, y):
                self.unpack(self.ni(6, x=seq), 2)

            def rational_terms():
                self.unpack(self.ni(8), 2)
                self.unpack(self.ni(8, x=y), 2)

            def forward(law):
                self.rw(self.ni(13), self.sym(self.ni(24)))
                self.rw(self.ni(20, x=y), self.sym(self.ni(24, x=y)))

                def at(mn):
                    rational_terms()
                    bound = self.iff_out(self.claim("EM5", x=a, y=d), self.mp(self.ui(law, n), mn))
                    return self.rw(bound, *(self.sym(self.claim("GC2", F=R, j=j, f=f, n=n)) for f in (l, w)))

                self.under("n", (self.member(n, omega),), at)
                return self.claim("LM9", R=R, x=self.op("∘", j, l), y=self.op("∘", j, w), a=s, b=t)

            def reverse(_):
                _, first = self.unpack(self.ni(25), 2)
                _, second = self.unpack(self.ni(25, x=y), 2)

                def at(mn):
                    rational_terms()
                    ja, jd = self.image(j, R, a), self.image(j, R, d)
                    self.left(self.mp(self.ui(first, n), mn))
                    self.right(self.mp(self.ui(second, n), mn))
                    self.use("PS2", ja, s, t, base=R)
                    bound = self.use("PS2", ja, t, jd, base=R)
                    return self.iff_out(self.claim("EM5", x=a, y=d), bound, True)

                return self.under("n", (self.member(n, omega),), at)

            self.both(forward, reverse)

        with self.statement("NI31"):
            self.compose_iff(self.ni(29), self.ni(30), self.goal)

        with self.statement("NI32"):
            self.grid_field(Q)
            for seq in (x, y):
                self.unpack(self.ni(8, x=seq), 2)
                self.ni(9, x=seq)
            exists = self.parts(self.goal)[0]

            def forward(hit):
                def compare(found):
                    _, first, second = self.unpack(found, 3)
                    self.unpack(first, 2)
                    self.unpack(second, 2)
                    return self.pair(self.use("PS2", a, q, d, base=Q), self.use("PS2", c, q, b, base=Q))

                return self.using_witness(hit, "q", compare)

            def reverse(bounds):
                self.unpack(bounds, 2)

                # The larger left endpoint belongs to both rational intervals.
                def meet(z):
                    self.use("PS1", z, base=Q)

                    def inside(left, right):
                        return self.pair(self.need(self.leq(left, z, Q)), self.need(self.leq(z, right, Q)))

                    facts = self.join(self.need(self.member(z, self.car(Q))), inside(a, b), inside(c, d))
                    return self.witness(exists, z, facts)

                return self.split(self.use("LO2", a, c, base=Q), lambda _: meet(c), lambda _: meet(a))

            self.both(forward, reverse)

        with self.statement("NI33"):
            def forward(law):
                def direction(side):
                    def at(mn):
                        return side(self.iff_out(self.ni(32), self.mp(self.ui(law, n), mn)))

                    return self.under("n", (self.member(n, omega),), at)

                return self.pair(direction(self.left), direction(self.right))

            def reverse(bounds):
                left, right = self.unpack(bounds, 2)

                def at(mn):
                    both = self.pair(self.mp(self.ui(left, n), mn), self.mp(self.ui(right, n), mn))
                    return self.iff_out(self.ni(32), both, True)

                return self.under("n", (self.member(n, omega),), at)

            self.both(forward, reverse)

        with self.statement("NI34"):
            self.grid_field(R)
            self.left(self.ni(25))
            self.left(self.ni(25, x=y))
            eq, meet = self.ni(27), self.ni(33)
            first, second = self.ni(30), self.ni(30, x=y, y=x)

            def forward(hit):
                both = self.iff_out(meet, self.iff_out(eq, hit))
                self.iff_out(first, self.left(both))
                self.iff_out(second, self.right(both))
                return self.use("PS3", s, t, base=R)

            def reverse(same):
                refl = self.use("PS1", s, base=R)
                normal = self.rewrite(same, refl, lambda z: self.leq(s, z, R))
                opposite = self.rewrite(same, refl, lambda z: self.leq(z, s, R))
                both = self.pair(self.iff_out(first, normal, True), self.iff_out(second, opposite, True))
                return self.iff_out(eq, self.iff_out(meet, both, True), True)

            self.both(forward, reverse)

        terms = dict(R=self.atom("IntEq"), f=self.atom("IntEval"), X=domain)
        with self.statement("NI35"):
            self.ni(3)
            self.ni(26)
            self.law(self.tmpl(STATEMENTS["RC1"][1][2], **terms), "xy", lambda *_: self.ni(34))
            self.lift(STATEMENTS, "RC1", **terms)

        with self.statement("NI36"):
            self.ni(3)
            self.ni(35)
            self.lift(STATEMENTS, "RC2", **terms)

    def interval_representatives(self):
        Q, x, n, m = map(self.atom, "ℚxnm")
        l, u, grid = map(self.parse, (GRID_A, GRID_B, IN_GRID))
        with self.statement("NI37"):
            self.unpack(self.ga(29), 5)
            self.ni(5, a=l, b=u)

        with self.statement("NI38"):
            self.ga(8)
            self.ga(9)
            self.ni(37)
            self.rw(self.ni(24, x=grid), self.ni(1, a=l, b=u), self.ga(28))

        seq = self.constant(x)
        with self.statement("NI39"):
            self.grid_field(Q)
            self.q_claim("SE4", c=x)
            self.bm(27)
            value = self.ev(self.atom("MonoEval"), seq)
            self.iff_out(self.bm(17, x=seq, y=seq), self.refl(value), True)
            refl = self.use("PS1", x, base=Q)

            def nested(_, *guards):
                def compare(i, k):
                    left = self.sym(self.q_claim("SE5", c=x, n=i))
                    right = self.sym(self.q_claim("SE5", c=x, n=k))
                    first = self.rewrite(left, refl, lambda z: self.leq(z, x, Q))
                    return self.rewrite(right, first, lambda z: self.leq(self.ev(seq, i), z, Q))

                return self.join(compare(n, m), compare(m, m), compare(m, n))

            self.law(self.tmpl(STATEMENTS["NI5"][1][2], a=seq, b=seq), "nm", nested)
            self.ni(5, a=seq, b=seq)

        with self.statement("NI40"):
            self.q_claim("SE4", c=x)
            self.ni(39)
            self.rw(self.ni(24, x=self.ordered(seq, seq)), self.ni(1, a=seq, b=seq), self.bm(28))

    def qd(self, number, **terms):
        return self.lift(STATEMENTS, f"QD{number}", **terms)

    def quotient_order(self):
        X, R, S, f, g, x, y, a, b, u, v = map(self.atom, "XRSfgxyabuv")
        quotient = self.op("Quot", X, R)
        order = self.op("QuotLe", X, R, S)
        real = self.atom("ℝ")
        induced = self.parse(LIFT)
        cx, cy = (self.op("EqClass", R, t) for t in (x, y))
        condition = self.parse(class_comparison("x", "y"))
        for key, rule in (("QD1", "MPa"), ("QD2", "MPb")):
            with self.statement(key):
                self.lift(QUOTIENT_STATEMENTS, "QT1")
                terms = dict(X=quotient, Y=quotient)
                if key == "QD2":
                    terms.update(x=a, y=b)
                graph = self.lift(QUOTIENT_STATEMENTS, rule, props={"φ²": (condition, ("x", "y"))}, **terms)
                self.rw(graph, self.sym(self.definition("QuotLe", X, R, S)))

        with self.statement("QD3") as (_, kernel, _, _, same):
            self.lift(QUOTIENT_STATEMENTS, "ER1")
            hit = self.iff_out(self.lift(QUOTIENT_STATEMENTS, "EC5"), same)
            self.iff_out(self.lift(MAPS, "KR2"), self.rw(hit, kernel))

        with self.statement("QD4") as (_, _, law, mx, my):
            self.lift(QUOTIENT_STATEMENTS, "QT3")
            self.lift(QUOTIENT_STATEMENTS, "QT3", x=y)
            criterion = self.qd(2, a=cx, b=cy)
            exists = self.parts(self.tokens(criterion))[1]

            def forward(h):
                def compare(found):
                    mu, mv, _, _, related = self.unpack(found, 5)
                    bound = self.iff_out(self.apply(self.uis(law, u, v), mu, mv), related)
                    bound = self.rw(bound, self.sym(self.qd(3, y=u)), self.sym(self.qd(3, x=y, y=v)))
                    return self.iff_out(self.apply(self.uis(law, x, y), mx, my), bound, True)

                some = self.iff_out(criterion, h)
                return self.using_witness(some, "u", lambda first: self.using_witness(first, "v", compare))

            def reverse(h):
                facts = self.join(mx, my, self.refl(cx), self.refl(cy), h)
                second = self.witness(self.opened(exists, "x"), y, facts)
                return self.iff_out(criterion, self.witness(exists, x, second), True)

            self.both(forward, reverse)

        # The unique graph supplied by RC3 is itself a set. Extract its members
        # by comprehension so the induced map has a term without any choice.
        props = {"φ¹": (self.parse(LIFT_BODY), ("g",))}
        with self.statement("QD5") as (only, chosen):
            self.left(chosen)
            terms = dict(f=g, X=quotient, Y=self.car(real))
            self.lift(MAPS, "BJ2", **terms)
            sg = self.set_of_map(self.lift(MAPS, "SJ1", **terms))
            definition = self.definition("RealLift", X, R, f)
            exists = self.opened(self.parts(self.tokens(definition))[1], "z")

            def identify(found):
                _, other, hit = self.unpack(found, 3)
                same = self.cite("一意存在:一意性", props, {"y": u, "t": g}, args=(only, other, chosen))
                return self.rw(hit, same)

            self.comprehension_value(definition, sg, lambda h: self.using_witness(h, "u", identify),
                                     lambda h: self.witness(exists, g, self.join(sg, chosen, h)))

        with self.statement("QD6") as (only,):
            some = self.cite("一意存在:存在", props, args=(only,))
            self.using_witness(some, "g", lambda chosen: self.rw(chosen, self.sym(self.qd(5))))

        with self.statement("QD7") as (_, _, law, _):
            self.unpack(self.qd(6), 2)
            terms = dict(S=order, T=self.op("OrdRel", real), g=induced, Y=self.car(real))

            def compare(goal, mx, my):
                raw = self.compose_iff(self.qd(4), self.apply(self.uis(law, x, y), mx, my), goal=self.tmpl(
                    "(⟨,⟩(a, b) ∈ S ↔ le(ℝ, ev(f, x), ev(f, y)))", a=cx, b=cy, S=order))
                return self.compose_iff(raw, self.definition("le", real, self.ev(f, x), self.ev(f, y)), goal)

            self.law(self.tmpl(STATEMENTS["RC4"][1][3], **terms), "xy", compare)
            self.lift(STATEMENTS, "RC4", **terms)

    def order_transport(self):
        X, S, g, h, x, y, z, j = map(self.atom, ("X", "S", "g", "h", "x", "y", "z", "ιℝ"))
        R, Q = self.atom("ℝ"), self.atom("ℚ")
        target, source = self.car(R), self.car(Q)
        gx, gy, gz = (self.ev(g, t) for t in (x, y, z))
        hx, hy = self.ev(h, x), self.ev(h, y)
        bij = dict(f=g, X=X, Y=target)

        with self.statement("QD8") as (iso, mx, my):
            law = self.apply(self.uis(self.right(iso), x, y), mx, my)
            self.both(lambda hit: self.fold("le", R, gx, gy, fact=self.iff_out(law, hit)),
                      lambda le: self.iff_out(law, self.unfold(le), True))

        with self.statement("QD9") as (_, _, iso):
            self.grid_field(R)
            self.carrier_is_set(R)
            self.left(iso)
            self.lift(MAPS, "BJ1", **bij)
            mapping = self.lift(MAPS, "IJ1", **bij)

            def values(*points):
                for p in points:
                    self.map_value_member(mapping, p, X, target, g)

            def reflexive(_, mx):
                values(x)
                return self.iff_out(self.qd(8, y=x), self.use("PS1", gx, base=R), True)

            def transitive(_, mx, my, mz, xy, yz):
                values(x, y, z)
                self.iff_out(self.qd(8), xy)
                self.iff_out(self.qd(8, x=y, y=z), yz)
                return self.iff_out(self.qd(8, y=z), self.use("PS2", gx, gy, gz, base=R), True)

            def antisymmetric(_, mx, my, xy, yx):
                values(x, y)
                self.iff_out(self.qd(8), xy)
                self.iff_out(self.qd(8, x=y, y=x), yx)
                self.use("PS3", gx, gy, base=R)
                return self.lift(MAPS, "IJ2", **bij)

            def comparable(goal, mx, my):
                values(x, y)
                first, second = self.parts(goal)
                return self.split(self.use("LO2", gx, gy, base=R),
                                  lambda le: self.or_in(self.iff_out(self.qd(8), le, True), second),
                                  lambda le: self.or_in(self.iff_out(self.qd(8, x=y, y=x), le, True), first, True))

            self.law(self.tmpl(ORDERS["OR5"][1][2], R=S), "x", reflexive)
            for key, variables, derive in (("OR5", "xyz", transitive), ("OR8", "xy", antisymmetric),
                                           ("OR11", "xy", comparable)):
                self.law(self.tmpl(ORDERS[key][1][-1], R=S), variables, derive)
                self.lift(ORDERS, key, R=S)

        with self.statement("QD10") as (sx, _, mapped, law):
            sets = self.carrier_is_set(Q), sx, self.carrier_is_set(R)
            self.lift(MAPS, "BJ2", **bij)
            maps = mapped, self.lift(MAPS, "SJ1", **bij)
            self.cite("写像:合成は写像", terms=dict(X=source, Y=X, Z=target, f=h, g=g), args=(*sets, *maps))
            self.claim("EM1")

            def at(mx):
                value = self.composed_value(sets, maps, mx, source, X, target, h, g, x)
                return self.trans(value, self.mp(self.ui(law, x), mx))

            self.under("x", (self.member(x, source),), at)
            self.lift(QUOTIENT_STATEMENTS, "MP3", X=source, Y=target, f=self.op("∘", g, h), g=j)

        with self.statement("QD11") as (_, law):
            self.claim("EM4")

            def injective(_, mx, my, same):
                left, right = (self.mp(self.ui(law, t), mt) for t, mt in ((x, mx), (y, my)))
                self.chain(self.sym(left), self.cong(same, lambda p: self.ev(g, p)), right)
                return self.lift(MAPS, "IJ2", X=source, Y=target, f=j)

            terms = dict(f=h, X=source, Y=X)
            self.law(self.tmpl(MAPS["IJ3"][1][1], **terms), "xy", injective)
            self.lift(MAPS, "IJ3", **terms)

        with self.statement("QD12") as (_, _, mapped, law, mx, my):
            self.carrier_is_set(Q)
            for p in (x, y):
                self.map_value_member(mapped, p, source, X, h)
            compare = self.rw(self.qd(8, x=hx, y=hy), self.mp(self.ui(law, x), mx), self.mp(self.ui(law, y), my))
            rational = self.claim("EM5")
            self.both(lambda h: self.iff_out(compare, self.iff_out(rational, h), True),
                      lambda h: self.iff_out(rational, self.iff_out(compare, h), True))

    def construction_isomorphisms(self):
        real, x, y, a, b = map(self.atom, "ℝxyab")
        target = self.car(real)
        cuts, ded = self.atom("DedCuts"), self.atom("DedEval")
        for key, rule in (("DQ1", "MPa"), ("DQ2", "MPb")):
            with self.statement(key):
                self.dc(1)
                graph = self.lift(QUOTIENT_STATEMENTS, rule, props={"φ²": (self.parse("x ⊂ y"), ("x", "y"))},
                                  X=cuts, Y=cuts)
                self.rw(graph, self.sym(self.definition("DedLe")))

        with self.statement("DQ3"):
            def compare(goal, *_):
                inclusion = self.lift(STATEMENTS, "DQ2", x=a, y=b)
                order = self.iff_trans(inclusion, self.dc(24, A=a, X=b))
                return self.compose_iff(order, self.definition("le", real, self.ev(ded, a), self.ev(ded, b)), goal)

            self.pair(self.dc(26), self.law(self.parts(self.goal)[1], "ab", compare))

        for code, (_, domain, equality, comparison, evaluation, _) in QUOTIENT_MODELS.items():
            X, R, S, f = map(self.atom, (domain, equality, comparison, evaluation))
            terms = dict(X=X, R=R, f=f)
            data = dict(**terms, S=S)
            if code != "WQ":
                mono = code == "MQ"
                with self.statement(code + "1"):
                    self.lift(STATEMENTS, "BM4" if mono else "NI23")
                    onto = dict(f=f, X=X, Y=target)
                    grid = self.tmpl(GRID_A if mono else IN_GRID, r=y)

                    def hit(goal, _):
                        member = self.ga(23, r=y) if mono else self.ni(37, r=y)
                        same = self.ga(28, r=y) if mono else self.ni(38, r=y)
                        return self.witness(goal, grid, self.pair(member, same))

                    self.law(self.tmpl(MAPS["SJ3"][1][1], **onto), "y", hit)
                    self.lift(MAPS, "SJ3", **onto)

                with self.statement(code + "2"):
                    self.carrier_is_set(real)
                    self.lift(STATEMENTS, "BM1" if mono else "NI3")
                    self.lift(STATEMENTS, code + "1")
                    self.lift(STATEMENTS, "BM25" if mono else "NI35")
                    self.lift(STATEMENTS, "RC3", Y=target, **terms)

            kernel, equiv, only = {
                "WQ": ("WE29", "WE30", "WE31"),
                "MQ": ("BM25", "BM26", "MQ2"),
                "IQ": ("NI35", "NI36", "IQ2"),
            }[code]

            def representative_order(*_):
                if code == "WQ":
                    return self.we(28, A=x, X=y)
                return self.bm(24) if code == "MQ" else self.ni(31)

            for suffix in ("3", "4", "5"):
                with self.statement(code + suffix) as guards:
                    if suffix != "4":
                        self.lift(STATEMENTS, equiv)
                        self.lift(STATEMENTS, kernel)
                        self.law(self.tmpl(ON_REPS, **data), "xy", representative_order)
                    if suffix != "3":
                        self.lift(STATEMENTS, only)
                    if suffix == "3":
                        self.qd(4, **data)
                    elif suffix == "4":
                        self.mp(self.ui(self.right(self.qd(6, **terms)), x), guards[0])
                    else:
                        self.qd(7, **data)

        # The Cauchy quotient is already the real carrier (CB3).
        identity = self.op("id", target)
        C, E, projection = map(self.parse, (CB_DOMAIN, QCOS, CB_PROJECTION))

        def identity_at(t, member):
            return self.cite("写像:恒等写像の値", terms=dict(X=target, x=t), args=(self.need(self.isset(target)), member))

        with self.statement("CQ1"):
            self.carrier_is_set(real)
            self.cb(15)
            self.cb(2)
            same = self.cb(3)
            bij = self.lift(MAPS, "BJ4", X=target)
            bij = self.rewrite(same, bij, lambda t: self.op("IsBijection", identity, t, target))

            def at(_):
                member = self.lift(QUOTIENT_STATEMENTS, "QT3", X=C, R=E)
                real_class = self.rw(member, self.sym(same))
                return self.trans(identity_at(self.rclass(x), real_class), self.sym(self.cb(5)))

            self.pair(bij, self.under("x", (self.member(x, C),), at))
            self.qd(5, X=C, R=E, f=projection, g=identity)

        with self.statement("CQ2"):
            self.carrier_is_set(real)
            self.claim("EM3")
            jx = self.image(self.atom("ιℝ"), real, x)
            embedded = self.claim("EM2")
            self.trans(self.cong(self.sym(embedded), lambda t: self.ev(identity, t)),
                       identity_at(jx, self.need(self.member(jx, target))))

        with self.statement("CQ3"):
            self.carrier_is_set(real)

            def compare(goal, ma, mb):
                first, second = identity_at(a, ma), identity_at(b, mb)
                return self.both(lambda h: self.rw(h, self.sym(first), self.sym(second)),
                                 lambda h: self.rw(h, first, second), goal)

            self.pair(self.lift(MAPS, "BJ4", X=target), self.law(self.parts(self.goal)[1], "ab", compare))

    def rational_embeddings(self):
        x, real, rational = self.atom("x"), self.atom("ℝ"), self.atom("ℚ")
        source, target = self.car(rational), self.car(real)
        for code, (_, domain, order, iso, embedding, value) in REAL_MODELS.items():
            X, S, g, h, t = map(self.parse, (domain, order, iso, embedding, value))
            iso_key = code + ("5" if code in QUOTIENT_MODELS else "3")
            if code in QUOTIENT_MODELS:
                _, carrier, equality, comparison, _, representative = QUOTIENT_MODELS[code]
                base = dict(X=self.atom(carrier), R=self.atom(equality))
                rep = self.parse(representative)
                equiv = {"WQ": "WE30", "MQ": "BM26", "IQ": "NI36"}[code]

            # Keep the carrier, its order and the isomorphism together. The
            # embedding proofs can then reuse the same ordered set.
            with self.statement(code + "9"):
                iso_fact = self.lift(STATEMENTS, iso_key)
                if code == "CQ":
                    self.real_field_facts()
                    carrier_set = self.carrier_is_set(real)
                    total_order = self.unfold(self.use("ORG3", base=real))
                else:
                    if code == "DQ":
                        carrier_set = self.dc(1)
                        self.lift(STATEMENTS, "DQ1")
                    else:
                        self.lift(STATEMENTS, equiv)
                        carrier_set = self.lift(QUOTIENT_STATEMENTS, "QT1", **base)
                        self.qd(1, S=self.atom(comparison), **base)
                    total_order = self.qd(9, X=X, S=S, g=g)
                self.join(carrier_set, total_order, iso_fact)

            if code != "CQ":
                with self.statement(code + "6"):
                    if code == "DQ":
                        self.left(self.dc(28))
                    else:
                        self.lift(STATEMENTS, equiv)
                        self.lift(STATEMENTS, {"WQ": "WE22", "MQ": "BM27", "IQ": "NI39"}[code])
                        self.lift(QUOTIENT_STATEMENTS, "QT3", x=rep, **base)

                for suffix in ("7", "8"):
                    with self.statement(code + suffix):
                        sets = self.carrier_is_set(rational), self.left(self.lift(STATEMENTS, code + "9"))
                        total = self.function_total(source, X, lambda p: self.tmpl(value, x=p),
                                                    lambda p, _: self.lift(STATEMENTS, code + "6", x=p))
                        condition = self.eq(self.atom("y"), t)
                        if suffix == "7":
                            fact = self.map_from_total(condition, source, X, sets, total)
                        else:
                            self.lift(STATEMENTS, code + "6")
                            fact = self.map_value(condition, source, X, sets, total, x, t, self.refl(t))
                        self.rw(fact, self.sym(self.definition(embedding)))

            with self.statement(code + "10"):
                if code == "CQ":
                    self.rewrite(self.sym(self.claim("EM2")), self.lift(STATEMENTS, "CQ2"),
                                 lambda z: self.eq(self.ev(g, z), t))
                else:
                    image = self.lift(STATEMENTS, code + "8")
                    if code == "DQ":
                        evaluated = self.right(self.dc(28))
                    else:
                        self.lift(STATEMENTS, {"WQ": "WE22", "MQ": "BM27", "IQ": "NI39"}[code])
                        evaluated = self.trans(self.lift(STATEMENTS, code + "4", x=rep),
                                               self.lift(STATEMENTS, {"WQ": "WE23", "MQ": "BM28", "IQ": "NI40"}[code]))
                    self.trans(self.cong(image, lambda z: self.ev(g, z)), evaluated)

            for suffix, lemma in (("11", 10), ("12", 11), ("13", 12)):
                if code == "CQ" and suffix == "12":  # EM4 already states injectivity.
                    continue
                with self.statement(code + suffix):
                    if lemma != 11:
                        _, _, iso_fact = self.unpack(self.lift(STATEMENTS, code + "9"), 3)
                    if code == "CQ":
                        self.claim("EM1")
                    else:
                        self.lift(STATEMENTS, code + "7")
                    self.under("x", (self.member(x, source),), lambda _: self.lift(STATEMENTS, code + "10"))
                    if lemma == 12:
                        self.qd(lemma, X=X, S=S, g=g, h=h)
                    else:
                        if lemma == 10:
                            self.left(iso_fact)
                        self.qd(lemma, X=X, g=g, h=h)

    def unique_isomorphisms(self):
        X, Y, S, T, g, u, h, k, f, x, y, z, q, a, b, r, s = map(self.atom, "XYSTguhkfxyzqabrs")
        R, Q, j = map(self.atom, ("ℝ", "ℚ", "ιℝ"))
        target, source = self.car(R), self.car(Q)
        G, U, F = dict(f=g, X=X, Y=target), dict(f=u, X=Y, Y=target), dict(f=f, X=X, Y=Y)
        gx, fx, uy = self.ev(g, x), self.ev(f, x), self.ev(u, y)
        graph = self.parse(ISO_GRAPH)

        def maps(key, data, **terms):
            return self.lift(MAPS, key, **data, **terms)

        def mapping(data):
            maps("BJ1", data)
            return maps("IJ1", data)

        def value(data, t):
            return self.map_value_member(mapping(data), t, data["X"], data["Y"], data["f"])

        def at(rule, t, mt):
            return self.mp(self.ui(rule, t), mt)

        # A rational strictly between the two values would bound just one.
        with self.statement("UI1") as (_, _):
            self.real_field_facts()
            self.claim("EM3")

            def forward(same):
                def at_q(goal, _):
                    return self.both(lambda d: self.rw(d, same), lambda d: self.rw(d, self.sym(same)), goal)

                return self.law(self.parts(self.goal)[1], "q", at_q)

            def reverse(bounds):
                def compare(v, w, reverse):
                    def impossible(no):
                        self.iff_out(self.use("LO4", v, w, base=R), no)

                        def separate(found):
                            mq, below, _ = self.unpack(found, 3)
                            jq = self.image(j, R, q)
                            hit = self.iff_out(at(bounds, q, mq), self.weaken(below), reverse)
                            return self.not_out(self.use("LT3", jq, v, base=R), hit)

                        return self.using_witness(self.claim("EM9", u=w, v=v), "q", separate)

                    return self.by_contradiction(self.leq(v, w, R), impossible)

                compare(r, s, True)
                compare(s, r, False)
                return self.use("PS3", r, s, base=R)

            self.both(forward, reverse)

        with self.statement("UI2") as (_, _, first, second, mh, mk, left, right, iso, mx):
            self.carrier_is_set(R)
            self.carrier_is_set(Q)
            self.left(first)
            self.left(second)
            _, compare, fixes = self.unpack(iso, 3)
            value(F, x)
            value(G, x)
            value(U, fx)
            hq, kq = self.ev(h, q), self.ev(k, q)

            def bounds(mq):
                member = self.map_value_member(mh, q, source, X, h)
                self.map_value_member(mk, q, source, Y, k)
                lhs = self.rw(self.qd(8, y=hq), at(left, q, mq))
                rhs = self.rw(self.qd(8, X=Y, S=T, g=u, x=fx, y=kq), at(right, q, mq))
                mid = self.rw(self.apply(self.uis(compare, x, hq), mx, member), at(fixes, q, mq))
                goal = self.tmpl("(le(ℝ, ev(u, ev(f, x)), ev(ιℝ, q)) ↔ le(ℝ, ev(g, x), ev(ιℝ, q)))")
                return self.both(
                    lambda d: self.iff_out(lhs, self.iff_out(mid, self.iff_out(rhs, d, True), True)),
                    lambda d: self.iff_out(rhs, self.iff_out(mid, self.iff_out(lhs, d, True))), goal)

            all_bounds = self.under("q", (self.member(q, source),), bounds)
            self.iff_out(self.lift(STATEMENTS, "UI1", r=self.ev(u, fx), s=gx), all_bounds, True)

        with self.statement("UI3") as (first_model, second_model, iso, _, _, same):
            self.unpack(first_model, 4)
            _, second, _, _ = self.unpack(second_model, 4)
            self.left(iso)
            value(F, x)
            self.left(second)
            maps("BJ1", U)
            self.trans(self.lift(STATEMENTS, "UI2"), self.sym(same))
            maps("IJ2", U, x=fx, y=y)

        with self.statement("UI4"):
            self.carrier_is_set(R)
            maps("BJ1", U)
            maps("BJ2", U)

            def unique(mx):
                value(G, x)
                exists = maps("SJ2", U, y=gx)

                def predicate(t):
                    return self.conj(self.member(t, Y), self.eq(self.ev(u, t), gx))

                def identify(one, two):
                    self.left(one)
                    self.left(two)
                    self.trans(self.right(one), self.sym(self.right(two)))
                    return maps("IJ2", U, x=y, y=z)

                only = self.under("yz", (predicate(y), predicate(z)), identify)
                return self.cite("一意存在:存在と一意性から", {"φ¹": (predicate(a), ("a",))},
                                 args=(exists, only))

            self.under("x", (self.member(x, X),), unique)

        with self.statement("UI5") as (sx, sy, *_):
            self.carrier_is_set(R)
            total = self.lift(STATEMENTS, "UI4")
            condition = self.eq(uy, gx)
            args = condition, X, Y, (sx, sy), total
            mapped = self.map_from_total(*args)
            maps("BJ2", U)

            def evaluate(mx):
                value(G, x)

                def identify(found):
                    self.left(found)
                    same = self.right(found)
                    result = self.map_value(*args, x, y, same)
                    return self.trans(self.cong(result, lambda t: self.ev(u, t)), same)

                return self.using_witness(maps("SJ2", U, y=gx), "y", identify)

            self.pair(mapped, self.under("x", (self.member(x, X),), evaluate))

        with self.statement("UI6") as (_, _, _, _, mapped, law):
            self.carrier_is_set(R)
            maps("BJ1", G)
            maps("BJ2", G)
            maps("BJ1", U)

            def injective(_, mx, my, same):
                self.chain(self.sym(at(law, x, mx)), self.cong(same, lambda t: self.ev(u, t)), at(law, y, my))
                return maps("IJ2", G, x=x, y=y)

            self.law(self.parse(MAPS["IJ3"][1][1]), "xy", injective)
            maps("IJ3", F)

            def surjective(goal, my):
                value(U, y)

                def hit(found):
                    mx = self.left(found)
                    member = self.map_value_member(mapped, x, X, Y, f)
                    self.trans(at(law, x, mx), self.right(found))
                    same = maps("IJ2", U, x=fx, y=y)
                    return self.witness(goal, x, self.pair(mx, same))

                return self.using_witness(maps("SJ2", G, y=uy), "x", hit)

            self.law(self.parse(MAPS["SJ3"][1][1]), "y", surjective)
            maps("SJ3", F)
            maps("BJ3", F)

        with self.statement("UI7") as (_, _, first, second, mh, mk, left, right, mapped, law):
            self.left(first)
            self.left(second)
            bij = self.lift(STATEMENTS, "UI6")
            self.carrier_is_set(Q)
            maps("BJ1", U)

            def image(t):
                return self.map_value_member(mapped, t, X, Y, f)

            def compare(goal, ma, mb):
                image(a)
                image(b)
                lhs = self.qd(8, x=a, y=b)
                other = self.qd(8, X=Y, S=T, g=u, x=self.ev(f, a), y=self.ev(f, b))
                rhs = self.rw(other, at(law, a, ma), at(law, b, mb))
                return self.both(lambda d: self.iff_out(rhs, self.iff_out(lhs, d), True),
                                 lambda d: self.iff_out(lhs, self.iff_out(rhs, d), True), goal)

            def rational(mx):
                hx = self.ev(h, x)
                member = self.map_value_member(mh, x, source, X, h)
                self.map_value_member(mk, x, source, Y, k)
                image(hx)
                self.chain(at(law, hx, member), at(left, x, mx), self.sym(at(right, x, mx)))
                return maps("IJ2", U, x=self.ev(f, hx), y=self.ev(k, x))

            order, _ = self.parts(self.parts(self.goal)[1])
            self.join(bij, self.law(order, "ab", compare), self.under("x", (self.member(x, source),), rational))

        with self.statement("UI8") as (first_model, second_model):
            _, first, _, _ = self.unpack(first_model, 4)
            _, second, _, _ = self.unpack(second_model, 4)
            self.left(first)
            self.left(second)
            mapped, law = self.unpack(self.lift(STATEMENTS, "UI5"), 2)
            witness = self.lift(STATEMENTS, "UI7", f=graph)
            predicate = self.parse(ISO_PROPERTY)
            candidate = self.assume(predicate)
            self.left(candidate)
            mapping(F)

            def identify(mx):
                self.map_value_member(mapped, x, X, Y, graph)
                at(law, x, mx)
                return self.lift(STATEMENTS, "UI3", y=self.ev(graph, x))

            self.under("x", (self.member(x, X),), identify)
            equal = self.lift(QUOTIENT_STATEMENTS, "MP3", g=graph)
            only = self.gen(self.close(candidate, equal), "f")
            self.cite("一意存在:導入", {"φ¹": (predicate, ("f",))}, {"t": graph}, args=(witness, only))

    def model_correspondences(self):
        x, y, A, X, R, j = map(self.atom, ("x", "y", "A", "X", "ℝ", "ιℝ"))
        source = self.car(self.atom("ℚ"))

        # Package the hypotheses once per model, then use the same interface
        # in every ordered pair and representative computation.
        for code in REAL_MODELS:
            with self.statement(code + "14"):
                carrier, _, iso = self.unpack(self.lift(STATEMENTS, code + "9"), 3)
                mapped = self.claim("EM1") if code == "CQ" else self.lift(STATEMENTS, code + "7")
                law = self.under("x", (self.member(x, source),), lambda _: self.lift(STATEMENTS, code + "10"))
                self.join(carrier, iso, mapped, law)

        def model(code):
            self.lift(STATEMENTS, code + "14")
            return tuple(map(self.parse, REAL_MODELS[code][1:5]))

        def terms(left, right):
            first = model(left)
            second = first if left == right else model(right)
            return dict(zip("XSghYTuk", first + second, strict=True))

        for left in REAL_MODELS:
            for right in REAL_MODELS:
                with self.statement("UI" + left[0] + right[0]):
                    self.lift(STATEMENTS, "UI8", **terms(left, right))

        w = self.parse(WA)
        with self.statement("PC1") as (_, my):
            self.real_field_facts()
            self.claim("EM3")
            self.we(13)
            jy = self.image(j, R, y)
            lower = self.dc(12, x=y, r=w)
            upper = self.we(15)
            opposite = self.use("LO4", w, jy, base=R)

            def forward(hit):
                denied = self.iff_out(opposite, self.right(self.iff_out(lower, hit)), True)
                return self.deny(self.member(y, self.op("RatUpper", A)),
                                 lambda m: self.not_out(denied, self.iff_out(upper, m)))

            def reverse(no):
                denied = self.deny(self.leq(w, jy, R), lambda le: self.not_out(no, self.iff_out(upper, le, True)))
                return self.iff_out(lower, self.pair(my, self.iff_out(opposite, denied)), True)

            self.both(forward, reverse)

        with self.statement("PC2"):
            v = self.parse(WX)
            self.we(13)
            self.we(13, A=X)
            first, second = self.dc(22, r=w), self.dc(22, r=v)
            upper = self.we(17)

            def reverse(same):
                evaluated = self.cong(same, lambda t: self.ev(self.atom("DedEval"), t))
                return self.iff_out(upper, self.chain(self.sym(first), evaluated, second), True)

            self.both(lambda hit: self.cong(self.iff_out(upper, hit), lambda t: self.op("RealCut", t)), reverse)

        def representative(code, point):
            _, domain, relation, *_ = QUOTIENT_MODELS[code]
            self.lift(STATEMENTS, {"WQ": "WE30", "MQ": "BM26", "IQ": "NI36"}[code])
            self.lift(QUOTIENT_STATEMENTS, "QT3", X=self.atom(domain), R=self.atom(relation), x=point)
            return self.op("EqClass", self.atom(relation), point), self.lift(STATEMENTS, code + "4", x=point)

        def identify(left, right, point, result):
            self.lift(STATEMENTS, "UI3", x=point, y=result, **terms(left, right))

        with self.statement("PC3"):
            point, evaluation = representative("WQ", A)
            self.we(13)
            self.dc(20, r=w)
            self.trans(self.dc(22, r=w), self.sym(evaluation))
            identify("WQ", "DQ", point, self.parse(CUT_FROM_SET))

        with self.statement("PC4"):
            point, evaluation = representative("MQ", x)
            self.bm(3)
            result, image = representative("WQ", self.parse(MX))
            self.chain(image, self.sym(self.bm(5)), self.sym(evaluation))
            identify("MQ", "WQ", point, result)

        with self.statement("PC5"):
            point, evaluation = representative("IQ", x)
            self.ni(11)
            result, image = representative("MQ", self.op("IntLeft", x))
            self.chain(image, self.sym(self.ni(24)), self.sym(evaluation))
            identify("IQ", "MQ", point, result)

        with self.statement("PC6"):
            r = self.ev(self.atom("DedEval"), A)
            self.dc(1)
            self.carrier_is_set(R)
            self.map_value_member(self.dc(9), A, self.atom("DedCuts"), self.car(R), self.atom("DedEval"))
            self.ni(37, r=r)
            result, image = representative("IQ", self.parse(INTERVAL_FROM_CUT))
            self.trans(image, self.ni(38, r=r))
            identify("DQ", "IQ", A, result)

        with self.statement("PC7"):
            point, evaluation = representative("MQ", x)
            result = self.rclass(x)
            direct = self.bm(16)
            member = self.rw(self.bm(8), direct)
            identity = self.cite("写像:恒等写像の値", terms=dict(X=self.car(R), x=result),
                                 args=(self.carrier_is_set(R), member))
            self.chain(identity, self.sym(direct), self.sym(evaluation))
            identify("MQ", "CQ", point, result)
