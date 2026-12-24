"""Validated proofs for ordered rings and fields."""

from contextlib import contextmanager

from dem.db.seeds._variable_pool import ensure_variable, get_variable
from dem.db.seeds import public_algebra, public_groups, public_fields_data, public_rings_data, public_orders_data
from dem.db.seeds import public_quotient_rings_data, public_quotients_data
from dem.db.seeds.public_orders import OrderProofs
from dem.db.seeds.public_ordered_rings_data import (
    DEFINITIONS, INVERSE, INVERSE_TOTAL, LEFT_INVERSE, RIGHT_INVERSE, ROOT_CUT, SETS4, STATEMENTS,
    THEOREM_NAMES, VARIABLES,
)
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
        key = f"dem.public.ordered-rings::{name}"
        formula = formulas.register(formulas.parse_text(body)[0])
        definitions.register(
            kind(name, ids, formula.id, latex_template=latex),
            public_id_keys=DefinitionPublicIdKeys(key, key, key),
        )


def seed_public_ordered_rings(session):
    names = tuple(name for name, *_ in DEFINITIONS)
    if completed(session, THEOREM_NAMES, tuple(f"{name} 定義公理" for name in names), (), names):
        return
    register_definitions(session)
    OrderedRingProofs(session, "ordered-rings").seed()



RULES = {
    **public_rings_data.STATEMENTS, **public_orders_data.STATEMENTS, **public_fields_data.STATEMENTS,
    **public_quotients_data.MAP_PROPERTY_STATEMENTS, **public_algebra.MONOID_STATEMENTS, **STATEMENTS,
    **{f"A{i}": row for i, row in enumerate(public_algebra.STATEMENTS, 1)},
    **{f"G{i}": row for i, row in public_groups.STATEMENTS.items()},
}


class OrderedRingProofs(OrderProofs):
    """Build ordinary DEM steps. Resolve routine carrier premises within the open scope."""

    substitution_variables = tuple("rshkqwvnd")

    @contextmanager
    def proving(self, key, base="R"):
        name, texts, target = STATEMENTS[key]
        self.base = self.atom(base)
        self.goal = self.parse(target)
        premises = tuple(map(self.parse, texts))
        yield self.start(premises)
        self.finish(name, self.goal, premises=premises)

    def start(self, premises=()):
        self.hidden = set()
        return super().start(premises)

    def close(self, a, b):
        self.hidden.update(range(a, len(self.lines)))
        return super().close(a, b)

    def known(self, formula):
        return next((i for i in reversed(range(len(self.lines)))
                     if i not in self.hidden and self.tokens(i) == formula), None)

    def head(self, term):
        return next(n for n, sym in self.symbols.items() if sym.id == term[0].symbol_id)

    def need(self, formula):
        line = self.known(formula)
        if line is not None:
            return line
        name = self.head(formula)
        a, *rest = self.parts(formula)
        if name == "∈" and self.head(rest[0]) == "Car":
            r, = self.parts(rest[0])
            key = {"zero": "R9", "unit": "A13", "add": "R6", "neg": "R12", "op": "A7",
                   "abs": "AB3", "inv": "FD7"}.get(self.head(a))
            if key and self.parts(a)[0] == r:
                return self.use(key, *self.parts(a)[1:], base=r)
        if name == "IsSet" and self.head(a) == "Car":
            return self.use("A5", base=self.parts(a)[0])
        for predicate, source, key in (
            ("IsSemigroup", "IsMonoid", "A12"), ("IsMonoid", "IsRing", "R2"),
            ("IsRing", "IsCommRing", "CR1"), ("IsCommRing", "IsIntegralDomain", "DM1"),
            ("IsCommRing", "IsField", "FD1"), ("IsCommRing", "IsOrderedRing", "ORG1"),
            ("IsOrderedRing", "IsOrderedField", "OF1"), ("IsOrderedRing", "IsArchimedean", "AR1"),
            ("IsPoset", "IsLinearOrder", "LO1"), ("IsLinearOrder", "IsOrderedRing", "ORG3"),
            ("IsField", "IsOrderedField", "OF2"), ("IsIntegralDomain", "IsOrderedRing", "ORG16"),
        ):
            if name == predicate:
                if source in ("IsIntegralDomain", "IsField", "IsOrderedField", "IsArchimedean"):
                    if self.known(self.op(source, a)) is None:
                        continue
                return self.use(key, base=a)
        raise ValueError("Missing fact: " + self.fs.print_text(formula))

    def use(self, key, *values, base=None, **terms):
        # A, G and P rules use different structure variables in their original statements.
        name, texts, _ = RULES[key]
        variable = ("P" if key in public_orders_data.STATEMENTS else
                    "G" if key in public_algebra.MONOID_STATEMENTS or key[0] == "A" and key[1:].isdigit() else
                    "S" if key.startswith("G") else
                    "F" if key.startswith(("FD", "OF", "SQ")) else "R")
        terms.setdefault(variable, base or self.base)
        terms.update(zip("xyzw", values))
        terms = {v: t for v, t in terms.items() if self.atom(v) != t}
        subs = {self.atom(v)[0].symbol_id: t for v, t in terms.items()}
        args = []
        for text in texts:
            formula = [item for token in self.parse(text) for item in subs.get(token.symbol_id, [token])]
            args.append(self.need(formula))
        return self.cite(name, args=args, terms=terms)

    def rw(self, fact, *equalities):
        """Transport all occurrences of each left side, in order."""
        for eq in equalities:
            src, _ = self.parts(self.tokens(eq))
            tokens = self.tokens(fact)
            v = next(n for n in "qwhkv" if self.atom(n)[0] not in tokens)
            body = []
            while tokens:
                if tokens[:len(src)] == src:
                    body.extend(self.atom(v))
                    tokens = tokens[len(src):]
                else:
                    body.append(tokens[0])
                    tokens = tokens[1:]
            if self.atom(v)[0] not in body:
                raise ValueError(f"Cannot rewrite {self.fs.print_text(src)} in {self.fs.print_text(self.tokens(fact))}")
            fact = self.transport(eq, fact, v, body)
        return fact

    def join(self, first, *rest):
        return self.pair(first, self.join(*rest)) if rest else first

    def unpack(self, line, count):
        if count == 1:
            return (line,)
        return self.left(line), *self.unpack(self.right(line), count - 1)

    def both(self, forward, reverse, goal=None):
        a, b = self.parts(goal or self.goal)
        return self.iff_in(self.by_assumption(a, forward), self.by_assumption(b, reverse))

    def deny(self, formula, derive):
        return self.not_in(self.by_assumption(formula, derive))

    def opposite(self, ne):
        a, b = self.parts(self.parts(self.tokens(ne))[0])
        return self.deny(self.eq(b, a), lambda e: self.not_out(ne, self.sym(e)))

    def weaken(self, lt):
        return self.left(self.unfold(lt))

    def unequal(self, lt):
        return self.right(self.unfold(lt))

    def strict(self, le, ne):
        return self.fold("lt", *self.parts(self.tokens(le)), fact=self.pair(le, ne))

    def mem(self, x, r=None):
        return self.need(self.member(x, self.carrier(r or self.base)))

    def arithmetic(self):
        r = self.base
        return (self.op("zero", r), self.op("unit", r),
                lambda a, b: self.op("add", r, a, b), lambda a: self.op("neg", r, a),
                lambda a, b: self.op("op", r, a, b))

    def seed(self):
        self.records()
        self.transfer()
        self.ring_order()
        self.ordered_fields()
        self.absolute()
        self.naturals()
        self.archimedes()
        self.square_root()
        self.fractions()
        self.ring_isomorphisms()
        self.ordered_isomorphisms()

    def records(self):
        with self.proving("ORS0"):
            empty = self.atom("∅")
            one = self.single(empty)
            two = self.single(one)
            eq = self.assume(self.eq(self.atom("ℓord"), self.atom("ℓadd")))
            same = self.chain(self.sym(self.definition("ℓord")), eq, self.definition("ℓadd"))
            for x, y, sx, sy in ((two, one, self.set_single(one), self.set_single(empty)),
                                 (one, empty, self.set_single(empty), self.cite(ZF[11]))):
                hit = self.iff_out(self.smem(sx, x), self.refl(x), True)
                same = self.iff_out(self.smem(sy, x), self.rw(hit, same))
            ne = self.cite(ZF[15], terms={"a": empty}, args=(self.cite(ZF[11]),))
            self.not_in(self.close(eq, self.not_out(ne, self.sym(same))))

        d = self.atom("d")
        a, b, c, q, w = map(self.atom, ("a", "b", "c", "q", "w"))
        sa, sb, sc, sd = self.start(tuple(map(self.parse, STATEMENTS["ORSa"][1])))
        first, rest = self.unordered(a, b), self.unordered(c, d)
        sf, sr = self.set_pair(a, b), self.set_pair(c, d)
        family = self.unordered(first, rest)
        set_union = self.mp(self.ui(self.ax("ZF和集合公理"), family), self.set_pair(first, rest))
        union = self.parts(self.tokens(set_union))[0]
        union_body = self.opened(union, "q")
        witness_body = self.opened(union_body, "w")
        union_membership = self.comprehension(
            "q", union_body, q, axiom="ZF内包項所属公理図式", sethood=set_union,
        )
        choices = self.disj(self.eq(q, a), self.disj(self.eq(q, b), self.disj(self.eq(q, c), self.eq(q, d))))
        first_membership = self.pmem(sa, sb, q)
        pair_membership = self.pmem(sc, sd, q)

        def into_union(selected):
            def from_piece(belongs, piece, other, right=False):
                equality = self.or_in(self.refl(piece), self.eq(piece, other), right)
                member = self.iff_out(self.pmem(sf, sr, piece), equality, True)
                exists = self.ei(self.pair(member, belongs), "w", witness_body, piece)
                return self.iff_out(union_membership, self.pair(self.element(self.set_member(belongs)), exists), True)

            def from_first(eq, right):
                either = self.or_in(eq, self.eq(q, a if right else b), right)
                return from_piece(self.iff_out(first_membership, either, True), first, rest)

            return self.split(selected, lambda eq: from_first(eq, False), lambda tail: self.split(
                tail, lambda eq: from_first(eq, True),
                lambda pair: from_piece(self.iff_out(pair_membership, pair, True), rest, first, True)))

        # Bound the four points by the union of two pairs.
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
        self.end_record("ORSa")

        O = self.atom("O")
        X, a, m, q, w = map(self.atom, ("X", "a", "m", "q", "w"))
        labels = tuple(map(self.atom, ("ℓcar", "ℓop", "ℓadd", "ℓord")))
        values = X, m, a, O
        entries = tuple(self.ordered(label, value) for label, value in zip(labels, values, strict=True))
        structure = self.op("ordRingStr", X, a, m, O)

        self.start()
        expanded = self.definition("ordRingStr", X, a, m, O)
        comprehension = self.parts(self.tokens(expanded))[1]
        body = self.opened(comprehension, "q")
        set_entries = tuple(self.set_ordered(*self.parts(entry)) for entry in entries)
        is_set = self.use("ORSa", **dict(zip("abcd", entries)))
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

            element = self.four_cases(selected, member_of_some_set)
            return self.iff_out(belongs, self.pair(element, selected), True)

        self.gen(self.iff_in(forward, self.by_assumption(body, reverse)), "q")
        self.end_record("ORSb")

        for selected, (key, name) in enumerate((("RS1", "Car"), ("RS2", "Opr"), ("RS3", "AddOpr"), ("RS4", "OrdRel"))):
            sX, sa, sm, so = self.start(tuple(map(self.parse, SETS4)))
            value_sets = sX, sm, sa, so
            empty = self.atom("∅")
            label_values = empty, self.single(empty), self.single(self.single(empty))
            label_sets = tuple(self.replace_equal(self.sym(self.definition(label)), is_set, self.isset)
                               for label, is_set in zip(("ℓcar", "ℓop", "ℓadd", "ℓord"),
                               (self.cite(ZF[11]), self.set_single(empty), self.set_single(label_values[1]), self.set_single(label_values[2])),
                               strict=True))
            label, value, entry = labels[selected], values[selected], entries[selected]
            theorem = self.use("ORSb")
            membership = self.ui(theorem, entry)
            equalities = tuple(self.eq(entry, other) for other in entries)
            hit = self.refl(entry)
            if selected < 2:
                tail = self.disj(*equalities[2:])
                hit = self.or_in(hit, self.disj(equalities[1], tail) if selected == 0 else tail)
            else:
                hit = self.or_in(hit, equalities[5 - selected], selected == 3)
                hit = self.or_in(hit, equalities[1], True)
            if selected:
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
                        if high == 3:
                            different = self.use(("OS0a", "OS0b", "ORS0")[low])
                            clash = self.sym(clash) if selected < index else clash
                        elif high == 2:
                            different = self.use("RS0a" if low == 0 else "RS0b")
                            clash = self.sym(clash) if selected < index else clash
                        else:
                            different = self.algebra(21)
                            clash = self.sym(clash) if selected > index else clash
                        bottom = self.not_out(different, clash)
                        return self.mp(self.ax("false", {"φ": self.eq(w, value)}), bottom)
                    return self.by_assumption(equalities[index], from_equal)

                return self.four_cases(choices, compare)

            all_candidates = self.gen(self.by_assumption(
                self.conj(self.isset(w), self.member(candidate, structure)), unique), "w")
            evaluated = self.named(31, label_sets[selected], value_sets[selected], hit, all_candidates,
                                   f=structure, x=label, y=value)
            self.trans(self.definition(name, structure), evaluated)
            self.end_record("O" + key)

        with self.proving("ORS5"):
            self.join(*(self.trans(self.use("ORS" + i), self.sym(self.use("RS" + i))) for i in "132"))

    def end_record(self, key):
        name, texts, target = STATEMENTS[key]
        self.finish(name, self.parse(target), premises=tuple(map(self.parse, texts)))

    def four_cases(self, choices, branch):
        def tail(index, line):
            if index == 2:
                return self.cases(line, branch(2), branch(3))
            return self.cases(line, branch(index), self.by_assumption(
                self.parts(self.tokens(line))[1], lambda rest: tail(index + 1, rest)))
        return tail(0, choices)



    def instance(self, key, index=-1, **terms):
        replacements = {self.atom(v)[0].symbol_id: t for v, t in terms.items()}
        return [u for t in self.parse(RULES[key][1][index]) for u in replacements.get(t.symbol_id, [t])]

    def transfer(self):
        R, T, x, y, z, f, S, G = map(self.atom, "RTxyzfSG")
        use, rw = self.use, self.rw
        for index, (name, args) in enumerate((("op", (x, y)), ("add", (x, y)),
                                               ("zero", ()), ("neg", (x,))), 1):
            with self.proving(f"CT{index}") as eqs:
                self.trans(rw(self.definition(name, R, *args), *eqs), self.sym(self.definition(name, T, *args)))

        def move(line, source=R, target=T):
            # Rewrite outer operations first, so each application is an instance of CT1 or CT2.
            def applications(term):
                parts = self.parts(term)
                if self.head(term) in ("op", "add") and parts[0] == source:
                    yield term
                for child in parts:
                    yield from applications(child)

            while (term := next(applications(self.tokens(line)), None)) is not None:
                key = "CT1" if self.head(term) == "op" else "CT2"
                line = rw(line, use(key, *self.parts(term)[1:], R=source, T=target))
            return line

        with self.proving("CT5") as (car, opr, mono):
            back = self.sym(car)
            rw(use("A5"), car)
            rw(use("A6"), car, opr)

            def assoc(_, *members):
                for m in members:
                    rw(m, back)
                return move(use("A8"))

            self.law(self.instance("A9", G=T), "xyz", assoc)
            use("A9", G=T)
            u = self.op("unit", R)
            rw(use("A13"), car)

            def identity(_, member):
                rw(member, back)
                return move(self.pair(use("A14"), use("A15")))

            self.law(self.instance("A16", G=T, u=u), "x", identity)
            self.pair(use("A17", G=T, u=u), self.sym(use("A16", G=T, u=u)))

        for key in ("CT6", "CT7"):
            with self.proving(key) as (car, add, opr, given):
                back = self.sym(car)

                def law(_, *members):
                    for m in members:
                        rw(m, back)
                    return move(self.pair(use("R3"), use("R4")) if key == "CT6" else use("CR2"))

                if key == "CT6":
                    rw(use("R1"), car, add)
                    self.left(use("CT5"))
                    self.law(self.instance("R5", R=T), "xyz", law)
                    use("R5", R=T)
                else:
                    use("CT6")
                    self.law(self.instance("CR3", R=T), "xy", law)
                    use("CR3", R=T)

        with self.proving("CT8") as (car, opr, mono, invertible):
            _, unit = self.unpack(use("CT5"), 2)
            inv = self.op("inv", R, x)
            for key in ("G1", "G7"):
                rw(use(key, S=R, g=x), car)
            for key in ("G8", "G9"):
                rw(move(use(key, S=R, g=x)), unit)
            self.pair(use("G3", S=T, g=x, h=inv), self.sym(use("G5", S=T, g=x, h=inv)))

        for key, prefix in (("CT9", "DM"), ("CT10", "FD")):
            with self.proving(key) as (car, add, opr, given):
                use("CT7")
                zero, unit = use("CT3"), self.right(use("CT5"))
                rw(use(prefix + "2"), zero, unit)
                back = self.sym(car)

                def condition(_, *args):
                    for m in args[:-1]:
                        rw(m, back)
                    eq = rw(args[-1], self.sym(zero))
                    if key == "CT10":
                        use("FD3")
                        return self.left(use("CT8"))
                    rw(eq, self.sym(use("CT1")))
                    return rw(use("DM3"), zero)

                intro = "DM5" if key == "CT9" else "FD4"
                self.law(self.instance(intro, R=T, F=T), "xy" if key == "CT9" else "x", condition)
                use(intro, base=T)

        for key in ("CT11", "CT12", "CT13", "CT14"):
            with self.proving(key if key == "CT13" else key + "a") as args:
                unit = self.right(use("CT5"))


                def direction(line, source, target):
                    car, e = (args[0], unit) if source == R else (self.sym(args[0]), self.sym(unit))
                    if key == "CT13":
                        hom, bij = self.unpack(self.unfold(line), 2)
                        fact = self.iff_out(use("CT11"), hom, source == T)
                        return self.fold("IsRingIso", f, target, S, fact=self.pair(fact, rw(bij, car)))
                    dest = (target, S) if key == "CT11" else (G if key == "CT14" else S, target)
                    maps, identity, *laws = self.unpack(self.unfold(line), 3 if key == "CT14" else 4)
                    results = []
                    for law in laws:
                        def derive(_, mx, my):
                            if key == "CT11":
                                mx, my = rw(mx, self.sym(car)), rw(my, self.sym(car))
                            return move(self.apply(self.uis(law, x, y), mx, my), source, target)

                        template = self.tokens(law)
                        if key == "CT11":
                            template = [self.atom(self.head(target))[0] if t == source[0] else t for t in template]
                        results.append(self.law(template, "xy", derive))
                    return self.fold("IsMonoidHom" if key == "CT14" else "IsRingHom", f, *dest,
                                     fact=self.join(rw(maps, car), rw(identity, e), *results))

                if key == "CT13":
                    self.both(lambda h: direction(h, R, T), lambda h: direction(h, T, R))
                else:
                    direction(args[-1], R, T)
            if key != "CT13":
                with self.proving(key) as args:
                    self.left(use("CT5"))
                    for eq in args[:-1]:
                        self.sym(eq)
                    self.both(lambda h: use(key + "a"), lambda h: use(key + "a", R=T, T=R))


    def em(self, formula):
        return self.cite("排中律", props={"φ": formula})

    def by_contradiction(self, formula, derive):
        return self.mp(self.cite("二重否定除去", props={"φ": formula}), self.deny(self.neg(formula), derive))

    def ring_order(self):
        R, x, y, z = map(self.atom, "Rxyz")
        self.base = R
        zero, one, add, neg, mul = self.arithmetic()
        use, rw = self.use, self.rw
        for i in range(1, 6):
            with self.proving(f"ORG{i}") as (given, *args):
                line = self.unfold(given)
                for _ in range(i - 1):
                    line = self.right(line)
                if i < 5:
                    line = self.left(line)
                if i >= 4:
                    self.apply(self.uis(line, *(x, y, z)[:7-i]), *args)
        with self.proving("ORG6") as args:
            self.fold("IsOrderedRing", R, fact=self.join(*args))
        with self.proving("ORG7"):
            rw(use("ORG4"), use("R8", x, z), use("R8", y, z))
        with self.proving("ORG8") as (*_, lt):
            le, ne = self.unpack(self.unfold(lt), 2)
            self.strict(use("ORG4"), self.deny(self.eq(add(x, z), add(y, z)),
                                               lambda e: self.not_out(ne, use("R15"))))

        with self.proving("ORG9"):
            def reverse(h):
                return rw(use("ORG4", zero, add(y, neg(x)), x), use("R11"), use("R7", y, neg(x), x),
                          use("R14"), use("R10", y))
            self.both(lambda h: rw(use("ORG4", x, y, neg(x)), use("R13")), reverse)

        with self.proving("ORG10"):
            self.both(lambda h: rw(use("ORG4", zero, x, neg(x)), use("R11", neg(x)), use("R13")),
                      lambda h: rw(use("ORG4", neg(x), zero, x), use("R14"), use("R11")))
        with self.proving("ORGnb"):
            rw(use("ORG9", x, zero), use("R11", neg(x)))
        with self.proving("ORGna"):
            def flip(a, b, h):
                diff = self.iff_out(use("ORG9", a, b), h)
                diff = rw(diff, use("R8", b, neg(a)))
                rule = rw(use("ORG9", neg(b), neg(a)), use("R17", b))
                return self.iff_out(rule, diff, True)
            self.both(lambda h: flip(x, y, h), lambda h: rw(flip(neg(y), neg(x), h), use("R17"), use("R17", y)))
        with self.proving("ORGnc") as (*_, lt):
            def clash(le):
                self.iff_out(use("ORG10"), le, True)
                return self.not_out(use("LT3", x, zero), self.need(self.op("le", R, zero, x)))
            self.iff_out(use("LO4", neg(x), zero), self.deny(self.op("le", R, neg(x), zero), clash))

        with self.proving("ORG11") as (*_, lx, ly):
            def vanishes(eq, key, v):
                e = self.trans(self.congruence(eq, lambda t: mul(t, y) if v == y else mul(x, t)), use(key, v))
                return self.rewrite(self.sym(e), use("PS1", zero), lambda a: self.op("le", R, zero, a))

            def nonzero(nx):
                self.strict(lx, self.opposite(nx))
                def both(ny):
                    self.strict(ly, self.opposite(ny))
                    return self.weaken(use("ORG5"))
                return self.split(self.em(self.eq(y, zero)), lambda e: vanishes(e, "R19", x), both)
            self.split(self.em(self.eq(x, zero)), lambda e: vanishes(e, "R18", y), nonzero)
        with self.proving("ORG12"):
            def nonpositive(h):
                self.iff_out(use("ORGnb"), h)
                return rw(use("ORG11", neg(x), neg(x)), use("R22", x, x))
            self.split(use("LO2", zero, x), lambda h: use("ORG11", x, x), nonpositive)
        with self.proving("ORG13"):
            self.strict(rw(use("ORG12", one), use("A14", one)), use("ORG2"))
        with self.proving("ORG14") as (*_, pos, le):
            self.weaken(pos)
            self.iff_out(use("ORG9"), le)
            result = rw(use("ORG11", z, add(y, neg(x))), use("R3", z, y, neg(x)), use("R21", z, x))
            self.iff_out(use("ORG9", mul(z, x), mul(z, y)), result, True)
        with self.proving("ORG15") as (*_, lt):
            rw(use("ORG8", x, y, neg(x)), use("R13"))
            pos = rw(use("ORG5", z, add(y, neg(x))), use("R3", z, y, neg(x)), use("R21", z, x))
            a, b = mul(z, x), mul(z, y)
            rw(use("ORG8", zero, add(b, neg(a)), a), use("R11", a), use("R7", b, neg(a), a),
               use("R14", a), use("R10", b))
        with self.proving("ORGd") as (*_, eq):
            def contradiction(positive):
                a, b = (zero, y) if positive else (y, zero)
                same = rw(use("ORG15", a, b, x), eq, use("R19"))
                return self.absurd(self.not_out(use("LT1", zero), same), self.goal)
            self.split(use("LO3", y, zero), lambda h: contradiction(False),
                       lambda rest: self.split(rest, lambda h: h, lambda h: contradiction(True)))
        with self.proving("ORG16"):
            def eliminate(goal, mx, my, eq):
                left, right = self.parts(goal)
                def negative(h):
                    use("ORGnc")
                    use("R10", zero)
                    rw(use("R20"), eq, use("R16", zero, zero))
                    return self.or_in(use("ORGd", neg(x), y), left, True)
                return self.split(use("LO3", x, zero), negative, lambda rest: self.split(
                    rest, lambda e: self.or_in(e, right), lambda h: self.or_in(use("ORGd"), left, True)))
            self.law(self.instance("DM5"), "xy", eliminate)
            use("ORG2")
            use("DM5")
        with self.proving("ORG17"):
            rw(use("ORG4", zero, x, y), use("R11", y))
            use("PS2", zero, y, add(x, y))
        with self.proving("ORGq"):
            use("ORG13")
            rw(use("ORG8", zero, one, one), use("R11", one))
        with self.proving("ORG18"):
            use("ORG13")
            use("ORGq")
            use("LT2", zero, one, add(one, one))
        with self.proving("ORG19"):
            self.strict(use("ORG12"), self.opposite(use("DM4", x, x)))
        with self.proving("ORGp") as (*_, pos):
            def forward(h):
                def impossible(n):
                    self.iff_out(use("LO4", zero, x), n)
                    rw(use("ORG15", x, zero, y), use("R19", y), use("CR2", y, x))
                    return self.not_out(use("LT3", mul(x, y), zero), h)
                return self.by_contradiction(self.op("le", R, zero, x), impossible)
            self.weaken(pos)
            self.both(forward, lambda h: use("ORG11"))


    def witness(self, goal, term, fact):
        v = next(n for n in "qwhkv" if self.atom(n)[0] not in goal)
        return self.ei(fact, v, self.opened(goal, v), term)

    def ordered_fields(self):
        F, x, y = map(self.atom, "Fxy")
        self.base = F
        zero, one, add, neg, mul = self.arithmetic()
        two = add(one, one)
        inv = lambda a: self.op("inv", F, a)
        use, rw = self.use, self.rw
        for key, side in (("OF1", self.left), ("OF2", self.right)):
            with self.proving(key, "F") as (h,):
                side(self.unfold(h))
        with self.proving("OF3", "F") as args:
            self.fold("IsOrderedField", F, fact=self.pair(*args))
        with self.proving("OF4", "F") as (_, mx, pos):
            self.opposite(self.unequal(pos))
            eq = self.left(use("FD8"))
            def contradiction(le):
                rw(use("ORG14", inv(x), zero, x), eq, use("R19"))
                use("ORG13")
                return self.not_out(use("LT3", zero, one), self.need(self.op("le", F, one, zero)))
            self.iff_out(use("LO4", inv(x), zero), self.deny(self.op("le", F, inv(x), zero), contradiction))
        with self.proving("OFa", "F"):
            self.opposite(self.unequal(use("ORG18")))
            eq = rw(use("R3", x, one, one), use("A15"))
            self.chain(self.congruence(self.sym(eq), lambda t: mul(t, inv(two))),
                       use("A8", x, two, inv(two)),
                       self.congruence(self.left(use("FD8", two)), lambda t: mul(x, t)), use("A15"))
        with self.proving("OF5", "F"):
            self.opposite(self.unequal(use("ORG18")))
            use("OF4", two)
            rw(use("ORG8", x, y, x), use("R8", y, x))
            use("ORG8", x, y, y)

            def half(a, b, v):
                return rw(use("ORG15", a, b, inv(two)), use("CR2", inv(two), a),
                          use("CR2", inv(two), b), use("OFa", v))
            self.pair(half(add(x, x), add(x, y), x), half(add(x, y), add(y, y), y))
        with self.proving("OF6", "F"):
            def between(goal, mx, my, lt):
                term = mul(add(x, y), inv(two))
                self.opposite(self.unequal(use("ORG18")))
                return self.witness(goal, term, self.pair(self.mem(term), use("OF5")))
            self.law(self.instance("DN2", P=F), "xy", between)
            use("DN2")

    def absolute(self):
        R, x, y = map(self.atom, "Rxy")
        self.base = R
        zero, one, add, neg, mul = self.arithmetic()
        ab = lambda a: self.op("abs", R, a)
        use, rw = self.use, self.rw
        with self.proving("AB1") as (*_, le):
            self.iff_out(use("ORG10"), le)
            use("PS2", neg(x), zero, x)
            self.chain(self.definition("abs", R, x), use("MX6", x, neg(x)), use("MX1", neg(x), x))
        with self.proving("AB2") as (*_, le):
            self.iff_out(use("ORGnb"), le)
            use("PS2", x, zero, neg(x))
            self.trans(self.definition("abs", R, x), use("MX1", x, neg(x)))
        with self.proving("AB3"):
            rw(use("MX3", x, neg(x)), self.sym(self.definition("abs", R, x)))
        with self.proving("AB4"):
            self.split(use("LO2", zero, x), lambda h: rw(h, self.sym(use("AB1"))),
                       lambda h: rw(self.iff_out(use("ORGnb"), h), self.sym(use("AB2"))))
        with self.proving("AB6"):
            self.chain(rw(self.definition("abs", R, neg(x)), use("R17")), use("MX6", neg(x), x),
                       self.sym(self.definition("abs", R, x)))
        with self.proving("AB7"):
            a, b = self.unpack(rw(use("MX4", x, neg(x)), self.sym(self.definition("abs", R, x))), 2)
            self.pair(rw(self.iff_out(use("ORGna", neg(x), ab(x)), b), use("R17")), a)
        with self.proving("AB5"):
            def forward(eq):
                l, r = self.unpack(rw(use("AB7"), eq), 2)
                use("R10", zero)
                rw(l, use("R16", zero, zero))
                return use("PS3", x, zero)
            def reverse(eq):
                use("PS1", zero)
                return self.chain(self.congruence(eq, ab), use("AB1", zero))
            self.both(forward, reverse)
        with self.proving("ABa"):
            use("ORG11")
            self.trans(
                use("AB1", mul(x, y)), self.sym(self.trans(
                    self.congruence(use("AB1"), lambda t: mul(t, ab(y))),
                    self.congruence(use("AB1", y), lambda t: mul(x, t)))))
        for key, prev, a, b in (("ABb", "ABa", y, x), ("AB8", "ABb", x, y)):
            with self.proving(key):
                def negative(h):
                    self.iff_out(use("ORGnb", a), h)
                    fact = use(prev, neg(a), b) if a == x else use(prev, b, neg(a))
                    return rw(fact, use("R20" if a == x else "R21"), use("AB6", mul(x, y)), use("AB6", a))
                self.split(use("LO2", zero, a), lambda h: use(prev), negative)
        with self.proving("AB10"):
            def forward(h):
                lo, hi = self.unpack(use("AB7"), 2)
                self.iff_out(use("ORGna", ab(x), y), h)
                return self.pair(use("PS2", neg(y), neg(ab(x)), x), use("PS2", x, ab(x), y))
            def reverse(h):
                lo, hi = self.unpack(h, 2)
                rw(self.iff_out(use("ORGna", neg(y), x), lo), use("R17", y))
                return rw(use("MX5", x, neg(x), y), self.sym(self.definition("abs", R, x)))
            self.both(forward, reverse)
        with self.proving("AB9"):
            self.unpack(use("AB7"), 2)
            self.unpack(use("AB7", y), 2)

            def sums(a, b, c, d):
                use("ORG4", a, b, c)
                use("ORG7", c, d, b)
                return use("PS2", add(a, c), add(b, c), add(b, d))
            lo = sums(neg(ab(x)), x, neg(ab(y)), y)
            hi = sums(x, ab(x), y, ab(y))
            eq = rw(use("R3", neg(one), ab(x), ab(y)), use("R23", add(ab(x), ab(y))),
                    use("R23", ab(x)), use("R23", ab(y)))
            self.iff_out(use("AB10", add(x, y), add(ab(x), ab(y))), self.pair(rw(lo, self.sym(eq)), hi), True)
        with self.proving("AB11"):
            diff = add(x, neg(y))
            rw(use("AB9", diff, y), use("R7", x, neg(y), y), use("R14", y), use("R10"))
            rw(use("ORG4", ab(x), add(ab(diff), ab(y)), neg(ab(y))),
               use("R7", ab(diff), ab(y), neg(ab(y))), use("R13", ab(y)), use("R10", ab(diff)))


    def separation(self, bound, variable, predicate):
        ax = self.ax("ZF分出公理図式", {"φ¹": (predicate, (variable,))})
        return self.mp(self.ui(ax, bound), self.need(self.isset(bound)))

    def criterion(self, sethood, term):
        comp, = self.parts(self.tokens(sethood))
        body = self.opened(comp, "q")
        return self.comprehension("q", body, term, axiom="ZF内包項所属公理図式", sethood=sethood)

    def natural_member(self, x, r=None):
        r = r or self.base
        return self.subset_at(self.use("NI6", base=r), x, self.need(self.member(x, self.op("NatIn", r))))

    def naturals(self):
        R, S, f, x, y, u = map(self.atom, "RSfxyu")
        self.base = R
        zero, one, add, neg, mul = self.arithmetic()
        N, M = self.op("NatIn", R), self.op("NatIn", S)
        use, rw = self.use, self.rw
        with self.proving("NI1"):
            self.carrier_is_set(R)
            eq = self.definition("NatIn", R)
            body = self.opened(self.parts(self.tokens(eq))[1], "x")
            rw(self.separation(self.carrier(R), "x", self.parts(body)[1]), self.sym(eq))
        with self.proving("NI2"):
            eq = self.definition("NatIn", R)
            rule = rw(self.criterion(rw(use("NI1"), eq), x), self.sym(eq))
            self.both(lambda h: self.right(self.iff_out(rule, h)),
                      lambda h: self.iff_out(rule, self.pair(self.element(self.set_member(self.left(h))), h), True))
        for key, term in (("NI3", zero), ("NI4", add(x, one))):
            with self.proving(key) as args:
                rule = use("NI2", term)
                body = self.parts(self.parts(self.tokens(rule))[1])[1]
                if key == "NI4":
                    mx, all_sets = self.unpack(self.iff_out(use("NI2"), args[1]), 2)

                def closed(_, su, pair):
                    if key == "NI3":
                        return self.left(pair)
                    known = self.apply(self.ui(all_sets, u), su, pair)
                    return self.mp(self.ui(self.right(pair), x), known)
                self.iff_out(rule, self.pair(self.mem(term), self.law(body, "u", closed)), True)
        with self.proving("NI5") as (_, initial, step):
            use("NI1")
            section = self.separation(N, "x", self.op("φ¹", x))
            subset, = self.parts(self.tokens(section))

            def include(term, member, prop):
                return self.iff_out(self.criterion(section, term), self.join(
                    self.element(self.set_member(member)), member, prop), True)
            first = include(zero, use("NI3"), initial)
            hit = self.assume(self.member(y, subset))
            my, py = self.unpack(self.right(self.iff_out(self.criterion(section, y), hit)), 2)
            nxt = include(add(y, one), use("NI4", y), self.apply(self.ui(step, y), my, py))
            closed = self.pair(first, self.gen(self.close(hit, nxt), "y"))
            mx = self.assume(self.member(x, N))
            universal = self.right(self.iff_out(use("NI2"), mx))
            inside = self.apply(self.ui(universal, subset), section, closed)
            px = self.right(self.right(self.iff_out(self.criterion(section, x), inside)))
            self.gen(self.close(mx, px), "x")
        with self.proving("NI6"):
            mx = self.assume(self.member(x, N))
            self.subset_in(N, self.carrier(R), self.gen(self.close(mx, self.left(self.iff_out(use("NI2"), mx))), "x"))

        def induction(prop, initial, step, r=R):
            ring = self.need(self.op("IsRing", r))
            my = self.assume(self.member(y, self.op("NatIn", r)))
            py = self.assume(prop)
            proof = self.gen(self.close(my, self.close(py, step(my, py))), "y")
            return self.cite(STATEMENTS["NI5"][0], {"φ¹": (prop, ("y",))},
                             {} if r == R else {"R": r}, args=(ring, initial, proof))

        for key in ("NI7", "NI8", "NI9"):
            with self.proving(key) as args:
                if key == "NI7":
                    def step(my, h):
                        self.natural_member(y)
                        self.weaken(use("ORG13"))
                        return use("ORG17", y, one)
                    all_n = induction(self.op("le", R, zero, y), use("PS1", zero), step)
                    self.mp(self.ui(all_n, x), args[-1])
                else:
                    self.natural_member(x)

                    def step(my, h):
                        self.natural_member(y)
                        if key == "NI8":
                            return rw(use("NI4", add(x, y)), use("R7", x, y, one))
                        eq = rw(use("R3", x, y, one), use("A15"))
                        return rw(use("NI8", mul(x, y), x), self.sym(eq))
                    if key == "NI8":
                        initial = rw(args[1], self.sym(use("R10")))
                        term = add(x, y)
                    else:
                        initial = rw(use("NI3"), self.sym(use("R19")))
                        term = mul(x, y)
                    self.mp(self.ui(induction(self.member(term, N), initial, step), y), args[-1])

        image = self.op("Image", f, N)
        ev = lambda v: self.op("ev", f, v)
        maps = dict(X=self.carrier(R), Y=self.carrier(S), a=N)
        with self.proving("NIa"):
            initial = rw(use("NI3", R=S), self.sym(use("RH8")))
            def step(my, h):
                self.natural_member(y)
                eq = rw(use("RH3", y, one), use("RH2"))
                return rw(use("NI4", ev(y), R=S), self.sym(eq))
            induction(self.member(ev(y), M), initial, step)

        with self.proving("NIb"):
            use("RH1")
            def include(term, target, equality):
                rule = use("IM2", y=target, **maps)
                data = self.join(self.mem(term), self.need(self.member(term, N)), equality)
                return self.iff_out(rule, self.witness(self.parts(self.tokens(rule))[1], term, data), True)
            use("NI3")
            initial = include(zero, self.op("zero", S), use("RH8"))
            def step(my, h):
                def derive(w):
                    mx, nx, eq = self.unpack(w, 3)
                    use("NI4")
                    equality = rw(use("RH3", x, one), eq, use("RH2"))
                    return include(add(x, one), self.op("add", S, y, self.op("unit", S)), equality)
                return self.using_witness(self.iff_out(use("IM2", **maps), h), "x", derive)
            induction(self.member(y, image), initial, step, S)

        with self.proving("NI10"):
            use("RH1")
            def derive(w):
                mx, nx, eq = self.unpack(w, 3)
                return rw(self.mp(self.ui(use("NIa"), x), nx), eq)
            forward = self.by_assumption(self.member(y, image), lambda h: self.using_witness(
                self.iff_out(use("IM2", **maps), h), "x", derive))
            pointwise = self.gen(self.iff_in(forward, self.ui(use("NIb"), y)), "y")
            self.apply(self.uis(self.ax("ZF外延性公理"), image, M), use("IM1", **maps), use("NI1", R=S), pointwise)


    def bounded_above(self, subset, bound, upper):
        _, a, r = self.parts(self.tokens(upper))
        rule = self.use("UB4", P=r, A=a)
        goal = self.parts(self.parts(self.tokens(rule))[1])[1]
        return self.iff_out(rule, self.pair(subset, self.witness(goal, bound, upper)), True)

    def archimedes(self):
        R, F, x, y, n = map(self.atom, "RFxyn")
        use, rw = self.use, self.rw
        for key, side in (("AR1", self.left), ("AR2", self.right)):
            with self.proving(key) as (h,):
                side(self.unfold(h))
        with self.proving("AR3") as args:
            self.fold("IsArchimedean", R, fact=self.pair(*args))
        with self.proving("CF1", "F") as (h,):
            self.unfold(h)
        with self.proving("CF2", "F") as args:
            self.fold("IsCompleteOrderedField", F, fact=self.pair(*args))
        with self.proving("AR4"):
            N = self.op("NatIn", R)
            def impossible(no):
                nx = self.assume(self.member(n, N))
                self.natural_member(n)
                def greater(h):
                    lt = self.iff_out(use("LO4", n, x), h)
                    return self.not_out(no, self.witness(self.goal, n, self.pair(nx, lt)))
                le = self.by_contradiction(self.op("le", R, n, x), greater)
                self.gen(self.close(nx, le), "n")
                return self.not_out(use("AR2"), self.bounded_above(use("NI6"), x, use("UB3", u=x, A=N)))
            self.by_contradiction(self.goal, impossible)

        self.base = F
        zero, one, add, neg, mul = self.arithmetic()
        inv = lambda a: self.op("inv", F, a)
        N = self.op("NatIn", F)
        with self.proving("AR5", "F"):
            self.unpack(use("CF1", F=F), 2)
            s = self.op("sup", F, N)
            def impossible(h):
                self.ei(use("NI3"), "x", self.member(x, N), zero)
                use("LUB1", A=N)
                use("SP1", A=N, s=s)
                use("UB1", A=N, u=s)
                use("ORG13")
                rw(use("ORG8", zero, one, neg(one)), use("R11", neg(one)), use("R13", one))
                rw(use("ORG8", neg(one), zero, s), use("R8", neg(one), s), use("R11", s))
                exists = use("SP7", add(s, neg(one)), A=N, s=s)
                def contradiction(w):
                    self.unpack(w, 2)
                    self.natural_member(n)
                    use("NI4", n)
                    rw(use("ORG8", add(s, neg(one)), n, one), use("R7", s, neg(one), one),
                       use("R14", one), use("R10", s))
                    return self.not_out(use("LT3", s, add(n, one)), use("UB2", u=s, A=N, a=add(n, one)))
                return self.using_witness(exists, "n", contradiction)
            self.deny(self.op("IsBoundedAbove", N, F), impossible)
            use("AR3")

        for key in ("AR6", "AR7"):
            with self.proving(key, "F") as (*_, pos):
                use("AR1")
                use("OF3")
                self.opposite(self.unequal(pos))
                target = inv(x) if key == "AR6" else mul(y, inv(x))
                exists = use("AR4", target)
                def derive(h):
                    mn, lt = self.unpack(h, 2)
                    self.natural_member(n)
                    if key == "AR6":
                        use("OF4")
                        positive = use("LT2", zero, inv(x), n)
                        self.opposite(self.unequal(positive))
                        use("OF4", n)
                        rw(use("ORG15", inv(x), n, x), self.left(use("FD8")))
                        small = rw(use("ORG15", one, mul(x, n), inv(n)), use("A15", inv(n)),
                                   use("CR2", inv(n), mul(x, n)), use("A8", x, n, inv(n)),
                                   self.left(use("FD8", n)), use("A15"))
                        result = self.join(mn, positive, small)
                    else:
                        large = rw(use("ORG15", target, n, x), use("CR2", x, target),
                                   use("A8", y, inv(x), x), self.right(use("FD8")), use("A15", y),
                                   use("CR2", x, n))
                        result = self.pair(mn, large)
                    return self.witness(self.goal, n, result)
                self.using_witness(exists, "n", derive)


    def square_root(self):
        F, x, s, t = map(self.atom, "Fxst")
        self.base = F
        zero, one, add, neg, mul = self.arithmetic()
        two, cut = add(one, one), self.parse(ROOT_CUT)
        use, rw = self.use, self.rw
        with self.proving("SQset", "F"):
            self.carrier_is_set(F)
            self.separation(self.carrier(F), "x", self.op("lt", F, mul(x, x), two))
        with self.proving("SQmem", "F"):
            rule = self.criterion(use("SQset"), x)
            self.both(lambda h: self.right(self.iff_out(rule, h)),
                      lambda h: self.iff_out(rule, self.pair(self.element(self.set_member(self.left(h))), h), True))
        with self.proving("SQub", "F"):
            hit = self.assume(self.member(x, cut))
            mx, small = self.unpack(self.iff_out(use("SQmem"), hit), 2)
            def impossible(no):
                self.iff_out(use("LO4", x, s), no)
                use("LT2", zero, s, x)
                use("ORG15", s, x, s)
                rw(use("ORG15", s, x, x), use("CR2", x, s))
                use("LT2", mul(s, s), mul(s, x), mul(x, x))
                use("LT4", two, mul(s, s), mul(x, x))
                return self.not_out(use("LT3", two, mul(x, x)), self.weaken(small))
            le = self.by_contradiction(self.op("le", F, x, s), impossible)
            self.gen(self.close(hit, le), "x")
            use("UB3", u=s, A=cut)

        # t = (2s + 2)/(s + 2). Keep its defining equation free of division.
        den, num = add(s, two), add(mul(two, s), two)
        inv = self.op("inv", F, den)
        with self.proving("SQa", "F"):
            use("ORG18")
            use("ORG5", two, s)
            for term in (s, mul(two, s)):
                rw(use("ORG8", zero, term, two), use("R11", two))
                use("LT2", zero, two, add(term, two))
            self.opposite(self.unequal(use("LT2", zero, two, den)))
            use("OF4", den)
            pos = use("ORG5", num, inv)
            eq = rw(use("A8", num, inv, den), self.right(use("FD8", den)), use("A15", num))
            use("ORGq")
            rw(use("ORG15", one, two, two), use("A15", two))
            rw(use("ORG8", two, mul(two, two), mul(two, s)), use("R8", two, mul(two, s)),
               use("R8", mul(two, two), mul(two, s)), self.sym(use("R3", two, s, two)))
            upper = rw(use("ORG15", num, mul(two, den), inv), use("CR2", inv, num),
                       use("CR2", inv, mul(two, den)), use("A8", two, den, inv),
                       self.left(use("FD8", den)), use("A15", two))
            self.witness(self.goal, mul(num, inv), self.join(self.mem(mul(num, inv)), pos, upper, eq))

        with self.proving("SQb", "F") as (*_, step):
            # (2-t)s = 2t-2, (2-t)t = 2t-t². Compare by multiplying by 2-t.
            ts, tt, dt = mul(t, s), mul(t, t), mul(two, t)
            factor = add(two, neg(t))
            rw(use("ORG8", t, two, neg(t)), use("R13", t))
            eq = rw(step, use("R3", t, s, two), use("CR2", t, two), use("R8", ts, dt))
            eq = rw(self.congruence(eq, lambda a: add(a, neg(ts))), use("R7", dt, ts, neg(ts)),
                    use("R13", ts), use("R10", dt), use("R8", mul(two, s), two),
                    use("R7", two, mul(two, s), neg(ts)))
            left = rw(use("R4", two, neg(t), s), use("R20", t, s))
            right = rw(use("R4", two, neg(t), t), use("R20", t, t))
            eq = rw(eq, self.sym(left))

            def compare(a, b):
                lt = self.assume(self.op("lt", F, a, b))
                p, q = mul(factor, a), mul(factor, b)
                use("ORG15", a, b, factor)
                rw(use("ORG8", p, q, tt), right, use("R7", dt, neg(tt), tt),
                            use("R14", tt), use("R10", dt), eq, use("R8", mul(factor, s), tt))
                u, v = (tt, two) if a == s else (two, tt)
                c = mul(factor, s)
                result = rw(use("ORG8", add(u, c), add(v, c), neg(c)),
                            use("R7", u, c, neg(c)), use("R7", v, c, neg(c)), use("R13", c),
                            use("R10", u), use("R10", v))
                return self.close(lt, result)
            self.pair(compare(s, t), compare(t, s))

        with self.proving("SQc", "F"):
            sup = self.op("sup", F, cut)
            use("ORG18")
            use("ORGq")
            rw(use("ORG15", one, two, two), use("A15", two))
            self.weaken(self.need(self.op("lt", F, two, mul(two, two))))
            upper = use("SQub", s=two)
            hit = self.assume(self.member(x, cut))
            member = self.left(self.iff_out(use("SQmem"), hit))
            sub = self.subset_in(cut, self.carrier(F), self.gen(self.close(hit, member), "x"))
            self.bounded_above(sub, two, upper)
            small = self.rewrite(self.sym(use("A14", one)), use("ORGq"), lambda a: self.op("lt", F, a, two))
            inside = self.iff_out(use("SQmem", one), self.pair(self.mem(one), small), True)
            self.ei(inside, "x", self.member(x, cut), one)
            least = use("LUB1", A=cut)
            use("SP1", s=sup, A=cut)
            ms = use("UB1", u=sup, A=cut)
            use("UB2", u=sup, A=cut, a=one)
            use("ORG13")
            self.witness(self.goal, sup, self.join(ms, use("LT5", zero, one, sup), least))
        with self.proving("SQeq", "F"):
            up, down = self.unpack(use("SQb"), 2)
            def below(lt):
                self.iff_out(use("SQmem", t), self.pair(self.mem(t), self.mp(up, lt)), True)
                use("SP1", s=s, A=cut)
                return self.absurd(self.not_out(use("LT3", s, t), use("UB2", u=s, A=cut, a=t)), self.goal)
            def above(lt):
                self.weaken(self.mp(down, lt))
                use("SQub", s=t)
                return self.absurd(self.not_out(use("LT3", t, s), use("SP2", s=s, A=cut, u=t)), self.goal)
            self.split(use("LO3", s, t), below, lambda rest: self.split(rest, lambda e: e, above))
        with self.proving("SQ1", "F"):
            self.unpack(use("CF1"), 2)
            def root(h):
                ms, pos, least = self.unpack(h, 3)
                def solve(w):
                    self.unpack(w, 4)
                    eq = use("SQeq")
                    step = self.need(self.eq(mul(t, den), num))
                    rw(step, self.sym(eq), use("R3", s, s, two), use("CR2", s, two),
                              use("R8", mul(two, s), two))
                    return use("R15", mul(s, s), two, mul(two, s))
                result = self.using_witness(use("SQa"), "t", solve)
                return self.witness(self.goal, s, self.join(ms, pos, result))
            self.using_witness(use("SQc"), "s", root)


    def introduce(self, goal, terms, fact):
        if not terms:
            return fact
        v = next(n for n in "qwhkvrd" if self.atom(n)[0] not in goal)
        body = self.opened(goal, v)
        inside = [t for u in body for t in (terms[0] if u == self.atom(v)[0] else [u])]
        return self.ei(self.introduce(inside, terms[1:], fact), v, body, terms[0])

    def witnesses(self, line, names, derive):
        if not names:
            return derive(line)
        return self.using_witness(line, names[0], lambda w: self.witnesses(w, names[1:], derive))

    def cls(self, a, s):
        rel = self.parse("LocRel(R, NonZero(R))")
        return self.op("EqClass", rel, self.ordered(a, s))

    def nonzero(self, term):
        member = self.need(self.member(term, self.parse("NonZero(R)")))
        return self.unpack(self.iff_out(self.use("NZ2", term), member), 2)

    def fractions(self):
        self.fraction_sets()
        self.scale()
        self.representatives()
        self.common()
        self.linear()
        self.fraction_field()

    def fraction_sets(self):
        R, a, s, b, t, q = map(self.atom, "Rasbtq")
        frac, rel, field, nz = map(self.parse, ("Frac(R)", "FracOrd(R)", "ordFrac(R)", "NonZero(R)"))
        C = self.carrier(frac)
        use, rw = self.use, self.rw
        with self.proving("FOclass") as (_, ma, ms):
            term = self.cls(a, s)
            use("NZ3")
            rule = rw(use("LR7", z=term, S=nz), self.sym(self.definition("Frac", R)))
            exists = self.introduce(self.parts(self.tokens(rule))[1], (a, s), self.join(ma, ms, self.refl(term)))
            self.iff_out(rule, exists, True)
        with self.proving("FObound") as (_, exists):
            def coordinates(h):
                *_, eq = self.unpack(h, 6)
                pair = self.pair_in_square(self.carrier_is_set(frac), C, use("FOclass"),
                                           use("FOclass", a=b, s=t), self.cls(a, s), self.cls(b, t))
                return rw(pair, self.sym(eq))
            self.witnesses(exists, "asbt", coordinates)

        with self.proving("FOset"):
            eq = self.definition("FracOrd", R)
            pred = self.opened(self.parts(self.tokens(eq))[1], "q")
            square = self.square(C)
            sc = self.carrier_is_set(frac)
            self.named(9, sc, sc, X=C, Y=C)
            restricted = self.conj(self.member(q, square), pred)
            same = self.both(lambda h: self.pair(use("FObound"), h), self.right, self.iff(pred, restricted))
            ext = self.ax("ZF内包項外延性公理図式", {"φ¹": (pred, ("q",)), "ψ¹": (restricted, ("q",))})
            equality = self.mp(ext, self.gen(same, "q"))
            rw(self.separation(square, "q", pred), self.sym(equality), self.sym(eq))
        with self.proving("FOraw"):
            eq = self.definition("FracOrd", R)
            rule = rw(self.criterion(rw(use("FOset"), eq), q), self.sym(eq))
            self.both(lambda h: self.right(self.iff_out(rule, h)), lambda h: self.iff_out(
                rule, self.pair(self.element(self.set_member(use("FObound"))), h), True))
        with self.proving("FOrel"):
            hit = self.assume(self.member(q, rel))
            self.iff_out(use("FOraw"), hit)
            sub = self.subset_in(rel, self.square(C), self.gen(self.close(hit, use("FObound")), "q"))
            self.fold("IsRelation", rel, C, C, fact=self.pair(use("FOset"), sub))

        for key in ("FO3", "FO4"):
            with self.proving(key):
                # All three projections are evaluations, hence sets even before FR1.
                self.carrier_is_set(frac)
                for name, label in (("AddOpr", "ℓadd"), ("Opr", "ℓop")):
                    rw(self.named(33, f=frac, x=self.atom(label)), self.sym(self.definition(name, frac)))
                use("FOset")
                terms = dict(X=C, m=self.op("Opr", frac), a=self.op("AddOpr", frac), O=rel)
                facts = [use("ORS" + i, **terms) for i in ("132" if key == "FO3" else "4")]
                rw(self.join(*facts), self.sym(self.definition("ordFrac", R)))
        with self.proving("FO5"):
            for e in self.unpack(use("FO3"), 3):
                self.sym(e)
            use("FR1")
            use("CT10", R=frac, T=field)

    def scale(self):
        a, s, b, t, e, h = map(self.atom, "asbteh")
        use, rw = self.use, self.rw
        self.base = self.atom("R")
        zero, one, add, neg, mul = self.arithmetic()
        with self.proving("FOswap"):
            self.chain(use("A8"), self.congruence(use("CR2", self.atom("y"), self.atom("z")),
                                                  lambda u: mul(self.atom("x"), u)),
                       self.sym(use("A8", *map(self.atom, "xzy"))))

        # Scaling either representative by h multiplies the signed difference by h².
        for side in ("L", "R"):
            with self.proving("FOscale" + side):
                for term in (s, t, h):
                    self.nonzero(term)
                use("CRm")
                use("ORG19", h)
                bs, at, st = mul(b, s), mul(a, t), mul(s, t)
                diff = add(bs, neg(at))
                rule = use("ORGp", mul(diff, st), mul(h, h))
                rule = rw(rule, use("CM4", diff, st, h, h), use("R4", bs, neg(at), h), use("R20", at, h))
                if side == "L":
                    rw(rule, use("A8", b, s, h), use("FOswap", a, t, h), use("FOswap", s, t, h))
                else:
                    rw(rule, use("FOswap", b, s, h), use("A8", a, t, h), use("A8", s, t, h))

        for key, side, term, den in (("FO2a", "L", a, s), ("FO2b", "R", b, t)):
            with self.proving(key) as (*_, eq):
                for v in (den, h):
                    self.nonzero(v)
                first = rw(use("FOscale" + side), eq, use("CR2", den, h))
                args = dict(a=e, s=h) if side == "L" else dict(b=e, t=h)
                second = use("FOscale" + side, h=den, **args)
                self.both(lambda l: self.iff_out(second, self.iff_out(first, l, True)),
                          lambda l: self.iff_out(first, self.iff_out(second, l, True)))


    def positive_nz(self, x):
        positive = self.need(self.op("lt", self.base, self.op("zero", self.base), x))
        return self.iff_out(self.use("NZ2", x), self.pair(self.mem(x), self.opposite(self.unequal(positive))), True)

    def representatives(self):
        a, s, b, t, c, u, d, v, z = map(self.atom, "asbtcudvz")
        K, frac, nz = map(self.parse, ("ordFrac(R)", "Frac(R)", "NonZero(R)"))
        use, rw, cls = self.use, self.rw, self.cls
        self.base = R = self.atom("R")
        zero, one, add, neg, mul = self.arithmetic()
        pair = self.ordered(cls(a, s), cls(b, t))
        with self.proving("FOpair") as (*_, eq):
            # Each class belongs to the quotient. Do not infer sethood from the pair alone.
            terms = (cls(a, s), cls(b, t), cls(c, u), cls(d, v))
            sets = [self.set_member(use("FOclass", a=i, s=j)) for i, j in ((a, s), (b, t), (c, u), (d, v))]
            match = self.cite(ZF[10], terms=dict(zip("abcd", terms)), args=(*sets, eq))
            self.pair(self.iff_out(use("FR2", b=c, t=u), self.left(match)),
                      self.iff_out(use("FR2", a=b, s=t, b=d, t=v), self.right(match)))

        with self.proving("FO1") as (_, *args):
            rule = use("FOraw", q=pair)
            def compare(h):
                *_, le, eq = self.unpack(h, 6)
                self.unpack(use("FOpair"), 2)
                second = use("FO2b", a=c, s=u, e=d, h=v)
                return self.iff_out(use("FO2a", e=c, h=u), self.iff_out(second, le, True), True)
            def reverse(le):
                exists = self.introduce(self.parts(self.tokens(rule))[1], (a, s, b, t),
                                        self.join(*args, le, self.refl(pair)))
                return self.iff_out(rule, exists, True)
            self.both(lambda h: self.witnesses(self.iff_out(rule, h), "cudv", compare), reverse)
        with self.proving("FOle"):
            rule = rw(self.definition("le", K, cls(a, s), cls(b, t)), use("FO4"))
            self.iff_chain(rule, use("FO1"))
        with self.proving("FO11") as (_, member):
            use("NZ3")
            mz = rw(member, self.left(use("FO3")), self.definition("Frac", R))
            exists = self.iff_out(use("LR7", S=nz), mz)
            def normalize(w):
                ma, ms, eq = self.unpack(w, 3)
                car, ne = self.nonzero(s)
                def positive(h):
                    return self.introduce(self.goal, (a, s), self.join(ma, car, h, eq))
                def negative(h):
                    pos = use("ORGnc", s)
                    self.positive_nz(neg(s))
                    same = self.trans(use("R21", a, s), self.sym(use("R20", a, s)))
                    equal = self.iff_out(use("FR2", b=neg(a), t=neg(s)), same, True)
                    return self.introduce(self.goal, (neg(a), neg(s)), self.join(
                        self.mem(neg(a)), self.mem(neg(s)), pos, self.trans(eq, equal)))
                return self.split(use("LO3", s, zero), negative, lambda tail: self.split(
                    tail, lambda e: self.absurd(self.not_out(ne, e), self.goal), positive))
            self.witnesses(exists, "as", normalize)
        with self.proving("FO12"):
            for term in (s, t):
                self.positive_nz(term)
            use("ORG5", s, t)
            at, bs = mul(a, t), mul(b, s)
            sign = use("ORGp", add(bs, neg(at)), mul(s, t))
            diff = use("ORG9", at, bs)
            rule = use("FOle")
            self.both(lambda h: self.iff_out(diff, self.iff_out(sign, self.iff_out(rule, h)), True),
                      lambda h: self.iff_out(rule, self.iff_out(sign, self.iff_out(diff, h), True), True))

    def iff_chain(self, first, second):
        self.both(lambda h: self.iff_out(second, self.iff_out(first, h)),
                  lambda h: self.iff_out(first, self.iff_out(second, h, True), True))

    def common(self):
        R, x, y, z, a, b, c, s, t = map(self.atom, "Rxyzabcst")
        self.base = R
        zero, one, add, neg, mul = self.arithmetic()
        K, frac, nz = map(self.parse, ("ordFrac(R)", "Frac(R)", "NonZero(R)"))
        use, rw, cls = self.use, self.rw, self.cls
        with self.proving("FOmem"):
            self.positive_nz(s)
            rw(use("FOclass"), self.sym(self.left(use("FO3"))))
        with self.proving("FOextend"):
            self.positive_nz(s)
            use("ORG5", s, t)
            self.positive_nz(mul(s, t))
            eq = self.trans(self.sym(use("A8", a, s, t)), use("FOswap", a, s, t))
            self.iff_out(use("FR2", b=mul(a, t), t=mul(s, t)), eq, True)
        with self.proving("FOcmp"):
            rule = rw(use("FO12", t=s), use("CR2", a, s), use("CR2", b, s))
            def forward(h):
                scaled = self.iff_out(rule, h)
                def impossible(no):
                    self.iff_out(use("LO4", a, b), no)
                    use("ORG15", b, a, s)
                    return self.not_out(use("LT3", mul(s, b), mul(s, a)), scaled)
                return self.by_contradiction(self.op("le", R, a, b), impossible)
            self.both(forward, lambda h: self.iff_out(rule, use("ORG14", a, b, s), True))

        for key in ("FOtwo", "FOthree"):
            with self.proving(key):
                def first(h):
                    components = self.unpack(h, 4 if key == "FOtwo" else 6)
                    def second(w):
                        *_, last = self.unpack(w, 4)
                        terms = (a,) if key == "FOtwo" else (a, b)
                        same = components[-len(terms):]
                        expanded = [self.trans(old, use("FOextend", a=i)) for i, old in zip(terms, same, strict=True)]
                        final = rw(use("FOextend", a=c, s=t, t=s), use("CR2", t, s))
                        nums = [mul(i, t) for i in terms] + [mul(c, s)]
                        den = mul(s, t)
                        data = self.join(*map(self.mem, nums), self.mem(den), use("ORG5", s, t),
                                         *expanded, self.trans(last, final))
                        return self.introduce(self.goal, [*nums, den], data)
                    return self.witnesses(use("FO11", z=y if key == "FOtwo" else z), "ct", second)
                if key == "FOtwo":
                    self.witnesses(use("FO11", z=x), "as", first)
                else:
                    self.witnesses(use("FOtwo"), "abs", first)

        for key, transfer, law in (("FOsum", "CT2", "LR9"), ("FOmul", "CT1", "LR10")):
            with self.proving(key):
                for term in (s, t):
                    self.positive_nz(term)
                use("NZ3")
                self.unpack(use("FO3"), 3)
                self.trans(use(transfer, cls(a, s), cls(b, t), R=K, T=frac),
                           rw(use(law, S=nz), self.sym(self.definition("Frac", R))))
        with self.proving("FOzero"):
            use("NZ3")
            use("ORG13")
            self.unpack(use("FO3"), 3)
            eq = rw(use("LR12a", S=nz), self.sym(self.definition("Frac", R)))
            extend = rw(use("FOextend", a=zero, s=one, t=s), use("R18", s), use("A14", s))
            self.chain(use("CT3", R=K, T=frac), eq, extend)


    def linear(self):
        R, x, y, z, a, b, c, s = map(self.atom, "Rxyzabcs")
        self.base = R
        zero, one, add, neg, mul = self.arithmetic()
        K = self.parse("ordFrac(R)")
        C, rel = self.carrier(K), self.op("OrdRel", K)
        use, rw, cls = self.use, self.rw, self.cls
        with self.proving("FOa"):
            def reflexive(w):
                *_, eq = self.unpack(w, 4)
                return rw(self.iff_out(use("FOcmp", b=a), use("PS1", a), True), self.sym(eq))
            self.witnesses(use("FO11", z=x), "as", reflexive)
        for key in ("FOc", "FOd"):
            with self.proving(key) as args:
                def compare(h):
                    *_, ex, ey = self.unpack(h, 6)
                    ab, ba = use("FOcmp"), use("FOcmp", a=b, b=a)
                    if key == "FOc":
                        self.iff_out(ab, rw(args[-2], ex, ey))
                        self.iff_out(ba, rw(args[-1], ex, ey))
                        return self.chain(ex, self.congruence(use("PS3", a, b), lambda i: cls(i, s)), self.sym(ey))
                    left, right = self.parts(self.goal)
                    return self.split(use("LO2", a, b), lambda h: self.or_in(
                        rw(self.iff_out(ab, h, True), self.sym(ex), self.sym(ey)), right), lambda h: self.or_in(
                        rw(self.iff_out(ba, h, True), self.sym(ex), self.sym(ey)), left, True))
                self.witnesses(use("FOtwo"), "abs", compare)
        for key in ("FOb", "FOadd"):
            with self.proving(key) as args:
                def compare(h):
                    *_, ex, ey, ez = self.unpack(h, 8)
                    self.iff_out(use("FOcmp"), rw(args[4], ex, ey))
                    if key == "FOb":
                        self.iff_out(use("FOcmp", a=b, b=c), rw(args[5], ey, ez))
                        result = self.iff_out(use("FOcmp", b=c), use("PS2", a, b, c), True)
                        return rw(result, self.sym(ex), self.sym(ez))
                    use("ORG5", s, s)
                    rw(use("ORG14", a, b, s), use("CR2", s, a), use("CR2", s, b))
                    le = use("ORG4", mul(a, s), mul(b, s), mul(c, s))
                    num = lambda v: add(mul(v, s), mul(c, s))
                    result = self.iff_out(use("FOcmp", a=num(a), b=num(b), s=mul(s, s)), le, True)
                    return rw(result, self.sym(use("FOsum", b=c, t=s)), self.sym(use("FOsum", a=b, b=c, t=s)),
                              self.sym(ex), self.sym(ey), self.sym(ez))
                self.witnesses(use("FOthree"), "abcs", compare)

        with self.proving("FO6"):
            terms = dict(X=C, R=rel)
            rw(use("FOrel"), self.sym(use("FO4")), self.sym(self.left(use("FO3"))))
            self.carrier_is_set(K)

            def law(rule, index, variables, key):
                def derive(goal, *args):
                    for edge in args[len(variables):]:
                        self.fold("le", K, *self.parts(self.parts(self.tokens(edge))[0]), fact=edge)
                    fact = use(key)
                    if key == "FOc":
                        return fact
                    if key == "FOd":
                        p, q = self.parts(goal)
                        return self.split(fact, lambda l: self.or_in(self.unfold(l), q),
                                          lambda r: self.or_in(self.unfold(r), p, True))
                    return self.unfold(fact)
                self.law(self.instance(rule, index, **terms), variables, derive)
            law("OR5", -2, "x", "FOa")
            law("OR5", -1, "xyz", "FOb")
            use("OR5", **terms)
            law("OR8", -1, "xy", "FOc")
            use("OR8", **terms)
            law("OR11", -1, "xy", "FOd")
            self.fold("IsLinearOrder", K, fact=use("OR11", **terms))

    def fraction_field(self):
        R, x, y, z, a, b, s = map(self.atom, "Rxyzabs")
        self.base = R
        zero, one, add, neg, mul = self.arithmetic()
        K, frac, nz, f = map(self.parse, ("ordFrac(R)", "Frac(R)", "NonZero(R)", "LocMap(R, NonZero(R))"))
        use, rw, cls = self.use, self.rw, self.cls
        with self.proving("FOpos"):
            use("FO6")
            use("FOmem")
            use("FO5")
            le = rw(use("FOcmp", b=zero), self.sym(use("FOzero")))
            left = use("LO4", cls(a, s), self.op("zero", K), P=K)
            right = use("LO4", a, zero)
            def convert(h, source, target, reverse):
                no = self.iff_out(source, h, True)
                other = self.parts(self.parts(self.tokens(target))[0])[0]
                return self.iff_out(target, self.deny(other, lambda l: self.not_out(no, self.iff_out(le, l, reverse))))
            self.both(lambda h: convert(h, left, right, True), lambda h: convert(h, right, left, False))
        with self.proving("FOe") as (*_, px, py):
            def derive(w):
                *_, ex, ey = self.unpack(w, 6)
                self.iff_out(use("FOpos"), rw(px, ex))
                self.iff_out(use("FOpos", a=b), rw(py, ey))
                use("ORG5", s, s)
                pos = self.iff_out(use("FOpos", a=mul(a, b), s=mul(s, s)), use("ORG5", a, b), True)
                return rw(pos, self.sym(use("FOmul", t=s)), self.sym(ex), self.sym(ey))
            self.witnesses(use("FOtwo"), "abs", derive)
        with self.proving("FO8"):
            use("FO5")
            use("FD1", F=K)
            use("FD2", F=K)
            use("FO6")
            self.law(self.instance("ORG6", -2, R=K), "xyz", lambda *_: use("FOadd"))
            self.law(self.instance("ORG6", R=K), "xy", lambda *_: use("FOe"))
            use("ORG6", R=K)
            use("OF3", F=K)
        with self.proving("FO7"):
            use("FO8")
            car = self.left(use("FO3"))
            for i, j in ((a, s), (b, self.atom("t"))):
                rw(use("FOclass", a=i, s=j), self.sym(car))
            use("ORG9", cls(a, s), cls(b, self.atom("t")), R=K)
        with self.proving("FO9"):
            use("NZ3")
            use("ORG13")
            rule = use("FO12", a=x, b=y, s=one, t=one)
            result = rw(rule, use("A15"), use("A15", y), self.sym(use("LR14", x, S=nz)),
                        self.sym(use("LR14", y, S=nz)))
            self.both(lambda h: self.iff_out(result, h, True), lambda h: self.iff_out(result, h))
        with self.proving("FO10"):
            car, add_op, op = (self.sym(e) for e in self.unpack(use("FO3"), 3))
            use("FR1")
            hom = self.iff_out(use("CT12", f=f, S=R, R=frac, T=K), use("FR3a"))
            self.pair(hom, rw(use("FR3b"), car))
        with self.proving("FO13"):
            use("FO5")
            self.left(use("FO10"))
            self.sym(use("NI10", S=K, f=f))

    def iff_trans(self, first, second):
        a, _ = self.parts(self.tokens(first))
        _, c = self.parts(self.tokens(second))
        return self.iff_in(
            self.by_assumption(a, lambda h: self.iff_out(second, self.iff_out(first, h))),
            self.by_assumption(c, lambda h: self.iff_out(first, self.iff_out(second, h, True), True)),
        )

    def ring_iso_rule(self, key, *args, **terms):
        return self.cite(public_quotient_rings_data.STATEMENTS[key][0], args=args, terms=terms)

    def map_value_member(self, mapping, element, domain, codomain, graph):
        value = self.cite("写像:値の所属", terms={"X": domain, "Y": codomain, "f": graph, "x": element},
                          args=(self.need(self.isset(domain)), self.need(self.isset(codomain)),
                                mapping, self.need(self.member(element, domain))))
        return self.left(value)

    def ring_isomorphisms(self):
        """The converse of a ring isomorphism, obtained as a condition graph."""
        R, S, f, x, y, z, v = map(self.atom, "RSfxyzv")
        self.base = R
        use, rw = self.use, self.rw
        cr, cs = self.carrier(R), self.carrier(S)
        maps = dict(X=cr, Y=cs)
        graph = self.parse(INVERSE)
        ev = lambda g, a: self.op("ev", g, a)
        inverse = lambda a: ev(graph, a)
        condition = {"φ²": (self.eq(ev(f, y), self.atom("c")), ("c", "y"))}
        converse_sets = {"X": cs, "Y": cr}

        def graph_value(point, value, total, point_in, value_in, equation):
            return self.cite("写像:条件で作った写像の値", condition,
                             {**converse_sets, "x": point, "y": value},
                             args=(self.need(self.isset(cs)), self.need(self.isset(cr)), total,
                                   point_in, value_in, equation))

        with self.proving("RIV0") as (_, __, iso):
            self.ring_iso_rule("RI2", iso)
            use("BJ1", **maps)
            use("BJ2", **maps)

            def unique(_, member):
                exists = use("SJ2", y=x, **maps)
                predicate = lambda t: self.conj(self.member(t, cr), self.eq(ev(f, t), x))
                first, second = self.assume(predicate(y)), self.assume(predicate(z))
                self.left(first)
                self.left(second)
                self.trans(self.right(first), self.sym(self.right(second)))
                same = use("IJ2", x=y, y=z, **maps)
                only = self.gen(self.gen(self.close(first, self.close(second, same)), "z"), "y")
                return self.cite("一意存在:存在と一意性から", {"φ¹": (predicate(v), ("v",))},
                                 args=(exists, only))
            self.law(self.parse(INVERSE_TOTAL), "x", unique)

        with self.proving("RIV1"):
            total = use("RIV0")
            self.cite("写像:条件による構成", condition, converse_sets,
                      args=(self.need(self.isset(cs)), self.need(self.isset(cr)), total))

        with self.proving("RIV2") as (_, __, iso):
            total = use("RIV0")
            self.ring_iso_rule("RI2", iso)
            use("BJ2", **maps)

            def right_inverse(_, member):
                def at(witness):
                    member_x, equal = self.left(witness), self.right(witness)
                    value = graph_value(y, x, total, member, member_x, equal)
                    return self.trans(self.congruence(value, lambda t: ev(f, t)), equal)
                return self.using_witness(use("SJ2", **maps), "x", at)
            self.law(self.parse(RIGHT_INVERSE), "y", right_inverse)

        with self.proving("RIV3") as (_, __, iso):
            total = use("RIV0")
            self.ring_iso_rule("RI1", iso)

            def left_inverse(_, member):
                image = use("RH6", x)
                return graph_value(ev(f, x), x, total, image, member, self.refl(ev(f, x)))
            self.law(self.parse(LEFT_INVERSE), "x", left_inverse)

        with self.proving("RIV4") as (_, __, iso):
            mapping, right, left = use("RIV1"), use("RIV2"), use("RIV3")
            self.ring_iso_rule("RI1", iso)
            unit = self.op("unit", R)
            unit_member = self.need(self.member(unit, cr))
            rw(self.mp(self.ui(left, unit), unit_member), use("RH2"))

            def preserves(operation, closure, law):
                def derive(_, mx, my):
                    a, b = inverse(x), inverse(y)
                    self.map_value_member(mapping, x, cs, cr, graph)
                    self.map_value_member(mapping, y, cs, cr, graph)
                    fx = self.mp(self.ui(right, x), mx)
                    fy = self.mp(self.ui(right, y), my)
                    combined = self.op(operation, R, a, b)
                    member = use(closure, a, b)
                    image = rw(use(law, a, b), fx, fy)
                    return rw(self.mp(self.ui(left, combined), member), image)
                return derive

            self.law(self.instance("RH5", 2, f=graph, R=S, S=R), "xy", preserves("add", "R6", "RH3"))
            self.law(self.instance("RH5", 3, f=graph, R=S, S=R), "xy", preserves("op", "A7", "RH4"))
            use("RH5", f=graph, R=S, S=R)

        with self.proving("RIV5") as (_, __, iso):
            mapping, hom = use("RIV1"), use("RIV4")
            right, left = use("RIV2"), use("RIV3")
            self.ring_iso_rule("RI1", iso)
            converse = dict(f=graph, X=cs, Y=cr)

            def injective(_, mx, my, equal):
                fx = self.mp(self.ui(right, x), mx)
                fy = self.mp(self.ui(right, y), my)
                return self.chain(self.sym(fx), self.congruence(equal, lambda t: ev(f, t)), fy)
            self.law(self.instance("IJ3", 1, **converse), "xy", injective)
            injection = use("IJ3", **converse)

            def surjective(goal, member):
                image = use("RH6", y)
                equal = self.mp(self.ui(left, y), member)
                return self.witness(goal, ev(f, y), self.pair(image, equal))
            self.law(self.instance("SJ3", 1, **converse), "y", surjective)
            use("SJ3", **converse)
            bijection = use("BJ3", **converse)
            self.ring_iso_rule("RI3", hom, bijection, f=graph, R=S, S=R)

    def ordered_isomorphisms(self):
        R, S, T, f, x, y = map(self.atom, "RSTfxy")
        second = self.atom("f′")
        self.base = R
        use, rw = self.use, self.rw
        cr, cs, ct = map(self.carrier, (R, S, T))
        ev = lambda g, a: self.op("ev", g, a)
        le = lambda r, a, b: self.op("le", r, a, b)
        graph = self.parse(INVERSE)

        with self.proving("ORI1") as (h,):
            self.left(self.unfold(h))
        with self.proving("ORI2") as (h, mx, my):
            self.apply(self.uis(self.right(self.unfold(h)), x, y), mx, my)
        with self.proving("ORI3") as args:
            self.fold("IsOrderedRingIso", f, R, S, fact=self.pair(*args))

        with self.proving("ORI4"):
            identity = self.op("id", cr)
            self.ring_iso_rule("RI4", self.need(self.op("IsRing", R)))
            carrier_set = self.need(self.isset(cr))

            def same(goal, mx, my):
                ex, ey = (self.cite("写像:恒等写像の値", args=(carrier_set, member),
                                    terms={"X": cr, "x": point}) for point, member in ((x, mx), (y, my)))
                return self.both(lambda h: rw(h, self.sym(ex), self.sym(ey)),
                                 lambda h: rw(h, ex, ey), goal)
            self.law(self.instance("ORI3", 1, f=identity, S=R), "xy", same)
            use("ORI3", f=identity, S=R)

        with self.proving("ORI5"):
            composite = self.op("∘", second, f)
            later = dict(f=second, R=S, S=T)
            rings = tuple(self.need(self.op("IsRing", r)) for r in (R, S, T))
            first_iso, later_iso = use("ORI1"), use("ORI1", **later)
            self.ring_iso_rule("RI5", *rings, first_iso, later_iso)
            self.ring_iso_rule("RI1", first_iso)
            self.ring_iso_rule("RI1", later_iso, **later)
            first_map, later_map = use("RH1"), use("RH1", **later)
            sets = tuple(self.need(self.isset(c)) for c in (cr, cs, ct))

            def preserves(_, mx, my):
                near = use("ORI2")
                use("RH6", x)
                use("RH6", y)
                far = use("ORI2", ev(f, x), ev(f, y), **later)
                values = tuple(self.cite(
                    "写像:合成の値", args=(*sets, first_map, later_map, member),
                    terms={"X": cr, "Y": cs, "Z": ct, "f": f, "g": second, "x": point},
                ) for point, member in ((x, mx), (y, my)))
                return rw(self.iff_trans(near, far), *map(self.sym, values))
            self.law(self.instance("ORI3", 1, f=composite, S=T), "xy", preserves)
            use("ORI3", f=composite, S=T)

        with self.proving("ORI6") as (_, __, h):
            use("ORI1")
            use("RIV5")
            mapping, right, left = use("RIV1"), use("RIV2"), use("RIV3")

            def preserves(goal, mx, my):
                a, b = ev(graph, x), ev(graph, y)
                self.map_value_member(mapping, x, cs, cr, graph)
                self.map_value_member(mapping, y, cs, cr, graph)
                fx = self.mp(self.ui(right, x), mx)
                fy = self.mp(self.ui(right, y), my)
                fact = rw(use("ORI2", a, b), fx, fy)
                return self.both(lambda h: self.iff_out(fact, h, True),
                                 lambda h: self.iff_out(fact, h), goal)
            self.law(self.instance("ORI3", 1, f=graph, R=S, S=R), "xy", preserves)
            ordered = use("ORI3", f=graph, R=S, S=R)
            self.witness(self.goal, graph, self.pair(ordered, self.pair(left, right)))
