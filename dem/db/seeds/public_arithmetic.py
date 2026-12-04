from dem.db.seeds._variable_pool import get_variable
from dem.db.seeds.public_arithmetic_data import PACKAGE, DEFINITIONS, STATEMENTS as REQUESTED
from dem.db.seeds.public_natural_numbers import NaturalProofs, RECURSION_STATEMENTS
from dem.db.seeds.public_set_tools import completed
from dem.db.seeds.public_zfc import THEOREM_NAMES as ZF
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService
from dem.services.symbol import SymbolService
from dem.types import FunctionDefinitionInput


def graph(body):
    return f"({{|}} q. ({body}))"


UNARY = {
    "add": ("+", "n", "succ(y)", None),
    "mul": ("·", "0", "y + n", "C1"),
    "pow": ("^", "1", "y · n", "C2"),
}
GRAPH = graph("φ¹(q)")
GRAPH_BOUND = "∀ q. (φ¹(q) → q ∈ X × Y)"
GRAPH_FIBERS = "∀ x. (x ∈ X → (∃! y. (y ∈ Y ∧ φ¹(⟨,⟩(x, y)))))"
GRAPH_PREMISES = ("IsSet(X)", "IsSet(Y)", GRAPH_BOUND)
AUXILIARY = {
    "graph": ("算術グラフの所属", GRAPH_PREMISES, f"∀ q. (q ∈ {GRAPH} ↔ φ¹(q))"),
    "map": ("算術グラフの写像への導入", (*GRAPH_PREMISES, GRAPH_FIBERS), f"IsMap({GRAPH}, X, Y)"),
}
for key, (_, _, result, _) in UNARY.items():
    body = f"∃ y. (y ∈ ω ∧ q = ⟨,⟩(y, {result}))"
    prefix = {"add": "後続", "mul": "右に足す", "pow": "右に掛ける"}[key]
    assumptions = () if key == "add" else ("n ∈ ω",)
    AUXILIARY[key + "-graph"] = (f"{prefix}写像のグラフの所属", assumptions,
        f"∀ q. (q ∈ {graph(body)} ↔ ({body}))")
    AUXILIARY[key + "-map"] = (f"{prefix}対応は写像", assumptions, f"IsMap({graph(body)}, ω, ω)")
    AUXILIARY[key + "-value"] = (f"{prefix}写像の値", (*assumptions, "x ∈ ω"),
        f"ev({graph(body)}, x) = {result.replace('y', 'x')}")
AUXILIARY["mul-left-successor"] = ("後続の左乗法", ("n ∈ ω", "m ∈ ω"), "succ(m) · n = (m · n) + n")
AUXILIARY["mul-interchange"] = ("四因子の入れ替え", ("n ∈ ω", "m ∈ ω", "k ∈ ω", "y ∈ ω"),
                                "(n · m) · (k · y) = (n · k) · (m · y)")
AUXILIARY["order-gap"] = ("順序差の存在", ("m ∈ ω", "n ∈ ω", "m ∈ n"),
                          "∃ k. (k ∈ ω ∧ n = m + succ(k))")
AUXILIARY["positive-gap-order"] = ("正の差と順序", ("m ∈ ω", "k ∈ ω"), "m ∈ m + succ(k)")
for name, symbol, label in (("add", "+", "加法"), ("mul", "·", "乗法")):
    body = f"∃ n. ∃ m. (n ∈ ω ∧ (m ∈ ω ∧ q = ⟨,⟩(⟨,⟩(n, m), n {symbol} m)))"
    AUXILIARY[name + "-binary-bound"] = (f"{label}の二項グラフの範囲", (),
        f"∀ q. (({body}) → q ∈ (ω × ω) × ω)")
    AUXILIARY[name + "-binary-graph"] = (f"{label}の二項グラフの所属", (), f"∀ q. (q ∈ {graph(body)} ↔ ({body}))")
STATEMENTS = REQUESTED | {key: ("自然数:" + name, premises, result)
                          for key, (name, premises, result) in AUXILIARY.items()}
THEOREM_NAMES = tuple(name for name, _, _ in STATEMENTS.values())
AXIOM_NAMES = tuple(f"{name} 定義公理" for name, *_ in DEFINITIONS)


def register_definitions(session):
    symbols, formulas = SymbolService(session), FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    for name, params, body, latex, precedence in DEFINITIONS:
        key = f"dem.public.arithmetic::{name}"
        definition = definitions.register(
            FunctionDefinitionInput(name, tuple(get_variable(session, p).id for p in params),
                                    formulas.register(formulas.parse_text(body)[0]).id,
                                    latex_template=latex),
            public_id_keys=DefinitionPublicIdKeys(key, key, key),
        )
        if precedence is not None:
            symbols.set_notation(definition.new_symbol_id, "infix", precedence)


def seed_public_arithmetic(session):
    if completed(session, THEOREM_NAMES, AXIOM_NAMES, (), tuple(name for name, *_ in DEFINITIONS)):
        return
    register_definitions(session)
    proofs = ArithmeticProofs(session)
    proofs.seed_graph_rules()
    proofs.seed_recursions()
    proofs.seed_addition()
    proofs.seed_multiplication()
    proofs.seed_powers()
    proofs.seed_zero_factors()
    proofs.seed_order_arithmetic()
    proofs.seed_binary_graphs()
    proofs.seed_arithmetic_monoids()


class ArithmeticProofs(NaturalProofs):
    extra_logic = {}

    def __init__(self, session):
        super().__init__(session)
        self.package = PACKAGE
        self.omega, self.zero, self.one, self.v = map(self.atom, ("ω", "0", "1", "v"))

    def end_arithmetic(self, key):
        name, premises, result = STATEMENTS[key]
        return self.finish(name, self.parse(result), premises=tuple(map(self.parse, premises)))

    def at(self, key, *args, props=None, **terms):
        return self.cite(STATEMENTS[key][0], props=props, terms=terms, args=args)

    def values(self, *lines):
        return [self.parts(self.tokens(line))[0] for line in lines]

    def prod_mem(self, X, Y, sx, sy, mx, my):
        x, y = self.values(mx, my)
        statement = self.named(11, sx, sy, self.purity(mx), self.purity(my), X=X, Y=Y, a=x, b=y)
        return self.iff_out(statement, self.pair(mx, my), True)

    def graph_value(self, X, Y, sx, sy, mp, member, value, edge):
        x, y = self.values(member, value)
        f = self.parts(self.tokens(mp))[0]
        rule = self.named(35, sx, sy, mp, member, f=f, X=X, Y=Y, x=x, y=y)
        return self.iff_out(rule, self.pair(value, edge))

    def subst_into(self, eq, fact, predicate):
        return self.transport(eq, fact, "v", predicate)

    def close_over(self, binders, assumptions, result):
        result = self.close_many(assumptions, result)
        for binder in reversed(binders):
            result = self.gen(result, binder)
        return result

    def witness_unique(self, predicate, name, witness, fact, uniqueness):
        return self.cite("一意存在:導入", props={"φ¹": (predicate, (name,))},
                         terms={"t": witness}, args=(fact, uniqueness))

    def graph_set(self, X, Y, sx, sy, bound):
        q = self.atom("q")
        area = self.op("×", X, Y)
        pred = self.op("φ¹", q)
        section = self.conj(self.member(q, area), pred)
        p = self.assume(pred)
        forward = self.close(p, self.pair(self.mp(self.ui(bound, q), p), p))
        s = self.assume(section)
        reverse = self.close(s, self.right(s))
        equal = self.equivalent_comps(pred, section, "q", self.gen(self.iff_in(forward, reverse), "q"))
        separation = self.ax("ZF分出公理図式", {"φ¹": (pred, ("q",))})
        set_section = self.mp(self.ui(separation, area), self.named(9, sx, sy, X=X, Y=Y))
        return self.subst_into(self.sym(equal), set_section, self.isset(self.v))

    def seed_graph_rules(self):
        X, Y, q, x, y, z = map(self.atom, ("X", "Y", "q", "x", "y", "z"))
        value = self.parse(GRAPH)
        pred = self.op("φ¹", q)
        sx, sy, bound = self.begin_arithmetic("graph")
        set_graph = self.graph_set(X, Y, sx, sy, bound)
        raw = self.comp_membership(pred, "q", set_graph, q)
        member = self.assume(self.member(q, value))
        forward = self.close(member, self.right(self.iff_out(raw, member)))
        claim = self.assume(pred)
        element = self.membership_exists(self.mp(self.ui(bound, q), claim))
        reverse = self.close(claim, self.iff_out(raw, self.pair(element, claim), True))
        self.gen(self.iff_in(forward, reverse), "q")
        self.end_arithmetic("graph")

        sx, sy, bound, fibers = self.begin_arithmetic("map")
        set_graph = self.graph_set(X, Y, sx, sy, bound)
        membership = self.at("graph", sx, sy, bound)
        member = self.assume(self.member(q, value))
        bounded = self.mp(self.ui(bound, q), self.iff_out(self.ui(membership, q), member))
        area = self.op("×", X, Y)
        subset = self.subset_in(value, area, self.close_over(("q",), (member,), bounded))
        relation = self.iff_out(self.definition("IsRelation", value, X, Y),
                                self.pair(set_graph, subset), True)

        in_X = self.assume(self.member(x, X))
        unique = self.mp(self.ui(fibers, x), in_X)
        def property_at(term, in_graph):
            edge = self.ordered(x, term)
            return self.conj(self.member(term, Y),
                             self.member(edge, value) if in_graph else self.op("φ¹", edge))

        def convert(witness, term, into_graph):
            rule = self.ui(membership, self.ordered(x, term))
            return self.pair(self.left(witness), self.iff_out(rule, self.right(witness), into_graph))

        old_pred = {"φ¹": (property_at(y, False), ("y",))}
        exists = self.cite("一意存在:存在", props=old_pred, args=(unique,))
        witness = self.assume(self.opened(self.tokens(exists), "y"))
        candidate = self.assume(property_at(z, True))
        old_candidate = convert(candidate, z, False)
        equality = self.cite("一意存在:一意性", props=old_pred, terms={"y": z, "t": y},
                             args=(unique, old_candidate, witness))
        unique_graph = self.witness_unique(property_at(z, True), "z", y, convert(witness, y, True),
                                           self.close_over(("z",), (candidate,), equality))
        total = self.close_over(("x",), (in_X,), self.ee(exists, "y", witness, unique_graph))
        self.iff_out(self.definition("IsMap", value, X, Y), self.pair(relation, total), True)
        self.end_arithmetic("map")

    def unary_graph(self, key, premise, closure, output):
        x, y, z, q = map(self.atom, ("x", "y", "z", "q"))
        sx = self.nt(4)
        body = self.some("y", self.conj(self.nat(y), self.eq(q, self.ordered(y, output(y)))))
        schema = {"φ¹": (body, ("q",))}
        domain = {"X": self.omega, "Y": self.omega}
        value = self.comp("q", body)
        if key.endswith("-graph") or key.endswith("-map"):
            witness_exists = self.assume(body)
            witness = self.assume(self.opened(body, "y"))
            ny = self.left(witness)
            pair_in = self.prod_mem(self.omega, self.omega, sx, sx, ny, closure(ny))
            in_area = self.subst_into(self.sym(self.right(witness)), pair_in,
                                      self.member(self.v, self.op("×", self.omega, self.omega)))
            bound = self.close_over(("q",), (witness_exists,), self.ee(witness_exists, "y", witness, in_area))
            if key.endswith("-graph"):
                return self.at("graph", sx, sx, bound, props=schema, **domain)

        def witness_at(term, nt):
            identical = self.refl(self.ordered(term, output(term)))
            condition = self.replace(body, q=self.ordered(term, output(term)))
            return self.ei(self.pair(nt, identical), "y", self.opened(condition, "y"), term)

        if key.endswith("-map"):
            nx = self.assume(self.nat(x))
            w = self.atom("w")
            point = self.conj(self.nat(w), self.replace(body, q=self.ordered(x, w)))
            candidate = self.assume(self.replace(point, w=z))
            exists = self.right(candidate)
            wit = self.assume(self.opened(self.tokens(exists), "y"))
            e = self.right(wit)
            ny, nz = self.left(wit), self.left(candidate)
            set_x, set_z, set_y, set_out = map(self.purity, (nx, nz, ny, closure(ny)))
            coordinate = self.cite(ZF[10], args=(set_x, set_z, set_y, set_out, e),
                                   terms={"a": x, "b": z, "c": y, "d": output(y)})
            same_input, same_output = self.left(coordinate), self.right(coordinate)
            result = self.subst_into(self.sym(same_input), same_output, self.eq(z, output(self.v)))
            only = self.close_over(("z",), (candidate,), self.ee(exists, "y", wit, result))
            hit = self.pair(closure(nx), witness_at(x, nx))
            unique = self.witness_unique(point, "w", output(x), hit, only)
            total = self.close_over(("x",), (nx,), unique)
            return self.at("map", sx, sx, bound, total, props=schema, **domain)

        nx = premise[-1]
        result = output(x)
        edge = self.iff_out(self.ui(self.at(key.replace("-value", "-graph"), *premise[:-1]),
                                    self.ordered(x, result)), witness_at(x, nx), True)
        step_map = self.at(key.replace("-value", "-map"), *premise[:-1])
        return self.graph_value(self.omega, self.omega, sx, sx, step_map, nx, closure(nx), edge)

    def seed_recursions(self):
        self.begin_arithmetic("C0")
        zero_in = self.nt(7)
        succ_in = self.nt(8, zero_in, n=self.zero)
        self.subst_into(self.sym(self.definition("1")), succ_in, self.nat(self.v))
        self.end_arithmetic("C0")

        n, m = map(self.atom, ("n", "m"))
        for index, (key, (symbol, init, result, closed)) in enumerate(UNARY.items(), 1):
            for suffix in ("-graph", "-map", "-value"):
                lemma = key + suffix
                premise = self.begin_arithmetic(lemma)
                def output(t):
                    return self.replace(self.parse(result), y=t)
                def closure(member):
                    term, = self.values(member)
                    if closed is None:
                        return self.nt(8, member, n=term)
                    return self.at(closed, member, premise[0], n=term, m=n)
                self.unary_graph(lemma, premise, closure, output)
                self.end_arithmetic(lemma)

            initial = self.parse(init)
            step_map = self.parse(graph(f"∃ y. (y ∈ ω ∧ q = ⟨,⟩(y, {result}))"))

            def recursion(rule, premises, *more, terms=None):
                sx = self.nt(4)
                na = {"n": lambda: premises[0], "0": lambda: self.nt(7), "1": lambda: self.at("C0")}[init]()
                mp = self.at(key + "-map", *(premises[:1] if closed else ()))
                g = {"X": self.omega, "a": initial, "g": step_map}
                return self.cite(RECURSION_STATEMENTS[rule][0], terms=g | (terms or {}),
                                 args=(sx, na, mp, *more))

            rec = self.op("rec", self.omega, initial, step_map)
            ckey = f"C{index}"
            premise = self.begin_arithmetic(ckey)
            sx = self.nt(4)
            mapped = recursion("R2", premise)
            in_omega = self.left(self.named(34, sx, sx, mapped, premise[1],
                                            f=rec, X=self.omega, Y=self.omega, x=m))
            self.subst_into(self.sym(self.definition(symbol, n, m)), in_omega, self.nat(self.v))
            self.end_arithmetic(ckey)

            zero_key = f"D{2 * index - 1}"
            premise = self.begin_arithmetic(zero_key)
            self.trans(self.definition(symbol, n, self.zero), recursion("R3", premise))
            self.end_arithmetic(zero_key)

            succ_key = f"D{2 * index}"
            premise = self.begin_arithmetic(succ_key)
            current = self.op(symbol, n, m)
            base = self.definition(symbol, n, self.succ(m))
            recurrence = recursion("R4", premise, premise[1], terms={"n": m})
            mixed = self.trans(base, recurrence)
            step = self.subst_into(self.sym(self.definition(symbol, n, m)), mixed,
                                   self.eq(self.op(symbol, n, self.succ(m)), self.op("ev", step_map, self.v)))
            closed_value = self.at(ckey, *premise)
            unfolded = self.at(key + "-value", *(premise[:1] if closed else ()), closed_value, x=current)
            self.trans(step, unfolded)
            self.end_arithmetic(succ_key)

    def begin_arithmetic(self, key):
        self.natural_lines = {}
        lines = self.start(tuple(map(self.parse, STATEMENTS[key][1])))
        for line in lines:
            token = self.tokens(line)
            if token[0] == self.atom("∈")[0] and self.parts(token)[1] == self.omega:
                self.natural_lines[tuple(self.parts(token)[0])] = line
        return lines

    def term(self, value):
        return self.parse(value) if isinstance(value, str) else value

    def natural(self, value):
        term = self.term(value)
        key = tuple(term)
        if key not in self.natural_lines:
            if term == self.zero:
                proof = self.nt(7)
            elif term == self.one:
                proof = self.at("C0")
            elif term[0] == self.atom("succ")[0]:
                x, = self.parts(term)
                proof = self.nt(8, self.natural(x), n=x)
            else:
                rule = {self.symbols[op].id: code for op, code in (("+", "C1"), ("·", "C2"), ("^", "C3"))}
                if term[0].symbol_id not in rule:
                    raise ValueError(f"Missing natural-number premise for {self.fs.print_text(term)}")
                x, y = self.parts(term)
                proof = self.at(rule[term[0].symbol_id], self.natural(x), self.natural(y), n=x, m=y)
            self.natural_lines[key] = proof
        return self.natural_lines[key]

    def law(self, code, *values):
        _, premises, _ = STATEMENTS[code]
        terms = dict(zip(("n", "m", "k"), map(self.term, values)))
        arguments = [self.natural(terms[premise[0]]) for premise in premises]
        return self.at(code, *arguments, **terms)

    def lift(self, line, context):
        left, right = self.parts(self.tokens(line))
        term = self.parse(context)
        return self.subst_into(line, self.refl(self.replace(term, v=left)),
                               self.eq(self.replace(term, v=left), term))

    def chain(self, *lines):
        result, *tail = lines
        for line in tail:
            result = self.trans(result, line)
        return result

    def induction(self, variable, proposition, initial, successor):
        term = self.atom(variable)
        parameter = self.parse(proposition)
        base = initial()
        member = self.assume(self.nat(term))
        facts = self.natural_lines.copy()
        self.natural_lines[tuple(term)] = member
        ih = self.assume(parameter)
        step = self.close_over((variable,), (member, ih), successor(ih))
        self.natural_lines = facts
        universal = self.nt(10, base, step, props={"φ¹": (parameter, (variable,))})
        return self.mp(self.ui(universal, term), self.natural(term))

    def seed_addition(self):
        self.begin_arithmetic("A1")
        self.induction("n", "0 + n = n",
                       lambda: self.law("D1", "0"),
                       lambda ih: self.chain(self.law("D2", "0", "n"), self.lift(ih, "succ(v)")))
        self.end_arithmetic("A1")

        self.begin_arithmetic("A2")
        self.induction("n", "succ(m) + n = succ(m + n)",
            lambda: self.chain(self.law("D1", "succ(m)"), self.sym(self.lift(self.law("D1", "m"), "succ(v)"))),
            lambda ih: self.chain(self.law("D2", "succ(m)", "n"), self.lift(ih, "succ(v)"),
                                  self.sym(self.lift(self.law("D2", "m", "n"), "succ(v)"))))
        self.end_arithmetic("A2")

        self.begin_arithmetic("A3")
        self.chain(self.lift(self.definition("1"), "n + v"), self.law("D2", "n", "0"),
                   self.lift(self.law("D1", "n"), "succ(v)"))
        self.end_arithmetic("A3")

        self.begin_arithmetic("A4")
        self.induction("k", "(n + m) + k = n + (m + k)",
            lambda: self.chain(self.law("D1", "n + m"), self.sym(self.lift(self.law("D1", "m"), "n + v"))),
            lambda ih: self.chain(self.law("D2", "n + m", "k"), self.lift(ih, "succ(v)"),
                                  self.sym(self.law("D2", "n", "m + k")),
                                  self.sym(self.lift(self.law("D2", "m", "k"), "n + v"))))
        self.end_arithmetic("A4")

        self.begin_arithmetic("A5")
        self.induction("m", "n + m = m + n",
            lambda: self.chain(self.law("D1", "n"), self.sym(self.law("A1", "n"))),
            lambda ih: self.chain(self.law("D2", "n", "m"), self.lift(ih, "succ(v)"),
                                  self.sym(self.law("A2", "n", "m"))))
        self.end_arithmetic("A5")

        *_, premise = self.begin_arithmetic("A6")
        def base():
            equation = self.assume(self.parse("n + 0 = m + 0"))
            return self.close(equation, self.chain(self.sym(self.law("D1", "n")), equation, self.law("D1", "m")))
        def step(ih):
            equation = self.assume(self.parse("n + succ(k) = m + succ(k)"))
            equal_succ = self.chain(self.sym(self.law("D2", "n", "k")), equation, self.law("D2", "m", "k"))
            a, b = self.parse("n + k"), self.parse("m + k")
            equal = self.nt(15, self.natural(a), self.natural(b), equal_succ, k=a, n=b)
            return self.close(equation, self.mp(ih, equal))
        result = self.induction("k", "n + k = m + k → n = m", base, step)
        self.mp(result, premise)
        self.end_arithmetic("A6")

    def seed_multiplication(self):
        self.begin_arithmetic("M1")
        self.induction("n", "0 · n = 0",
            lambda: self.law("D3", "0"),
            lambda ih: self.chain(self.law("D4", "0", "n"), self.lift(ih, "v + 0"), self.law("D1", "0")))
        self.end_arithmetic("M1")

        self.begin_arithmetic("M2")
        self.induction("n", "1 · n = n",
            lambda: self.law("D3", "1"),
            lambda ih: self.chain(self.law("D4", "1", "n"), self.lift(ih, "v + 1"), self.law("A3", "n")))
        self.end_arithmetic("M2")

        self.begin_arithmetic("M3")
        self.chain(self.lift(self.definition("1"), "n · v"), self.law("D4", "n", "0"),
                   self.lift(self.law("D3", "n"), "v + n"), self.law("A1", "n"))
        self.end_arithmetic("M3")

        self.begin_arithmetic("M4")
        self.induction("k", "n · (m + k) = (n · m) + (n · k)",
            lambda: self.chain(self.lift(self.law("D1", "m"), "n · v"),
                               self.sym(self.law("D1", "n · m")),
                               self.sym(self.lift(self.law("D3", "n"), "(n · m) + v"))),
            lambda ih: self.chain(self.lift(self.law("D2", "m", "k"), "n · v"),
                                  self.law("D4", "n", "m + k"), self.lift(ih, "v + n"),
                                  self.law("A4", "n · m", "n · k", "n"),
                                  self.sym(self.lift(self.law("D4", "n", "k"), "(n · m) + v"))))
        self.end_arithmetic("M4")

        self.begin_arithmetic("mul-left-successor")
        self.induction("n", "succ(m) · n = (m · n) + n",
            lambda: self.chain(self.law("D3", "succ(m)"), self.sym(self.law("D1", "0")),
                               self.sym(self.lift(self.law("D3", "m"), "v + 0"))),
            lambda ih: self.chain(self.law("D4", "succ(m)", "n"), self.lift(ih, "v + succ(m)"),
                                  self.law("A4", "m · n", "n", "succ(m)"),
                                  self.lift(self.law("D2", "n", "m"), "(m · n) + v"),
                                  self.lift(self.lift(self.law("A5", "n", "m"), "succ(v)"), "(m · n) + v"),
                                  self.law("D2", "m · n", "m + n"),
                                  self.sym(self.lift(self.law("A4", "m · n", "m", "n"), "succ(v)")),
                                  self.sym(self.law("D2", "(m · n) + m", "n")),
                                  self.lift(self.sym(self.law("D4", "m", "n")), "v + succ(n)")))
        self.end_arithmetic("mul-left-successor")

        self.begin_arithmetic("M7")
        self.induction("m", "n · m = m · n",
            lambda: self.chain(self.law("D3", "n"), self.sym(self.law("M1", "n"))),
            lambda ih: self.chain(self.law("D4", "n", "m"), self.lift(ih, "v + n"),
                                  self.sym(self.law("mul-left-successor", "n", "m"))))
        self.end_arithmetic("M7")

        self.begin_arithmetic("M5")
        self.chain(self.law("M7", "n + m", "k"), self.law("M4", "k", "n", "m"),
                   self.lift(self.law("M7", "k", "n"), "v + (k · m)"),
                   self.lift(self.law("M7", "k", "m"), "(n · k) + v"))
        self.end_arithmetic("M5")

        self.begin_arithmetic("M6")
        self.induction("k", "(n · m) · k = n · (m · k)",
            lambda: self.chain(self.law("D3", "n · m"), self.sym(self.law("D3", "n")),
                               self.sym(self.lift(self.law("D3", "m"), "n · v"))),
            lambda ih: self.chain(self.law("D4", "n · m", "k"), self.lift(ih, "v + (n · m)"),
                                  self.sym(self.law("M4", "n", "m · k", "m")),
                                  self.sym(self.lift(self.law("D4", "m", "k"), "n · v"))))
        self.end_arithmetic("M6")

    def seed_powers(self):
        self.begin_arithmetic("P1")
        self.chain(self.lift(self.definition("1"), "n ^ v"), self.law("D6", "n", "0"),
                   self.lift(self.law("D5", "n"), "v · n"), self.law("M2", "n"))
        self.end_arithmetic("P1")

        self.begin_arithmetic("P2")
        self.induction("k", "n ^ (m + k) = (n ^ m) · (n ^ k)",
            lambda: self.chain(self.lift(self.law("D1", "m"), "n ^ v"),
                               self.sym(self.law("M3", "n ^ m")),
                               self.sym(self.lift(self.law("D5", "n"), "(n ^ m) · v"))),
            lambda ih: self.chain(self.lift(self.law("D2", "m", "k"), "n ^ v"),
                                  self.law("D6", "n", "m + k"), self.lift(ih, "v · n"),
                                  self.law("M6", "n ^ m", "n ^ k", "n"),
                                  self.sym(self.lift(self.law("D6", "n", "k"), "(n ^ m) · v"))))
        self.end_arithmetic("P2")

        self.begin_arithmetic("mul-interchange")
        self.chain(self.law("M6", "n", "m", "k · y"),
                   self.sym(self.lift(self.law("M6", "m", "k", "y"), "n · v")),
                   self.lift(self.lift(self.law("M7", "m", "k"), "v · y"), "n · v"),
                   self.lift(self.law("M6", "k", "m", "y"), "n · v"),
                   self.sym(self.law("M6", "n", "k", "m · y")))
        self.end_arithmetic("mul-interchange")

        self.begin_arithmetic("P3")
        self.induction("k", "(n · m) ^ k = (n ^ k) · (m ^ k)",
            lambda: self.chain(self.law("D5", "n · m"), self.sym(self.law("M3", "1")),
                               self.sym(self.lift(self.law("D5", "n"), "v · 1")),
                               self.sym(self.lift(self.law("D5", "m"), "(n ^ 0) · v"))),
            lambda ih: self.chain(self.law("D6", "n · m", "k"), self.lift(ih, "v · (n · m)"),
                                  self.at("mul-interchange", *(self.natural(t) for t in ("n ^ k", "m ^ k", "n", "m")),
                                          n=self.parse("n ^ k"), m=self.parse("m ^ k"), k=self.atom("n"), y=self.atom("m")),
                                  self.sym(self.lift(self.law("D6", "n", "k"), "v · ((m ^ k) · m)")),
                                  self.sym(self.lift(self.law("D6", "m", "k"), "(n ^ succ(k)) · v"))))
        self.end_arithmetic("P3")

        self.begin_arithmetic("P4")
        self.induction("k", "(n ^ m) ^ k = n ^ (m · k)",
            lambda: self.chain(self.law("D5", "n ^ m"), self.sym(self.law("D5", "n")),
                               self.sym(self.lift(self.law("D3", "m"), "n ^ v"))),
            lambda ih: self.chain(self.law("D6", "n ^ m", "k"), self.lift(ih, "v · (n ^ m)"),
                                  self.sym(self.law("P2", "n", "m · k", "m")),
                                  self.sym(self.lift(self.law("D4", "m", "k"), "n ^ v"))))
        self.end_arithmetic("P4")

    def seed_zero_factors(self):
        nn, mn, zero_value = self.begin_arithmetic("M8")
        n, m, a, b = map(self.atom, ("n", "m", "a", "b"))
        result = self.parse(STATEMENTS["M8"][2])
        n_cases = self.nt(12, nn)
        m_cases = self.nt(12, mn, n=m)
        n_zero = self.assume(self.eq(n, self.zero))
        m_zero = self.assume(self.eq(m, self.zero))
        n_is_successor = self.assume(self.parts(self.tokens(n_cases))[1])
        m_is_successor = self.assume(self.parts(self.tokens(m_cases))[1])
        n_witness = self.assume(self.opened(self.tokens(n_is_successor), "a"))
        m_witness = self.assume(self.opened(self.tokens(m_is_successor), "b"))
        an, bn = self.left(n_witness), self.left(m_witness)
        self.natural_lines[tuple(a)] = an
        self.natural_lines[tuple(b)] = bn
        mul = self.parse("n · b")
        successor = self.chain(
            self.lift(self.right(m_witness), "n · v"),
            self.law("D4", "n", "b"),
            self.lift(self.right(n_witness), "(n · b) + v"),
            self.law("D2", "n · b", "a"),
        )
        successor_is_zero = self.trans(self.sym(successor), zero_value)
        nonzero_term = self.op("+", mul, a)
        nonzero = self.nt(11, self.natural(nonzero_term), n=nonzero_term)
        impossible = self.explode(self.not_out(nonzero, successor_is_zero), result)
        both_successors = self.ee(n_is_successor, "a", n_witness,
                                  self.ee(m_is_successor, "b", m_witness, impossible))
        right_case = self.cases(m_cases, self.close(m_zero, self.or_in(m_zero, self.eq(n, self.zero), True)),
                                self.close(m_is_successor, both_successors))
        self.cases(n_cases, self.close(n_zero, self.or_in(n_zero, self.eq(m, self.zero))),
                   self.close(n_is_successor, right_case))
        self.end_arithmetic("M8")

    def seed_order_arithmetic(self):
        m, n, k, a = map(self.atom, ("m", "n", "k", "a"))

        def positive_gap(term):
            return self.some("k", self.conj(self.nat(k), self.eq(term, self.op("+", m, self.succ(k)))))

        def exists_gap(n_term, witness, equality):
            condition = self.opened(positive_gap(n_term), "k")
            return self.ei(self.pair(self.natural(witness), equality), "k", condition, witness)

        self.begin_arithmetic("order-gap")
        def base():
            given = self.assume(self.member(m, self.zero))
            return self.close(given, self.explode(self.zero_false(given), positive_gap(self.zero)))

        def step(ih):
            succ_n = self.succ(n)
            given = self.assume(self.member(m, succ_n))
            membership = self.ui(self.nt(2, self.purity(self.natural(n)), a=n), m)
            disjunction = self.iff_out(membership, given)
            below = self.assume(self.member(m, n))
            gap = self.mp(ih, below)
            witness = self.assume(self.opened(self.tokens(gap), "a"))
            self.natural_lines[tuple(a)] = self.left(witness)
            grown = self.chain(self.lift(self.right(witness), "succ(v)"),
                               self.sym(self.law("D2", "m", "succ(a)")))
            from_below = self.ee(gap, "a", witness, exists_gap(succ_n, self.succ(a), grown))
            same = self.assume(self.eq(m, n))
            from_same = self.chain(self.lift(self.sym(same), "succ(v)"),
                                   self.sym(self.lift(self.law("D1", "m"), "succ(v)")),
                                   self.sym(self.law("D2", "m", "0")))
            return self.close(given, self.cases(disjunction, self.close(below, from_below),
                                                 self.close(same, exists_gap(succ_n, self.zero, from_same))))

        implication = self.induction("n", "m ∈ n → (∃ k. (k ∈ ω ∧ n = m + succ(k)))", base, step)
        self.mp(implication, 2)
        self.end_arithmetic("order-gap")

        self.begin_arithmetic("positive-gap-order")
        def base_order():
            result = self.nt(3, self.purity(self.natural(m)), a=m)
            equal = self.chain(self.law("D2", "m", "0"), self.lift(self.law("D1", "m"), "succ(v)"))
            return self.subst_into(self.sym(equal), result, self.member(m, self.v))

        def step_order(ih):
            former = self.parse("m + succ(k)")
            nf = self.natural(former)
            succ_former = self.nt(8, nf, n=former)
            transitive = self.nt(13, succ_former, n=self.succ(former))
            member = self.apply(self.uis(transitive, m, former), ih, self.self_successor(nf))
            recurrence = self.law("D2", "m", "succ(k)")
            return self.subst_into(self.sym(recurrence), member, self.member(m, self.v))

        self.induction("k", "m ∈ m + succ(k)", base_order, step_order)
        self.end_arithmetic("positive-gap-order")

        nm, nn = self.begin_arithmetic("O1")
        below = self.assume(self.member(m, n))
        forward = self.close(below, self.at("order-gap", nm, nn, below))
        gap = self.assume(positive_gap(n))
        witness = self.assume(self.opened(self.tokens(gap), "a"))
        below_sum = self.at("positive-gap-order", nm, self.left(witness), k=a)
        below_n = self.subst_into(self.sym(self.right(witness)), below_sum, self.member(m, self.v))
        reverse = self.close(gap, self.ee(gap, "a", witness, below_n))
        self.iff_in(forward, reverse)
        self.end_arithmetic("O1")

        nn, nm, nk, below = self.begin_arithmetic("O2")
        gap = self.iff_out(self.at("O1", nm, nn), below)
        witness = self.assume(self.opened(self.tokens(gap), "a"))
        na = self.left(witness)
        self.natural_lines[tuple(a)] = na
        equality = self.chain(self.lift(self.right(witness), "v + k"),
                              self.law("A4", "m", "succ(a)", "k"),
                              self.lift(self.law("A5", "succ(a)", "k"), "m + v"),
                              self.sym(self.law("A4", "m", "k", "succ(a)")))
        smaller, larger = self.parse("m + k"), self.parse("n + k")
        candidate = self.some("a", self.conj(self.nat(a), self.eq(larger, self.op("+", smaller, self.succ(a)))))
        new_gap = self.ei(self.pair(na, equality), "a", self.opened(candidate, "a"), a)
        order = self.at("O1", self.natural(smaller), self.natural(larger), m=smaller, n=larger)
        self.ee(gap, "a", witness, self.iff_out(order, new_gap, True))
        self.end_arithmetic("O2")

    def pair_components(self, equality, *guards):
        left, right = self.parts(self.tokens(equality))
        a, b = self.parts(left)
        c, d = self.parts(right)
        return self.cite(ZF[10], args=(*guards, equality), terms={"a": a, "b": b, "c": c, "d": d})

    def binary_graph_body(self, symbol, q):
        a, b = map(self.atom, ("r", "s"))
        return self.some("r", self.some("s", self.conj(
            self.nat(a), self.conj(self.nat(b), self.eq(q, self.ordered(self.ordered(a, b), self.op(symbol, a, b)))),
        )))

    def binary_graph_hit(self, symbol, a, b, ma, mb, input_term, input_eq):
        result = self.op(symbol, a, b)
        pair = self.ordered(input_term, result)
        equality = self.refl(pair)
        if input_eq is not None:
            equality = self.subst_into(input_eq, equality,
                                       self.eq(pair, self.ordered(self.v, result)))
        body = self.binary_graph_body(symbol, pair)
        first = self.replace(self.opened(body, "r"), r=a)
        inner = self.ei(self.pair(ma, self.pair(mb, equality)), "d", self.opened(first, "d"), b)
        return self.ei(inner, "r", self.opened(body, "r"), a)

    def seed_binary_graphs(self):
        q, x, z, a, b, c, d, n, m = map(self.atom, ("q", "x", "z", "a", "b", "c", "d", "n", "m"))
        domain = self.op("×", self.omega, self.omega)
        for index, (symbol, name) in enumerate((("+", "Add"), ("·", "Mul")), 1):
            operation = self.atom(name)
            key = name.lower() + "-binary-graph"
            body = self.binary_graph_body(symbol, q)
            graph_term = self.comp("q", body)
            schema = {"φ¹": (body, ("q",))}
            sets = {"X": domain, "Y": self.omega}
            def closure(ma, mb):
                first, second = self.values(ma, mb)
                return self.at(f"C{index}", ma, mb, n=first, m=second)

            bound_key = name.lower() + "-binary-bound"
            for code in (bound_key, key, f"G{index}"):
                self.begin_arithmetic(code)
                sz = self.nt(4)
                sx = self.named(9, sz, sz, X=self.omega, Y=self.omega)

                if code == bound_key:
                    given = self.assume(body)
                    first = self.assume(self.opened(body, "a"))
                    witness = self.assume(self.opened(self.tokens(first), "b"))
                    ma, mb, equal = self.left(witness), self.left(self.right(witness)), self.right(self.right(witness))
                    mem_pair = self.prod_mem(self.omega, self.omega, sz, sz, ma, mb)
                    mem_edge = self.prod_mem(domain, self.omega, sx, sz, mem_pair, closure(ma, mb))
                    bounded = self.subst_into(self.sym(equal), mem_edge, self.member(self.v, self.op("×", domain, self.omega)))
                    bound = self.close_over(("q",), (given,), self.ee(given, "a", first, self.ee(first, "b", witness, bounded)))
                    self.end_arithmetic(code)
                    continue
                bound = self.at(bound_key)
                if code == key:
                    self.at("graph", sx, sz, bound, props=schema, **sets)
                    self.end_arithmetic(code)
                    continue

                in_domain = self.assume(self.member(x, domain))
                representation = self.iff_out(self.ui(self.named(10, sz, sz, X=self.omega, Y=self.omega), x), in_domain)
                first_coord = self.assume(self.opened(self.tokens(representation), "a"))
                both_coords = self.assume(self.opened(self.tokens(first_coord), "b"))
                ma, mb, x_eq = self.left(both_coords), self.left(self.right(both_coords)), self.right(self.right(both_coords))
                candidate_body = self.conj(self.nat(z), self.binary_graph_body(symbol, self.ordered(x, z)))
                candidate = self.assume(candidate_body)
                mem_z, represented = self.left(candidate), self.right(candidate)
                c_exists = self.assume(self.opened(self.tokens(represented), "c"))
                d_exists = self.assume(self.opened(self.tokens(c_exists), "d"))
                mc, md, coord_eq = self.left(d_exists), self.left(self.right(d_exists)), self.right(self.right(d_exists))
                sc, sd = self.purity(mc), self.purity(md)
                coordinate = self.pair_components(coord_eq, self.purity(in_domain), self.purity(mem_z),
                                                  self.set_ordered(c, d),
                                                  self.purity(closure(mc, md)))
                same_input = self.trans(self.sym(x_eq), self.left(coordinate))
                inputs = self.pair_components(same_input, self.purity(ma), self.purity(mb), sc, sd)
                output = self.subst_into(self.sym(self.left(inputs)), self.right(coordinate),
                                         self.eq(z, self.op(symbol, self.v, d)))
                output = self.subst_into(self.sym(self.right(inputs)), output,
                                         self.eq(z, self.op(symbol, a, self.v)))
                uniqueness = self.ee(represented, "c", c_exists, self.ee(c_exists, "d", d_exists, output))
                uniqueness = self.close_over(("z",), (candidate,), uniqueness)
                hit = self.binary_graph_hit(symbol, a, b, ma, mb, x, x_eq)
                unique = self.witness_unique(candidate_body, "z", self.op(symbol, a, b),
                                             self.pair(closure(ma, mb), hit), uniqueness)
                fibers = self.ee(representation, "a", first_coord, self.ee(first_coord, "b", both_coords, unique))
                fibers = self.close_over(("x",), (in_domain,), fibers)
                mapped = self.at("map", sx, sz, bound, fibers, props=schema, **sets)
                self.subst_into(self.sym(self.definition(name)), mapped, self.op("IsMap", self.v, domain, self.omega))
                self.end_arithmetic(code)

            code = f"G{index + 2}"
            mn, mm = self.begin_arithmetic(code)
            sz = self.nt(4)
            sx = self.named(9, sz, sz, X=self.omega, Y=self.omega)
            input_term = self.ordered(n, m)
            output = self.op(symbol, n, m)
            pair = self.ordered(input_term, output)
            hit = self.binary_graph_hit(symbol, n, m, mn, mm, input_term, None)
            edge = self.iff_out(self.ui(self.at(key), pair), hit, True)
            edge = self.subst_into(self.sym(self.definition(name)), edge, self.member(pair, self.v))
            argument = self.prod_mem(self.omega, self.omega, sz, sz, mn, mm)
            equality = self.graph_value(domain, self.omega, sx, sz, self.at(f"G{index}"),
                                        argument, closure(mn, mm), edge)
            structure = self.op("mag", self.omega, operation)
            graph_set = self.left(self.iff_out(self.definition("IsRelation", operation, domain, self.omega),
                                              self.named(16, self.at(f"G{index}"),
                                                         f=operation, X=domain, Y=self.omega)))
            projection = self.cite("構造:演算", terms={"X": self.omega, "m": operation}, args=(sz, graph_set))
            evaluated = self.op("ev", self.op("Opr", structure), input_term)
            same = self.subst_into(projection, self.refl(evaluated), self.eq(evaluated, self.op("ev", self.v, input_term)))
            self.chain(self.definition("op", structure, n, m), same, equality)
            self.end_arithmetic(code)

    def seed_arithmetic_monoids(self):
        for name, code, identity, associativity, left_identity, right_identity in (
            ("Add", 1, self.zero, "A4", "A1", "D1"), ("Mul", 2, self.one, "M6", "M2", "M3"),
        ):
            operation = self.atom(name)
            structure = self.op("mag", self.omega, operation)
            final = f"G{code + 4}"
            self.begin_arithmetic(final)
            carrier = self.structure_carrier(operation, code)
            associative = self.arithmetic_associativity(structure, carrier, name, code, associativity)
            sz, graph_set = self.arithmetic_structure_sets(operation, code)
            operator = self.cite("構造:演算", terms={"X": self.omega, "m": operation}, args=(sz, graph_set))
            s_carrier = self.subst_into(self.sym(carrier), sz, self.isset(self.v))
            original_map = self.at(f"G{code}")
            adjusted_map = self.subst_into(self.sym(operator), original_map,
                                           self.op("IsMap", self.v, self.op("×", self.omega, self.omega), self.omega))
            adjusted_map = self.subst_into(self.sym(carrier), adjusted_map, self.op(
                "IsMap", self.op("Opr", structure), self.op("×", self.v, self.v), self.v))
            semigroup = self.cite("半群:導入", terms={"G": structure},
                                  args=(s_carrier, adjusted_map, associative))
            self.finish_arithmetic_structure("モノイド:導入", structure, semigroup, carrier, identity, code,
                                             left_identity, right_identity)
            self.end_arithmetic(final)

            final = f"G{code + 6}"
            self.begin_arithmetic(final)
            carrier = self.structure_carrier(operation, code)
            monoid = self.at(f"G{code + 4}")
            semigroup = self.cite("モノイド:半群である", terms={"G": structure}, args=(monoid,))
            self.finish_arithmetic_structure("単位元:特徴づけ", structure, semigroup, carrier, identity, code,
                                             left_identity, right_identity)
            self.end_arithmetic(final)

    def arithmetic_structure_sets(self, operation, code):
        domain = self.op("×", self.omega, self.omega)
        map_ = self.at(f"G{code}")
        relation = self.named(16, map_, f=operation, X=domain, Y=self.omega)
        graph_set = self.left(self.iff_out(self.definition("IsRelation", operation, domain, self.omega), relation))
        return self.nt(4), graph_set

    def structure_carrier(self, operation, code):
        return self.cite("構造:台", terms={"X": self.omega, "m": operation},
                         args=self.arithmetic_structure_sets(operation, code))

    def arithmetic_value(self, code, a, b):
        return self.at(f"G{code + 2}", self.natural(a), self.natural(b), n=a, m=b)

    def remember_carrier_members(self, carrier, structure, names):
        terms = tuple(map(self.atom, names))
        assumptions = tuple(self.assume(self.member(t, self.op("Car", structure))) for t in terms)
        self.natural_lines.update((tuple(t), self.subst_into(carrier, i, self.member(t, self.v)))
                                  for t, i in zip(terms, assumptions, strict=True))
        return terms, assumptions

    def arithmetic_associativity(self, structure, carrier, name, code, associativity):
        (x, y, z), premises = self.remember_carrier_members(carrier, structure, ("x", "y", "z"))
        symbol = "+" if name == "Add" else "·"

        def op(a, b):
            return self.op("op", structure, a, b)

        xy, yz = self.op(symbol, x, y), self.op(symbol, y, z)
        left, right = op(op(x, y), z), op(x, op(y, z))
        left = self.subst_into(self.arithmetic_value(code, x, y), self.refl(left),
                               self.eq(left, op(self.v, z)))
        right = self.subst_into(self.arithmetic_value(code, y, z), self.refl(right),
                                self.eq(right, op(x, self.v)))
        result = self.chain(left, self.arithmetic_value(code, xy, z), self.law(associativity, x, y, z),
                            self.sym(self.arithmetic_value(code, x, yz)), self.sym(right))
        return self.close_over(("x", "y", "z"), premises, result)

    def finish_arithmetic_structure(self, theorem, structure, semigroup, carrier, identity, code,
                                    left_identity, right_identity):
        self.natural_lines = {}
        (x,), premises = self.remember_carrier_members(carrier, structure, ("x",))
        lhs = self.trans(self.arithmetic_value(code, identity, x), self.law(left_identity, x))
        rhs = self.trans(self.arithmetic_value(code, x, identity), self.law(right_identity, x))
        unit_laws = self.close_over(("x",), premises, self.pair(lhs, rhs))
        identity_in = self.subst_into(self.sym(carrier), self.natural(identity), self.member(identity, self.v))
        self.cite(theorem, terms={"G": structure, "u": identity}, args=(semigroup, identity_in, unit_laws))
