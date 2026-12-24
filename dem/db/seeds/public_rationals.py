"""Validated proofs for the integral domain of integers and the field of rationals."""

from contextlib import contextmanager

from dem.db.seeds._variable_pool import ensure_variable
from dem.db.seeds.public_fields import FieldProofs
from dem.db.seeds.public_grothendieck import GrothendieckProofs
from dem.db.seeds.public_integers import IntegerProofs, STATEMENTS as INTEGER_STATEMENTS
from dem.db.seeds.public_ordered_rings import OrderedRingProofs
from dem.db.seeds.public_rationals_data import (
    DENOMINATORS,
    ORDER_Q,
    RATIONAL_DEFINITIONS,
    SOLUTION,
    SQRT_Q,
    STATEMENTS,
    THEOREM_NAMES,
)
from dem.db.seeds.public_set_tools import completed
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService


ORDERED_KEYS = {"ℚ"}


def register_definitions(session):
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    ensure_variable(session, "p")
    for name, kind, parameters, body, latex in RATIONAL_DEFINITIONS:
        birth_name = f"ordered.{name}" if name in ORDERED_KEYS else name
        key = f"dem.public.rationals::{birth_name}"
        formula = formulas.register(formulas.parse_text(body)[0])
        definitions.register(
            kind(name, parameters, formula.id, latex_template=latex),
            public_id_keys=DefinitionPublicIdKeys(key, key, key),
        )


def seed_public_rationals(session):
    names = tuple(name for name, *_ in RATIONAL_DEFINITIONS)
    if completed(session, THEOREM_NAMES, tuple(f"{name} 定義公理" for name in names), (), names):
        return
    register_definitions(session)
    RationalProofs(session).seed()


class RationalProofs(IntegerProofs, FieldProofs):
    def __init__(self, session):
        GrothendieckProofs.__init__(self, session, "rationals")
        self.omega, self.nzero, self.none, self.Z, self.iota, self.pair_mul = map(
            self.atom, ("ω", "0", "1", "ℤ", "ιℤ", "ZPairMul"),
        )
        self.N = self.op("mag", self.omega, self.atom("Add"))
        self.Nmul = self.op("mag", self.omega, self.atom("Mul"))
        self.gr = self.op("Groth", self.N)
        self.rel = self.op("GrRel", self.N)
        self.pairs = self.square(self.omega)
        self.car = self.carrier(self.Z)
        self.red = self.additive_structure(self.Z)
        self.qmul = self.op("QuotOp", self.pair_mul, self.pairs, self.rel)
        self.natural_lines = {}
        self.Q, self.iota_q = map(self.atom, ("ℚ", "ιℚ"))
        self.nz = self.op("NonZero", self.Z)
        self.qrel = self.op("LocRel", self.Z, self.nz)
        self.qpairs = self.op("×", self.car, self.nz)
        self.qfrac = self.op("Frac", self.Z)
        self.qloc = self.op("Loc", self.Z, self.nz)
        self.qmap = self.op("LocMap", self.Z, self.nz)

    def seed(self):
        self.seed_integer_domain()
        self.seed_integer_units()
        self.seed_rational_structure()
        self.seed_rational_embeddings()
        self.seed_rational_universal()
        RationalOrderProofs(self.session, "rationals").seed()

    def begin_rat(self, key):
        premises = self.start(tuple(map(self.parse, STATEMENTS[key][1])))
        self.natural_lines.clear()
        self.remember_naturals(*premises)
        return premises

    def finish_rat(self, key):
        name, premises, conclusion = STATEMENTS[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))
        self.start()

    def rat(self, key, *args, **terms):
        return self.cite(STATEMENTS[key][0], terms=terms, args=args)

    def by_cases(self, disj, on_left, on_right):
        left_tok, right_tok = self.parts(self.tokens(disj))
        return self.cases(disj, self.by_assumption(left_tok, on_left), self.by_assumption(right_tok, on_right))

    def by_assumption(self, formula, derive):
        saved = dict(self.natural_lines)
        try:
            return super().by_assumption(formula, derive)
        finally:
            self.natural_lines = saved

    def using_witness(self, existential, variable, derive):
        saved = dict(self.natural_lines)
        try:
            return super().using_witness(existential, variable, derive)
        finally:
            self.natural_lines = saved

    def or_l(self, fact, other):
        return self.or_in(fact, other, False)

    def or_r(self, other, fact):
        return self.or_in(fact, other, True)

    def natural(self, term):
        key = tuple(term)
        if key not in self.natural_lines:
            if term == self.nzero:
                line = self.nat(7)
            elif term == self.none:
                line = self.arithmetic("C0")
            elif term[0] == self.atom("succ")[0]:
                arg, = self.parts(term)
                line = self.nat(8, self.natural(arg), n=arg)
            else:
                left, right = self.parts(term)
                closure = {self.atom("+")[0]: "C1", self.atom("·")[0]: "C2"}[term[0]]
                line = self.arithmetic(closure, self.natural(left), self.natural(right), n=left, m=right)
            self.natural_lines[key] = line
        return self.natural_lines[key]

    def succ(self, term):
        return self.op("succ", term)

    def qclass(self, a, b):
        return self.op("EqClass", self.qrel, self.ordered(a, b))

    def z_car_set(self):
        return self.algebra(5, self.algebra(12, self.ring("R2", self.integer("Z15"), R=self.Z), G=self.Z), G=self.Z)

    def nz_member(self, term, member_line, nonzero_line):
        return self.iff_out(self.field("NZ2", self.z_car_set(), R=self.Z, x=term),
                            self.pair(member_line, nonzero_line), True)

    def q_class_member(self, a, b, ma, mb, nb):
        dom = self.rat("ZD4")
        comm = self.field("DM1", dom, R=self.Z)
        mult = self.field("NZ3", dom, R=self.Z)
        mb_nz = self.nz_member(b, mb, nb)
        qcls = self.qclass(a, b)
        lr7 = self.field("LR7", comm, mult, R=self.Z, S=self.nz, z=qcls)
        ex_loc = self.nested_witness(
            self.parts(self.tokens(lr7))[1],
            (("e", a), ("h", b)),
            self.conjoin(ma, mb_nz, self.refl(qcls)),
        )
        in_loc = self.iff_out(lr7, ex_loc, True)
        return self.replace(self.sym(self.left(self.rat("Q0"))), in_loc, lambda t: self.member(qcls, t))

    # ------------------------------------------------------------------
    # Section R1: Integral domain of ℤ (ZD1..ZD5)
    # ------------------------------------------------------------------
    def seed_integer_domain(self):
        n, m, p, q, a, b, c, d, x, y, z = map(self.atom, ("n", "m", "p", "q", "a", "b", "c", "d", "x", "y", "z"))
        zero = self.nzero

        # ZD1: trichotomy on ω by successor difference
        mn, mm = self.begin_rat("ZD1")
        target = self.parse(STATEMENTS["ZD1"][2])
        eq_nm, rest = self.parts(target)
        ex_gt, ex_lt = self.parts(rest)
        tri = self.nat(19, mm, mn, k=m, n=n)

        def case_m_lt_n(h):
            ex = self.iff_out(self.arithmetic("O1", mm, mn, m=m, n=n), h)
            return self.or_r(eq_nm, self.or_l(ex, ex_lt))

        def case_rest(h):
            return self.by_cases(
                h,
                lambda eq_mn: self.or_l(self.sym(eq_mn), rest),
                lambda n_lt_m: self.or_r(
                    eq_nm,
                    self.or_r(ex_gt, self.iff_out(self.arithmetic("O1", mn, mm, m=n, n=m), n_lt_m)),
                ),
            )

        self.by_cases(tri, case_m_lt_n, case_rest)
        self.finish_rat("ZD1")

        # ZD2a: succ(p) * c = succ(p) * d ∧ c = d + succ(q) ⊢ ⊥
        mp, mc, md, mq, eq_cd, eq_mul = self.begin_rat("ZD2a")
        sp, sq = self.succ(p), self.succ(q)
        spd, spsq = self.nmul(sp, d), self.nmul(sp, sq)
        eq_sum = self.chain(
            self.law("A1", spd),
            self.sym(eq_mul),
            self.congruence(eq_cd, lambda t: self.nmul(sp, t)),
            self.law("M4", sp, d, sq),
            self.law("A5", spd, spsq),
        )
        zero_eq = self.law("A6", zero, spsq, spd, equation=eq_sum)
        disj = self.law("M8", sp, sq, equation=self.sym(zero_eq))
        self.by_cases(
            disj,
            lambda h: self.not_out(self.nat(11, mp, n=p), h),
            lambda h: self.not_out(self.nat(11, mq, n=q), h),
        )
        self.finish_rat("ZD2a")

        # ZD2: succ(p) * c = succ(p) * d ⊢ c = d
        mp, mc, md, eq_mul = self.begin_rat("ZD2")
        tri_cd = self.rat("ZD1", mc, md, n=c, m=d)

        def case_c_gt_d(wit):
            mq_, eq_ = self.left(wit), self.right(wit)
            return self.exfalso(self.rat("ZD2a", mp, mc, md, mq_, eq_, eq_mul, q=q), self.eq(c, d))

        def case_d_gt_c(wit):
            mq_, eq_ = self.left(wit), self.right(wit)
            return self.exfalso(self.rat("ZD2a", mp, md, mc, mq_, eq_, self.sym(eq_mul), c=d, d=c, q=q), self.eq(c, d))

        self.by_cases(
            tri_cd,
            lambda h: h,
            lambda h: self.by_cases(
                h,
                lambda ex1: self.using_witness(ex1, "q", case_c_gt_d),
                lambda ex2: self.using_witness(ex2, "q", case_d_gt_c),
            ),
        )
        self.finish_rat("ZD2")

        # ZD3a: a = b + succ(p) ∧ (a·c)+(b·d) = (a·d)+(b·c) ⊢ c = d
        ma, mb, mc, md, mp, eq_ab, eq_cross = self.begin_rat("ZD3a")
        sp = self.succ(p)
        bc, bd, spc, spd = self.nmul(b, c), self.nmul(b, d), self.nmul(sp, c), self.nmul(sp, d)
        bcbd = self.nadd(bc, bd)
        lhs = self.chain(
            self.congruence(eq_ab, lambda t: self.nadd(self.nmul(t, c), bd)),
            self.congruence(self.law("M5", b, sp, c), lambda t: self.nadd(t, bd)),
            self.congruence(self.law("A5", bc, spc), lambda t: self.nadd(t, bd)),
            self.law("A4", spc, bc, bd),
        )
        rhs = self.chain(
            self.congruence(eq_ab, lambda t: self.nadd(self.nmul(t, d), bc)),
            self.congruence(self.law("M5", b, sp, d), lambda t: self.nadd(t, bc)),
            self.congruence(self.law("A5", bd, spd), lambda t: self.nadd(t, bc)),
            self.law("A4", spd, bd, bc),
            self.congruence(self.law("A5", bd, bc), lambda t: self.nadd(spd, t)),
        )
        mul_eq = self.law("A6", spc, spd, bcbd, equation=self.chain(self.sym(lhs), eq_cross, rhs))
        self.rat("ZD2", mp, mc, md, mul_eq)
        self.finish_rat("ZD3a")

        # ZD3b: class-level no zero divisors
        ma, mb, mc, md, prod_eq = self.begin_rat("ZD3b")
        ab, cd = self.zclass(a, b), self.zclass(c, d)
        ac, bd = self.nmul(a, c), self.nmul(b, d)
        ad, bc = self.nmul(a, d), self.nmul(b, c)
        p1, p2 = self.nadd(ac, bd), self.nadd(ad, bc)
        cls_eq = self.chain(
            self.sym(self.class_value("Z11", a, b, c, d)),
            prod_eq,
            self.integer("Z12"),
        )
        cross0 = self.iff_out(self.class_value("Z5", p1, p2, zero, zero), cls_eq)
        cross = self.chain(self.sym(self.law("D1", p1)), cross0, self.law("A1", p2))

        def eq_ab_zero(h):
            c0 = self.chain(self.law("D1", a), h, self.sym(self.law("A1", b)))
            z_eq = self.trans(self.iff_out(self.class_value("Z5", a, b, zero, zero), c0, True),
                              self.sym(self.integer("Z12")))
            return self.or_l(z_eq, self.eq(cd, self.zero(self.Z)))

        def cd_is_zero(eq_cd):
            c0 = self.chain(self.law("D1", c), eq_cd, self.sym(self.law("A1", d)))
            z_eq = self.trans(self.iff_out(self.class_value("Z5", c, d, zero, zero), c0, True),
                              self.sym(self.integer("Z12")))
            return self.or_r(self.eq(ab, self.zero(self.Z)), z_eq)

        def case_a_gt_b(wit):
            mp_, eq_ = self.left(wit), self.right(wit)
            return cd_is_zero(self.rat("ZD3a", ma, mb, mc, md, mp_, eq_, cross, p=p))

        def case_b_gt_a(wit):
            mp_, eq_ = self.left(wit), self.right(wit)
            swapped = self.chain(self.law("A5", bd, ac), cross, self.law("A5", ad, bc))
            eq_dc = self.rat("ZD3a", mb, ma, md, mc, mp_, eq_, swapped, a=b, b=a, c=d, d=c, p=p)
            return cd_is_zero(self.sym(eq_dc))

        self.by_cases(
            self.rat("ZD1", ma, mb, n=a, m=b),
            eq_ab_zero,
            lambda rest_: self.by_cases(
                rest_,
                lambda ex1: self.using_witness(ex1, "p", case_a_gt_b),
                lambda ex2: self.using_witness(ex2, "p", case_b_gt_a),
            ),
        )
        self.finish_rat("ZD3b")

        # ZD3: ℤ has no zero divisors
        mx, my, prod_zero = self.begin_rat("ZD3")
        imp = self.with_integer_classes(
            (mx, my),
            lambda u, w: self.imp(self.eq(self.zmul(u, w), self.zero(self.Z)),
                                  self.disj(self.eq(u, self.zero(self.Z)), self.eq(w, self.zero(self.Z)))),
            lambda a_, b_, c_, d_: self.by_assumption(
                self.eq(self.zmul(self.zclass(a_, b_), self.zclass(c_, d_)), self.zero(self.Z)),
                lambda eq_: self.rat("ZD3b", self.natural(a_), self.natural(b_), self.natural(c_), self.natural(d_),
                                     eq_, a=a_, b=b_, c=c_, d=d_),
            ),
        )
        self.mp(imp, prod_zero)
        self.finish_rat("ZD3")

        # ZD4: IsIntegralDomain(ℤ)
        self.begin_rat("ZD4")
        mx_ = self.assume(self.member(x, self.car))
        my_ = self.assume(self.member(y, self.car))
        pz_ = self.assume(self.eq(self.zmul(x, y), self.zero(self.Z)))
        no_zd = self.close_all((mx_, my_, pz_), self.rat("ZD3", mx_, my_, pz_), ("x", "y"))
        self.field("DM5", self.integer("Z16"), self.integer("Z17"), no_zd, R=self.Z)
        self.finish_rat("ZD4")

        # ZD5: left cancellation on ℤ
        mx, nx, my, mz, eq_ = self.begin_rat("ZD5")
        self.field("DM6", self.rat("ZD4"), mx, nx, my, mz, eq_, R=self.Z, a=x, x=y, y=z)
        self.finish_rat("ZD5")

    # ------------------------------------------------------------------
    # Section R2: Units of ℤ and non-field property (ZD6a, ZD6b, ZD6, ZD7)
    # ------------------------------------------------------------------
    def seed_integer_units(self):
        a, b, c, d, p, q, r, x = map(self.atom, ("a", "b", "c", "d", "p", "q", "r", "x"))
        zero, one = self.nzero, self.none

        # ZD6a: succ(p) * succ(q) = 1 ⊢ p = 0
        mp, mq, eq_1 = self.begin_rat("ZD6a")

        def case_p_succ(wit):
            mr_, eq_pr = self.left(wit), self.right(wit)
            self.remember_naturals(mr_)
            sr = self.succ(r)
            ssr = self.succ(sr)
            sq = self.succ(q)
            ssrq = self.nmul(ssr, q)
            big_eq = self.chain(
                self.sym(self.congruence(eq_pr, lambda t: self.nmul(self.succ(t), sq))),
                eq_1,
                self.definition("1"),
            )
            step1 = self.chain(
                self.law("D4", ssr, q),
                self.law("D2", ssrq, sr),
                self.congruence(self.law("D2", ssrq, r), lambda t: self.succ(t)),
            )
            eq_ss = self.trans(self.sym(step1), big_eq)
            inner = self.succ(self.nadd(ssrq, r))
            eq_inner_0 = self.nat(15, self.natural(inner), self.natural(zero), eq_ss, k=inner, n=zero)
            return self.exfalso(self.not_out(self.nat(11, self.natural(self.nadd(ssrq, r)), n=self.nadd(ssrq, r)), eq_inner_0),
                                self.eq(p, zero))

        self.by_cases(self.nat(12, mp, n=p), lambda h: h, lambda ex_: self.using_witness(ex_, "r", case_p_succ))
        self.finish_rat("ZD6a")

        # ZD6b1: reduce to succ(p) * c = 1 + (succ(p) * d)
        ma, mb, mc, md, mp, eq_ab, eq_cross0 = self.begin_rat("ZD6b1")
        sp = self.succ(p)
        ac, bd, ad, bc = self.nmul(a, c), self.nmul(b, d), self.nmul(a, d), self.nmul(b, c)
        spc, spd, bcbd = self.nmul(sp, c), self.nmul(sp, d), self.nadd(bc, bd)
        eq_cross = self.trans(self.sym(self.law("D1", self.nadd(ac, bd))), eq_cross0)
        lhs = self.chain(
            self.congruence(eq_ab, lambda t: self.nadd(self.nmul(t, c), bd)),
            self.congruence(self.law("M5", b, sp, c), lambda t: self.nadd(t, bd)),
            self.congruence(self.law("A5", bc, spc), lambda t: self.nadd(t, bd)),
            self.law("A4", spc, bc, bd),
        )
        rhs_in = self.chain(
            self.congruence(eq_ab, lambda t: self.nadd(self.nmul(t, d), bc)),
            self.congruence(self.law("M5", b, sp, d), lambda t: self.nadd(t, bc)),
            self.congruence(self.law("A5", bd, spd), lambda t: self.nadd(t, bc)),
            self.law("A4", spd, bd, bc),
            self.congruence(self.law("A5", bd, bc), lambda t: self.nadd(spd, t)),
        )
        rhs = self.chain(
            self.congruence(rhs_in, lambda t: self.nadd(one, t)),
            self.sym(self.law("A4", one, spd, bcbd)),
        )
        self.law("A6", spc, self.nadd(one, spd), bcbd,
                 equation=self.chain(self.sym(lhs), eq_cross, rhs))
        self.finish_rat("ZD6b1")

        # ZD6b2: succ(p) * c = 1 + (succ(p) * d) ⊢ p = 0
        mp, mc, md, key_eq = self.begin_rat("ZD6b2")
        sp = self.succ(p)
        spc, spd = self.nmul(sp, c), self.nmul(sp, d)
        goal_p0 = self.eq(p, zero)

        def case_c_eq_d(h):
            eq_d = self.chain(
                self.law("A1", spd),
                self.congruence(self.sym(h), lambda t: self.nmul(sp, t)),
                key_eq,
            )
            bad = self.law("A6", zero, one, spd, equation=eq_d)
            return self.exfalso(self.not_out(self.integer("Znonzero"), self.sym(bad)), goal_p0)

        def case_c_gt_d(wit):
            mq_, eq_cd = self.left(wit), self.right(wit)
            self.remember_naturals(mq_)
            sq = self.succ(q)
            spsq = self.nmul(sp, sq)
            eq_s = self.chain(
                self.law("A5", spsq, spd),
                self.sym(self.law("M4", sp, d, sq)),
                self.congruence(self.sym(eq_cd), lambda t: self.nmul(sp, t)),
                key_eq,
            )
            eq_prod1 = self.law("A6", spsq, one, spd, equation=eq_s)
            return self.rat("ZD6a", mp, mq_, eq_prod1)

        def case_d_gt_c(wit):
            mq_, eq_dc = self.left(wit), self.right(wit)
            self.remember_naturals(mq_)
            sq = self.succ(q)
            spsq = self.nmul(sp, sq)
            eq_s = self.chain(
                self.law("A1", spc),
                key_eq,
                self.congruence(eq_dc, lambda t: self.nadd(one, self.nmul(sp, t))),
                self.congruence(self.law("M4", sp, c, sq), lambda t: self.nadd(one, t)),
                self.congruence(self.law("A5", spc, spsq), lambda t: self.nadd(one, t)),
                self.sym(self.law("A4", one, spsq, spc)),
            )
            z_eq = self.law("A6", zero, self.nadd(one, spsq), spc, equation=eq_s)
            s_eq = self.chain(
                self.sym(self.law("A3", spsq)),
                self.law("A5", spsq, one),
                self.sym(z_eq),
            )
            return self.exfalso(self.not_out(self.nat(11, self.natural(spsq), n=spsq), s_eq), goal_p0)

        self.by_cases(
            self.rat("ZD1", mc, md, n=c, m=d),
            case_c_eq_d,
            lambda rest_: self.by_cases(
                rest_,
                lambda ex1: self.using_witness(ex1, "q", case_c_gt_d),
                lambda ex2: self.using_witness(ex2, "q", case_d_gt_c),
            ),
        )
        self.finish_rat("ZD6b2")

        # ZD6b: a = b + succ(p) ∧ ((a·c)+(b·d))+0 = 1+((a·d)+(b·c)) ⊢ [a, b] = unit(ℤ)
        ma, mb, mc, md, mp, eq_ab, eq_cross0 = self.begin_rat("ZD6b")
        key_eq = self.rat("ZD6b1", ma, mb, mc, md, mp, eq_ab, eq_cross0)
        p_is_0 = self.rat("ZD6b2", mp, mc, md, key_eq)
        a_eq = self.chain(
            self.law("D1", a),
            eq_ab,
            self.congruence(p_is_0, lambda t: self.nadd(b, self.succ(t))),
            self.congruence(self.sym(self.definition("1")), lambda t: self.nadd(b, t)),
            self.law("A5", b, one),
        )
        self.trans(self.iff_out(self.class_value("Z5", a, b, one, zero), a_eq, True),
                   self.sym(self.integer("Z13")))
        self.finish_rat("ZD6b")

        # ZD6c: class-level characterization of units of ℤ
        ma, mb, mc, md, eq_prod = self.begin_rat("ZD6c")
        ring_z = self.integer("Z15")
        u_z = self.op("unit", self.Z)
        nu_z = self.negative(self.Z, u_z)
        ab, cd = self.zclass(a, b), self.zclass(c, d)
        ac, bd = self.nmul(a, c), self.nmul(b, d)
        ad, bc = self.nmul(a, d), self.nmul(b, c)
        cls_eq = self.chain(
            self.sym(self.class_value("Z11", a, b, c, d)),
            eq_prod,
            self.integer("Z13"),
        )
        cross = self.iff_out(self.class_value("Z5", self.nadd(ac, bd), self.nadd(ad, bc), one, zero), cls_eq)
        tgt = self.disj(self.eq(ab, u_z), self.eq(ab, nu_z))

        def case_eq(h):
            c0 = self.chain(self.law("D1", a), h, self.sym(self.law("A1", b)))
            ab_is_0 = self.trans(self.iff_out(self.class_value("Z5", a, b, zero, zero), c0, True),
                                 self.sym(self.integer("Z12")))
            m_cd = self.class_member(c, d)
            z_eq_u = self.chain(
                self.sym(self.ring("R18", ring_z, m_cd, R=self.Z, x=cd)),
                self.congruence(self.sym(ab_is_0), lambda t: self.zmul(t, cd)),
                eq_prod,
            )
            return self.exfalso(self.not_out(self.integer("Z17"), z_eq_u), tgt)

        def case_gt(wit_p):
            mp_, eq_ = self.left(wit_p), self.right(wit_p)
            return self.or_l(self.rat("ZD6b", ma, mb, mc, md, mp_, eq_, cross, p=p), self.eq(ab, nu_z))

        def case_lt(wit_p):
            mp_, eq_ = self.left(wit_p), self.right(wit_p)
            swapped = self.chain(
                self.congruence(self.law("A5", bd, ac), lambda t: self.nadd(t, zero)),
                cross,
                self.congruence(self.law("A5", ad, bc), lambda t: self.nadd(one, t)),
            )
            ba_eq = self.rat("ZD6b", mb, ma, md, mc, mp_, eq_, swapped, a=b, b=a, c=d, d=c, p=p)
            ab_eq = self.chain(
                self.sym(self.ring("R17", ring_z, self.class_member(a, b), R=self.Z, x=ab)),
                self.congruence(self.integer("Z14", ma, mb, a=a, b=b), lambda t: self.negative(self.Z, t)),
                self.congruence(ba_eq, lambda t: self.negative(self.Z, t)),
            )
            return self.or_r(self.eq(ab, u_z), ab_eq)

        self.by_cases(
            self.rat("ZD1", ma, mb, n=a, m=b),
            case_eq,
            lambda rest_: self.by_cases(
                rest_,
                lambda ex1: self.using_witness(ex1, "p", case_gt),
                lambda ex2: self.using_witness(ex2, "p", case_lt),
            ),
        )
        self.finish_rat("ZD6c")

        # ZD6: units of ℤ are ±1
        mx, = self.begin_rat("ZD6")
        ring_z = self.integer("Z15")
        mon_z = self.ring("R2", ring_z, R=self.Z)
        u_z = self.op("unit", self.Z)
        mu_z = self.algebra(13, mon_z, G=self.Z)
        nu_z = self.negative(self.Z, u_z)
        mnu_z = self.ring("R12", ring_z, mu_z, R=self.Z, x=u_z)
        rhs_disj = self.disj(self.eq(x, u_z), self.eq(x, nu_z))

        def fwd_6(inv_x):
            ex_y = self.group(2, inv_x, S=self.Z, g=x)

            def use_y(wit):
                my_, prod_pair = self.left(wit), self.right(wit)
                xy_eq = self.left(prod_pair)
                imp = self.with_integer_classes(
                    (mx, my_),
                    lambda u, w: self.imp(self.eq(self.zmul(u, w), u_z),
                                          self.disj(self.eq(u, u_z), self.eq(u, nu_z))),
                    lambda a_, b_, c_, d_: self.by_assumption(
                        self.eq(self.zmul(self.zclass(a_, b_), self.zclass(c_, d_)), u_z),
                        lambda eq_: self.rat("ZD6c", self.natural(a_), self.natural(b_), self.natural(c_), self.natural(d_),
                                             eq_, a=a_, b=b_, c=c_, d=d_),
                    ),
                )
                return self.mp(imp, xy_eq)

            return self.using_witness(ex_y, "h", use_y)

        def bwd_6(disj_h):
            inv_u = self.group(10, mon_z, S=self.Z)
            nu_sq = self.chain(
                self.ring("R22", ring_z, mu_z, mu_z, R=self.Z, x=u_z, y=u_z),
                self.algebra(15, mon_z, mu_z, G=self.Z, x=u_z),
            )
            inv_nu = self.group(3, mnu_z, mnu_z, nu_sq, nu_sq, S=self.Z, g=nu_z, h=nu_z)
            return self.by_cases(
                disj_h,
                lambda h: self.replace(self.sym(h), inv_u, lambda t: self.op("IsInvertible", self.Z, t)),
                lambda h: self.replace(self.sym(h), inv_nu, lambda t: self.op("IsInvertible", self.Z, t)),
            )

        self.iff_in(self.by_assumption(self.op("IsInvertible", self.Z, x), fwd_6),
                    self.by_assumption(rhs_disj, bwd_6))
        self.finish_rat("ZD6")

        # ZD7: ¬IsField(ℤ)
        self.begin_rat("ZD7")
        two_n = self.succ(one)
        two_z = self.zclass(two_n, zero)
        mtwo = self.class_member(two_n, zero)
        # two_z ≠ 0_ℤ
        eq0 = self.assume(self.eq(two_z, self.zero(self.Z)))
        c0 = self.iff_out(self.class_value("Z5", two_n, zero, zero, zero),
                          self.trans(eq0, self.integer("Z12")))
        bad0 = self.chain(self.sym(self.law("D1", two_n)), c0, self.law("D1", zero))
        n0 = self.not_in(self.close(eq0, self.not_out(self.nat(11, self.natural(one), n=one), bad0)))
        # two_z ≠ 1_ℤ
        eq1 = self.assume(self.eq(two_z, u_z))
        c1 = self.iff_out(self.class_value("Z5", two_n, zero, one, zero),
                          self.trans(eq1, self.integer("Z13")))
        bad1 = self.chain(self.sym(self.law("D1", two_n)), c1, self.law("D1", one), self.definition("1"))
        bad1_0 = self.nat(15, self.natural(one), self.natural(zero), bad1, k=one, n=zero)
        n1 = self.not_in(self.close(eq1, self.not_out(self.integer("Znonzero"), bad1_0)))
        # two_z ≠ -1_ℤ
        eqn1 = self.assume(self.eq(two_z, nu_z))
        nu_cls = self.chain(
            self.congruence(self.integer("Z13"), lambda t: self.negative(self.Z, t)),
            self.integer("Z14", self.natural(one), self.natural(zero), a=one, b=zero),
        )
        cn1 = self.iff_out(self.class_value("Z5", two_n, zero, zero, one), self.trans(eqn1, nu_cls))
        badn1 = self.chain(
            self.sym(self.law("A3", two_n)),
            cn1,
            self.law("D1", zero),
        )
        nn1 = self.not_in(self.close(eqn1, self.not_out(self.nat(11, self.natural(two_n), n=two_n), badn1)))
        # combine
        fld_z = self.assume(self.op("IsField", self.Z))
        inv_2 = self.field("FD3", fld_z, mtwo, n0, F=self.Z, x=two_z)
        disj_2 = self.iff_out(self.rat("ZD6", mtwo, x=two_z), inv_2)
        bot = self.by_cases(disj_2, lambda h: self.not_out(n1, h), lambda h: self.not_out(nn1, h))
        self.not_in(self.close(fld_z, bot))
        self.finish_rat("ZD7")

    # ------------------------------------------------------------------
    # Section R3: Rational field structure (Q0..Q10)
    # ------------------------------------------------------------------
    def seed_rational_structure(self):
        a, b, c, d, z = map(self.atom, ("a", "b", "c", "d", "z"))

        # Q0: the ordered record and the localization have the same ring operations.
        self.begin_rat("Q0")
        frac = self.ordered_ring("FO3", self.rat("ZD4"), R=self.Z)
        ordered_frac = self.sym(self.definition("ℚ"))
        frac_to_loc = self.definition("Frac", self.Z)
        car, add, mul = self.unpack(frac, 2)
        projections = ("Car", "AddOpr", "Opr")
        equalities = []
        for projection, fact in zip(projections, (car, add, mul), strict=True):
            comparison = self.replace(ordered_frac, fact, lambda t: self.eq(
                self.op(projection, t), self.op(projection, self.qfrac),
            ))
            equalities.append(self.replace(frac_to_loc, comparison, lambda t: self.eq(
                self.op(projection, self.Q), self.op(projection, t),
            )))
        self.conjoin(*equalities)
        self.finish_rat("Q0")

        # Q1: Car(ℚ) = Quot(Car(ℤ) × NonZero(ℤ), LocRel(ℤ, NonZero(ℤ)))
        self.begin_rat("Q1")
        dom = self.rat("ZD4")
        comm = self.field("DM1", dom, R=self.Z)
        mult = self.field("NZ3", dom, R=self.Z)
        self.trans(self.left(self.rat("Q0")),
                   self.field("LR6", comm, mult, R=self.Z, S=self.nz))
        self.finish_rat("Q1")

        # Q2: membership in Car(ℚ)
        self.begin_rat("Q2")
        dom = self.rat("ZD4")
        comm = self.field("DM1", dom, R=self.Z)
        mult = self.field("NZ3", dom, R=self.Z)
        set_z = self.z_car_set()
        q0 = self.left(self.rat("Q0"))
        lr7 = self.field("LR7", comm, mult, R=self.Z, S=self.nz, z=z)
        rhs_q2 = self.parts(self.parse(STATEMENTS["Q2"][2]))[1]
        _, rhs_lr7 = self.parts(self.tokens(lr7))

        def fwd_2(mz):
            in_loc = self.replace(q0, mz, lambda t: self.member(z, t))
            ex_loc = self.iff_out(lr7, in_loc)

            def use_loc(wit):
                ma_, mb_nz, eq_ = self.unpack(wit, 2)
                p_b = self.iff_out(self.field("NZ2", set_z, R=self.Z, x=b), mb_nz)
                mb_, nb_ = self.left(p_b), self.right(p_b)
                return self.nested_witness(rhs_q2, (("a", a), ("b", b)), self.conjoin(ma_, mb_, nb_, eq_))

            return self.witness_many(ex_loc, "ab", use_loc)

        def bwd_2(ex_q):
            def use_q(wit):
                ma_, mb_, nb_, eq_ = self.unpack(wit, 3)
                mb_nz = self.nz_member(b, mb_, nb_)
                ex_loc = self.nested_witness(rhs_lr7, (("a", a), ("s", b)), self.conjoin(ma_, mb_nz, eq_))
                in_loc = self.iff_out(lr7, ex_loc, True)
                return self.replace(self.sym(q0), in_loc, lambda t: self.member(z, t))

            return self.witness_many(ex_q, "ab", use_q)

        self.iff_in(self.by_assumption(self.member(z, self.carrier(self.Q)), fwd_2),
                    self.by_assumption(rhs_q2, bwd_2))
        self.finish_rat("Q2")

        # Q3: equality of rational classes
        ma, mb, mc, md, nb, nd = self.begin_rat("Q3")
        dom = self.rat("ZD4")
        mb_nz = self.nz_member(b, mb, nb)
        md_nz = self.nz_member(d, md, nd)
        self.field("FR2", dom, ma, mb_nz, mc, md_nz, R=self.Z, a=a, s=b, b=c, t=d)
        self.finish_rat("Q3")

        # Q4: addition of rational classes
        ma, mb, mc, md, nb, nd = self.begin_rat("Q4")
        dom = self.rat("ZD4")
        comm = self.field("DM1", dom, R=self.Z)
        mult = self.field("NZ3", dom, R=self.Z)
        mb_nz = self.nz_member(b, mb, nb)
        md_nz = self.nz_member(d, md, nd)
        self.trans(
            self.transfer_component("CT2", x=self.qclass(a, b), y=self.qclass(c, d)),
            self.field("LR9", comm, mult, ma, mb_nz, mc, md_nz, R=self.Z, S=self.nz, a=a, s=b, b=c, t=d),
        )
        self.finish_rat("Q4")

        # Q5: multiplication of rational classes
        ma, mb, mc, md, nb, nd = self.begin_rat("Q5")
        dom = self.rat("ZD4")
        comm = self.field("DM1", dom, R=self.Z)
        mult = self.field("NZ3", dom, R=self.Z)
        mb_nz = self.nz_member(b, mb, nb)
        md_nz = self.nz_member(d, md, nd)
        self.trans(
            self.transfer_component("CT1", x=self.qclass(a, b), y=self.qclass(c, d)),
            self.field("LR10", comm, mult, ma, mb_nz, mc, md_nz, R=self.Z, S=self.nz, a=a, s=b, b=c, t=d),
        )
        self.finish_rat("Q5")

        # Q6: zero(ℚ)
        self.begin_rat("Q6")
        dom = self.rat("ZD4")
        self.trans(self.transfer_component("CT3"),
                   self.field("LR12a", self.field("DM1", dom, R=self.Z), self.field("NZ3", dom, R=self.Z), R=self.Z, S=self.nz))
        self.finish_rat("Q6")

        # Q7: unit(ℚ)
        self.begin_rat("Q7")
        dom = self.rat("ZD4")
        self.trans(self.sym(self.right(self.loc_transfer("CT5"))),
                   self.field("LR12b", self.field("DM1", dom, R=self.Z), self.field("NZ3", dom, R=self.Z), R=self.Z, S=self.nz))
        self.finish_rat("Q7")

        # Q8: neg(ℚ, [a, b])
        ma, mb, nb = self.begin_rat("Q8")
        dom = self.rat("ZD4")
        mb_nz = self.nz_member(b, mb, nb)
        self.trans(
            self.transfer_component("CT4", x=self.qclass(a, b)),
            self.field("LR12c", self.field("DM1", dom, R=self.Z), self.field("NZ3", dom, R=self.Z), ma, mb_nz,
                       R=self.Z, S=self.nz, a=a, s=b),
        )
        self.finish_rat("Q8")

        # Q10: IsField(ℚ) (before Q9 so Q9 can use IsField(ℚ))
        self.begin_rat("Q10")
        fld_loc = self.replace(self.definition("Frac", self.Z), self.field("FR1", self.rat("ZD4"), R=self.Z),
                               lambda t: self.op("IsField", t))
        self.ordered_ring("CT10", *map(self.sym, self.unpack(self.rat("Q0"), 2)), fld_loc,
                          R=self.qloc, T=self.Q)
        self.finish_rat("Q10")

        # Q9: inv(ℚ, [a, b]) = [b, a]
        ma, mb, na, nb = self.begin_rat("QinvLoc")
        dom = self.rat("ZD4")
        mult = self.field("NZ3", dom, R=self.Z)
        comm_q = self.field("LR11", self.field("DM1", dom, R=self.Z), mult, R=self.Z, S=self.nz)
        ring_q = self.ring("CR1", comm_q, R=self.qloc)
        mon_q = self.ring("R2", ring_q, R=self.qloc)
        comm_z = self.integer("Z16")
        ring_z = self.integer("Z15")
        mon_z = self.ring("R2", ring_z, R=self.Z)
        semi_z = self.algebra(12, mon_z, G=self.Z)
        mu_z = self.algebra(13, mon_z, G=self.Z)
        eq_u0 = self.assume(self.eq(self.op("unit", self.Z), self.zero(self.Z)))
        u_ne0 = self.not_in(self.close(eq_u0, self.not_out(self.integer("Z17"), self.sym(eq_u0))))
        zab, zba = self.qclass(a, b), self.qclass(b, a)
        car_eq = self.left(self.rat("Q0"))
        mzab = self.replace(car_eq, self.q_class_member(a, b, ma, mb, nb), lambda t: self.member(zab, t))
        mzba = self.replace(car_eq, self.q_class_member(b, a, mb, ma, na), lambda t: self.member(zba, t))
        mab = self.algebra(7, semi_z, ma, mb, G=self.Z, x=a, y=b)
        mba = self.algebra(7, semi_z, mb, ma, G=self.Z, x=b, y=a)
        nba = self.field("DM4", self.rat("ZD4"), mb, ma, nb, na, R=self.Z, x=b, y=a)
        cross_r = self.chain(
            self.algebra(15, mon_z, mab, G=self.Z, x=self.zmul(a, b)),
            self.ring("CR2", comm_z, ma, mb, R=self.Z, x=a, y=b),
            self.sym(self.algebra(14, mon_z, mba, G=self.Z, x=self.zmul(b, a))),
        )
        prod_r = self.chain(
            self.field("LR10", comm_z, mult, ma, self.nz_member(b, mb, nb), mb, self.nz_member(a, ma, na),
                       R=self.Z, S=self.nz, a=a, s=b, b=b, t=a),
            self.iff_out(self.rat("Q3", mab, mba, mu_z, mu_z, nba, u_ne0,
                                  a=self.zmul(a, b), b=self.zmul(b, a), c=self.op("unit", self.Z), d=self.op("unit", self.Z)),
                         cross_r, True),
            self.sym(self.field("LR12b", comm_z, mult, R=self.Z, S=self.nz)),
        )
        prod_l = self.trans(self.ring("CR2", comm_q, mzba, mzab, R=self.qloc, x=zba, y=zab), prod_r)
        inv = self.group(3, mzab, mzba, prod_r, prod_l, S=self.qloc, g=zab, h=zba)
        value = self.group(5, mon_q, mzab, mzba, prod_r, prod_l, S=self.qloc, g=zab, h=zba)
        self.pair(inv, value)
        self.finish_rat("QinvLoc")

        ma, mb, na, nb = self.begin_rat("Q9")
        invertible, value = self.unpack(self.rat("QinvLoc", ma, mb, na, nb), 1)
        inverse_agrees = self.right(self.loc_transfer("CT8", invertible, x=zab))
        self.trans(self.sym(inverse_agrees), value)
        self.finish_rat("Q9")

    # ------------------------------------------------------------------
    # Section R4: Embeddings and non-inclusion (QE1..QE8)
    # ------------------------------------------------------------------
    def seed_rational_embeddings(self):
        a, b, x, z = map(self.atom, ("a", "b", "x", "z"))

        # QE1: ev(ιℚ, x) = [x, 1_ℤ]
        mx, = self.begin_rat("QE1")
        dom = self.rat("ZD4")
        self.trans(
            self.congruence(self.definition("ιℚ"), lambda t: self.ev(t, x)),
            self.field("LR14", self.field("DM1", dom, R=self.Z), self.field("NZ3", dom, R=self.Z), mx,
                       R=self.Z, S=self.nz, x=x),
        )
        self.finish_rat("QE1")

        # QE2: IsRingHom(ιℚ, ℤ, ℚ)
        self.begin_rat("QE2")
        dom = self.rat("ZD4")
        h = self.field("LR15", self.field("DM1", dom, R=self.Z), self.field("NZ3", dom, R=self.Z),
                       R=self.Z, S=self.nz)
        transferred = self.iff_out(self.loc_transfer("CT12", f=self.qmap, S=self.Z), h)
        self.replace(self.sym(self.definition("ιℚ")), transferred,
                     lambda t: self.op("IsRingHom", t, self.Z, self.Q))
        self.finish_rat("QE2")

        # QE3: IsInjection(ιℚ, Car(ℤ), Car(ℚ))
        self.begin_rat("QE3")
        inj = self.field("FR3b", self.rat("ZD4"), R=self.Z)
        inj = self.replace(self.sym(self.definition("ιℚ")), inj,
                           lambda t: self.op("IsInjection", t, self.car, self.carrier(self.qfrac)))
        eq = self.trans(self.congruence(self.definition("Frac", self.Z), self.carrier),
                        self.sym(self.left(self.rat("Q0"))))
        self.replace(eq, inj, lambda t: self.op("IsInjection", self.iota_q, self.car, t))
        self.finish_rat("QE3")

        ma, mb, nb = self.begin_rat("Qdecomp")
        dom = self.rat("ZD4")
        comm = self.field("DM1", dom, R=self.Z)
        mult = self.field("NZ3", dom, R=self.Z)
        decomp, invertible = self.loc_decomposition(comm, mult, a, b, ma, self.nz_member(b, mb, nb))
        self.replace(self.sym(self.definition("ιℚ")), self.pair(decomp, invertible), lambda t: self.conj(
            self.eq(self.qclass(a, b), self.multiply(self.Q, self.ev(t, a), self.inverse(self.Q, self.ev(t, b)))),
            self.op("IsInvertible", self.Q, self.ev(t, b)),
        ))
        self.finish_rat("Qdecomp")

        # QE4: every rational is ιℚ(a) · ιℚ(b)⁻¹
        mz, = self.begin_rat("QE4")
        target = self.parse(STATEMENTS["QE4"][2])
        ex_q = self.iff_out(self.rat("Q2", z=z), mz)

        def use_q(wit):
            ma_, mb_, nb_, eq_z = self.unpack(wit, 3)
            decomp = self.left(self.rat("Qdecomp", ma_, mb_, nb_))
            return self.nested_witness(target, (("a", a), ("b", b)), self.conjoin(ma_, mb_, nb_, self.trans(eq_z, decomp)))

        self.witness_many(ex_q, "ab", use_q)
        self.finish_rat("QE4")

        # QE5: IsInjection(ιℚ ∘ ιℤ, ω, Car(ℚ))
        self.begin_rat("QE5")
        ring_q = self.ring("CR1", self.field("FD1", self.rat("Q10"), F=self.Q), R=self.Q)
        set_q = self.algebra(5, self.algebra(12, self.ring("R2", ring_q, R=self.Q), G=self.Q), G=self.Q)
        self.quote("CO1", self.nat(4), self.z_car_set(), set_q, self.integer("E2"), self.rat("QE3"),
                   X=self.omega, Y=self.car, Z=self.carrier(self.Q), f=self.iota, g=self.iota_q)
        self.finish_rat("QE5")

        # QE6a: IsMonoidHom(ιℚ ∘ ιℤ, mag(ω, Add), mag(Car(ℚ), AddOpr(ℚ)))
        self.begin_rat("QE6a")
        ring_q = self.ring("CR1", self.field("FD1", self.rat("Q10"), F=self.Q), R=self.Q)
        gh = self.ring("RH7", self.integer("Z15"), ring_q, self.rat("QE2"), R=self.Z, S=self.Q, f=self.iota_q)
        mh_q = self.iff_out(self.completion("GH0", f=self.iota_q, G=self.red, H=self.additive_structure(self.Q)), gh)
        self.algebra("MH7", self.arithmetic("G5"), self.integer("E7"), mh_q,
                     f=self.iota, G=self.N, H=self.red, K=self.additive_structure(self.Q), **{"f′": self.iota_q})
        self.finish_rat("QE6a")

        # QE6b: IsMonoidHom(ιℚ ∘ ιℤ, mag(ω, Mul), ℚ)
        self.begin_rat("QE6b")
        dom = self.rat("ZD4")
        hom_loc = self.field("LR15", self.field("DM1", dom, R=self.Z), self.field("NZ3", dom, R=self.Z),
                             R=self.Z, S=self.nz)
        mp = self.ring("RH1", hom_loc, R=self.Z, S=self.qloc, f=self.qmap)
        unit = self.ring("RH2", hom_loc, R=self.Z, S=self.qloc, f=self.qmap)
        mul_law = self.on_product(self.car, lambda mx, my: self.ring(
            "RH4", hom_loc, mx, my, R=self.Z, S=self.qloc, f=self.qmap,
        ))
        mh = self.algebra("MH4", mp, unit, mul_law, f=self.qmap, G=self.Z, H=self.qloc)
        mh = self.iff_out(self.loc_transfer("CT14", f=self.qmap, G=self.Z), mh)
        mh = self.replace(self.sym(self.definition("ιℚ")), mh,
                          lambda t: self.op("IsMonoidHom", t, self.Z, self.Q))
        self.algebra("MH7", self.arithmetic("G6"), self.integer("E8"), mh,
                     f=self.iota, G=self.Nmul, H=self.Z, K=self.Q, **{"f′": self.iota_q})
        self.finish_rat("QE6b")

        # QE7: ¬(Car(ℤ) ⊂ Car(ℚ))
        self.begin_rat("QE7")
        dom = self.rat("ZD4")
        comm = self.field("DM1", dom, R=self.Z)
        mult = self.field("NZ3", dom, R=self.Z)
        set_z = self.z_car_set()
        set_nz = self.field("MS1", mult, R=self.Z, S=self.nz)
        eq_rel_q = self.field("LR2", comm, mult, R=self.Z, S=self.nz)
        eq_rel_z = self.integer_equivalence()
        p00 = self.ordered(self.nzero, self.nzero)
        s0 = self.nat(9, self.natural(self.nzero), n=self.nzero)
        in_0z = self.quote("EC3", eq_rel_z,
                           self.pair_member(self.nzero, self.nzero, self.natural(self.nzero), self.natural(self.nzero)),
                           X=self.pairs, R=self.rel, x=p00)
        prod_00 = self.cite("直積:順序対の所属", args=(set_z, set_nz, s0, s0),
                            terms={"X": self.car, "Y": self.nz, "a": self.nzero, "b": self.nzero})
        sub_zq = self.assume(self.subset(self.car, self.carrier(self.Q)))
        z0 = self.zero(self.Z)
        mz0 = self.ring("R9", self.integer("Z15"), R=self.Z)
        z0_in_q = self.subset_at(sub_zq, z0, mz0)
        ex_q = self.iff_out(self.rat("Q2", z=z0), z0_in_q)

        def use_z0(wit):
            ma_, mb_, nb_, eq_z0 = self.unpack(wit, 3)
            mb_nz = self.iff_out(self.field("NZ2", set_z, R=self.Z, x=b), self.pair(mb_, nb_), True)
            ab_pair = self.ordered(a, b)
            in_qpairs = self.loc_pair_in(set_z, set_nz, a, b, ma_, mb_nz, R=self.Z, S=self.nz)
            in_qcls = self.replace(self.trans(self.sym(self.integer("Z12")), eq_z0), in_0z,
                                   lambda t: self.member(p00, t))
            ec2 = self.quote("EC2", eq_rel_q, in_qpairs, X=self.qpairs, R=self.qrel, x=ab_pair, y=p00)
            p00_in_qp = self.left(self.iff_out(ec2, in_qcls))
            zero_in_z = self.left(self.iff_out(prod_00, p00_in_qp))
            ex_z = self.iff_out(self.integer("Z4", z=self.nzero), zero_in_z)

            def nonempty_z(wit3):
                me_, mh_, eq_0 = self.unpack(wit3, 2)
                e_, h_ = self.atom("e"), self.atom("h")
                rep = self.ordered(e_, h_)
                bel = self.quote("EC3", eq_rel_z, self.pair_member(e_, h_, me_, mh_),
                                 X=self.pairs, R=self.rel, x=rep)
                emp = self.replace(self.trans(self.sym(eq_0), self.definition("0")), bel,
                                   lambda t: self.member(rep, t))
                return self.not_out(self.ui(self.cite("ZF:空集合は元を持たない"), rep), emp)

            return self.witness_many(ex_z, "eh", nonempty_z)

        self.not_in(self.close(sub_zq, self.witness_many(ex_q, "ab", use_z0)))
        self.finish_rat("QE7")

        # QE8: ¬(ω ⊂ Car(ℚ))
        self.begin_rat("QE8")
        dom = self.rat("ZD4")
        comm = self.field("DM1", dom, R=self.Z)
        mult = self.field("NZ3", dom, R=self.Z)
        eq_rel_q = self.field("LR2", comm, mult, R=self.Z, S=self.nz)
        sub_wq = self.assume(self.subset(self.omega, self.carrier(self.Q)))
        in_q = self.subset_at(sub_wq, self.nzero, self.natural(self.nzero))
        ex_q = self.iff_out(self.rat("Q2", z=self.nzero), in_q)

        def nonempty_q(wit):
            ma_, mb_, nb_, eq_0 = self.unpack(wit, 3)
            mb_nz = self.nz_member(b, mb_, nb_)
            rep = self.ordered(a, b)
            in_qp = self.loc_pair_in(self.z_car_set(), self.field("MS1", mult, R=self.Z, S=self.nz),
                                     a, b, ma_, mb_nz, R=self.Z, S=self.nz)
            bel = self.quote("EC3", eq_rel_q, in_qp, X=self.qpairs, R=self.qrel, x=rep)
            emp = self.replace(self.trans(self.sym(eq_0), self.definition("0")), bel,
                               lambda t: self.member(rep, t))
            return self.not_out(self.ui(self.cite("ZF:空集合は元を持たない"), rep), emp)

        self.not_in(self.close(sub_wq, self.witness_many(ex_q, "ab", nonempty_q)))
        self.finish_rat("QE8")

    # ------------------------------------------------------------------
    # Section R5: Universal properties and uniqueness (QU1..QU4)
    # ------------------------------------------------------------------
    def seed_rational_universal(self):
        F, T, a, b, f, g, h, k, n, s, x, y = map(
            self.atom, ("F", "T", "a", "b", "f", "g", "h", "k", "n", "s", "x", "y"),
        )

        # QU1: localization universal property for ℚ
        ring_t, hom_f, inv_law = self.begin_rat("QU1")
        dom = self.rat("ZD4")
        comm = self.field("DM1", dom, R=self.Z)
        mult = self.field("NZ3", dom, R=self.Z)
        set_z = self.z_car_set()
        ms = self.assume(self.member(s, self.nz))
        ps = self.iff_out(self.field("NZ2", set_z, R=self.Z, x=s), ms)
        inv_s = self.apply(self.ui(inv_law, s), self.left(ps), self.right(ps))
        inv_nz = self.close_all((ms,), inv_s, ("s",))
        u_loc = self.field("LR20", comm, mult, ring_t, hom_f, inv_nz, R=self.Z, S=self.nz, T=T)
        u_q = self.transfer_unique_extension(u_loc, T)
        self.replace(
            self.sym(self.definition("ιℚ")), u_q,
            lambda term: self.ps.compute_substituted_tokens(
                self.fid(self.parse("(∃! g. (IsRingHom(g, ℚ, T) ∧ (∀ x. (x ∈ Car(ℤ) → ev(g, ev(v, x)) = ev(f, x)))))")),
                self.sigma(terms={"v": term}),
            ),
        )
        self.finish_rat("QU1")

        # QU2: unique extension of injective ring hom ℤ → F to ℚ → F
        fld_f, hom_f, inj_f = self.begin_rat("QU2")
        u_frac = self.field("FR4", self.rat("ZD4"), fld_f, hom_f, inj_f, R=self.Z, F=F)
        u_loc = self.replace(
            self.definition("Frac", self.Z), u_frac,
            lambda term: self.ps.compute_substituted_tokens(
                self.fid(self.parse("(∃! g. (IsRingHom(g, v, F) ∧ (∀ x. (x ∈ Car(ℤ) → ev(g, ev(LocMap(ℤ, NonZero(ℤ)), x)) = ev(f, x)))))")),
                self.sigma(terms={"v": term}),
            ),
        )
        u_q = self.transfer_unique_extension(u_loc, F)
        self.replace(
            self.sym(self.definition("ιℚ")), u_q,
            lambda term: self.ps.compute_substituted_tokens(
                self.fid(self.parse("(∃! g. (IsRingHom(g, ℚ, F) ∧ (∀ x. (x ∈ Car(ℤ) → ev(g, ev(v, x)) = ev(f, x)))))")),
                self.sigma(terms={"v": term}),
            ),
        )
        self.finish_rat("QU2")

        # QU3a: ∀ n ∈ ω. f(ιℤ(n)) = k(ιℤ(n))
        ring_t, hom_f, hom_k = self.begin_rat("QU3a")
        ring_z = self.integer("Z15")
        one = self.none
        base = self.chain(
            self.congruence(self.integer("E5"), lambda t: self.ev(f, t)),
            self.ring("RH8", ring_z, ring_t, hom_f, R=self.Z, S=T, f=f),
            self.sym(self.ring("RH8", ring_z, ring_t, hom_k, R=self.Z, S=T, f=k)),
            self.congruence(self.sym(self.integer("E5")), lambda t: self.ev(k, t)),
        )
        mn = self.assume(self.member(n, self.omega))
        ih = self.assume(self.eq(self.ev(f, self.image(n)), self.ev(k, self.image(n))))
        in_in = self.integer("Zimage", mn, n=n)
        i1_in = self.integer("Zimage", self.natural(one), n=one)
        unit_eq = self.chain(
            self.congruence(self.integer("E6"), lambda t: self.ev(f, t)),
            self.ring("RH2", hom_f, R=self.Z, S=T, f=f),
            self.sym(self.ring("RH2", hom_k, R=self.Z, S=T, f=k)),
            self.congruence(self.sym(self.integer("E6")), lambda t: self.ev(k, t)),
        )
        a3_n = self.arithmetic("A3", mn, n=n)
        step_n = self.chain(
            self.congruence(self.sym(a3_n), lambda t: self.ev(f, self.image(t))),
            self.congruence(self.integer("E3", mn, self.natural(one), n=n, m=one), lambda t: self.ev(f, t)),
            self.ring("RH3", hom_f, in_in, i1_in, R=self.Z, S=T, f=f, x=self.image(n), y=self.image(one)),
            self.congruence(ih, lambda t: self.add(T, t, self.ev(f, self.image(one)))),
            self.congruence(unit_eq, lambda t: self.add(T, self.ev(k, self.image(n)), t)),
            self.sym(self.ring("RH3", hom_k, in_in, i1_in, R=self.Z, S=T, f=k, x=self.image(n), y=self.image(one))),
            self.congruence(self.sym(self.integer("E3", mn, self.natural(one), n=n, m=one)), lambda t: self.ev(k, t)),
            self.congruence(a3_n, lambda t: self.ev(k, self.image(t))),
        )
        ind_step = self.gen(self.close(mn, self.close(ih, step_n)), "n")
        phi_n = self.eq(self.ev(f, self.image(n)), self.ev(k, self.image(n)))
        self.cite("自然数:帰納法", props={"φ¹": (phi_n, ("n",))}, args=(base, ind_step))
        self.finish_rat("QU3a")

        # QU3b: ∀ x ∈ Car(ℤ). f(x) = k(x)
        ring_t, hom_f, hom_k = self.begin_rat("QU3b")
        ring_z = self.integer("Z15")
        on_nat = self.rat("QU3a", ring_t, hom_f, hom_k)
        mx = self.assume(self.member(x, self.car))
        ex_nm = self.integer("E9", mx, z=x)

        def use_nm(wit):
            ma_, mb_, eq_x = self.unpack(wit, 2)
            ia, ib = self.image(a), self.image(b)
            mia, mib = self.integer("Zimage", ma_, n=a), self.integer("Zimage", mb_, n=b)
            mnib = self.ring("R12", ring_z, mib, R=self.Z, x=ib)
            eq_a = self.mp(self.ui(on_nat, a), ma_)
            eq_b = self.mp(self.ui(on_nat, b), mb_)
            neg_eq = self.chain(
                self.ring("RH9", ring_z, ring_t, hom_f, mib, R=self.Z, S=T, f=f, x=ib),
                self.congruence(eq_b, lambda t: self.negative(T, t)),
                self.sym(self.ring("RH9", ring_z, ring_t, hom_k, mib, R=self.Z, S=T, f=k, x=ib)),
            )
            return self.chain(
                self.congruence(eq_x, lambda t: self.ev(f, t)),
                self.ring("RH3", hom_f, mia, mnib, R=self.Z, S=T, f=f, x=ia, y=self.negative(self.Z, ib)),
                self.congruence(eq_a, lambda t: self.add(T, t, self.ev(f, self.negative(self.Z, ib)))),
                self.congruence(neg_eq, lambda t: self.add(T, self.ev(k, ia), t)),
                self.sym(self.ring("RH3", hom_k, mia, mnib, R=self.Z, S=T, f=k, x=ia, y=self.negative(self.Z, ib))),
                self.congruence(self.sym(eq_x), lambda t: self.ev(k, t)),
            )

        self.close_all((mx,), self.witness_many(ex_nm, "ab", use_nm), ("x",))
        self.finish_rat("QU3b")

        # QU3: uniqueness of ring homomorphisms from ℚ to any ring T
        ring_t, hom_g, hom_h = self.begin_rat("QU3")
        dom = self.rat("ZD4")
        comm = self.field("DM1", dom, R=self.Z)
        mult = self.field("NZ3", dom, R=self.Z)
        ring_z = self.integer("Z15")
        ring_q = self.ring("CR1", self.field("FD1", self.rat("Q10"), F=self.Q), R=self.Q)
        set_z = self.z_car_set()
        set_q = self.algebra(5, self.algebra(12, self.ring("R2", ring_q, R=self.Q), G=self.Q), G=self.Q)
        set_t = self.algebra(5, self.algebra(12, self.ring("R2", ring_t, R=T), G=T), G=T)
        qe2 = self.rat("QE2")
        gi = self.op("∘", g, self.iota_q)
        hi = self.op("∘", h, self.iota_q)
        hom_gi = self.ring("RH11", ring_z, qe2, hom_g, R=self.Z, S=self.Q, T=T, f=self.iota_q, **{"f′": g})
        hom_hi = self.ring("RH11", ring_z, qe2, hom_h, R=self.Z, S=self.Q, T=T, f=self.iota_q, **{"f′": h})
        agree_z = self.rat("QU3b", ring_t, hom_gi, hom_hi, f=gi, k=hi)
        map_iq = self.ring("RH1", qe2, R=self.Z, S=self.Q, f=self.iota_q)
        map_g = self.ring("RH1", hom_g, R=self.Q, S=T, f=g)
        map_h = self.ring("RH1", hom_h, R=self.Q, S=T, f=h)
        mx = self.assume(self.member(x, self.car))
        eq_gi = self.cite("写像:合成の値", args=(set_z, set_q, set_t, map_iq, map_g, mx),
                          terms={"X": self.car, "Y": self.carrier(self.Q), "Z": self.carrier(T),
                                 "f": self.iota_q, "g": g, "x": x})
        eq_hi = self.cite("写像:合成の値", args=(set_z, set_q, set_t, map_iq, map_h, mx),
                          terms={"X": self.car, "Y": self.carrier(self.Q), "Z": self.carrier(T),
                                 "f": self.iota_q, "g": h, "x": x})
        eq_g_x = self.trans(self.congruence(self.sym(self.definition("ιℚ")), lambda t: self.ev(g, self.ev(t, x))),
                            self.sym(eq_gi))
        eq_h_x = self.chain(
            self.congruence(self.sym(self.definition("ιℚ")), lambda t: self.ev(h, self.ev(t, x))),
            self.sym(eq_hi),
            self.sym(self.mp(self.ui(agree_z, x), mx)),
        )
        ag_g = self.close_all((mx,), eq_g_x, ("x",))
        ag_h = self.close_all((mx,), eq_h_x, ("x",))
        hom_g_loc = self.iff_out(self.loc_transfer("CT11", f=g, S=T), hom_g, True)
        hom_h_loc = self.iff_out(self.loc_transfer("CT11", f=h, S=T), hom_h, True)
        self.field("LRu7", comm, mult, ring_t, hom_g_loc, ag_g, hom_h_loc, ag_h,
                   R=self.Z, S=self.nz, T=T, f=gi, g=g, h=h)
        self.finish_rat("QU3")

        self.seed_rational_isomorphism()

    def seed_rational_isomorphism(self):
        F, a, b, f, g, h, x, y = map(self.atom, ("F", "a", "b", "f", "g", "h", "x", "y"))
        # QU4a: surjectivity of extension g : ℚ → F when F has quotient representation
        fld_f, hom_f, inj_f, surj_f, hom_g, ag_g = self.begin_rat("QU4a")
        fld_q = self.rat("Q10")
        ring_q = self.ring("CR1", self.field("FD1", fld_q, F=self.Q), R=self.Q)
        ring_f = self.ring("CR1", self.field("FD1", fld_f, F=F), R=F)
        map_g = self.ring("RH1", hom_g, R=self.Q, S=F, f=g)
        my = self.assume(self.member(y, self.carrier(F)))
        ex_ab = self.mp(self.ui(surj_f, y), my)
        ex_goal = self.parse(f"(∃ x. (x ∈ Car(ℚ) ∧ ev(g, x) = y))")

        def use_ab(wit):
            ma_, mb_, nb_, eq_y = self.unpack(wit, 3)
            qab = self.qclass(a, b)
            mqab = self.q_class_member(a, b, ma_, mb_, nb_)
            decomp, inv_b_q = self.unpack(self.rat("Qdecomp", ma_, mb_, nb_), 1)
            iq_a, iq_b = self.ev(self.iota_q, a), self.ev(self.iota_q, b)
            miq_a = self.ring("RH6", self.rat("QE2"), ma_, R=self.Z, S=self.Q, f=self.iota_q, x=a)
            miq_b = self.ring("RH6", self.rat("QE2"), mb_, R=self.Z, S=self.Q, f=self.iota_q, x=b)
            minv_b = self.group(7, self.ring("R2", ring_q, R=self.Q), inv_b_q, S=self.Q, g=iq_b)
            eq_ga = self.mp(self.ui(ag_g, a), ma_)
            eq_gb = self.mp(self.ui(ag_g, b), mb_)
            ev_qab = self.chain(
                self.congruence(decomp, lambda t: self.ev(g, t)),
                self.ring("RH4", hom_g, miq_a, minv_b, R=self.Q, S=F, f=g, x=iq_a, y=self.inverse(self.Q, iq_b)),
                self.congruence(eq_ga, lambda t: self.multiply(F, t, self.ev(g, self.inverse(self.Q, iq_b)))),
                self.congruence(self.field("RH13", ring_q, ring_f, hom_g, miq_b, inv_b_q, R=self.Q, S=F, f=g, x=iq_b),
                                lambda t: self.multiply(F, self.ev(f, a), t)),
                self.congruence(eq_gb, lambda t: self.multiply(F, self.ev(f, a), self.inverse(F, t))),
                self.sym(eq_y),
            )
            return self.nested_witness(ex_goal, (("x", qab),), self.pair(mqab, ev_qab))

        surj_law = self.close_all((my,), self.witness_many(ex_ab, "ab", use_ab), ("y",))
        self.quote("SJ3", map_g, surj_law, f=g, X=self.carrier(self.Q), Y=self.carrier(F))
        self.finish_rat("QU4a")

        # QU4: unique ring isomorphism ℚ ≅ F
        fld_f, hom_f, inj_f, surj_f = self.begin_rat("QU4")
        fld_q = self.rat("Q10")
        ring_f = self.ring("CR1", self.field("FD1", fld_f, F=F), R=F)
        u_q2 = self.rat("QU2", fld_f, hom_f, inj_f)
        ex_g = self.cite("一意存在:存在", props={"φ¹": (self.parse("IsRingHom(g, ℚ, F) ∧ (∀ x. (x ∈ Car(ℤ) → ev(g, ev(ιℚ, x)) = ev(f, x)))"), ("g",))},
                         args=(u_q2,))
        phi_iso = self.parse("IsRingIso(g, ℚ, F) ∧ (∀ x. (x ∈ Car(ℤ) → ev(g, ev(ιℚ, x)) = ev(f, x)))")

        def use_g(wit):
            hom_g_, ag_g_ = self.left(wit), self.right(wit)
            inj_g = self.field("FD13", fld_q, ring_f, self.field("FD2", fld_f, F=F), hom_g_, F=self.Q, S=F, f=g)
            surj_g = self.rat("QU4a", fld_f, hom_f, inj_f, surj_f, hom_g_, ag_g_, g=g)
            bij_g = self.quote("BJ3", inj_g, surj_g, f=g, X=self.carrier(self.Q), Y=self.carrier(F))
            hom_loc = self.iff_out(self.loc_transfer("CT11", f=g, S=F), hom_g_, True)
            bij_loc = self.replace(self.left(self.rat("Q0")), bij_g,
                                   lambda t: self.op("IsBijection", g, t, self.carrier(F)))
            iso_loc = self.cite("環同型:導入", args=(hom_loc, bij_loc), terms={"f": g, "R": self.qloc, "S": F})
            iso_g = self.iff_out(self.loc_transfer("CT13", f=g, S=F), iso_loc)
            return self.ei(self.pair(iso_g, ag_g_), "g", phi_iso, g)

        ex_iso = self.using_witness(ex_g, "g", use_g)
        pg = self.assume(phi_iso)
        ph = self.assume(self.parse("IsRingIso(h, ℚ, F) ∧ (∀ x. (x ∈ Car(ℤ) → ev(h, ev(ιℚ, x)) = ev(f, x)))"))
        hom_g2 = self.cite("環同型:環準同型である", args=(self.left(pg),), terms={"f": g, "R": self.Q, "S": F})
        hom_h2 = self.cite("環同型:環準同型である", args=(self.left(ph),), terms={"f": h, "R": self.Q, "S": F})
        eq_gh = self.rat("QU3", ring_f, hom_g2, hom_h2, T=F, g=g, h=h)
        uniq_iso = self.close_all((pg, ph), eq_gh, ("g", "h"))
        self.cite("一意存在:存在と一意性から", props={"φ¹": (phi_iso, ("g",))}, args=(ex_iso, uniq_iso))
        self.finish_rat("QU4")

    def transfer_component(self, key, **terms):
        car, add, mul = self.unpack(self.rat("Q0"), 2)
        arguments = {"CT1": (mul,), "CT2": (add,), "CT3": (car, add), "CT4": (car, add)}
        return self.ordered_ring(key, *arguments[key], R=self.Q, T=self.qloc, **terms)

    def loc_transfer(self, key, *facts, **terms):
        car, add, mul = self.unpack(self.rat("Q0"), 2)
        dom = self.rat("ZD4")
        ring = self.ring("CR1", self.field("LR11", self.field("DM1", dom, R=self.Z),
                         self.field("NZ3", dom, R=self.Z), R=self.Z, S=self.nz), R=self.qloc)
        monoid = self.ring("R2", ring, R=self.qloc)
        equalities = (car, mul) if key in ("CT5", "CT8", "CT14") else (car, add, mul)
        return self.ordered_ring(key, *map(self.sym, equalities), monoid, *facts,
                                 R=self.qloc, T=self.Q, **terms)

    def loc_decomposition(self, comm, mult, a, b, ma, mb_nz):
        decomp = self.field("LR17", comm, mult, ma, mb_nz, R=self.Z, S=self.nz, a=a, s=b)
        inv = self.field("LR16a", comm, mult, mb_nz, R=self.Z, S=self.nz, s=b)
        left, right = self.ev(self.qmap, a), self.ev(self.qmap, b)
        transferred = self.loc_transfer("CT8", inv, x=right)
        equality = self.chain(
            decomp, self.sym(self.transfer_component("CT1", x=left, y=self.inverse(self.qloc, right))),
            self.congruence(self.right(transferred), lambda t: self.multiply(self.Q, left, t)),
        )
        return equality, self.left(transferred)

    def transfer_unique_extension(self, unique, target):
        # Apply component transport to each homomorphism under the quantifier.
        predicates = self.opened(self.tokens(unique), "g")
        g, h = map(self.atom, "gh")
        _, agreement = self.parts(predicates)
        predicate_q = self.conj(self.op("IsRingHom", g, self.Q, target), agreement)
        source_props = {"φ¹": (predicates, ("g",))}
        target_props = {"φ¹": (predicate_q, ("g",))}
        exists = self.cite("一意存在:存在", props=source_props, args=(unique,))

        def introduce(fact):
            hom = self.iff_out(self.loc_transfer("CT11", f=g, S=target), self.left(fact))
            return self.ei(self.pair(hom, self.right(fact)), "g", predicate_q, g)

        existence = self.using_witness(exists, "g", introduce)
        qg = self.assume(predicate_q)
        qh = self.assume(self.ps.compute_substituted_tokens(
            self.fid(predicate_q), self.sigma(terms={"g": h}),
        ))
        source_facts = tuple(self.pair(
            self.iff_out(self.loc_transfer("CT11", f=v, S=target), self.left(fact), True),
            self.right(fact),
        ) for v, fact in ((g, qg), (h, qh)))
        equality = self.cite("一意存在:一意性", props=source_props, terms={"y": g, "t": h},
                             args=(unique, *source_facts))
        pairwise = self.close_all((qg, qh), equality, ("g", "h"))
        return self.cite("一意存在:存在と一意性から", props=target_props, args=(existence, pairwise))


class RationalOrderProofs(OrderedRingProofs):
    @contextmanager
    def proving(self, key, base="ℤ"):
        name, texts, target = STATEMENTS[key]
        self.base = self.atom(base)
        self.goal = self.parse(target)
        premises = tuple(map(self.parse, texts))
        yield self.start(premises)
        self.finish(name, self.goal, premises=premises)

    def claim(self, key, **terms):
        name, texts, _ = (STATEMENTS if key in STATEMENTS else INTEGER_STATEMENTS)[key]
        subs = {self.atom(v)[0].symbol_id: t for v, t in terms.items()}
        arguments = [self.need([item for token in self.parse(text)
                                for item in subs.get(token.symbol_id, [token])]) for text in texts]
        return self.cite(name, args=arguments, terms=terms)

    ev = GrothendieckProofs.ev

    def qclass(self, a, b):
        return self.op("EqClass", self.parse("LocRel(ℤ, NonZero(ℤ))"), self.ordered(a, b))

    def seed(self):
        self.projections()
        self.embedding()
        self.archimedean()
        self.square_descent()
        self.incompleteness()
        self.absolute_value()
        self.ordered_field_embedding()

    def projections(self):
        Z, Q = map(self.atom, ("ℤ", "ℚ"))
        a, b, c, d, z, A = map(self.atom, "abcdzA")
        use, rw, claim = self.use, self.rw, self.claim
        with self.proving("QO1"):
            claim("ZD4")
            rw(use("FO4"), self.sym(self.definition("ℚ")))

        with self.proving("QO2"):
            claim("ZO10")
            for term in (b, d):
                self.iff_out(use("NZ2", term), self.pair(self.mem(term), self.need(self.neg(
                    self.eq(term, self.op("zero", Z)),
                ))), True)
            row = rw(self.definition("le", Q, self.qclass(a, b), self.qclass(c, d)), claim("QO1"))
            other = use("FO1", a=a, s=b, b=c, t=d)
            self.iff_chain(row, other)

        for key, rule in (("QO3", "FO12"), ("QO4", "FO11"), ("QO5", "FO8")):
            with self.proving(key) as facts:
                claim("ZO10")
                if key == "QO4":
                    rw(facts[0], self.definition("ℚ"))
                terms = {"a": a, "s": b, "b": c, "t": d} if key == "QO3" else {}
                result = use(rule, **terms)
                if key != "QO4":
                    rw(result, self.sym(self.definition("ℚ")))

        with self.proving("QO13"):
            self.definition("IsBoundedAbove", A, Q)

    def embedding(self):
        Z, Q, iz, iq = map(self.atom, ("ℤ", "ℚ", "ιℤ", "ιℚ"))
        x, u, n = map(self.atom, "xun")
        omega = self.atom("ω")
        use, rw, claim = self.use, self.rw, self.claim
        with self.proving("QO6"):
            claim("ZO10")
            rw(use("FO9"), self.sym(self.definition("ℚ")), self.sym(self.definition("ιℚ")))

        with self.proving("QO7", "ℚ"):
            claim("QO5")
            use("OF6")

        with self.proving("QO8"):
            claim("ZO10")
            image = self.op("Image", iz, omega)
            composed = self.op("∘", iq, iz)
            eq = rw(use("FO13"), self.sym(self.definition("ℚ")),
                    self.sym(self.definition("ιℚ")), claim("ZO12"))
            claim("E2")
            claim("QE3")
            claim("QE5")
            sc, sz, sw = self.carrier_is_set(Q), self.carrier_is_set(Z), self.cite("自然数:ωの集合性")
            cz, cq = self.carrier(Z), self.carrier(Q)
            miz = use("IJ1", f=iz, X=omega, Y=cz)
            miq = use("IJ1", f=iq, X=cz, Y=cq)
            use("IJ1", f=composed, X=omega, Y=cq)
            left = use("IM2", f=iq, X=cz, Y=cq, a=image, y=x)
            right = use("IM2", f=composed, X=omega, Y=cq, a=omega, y=x)
            li, le = self.parts(self.tokens(left))
            ri, re = self.parts(self.tokens(right))

            def value(mn):
                return self.cite("写像:合成の値", args=(sw, sz, sc, miz, miq, mn),
                                 terms={"f": iz, "g": iq, "X": omega, "Y": cz, "Z": cq, "x": n})

            def forward(h):
                def at_u(facts):
                    _, in_image, val = self.unpack(facts, 3)
                    raw = self.iff_out(claim("ZOimg", x=u), in_image)
                    def at_n(witness):
                        mn, un = self.unpack(witness, 2)
                        uv = self.congruence(self.sym(un), lambda t: self.ev(iq, t))
                        return self.introduce(re, (n,), self.join(mn, mn, self.chain(value(mn), uv, val)))
                    return self.witnesses(raw, "n", at_n)
                return self.iff_out(right, self.witnesses(self.iff_out(left, h), "u", at_u), True)

            def backward(h):
                def at_n(facts):
                    mn, _, val = self.unpack(facts, 3)
                    i = self.ev(iz, n)
                    ix = claim("ZOimg", x=i)
                    _p, p = self.parts(self.tokens(ix))
                    member = self.iff_out(ix, self.introduce(p, (n,), self.pair(mn, self.refl(i))), True)
                    in_z = claim("Zimage")
                    agreement = self.trans(self.sym(value(mn)), val)
                    return self.introduce(le, (i,), self.join(in_z, member, agreement))
                return self.iff_out(left, self.witnesses(self.iff_out(right, h), "n", at_n), True)

            pointwise = self.gen(self.both(forward, backward, self.iff(li, ri)), "x")
            equality = self.apply(self.uis(self.ax("ZF外延性公理"), self.op("Image", iq, image), self.op("Image", composed, omega)),
                                  use("IM1", f=iq, X=cz, Y=cq, a=image),
                                  use("IM1", f=composed, X=omega, Y=cq, a=omega), pointwise)
            self.trans(eq, equality)

    def archimedean(self):
        Z, Q, iq = map(self.atom, ("ℤ", "ℚ", "ιℚ"))
        a, b, n, u, z = map(self.atom, "abnuz")
        use, rw, claim = self.use, self.rw, self.claim

        with self.proving("QOlargeRep"):
            claim("ZO13")
            claim("QO5")
            zero, one, _, _, mul = self.arithmetic()
            ab = self.op("abs", Z, a)
            use("AB4", a)
            exists = use("AR4", ab)

            def larger(witness):
                mn, larger_abs = self.unpack(witness, 2)
                self.natural_member(n)
                self.right(use("AB7", a))
                use("LT4", zero, ab, n)
                use("LT4", a, ab, n)
                claim("ZO14", x=b)
                rw(use("ORG14", one, b, n), use("A15", n))
                use("LT5", a, n, mul(n, b))
                pos_b = self.need(self.op("lt", Z, zero, b))
                use("ORG13")
                y = self.ev(iq, n)
                q = self.qclass(a, b)
                i_eq = claim("QE1", x=n)
                backward = rw(claim("QO3", a=n, b=one, c=a, d=b), self.sym(i_eq), use("A15", a))
                no_le = use("LT3", a, mul(n, b))
                no_reverse = self.deny(self.op("le", Q, y, q),
                                       lambda h: self.not_out(no_le, self.iff_out(backward, h)))
                claim("QE2")
                use("RH6", n, f=iq, S=Q)
                # Carrier membership for the fraction class is independent of its order.
                self.iff_out(use("NZ2", b), self.pair(self.mem(b), self.opposite(self.unequal(pos_b))), True)
                claim("ZD4")
                base_class = use("FOclass", a=a, s=b)
                q0_car = self.left(claim("Q0"))
                rw(base_class, self.congruence(self.definition("Frac", Z), self.carrier), self.sym(q0_car))
                large = self.iff_out(use("LO4", y, q, base=Q), no_reverse)
                return self.introduce(self.goal, (n,), self.pair(mn, large))

            self.witnesses(exists, "n", larger)

        with self.proving("QOnatImage"):
            claim("Z15")
            claim("Q10")
            claim("QE2")
            all_members = use("NIa", f=iq, S=Q)
            self.mp(self.ui(all_members, n), self.need(self.member(n, self.op("NatIn", Z))))

        with self.proving("QOlarge", "ℚ"):
            exists = claim("QO4")

            def choose(facts):
                *_, eq = self.unpack(facts, 4)
                def record(witness):
                    mn, large = self.unpack(witness, 2)
                    y = self.ev(iq, n)
                    return self.introduce(self.goal, (y,), self.pair(claim("QOnatImage"), rw(large, self.sym(eq))))

                return self.witnesses(claim("QOlargeRep"), "n", record)

            self.witnesses(exists, "ab", choose)

        with self.proving("QO9", "ℚ"):
            claim("QO5")
            field = self.op("NatIn", Q)
            bounded = self.op("IsBoundedAbove", field, Q)

            def impossible(h):
                rule = use("UB4", A=field)
                owners = self.right(self.iff_out(rule, h))

                def at_upper(upper):
                    use("UB1", u=u, A=field)

                    def at_larger(facts):
                        self.unpack(facts, 2)
                        self.natural_member(n)
                        return self.not_out(use("LT3", u, n), use("UB2", u=u, a=n, A=field))

                    return self.witnesses(claim("QOlarge", z=u), "n", at_larger)

                return self.witnesses(owners, "u", at_upper)

            self.deny(bounded, impossible)
            use("AR3")

    def absolute_value(self):
        Z, Q, iq = map(self.atom, ("ℤ", "ℚ", "ιℚ"))
        a, b, x = map(self.atom, "abx")
        z0, q0, q1 = self.op("zero", Z), self.op("zero", Q), self.op("unit", Q)
        use, rw, claim = self.use, self.rw, self.claim

        def abs_z(t):
            return self.op("abs", Z, t)

        def abs_q(t):
            return self.op("abs", Q, t)

        def inv(t):
            return self.op("inv", Q, t)

        with self.proving("QO15"):
            claim("ZO10")
            claim("QO5")
            claim("QE2")
            iz = self.ev(iq, x)
            use("RH6", x, f=iq, S=Q)
            zero = use("RH8", f=iq, S=Q)

            def by_sign(fact, positive):
                t, u = (z0, x) if positive else (x, z0)
                key = "AB1" if positive else "AB2"
                mapped = rw(self.iff_out(claim("QO6", x=t, y=u), fact), zero)
                eq = use(key, iz, base=Q)
                eq_z = use(key, x)
                if not positive:
                    eq = self.trans(eq, self.sym(use("RH9", x, f=iq, S=Q)))
                return self.trans(eq, self.congruence(self.sym(eq_z), lambda t: self.ev(iq, t)))

            order = use("LO2", z0, x)
            self.split(order, lambda h: by_sign(h, True), lambda h: by_sign(h, False))

        with self.proving("QOabsInv", "ℚ"):
            claim("QO5")
            use("ORG13")
            self.weaken(use("ORG13"))
            unit_abs = use("AB1", q1)
            abs_zero = use("AB5", x)
            self.deny(self.eq(abs_q(x), q0), lambda h: self.not_out(self.need(self.neg(self.eq(x, q0))),
                                                                  self.iff_out(abs_zero, h)))
            pair = use("FD8", x)
            eq = self.chain(self.sym(use("AB8", x, inv(x))), self.congruence(self.left(pair), abs_q), unit_abs)
            solution = self.iff_out(use("FD10", a=abs_q(x), b=q1, x=abs_q(inv(x))), eq)
            rw(solution, use("A15", inv(abs_q(x))))

        with self.proving("QOabsNZ"):
            claim("ZO10")
            test = use("AB5", b)
            self.deny(self.eq(abs_z(b), z0), lambda h: self.not_out(self.need(self.neg(self.eq(b, z0))),
                                                                  self.iff_out(test, h)))

        with self.proving("QO14"):
            claim("ZO10")
            claim("QO5")
            claim("QE2")
            aa, bb = self.ev(iq, a), self.ev(iq, b)
            for value in (a, b):
                use("RH6", value, f=iq, S=Q)
            decomp, invertible = self.unpack(claim("Qdecomp"), 2)
            use("ORG2", base=Q)
            noninvertible_zero = use("FD6", R=Q)
            self.deny(self.eq(bb, q0), lambda h: self.not_out(noninvertible_zero, rw(invertible, h)))
            abs_multiplication = use("AB8", aa, inv(bb), base=Q)
            abs_inverse = claim("QOabsInv", x=bb)
            abs_a, abs_b = (claim("QO15", x=value) for value in (a, b))
            self.mem(abs_z(a))
            self.mem(abs_z(b))
            claim("QOabsNZ")
            absolute_decomp = self.left(claim("Qdecomp", a=abs_z(a), b=abs_z(b)))
            self.trans(self.congruence(decomp, abs_q),
                       self.trans(rw(abs_multiplication, abs_inverse, abs_a, abs_b), self.sym(absolute_decomp)))

    def incompleteness(self):
        Q = self.atom("ℚ")
        s = self.atom("s")
        use, claim = self.use, self.claim
        with self.proving("QO11", "ℚ"):
            claim("QO5")
            def impossible(h):
                use("CF2", F=Q)
                exists = use("SQ1")
                absent = claim("QO10")
                raw, = self.parts(self.tokens(absent))

                def witness(facts):
                    ms, _, eq = self.unpack(facts, 3)
                    return self.introduce(raw, (s,), self.pair(ms, eq))

                return self.not_out(absent, self.witnesses(exists, "s", witness))

            self.deny(self.op("HasLubProperty", Q), impossible)

        with self.proving("QO12", "ℚ"):
            no_lub = claim("QO11")
            self.deny(self.op("IsCompleteOrderedField", Q),
                      lambda h: self.not_out(no_lub, self.right(use("CF1", F=Q))))

    def square_descent(self):
        self.square_identities()
        self.square_comparison()
        self.square_denominators()
        self.square_rational()

    def square_identities(self):
        x, y, a, b, c, d = map(self.atom, "xyabcd")
        use, rw, claim = self.use, self.rw, self.claim
        with self.proving("QOtwice"):
            claim("Z15")
            _, one, _, _, _ = self.arithmetic()
            rw(use("R4", one, one, x), use("A14", x))

        with self.proving("QOsqAdd"):
            claim("Z16")
            _, _, add, _, _ = self.arithmetic()
            rw(use("R4", x, y, add(x, y)), use("R3", x, x, y), use("R3", y, x, y), use("CR2", y, x))

        with self.proving("QOshuffle"):
            claim("Z15")
            _, _, add, _, _ = self.arithmetic()
            self.chain(
                use("R7", a, b, add(c, d)),
                self.congruence(self.sym(use("R7", b, c, d)), lambda t: add(a, t)),
                self.congruence(self.congruence(use("R8", b, c), lambda t: add(t, d)), lambda t: add(a, t)),
                self.congruence(use("R7", c, b, d), lambda t: add(a, t)),
                self.sym(use("R7", a, c, add(b, d))),
            )

        with self.proving("QOsqPair"):
            claim("Z15")
            _, _, add, neg, mul = self.arithmetic()
            left, cross, right = mul(x, x), mul(x, y), mul(y, y)
            minus = neg(cross)
            expand_plus = claim("QOsqAdd")
            expand_minus = rw(claim("QOsqAdd", y=neg(y)), use("R22", y, y), use("R21", x, y))
            both = self.chain(
                self.congruence(expand_plus, lambda t: add(t, mul(add(x, neg(y)), add(x, neg(y))))),
                self.congruence(expand_minus, lambda t: add(add(add(left, cross), add(cross, right)), t)),
            )
            shuffle = claim("QOshuffle", a=add(left, cross), b=add(cross, right),
                            c=add(left, minus), d=add(minus, right))
            grouped = rw(shuffle, claim("QOshuffle", a=left, b=cross, c=left, d=minus),
                         claim("QOshuffle", a=cross, b=right, c=minus, d=right), use("R13", cross),
                         use("R10", add(left, left)), use("R11", add(right, right)),
                         self.sym(claim("QOtwice", x=left)), self.sym(claim("QOtwice", x=right)))
            self.trans(both, grouped)

        with self.proving("QOc") as (_, _, equation):
            claim("Z15")
            _, _, add, neg, mul = self.arithmetic()
            gap = add(a, neg(b))
            numerator = add(b, neg(gap))
            to_sum = self.chain(
                use("R8", b, gap), use("R7", a, neg(b), b),
                self.congruence(use("R14", b), lambda t: add(a, t)), use("R10", a),
            )
            pair = rw(claim("QOsqPair", x=b, y=gap), to_sum, equation)
            _, one, _, _, _ = self.arithmetic()
            common = mul(add(one, one), mul(b, b))
            lower_square = mul(numerator, numerator)
            target_square = mul(add(one, one), mul(gap, gap))
            rw(pair, use("R8", common, lower_square), use("R8", common, target_square))
            use("R15", lower_square, target_square, common)

    def square_comparison(self):
        a, b = map(self.atom, "ab")
        use, rw, claim = self.use, self.rw, self.claim
        with self.proving("QOb") as (*_, equation):
            claim("ZO10")
            zero, one, add, _, mul = self.arithmetic()
            two = add(one, one)
            aa, bb, ab, ba = mul(a, a), mul(b, b), mul(a, b), mul(b, a)
            db = mul(two, b)
            two_bb = mul(two, bb)
            use("ORGq")
            use("ORG5", b, b)
            rw(use("ORG15", one, two, bb), use("A15", bb), use("CR2", bb, two))

            def bad_first(h):
                use("ORG14", a, b, a)
                rw(use("ORG14", a, b, b), use("CR2", b, a))
                violation = rw(use("PS2", aa, ab, bb), equation)
                return self.not_out(use("LT3", bb, two_bb), violation)

            no_first = self.deny(self.op("le", self.base, a, b), bad_first)
            below_a = self.iff_out(use("LO4", a, b), no_first)
            rw(use("ORG15", b, a, a), equation)

            def bad_second(h):
                bad = rw(use("ORG14", db, a, b), use("CR2", b, db), use("A8", two, b, b), use("CR2", b, a))
                return self.not_out(use("LT3", ab, two_bb), bad)

            no_second = self.deny(self.op("le", self.base, db, a), bad_second)
            self.pair(below_a, self.iff_out(use("LO4", db, a), no_second))

        with self.proving("QOabsSquare") as (*_, equation):
            claim("ZO10")
            zero, one, add, _, mul = self.arithmetic()
            aa, bb, ab = mul(a, a), mul(b, b), self.op("abs", self.base, a)
            use("ORG12", a)
            original = self.chain(self.sym(use("AB8", a, a)), use("AB1", aa), equation)
            use("ORG5", b, b)
            use("ORG18")
            product_pos = use("ORG5", add(one, one), bb)
            le = use("AB4", a)

            def zero_abs(h):
                eq = rw(original, h, use("R18", zero))
                return self.not_out(self.unequal(product_pos), eq)

            ne = self.deny(self.eq(ab, zero), zero_abs)
            self.pair(self.strict(le, self.opposite(ne)), original)

    def square_denominators(self):
        Z, a, b, u = map(self.atom, ("ℤ", "a", "b", "u"))
        den = self.parse(DENOMINATORS)
        use, rw, claim = self.use, self.rw, self.claim
        with self.proving("QOdenSet"):
            self.carrier_is_set(Z)
            self.separation(self.carrier(Z), "b", self.conj(self.parse("lt(ℤ, zero(ℤ), b)"), self.parse(SOLUTION)))

        with self.proving("QOdenMem"):
            rule = self.criterion(claim("QOdenSet"), b)
            self.both(lambda h: self.right(self.iff_out(rule, h)),
                      lambda h: self.iff_out(rule, self.pair(self.element(self.set_member(self.left(h))), h), True))

        with self.proving("QOdenBound"):
            claim("Z15")
            zero = self.op("zero", Z)
            member = self.assume(self.member(b, den))
            mb, pos, _ = self.unpack(self.iff_out(claim("QOdenMem"), member), 3)
            lower = self.gen(self.close(member, self.weaken(pos)), "b")
            self.fold("IsLowerBound", zero, den, Z, fact=self.pair(self.mem(zero), lower))
            mb = self.assume(self.member(b, den))
            inclusion = self.subset_in(den, self.carrier(Z), self.gen(self.close(mb, self.left(self.iff_out(claim("QOdenMem"), mb))), "b"))
            rule = use("LB4", A=den)
            _, p = self.parts(self.tokens(rule))
            _, exists = self.parts(p)
            bound = self.need(self.op("IsLowerBound", zero, den, Z))
            self.iff_out(rule, self.pair(inclusion, self.introduce(exists, (zero,), bound)), True)

        with self.proving("QOd") as (minimum,):
            claim("ZO10")
            zero, one, add, neg, mul = self.arithmetic()
            b_in = self.left(self.unfold(minimum))
            _, pos, witness = self.unpack(self.iff_out(claim("QOdenMem"), b_in), 3)
            lb = self.right(self.unfold(minimum))

            def smaller(solution):
                self.unpack(solution, 2)
                positive, _ = self.unpack(claim("QOabsSquare"), 2)
                v = self.op("abs", Z, a)
                db = mul(add(one, one), b)
                smaller, larger = self.unpack(claim("QOb", a=v), 2)
                gap = add(v, neg(b))
                next_den = add(b, neg(gap))
                pos_gap = rw(use("ORG8", b, v, neg(b)), use("R13", b))
                less = rw(use("ORG8", v, db, neg(b)), claim("QOtwice", x=b), use("R7", b, b, neg(b)),
                          use("R13", b), use("R10", b))
                descent = claim("QOc", a=v)
                criterion = claim("QOdenMem", b=gap)
                _, packed = self.parts(self.tokens(criterion))
                _, tail = self.parts(packed)
                _, ex = self.parts(tail)
                smaller_in = self.iff_out(criterion, self.join(
                    self.mem(gap), pos_gap, self.introduce(ex, (next_den,), self.pair(self.mem(next_den), descent)),
                ), True)
                order = self.mp(self.ui(lb, gap), smaller_in)
                return self.not_out(use("LT3", gap, b), order)

            self.witnesses(witness, "a", smaller)

        with self.proving("QOa") as (ma, mb, pos, eq):
            rule = claim("QOdenMem")
            _, packed = self.parts(self.tokens(rule))
            _, tail = self.parts(packed)
            _, exists = self.parts(tail)
            hit = self.iff_out(rule, self.join(mb, pos, self.introduce(exists, (a,), self.pair(ma, eq))), True)
            self.ei(hit, "b", self.member(b, den), b)
            claim("QOdenBound")
            minimum = claim("ZO15", A=den)
            self.witnesses(minimum, "u", lambda fact: claim("QOd", b=u))

    def square_rational(self):
        Z, Q, iq = map(self.atom, ("ℤ", "ℚ", "ιℚ"))
        a, b, q = map(self.atom, "abq")
        use, rw, claim = self.use, self.rw, self.claim
        with self.proving("QOtwo"):
            claim("Z15")
            claim("QE2")
            _, one, add, _, _ = self.arithmetic()
            unit = use("RH2", f=iq, S=Q)
            representation = rw(use("RH3", one, one, f=iq, S=Q), unit)
            self.trans(self.sym(representation), claim("QE1", x=add(one, one)))

        with self.proving("QOclear") as (*_, equation):
            claim("ZO10")
            zero, one, add, _, mul = self.arithmetic()
            aa, bb = mul(a, a), mul(b, b)
            two = add(one, one)
            pos = self.need(self.op("lt", Z, zero, b))
            self.opposite(self.unequal(pos))
            prod = self.chain(self.sym(claim("Q5", c=a, d=b)), equation, claim("QOtwo"))
            self.opposite(self.unequal(use("ORG5", b, b)))
            self.opposite(self.unequal(use("ORG13")))
            compare = claim("Q3", a=aa, b=bb, c=two, d=one)
            rw(self.iff_out(compare, prod), use("A15", aa))

        with self.proving("QO10", "ℚ"):
            def impossible(exists):
                def with_q(fact):
                    mq, eq = self.unpack(fact, 2)
                    def with_rep(rep):
                        _, _, _, same = self.unpack(rep, 4)
                        rw(eq, same)
                        claim("QOclear")
                        return claim("QOa")

                    return self.witnesses(claim("QO4", z=q), "ab", with_rep)

                return self.witnesses(exists, "q", with_q)

            self.deny(self.parse(SQRT_Q), impossible)

    # ------------------------------------------------------------------
    # The order embedding of ℚ into an arbitrary ordered field
    # ------------------------------------------------------------------
    def ordered_field_embedding(self):
        Z, Q, iq, F, R, g = map(self.atom, ("ℤ", "ℚ", "ιℚ", "F", "R", "g"))
        a, b, c, d, x, y, p, q = map(self.atom, "abcdxypq")
        use, rw, claim = self.use, self.rw, self.claim
        mul = lambda r, left, right: self.op("op", r, left, right)
        le = lambda r, left, right: self.op("le", r, left, right)

        with self.proving("QHa") as (mz,):
            claim("QO5")
            claim("QE2")

            def represent(facts):
                ma, mb, positive, equal = self.unpack(facts, 4)
                self.opposite(self.unequal(positive))
                split, invertible = self.unpack(claim("Qdecomp"), 2)
                ia, ib = self.ev(iq, a), self.ev(iq, b)
                use("RH6", a, f=iq, R=Z, S=Q)
                use("RH6", b, f=iq, R=Z, S=Q)
                use("G7", S=Q, g=ib)
                inverse = self.op("inv", Q, ib)
                cleared = self.chain(
                    self.congruence(self.trans(equal, split), lambda w: mul(Q, w, ib)),
                    use("A8", ia, inverse, ib, base=Q),
                    self.congruence(use("G9", S=Q, g=ib), lambda w: mul(Q, ia, w)),
                    use("A15", ia, base=Q),
                )
                return self.introduce(self.goal, (a, b), self.join(ma, mb, positive, cleared))

            self.witnesses(claim("QO4"), ("a", "b"), represent)

        with self.proving("QHb", "R") as (ordered, mx, my, mp, mq, pp, pq, ex, ey):
            m = mul(R, p, q)
            use("A7", p, q)
            positive = use("ORG5", p, q)
            left = self.chain(
                self.congruence(self.sym(ex), lambda w: mul(R, w, q)),
                use("A8", x, p, q),
                use("CR2", x, m),
            )
            right = self.chain(
                self.congruence(self.sym(ey), lambda w: mul(R, w, p)),
                use("A8", y, q, p),
                self.congruence(use("CR2", q, p), lambda w: mul(R, y, w)),
                use("CR2", y, m),
            )
            low, high = mul(R, m, x), mul(R, m, y)

            def reflect(h):
                def impossible(denied):
                    self.iff_out(use("LO4", x, y), denied)
                    use("ORG15", y, x, m)
                    return self.not_out(use("LT3", high, low), h)
                return self.by_contradiction(le(R, x, y), impossible)

            fact = self.iff_in(
                self.by_assumption(le(R, x, y), lambda h: use("ORG14", x, y, m)),
                self.by_assumption(le(R, low, high), reflect),
            )
            rw(fact, self.sym(left), self.sym(right))

        with self.proving("QHc", "F") as (ofield, hom, mx, my, ma, mb, mc, md, pb, pd, ex, ey):
            claim("QO5")
            iota = claim("QE2")
            claim("Z15")
            integral = dict(f=iq, R=Z, S=Q)
            rational = dict(f=g, R=Q, S=F)
            ia, ib, ic, idd = (self.ev(iq, n) for n in (a, b, c, d))
            for n in (a, b, c, d):
                use("RH6", n, **integral)
            claim("ZH21", T=Q, f=iq, x=b)
            claim("ZH21", T=Q, f=iq, x=d)
            in_q = claim("QHb", R=Q, p=ib, q=idd, s=ia, t=ic)
            ad, cb = mul(Z, a, d), mul(Z, c, b)
            mad, mcb = use("A7", a, d, base=Z), use("A7", c, b, base=Z)
            iota_ad = self.sym(use("RH4", a, d, **integral))
            iota_cb = self.sym(use("RH4", c, b, **integral))
            in_q = rw(in_q, iota_ad, iota_cb)

            gx, gy = self.ev(g, x), self.ev(g, y)
            for point in (x, y, ia, ib, ic, idd):
                use("RH6", point, **rational)
            composite = self.op("∘", g, iq)
            use("RH11", f=iq, R=Z, S=Q, T=F, **{"f′": g})
            sets = tuple(self.carrier_is_set(r) for r in (Z, Q, F))
            maps = use("RH1", **integral), use("RH1", **rational)

            def value(point, member):
                return self.cite("写像:合成の値", args=(*sets, *maps, member), terms={
                    "X": self.carrier(Z), "Y": self.carrier(Q), "Z": self.carrier(F),
                    "f": iq, "g": g, "x": point,
                })

            for n, member, positive in ((b, mb, pb), (d, md, pd)):
                rw(claim("ZH21", T=F, f=composite, x=n), value(n, member))
            for point, denominator, numerator, cleared, at in ((x, ib, ia, ex, gx), (y, idd, ic, ey, gy)):
                self.chain(self.sym(use("RH4", point, denominator, **rational)),
                           self.congruence(cleared, lambda w: self.ev(g, w)))
            in_f = claim("QHb", R=F, x=gx, y=gy, p=self.ev(g, ib), q=self.ev(g, idd),
                         s=self.ev(g, ia), t=self.ev(g, ic))
            in_f = rw(in_f, self.sym(use("RH4", ia, idd, **rational)),
                      self.sym(use("RH4", ic, ib, **rational)), iota_ad, iota_cb)
            embedding = self.right(claim("ZH24", T=F, f=composite))
            on_integers = self.apply(self.uis(embedding, ad, cb), mad, mcb)
            on_integers = rw(on_integers, value(ad, mad), value(cb, mcb))
            integers_q = claim("QO6", x=ad, y=cb)

            def forward(h):
                integers = self.iff_out(integers_q, self.iff_out(in_q, h), True)
                return self.iff_out(in_f, self.iff_out(on_integers, integers), True)

            def backward(h):
                integers = self.iff_out(on_integers, self.iff_out(in_f, h), True)
                return self.iff_out(in_q, self.iff_out(integers_q, integers), True)

            self.both(forward, backward)

        with self.proving("QH1", "F"):
            def compare(_, mx, my):
                first = claim("QHa", z=x)
                second = claim("QHa", z=y)

                def with_first(facts):
                    ma, mb, pb, ex = self.unpack(facts, 4)

                    def with_second(others):
                        mc, md, pd, ey = self.unpack(others, 4)
                        return claim("QHc")

                    return self.witnesses(second, ("c", "d"), with_second)

                return self.witnesses(first, ("a", "b"), with_first)

            self.law(self.parse(ORDER_Q), "xy", compare)

        with self.proving("QH2", "F"):
            claim("Q10")
            use("OF2")
            use("FD2")
            use("FD13", f=g, F=Q, S=F)

        with self.proving("QH3", "F"):
            use("OF1")
            use("OF2")
            self.need(self.op("IsRing", F))
            f = self.atom("f")

            def with_integers(_):
                self.left(claim("ZH24", T=F))
                unique = claim("QU2")
                body = self.opened(self.tokens(unique), "g")
                exists = self.cite("一意存在:存在", props={"φ¹": (body, ("g",))}, args=(unique,))

                def extended(facts):
                    ring_hom = self.left(facts)
                    order = claim("QH1")
                    injective = claim("QH2")
                    return self.introduce(self.goal, (g,), self.join(ring_hom, injective, order))

                return self.using_witness(exists, "g", extended)

            self.using_witness(claim("ZH19", T=F), "f", with_integers)

