"""Proofs of the public equivalence-relation and quotient statements."""

from dem.db.seeds.public_quotients_data import (
    CONDITION_GRAPH, DESCENT_GRAPH, DESCENT_VALUE, QUOTIENT_STATEMENTS,
)
from dem.db.seeds.public_relations import (
    COMPREHENSION, COMPREHENSION_EXTENSIONALITY, SetRelationProofs,
)
from dem.db.seeds.public_relations_data import STATEMENTS
from dem.db.seeds.public_zfc import THEOREM_NAMES as ZF


class QuotientProofs(SetRelationProofs):
    statements = QUOTIENT_STATEMENTS

    def seed(self):
        self.seed_equivalence_rules()
        self.seed_basic_equivalence_relations()
        self.seed_class_membership()
        self.seed_class_equality()
        self.seed_quotient_membership()
        self.seed_condition_graph()
        self.seed_condition_maps()
        self.seed_map_extensionality()
        self.seed_projection()
        self.seed_descent_values()
        self.seed_descent()
        self.seed_congruence_rules()
        self.seed_operation_relation()
        self.seed_operation_uniqueness()
        self.seed_quotient_operation()

    def quote(self, key, *args, **terms):
        return self.cite(self.statements[key][0], terms=terms, args=args)

    def begin_quotient(self, key):
        return self.start(tuple(map(self.parse, self.statements[key][1])))

    def finish_quotient(self, key):
        name, premises, target = self.statements[key]
        self.finish(name, self.parse(target), premises=tuple(map(self.parse, premises)))
        self.start()

    def predicate_body(self, membership):
        name, arguments = self.operation(membership)
        return self.iff_out(self.definition(name, *arguments), membership)

    def operation(self, line):
        tokens = self.tokens(line)
        names = {symbol.id: name for name, symbol in self.symbols.items()}
        return names[tokens[0].symbol_id], self.parts(tokens)

    def conjoin(self, first, *rest):
        result = rest[-1]
        for item in reversed((first, *rest[:-1])):
            result = self.pair(item, result)
        return result

    def close_all(self, guards, result, variables):
        result = self.close_many(guards, result)
        for variable in reversed(variables):
            result = self.gen(result, variable)
        return result

    def replace(self, equality, fact, expression):
        return self.transport(equality, fact, "v", expression(self.atom("v")))

    def branch(self, line, path):
        for direction in path:
            line = (self.left if direction == "L" else self.right)(line)
        return line

    def eliminate(self, key, path, variables=()):
        predicate, *guards = self.begin_quotient(key)
        result = self.branch(self.predicate_body(predicate), path)
        if variables:
            self.apply(self.uis(result, *map(self.atom, variables)), *guards)
        self.finish_quotient(key)

    def introduce(self, key):
        parts = self.begin_quotient(key)
        target = self.parse(self.statements[key][2])
        names = {symbol.id: name for name, symbol in self.symbols.items()}
        definition = self.definition(names[target[0].symbol_id], *self.parts(target))
        self.iff_out(definition, self.conjoin(*parts), True)
        self.finish_quotient(key)

    def seed_equivalence_rules(self):
        self.eliminate("ER1", "L")
        self.eliminate("ER2", "RL")
        self.eliminate("ER3", "RRL", ("x",))
        self.eliminate("ER4", "RRRL", ("x", "y"))
        self.eliminate("ER5", "RRRR", ("x", "y", "z"))
        self.introduce("ER6")

    def pair_in_square(self, set_X, a, b, member_a, member_b, X):
        condition = self.named(
            11, set_X, set_X, self.set_member(member_a), self.set_member(member_b),
            X=X, Y=X, a=a, b=b,
        )
        return self.iff_out(condition, self.pair(member_a, member_b), True)

    def seed_basic_equivalence_relations(self):
        X, x, y, z = map(self.atom, ("X", "x", "y", "z"))
        identity, square = self.op("id", X), self.op("×", X, X)

        set_X, = self.begin_quotient("ER7")
        relation = self.named(45, set_X)
        guard_x = self.assume(self.member(x, X))
        set_x = self.set_member(guard_x)
        diagonal = self.named(46, set_X, set_x, set_x, y=x)
        reflexive = self.close_all((guard_x,), self.iff_out(
            diagonal, self.pair(guard_x, self.refl(x)), True,
        ), ("x",))

        guard_y = self.assume(self.member(y, X))
        set_y = self.set_member(guard_y)
        xy = self.assume(self.member(self.ordered(x, y), identity))
        equality = self.right(self.iff_out(self.named(46, set_X, set_x, set_y), xy))
        reversed_pair = self.iff_out(
            self.named(46, set_X, set_y, set_x, x=y, y=x),
            self.pair(guard_y, self.sym(equality)), True,
        )
        symmetric = self.close_all((guard_x, guard_y, xy), reversed_pair, ("x", "y"))

        guard_z = self.assume(self.member(z, X))
        yz = self.assume(self.member(self.ordered(y, z), identity))
        set_z = self.set_member(guard_z)
        equal_z_y = self.right(self.iff_out(self.named(46, set_X, set_y, set_z, x=y, y=z), yz))
        equal_z_x = self.trans(equal_z_y, equality)
        result = self.iff_out(self.named(46, set_X, set_x, set_z, y=z),
                              self.pair(guard_x, equal_z_x), True)
        transitive = self.close_all((guard_x, guard_y, guard_z, xy, yz), result, ("x", "y", "z"))
        self.quote("ER6", set_X, relation, reflexive, symmetric, transitive, R=identity)
        self.finish_quotient("ER7")

        set_X, = self.begin_quotient("ER8")
        relation = self.named(13, set_X, set_X, Y=X)
        guard_x = self.assume(self.member(x, X))
        guard_y = self.assume(self.member(y, X))
        guard_z = self.assume(self.member(z, X))
        xy = self.assume(self.member(self.ordered(x, y), square))
        yz = self.assume(self.member(self.ordered(y, z), square))
        reflexive = self.close_all((guard_x,), self.pair_in_square(set_X, x, x, guard_x, guard_x, X), ("x",))
        symmetric = self.close_all((guard_x, guard_y, xy),
                                   self.pair_in_square(set_X, y, x, guard_y, guard_x, X), ("x", "y"))
        transitive = self.close_all((guard_x, guard_y, guard_z, xy, yz),
                                    self.pair_in_square(set_X, x, z, guard_x, guard_z, X), ("x", "y", "z"))
        self.quote("ER6", set_X, relation, reflexive, symmetric, transitive, R=square)
        self.finish_quotient("ER8")

    def definition_predicate(self, definition, variable):
        return self.opened(self.parts(self.tokens(definition))[1], variable)

    def bounded_comprehension(self, variable, bound, bound_set, predicate, implies_member):
        element = self.atom(variable)
        restriction = self.conj(self.member(element, bound), predicate)
        forward = self.by_assumption(predicate, lambda fact: self.pair(implies_member(fact), fact))
        reverse = self.by_assumption(restriction, self.right)
        equal = self.mp(
            self.ax(COMPREHENSION_EXTENSIONALITY, {
                "φ¹": (predicate, (variable,)), "ψ¹": (restriction, (variable,)),
            }),
            self.gen(self.iff_in(forward, reverse), variable),
        )
        separated = self.mp(
            self.ui(self.ax("ZF分出公理図式", {"φ¹": (predicate, (variable,))}), bound),
            bound_set,
        )
        return self.replace(self.sym(equal), separated, self.isset)

    def defined_membership(self, definition, variable, element, sethood):
        term_set = self.replace(definition, sethood, self.isset)
        body = self.definition_predicate(definition, variable)
        iff = self.comprehension(variable, body, element, axiom=COMPREHENSION, sethood=term_set)
        condition = self.parts(self.tokens(iff))[1]
        return self.replace(self.sym(definition), iff,
                            lambda term: self.iff(self.member(element, term), condition))

    def class_member_bound(self, set_X, included, X, x, y, member_x, condition):
        return self.right(self.pair_coordinates(
            (set_X, set_X), included, x, y, self.set_member(member_x), self.left(condition),
            self.right(condition), X, X,
        ))

    def seed_class_membership(self):
        R, X, x, y = map(self.atom, ("R", "X", "x", "y"))
        eqclass = self.op("EqClass", R, x)

        eqrel, member_x = self.begin_quotient("EC1")
        set_X = self.quote("ER1", eqrel)
        relation = self.quote("ER2", eqrel)
        included = self.right(self.iff_out(self.definition("IsRelation", R, X, X), relation))
        definition = self.definition("EqClass", R, x)
        term_set = self.bounded_comprehension(
            "y", X, set_X, self.definition_predicate(definition, "y"),
            lambda condition: self.class_member_bound(set_X, included, X, x, y, member_x, condition),
        )
        self.replace(self.sym(definition), term_set, self.isset)
        self.finish_quotient("EC1")

        eqrel, member_x = self.begin_quotient("EC2")
        set_X = self.quote("ER1", eqrel)
        relation = self.quote("ER2", eqrel)
        included = self.right(self.iff_out(self.definition("IsRelation", R, X, X), relation))
        iff = self.defined_membership(self.definition("EqClass", R, x), "y", y,
                                      self.quote("EC1", eqrel, member_x))
        condition = self.conj(self.member(y, X), self.member(self.ordered(x, y), R))

        def forward(member):
            body = self.right(self.iff_out(iff, member))
            member_y = self.class_member_bound(set_X, included, X, x, y, member_x, body)
            return self.pair(member_y, self.right(body))

        def reverse(given):
            set_y = self.set_member(self.left(given))
            return self.iff_out(iff, self.conjoin(self.element(set_y), set_y, self.right(given)), True)

        self.iff_in(self.by_assumption(self.member(y, eqclass), forward), self.by_assumption(condition, reverse))
        self.finish_quotient("EC2")

        eqrel, member_x = self.begin_quotient("EC3")
        self.iff_out(self.quote("EC2", eqrel, member_x, y=x),
                     self.pair(member_x, self.quote("ER3", eqrel, member_x)), True)
        self.finish_quotient("EC3")

        eqrel, member_x = self.begin_quotient("EC4")
        iff = self.quote("EC2", eqrel, member_x)
        pointwise = self.by_assumption(self.member(y, eqclass),
                                       lambda belongs: self.left(self.iff_out(iff, belongs)))
        self.subset_in(eqclass, X, self.gen(pointwise, "y"))
        self.finish_quotient("EC4")

    def seed_class_equality(self):
        R, x, y, z = map(self.atom, ("R", "x", "y", "z"))
        cx, cy = self.op("EqClass", R, x), self.op("EqClass", R, y)
        eqrel, member_x, member_y = self.begin_quotient("EC5")
        equal = self.assume(self.eq(cx, cy))
        member = self.replace(self.sym(equal), self.quote("EC3", eqrel, member_y, x=y),
                              lambda term: self.member(y, term))
        forward = self.close(equal, self.right(self.iff_out(self.quote("EC2", eqrel, member_x), member)))

        xy = self.assume(self.member(self.ordered(x, y), R))
        yx = self.quote("ER4", eqrel, member_x, member_y, xy)
        defx, defy = self.definition("EqClass", R, x), self.definition("EqClass", R, y)
        body_x, body_y = (self.definition_predicate(line, "z") for line in (defx, defy))
        criterion_x = self.defined_membership(defx, "z", z, self.quote("EC1", eqrel, member_x))
        criterion_y = self.defined_membership(defy, "z", z, self.quote("EC1", eqrel, member_y, x=y))

        def shift(source, path, criterion, a, b, member_a, member_b):
            body = self.assume(source)
            class_member = self.iff_out(criterion, self.pair(self.element(self.left(body)), body), True)
            member_z = self.left(self.iff_out(self.quote("EC2", eqrel, member_b, x=b, y=z), class_member))
            pair = self.quote("ER5", eqrel, member_a, member_b, member_z, path, self.right(body),
                              x=a, y=b, z=z)
            return self.close(body, self.pair(self.left(body), pair))

        points = self.gen(self.iff_in(
            shift(body_x, yx, criterion_x, y, x, member_y, member_x),
            shift(body_y, xy, criterion_y, x, y, member_x, member_y),
        ), "z")
        same = self.mp(self.ax(COMPREHENSION_EXTENSIONALITY, {
            "φ¹": (body_x, ("z",)), "ψ¹": (body_y, ("z",)),
        }), points)
        same_class = self.trans(defx, self.trans(same, self.sym(defy)))
        self.iff_in(forward, self.close(xy, same_class))
        self.finish_quotient("EC5")

        eqrel, member_x, member_y, z_in_x, z_in_y = self.begin_quotient("EC6")
        xz = self.iff_out(self.quote("EC2", eqrel, member_x, y=z), z_in_x)
        yz = self.iff_out(self.quote("EC2", eqrel, member_y, x=y, y=z), z_in_y)
        member_z = self.left(xz)
        zy = self.quote("ER4", eqrel, member_y, member_z, self.right(yz), x=y, y=z)
        xy = self.quote("ER5", eqrel, member_x, member_z, member_y, self.right(xz), zy, y=z, z=y)
        self.iff_out(self.quote("EC5", eqrel, member_x, member_y), xy, True)
        self.finish_quotient("EC6")

    def seed_quotient_membership(self):
        X, R, c, x, y = map(self.atom, ("X", "R", "c", "x", "y"))
        quotient = self.op("Quot", X, R)
        class_x = self.op("EqClass", R, x)

        eqrel, = self.begin_quotient("QT1")
        definition = self.definition("Quot", X, R)
        class_set = self.functional_replacement(
            X, self.quote("ER1", eqrel), lambda term: self.op("EqClass", R, term),
            lambda term, belongs: self.element(self.quote("EC1", eqrel, belongs, x=term)),
        )
        self.replace(self.sym(definition), class_set, self.isset)
        self.finish_quotient("QT1")

        eqrel, = self.begin_quotient("QT2")
        definition = self.definition("Quot", X, R)
        body = self.definition_predicate(definition, "c")
        iff = self.defined_membership(definition, "c", c, self.quote("QT1", eqrel))
        forward = self.by_assumption(self.member(c, quotient),
                                     lambda belongs: self.right(self.iff_out(iff, belongs)))

        def satisfies(condition):
            def element_from_representative(witness):
                class_set = self.quote("EC1", eqrel, self.left(witness))
                set_c = self.replace(self.sym(self.right(witness)), class_set, self.isset)
                return self.element(set_c)

            element = self.using_witness(condition, "x", element_from_representative)
            return self.iff_out(iff, self.pair(element, condition), True)

        self.iff_in(forward, self.by_assumption(body, satisfies))
        self.finish_quotient("QT2")

        eqrel, member_x = self.begin_quotient("QT3")
        witness = self.some("y", self.conj(self.member(y, X), self.eq(class_x, self.op("EqClass", R, y))))
        condition = self.ei(self.pair(member_x, self.refl(class_x)), "y", self.opened(witness, "y"), x)
        self.iff_out(self.quote("QT2", eqrel, c=class_x), condition, True)
        self.finish_quotient("QT3")

        eqrel, member_x = self.begin_quotient("QT4")
        exists = self.pair(self.quote("QT3", eqrel, member_x), self.quote("EC3", eqrel, member_x))

        def contains_x(term):
            return self.conj(self.member(term, quotient), self.member(x, term))

        candidate = self.assume(contains_x(c))
        representative = self.iff_out(self.quote("QT2", eqrel), self.left(candidate))

        def unique(witness):
            member_y, equal = self.left(witness), self.right(witness)
            x_in_y = self.replace(equal, self.right(candidate), lambda term: self.member(x, term))
            equal_classes = self.quote(
                "EC6", eqrel, member_y, member_x, x_in_y, self.quote("EC3", eqrel, member_x),
                x=y, y=x, z=x,
            )
            return self.trans(equal, equal_classes)

        all_candidates = self.gen(self.close(candidate, self.using_witness(representative, "y", unique)), "c")
        self.cite(STATEMENTS[0][0], {"φ¹": (contains_x(c), ("c",))}, {"t": class_x},
                  args=(exists, all_candidates))
        self.finish_quotient("QT4")

    def seed_map_extensionality(self):
        f, g, X, Y, x, y = map(self.atom, ("f", "g", "X", "Y", "x", "y"))
        sx, sy, mf, mg, agreement = self.begin_quotient("MP3")
        mx = self.assume(self.member(x, X))
        my = self.assume(self.member(y, Y))
        pair = self.ordered(x, y)
        agree_at_x = self.mp(self.ui(agreement, x), mx)
        by_f = self.named(35, sx, sy, mf, mx)
        by_g = self.named(35, sx, sy, mg, mx, f=g)

        def transfer(source, source_value, target_value, equality):
            assumption = self.assume(self.member(pair, source))
            source_eq = self.iff_out(source_value, self.pair(my, assumption))
            target_eq = self.trans(equality, source_eq)
            return self.close(assumption, self.right(self.iff_out(target_value, target_eq, True)))

        pairs = self.iff_in(
            transfer(f, by_f, by_g, self.sym(agree_at_x)),
            transfer(g, by_g, by_f, agree_at_x),
        )
        all_pairs = self.close_all((mx, my), pairs, ("x", "y"))
        self.named(15, sx, sy, self.named(16, mf), self.named(16, mg, f=g), all_pairs, R=f, S=g)
        self.finish_quotient("MP3")

    def seed_congruence_rules(self):
        self.eliminate("CG1", "L")
        self.eliminate("CG2", "RL")
        self.eliminate("CG3", "RR", ("x", "y", "z", "w"))
        self.introduce("CG4")

    def graph_relation(self, graph, predicate, domain, codomain, sets, implies_member, definition=None):
        q = self.atom("q")
        cartesian = self.op("×", domain, codomain)
        cartesian_set = self.named(9, *sets, X=domain, Y=codomain)
        bounded = self.by_assumption(predicate, implies_member)
        term_set = self.bounded_comprehension(
            "q", cartesian, cartesian_set, predicate, lambda condition: self.mp(bounded, condition),
        )
        membership = self.comprehension("q", predicate, q, axiom=COMPREHENSION, sethood=term_set)
        if definition is not None:
            sethood = self.replace(self.sym(definition), term_set, self.isset)
            condition = self.parts(self.tokens(membership))[1]
            membership = self.replace(self.sym(definition), membership,
                                      lambda term: self.iff(self.member(q, term), condition))
        else:
            sethood = term_set
        pointwise = self.gen(self.by_assumption(
            self.member(q, graph),
            lambda belongs: self.mp(bounded, self.right(self.iff_out(membership, belongs))),
        ), "q")
        inclusion = self.subset_in(graph, cartesian, pointwise)
        return self.iff_out(self.definition("IsRelation", graph, domain, codomain),
                            self.pair(sethood, inclusion), True)

    def pair_in_cartesian(self, sets, domain, codomain, a, b, member_a, member_b):
        characterization = self.named(11, *sets, self.set_member(member_a), self.set_member(member_b),
                                      X=domain, Y=codomain, a=a, b=b)
        return self.iff_out(characterization, self.pair(member_a, member_b), True)

    def equal_coordinates(self, left_a, left_b, right_a, right_b, sets, equality):
        return self.cite(ZF[10], terms={"a": left_a, "b": left_b, "c": right_a, "d": right_b},
                         args=(*sets, equality))

    def seed_condition_graph(self):
        X, Y, x, y, q, a, b = map(self.atom, ("X", "Y", "x", "y", "q", "a", "b"))
        graph = self.parse(CONDITION_GRAPH)
        predicate = self.opened(graph, "q")
        pair = self.ordered(x, y)
        cartesian = self.op("×", X, Y)
        applies = self.op("φ²", x, y)

        sx, sy = self.begin_quotient("MPa")

        def derive(condition):
            def from_coordinates(witness):
                member_x = self.left(witness)
                member_y = self.branch(witness, "RL")
                equal = self.branch(witness, "RRR")
                belongs = self.pair_in_cartesian((sx, sy), X, Y, x, y, member_x, member_y)
                return self.replace(self.sym(equal), belongs, lambda term: self.member(term, cartesian))

            return self.using_witness(condition, "x", lambda inner: self.using_witness(inner, "y", from_coordinates))

        self.graph_relation(graph, predicate, X, Y, (sx, sy), derive)
        self.finish_quotient("MPa")

        sx, sy, mx, my = self.begin_quotient("MPb")
        relation = self.quote("MPa", sx, sy)
        set_graph = self.left(self.predicate_body(relation))
        iff = self.comprehension("q", predicate, pair, axiom=COMPREHENSION, sethood=set_graph)
        witnessed = self.parts(self.parts(self.tokens(iff))[1])[1]

        def extract(condition):
            def from_coordinates(witness):
                ma, mb = self.left(witness), self.branch(witness, "RL")
                equal = self.branch(witness, "RRR")
                coordinates = self.equal_coordinates(
                    x, y, a, b, tuple(map(self.set_member, (mx, my, ma, mb))), equal,
                )
                chosen = self.replace(self.sym(self.left(coordinates)), self.branch(witness, "RRL"),
                                      lambda term: self.op("φ²", term, b))
                return self.replace(self.sym(self.right(coordinates)), chosen,
                                    lambda term: self.op("φ²", x, term))

            return self.using_witness(
                self.right(self.iff_out(iff, condition)), "a",
                lambda inner: self.using_witness(inner, "b", from_coordinates),
            )

        def insert(condition):
            both = self.opened(witnessed, "a")
            witness = self.conjoin(mx, my, condition, self.refl(pair))
            has_y = self.ei(witness, "b", self.opened(witnessed_at_x, "b"), y)
            has_x = self.ei(has_y, "a", both, x)
            return self.iff_out(iff, self.pair(self.pair_element(x, y), has_x), True)

        # The second binder remains when the first coordinate is specialized to x.
        witnessed_at_x = self.opened(witnessed, "x")
        self.iff_in(self.by_assumption(self.member(pair, graph), extract), self.by_assumption(applies, insert))
        self.finish_quotient("MPb")

    def seed_condition_maps(self):
        X, Y, x, y, z, v = map(self.atom, ("X", "Y", "x", "y", "z", "v"))
        graph = self.parse(CONDITION_GRAPH)

        def truth(a, b):
            return self.conj(self.member(b, Y), self.op("φ²", a, b))

        def in_graph(a, b):
            return self.conj(self.member(b, Y), self.member(self.ordered(a, b), graph))

        sx, sy, total = self.begin_quotient("MP1")
        relation = self.quote("MPa", sx, sy)
        mx = self.assume(self.member(x, X))
        eligible = self.mp(self.ui(total, x), mx)
        existence = self.cite(STATEMENTS[1][0], {"φ¹": (truth(x, v), ("v",))}, args=(eligible,))

        def build(chosen):
            my = self.left(chosen)
            graph_y = self.iff_out(self.quote("MPb", sx, sy, mx, my), self.right(chosen), True)
            candidate = self.assume(in_graph(x, z))
            mz = self.left(candidate)
            holds = self.iff_out(self.quote("MPb", sx, sy, mx, mz, y=z), self.right(candidate))
            same = self.cite(
                STATEMENTS[2][0], {"φ¹": (truth(x, v), ("v",))}, {"y": z, "t": y},
                args=(eligible, self.pair(mz, holds), chosen),
            )
            unique = self.gen(self.close(candidate, same), "z")
            return self.cite(
                STATEMENTS[0][0], {"φ¹": (in_graph(x, v), ("v",))}, {"t": y},
                args=(self.pair(my, graph_y), unique),
            )

        image = self.using_witness(existence, "y", build)
        total_graph = self.gen(self.close(mx, image), "x")
        self.iff_out(self.definition("IsMap", graph, X, Y), self.pair(relation, total_graph), True)
        self.finish_quotient("MP1")

        sx, sy, total, mx, my, condition = self.begin_quotient("MP2")
        map_ = self.quote("MP1", sx, sy, total)
        pair_in = self.iff_out(self.quote("MPb", sx, sy, mx, my), condition, True)
        self.iff_out(self.named(35, sx, sy, map_, mx, f=graph), self.pair(my, pair_in))
        self.finish_quotient("MP2")

    def known_graph_membership(self, symbol, graph_args, relation, element):
        definition = self.definition(symbol, *graph_args)
        set_graph = self.left(self.predicate_body(relation))
        return self.defined_membership(definition, "q", element, set_graph)

    def map_with_values(self, graph, domain, codomain, relation, variable, value, value_member, criterion):
        x, y, v = self.atom(variable), self.atom("y"), self.atom("v")
        member_x = self.assume(self.member(x, domain))
        member_value = value_member(member_x)

        def satisfies(b):
            return self.conj(self.member(b, codomain), self.member(self.ordered(x, b), graph))

        own_pair = self.iff_out(criterion(member_x, member_value, value), self.refl(value), True)
        witness = self.pair(member_value, own_pair)
        candidate = self.assume(satisfies(y))
        equal = self.iff_out(criterion(member_x, self.left(candidate), y), self.right(candidate))
        unique = self.gen(self.close(candidate, equal), "y")
        unique_value = self.cite(
            STATEMENTS[0][0], {"φ¹": (satisfies(v), ("v",))}, {"t": value}, args=(witness, unique),
        )
        total = self.gen(self.close(member_x, unique_value), variable)
        return self.iff_out(self.definition("IsMap", graph, domain, codomain), self.pair(relation, total), True)

    def seed_projection(self):
        X, R, x, y, a = map(self.atom, ("X", "R", "x", "y", "a"))
        quotient = self.op("Quot", X, R)
        graph = self.op("QuotMap", X, R)
        pair = self.ordered(x, y)

        def eqclass(term):
            return self.op("EqClass", R, term)

        eqrel, = self.begin_quotient("PRa")
        sets = self.quote("ER1", eqrel), self.quote("QT1", eqrel)
        cartesian = self.op("×", X, quotient)
        definition = self.definition("QuotMap", X, R)

        def bounded(witness):
            mx = self.left(witness)
            mc = self.quote("QT3", eqrel, mx)
            in_cartesian = self.pair_in_cartesian(sets, X, quotient, x, eqclass(x), mx, mc)
            return self.replace(self.sym(self.right(witness)), in_cartesian,
                                lambda term: self.member(term, cartesian))

        self.graph_relation(graph, self.definition_predicate(definition, "q"), X, quotient, sets,
                            lambda condition: self.using_witness(condition, "x", bounded), definition)
        self.finish_quotient("PRa")

        eqrel, mx, my = self.begin_quotient("PRb")
        criterion = self.known_graph_membership("QuotMap", (X, R), self.quote("PRa", eqrel), pair)
        witnessed = self.parts(self.parts(self.tokens(criterion))[1])[1]

        def extract(witness):
            ma, equal = self.left(witness), self.right(witness)
            sets = self.set_member(mx), self.set_member(my), self.set_member(ma), self.quote("EC1", eqrel, ma, x=a)
            coordinates = self.equal_coordinates(x, y, a, eqclass(a), sets, equal)
            return self.replace(self.sym(self.left(coordinates)), self.right(coordinates),
                                lambda term: self.eq(y, eqclass(term)))

        def insert(equal):
            q_equal = self.replace(equal, self.refl(pair), lambda term: self.eq(pair, self.ordered(x, term)))
            witness = self.ei(self.pair(mx, q_equal), "a", self.opened(witnessed, "a"), x)
            return self.iff_out(criterion, self.pair(self.pair_element(x, y), witness), True)

        forward = self.by_assumption(self.member(pair, graph), lambda belongs: self.using_witness(
            self.right(self.iff_out(criterion, belongs)), "a", extract,
        ))
        self.iff_in(forward, self.by_assumption(self.eq(y, eqclass(x)), insert))
        self.finish_quotient("PRb")

        eqrel, = self.begin_quotient("PR1")
        relation = self.quote("PRa", eqrel)
        self.map_with_values(
            graph, X, quotient, relation, "x", eqclass(x), lambda mx: self.quote("QT3", eqrel, mx),
            lambda mx, my, term: self.quote("PRb", eqrel, mx, my, y=term),
        )
        self.finish_quotient("PR1")

        eqrel, mx = self.begin_quotient("PR2")
        member = self.quote("QT3", eqrel, mx)
        pair_member = self.iff_out(self.quote("PRb", eqrel, mx, member, y=eqclass(x)),
                                   self.refl(eqclass(x)), True)
        criterion = self.named(35, self.quote("ER1", eqrel), self.quote("QT1", eqrel),
                               self.quote("PR1", eqrel), mx, f=graph, Y=quotient, y=eqclass(x))
        self.iff_out(criterion, self.pair(member, pair_member))
        self.finish_quotient("PR2")

    def condition_map(self, key, condition, domain, codomain, *args, **terms):
        return self.cite(self.statements[key][0], {"φ²": (condition, ("c", "y"))},
                         {"X": domain, "Y": codomain, **terms}, args=args)

    def seed_descent_values(self):
        X, Y, f, R, c, x, y, z, a, v = map(self.atom, ("X", "Y", "f", "R", "c", "x", "y", "z", "a", "v"))
        quotient = self.op("Quot", X, R)
        graph = self.parse(DESCENT_GRAPH)
        condition = self.parse(DESCENT_VALUE)

        def evaluate(term):
            return self.op("ev", f, term)

        def eqclass(term):
            return self.op("EqClass", R, term)

        def for_class(value):
            return self.conj(self.member(value, Y), self.some("a", self.conj(
                self.member(a, X), self.conj(self.eq(c, eqclass(a)), self.eq(evaluate(a), value)),
            )))

        eqrel, sy, mf, compat, member_c = self.begin_quotient("UPa")
        sx = self.quote("ER1", eqrel)
        represented = self.iff_out(self.quote("QT2", eqrel), member_c)

        def determine(witness):
            member_x, x_class = self.left(witness), self.right(witness)
            value = evaluate(x)
            vy = self.named(34, sx, sy, mf, member_x)
            holds = self.ei(self.conjoin(member_x, x_class, self.refl(value)), "a",
                            self.opened(self.parts(for_class(value))[1], "a"), x)
            candidate = self.assume(for_class(y))

            def compare(other):
                member_z = self.left(other)
                z_class, z_value = self.left(self.right(other)), self.right(self.right(other))
                equal_classes = self.trans(self.sym(x_class), z_class)
                pair = self.iff_out(self.quote("EC5", eqrel, member_x, member_z, y=z), equal_classes)
                equal_values = self.apply(self.uis(compat, x, z), member_x, member_z, pair)
                return self.trans(self.sym(z_value), self.sym(equal_values))

            equal = self.using_witness(self.right(candidate), "z", compare)
            unique = self.gen(self.close(candidate, equal), "y")
            return self.cite(STATEMENTS[0][0], {"φ¹": (for_class(v), ("v",))}, {"t": value},
                             args=(self.pair(self.left(vy), holds), unique))

        self.using_witness(represented, "x", determine)
        self.finish_quotient("UPa")

        guards = self.begin_quotient("UPb")
        eqrel, sy, _, _ = guards
        member_c = self.assume(self.member(c, quotient))
        total = self.gen(self.close(member_c, self.quote("UPa", *guards, member_c)), "c")
        self.condition_map("MP1", condition, quotient, Y, self.quote("QT1", eqrel), sy, total)
        self.finish_quotient("UPb")

        guards = self.begin_quotient("UPc")
        eqrel, sy, mf, _, mx = guards
        class_x, value = eqclass(x), evaluate(x)
        yc = self.left(self.named(34, self.quote("ER1", eqrel), sy, mf, mx))
        witness = self.ei(self.conjoin(mx, self.refl(class_x), self.refl(value)), "a",
                          self.opened(self.some("a", self.conj(self.member(a, X),
                              self.conj(self.eq(class_x, eqclass(a)), self.eq(evaluate(a), value)))), "a"), x)
        member_c = self.quote("QT3", eqrel, mx)
        pair = self.iff_out(self.condition_map(
            "MPb", condition, quotient, Y, self.quote("QT1", eqrel), sy, member_c, yc, x=class_x, y=value,
        ), witness, True)
        descended = self.quote("UPb", *guards[:4])
        criterion = self.named(35, self.quote("QT1", eqrel), sy, descended, member_c, f=graph, X=quotient,
                               x=class_x, y=value)
        self.iff_out(criterion, self.pair(yc, pair))
        self.finish_quotient("UPc")

    def seed_descent(self):
        X, Y, R, f, g, c, x, v = map(self.atom, ("X", "Y", "R", "f", "g", "c", "x", "v"))
        quotient, projection = self.op("Quot", X, R), self.op("QuotMap", X, R)
        class_x = self.op("EqClass", R, x)
        graph = self.parse(DESCENT_GRAPH)

        eqrel, sy, mf, mg, agreement = self.begin_quotient("UPd")
        member_c = self.assume(self.member(c, quotient))
        exists = self.iff_out(self.quote("QT2", eqrel), member_c)

        def compare(witness):
            equal = self.mp(self.ui(agreement, x), self.left(witness))
            return self.replace(self.sym(self.right(witness)), equal,
                                lambda term: self.eq(self.op("ev", f, term), self.op("ev", g, term)))

        pointwise = self.close_all((member_c,), self.using_witness(exists, "x", compare), ("c",))
        self.quote("MP3", self.quote("QT1", eqrel), sy, mf, mg, pointwise, X=quotient)
        self.finish_quotient("UPd")

        guards = self.begin_quotient("UP1")
        eqrel, sy = guards[:2]

        def represents(term):
            return self.all("x", self.imp(self.member(x, X),
                            self.eq(self.op("ev", term, class_x), self.op("ev", f, x))))

        def criterion(term):
            return self.conj(self.op("IsMap", term, quotient, Y), represents(term))

        graph_map = self.quote("UPb", *guards)
        member_x = self.assume(self.member(x, X))
        graph_values = self.close_all((member_x,), self.quote("UPc", *guards, member_x), ("x",))
        exists = self.pair(graph_map, graph_values)
        candidate = self.assume(criterion(g))
        value_candidate = self.mp(self.ui(self.right(candidate), x), member_x)
        value_graph = self.mp(self.ui(graph_values, x), member_x)
        equal_values = self.close_all((member_x,), self.trans(value_candidate, self.sym(value_graph)), ("x",))
        equal_maps = self.quote("UPd", eqrel, sy, self.left(candidate), graph_map, equal_values, f=g, g=graph)
        unique = self.gen(self.close(candidate, equal_maps), "g")
        self.cite(STATEMENTS[0][0], {"φ¹": (criterion(v), ("v",))}, {"t": graph}, args=(exists, unique))
        self.finish_quotient("UP1")

        eqrel, sy, mf, mg, agreement = self.begin_quotient("UP2")
        sx, sq = self.quote("ER1", eqrel), self.quote("QT1", eqrel)
        proj_map = self.quote("PR1", eqrel)
        composition = self.op("∘", g, projection)
        composite_map = self.named(42, sx, sq, sy, proj_map, mg, f=projection, Y=quotient, Z=Y)
        member_x = self.assume(self.member(x, X))
        composite_value = self.named(43, sx, sq, sy, proj_map, mg, member_x, f=projection, Y=quotient, Z=Y)
        compared = self.replace(self.quote("PR2", eqrel, member_x), composite_value,
                                lambda term: self.eq(self.op("ev", composition, x), self.op("ev", g, term)))
        value_f = self.mp(self.ui(agreement, x), member_x)
        pointwise = self.close_all((member_x,), self.trans(compared, value_f), ("x",))
        self.quote("MP3", sx, sy, composite_map, mf, pointwise, f=composition, g=f)
        self.finish_quotient("UP2")

    def operation_class(self, R, f, x, y):
        return self.op("EqClass", R, self.op("ev", f, self.ordered(x, y)))

    def class_pair(self, R, x, y):
        return self.ordered(self.op("EqClass", R, x), self.op("EqClass", R, y))

    def operation_value_member(self, congruence, mx, my, X, f, x, y):
        eqrel = self.quote("CG1", congruence)
        sx = self.quote("ER1", eqrel)
        square = self.op("×", X, X)
        in_square = self.pair_in_square(sx, x, y, mx, my, X)
        return self.left(self.named(34, self.named(9, sx, sx, Y=X), sx,
                                    self.quote("CG2", congruence), in_square,
                                    f=f, X=square, Y=X, x=self.ordered(x, y)))

    def operation_pair_data(self, congruence, mx, my, X, R, f, x, y):
        eqrel = self.quote("CG1", congruence)
        value = self.op("ev", f, self.ordered(x, y))
        return (
            self.quote("QT3", eqrel, mx, x=x),
            self.quote("QT3", eqrel, my, x=y),
            self.quote("QT3", eqrel, self.operation_value_member(congruence, mx, my, X, f, x, y), x=value),
        )

    def seed_operation_relation(self):
        R, f, X, x, y = map(self.atom, ("R", "f", "X", "x", "y"))
        graph = self.op("QuotOp", f, X, R)
        quotient = self.op("Quot", X, R)
        domain = self.op("×", quotient, quotient)
        argument = self.class_pair(R, x, y)
        value = self.operation_class(R, f, x, y)
        pair = self.ordered(argument, value)

        congruence, = self.begin_quotient("QOa")
        eqrel = self.quote("CG1", congruence)
        quot_set = self.quote("QT1", eqrel)
        dom_set = self.named(9, quot_set, quot_set, X=quotient, Y=quotient)
        definition = self.definition("QuotOp", f, X, R)
        cartesian = self.op("×", domain, quotient)

        def bound(witness):
            mx, my, eq = self.left(witness), self.branch(witness, "RL"), self.branch(witness, "RR")
            mc, md, mv = self.operation_pair_data(congruence, mx, my, X, R, f, x, y)
            member_arg = self.pair_in_square(quot_set, self.op("EqClass", R, x), self.op("EqClass", R, y),
                                             mc, md, quotient)
            located = self.pair_in_cartesian((dom_set, quot_set), domain, quotient, argument, value,
                                             member_arg, mv)
            return self.replace(self.sym(eq), located, lambda term: self.member(term, cartesian))

        self.graph_relation(
            graph, self.definition_predicate(definition, "q"), domain, quotient, (dom_set, quot_set),
            lambda condition: self.using_witness(condition, "x", lambda inner: self.using_witness(inner, "y", bound)),
            definition,
        )
        self.finish_quotient("QOa")

        congruence, mx, my = self.begin_quotient("QOb")
        iff = self.known_graph_membership("QuotOp", (f, X, R), self.quote("QOa", congruence), pair)
        exists = self.parts(self.parts(self.tokens(iff))[1])[1]
        with_y = self.ei(self.conjoin(mx, my, self.refl(pair)), "b", self.opened(self.opened(exists, "x"), "b"), y)
        with_x = self.ei(with_y, "a", self.opened(exists, "a"), x)
        self.iff_out(iff, self.pair(self.pair_element(argument, value), with_x), True)
        self.finish_quotient("QOb")

    def seed_operation_uniqueness(self):
        R, f, X, x, y, a, b, c, v = map(self.atom, ("R", "f", "X", "x", "y", "a", "b", "c", "v"))
        quotient = self.op("Quot", X, R)
        graph = self.op("QuotOp", f, X, R)
        argument = self.class_pair(R, x, y)
        value = self.operation_class(R, f, x, y)

        congruence, mx, my, ma, mb, same = self.begin_quotient("QOc")
        eqrel = self.quote("CG1", congruence)
        classes = [self.op("EqClass", R, term) for term in (x, y, a, b)]
        sets = tuple(self.quote("EC1", eqrel, member, x=term)
                     for member, term in zip((mx, my, ma, mb), (x, y, a, b), strict=True))
        coords = self.equal_coordinates(*classes, sets, same)
        xa = self.iff_out(self.quote("EC5", eqrel, mx, ma, y=a), self.left(coords))
        yb = self.iff_out(self.quote("EC5", eqrel, my, mb, x=y, y=b), self.right(coords))
        compatible = self.quote("CG3", congruence, mx, ma, my, mb, xa, yb, y=a, z=y, w=b)
        ev_xy, ev_ab = (self.op("ev", f, self.ordered(left, right)) for left, right in ((x, y), (a, b)))
        value_members = (self.operation_value_member(congruence, mx, my, X, f, x, y),
                         self.operation_value_member(congruence, ma, mb, X, f, a, b))
        self.iff_out(self.quote("EC5", eqrel, *value_members, x=ev_xy, y=ev_ab), compatible, True)
        self.finish_quotient("QOc")

        congruence, mx, my, mc, belongs = self.begin_quotient("QOd")
        relation = self.quote("QOa", congruence)
        iff = self.known_graph_membership("QuotOp", (f, X, R), relation, self.ordered(argument, c))
        witnessed = self.right(self.iff_out(iff, belongs))

        def from_pair(witness):
            ma, mb, equality = self.left(witness), self.branch(witness, "RL"), self.branch(witness, "RR")
            chosen_arg = self.class_pair(R, a, b)
            chosen_value = self.operation_class(R, f, a, b)
            set_chosen_arg = self.set_ordered(self.op("EqClass", R, a), self.op("EqClass", R, b))
            inside = self.operation_value_member(congruence, ma, mb, X, f, a, b)
            set_chosen_value = self.quote("EC1", self.quote("CG1", congruence), inside, x=ev_ab)
            set_arg = self.set_ordered(self.op("EqClass", R, x), self.op("EqClass", R, y))
            sides = self.equal_coordinates(argument, c, chosen_arg, chosen_value,
                                           (set_arg, self.set_member(mc), set_chosen_arg, set_chosen_value), equality)
            value_equal = self.quote("QOc", congruence, mx, my, ma, mb, self.left(sides))
            return self.trans(self.right(sides), self.sym(value_equal))

        self.using_witness(witnessed, "a", lambda inner: self.using_witness(inner, "b", from_pair))
        self.finish_quotient("QOd")

        congruence, mx, my = self.begin_quotient("QOe")

        def has_value(term):
            return self.conj(self.member(term, quotient), self.member(self.ordered(argument, term), graph))

        mv = self.operation_pair_data(congruence, mx, my, X, R, f, x, y)[2]
        chosen = self.pair(mv, self.quote("QOb", congruence, mx, my))
        candidate = self.assume(has_value(c))
        equal = self.quote("QOd", congruence, mx, my, self.left(candidate), self.right(candidate))
        unique = self.gen(self.close(candidate, equal), "c")
        self.cite(STATEMENTS[0][0], {"φ¹": (has_value(v), ("v",))}, {"t": value}, args=(chosen, unique))
        self.finish_quotient("QOe")

    def seed_quotient_operation(self):
        R, f, X, x, y, c, d, a = map(self.atom, ("R", "f", "X", "x", "y", "c", "d", "a"))
        quotient = self.op("Quot", X, R)
        domain = self.op("×", quotient, quotient)
        graph = self.op("QuotOp", f, X, R)
        argument = self.class_pair(R, x, y)
        value = self.operation_class(R, f, x, y)

        congruence, = self.begin_quotient("QO1")
        eqrel = self.quote("CG1", congruence)
        sq = self.quote("QT1", eqrel)
        relation = self.quote("QOa", congruence)
        member_a = self.assume(self.member(a, domain))
        decomposition = self.iff_out(self.ui(self.named(10, sq, sq, X=quotient, Y=quotient), a), member_a)

        def from_classes(witness):
            mc, md, equality = self.left(witness), self.branch(witness, "RL"), self.branch(witness, "RR")
            rep_c = self.iff_out(self.quote("QT2", eqrel), mc)
            rep_d = self.iff_out(self.quote("QT2", eqrel, c=d), md)

            def from_representatives(representative_x, representative_y):
                decided = self.quote("QOe", congruence, self.left(representative_x), self.left(representative_y))
                first = self.replace(self.right(representative_x), equality,
                                     lambda term: self.eq(a, self.ordered(term, d)))
                both = self.replace(self.right(representative_y), first,
                                    lambda term: self.eq(a, self.ordered(self.op("EqClass", R, x), term)))
                v = self.atom("v")
                target = self.quant("∃!", "c", self.conj(
                    self.member(c, quotient), self.member(self.ordered(v, c), graph),
                ))
                return self.transport(self.sym(both), decided, "v", target)

            return self.using_witness(rep_c, "x", lambda rep_x: self.using_witness(
                rep_d, "y", lambda rep_y: from_representatives(rep_x, rep_y),
            ))

        total = self.close_all((member_a,), self.using_witness(
            decomposition, "c", lambda inner: self.using_witness(inner, "d", from_classes),
        ), ("a",))
        self.iff_out(self.definition("IsMap", graph, domain, quotient), self.pair(relation, total), True)
        self.finish_quotient("QO1")

        congruence, mx, my = self.begin_quotient("QO2")
        sq = self.quote("QT1", self.quote("CG1", congruence))
        domain_set = self.named(9, sq, sq, X=quotient, Y=quotient)
        mx_class, my_class, mv = self.operation_pair_data(congruence, mx, my, X, R, f, x, y)
        member_arg = self.pair_in_square(sq, self.op("EqClass", R, x), self.op("EqClass", R, y),
                                         mx_class, my_class, quotient)
        is_map = self.quote("QO1", congruence)
        iff = self.named(35, domain_set, sq, is_map, member_arg, X=domain, Y=quotient, f=graph,
                         x=argument, y=value)
        self.iff_out(iff, self.pair(mv, self.quote("QOb", congruence, mx, my)))
        self.finish_quotient("QO2")
