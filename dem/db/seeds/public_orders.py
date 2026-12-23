"""Validated proofs for orders, bounds and extrema."""

from contextlib import contextmanager

from dem.db.seeds._variable_pool import ensure_variable, get_variable
from dem.db.seeds.public_algebra import AlgebraProofs
from dem.db.seeds.public_orders_data import DEFINITIONS, STATEMENTS, THEOREM_NAMES, VARIABLES
from dem.db.seeds.public_zfc import THEOREM_NAMES as ZF
from dem.db.seeds.public_set_tools import completed
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService


def register_definitions(session):
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    for variable in VARIABLES:
        ensure_variable(session, variable)
    for name, kind, parameters, body, latex in DEFINITIONS:
        ids = tuple(get_variable(session, parameter).id for parameter in parameters)
        key = f"dem.public.orders::{name}"
        formula = formulas.register(formulas.parse_text(body)[0])
        definitions.register(
            kind(name, ids, formula.id, latex_template=latex),
            public_id_keys=DefinitionPublicIdKeys(key, key, key),
        )


def seed_public_orders(session):
    names = tuple(name for name, *_ in DEFINITIONS)
    if completed(session, THEOREM_NAMES, tuple(f"{name} 定義公理" for name in names), (), names):
        return
    register_definitions(session)
    OrderProofs(session, "orders").seed()


class OrderProofs(AlgebraProofs):
    @contextmanager
    def proving(self, key):
        name, texts, target = STATEMENTS[key]
        premises = tuple(map(self.parse, texts))
        yield self.start(premises)
        self.finish(name, self.parse(target), premises=premises)

    def order(self, key, *args, **terms):
        return self.cite(STATEMENTS[key][0], args=args, terms=terms)

    def ui(self, i, term, v="v"):
        # Some order statements have v as a free argument.
        if self.atom(v)[0] in self.tokens(i):
            v = next(n for n in "qwhk" if self.atom(n)[0] not in self.tokens(i))
        return super().ui(i, term, v)

    def unfold(self, fact):
        tokens = self.tokens(fact)
        name = next(n for n, symbol in self.symbols.items() if symbol.id == tokens[0].symbol_id)
        return self.iff_out(self.definition(name, *self.parts(tokens)), fact)

    def fold(self, name, *terms, fact):
        return self.iff_out(self.definition(name, *terms), fact, True)

    def split(self, choice, left, right):
        p, q = self.parts(self.tokens(choice))
        return self.cases(choice, self.by_assumption(p, left), self.by_assumption(q, right))

    def absurd(self, bottom, target):
        return self.mp(self.ax("false", {"φ": target}), bottom)

    def rewrite(self, equal, fact, context):
        return self.transport(equal, fact, "q", context(self.atom("q")))

    def law(self, formula, variables, derive):
        # Introduce the universal variables followed by the hypotheses of a law.
        for variable in variables:
            formula = self.opened(formula, variable)
        assumptions = []
        while formula[0] == self.atom("→")[0]:
            condition, formula = self.parts(formula)
            assumptions.append(self.assume(condition))
        result = derive(formula, *assumptions)
        for line in reversed(assumptions):
            result = self.close(line, result)
        for variable in reversed(variables):
            result = self.gen(result, variable)
        return result

    def seed(self):
        self.seed_relations()
        self.seed_examples()
        self.seed_records()
        self.seed_comparisons()
        for lower in (False, True):
            self.seed_bounds(lower)
            self.seed_limits(lower)
            self.seed_extrema(lower)
        self.seed_completeness()

    def seed_relations(self):
        R, X, m, n = map(self.atom, "RXmn")
        for key, path, variables in (
            ("OR1", "L", ""), ("OR2", "RL", ""), ("OR3", "RRL", "x"), ("OR4", "RRR", "xyz"),
            ("OR6", "L", ""), ("OR7", "R", "xy"), ("OR9", "L", ""), ("OR10", "R", "xy"),
            ("OR12", "L", ""), ("OR13", "R", "A"),
        ):
            with self.proving(key) as (given, *args):
                line = self.unfold(given)
                for side in path:
                    line = (self.left if side == "L" else self.right)(line)
                self.apply(self.uis(line, *map(self.atom, variables)), *args)
        for key, name in (("OR5", "IsPreorder"), ("OR8", "IsPartialOrder"),
                          ("OR11", "IsTotalOrder"), ("OR14", "IsWellOrder")):
            with self.proving(key) as args:
                fact = args[-1]
                for other in reversed(args[:-1]):
                    fact = self.pair(other, fact)
                self.fold(name, R, X, fact=fact)
        with self.proving("OR15") as (well, sub, mm, mn, first, second):
            partial = self.order("OR9", self.order("OR12", well))
            self.order("OR7", partial, self.subset_at(sub, m, mm), self.subset_at(sub, n, mn),
                       self.mp(self.ui(first, n), mn), self.mp(self.ui(second, m), mm), x=m, y=n)

    def seed_examples(self):
        X, R, x, y, z, a, b, A, m = map(self.atom, "XRxyzabAm")
        empty = self.atom("∅")

        def law(index, variables, derive, domain=X, relation=None):
            text = STATEMENTS[index][1][-2 if variables == "x" else -1]
            substitutions = self.sigma(terms={"R": identity if relation is None else relation, "X": domain})
            formula = self.ps.compute_substituted_tokens(self.fid(self.parse(text)), substitutions)
            return self.law(formula, variables, derive)

        with self.proving("EXa") as (sx,):
            identity = self.op("id", X)
            rel = self.cite("写像:恒等写像は関係", args=(sx,))

            def criterion(u, v, mu, mv):
                return self.cite("写像:恒等写像の所属", terms={"x": u, "y": v},
                                 args=(sx, self.set_member(mu), self.set_member(mv)))

            def same(u, v, mu, mv, hit):
                return self.right(self.iff_out(criterion(u, v, mu, mv), hit))

            def transitive(_, mx, my, mz, xy, yz):
                equal = self.trans(same(y, z, my, mz, yz), same(x, y, mx, my, xy))
                return self.iff_out(criterion(x, z, mx, mz), self.pair(mx, equal), True)

            refl = law("OR5", "x", lambda _, mx: self.iff_out(
                criterion(x, x, mx, mx), self.pair(mx, self.refl(x)), True))
            trans = law("OR5", "xyz", transitive)
            pre = self.order("OR5", sx, rel, refl, trans, R=identity)
            anti = law("OR8", "xy", lambda _, mx, my, xy, yx: same(y, x, my, mx, yx))
            self.order("OR8", pre, anti, R=identity)

        with self.proving("EXb") as (sx,):
            identity = self.square(X)
            rel = self.named(13, sx, sx, Y=X)
            refl = law("OR5", "x", lambda _, mx: self.pair_in_square(sx, X, mx, mx, x, x))
            trans = law("OR5", "xyz", lambda _, mx, my, mz, xy, yz:
                        self.pair_in_square(sx, X, mx, mz, x, z))
            self.order("OR5", sx, rel, refl, trans, R=self.square(X))

        for key in ("EX3", "EX4"):
            with self.proving(key) as (sa, sb, ne):
                two, st = self.unordered(a, b), self.set_pair(a, b)
                ma = self.inner_member(a, b, a, self.refl(a), sa, sb)
                mb = self.iff_out(self.pmem(sa, sb, b), self.or_in(self.refl(b), self.eq(b, a), True), True)
                if key == "EX3":
                    partial = self.order("EXa", st, X=two)
                    identity = self.op("id", two)
                    total = self.assume(self.op("IsTotalOrder", identity, two))
                    choice = self.order("OR10", total, ma, mb, R=identity, X=two, x=a, y=b)

                    def equal(u, v, su, sv, hit):
                        rule = self.cite("写像:恒等写像の所属", terms={"X": two, "x": u, "y": v},
                                         args=(st, su, sv))
                        return self.right(self.iff_out(rule, hit))

                    eq = self.split(choice, lambda h: self.sym(equal(a, b, sa, sb, h)),
                                    lambda h: equal(b, a, sb, sa, h))
                    self.pair(partial, self.not_in(self.close(total, self.not_out(ne, eq))))
                else:
                    pre = self.order("EXb", st, X=two)
                    partial = self.assume(self.op("IsPartialOrder", self.square(two), two))
                    eq = self.order("OR7", partial, ma, mb, self.pair_in_square(st, two, ma, mb, a, b),
                                    self.pair_in_square(st, two, mb, ma, b, a), R=self.square(two), X=two, x=a, y=b)
                    self.pair(pre, self.not_in(self.close(partial, self.not_out(ne, eq))))

        unit, diagonal = self.single(a), self.single(self.ordered(a, a))
        for key, domain, relation in (("EX1", empty, empty), ("EXc", unit, diagonal)):
            with self.proving(key) as args:
                def singleton_pair(u, v, mu, mv):
                    eu = self.iff_out(self.smem(args[0], u), mu)
                    ev = self.iff_out(self.smem(args[0], v), mv)
                    eq = self.trans(self.congruence(eu, lambda t: self.ordered(t, v)),
                                    self.congruence(ev, lambda t: self.ordered(a, t)))
                    return self.iff_out(self.smem(self.set_ordered(a, a), self.ordered(u, v)), eq, True)

                def derive(goal, mx, *rest):
                    if key == "EX1":
                        return self.absurd(self.not_out(self.ui(self.cite(ZF[12]), x), mx), goal)
                    if not rest:
                        return singleton_pair(x, x, mx, mx)
                    if len(rest) == 4:
                        return singleton_pair(x, z, mx, rest[1])
                    if len(rest) == 3:
                        return self.trans(self.iff_out(self.smem(args[0], x), mx),
                                          self.sym(self.iff_out(self.smem(args[0], y), rest[0])))
                    return self.or_in(singleton_pair(x, y, mx, rest[0]), self.parts(goal)[1])

                def instantiate(index, variables, callback):
                    return law(index, variables, callback, domain, relation)

                if key == "EX1":
                    sd, rel = self.cite(ZF[11]), self.named(14, X=empty, Y=empty)
                else:
                    sd = self.set_single(a)
                    ma = self.iff_out(self.smem(args[0], a), self.refl(a), True)
                    hit = self.pair_in_square(sd, unit, ma, ma, a, a)
                    sq = self.square(unit)
                    sub = self.gen(self.by_assumption(self.member(z, diagonal), lambda h:
                        self.rewrite(self.sym(self.iff_out(self.smem(self.set_ordered(a, a), z), h)),
                                     hit, lambda t: self.member(t, sq))), "z")
                    rel = self.fold("IsRelation", diagonal, unit, unit, fact=self.pair(
                        self.set_single(self.ordered(a, a)), self.subset_in(diagonal, sq, sub)))
                terms = dict(R=relation, X=domain)
                pre = self.order("OR5", sd, rel, instantiate("OR5", "x", derive),
                                 instantiate("OR5", "xyz", derive), **terms)
                partial = self.order("OR8", pre, instantiate("OR8", "xy", derive), **terms)
                total = self.order("OR11", partial, instantiate("OR11", "xy", derive), **terms)
                if key == "EX1":
                    def vacuous(goal, sub, exists):
                        bottom = self.using_witness(exists, "x", lambda mx: self.not_out(
                            self.ui(self.cite(ZF[12]), x), self.subset_at(sub, x, mx)))
                        return self.absurd(bottom, goal)

                    self.order("OR14", total, instantiate("OR14", "A", vacuous), **terms)

        with self.proving("EX2") as (sa,):
            total = self.order("EXc", sa)

            def least(goal, sub, exists):
                def choose(mx):
                    def compare(my):
                        ex = self.iff_out(self.smem(sa, x), self.subset_at(sub, x, mx))
                        ey = self.iff_out(self.smem(sa, y), self.subset_at(sub, y, my))
                        eq = self.trans(self.congruence(ex, lambda t: self.ordered(t, y)),
                                        self.congruence(ey, lambda t: self.ordered(a, t)))
                        return self.iff_out(self.smem(self.set_ordered(a, a), self.ordered(x, y)), eq, True)
                    all_y = self.gen(self.by_assumption(self.member(y, A), compare), "y")
                    return self.ei(self.pair(mx, all_y), "m", self.opened(goal, "m"), x)
                return self.using_witness(exists, "x", choose)

            self.order("OR14", total, law("OR14", "A", least, unit, diagonal), R=diagonal, X=unit)

    def seed_records(self):
        empty, X, R, w, v, x, y = map(self.atom, ("∅", "X", "R", "w", "v", "x", "y"))
        labels = tuple(map(self.atom, ("ℓcar", "ℓord")))
        car, opr = labels
        one = self.single(empty)
        double = self.single(one)
        for key, other in (("OS0a", "ℓcar"), ("OS0b", "ℓop")):
            with self.proving(key):
                eq = self.assume(self.eq(opr, self.atom(other)))
                same = self.chain(self.sym(self.definition("ℓord")), eq, self.definition(other))
                if key == "OS0b":
                    hit = self.iff_out(self.smem(self.set_single(one), double), self.refl(double), True)
                    hit = self.rewrite(same, hit, lambda t: self.member(double, t))
                    same = self.iff_out(self.smem(self.cite(ZF[11]), double), hit)
                inner = double if key == "OS0a" else one
                different = self.cite(ZF[15], terms={"a": inner}, args=(self.set_single(self.parts(inner)[0]),))
                self.not_in(self.close(eq, self.not_out(different, self.sym(same))))

        record = self.op("ordStr", X, R)
        entries = self.ordered(car, X), self.ordered(opr, R)
        for index, name in ((1, "Car"), (2, "OrdRel")):
            values = X, R
            selected = index - 1
            label, value, entry = labels[selected], values[selected], entries[selected]
            sets = self.start(tuple(map(self.parse, STATEMENTS[f"OS{index}"][1])))
            empty_set = self.cite(ZF[11])
            label_sets = (
                self.transport(self.sym(self.definition("ℓcar")), empty_set, "v", self.isset(v)),
                self.transport(self.sym(self.definition("ℓord")), self.set_single(double), "v", self.isset(v)),
            )
            entry_sets = tuple(self.set_ordered(*self.parts(term)) for term in entries)
            expanded = self.definition("ordStr", X, R)
            disjunction = self.or_in(self.refl(entry), self.eq(entry, entries[1 - selected]), bool(selected))
            belongs = self.iff_out(self.pmem(*entry_sets, entry), disjunction, True)
            belongs = self.transport(self.sym(expanded), belongs, "v", self.member(entry, v))

            def unique(candidate):
                sw, hit = self.left(candidate), self.right(candidate)
                given = self.ordered(label, w)
                hit = self.transport(expanded, hit, "v", self.member(given, v))
                choices = self.iff_out(self.pmem(*entry_sets, given), hit)

                def compare(i):
                    def derive(equal):
                        match = self.cite(ZF[10], terms={"a": label, "b": w, "c": labels[i], "d": values[i]},
                                          args=(label_sets[selected], sw, label_sets[i], sets[i], equal))
                        if i == selected:
                            return self.right(match)
                        mismatch = self.left(match)
                        if not selected:
                            mismatch = self.sym(mismatch)
                        bottom = self.not_out(self.order("OS0a"), mismatch)
                        return self.mp(self.ax("false", {"φ": self.eq(w, value)}), bottom)
                    return self.by_assumption(self.eq(given, entries[i]), derive)

                return self.cases(choices, compare(0), compare(1))

            all_candidates = self.gen(self.by_assumption(
                self.conj(self.isset(w), self.member(self.ordered(label, w), record)), unique), "w")
            evaluated = self.named(31, label_sets[selected], sets[selected], belongs, all_candidates,
                                   f=record, x=label, y=value)
            self.trans(self.definition(name, record), evaluated)
            name, premises, target = STATEMENTS[f"OS{index}"]
            self.finish(name, self.parse(target), premises=tuple(map(self.parse, premises)))

        for key, prop, predicate in (("OS3", "IsPartialOrder", "IsPoset"),
                                     ("OS4", "IsTotalOrder", "IsLinearOrder")):
            with self.proving(key) as (given,):
                pre = self.order("OR6", given if key == "OS3" else self.order("OR9", given))
                sets = self.order("OR1", pre), self.left(self.unfold(self.order("OR2", pre)))
                lifted = self.rewrite(self.sym(self.order("OS1", *sets)), given, lambda t: self.op(prop, R, t))
                lifted = self.rewrite(self.sym(self.order("OS2", *sets)), lifted,
                                      lambda t: self.op(prop, t, self.carrier(record)))
                self.fold(predicate, record, fact=lifted)
        with self.proving("OS5") as sets:
            self.rewrite(self.order("OS2", *sets), self.definition("le", record, x, y),
                         lambda t: self.iff(self.op("le", record, x, y), self.member(self.ordered(x, y), t)))

    def first_coordinate_set(self, x, y, a, b, sa, sb, equal):
        # {x} belongs to K(x,y) = K(a,b), so it contains a in either case.
        # Singleton membership in the forward direction needs no guard on x.
        one = self.single(x)
        member = self.rewrite(equal, self.k_member(x, y), lambda q: self.member(one, q))
        choice = self.k_choice(a, b, one, member)

        def contains(eq, fact):
            return self.rewrite(self.sym(eq), fact, lambda q: self.member(a, q))

        hit = self.split(
            choice,
            lambda eq: contains(eq, self.iff_out(self.smem(sa, a), self.refl(a), True)),
            lambda eq: contains(eq, self.inner_member(a, b, a, self.refl(a), sa, sb)),
        )
        defined = self.definition("{}", x)
        raw = self.comprehension("z", self.eq(self.atom("z"), x), a, axiom="ZF内包項所属公理図式",
                                 sethood=self.rewrite(defined, self.set_single(x), self.isset))
        opened = self.rewrite(defined, hit, lambda q: self.member(a, q))
        return self.rewrite(self.right(self.iff_out(raw, opened)), sa, self.isset)

    def seed_comparisons(self):
        P, x, y, z = map(self.atom, "Pxyz")
        C, R = self.carrier(P), self.op("OrdRel", P)
        terms = dict(X=C, R=R)
        le = lambda a, b: self.op("le", P, a, b)
        lt = lambda a, b: self.op("lt", P, a, b)

        for key in ("PS1", "PS2", "PS3", "PS4", "PS5"):
            with self.proving(key) as (po, *args):
                partial = self.unfold(po)
                pre = self.order("OR6", partial, **terms)
                if key == "PS1":
                    self.fold("le", P, x, x, fact=self.order("OR3", pre, *args, **terms))
                elif key == "PS2":
                    hit = self.order("OR4", pre, *args[:3], *map(self.unfold, args[3:]), **terms)
                    self.fold("le", P, x, z, fact=hit)
                elif key == "PS3":
                    self.order("OR7", partial, *args[:2], *map(self.unfold, args[2:]), **terms)
                elif key == "PS4":
                    sc = self.order("OR1", pre, **terms)
                    sy, comparison = args
                    relation = self.order("OR2", pre, **terms)
                    pairs = self.named(12, sc, sc, relation, X=C, Y=C, R=R)
                    exists = self.mp(self.ui(pairs, self.ordered(x, y)), self.unfold(comparison))
                    a, b = self.atom("a"), self.atom("b")

                    def coordinates(witness):
                        ma, rest = self.left(witness), self.right(witness)
                        mb, equal = self.left(rest), self.right(rest)
                        sa, sb = self.set_member(ma), self.set_member(mb)
                        sx = self.first_coordinate_set(x, y, a, b, sa, sb, equal)
                        same = self.cite(ZF[10], terms={"a": x, "b": y, "c": a, "d": b},
                                         args=(sx, sy, sa, sb, equal))
                        return self.pair(
                            self.rewrite(self.sym(self.left(same)), ma, lambda q: self.member(q, C)),
                            self.rewrite(self.sym(self.right(same)), mb, lambda q: self.member(q, C)),
                        )

                    self.using_witness(exists, "a", lambda e: self.using_witness(e, "b", coordinates))
                else:
                    self.order("OR1", pre, **terms)

        with self.proving("LT1"):
            xx = self.assume(lt(x, x))
            self.not_in(self.close(xx, self.not_out(self.right(self.unfold(xx)), self.refl(x))))
        with self.proving("LT3") as (po, mx, my, strict):
            parts = self.unfold(strict)
            back = self.assume(le(y, x))
            eq = self.order("PS3", po, mx, my, self.left(parts), back)
            self.not_in(self.close(back, self.not_out(self.right(parts), eq)))
        for key in ("LT4", "LT5", "LT2"):
            with self.proving(key) as (po, mx, my, mz, first, second):
                xy = first if key == "LT4" else self.left(self.unfold(first))
                yz = second if key == "LT5" else self.left(self.unfold(second))
                xz = self.order("PS2", po, mx, my, mz, xy, yz)
                eq = self.assume(self.eq(x, z))
                if key == "LT4":
                    reverse = self.rewrite(eq, xy, lambda t: le(t, y))
                    denied = self.order("LT3", po, my, mz, second, x=y, y=z)
                else:
                    reverse = self.rewrite(self.sym(eq), yz, lambda t: le(y, t))
                    denied = self.order("LT3", po, mx, my, first)
                ne = self.not_in(self.close(eq, self.not_out(denied, reverse)))
                self.fold("lt", P, x, z, fact=self.pair(xz, ne))

        with self.proving("LO1") as (lo,):
            self.fold("IsPoset", P, fact=self.order("OR9", self.unfold(lo), **terms))
        with self.proving("LO2") as (lo, mx, my):
            choice = self.order("OR10", self.unfold(lo), mx, my, **terms)
            self.split(choice, lambda h: self.or_in(self.fold("le", P, x, y, fact=h), le(y, x)),
                       lambda h: self.or_in(self.fold("le", P, y, x, fact=h), le(x, y), True))
        with self.proving("LO4") as (lo, mx, my):
            po = self.order("LO1", lo)
            denied = self.assume(self.neg(le(x, y)))
            reverse = self.split(self.order("LO2", lo, mx, my),
                                 lambda h: self.absurd(self.not_out(denied, h), le(y, x)), lambda h: h)
            eq = self.assume(self.eq(y, x))
            xy = self.rewrite(self.sym(eq), self.order("PS1", po, mx), lambda t: le(x, t))
            ne = self.not_in(self.close(eq, self.not_out(denied, xy)))
            forward = self.close(denied, self.fold("lt", P, y, x, fact=self.pair(reverse, ne)))
            backward = self.by_assumption(lt(y, x), lambda h: self.order("LT3", po, my, mx, h, x=y, y=x))
            self.iff_in(forward, backward)
        with self.proving("LO3") as (lo, mx, my):
            eq = self.eq(x, y)
            def first(xy):
                return self.split(self.cite("排中律", props={"φ": eq}),
                                  lambda h: self.or_in(self.or_in(h, lt(y, x)), lt(x, y), True),
                                  lambda h: self.or_in(self.fold("lt", P, x, y, fact=self.pair(xy, h)),
                                                       self.disj(eq, lt(y, x))))

            self.split(self.cite("排中律", props={"φ": le(x, y)}), first, lambda h:
                       self.or_in(self.or_in(self.iff_out(self.order("LO4", lo, mx, my), h), eq, True),
                                  lt(x, y), True))
        with self.proving("LO5") as (po, linear):
            def total(mx, my):
                choice = self.apply(self.uis(linear, x, y), mx, my)
                return self.split(choice, lambda h: self.or_in(self.unfold(h), self.member(self.ordered(y, x), R)),
                                  lambda h: self.or_in(self.unfold(h), self.member(self.ordered(x, y), R), True))
            rule = self.law(self.parse(STATEMENTS["LO5"][1][1]), "xy", lambda _, mx, my: total(mx, my))
            self.fold("IsLinearOrder", P, fact=self.order("OR11", self.unfold(po), rule, **terms))

    def seed_bounds(self, lower):
        P, A, u, v, a, w = map(self.atom, "PAuvaw")
        bound, bounded, limit, prefix, extreme = (
            ("IsLowerBound", "IsBoundedBelow", "IsInfimum", "LB", "LS") if lower else
            ("IsUpperBound", "IsBoundedAbove", "IsSupremum", "UB", "GT")
        )
        with self.proving(prefix + "1") as (given,):
            self.left(self.unfold(given))
        with self.proving(prefix + "2") as (given, ma):
            self.mp(self.ui(self.right(self.unfold(given)), a), ma)
        with self.proving(prefix + "3") as args:
            self.fold(bound, u, A, P, fact=self.pair(*args))
        with self.proving(prefix + "4"):
            lhs, rhs = self.parts(self.parse(STATEMENTS[prefix + "4"][2]))
            body = self.op(bound, u, A, P)
            raw = self.parts(self.tokens(self.definition(bound, u, A, P)))[1]

            def forward(given):
                pair = self.unfold(given)
                exists = self.using_witness(self.right(pair), "u", lambda h: self.ei(
                    self.fold(bound, u, A, P, fact=h), "u", body, u))
                return self.pair(self.left(pair), exists)

            def reverse(pair):
                exists = self.using_witness(self.right(pair), "u", lambda h: self.ei(self.unfold(h), "u", raw, u))
                return self.fold(bounded, A, P, fact=self.pair(self.left(pair), exists))

            self.iff_in(self.by_assumption(lhs, forward), self.by_assumption(rhs, reverse))
        with self.proving(prefix + "5") as (given,):
            self.left(self.unfold(given))
        with self.proving(prefix + "6") as (po, given, *guards, comparison):
            mu = self.order(prefix + "1", given)
            su = self.set_member(mu)
            if lower:
                mv = self.left(self.order("PS4", po, su, comparison, x=v, y=u))
            else:
                mv = self.right(self.order("PS4", po, *guards, comparison, x=u, y=v))

            def compare(ma):
                hit = self.order(prefix + "2", given, ma)
                if lower:
                    member = self.right(self.order("PS4", po, self.set_member(ma), hit, x=u, y=a))
                    return self.order("PS2", po, mv, mu, member, comparison, hit, x=v, y=u, z=a)
                member = self.left(self.order("PS4", po, su, hit, x=a, y=u))
                return self.order("PS2", po, member, mu, mv, hit, comparison, x=a, y=u, z=v)

            rule = self.gen(self.by_assumption(self.member(a, A), compare), "a")
            self.order(prefix + "3", mv, rule, u=v)
        with self.proving(extreme + "1") as (given, sub):
            pair = self.unfold(given)
            self.order(prefix + "3", self.subset_at(sub, u, self.left(pair)), self.right(pair))
        with self.proving(extreme + "2") as (po, sub, first, second):
            bu = self.order(extreme + "1", first, sub)
            bv = self.order(extreme + "1", second, sub, u=v)
            uv = self.order(prefix + "2", bv, self.left(self.unfold(first)), a=u, u=v)
            vu = self.order(prefix + "2", bu, self.left(self.unfold(second)), a=v)
            self.order("PS3", po, self.order(prefix + "1", bu), self.order(prefix + "1", bv, u=v),
                       *((vu, uv) if lower else (uv, vu)), x=u, y=v)
        with self.proving(extreme + "3") as (_, sub, given):
            bu = self.order(extreme + "1", given, sub)
            mu = self.left(self.unfold(given))
            rule = self.gen(self.by_assumption(self.op(bound, w, A, P), lambda h:
                            self.order(prefix + "2", h, mu, a=u, u=w)), "w")
            self.fold(limit, u, A, P, fact=self.pair(bu, rule))

    def comprehension_value(self, definition, su, eliminate, introduce):
        # Replace the predicate by membership in a known set, then use separation.
        u = self.parts(self.tokens(su))[0]
        z = self.atom("z")
        member = self.member(z, u)
        condition = self.opened(self.parts(self.tokens(definition))[1], "z")

        def restrict(fact):
            hit = eliminate(fact)
            return self.pair(hit, hit)

        bounded = self.conj(member, member)
        forward = self.by_assumption(condition, restrict)
        backward = self.by_assumption(bounded, lambda fact: introduce(self.left(fact)))
        pointwise = self.gen(self.iff_in(forward, backward), "z")
        extensionality = self.ax("ZF内包項外延性公理図式",
                                 {"φ¹": (condition, ("z",)), "ψ¹": (bounded, ("z",))})
        separated = self.comp("z", bounded)
        same = self.mp(extensionality, pointwise)
        separation = self.ax("ZF分出公理図式", {"φ¹": (member, ("z",))})
        sethood = self.mp(self.ui(separation, u), su)
        criterion = self.comprehension("z", bounded, z, axiom="ZF内包項所属公理図式", sethood=sethood)
        forward = self.by_assumption(self.member(z, separated), lambda fact: self.left(self.right(
            self.iff_out(criterion, fact))))
        backward = self.by_assumption(member, lambda fact: self.iff_out(
            criterion, self.pair(self.element(self.set_member(fact)), self.pair(fact, fact)), True))
        ext = self.uis(self.ax("ZF外延性公理"), separated, u)
        equal = self.apply(ext, sethood, su, self.gen(self.iff_in(forward, backward), "z"))
        self.trans(self.trans(definition, same), equal)

    def seed_limits(self, lower):
        P, A, s, t, u, x, a, z = map(self.atom, "PAstuxaz")
        limit, term, prefix, bound = (("IsInfimum", "inf", "IF", "LB") if lower else
                                      ("IsSupremum", "sup", "SP", "UB"))
        prop = lambda value: self.op(limit, value, A, P)
        with self.proving(prefix + "1") as (given,):
            self.left(self.unfold(given))
        with self.proving(prefix + "2") as (given, other):
            self.mp(self.ui(self.right(self.unfold(given)), u), other)
        with self.proving(prefix + "8") as args:
            self.fold(limit, s, A, P, fact=self.pair(*args))
        with self.proving(prefix + "3") as (po, first, second):
            bs = self.order(prefix + "1", first)
            bt = self.order(prefix + "1", second, s=t)
            st = self.order(prefix + "2", first, bt, u=t)
            ts = self.order(prefix + "2", second, bs, s=t, u=s)
            self.order("PS3", po, self.order(bound + "1", bs, u=s), self.order(bound + "1", bt, u=t),
                       *((ts, st) if lower else (st, ts)), x=s, y=t)
        with self.proving(prefix + "4") as (po, given):
            ss = self.set_member(self.order(bound + "1", self.order(prefix + "1", given), u=s))
            body = self.conj(self.isset(t), self.conj(prop(t), self.member(z, t)))

            def identify(witness):
                pair = self.right(witness)
                eq = self.order(prefix + "3", po, given, self.left(pair))
                return self.rewrite(self.sym(eq), self.right(pair), lambda value: self.member(z, value))

            self.comprehension_value(self.definition(term, P, A), ss,
                                     lambda h: self.using_witness(h, "t", identify),
                                     lambda h: self.ei(self.pair(ss, self.pair(given, h)), "t", body, s))
        with self.proving(prefix + "5") as (denied,):
            definition = self.definition(term, P, A)
            condition = self.opened(self.parts(self.tokens(definition))[1], "z")
            bottom = self.atom("⊥")
            forward = self.by_assumption(condition, lambda h: self.using_witness(h, "s", lambda witness:
                self.not_out(denied, self.ei(self.left(self.right(witness)), "s", prop(s), s))))
            reverse = self.by_assumption(bottom, lambda h: self.absurd(h, condition))
            ext = self.ax("ZF内包項外延性公理図式", {"φ¹": (condition, ("z",)), "ψ¹": (bottom, ("z",))})
            same = self.mp(ext, self.gen(self.iff_in(forward, reverse), "z"))
            self.chain(definition, same, self.sym(self.definition("∅")))
        with self.proving(prefix + "6") as (po, exists):
            self.using_witness(exists, "s", lambda h: self.rewrite(
                self.sym(self.order(prefix + "4", po, h)), h, prop))
        with self.proving(prefix + "7") as (lo, given, mx, strict):
            po = self.order("LO1", lo)
            bs = self.order(prefix + "1", given)
            ms = self.order(bound + "1", bs, u=s)
            goal = self.parse(STATEMENTS[prefix + "7"][2])
            denied = self.assume(self.neg(goal))

            def compare(ma):
                hit = self.order(bound + "2", bs, ma, u=s)
                if lower:
                    member = self.right(self.order("PS4", po, self.set_member(ma), hit, x=s, y=a))
                    rule = self.order("LO4", lo, mx, member, y=a)
                    target = self.op("le", P, x, a)
                else:
                    member = self.left(self.order("PS4", po, self.set_member(ms), hit, x=a, y=s))
                    rule = self.order("LO4", lo, member, mx, x=a, y=x)
                    target = self.op("le", P, a, x)
                no = self.assume(self.neg(target))
                exists = self.ei(self.pair(ma, self.iff_out(rule, no)), "a", self.opened(goal, "a"), a)
                double = self.not_in(self.close(no, self.not_out(denied, exists)))
                return self.mp(self.cite("二重否定除去", props={"φ": target}), double)

            rule = self.gen(self.by_assumption(self.member(a, A), compare), "a")
            bx = self.order(bound + "3", mx, rule, u=x)
            reverse = self.order(prefix + "2", given, bx, u=x)
            no = (self.order("LT3", po, ms, mx, strict, x=s, y=x) if lower else
                  self.order("LT3", po, mx, ms, strict, y=s))
            double = self.not_in(self.close(denied, self.not_out(no, reverse)))
            self.mp(self.cite("二重否定除去", props={"φ": goal}), double)

    def seed_extrema(self, lower):
        P, x, y, z, a = map(self.atom, "Pxyza")
        term, prefix, predicate = ("min", "MN", "IsLeast") if lower else ("max", "MX", "IsGreatest")
        value = self.op(term, P, x, y)
        xy = self.op("le", P, x, y)
        options = (x, y) if lower else (y, x)

        def compare(first, second):
            return self.op("le", P, second, first) if lower else self.op("le", P, first, second)

        for branch in (0, 1):
            with self.proving(prefix + str(branch + 1)) as (mx, my, test):
                result = options[branch]
                member = self.member(z, result)
                definition = self.definition(term, P, x, y)
                choices = self.parts(self.opened(self.parts(self.tokens(definition))[1], "z"))

                def impossible(pair):
                    opposite = self.left(pair)
                    bottom = self.not_out(test, opposite) if branch else self.not_out(opposite, test)
                    return self.absurd(bottom, member)

                def eliminate(choice):
                    return self.split(choice, *((impossible, self.right) if branch else (self.right, impossible)))

                def introduce(hit):
                    return self.or_in(self.pair(test, hit), choices[1 - branch], bool(branch))

                self.comprehension_value(definition, self.set_member(mx if result == x else my), eliminate, introduce)

        for index in (3, 4, 5, 7):
            with self.proving(prefix + str(index)) as args:
                if index == 3:
                    mx, my = args
                else:
                    lo, mx, my, *rest = args
                    po = self.order("LO1", lo)

                def evaluate(branch, test):
                    result = options[branch]
                    equal = self.sym(self.order(prefix + str(branch + 1), mx, my, test))
                    if index == 3:
                        return self.rewrite(equal, mx if result == x else my, lambda t: self.member(t, self.carrier(P)))
                    if index == 4:
                        relation = self.left(self.unfold(self.iff_out(self.order("LO4", lo, mx, my), test))) if branch else test
                        same = self.order("PS1", po, mx if result == x else my, x=result)
                        pair = self.pair(same, relation) if result == x else self.pair(relation, same)
                        return self.rewrite(equal, pair, lambda t: self.conj(compare(x, t), compare(y, t)))
                    if index == 5:
                        return self.rewrite(equal, rest[1] if result == x else rest[2], lambda t: compare(t, z))
                    choices = self.or_in(self.refl(result), self.eq(result, y if result == x else x), result == y)
                    hit = self.iff_out(self.pmem(self.set_member(mx), self.set_member(my), result), choices, True)
                    return self.rewrite(equal, hit, lambda t: self.member(t, self.unordered(x, y)))

                hit = self.split(self.cite("排中律", props={"φ": xy}),
                                 lambda h: evaluate(0, h), lambda h: evaluate(1, h))
                if index == 7:
                    both = self.order(prefix + "4", lo, mx, my)
                    pair = self.unordered(x, y)

                    def compare_member(ma):
                        choices = self.iff_out(self.pmem(self.set_member(mx), self.set_member(my), a), ma)
                        def replace(eq, fact):
                            return self.rewrite(self.sym(eq), fact, lambda t: compare(t, value))
                        return self.split(choices, lambda h: replace(h, self.left(both)),
                                          lambda h: replace(h, self.right(both)))

                    rule = self.gen(self.by_assumption(self.member(a, pair), compare_member), "a")
                    self.fold(predicate, value, pair, P, fact=self.pair(hit, rule))

        with self.proving(prefix + "6") as (lo, mx, my):
            swapped = self.op(term, P, y, x)
            mv = self.order(prefix + "3", mx, my)
            mw = self.order(prefix + "3", my, mx, x=y, y=x)
            first = self.order(prefix + "4", lo, mx, my)
            second = self.order(prefix + "4", lo, my, mx, x=y, y=x)
            vw = self.order(prefix + "5", lo, mx, my, mw, self.right(second), self.left(second), z=swapped)
            wv = self.order(prefix + "5", lo, my, mx, mv, self.right(first), self.left(first), x=y, y=x, z=value)
            self.order("PS3", self.order("LO1", lo), mv, mw, *((wv, vw) if lower else (vw, wv)), x=value, y=swapped)

    def seed_completeness(self):
        P, A, x, y, a, u, s = map(self.atom, "PAxyaus")
        C = self.carrier(P)
        lower = self.op("IsLowerBound", u, A, P)
        bounds = self.comp("u", lower)
        with self.proving("DN1") as (dense, *args):
            self.apply(self.uis(self.unfold(dense), x, y), *args)
        with self.proving("DN2") as (given,):
            self.fold("IsDense", P, fact=given)
        with self.proving("LUB1") as (po, prop, bounded, exists):
            sup = self.mp(self.ui(self.unfold(prop), A), self.pair(bounded, exists))
            self.order("SP6", po, sup)

        with self.proving("LUBb") as (po,):
            raw = self.conj(self.member(u, C), lower)
            forward = self.by_assumption(lower, lambda h: self.pair(self.order("LB1", h), h))
            reverse = self.by_assumption(raw, self.right)
            ext = self.ax("ZF内包項外延性公理図式", {"φ¹": (lower, ("u",)), "ψ¹": (raw, ("u",))})
            same = self.mp(ext, self.gen(self.iff_in(forward, reverse), "u"))
            separation = self.ui(self.ax("ZF分出公理図式", {"φ¹": (lower, ("u",))}), C)
            sethood = self.rewrite(self.sym(same), self.mp(separation, self.order("PS5", po)), self.isset)
            rule = self.comprehension("u", lower, u, axiom="ZF内包項所属公理図式", sethood=sethood)
            forward = self.by_assumption(self.member(u, bounds), lambda h: self.right(self.iff_out(rule, h)))
            reverse = self.by_assumption(lower, lambda h: self.iff_out(
                rule, self.pair(self.element(self.set_member(self.order("LB1", h))), h), True))
            self.gen(self.iff_in(forward, reverse), "u")

        with self.proving("LUBc") as (po, ma, sub):
            criterion = self.ui(self.order("LUBb", po), u)
            rule = self.gen(self.by_assumption(self.member(u, bounds), lambda h:
                            self.order("LB2", self.iff_out(criterion, h), ma)), "u")
            self.order("UB3", self.subset_at(sub, a, ma), rule, u=a, A=bounds)

        with self.proving("LUBa") as (po, bounded, exists):
            unpacked = self.iff_out(self.order("LB4"), bounded)
            sub = self.left(unpacked)
            criterion = self.ui(self.order("LUBb", po), u)
            rule = self.gen(self.by_assumption(self.member(u, bounds), lambda h:
                            self.order("LB1", self.iff_out(criterion, h))), "u")
            included = self.subset_in(bounds, C, rule)
            upper = self.using_witness(exists, "a", lambda h: self.ei(
                self.order("LUBc", po, h, sub), "a", self.op("IsUpperBound", a, bounds, P), a))
            above = self.iff_out(self.order("UB4", A=bounds), self.pair(included, upper), True)
            nonempty = self.using_witness(self.right(unpacked), "u", lambda h: self.ei(
                self.iff_out(criterion, h, True), "u", self.member(u, bounds), u))
            self.pair(above, nonempty)

        with self.proving("LUB2") as (po, prop, bounded, exists):
            pair = self.order("LUBa", po, bounded, exists)
            sup = self.order("LUB1", po, prop, self.left(pair), self.right(pair), A=bounds)
            value = self.op("sup", P, bounds)
            upper = self.order("SP1", sup, A=bounds, s=value)
            member = self.order("UB1", upper, A=bounds, u=value)
            sub = self.order("LB5", bounded)
            rule = self.gen(self.by_assumption(self.member(a, A), lambda h:
                self.order("SP2", sup, self.order("LUBc", po, h, sub), A=bounds, s=value, u=a)), "a")
            below = self.order("LB3", member, rule, u=value)
            criterion = self.ui(self.order("LUBb", po), u)
            greatest = self.gen(self.by_assumption(lower, lambda h: self.order(
                "UB2", upper, self.iff_out(criterion, h, True), u=value, a=u, A=bounds)), "u")
            inf = self.order("IF8", below, greatest, s=value)
            self.order("IF6", po, self.ei(inf, "s", self.op("IsInfimum", s, A, P), value))
