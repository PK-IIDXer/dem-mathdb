"""Validated proofs for integral domains, fields, localizations, and fraction fields."""

from dem.db.seeds._variable_pool import ensure_variable, get_variable
from dem.db.seeds.public_fields_data import (
    DEFINITIONS,
    LOC_ADD_GRAPH,
    LOC_DESC_GRAPH,
    LOC_MAP_GRAPH,
    LOC_MUL_GRAPH,
    PRINCIPAL_IDEAL,
    STATEMENTS,
    THEOREM_NAMES,
    loc_add_value,
    loc_desc_value,
    loc_mul_value,
)
from dem.db.seeds.public_grothendieck import GrothendieckProofs
from dem.db.seeds.public_quotient_rings import QuotientRingProofs
from dem.db.seeds.public_set_tools import completed
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService


def register_definitions(session):
    formulas = FormulaService(session)
    definitions = DefinitionService(session, authoring_via="seed")
    ensure_variable(session, "F")
    for name, kind, parameters, body, latex in DEFINITIONS:
        ids = tuple(get_variable(session, parameter).id for parameter in parameters)
        key = f"dem.public.fields::{name}"
        formula = formulas.register(formulas.parse_text(body)[0])
        definitions.register(
            kind(name, ids, formula.id, latex_template=latex),
            public_id_keys=DefinitionPublicIdKeys(key, key, key),
        )


def seed_public_fields(session):
    names = tuple(name for name, *_ in DEFINITIONS)
    if completed(session, THEOREM_NAMES, tuple(f"{name} 定義公理" for name in names), (), names):
        return
    register_definitions(session)
    FieldProofs(session, "fields").seed()


class FieldProofs(GrothendieckProofs, QuotientRingProofs):
    def field(self, key, *args, **terms):
        return self.cite(STATEMENTS[key][0], terms=terms, args=args)

    def begin_field(self, key):
        return self.start(tuple(map(self.parse, STATEMENTS[key][1])))

    def finish_field(self, key):
        name, premises, conclusion = STATEMENTS[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))
        self.start()

    def exfalso(self, bot, target):
        return self.mp(self.ax("false", {"φ": target}), bot)

    def dne(self, not_not_p):
        p = self.parts(self.parts(self.tokens(not_not_p))[0])[0]
        return self.mp(self.cite("二重否定除去", props={"φ": p}), not_not_p)

    def em(self, p):
        return self.cite("排中律", props={"φ": p})

    def extensional(self, set_a, set_b, pointwise):
        a = self.parts(self.tokens(set_a))[0]
        b = self.parts(self.tokens(set_b))[0]
        return self.apply(self.uis(self.ax("ZF外延性公理"), a, b), set_a, set_b, pointwise)

    def loc_rel(self, R=None, S=None):
        R = self.atom("R") if R is None else R
        S = self.atom("S") if S is None else S
        return self.op("LocRel", R, S)

    def loc_ring(self, R=None, S=None):
        R = self.atom("R") if R is None else R
        S = self.atom("S") if S is None else S
        return self.op("Loc", R, S)

    def loc_map(self, R=None, S=None):
        R = self.atom("R") if R is None else R
        S = self.atom("S") if S is None else S
        return self.op("LocMap", R, S)

    def loc_pairs(self, R=None, S=None):
        R = self.atom("R") if R is None else R
        S = self.atom("S") if S is None else S
        return self.op("×", self.carrier(R), S)

    def loc_cls(self, a, s, R=None, S=None):
        return self.op("EqClass", self.loc_rel(R, S), self.ordered(a, s))

    def loc_pair_in(self, set_car, set_S, a, s, ma, ms, R=None, S=None):
        R = self.atom("R") if R is None else R
        S = self.atom("S") if S is None else S
        return self.pair_in_cartesian((set_car, set_S), self.carrier(R), S, a, s, ma, ms)

    def loc_components(self, set_car, set_S, membership, variables, derive, R=None, S=None):
        R = self.atom("R") if R is None else R
        S = self.atom("S") if S is None else S
        element, _ = self.parts(self.tokens(membership))
        domain = self.named(10, set_car, set_S, X=self.carrier(R), Y=S)
        witnesses = self.iff_out(self.ui(domain, element), membership)
        coords = tuple(map(self.atom, variables))
        pair = self.ordered(*coords)
        return self.witness_many(witnesses, variables, lambda facts: derive(
            coords, pair, *self.unpack(facts, 2),
        ))

    def loc_class_in(self, comm, mult, a, s, ma, ms, R=None, S=None):
        R = self.atom("R") if R is None else R
        S = self.atom("S") if S is None else S
        ring = self.ring("CR1", comm, R=R)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring, R=R), G=R), G=R)
        set_S = self.field("MS1", mult, R=R, S=S)
        pair_in = self.loc_pair_in(set_car, set_S, a, s, ma, ms, R=R, S=S)
        equiv = self.field("LR2", comm, mult, R=R, S=S)
        in_quot = self.quote("QT3", equiv, pair_in, X=self.loc_pairs(R, S), R=self.loc_rel(R, S), x=self.ordered(a, s))
        return self.replace(self.sym(self.field("LR6", comm, mult, R=R, S=S)), in_quot,
                            lambda t: self.member(self.loc_cls(a, s, R, S), t))

    def with_loc_class(self, comm, mult, member, variables, derive, R=None, S=None):
        R = self.atom("R") if R is None else R
        S = self.atom("S") if S is None else S
        element, _ = self.parts(self.tokens(member))
        opened = self.iff_out(self.field("LR7", comm, mult, R=R, S=S, z=element), member)
        coords = tuple(map(self.atom, variables))
        cls = self.loc_cls(*coords, R=R, S=S)
        return self.witness_many(opened, variables, lambda facts: derive(
            coords, cls, *self.unpack(facts, 2),
        ))

    def seed(self):
        self.seed_ring_hom_inverses()
        self.seed_integral_domains()
        self.seed_fields()
        self.seed_mult_subsets()
        self.seed_loc_relation()
        self.seed_loc_operations()
        self.seed_loc_congruences()
        self.seed_loc_ring_basics()
        self.seed_loc_ring_laws()
        self.seed_loc_map()
        self.seed_loc_universal()
        self.seed_fraction_field()

    # ------------------------------------------------------------------
    # Section A: Ring hom inverses & monoid commutation helpers
    # ------------------------------------------------------------------
    def seed_ring_hom_inverses(self):
        R, S, T, f, x, y, z = map(self.atom, ("R", "S", "T", "f", "x", "y", "z"))

        for key in ("RH12", "RH13"):
            ring_R, ring_S, hom, mx, inv_x = self.begin_field(key)
            mon_R = self.ring("R2", ring_R)
            mon_S = self.ring("R2", ring_S, R=S)
            ix = self.inverse(R, x)
            mix = self.group(7, mon_R, inv_x, S=R, g=x)
            fx, fix = self.ev(f, x), self.ev(f, ix)
            mfx = self.ring("RH6", hom, mx)
            mfix = self.ring("RH6", hom, mix, x=ix)
            right_eq = self.chain(
                self.sym(self.ring("RH4", hom, mx, mix, y=ix)),
                self.congruence(self.group(8, mon_R, inv_x, S=R, g=x), lambda t: self.ev(f, t)),
                self.ring("RH2", hom),
            )
            left_eq = self.chain(
                self.sym(self.ring("RH4", hom, mix, mx, x=ix, y=x)),
                self.congruence(self.group(9, mon_R, inv_x, S=R, g=x), lambda t: self.ev(f, t)),
                self.ring("RH2", hom),
            )
            if key == "RH12":
                self.group(3, mfx, mfix, right_eq, left_eq, S=S, g=fx, h=fix)
            else:
                self.sym(self.group(5, mon_S, mfx, mfix, right_eq, left_eq, S=S, g=fx, h=fix))
            self.finish_field(key)

        comm, = self.begin_field("CRm")
        mon = self.ring("R2", self.ring("CR1", comm))
        law = self.on_product(self.carrier(R), lambda mx, my: self.ring("CR2", comm, mx, my))
        self.algebra("CM3", mon, law, G=R)
        self.finish_field("CRm")

        # MC1: x·y = y·x ∧ IsInvertible(y) → x·y⁻¹ = y⁻¹·x
        mon, mx, inv_y, comm_xy = self.begin_field("MC1")
        semi = self.algebra(12, mon, G=T)
        my = self.group(1, inv_y, S=T, g=y)
        iy = self.inverse(T, y)
        miy = self.group(7, mon, inv_y, S=T, g=y)
        xiy = self.multiply(T, x, iy)
        mxiy = self.algebra(7, semi, mx, miy, G=T, x=x, y=iy)
        self.chain(
            self.sym(self.algebra(14, mon, mxiy, G=T, x=xiy)),
            self.congruence(self.sym(self.group(9, mon, inv_y, S=T, g=y)), lambda t: self.multiply(T, t, xiy)),
            self.algebra(8, semi, miy, my, mxiy, G=T, x=iy, y=y, z=xiy),
            self.congruence(self.sym(self.algebra(8, semi, my, mx, miy, G=T, x=y, y=x, z=iy)),
                            lambda t: self.multiply(T, iy, t)),
            self.congruence(self.sym(comm_xy), lambda t: self.multiply(T, iy, self.multiply(T, t, iy))),
            self.congruence(self.algebra(8, semi, mx, my, miy, G=T, x=x, y=y, z=iy),
                            lambda t: self.multiply(T, iy, t)),
            self.congruence(self.group(8, mon, inv_y, S=T, g=y),
                            lambda t: self.multiply(T, iy, self.multiply(T, x, t))),
            self.congruence(self.algebra(15, mon, mx, G=T, x=x), lambda t: self.multiply(T, iy, t)),
        )
        self.finish_field("MC1")

        # MC2: inv(x·y) = inv(x)·inv(y) for commuting invertible x, y
        mon, inv_x, inv_y, comm_xy = self.begin_field("MC2")
        mx = self.group(1, inv_x, S=T, g=x)
        miy = self.group(7, mon, inv_y, S=T, g=y)
        c1 = self.field("MC1", mon, mx, inv_y, comm_xy)
        c2 = self.field("MC1", mon, miy, inv_x, self.sym(c1), x=self.inverse(T, y), y=x)
        self.trans(self.group(15, mon, inv_x, inv_y, S=T, g=x, h=y), c2)
        self.finish_field("MC2")

        # MC3: x·z = y·z ∧ IsInvertible(z) → x = y
        mon, mx, my, inv_z, eq_xz_yz = self.begin_field("MC3")
        semi = self.algebra(12, mon, G=T)
        mz = self.group(1, inv_z, S=T, g=z)
        iz = self.inverse(T, z)
        miz = self.group(7, mon, inv_z, S=T, g=z)
        self.chain(
            self.sym(self.algebra(15, mon, mx, G=T, x=x)),
            self.congruence(self.sym(self.group(8, mon, inv_z, S=T, g=z)), lambda t: self.multiply(T, x, t)),
            self.sym(self.algebra(8, semi, mx, mz, miz, G=T, x=x, y=z, z=iz)),
            self.congruence(eq_xz_yz, lambda t: self.multiply(T, t, iz)),
            self.algebra(8, semi, my, mz, miz, G=T, x=y, y=z, z=iz),
            self.congruence(self.group(8, mon, inv_z, S=T, g=z), lambda t: self.multiply(T, y, t)),
            self.algebra(15, mon, my, G=T, x=y),
        )
        self.finish_field("MC3")

    # ------------------------------------------------------------------
    # Section B: Integral domains (DM1..DM8)
    # ------------------------------------------------------------------
    def seed_integral_domains(self):
        R, a, x, y = map(self.atom, ("R", "a", "x", "y"))

        dom, = self.begin_field("DM1")
        self.left(self.iff_out(self.definition("IsIntegralDomain", R), dom))
        self.finish_field("DM1")

        dom, = self.begin_field("DM2")
        self.left(self.right(self.iff_out(self.definition("IsIntegralDomain", R), dom)))
        self.finish_field("DM2")

        dom, mx, my, zero_prod = self.begin_field("DM3")
        law = self.right(self.right(self.iff_out(self.definition("IsIntegralDomain", R), dom)))
        self.apply(self.uis(law, x, y), mx, my, zero_prod)
        self.finish_field("DM3")

        dom, mx, my, nx, ny = self.begin_field("DM4")
        eq0 = self.assume(self.eq(self.multiply(R, x, y), self.zero(R)))
        disj = self.field("DM3", dom, mx, my, eq0)
        bot = self.cases(
            disj,
            self.by_assumption(self.eq(x, self.zero(R)), lambda ex: self.not_out(nx, ex)),
            self.by_assumption(self.eq(y, self.zero(R)), lambda ey: self.not_out(ny, ey)),
        )
        self.not_in(self.close(eq0, bot))
        self.finish_field("DM4")

        comm, nontrivial, law = self.begin_field("DM5")
        self.iff_out(self.definition("IsIntegralDomain", R), self.conjoin(comm, nontrivial, law), True)
        self.finish_field("DM5")

        # DM6: left cancellation in an integral domain
        dom, ma, na, mx, my, eq_ax_ay = self.begin_field("DM6")
        ring = self.ring("CR1", self.field("DM1", dom))
        ny = self.negative(R, y)
        mny = self.ring("R12", ring, my, x=y)
        diff = self.add(R, x, ny)
        mdiff = self.ring("R6", ring, mx, mny, x=x, y=ny)
        prod_zero = self.chain(
            self.ring("R3", ring, ma, mx, mny, x=a, y=x, z=ny),
            self.congruence(self.ring("R21", ring, ma, my, x=a, y=y), lambda t: self.add(R, self.multiply(R, a, x), t)),
            self.congruence(eq_ax_ay, lambda t: self.add(R, t, self.negative(R, self.multiply(R, a, y)))),
            self.ring("R13", ring, self.algebra(7, self.algebra(12, self.ring("R2", ring), G=R), ma, my, G=R, x=a, y=y),
                      x=self.multiply(R, a, y)),
        )
        disj = self.field("DM3", dom, ma, mdiff, prod_zero, x=a, y=diff)
        diff_zero = self.cases(
            disj,
            self.by_assumption(self.eq(a, self.zero(R)), lambda ea: self.exfalso(self.not_out(na, ea), self.eq(diff, self.zero(R)))),
            self.by_assumption(self.eq(diff, self.zero(R)), lambda ed: ed),
        )
        same_sum = self.trans(diff_zero, self.sym(self.ring("R13", ring, my, x=y)))
        self.ring("R15", ring, mx, my, mny, same_sum, z=ny)
        self.finish_field("DM6")

        # DM7: right cancellation
        dom, ma, na, mx, my, eq_xa_ya = self.begin_field("DM7")
        comm = self.field("DM1", dom)
        flipped = self.chain(
            self.ring("CR2", comm, ma, mx, x=a, y=x),
            eq_xa_ya,
            self.ring("CR2", comm, my, ma, x=y, y=a),
        )
        self.field("DM6", dom, ma, na, mx, my, flipped)
        self.finish_field("DM7")

        # DM8: intro from left cancellation
        comm, nontrivial, cancel = self.begin_field("DM8")
        ring = self.ring("CR1", comm)
        mx = self.assume(self.member(x, self.carrier(R)))
        my = self.assume(self.member(y, self.carrier(R)))
        eq0 = self.assume(self.eq(self.multiply(R, x, y), self.zero(R)))
        m0 = self.ring("R9", ring)
        target = self.disj(self.eq(x, self.zero(R)), self.eq(y, self.zero(R)))

        def if_nonzero(nx):
            eq_xy_x0 = self.trans(eq0, self.sym(self.ring("R19", ring, mx)))
            y_zero = self.apply(self.uis(cancel, x, y, self.zero(R)), mx, nx, my, m0, eq_xy_x0)
            return self.or_in(y_zero, self.eq(x, self.zero(R)), True)

        body = self.cases(
            self.em(self.eq(x, self.zero(R))),
            self.by_assumption(self.eq(x, self.zero(R)), lambda ex: self.or_in(ex, self.eq(y, self.zero(R)))),
            self.by_assumption(self.neg(self.eq(x, self.zero(R))), if_nonzero),
        )
        law = self.close_all((mx, my, eq0), body, ("x", "y"))
        self.field("DM5", comm, nontrivial, law)
        self.finish_field("DM8")

    # ------------------------------------------------------------------
    # Section C: Fields (FD1..FD15 + FDa, FDb, FDc)
    # ------------------------------------------------------------------
    def seed_fields(self):
        F, R, S, I, f, a, b, r, x, y, z = map(self.atom, ("F", "R", "S", "I", "f", "a", "b", "r", "x", "y", "z"))

        fld, = self.begin_field("FD1")
        self.left(self.iff_out(self.definition("IsField", F), fld))
        self.finish_field("FD1")

        fld, = self.begin_field("FD2")
        self.left(self.right(self.iff_out(self.definition("IsField", F), fld)))
        self.finish_field("FD2")

        fld, mx, nx = self.begin_field("FD3")
        law = self.right(self.right(self.iff_out(self.definition("IsField", F), fld)))
        self.apply(self.ui(law, x), mx, nx)
        self.finish_field("FD3")

        comm, nontrivial, law = self.begin_field("FD4")
        self.iff_out(self.definition("IsField", F), self.conjoin(comm, nontrivial, law), True)
        self.finish_field("FD4")

        # FD5: intro from right inverse
        comm, nontrivial, rinv = self.begin_field("FD5")
        mx = self.assume(self.member(x, self.carrier(F)))
        nx = self.assume(self.neg(self.eq(x, self.zero(F))))
        ex_y = self.apply(self.ui(rinv, x), mx, nx)

        def mk_inv(witness):
            my, xy_e = self.left(witness), self.right(witness)
            yx_e = self.trans(self.ring("CR2", comm, my, mx, R=F, x=y, y=x), xy_e)
            return self.group(3, mx, my, xy_e, yx_e, S=F, g=x, h=y)

        inv_law = self.close_all((mx, nx), self.using_witness(ex_y, "y", mk_inv), ("x",))
        self.field("FD4", comm, nontrivial, inv_law)
        self.finish_field("FD5")

        # FD6: zero is not invertible in nontrivial ring
        ring, nontrivial = self.begin_field("FD6")
        mon = self.ring("R2", ring)
        inv0 = self.assume(self.invertible(R, self.zero(R)))
        mi0 = self.group(7, mon, inv0, S=R, g=self.zero(R))
        eq_0_e = self.trans(self.sym(self.ring("R18", ring, mi0, x=self.inverse(R, self.zero(R)))),
                            self.group(8, mon, inv0, S=R, g=self.zero(R)))
        self.not_in(self.close(inv0, self.not_out(nontrivial, eq_0_e)))
        self.finish_field("FD6")

        # FD7, FD8, FD9
        fld, mx, nx = self.begin_field("FD7")
        mon = self.ring("R2", self.ring("CR1", self.field("FD1", fld), R=F), R=F)
        self.group(7, mon, self.field("FD3", fld, mx, nx), S=F, g=x)
        self.finish_field("FD7")

        fld, mx, nx = self.begin_field("FD8")
        mon = self.ring("R2", self.ring("CR1", self.field("FD1", fld), R=F), R=F)
        ix = self.field("FD3", fld, mx, nx)
        self.pair(self.group(8, mon, ix, S=F, g=x), self.group(9, mon, ix, S=F, g=x))
        self.finish_field("FD8")

        fld, mx, nx = self.begin_field("FD9")
        ring = self.ring("CR1", self.field("FD1", fld), R=F)
        eq0 = self.assume(self.eq(self.inverse(F, x), self.zero(F)))
        prod_e = self.left(self.field("FD8", fld, mx, nx))
        eq_0_e = self.chain(
            self.sym(self.ring("R19", ring, mx, R=F)),
            self.congruence(self.sym(eq0), lambda t: self.multiply(F, x, t)),
            prod_e,
        )
        self.not_in(self.close(eq0, self.not_out(self.field("FD2", fld), eq_0_e)))
        self.finish_field("FD9")

        # FD10: linear equation a·x = b ↔ x = a⁻¹·b
        fld, ma, na, mb, mx = self.begin_field("FD10")
        mon = self.ring("R2", self.ring("CR1", self.field("FD1", fld), R=F), R=F)
        semi = self.algebra(12, mon, G=F)
        ia = self.inverse(F, a)
        mia = self.field("FD7", fld, ma, na, x=a)
        right_a, left_a = self.left(self.field("FD8", fld, ma, na, x=a)), self.right(self.field("FD8", fld, ma, na, x=a))

        def fwd(eq_ax_b):
            return self.chain(
                self.sym(self.algebra(14, mon, mx, G=F, x=x)),
                self.congruence(self.sym(left_a), lambda t: self.multiply(F, t, x)),
                self.algebra(8, semi, mia, ma, mx, G=F, x=ia, y=a, z=x),
                self.congruence(eq_ax_b, lambda t: self.multiply(F, ia, t)),
            )

        def bwd(eq_x_iab):
            return self.chain(
                self.congruence(eq_x_iab, lambda t: self.multiply(F, a, t)),
                self.sym(self.algebra(8, semi, ma, mia, mb, G=F, x=a, y=ia, z=b)),
                self.congruence(right_a, lambda t: self.multiply(F, t, b)),
                self.algebra(14, mon, mb, G=F, x=b),
            )

        self.iff_in(self.by_assumption(self.eq(self.multiply(F, a, x), b), fwd),
                    self.by_assumption(self.eq(x, self.multiply(F, ia, b)), bwd))
        self.finish_field("FD10")

        # FD11: every field is an integral domain
        fld, = self.begin_field("FD11")
        comm = self.field("FD1", fld)
        ring = self.ring("CR1", comm, R=F)
        m0 = self.ring("R9", ring, R=F)
        mx = self.assume(self.member(x, self.carrier(F)))
        my = self.assume(self.member(y, self.carrier(F)))
        eq0 = self.assume(self.eq(self.multiply(F, x, y), self.zero(F)))

        def if_nonzero(nx):
            sol = self.iff_out(self.field("FD10", fld, mx, nx, m0, my, a=x, b=self.zero(F), x=y), eq0)
            y0 = self.trans(sol, self.ring("R19", ring, self.field("FD7", fld, mx, nx), R=F, x=self.inverse(F, x)))
            return self.or_in(y0, self.eq(x, self.zero(F)), True)

        disj = self.cases(
            self.em(self.eq(x, self.zero(F))),
            self.by_assumption(self.eq(x, self.zero(F)), lambda ex: self.or_in(ex, self.eq(y, self.zero(F)))),
            self.by_assumption(self.neg(self.eq(x, self.zero(F))), if_nonzero),
        )
        law = self.close_all((mx, my, eq0), disj, ("x", "y"))
        self.field("DM5", comm, self.field("FD2", fld), law, R=F)
        self.finish_field("FD11")

        # FDa: non-zero ideal contains a non-zero element
        ring, ideal, ne_zero = self.begin_field("FDa")
        z0 = self.zero(R)
        sing0 = self.single(z0)
        set_I = self.group("SG7", self.ideal("ID1", ideal), G=self.additive_structure(R), S=I)
        set_z0 = self.set_member(self.ring("R9", ring))
        set_sing0 = self.set_single(z0)
        target = self.parse(STATEMENTS["FDa"][2])
        no_nz = self.assume(self.neg(target))
        elem = self.assume(self.member(x, I))

        def elem_is_zero(nx):
            ex = self.ei(self.pair(elem, nx), "x", self.opened(target, "x"), x)
            return self.not_out(no_nz, ex)

        x_eq_0 = self.dne(self.not_in(self.close(nx := self.assume(self.neg(self.eq(x, z0))), elem_is_zero(nx))))
        in_sing = self.iff_out(self.smem(set_z0, x), x_eq_0, True)
        fwd = self.close(elem, in_sing)

        in_s = self.assume(self.member(x, sing0))
        x_is_0 = self.iff_out(self.smem(set_z0, x), in_s)
        in_I = self.replace(self.sym(x_is_0), self.ideal("ID6", ring, ideal), lambda t: self.member(t, I))
        bwd = self.close(in_s, in_I)

        eq_I_sing = self.extensional(set_I, set_sing0, self.gen(self.iff_in(fwd, bwd), "x"))
        self.dne(self.not_in(self.close(no_nz, self.not_out(ne_zero, eq_I_sing))))
        self.finish_field("FDa")

        # FD12: ideals of a field are {0} or Car(F)
        fld, ideal = self.begin_field("FD12")
        ring = self.ring("CR1", self.field("FD1", fld), R=F)
        z0 = self.zero(F)
        sing0 = self.single(z0)

        def if_nonzero_ideal(ne0):
            ex = self.field("FDa", ring, ideal, ne0, R=F)

            def use_x(witness):
                mxI, nx = self.left(witness), self.right(witness)
                mx = self.ideal("ID5", ring, ideal, mxI, R=F)
                mix = self.field("FD7", fld, mx, nx)
                prod_in = self.ideal("ID2", ideal, mix, mxI, R=F, x=self.inverse(F, x), y=x)
                unit_in = self.replace(self.right(self.field("FD8", fld, mx, nx)), prod_in, lambda t: self.member(t, I))
                return self.ideal("ID11", ring, ideal, unit_in, R=F)

            return self.or_in(self.using_witness(ex, "x", use_x), self.eq(I, sing0), True)

        self.cases(
            self.em(self.eq(I, sing0)),
            self.by_assumption(self.eq(I, sing0), lambda eq0: self.or_in(eq0, self.eq(I, self.carrier(F)))),
            self.by_assumption(self.neg(self.eq(I, sing0)), if_nonzero_ideal),
        )
        self.finish_field("FD12")

        # FD13: ring hom from field to nontrivial ring is injective
        fld, ring_S, nontrivial_S, hom = self.begin_field("FD13")
        ring_F = self.ring("CR1", self.field("FD1", fld), R=F)
        ker = self.op("Ker", f, self.additive_structure(F), self.additive_structure(S))
        ker_ideal = self.ideal("RK2", ring_F, ring_S, hom, R=F)
        disj = self.field("FD12", fld, ker_ideal, I=ker)

        def if_full(ker_full):
            zero_eq_unit = self.iff_out(self.ideal("RK4", ring_F, ring_S, hom, R=F), ker_full)
            return self.exfalso(self.not_out(nontrivial_S, zero_eq_unit), self.eq(ker, self.single(self.zero(F))))

        ker_zero = self.cases(
            disj,
            self.by_assumption(self.eq(ker, self.single(self.zero(F))), lambda h: h),
            self.by_assumption(self.eq(ker, self.carrier(F)), if_full),
        )
        self.iff_out(self.ideal("RK3", ring_F, ring_S, hom, R=F), ker_zero, True)
        self.finish_field("FD13")

        # FDb: principal ideal sethood and membership
        ring, mx = self.begin_field("FDb")
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        set_car = self.algebra(5, semi, G=R)
        pi = self.parse(PRINCIPAL_IDEAL)
        cond = self.opened(pi, "y")

        def into_car(fact):
            def use_r(w):
                mr, y_eq = self.left(w), self.right(w)
                return self.replace(self.sym(y_eq), self.algebra(7, semi, mx, mr, G=R, x=x, y=r),
                                    lambda t: self.member(t, self.carrier(R)))
            return self.using_witness(fact, "r", use_r)

        bound_rule = self.by_assumption(cond, into_car)
        set_pi = self.bounded_comprehension("y", self.carrier(R), set_car, cond, lambda c: self.mp(bound_rule, c))
        comp = self.comprehension("y", cond, y, axiom="ZF内包項所属公理図式", sethood=set_pi)
        fwd = self.by_assumption(self.member(y, pi), lambda hy: self.right(self.iff_out(comp, hy)))

        def bwd(hy):
            in_car = self.mp(bound_rule, hy)
            return self.iff_out(comp, self.pair(self.element(self.set_member(in_car)), hy), True)

        self.pair(set_pi, self.gen(self.iff_in(fwd, self.by_assumption(cond, bwd)), "y"))
        self.finish_field("FDb")

        # FDc1: principal ideal is an additive subgroup
        ring, mx = self.begin_field("FDc1")
        mon = self.ring("R2", ring)
        semi = self.algebra(12, mon, G=R)
        set_car = self.algebra(5, semi, G=R)
        pi = self.parse(PRINCIPAL_IDEAL)
        cond = self.opened(pi, "y")
        fdb = self.field("FDb", ring, mx)
        set_pi, mem_pi = self.left(fdb), self.right(fdb)

        def pi_mem(term):
            return self.ui(mem_pi, term)

        def in_pi(witness_r, mr, eq_y):
            cond_y = self.ps.compute_substituted_tokens(self.fid(cond), self.sigma(terms={"y": self.parts(self.tokens(eq_y))[0]}))
            ex = self.ei(self.pair(mr, eq_y), "r", self.opened(cond_y, "r"), witness_r)
            return self.iff_out(pi_mem(self.parts(self.tokens(eq_y))[0]), ex, True)

        # Subset of Car(mag(Car(R), AddOpr(R)))
        add_R = self.additive_structure(R)
        ad2 = self.ring("AD2", set_car)
        my_pi = self.assume(self.member(y, pi))

        def y_in_car(w):
            mr, y_eq = self.left(w), self.right(w)
            in_c = self.replace(self.sym(y_eq), self.algebra(7, semi, mx, mr, G=R, x=x, y=r),
                                lambda t: self.member(t, self.carrier(R)))
            return self.replace(self.sym(ad2), in_c, lambda t: self.member(y, t))

        sub_pi = self.subset_in(pi, self.carrier(add_R),
                                self.close_all((my_pi,), self.using_witness(self.iff_out(pi_mem(y), my_pi), "r", y_in_car), ("y",)))

        # unit of additive group (= zero(R)) is in pi
        zero_in_pi = in_pi(self.zero(R), self.ring("R9", ring), self.sym(self.ring("R19", ring, mx)))
        add_unit_in_pi = self.replace(self.definition("zero", R), zero_in_pi, lambda t: self.member(t, pi))

        # closed under addition
        ma_pi = self.assume(self.member(a, pi))
        mb_pi = self.assume(self.member(b, pi))

        def sum_in_pi(wa):
            mr, eq_a = self.left(wa), self.right(wa)

            def use_b(wb):
                ms, eq_b = self.left(wb), self.right(wb)
                rs = self.add(R, r, self.atom("s"))
                mrs = self.ring("R6", ring, mr, ms, x=r, y=self.atom("s"))
                eq_sum = self.chain(
                    self.congruence(eq_a, lambda t: self.add(R, t, b)),
                    self.congruence(eq_b, lambda t: self.add(R, self.multiply(R, x, r), t)),
                    self.sym(self.ring("R3", ring, mx, mr, ms, x=x, y=r, z=self.atom("s"))),
                )
                in_add = in_pi(rs, mrs, eq_sum)
                return self.replace(self.sym(self.ring("AD1", set_car, x=a, y=b)), in_add, lambda t: self.member(t, pi))

            return self.using_witness(self.iff_out(pi_mem(b), mb_pi), "s", use_b)

        add_closed = self.close_all((ma_pi, mb_pi),
                                    self.using_witness(self.iff_out(pi_mem(a), ma_pi), "r", sum_in_pi),
                                    ("a", "b"))

        # closed under additive inverse
        ma_pi2 = self.assume(self.member(a, pi))

        def neg_in_pi(wa):
            mr, eq_a = self.left(wa), self.right(wa)
            nr = self.negative(R, r)
            mnr = self.ring("R12", ring, mr, x=r)
            eq_neg = self.chain(
                self.congruence(eq_a, lambda t: self.negative(R, t)),
                self.sym(self.ring("R21", ring, mx, mr, x=x, y=r)),
            )
            in_neg = in_pi(nr, mnr, eq_neg)
            return self.replace(self.definition("neg", R, a), in_neg, lambda t: self.member(t, pi))

        neg_closed = self.close_all((ma_pi2,),
                                    self.using_witness(self.iff_out(pi_mem(a), ma_pi2), "r", neg_in_pi),
                                    ("a",))
        self.group("SG5", set_pi, sub_pi, add_unit_in_pi, add_closed, neg_closed, G=add_R, S=pi)
        self.finish_field("FDc1")

        # FDc: principal ideal is an ideal
        comm, mx = self.begin_field("FDc")
        ring = self.ring("CR1", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        pi = self.parse(PRINCIPAL_IDEAL)
        cond = self.opened(pi, "y")
        mem_pi = self.right(self.field("FDb", ring, mx))
        subgroup = self.field("FDc1", ring, mx)

        def pi_mem2(term):
            return self.ui(mem_pi, term)

        def in_pi2(witness_r, mr, eq_y):
            cond_y = self.ps.compute_substituted_tokens(self.fid(cond), self.sigma(terms={"y": self.parts(self.tokens(eq_y))[0]}))
            ex = self.ei(self.pair(mr, eq_y), "r", self.opened(cond_y, "r"), witness_r)
            return self.iff_out(pi_mem2(self.parts(self.tokens(eq_y))[0]), ex, True)

        ma_car = self.assume(self.member(a, self.carrier(R)))
        mb_pi2 = self.assume(self.member(b, pi))

        def absorb(wb):
            mr, eq_b = self.left(wb), self.right(wb)
            ra = self.multiply(R, r, a)
            mra = self.algebra(7, semi, mr, ma_car, G=R, x=r, y=a)
            eq_ba = self.chain(
                self.congruence(eq_b, lambda t: self.multiply(R, t, a)),
                self.algebra(8, semi, mx, mr, ma_car, G=R, x=x, y=r, z=a),
            )
            ba_in = in_pi2(ra, mra, eq_ba)
            mb_car = self.replace(self.sym(eq_b), self.algebra(7, semi, mx, mr, G=R, x=x, y=r),
                                  lambda t: self.member(t, self.carrier(R)))
            ab_in = self.replace(self.ring("CR2", comm, mb_car, ma_car, x=b, y=a), ba_in, lambda t: self.member(t, pi))
            return self.pair(ab_in, ba_in)

        absorption = self.close_all((ma_car, mb_pi2),
                                    self.using_witness(self.iff_out(pi_mem2(b), mb_pi2), "r", absorb),
                                    ("a", "b"))
        self.ideal("ID4", subgroup, absorption, I=pi)
        self.finish_field("FDc")

        # FD14: comm ring with only trivial ideals is a field
        comm, nontrivial, only_triv = self.begin_field("FD14")
        ring = self.ring("CR1", comm, R=F)
        mon = self.ring("R2", ring, R=F)
        mx = self.assume(self.member(x, self.carrier(F)))
        nx = self.assume(self.neg(self.eq(x, self.zero(F))))
        pi_F = self.ps.compute_substituted_tokens(self.fid(self.parse(PRINCIPAL_IDEAL)), self.sigma(terms={"R": F}))
        fdb = self.field("FDb", ring, mx, R=F)
        mem_pi = self.right(fdb)
        ideal_pi = self.field("FDc", comm, mx, R=F)
        me = self.algebra(13, mon, G=F)
        cond_x = self.parts(self.tokens(self.ui(mem_pi, x)))[1]
        x_in_pi = self.iff_out(
            self.ui(mem_pi, x),
            self.ei(self.pair(me, self.sym(self.algebra(15, mon, mx, G=F))), "r", self.opened(cond_x, "r"), self.op("unit", F)),
            True,
        )
        disj = self.mp(self.ui(only_triv, pi_F), ideal_pi)

        def if_zero_ideal(pi_is_0):
            x_in_sing = self.replace(pi_is_0, x_in_pi, lambda t: self.member(x, t))
            x_is_0 = self.iff_out(self.smem(self.set_member(self.ring("R9", ring, R=F)), x), x_in_sing)
            return self.exfalso(self.not_out(nx, x_is_0), self.eq(pi_F, self.carrier(F)))

        pi_full = self.cases(
            disj,
            self.by_assumption(self.eq(pi_F, self.single(self.zero(F))), if_zero_ideal),
            self.by_assumption(self.eq(pi_F, self.carrier(F)), lambda h: h),
        )
        e_in_pi = self.replace(self.sym(pi_full), me, lambda t: self.member(self.op("unit", F), t))
        ex_r = self.iff_out(self.ui(mem_pi, self.op("unit", F)), e_in_pi)
        ex_y_form = self.parse("(∃ y. (y ∈ Car(F) ∧ op(F, x, y) = unit(F)))")
        has_rinv = self.using_witness(
            ex_r, "r",
            lambda w: self.ei(self.pair(self.left(w), self.sym(self.right(w))), "y", self.opened(ex_y_form, "y"), r),
        )
        law = self.close_all((mx, nx), has_rinv, ("x",))
        self.field("FD5", comm, nontrivial, law)
        self.finish_field("FD14")

        # FD15: zero ring is not a field
        set_a, = self.begin_field("FD15")
        zr = self.parse(STATEMENTS["FD15"][2])
        zr_ring = self.parts(self.parts(zr)[0])[0]
        fld_zr = self.assume(self.op("IsField", zr_ring))
        ring_zr = self.ring("CR1", self.field("FD1", fld_zr, F=zr_ring), R=zr_ring)
        car_eq = self.ring("RS1", self.set_single(a), self.set_single(self.ordered(self.ordered(a, a), a)),
                           self.set_single(self.ordered(self.ordered(a, a), a)),
                           X=self.single(a),
                           a=self.single(self.ordered(self.ordered(a, a), a)),
                           m=self.single(self.ordered(self.ordered(a, a), a)))
        z_in = self.replace(car_eq, self.ring("R9", ring_zr, R=zr_ring), lambda t: self.member(self.zero(zr_ring), t))
        u_in = self.replace(car_eq, self.algebra(13, self.ring("R2", ring_zr, R=zr_ring), G=zr_ring),
                            lambda t: self.member(self.op("unit", zr_ring), t))
        z_eq_a = self.iff_out(self.smem(set_a, self.zero(zr_ring)), z_in)
        u_eq_a = self.iff_out(self.smem(set_a, self.op("unit", zr_ring)), u_in)
        self.not_in(self.close(fld_zr, self.not_out(self.field("FD2", fld_zr, F=zr_ring), self.trans(z_eq_a, self.sym(u_eq_a)))))
        self.finish_field("FD15")

    # ------------------------------------------------------------------
    # Section D: Multiplicative subsets (MS1..MS8)
    # ------------------------------------------------------------------
    def seed_mult_subsets(self):
        R, S, x, y = map(self.atom, ("R", "S", "x", "y"))

        for key, path, vars_ in (
            ("MS1", "L", ()),
            ("MS2", "RL", ()),
            ("MS3", "RRL", ()),
            ("MS4", "RRR", ("x", "y")),
        ):
            mult, *members = self.begin_field(key)
            body = self.iff_out(self.definition("IsMultSubset", S, R), mult)
            res = self.branch(body, path)
            if vars_:
                self.apply(self.uis(res, *map(self.atom, vars_)), *members)
            self.finish_field(key)

        set_S, sub, unit_in, closed = self.begin_field("MS5")
        self.iff_out(self.definition("IsMultSubset", S, R), self.conjoin(set_S, sub, unit_in, closed), True)
        self.finish_field("MS5")

        mult, mx = self.begin_field("MS6")
        self.subset_at(self.field("MS2", mult), x, mx)
        self.finish_field("MS6")

        ring, = self.begin_field("MS7")
        mon = self.ring("R2", ring)
        semi = self.algebra(12, mon, G=R)
        set_car = self.algebra(5, semi, G=R)
        sub = self.subset_in(self.carrier(R), self.carrier(R),
                             self.close_all((mx := self.assume(self.member(x, self.carrier(R))),), mx, ("x",)))
        closed = self.on_product(self.carrier(R), lambda mx, my: self.algebra(7, semi, mx, my, G=R))
        self.field("MS5", set_car, sub, self.algebra(13, mon, G=R), closed, S=self.carrier(R))
        self.finish_field("MS7")

        ring, = self.begin_field("MS8")
        mon = self.ring("R2", ring)
        e = self.op("unit", R)
        me = self.algebra(13, mon, G=R)
        set_e = self.set_member(me)
        sing_e = self.single(e)
        set_sing = self.set_single(e)
        mx = self.assume(self.member(x, sing_e))
        x_eq_e = self.iff_out(self.smem(set_e, x), mx)
        sub = self.subset_in(sing_e, self.carrier(R),
                             self.close_all((mx,), self.replace(self.sym(x_eq_e), me, lambda t: self.member(t, self.carrier(R))), ("x",)))
        e_in_sing = self.iff_out(self.smem(set_e, e), self.refl(e), True)

        mx2 = self.assume(self.member(x, sing_e))
        my2 = self.assume(self.member(y, sing_e))
        ex = self.iff_out(self.smem(set_e, x), mx2)
        ey = self.iff_out(self.smem(set_e, y), my2)
        prod_e = self.chain(
            self.congruence(ex, lambda t: self.multiply(R, t, y)),
            self.congruence(ey, lambda t: self.multiply(R, e, t)),
            self.algebra(15, mon, me, G=R, x=e),
        )
        prod_in = self.iff_out(self.smem(set_e, self.multiply(R, x, y)), prod_e, True)
        closed = self.close_all((mx2, my2), prod_in, ("x", "y"))
        self.field("MS5", set_sing, sub, e_in_sing, closed, S=sing_e)
        self.finish_field("MS8")

    # ------------------------------------------------------------------
    # Section E1: LocRel, LR1, LR2
    # ------------------------------------------------------------------
    def seed_loc_relation(self):
        R, S, a, b, c, d, e, h, k, n, q, r, s, t, u, x, y, z = map(
            self.atom, ("R", "S", "a", "b", "c", "d", "e", "h", "k", "n", "q", "r", "s", "t", "u", "x", "y", "z"),
        )
        car = self.carrier(R)
        pairs = self.loc_pairs()
        rel = self.loc_rel()
        bound = self.square(pairs)

        # LRc: equality of nested pairs in Car(R) × S
        *members, eq_quad = self.begin_field("LRc")
        sa, ss, sb, st, se, sh, sn, su = map(self.set_member, members)
        p1, p2, q1, q2 = self.ordered(a, s), self.ordered(b, t), self.ordered(e, h), self.ordered(n, u)
        split = self.equal_coordinates(p1, p2, q1, q2,
                                       tuple(self.set_ordered(*self.parts(pair)) for pair in (p1, p2, q1, q2)),
                                       eq_quad)
        first = self.equal_coordinates(a, s, e, h, (sa, ss, se, sh), self.left(split))
        second = self.equal_coordinates(b, t, n, u, (sb, st, sn, su), self.right(split))
        self.conjoin(self.left(first), self.right(first), self.left(second), self.right(second))
        self.finish_field("LRc")

        # LRa: IsRelation(LocRel(R, S), Car(R) × S, Car(R) × S)
        set_car, set_S = self.begin_field("LRa")
        defn = self.definition("LocRel", R, S)
        cond = self.definition_predicate(defn, "q")
        set_pairs = self.named(9, set_car, set_S, X=car, Y=S)
        set_bound = self.named(9, set_pairs, set_pairs, X=pairs, Y=pairs)

        def into_bound(fact):
            def explicit(witness):
                ma, ms, mb, mt, _, equal = self.unpack(witness, 5)
                p1 = self.loc_pair_in(set_car, set_S, a, s, ma, ms)
                p2 = self.loc_pair_in(set_car, set_S, b, t, mb, mt)
                joined = self.pair_in_cartesian((set_pairs, set_pairs), pairs, pairs,
                                                self.ordered(a, s), self.ordered(b, t), p1, p2)
                return self.replace(self.sym(equal), joined, lambda term: self.member(term, bound))
            return self.witness_many(fact, ("a", "s", "b", "t"), explicit)

        bound_rule = self.by_assumption(cond, into_bound)
        set_term = self.bounded_comprehension("q", bound, set_bound, cond, lambda f_: self.mp(bound_rule, f_))
        set_rel = self.replace(self.sym(defn), set_term, self.isset)
        char = self.defined_membership(defn, "q", q, set_rel)
        subset = self.subset_in(rel, bound, self.close_all(
            (guard := self.assume(self.member(q, rel)),),
            self.mp(bound_rule, self.right(self.iff_out(char, guard))), ("q",),
        ))
        self.iff_out(self.definition("IsRelation", rel, pairs, pairs), self.pair(set_rel, subset), True)
        self.finish_field("LRa")

        # LR1: membership of LocRel
        set_car, set_S, ma, ms, mb, mt = self.begin_field("LR1")
        defn = self.definition("LocRel", R, S)
        is_rel = self.field("LRa", set_car, set_S)
        set_rel = self.left(self.iff_out(self.definition("IsRelation", rel, pairs, pairs), is_rel))
        quad = self.ordered(self.ordered(a, s), self.ordered(b, t))
        char = self.defined_membership(defn, "q", quad, set_rel)
        membership, cond_quad = self.parts(self.tokens(char))
        _, witnesses = self.parts(cond_quad)
        _, target = self.parts(self.parse(STATEMENTS["LR1"][2]))
        set_quad = self.set_ordered(self.ordered(a, s), self.ordered(b, t))
        wvars = ("e", "h", "n", "w")
        ew, hw, nw, vw = map(self.atom, wvars)

        def fwd(belongs):
            body = self.right(self.iff_out(char, belongs))

            def project(w):
                me, mh, mn, mv, wit, equal = self.unpack(w, 5)
                eqs = self.field("LRc", me, mh, mn, mv, ma, ms, mb, mt, self.sym(equal),
                                 a=ew, s=hw, b=nw, t=vw, e=a, h=s, n=b, u=t)
                for eq_, var in zip(self.unpack(eqs, 3), wvars, strict=True):
                    val = self.tokens(wit)
                    wit = self.replace(eq_, wit, lambda term: self.ps.compute_substituted_tokens(
                        self.fid(val), self.sigma(terms={var: term})))
                return wit

            return self.witness_many(body, wvars, project)

        def bwd(wit):
            cond_holds = self.conjoin(ma, ms, mb, mt, wit, self.refl(quad))
            ex = self.nested_witness(witnesses, (("e", a), ("h", s), ("n", b), ("w", t)), cond_holds)
            return self.iff_out(char, self.pair(self.element(set_quad), ex), True)

        self.iff_in(self.by_assumption(membership, fwd), self.by_assumption(target, bwd))
        self.finish_field("LR1")

        # LRb0: transitivity algebraic identity using CM4
        comm, mult, ma, ms, mb, mt, mc, mr, mu, mk, eq1, eq2 = self.begin_field("LRb0")
        cm = self.field("CRm", comm)
        mon = self.algebra("CM1", cm, G=R)
        semi = self.algebra(12, mon, G=R)
        ms_c, mt_c, mr_c, mu_c, mk_c = (self.field("MS6", mult, m, x=tm) for m, tm in
                                        ((ms, s), (mt, t), (mr, r), (mu, u), (mk, k)))
        mul = lambda p1, p2: self.multiply(R, p1, p2)
        m_ = lambda p1, p2, m1, m2: self.algebra(7, semi, m1, m2, G=R, x=p1, y=p2)
        assoc = lambda p1, p2, p3, m1, m2, m3: self.algebra(8, semi, m1, m2, m3, G=R, x=p1, y=p2, z=p3)
        cm4 = lambda p1, p2, p3, p4, m1, m2, m3, m4: self.algebra("CM4", cm, m1, m2, m3, m4, G=R, x=p1, y=p2, z=p3, w=p4)
        ar, tu, rk, at, bs, br, ct, cs = (mul(a, r), mul(t, u), mul(r, k), mul(a, t), mul(b, s), mul(b, r), mul(c, t), mul(c, s))
        mar, mtu, mrk = m_(a, r, ma, mr_c), m_(t, u, mt_c, mu_c), m_(r, k, mr_c, mk_c)
        mat, mbs, mbr, mct, mcs = m_(a, t, ma, mt_c), m_(b, s, mb, ms_c), m_(b, r, mb, mr_c), m_(c, t, mc, mt_c), m_(c, s, mc, ms_c)
        mbsu = m_(bs, u, mbs, mu_c)

        self.chain(
            self.sym(assoc(ar, tu, k, mar, mtu, mk_c)),
            self.congruence(cm4(a, r, t, u, ma, mr_c, mt_c, mu_c), lambda term: mul(term, k)),
            self.congruence(self.algebra("CM2", cm, mr_c, mu_c, G=R, x=r, y=u),
                            lambda term: mul(mul(at, term), k)),
            self.congruence(self.sym(assoc(at, u, r, mat, mu_c, mr_c)), lambda term: mul(term, k)),
            self.congruence(eq1, lambda term: mul(mul(term, r), k)),
            assoc(mul(bs, u), r, k, mbsu, mr_c, mk_c),
            self.congruence(self.algebra("CM2", cm, mbs, mu_c, G=R, x=bs, y=u), lambda term: mul(term, rk)),
            assoc(u, bs, rk, mu_c, mbs, mrk),
            self.congruence(cm4(b, s, r, k, mb, ms_c, mr_c, mk_c), lambda term: mul(u, term)),
            self.congruence(self.algebra("CM2", cm, ms_c, mk_c, G=R, x=s, y=k),
                            lambda term: mul(u, mul(br, term))),
            self.congruence(self.sym(assoc(br, k, s, mbr, mk_c, ms_c)), lambda term: mul(u, term)),
            self.congruence(eq2, lambda term: mul(u, mul(term, s))),
            self.congruence(assoc(ct, k, s, mct, mk_c, ms_c), lambda term: mul(u, term)),
            self.congruence(self.algebra("CM2", cm, mk_c, ms_c, G=R, x=k, y=s),
                            lambda term: mul(u, mul(ct, term))),
            self.congruence(cm4(c, t, s, k, mc, mt_c, ms_c, mk_c), lambda term: mul(u, term)),
            self.sym(assoc(u, cs, mul(t, k), mu_c, mcs, m_(t, k, mt_c, mk_c))),
            self.congruence(self.algebra("CM2", cm, mu_c, mcs, G=R, x=u, y=cs), lambda term: mul(term, mul(t, k))),
            assoc(cs, u, mul(t, k), mcs, mu_c, m_(t, k, mt_c, mk_c)),
            self.congruence(self.sym(assoc(u, t, k, mu_c, mt_c, mk_c)), lambda term: mul(cs, term)),
            self.congruence(self.algebra("CM2", cm, mu_c, mt_c, G=R, x=u, y=t), lambda term: mul(cs, mul(term, k))),
        )
        self.finish_field("LRb0")

        # LRb: transitivity of LocRel
        comm, mult = self.begin_field("LRb")
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        set_S = self.field("MS1", mult)
        mx, my, mz = (self.assume(self.member(w, pairs)) for w in (x, y, z))
        rxy = self.assume(self.member(self.ordered(x, y), rel))
        ryz = self.assume(self.member(self.ordered(y, z), rel))

        def on_triples(first, second, third):
            (a_, s_), p1, ma_, ms_, ex = first
            (b_, t_), p2, mb_, mt_, ey = second
            (c_, r_), p3, mc_, mr_, ez = third
            rel1 = self.replace(ex, rxy, lambda term: self.member(self.ordered(term, y), rel))
            rel1 = self.replace(ey, rel1, lambda term: self.member(self.ordered(p1, term), rel))
            rel2 = self.replace(ey, ryz, lambda term: self.member(self.ordered(term, z), rel))
            rel2 = self.replace(ez, rel2, lambda term: self.member(self.ordered(p2, term), rel))
            w1 = self.iff_out(self.field("LR1", set_car, set_S, ma_, ms_, mb_, mt_, a=a_, s=s_, b=b_, t=t_), rel1)
            w2 = self.iff_out(self.field("LR1", set_car, set_S, mb_, mt_, mc_, mr_, a=b_, s=t_, b=c_, t=r_), rel2)
            crit = self.field("LR1", set_car, set_S, ma_, ms_, mc_, mr_, a=a_, s=s_, b=c_, t=r_)
            _, ex_w = self.parts(self.tokens(crit))

            def combine(g1):
                mu_, eq1_ = self.left(g1), self.right(g1)

                def combine2(g2):
                    mk_, eq2_ = self.left(g2), self.right(g2)
                    tuk = self.multiply(R, self.multiply(R, t_, u), k)
                    mtuk = self.field("MS4", mult, self.field("MS4", mult, mt_, mu_, x=t_, y=u), mk_,
                                      x=self.multiply(R, t_, u), y=k)
                    eq3 = self.field("LRb0", comm, mult, ma_, ms_, mb_, mt_, mc_, mr_, mu_, mk_, eq1_, eq2_,
                                     a=a_, s=s_, b=b_, t=t_, c=c_, r=r_)
                    ex_tuk = self.ei(self.pair(mtuk, eq3), "u", self.opened(ex_w, "u"), tuk)
                    return self.iff_out(crit, ex_tuk, True)

                return self.using_witness(w2, "k", combine2)

            rel13 = self.using_witness(w1, "u", combine)
            rel13 = self.replace(self.sym(ex), rel13, lambda term: self.member(self.ordered(term, p3), rel))
            return self.replace(self.sym(ez), rel13, lambda term: self.member(self.ordered(x, term), rel))

        body = self.loc_components(set_car, set_S, mx, ("a", "s"), lambda *p1:
               self.loc_components(set_car, set_S, my, ("b", "t"), lambda *p2:
               self.loc_components(set_car, set_S, mz, ("c", "r"), lambda *p3: on_triples(p1, p2, p3))))
        self.close_all((mx, my, mz, rxy, ryz), body, ("x", "y", "z"))
        self.finish_field("LRb")

        # LR2: IsEquivRel(LocRel(R, S), Car(R) × S)
        comm, mult = self.begin_field("LR2")
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        set_S = self.field("MS1", mult)
        set_pairs = self.named(9, set_car, set_S, X=car, Y=S)
        is_rel = self.field("LRa", set_car, set_S)
        me = self.field("MS3", mult)

        mx = self.assume(self.member(x, pairs))

        def do_refl(coords, pair, ma_, ms_, ex):
            a_, s_ = coords
            crit = self.field("LR1", set_car, set_S, ma_, ms_, ma_, ms_, a=a_, s=s_, b=a_, t=s_)
            _, ex_w = self.parts(self.tokens(crit))
            wit = self.ei(self.pair(me, self.refl(self.multiply(R, self.multiply(R, a_, s_), self.op("unit", R)))),
                          "u", self.opened(ex_w, "u"), self.op("unit", R))
            return self.replace(self.sym(ex), self.iff_out(crit, wit, True),
                                lambda term: self.member(self.ordered(term, term), rel))

        refl = self.close_all((mx,), self.loc_components(set_car, set_S, mx, ("a", "s"), do_refl), ("x",))

        mx2 = self.assume(self.member(x, pairs))
        my2 = self.assume(self.member(y, pairs))
        rxy2 = self.assume(self.member(self.ordered(x, y), rel))

        def do_sym(first, second):
            (a_, s_), p1, ma_, ms_, ex = first
            (b_, t_), p2, mb_, mt_, ey = second
            rel_p = self.replace(ex, rxy2, lambda term: self.member(self.ordered(term, y), rel))
            rel_p = self.replace(ey, rel_p, lambda term: self.member(self.ordered(p1, term), rel))
            wit = self.iff_out(self.field("LR1", set_car, set_S, ma_, ms_, mb_, mt_, a=a_, s=s_, b=b_, t=t_), rel_p)
            crit_rev = self.field("LR1", set_car, set_S, mb_, mt_, ma_, ms_, a=b_, s=t_, b=a_, t=s_)
            _, ex_rev = self.parts(self.tokens(crit_rev))
            rev = self.using_witness(wit, "u", lambda g_: self.iff_out(
                crit_rev, self.ei(self.pair(self.left(g_), self.sym(self.right(g_))), "u", self.opened(ex_rev, "u"), u), True))
            rev = self.replace(self.sym(ey), rev, lambda term: self.member(self.ordered(term, p1), rel))
            return self.replace(self.sym(ex), rev, lambda term: self.member(self.ordered(y, term), rel))

        sym_ = self.close_all((mx2, my2, rxy2),
                              self.loc_components(set_car, set_S, mx2, ("a", "s"), lambda *p1:
                              self.loc_components(set_car, set_S, my2, ("b", "t"), lambda *p2: do_sym(p1, p2))),
                              ("x", "y"))
        trans = self.field("LRb", comm, mult)
        self.quote("ER6", set_pairs, is_rel, refl, sym_, trans, R=rel, X=pairs)
        self.finish_field("LR2")

    # ------------------------------------------------------------------
    # Section E2: LocAdd and LocMul maps & values (LR3a/b, LR4a/b)
    # ------------------------------------------------------------------
    def seed_loc_operations(self):
        R, S, a, b, c, d, e, h, n, q, s, t, u, w, x, y = map(
            self.atom, ("R", "S", "a", "b", "c", "d", "e", "h", "n", "q", "s", "t", "u", "w", "x", "y"),
        )
        car = self.carrier(R)
        pairs = self.loc_pairs()
        dom = self.square(pairs)

        def build_pair_op(sym_name, graph_text, val_fn, k_fwd, k_graph, k_uniq_pair, k_uniq, k_map, k_val, out_expr, out_member):
            graph = self.parse(graph_text)
            cond_cy = self.parse(val_fn("c", "y"))

            # Forward direction: direct → bound
            comm, mult = self.begin_field(k_fwd)
            ring = self.ring("CR1", comm)
            semi = self.algebra(12, self.ring("R2", ring), G=R)
            set_car = self.algebra(5, semi, G=R)
            set_S = self.field("MS1", mult)
            set_pairs = self.named(9, set_car, set_S, X=car, Y=S)
            defn = self.definition(sym_name, R, S)
            direct = self.definition_predicate(defn, "q")
            bound = self.opened(graph, "q")

            def fwd_g(fact):
                def ins(w):
                    ma, ms, mb, mt, q_eq = self.unpack(w, 4)
                    inp = self.ordered(self.ordered(a, s), self.ordered(b, t))
                    out = out_expr(a, s, b, t)
                    p1 = self.loc_pair_in(set_car, set_S, a, s, ma, ms)
                    p2 = self.loc_pair_in(set_car, set_S, b, t, mb, mt)
                    inp_in = self.pair_in_cartesian((set_pairs, set_pairs), pairs, pairs,
                                                    self.ordered(a, s), self.ordered(b, t), p1, p2)
                    out_in = out_member(ring, semi, mult, set_car, set_S, a, s, b, t, ma, ms, mb, mt)
                    val_at = self.parse(val_fn("c", "y"))
                    val_at = self.ps.compute_substituted_tokens(self.fid(val_at), self.sigma(terms={"c": inp, "y": out}))
                    val_holds = self.nested_witness(val_at, (("e", a), ("h", s), ("n", b), ("w", t)),
                                                    self.conjoin(ma, ms, mb, mt, self.refl(inp), self.refl(out)))
                    return self.nested_witness(bound, (("i", inp), ("j", out)),
                                               self.conjoin(inp_in, out_in, val_holds, q_eq))
                return self.witness_many(fact, ("a", "s", "b", "t"), ins)

            self.gen(self.by_assumption(direct, fwd_g), "q")
            self.finish_field(k_fwd)

            # Graph equality: LocAdd/LocMul = LOC_ADD_GRAPH / LOC_MUL_GRAPH
            comm, mult = self.begin_field(k_graph)
            defn = self.definition(sym_name, R, S)
            direct = self.definition_predicate(defn, "q")
            bound = self.opened(graph, "q")

            def bwd_g(fact):
                def ext(w):
                    _, _, val_w, q_eq = self.unpack(w, 3)

                    def ext2(w2):
                        ma, ms, mb, mt, x_eq, y_eq = self.unpack(w2, 5)
                        q_eq2 = self.replace(x_eq, q_eq, lambda term: self.eq(q, self.ordered(term, y)))
                        q_eq3 = self.replace(y_eq, q_eq2, lambda term: self.eq(q, self.ordered(
                            self.ordered(self.ordered(a, s), self.ordered(b, t)), term)))
                        return self.nested_witness(direct, (("e", a), ("h", s), ("n", b), ("w", t)),
                                                   self.conjoin(ma, ms, mb, mt, q_eq3))

                    return self.witness_many(val_w, ("a", "s", "b", "t"), ext2)
                return self.witness_many(fact, ("x", "y"), ext)

            fwd_imp = self.ui(self.field(k_fwd, comm, mult), q)
            both = self.iff_in(fwd_imp, self.by_assumption(bound, bwd_g))
            eq_comp = self.mp(self.ax("ZF内包項外延性公理図式",
                                      {"φ¹": (direct, ("q",)), "ψ¹": (bound, ("q",))}), self.gen(both, "q"))
            self.trans(defn, eq_comp)
            self.finish_field(k_graph)

            # Unique existence at an explicit quadruple (e, h, n, w)
            comm, mult, me_, mh_, mn_, mw_ = self.begin_field(k_uniq_pair)
            ring = self.ring("CR1", comm)
            semi = self.algebra(12, self.ring("R2", ring), G=R)
            set_car = self.algebra(5, semi, G=R)
            set_S = self.field("MS1", mult)
            quad_ = self.ordered(self.ordered(e, h), self.ordered(n, w))
            out = out_expr(e, h, n, w)
            out_in = out_member(ring, semi, mult, set_car, set_S, e, h, n, w, me_, mh_, mn_, mw_)

            def prop_q(result):
                p = self.parse(val_fn("c", "y"))
                return self.ps.compute_substituted_tokens(self.fid(p), self.sigma(terms={"c": quad_, "y": result}))

            holds = self.nested_witness(prop_q(out), (("a", e), ("s", h), ("b", n), ("t", w)),
                                        self.conjoin(me_, mh_, mn_, mw_, self.refl(quad_), self.refl(out)))
            cond_u = self.conj(self.member(y, pairs), prop_q(y))
            guard = self.assume(cond_u)

            def unique_y(w2):
                ma_, ms_, mb_, mt_, x_eq_w, y_eq_w = self.unpack(w2, 5)
                eqs = self.field("LRc", ma_, ms_, mb_, mt_, me_, mh_, mn_, mw_,
                                 self.sym(x_eq_w),
                                 a=a, s=s, b=b, t=t, e=e, h=h, n=n, u=w)
                ea, es, eb, et = self.unpack(eqs, 3)
                res = self.replace(ea, y_eq_w, lambda term: self.eq(y, out_expr(term, s, b, t)))
                res = self.replace(es, res, lambda term: self.eq(y, out_expr(e, term, b, t)))
                res = self.replace(eb, res, lambda term: self.eq(y, out_expr(e, h, term, t)))
                return self.replace(et, res, lambda term: self.eq(y, out_expr(e, h, n, term)))

            eq_y_out = self.witness_many(self.right(guard), ("a", "s", "b", "t"), unique_y)
            self.cite("一意存在:導入", props={"φ¹": (cond_u, ("y",))}, terms={"t": out},
                      args=(self.pair(out_in, holds), self.close_all((guard,), eq_y_out, ("y",))))
            self.finish_field(k_uniq_pair)

            # Unique existence on domain
            comm, mult = self.begin_field(k_uniq)
            ring = self.ring("CR1", comm)
            semi = self.algebra(12, self.ring("R2", ring), G=R)
            set_car = self.algebra(5, semi, G=R)
            set_S = self.field("MS1", mult)
            set_pairs = self.named(9, set_car, set_S, X=car, Y=S)
            mx = self.assume(self.member(x, dom))
            dom_mem = self.named(10, set_pairs, set_pairs, X=pairs, Y=pairs)

            def on_xy(w_xy):
                m_l, m_r, x_eq_lr = self.unpack(w_xy, 2)

                def on_quad(first, second):
                    (a_, s_), p1, ma1, ms1, el = first
                    (b_, t_), p2, mb1, mt1, er = second
                    x_eq_q = self.chain(
                        x_eq_lr,
                        self.congruence(el, lambda term: self.ordered(term, self.atom("h"))),
                        self.congruence(er, lambda term: self.ordered(p1, term)),
                    )
                    at_q = self.field(k_uniq_pair, comm, mult, ma1, ms1, mb1, mt1, e=a_, h=s_, n=b_, w=t_)
                    ex_f = self.parse(f"(∃! y. (y ∈ Car(R) × S ∧ {val_fn('c', 'y')}))")
                    return self.replace(self.sym(x_eq_q), at_q,
                                        lambda term: self.ps.compute_substituted_tokens(self.fid(ex_f), self.sigma(terms={"c": term})))

                return self.loc_components(set_car, set_S, m_l, ("a", "s"), lambda *p1:
                       self.loc_components(set_car, set_S, m_r, ("b", "t"), lambda *p2: on_quad(p1, p2)))

            total_x = self.witness_many(self.iff_out(self.ui(dom_mem, x), mx), ("e", "h"), on_xy)
            self.close_all((mx,), total_x, ("x",))
            self.finish_field(k_uniq)

            # IsMap
            comm, mult = self.begin_field(k_map)
            ring = self.ring("CR1", comm)
            set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
            set_S = self.field("MS1", mult)
            set_pairs = self.named(9, set_car, set_S, X=car, Y=S)
            set_dom = self.named(9, set_pairs, set_pairs, X=pairs, Y=pairs)
            total = self.field(k_uniq, comm, mult)
            mp1 = self.condition_map("MP1", cond_cy, dom, pairs, set_dom, set_pairs, total)
            self.replace(self.sym(self.field(k_graph, comm, mult)), mp1, lambda term: self.op("IsMap", term, dom, pairs))
            self.finish_field(k_map)

            # ev value
            comm, mult, ma, ms, mb, mt = self.begin_field(k_val)
            ring = self.ring("CR1", comm)
            semi = self.algebra(12, self.ring("R2", ring), G=R)
            set_car = self.algebra(5, semi, G=R)
            set_S = self.field("MS1", mult)
            set_pairs = self.named(9, set_car, set_S, X=car, Y=S)
            set_dom = self.named(9, set_pairs, set_pairs, X=pairs, Y=pairs)
            total = self.field(k_uniq, comm, mult)
            p1 = self.loc_pair_in(set_car, set_S, a, s, ma, ms)
            p2 = self.loc_pair_in(set_car, set_S, b, t, mb, mt)
            inp = self.ordered(self.ordered(a, s), self.ordered(b, t))
            inp_in = self.pair_in_cartesian((set_pairs, set_pairs), pairs, pairs,
                                            self.ordered(a, s), self.ordered(b, t), p1, p2)
            out = out_expr(a, s, b, t)
            out_in = out_member(ring, semi, mult, set_car, set_S, a, s, b, t, ma, ms, mb, mt)
            tested = self.ps.compute_substituted_tokens(self.fid(cond_cy), self.sigma(terms={"c": inp, "y": out}))
            wit = self.nested_witness(tested, (("e", a), ("h", s), ("n", b), ("w", t)),
                                      self.conjoin(ma, ms, mb, mt, self.refl(inp), self.refl(out)))
            mp2 = self.condition_map("MP2", cond_cy, dom, pairs, set_dom, set_pairs, total, inp_in, out_in, wit,
                                     x=inp, y=out)
            self.replace(self.sym(self.field(k_graph, comm, mult)), mp2, lambda term: self.eq(self.ev(term, inp), out))
            self.finish_field(k_val)

        def add_out(a_, s_, b_, t_):
            return self.ordered(self.add(R, self.multiply(R, a_, t_), self.multiply(R, b_, s_)), self.multiply(R, s_, t_))

        def add_in(ring, semi, mult, set_car, set_S, a_, s_, b_, t_, ma_, ms_, mb_, mt_):
            ms_c = self.field("MS6", mult, ms_, x=s_)
            mt_c = self.field("MS6", mult, mt_, x=t_)
            mat = self.algebra(7, semi, ma_, mt_c, G=R, x=a_, y=t_)
            mbs = self.algebra(7, semi, mb_, ms_c, G=R, x=b_, y=s_)
            mnum = self.ring("R6", ring, mat, mbs, x=self.multiply(R, a_, t_), y=self.multiply(R, b_, s_))
            mden = self.field("MS4", mult, ms_, mt_, x=s_, y=t_)
            return self.loc_pair_in(set_car, set_S, self.add(R, self.multiply(R, a_, t_), self.multiply(R, b_, s_)),
                                    self.multiply(R, s_, t_), mnum, mden)

        def mul_out(a_, s_, b_, t_):
            return self.ordered(self.multiply(R, a_, b_), self.multiply(R, s_, t_))

        def mul_in(ring, semi, mult, set_car, set_S, a_, s_, b_, t_, ma_, ms_, mb_, mt_):
            mnum = self.algebra(7, semi, ma_, mb_, G=R, x=a_, y=b_)
            mden = self.field("MS4", mult, ms_, mt_, x=s_, y=t_)
            return self.loc_pair_in(set_car, set_S, self.multiply(R, a_, b_), self.multiply(R, s_, t_), mnum, mden)

        build_pair_op("LocAdd", LOC_ADD_GRAPH, loc_add_value, "LRd0a", "LRd0", "LRd1a", "LRd1", "LR3a", "LR4a", add_out, add_in)
        build_pair_op("LocMul", LOC_MUL_GRAPH, loc_mul_value, "LRe0a", "LRe0", "LRe1a", "LRe1", "LR3b", "LR4b", mul_out, mul_in)

    # ------------------------------------------------------------------
    # Section E3: Congruences (LR5a, LR5b)
    # ------------------------------------------------------------------
    def seed_loc_congruences(self):
        R, S, a, b, c, d, k, r, s, t, u, w, x, y, z = map(
            self.atom, ("R", "S", "a", "b", "c", "d", "k", "r", "s", "t", "u", "w", "x", "y", "z"),
        )
        pairs = self.loc_pairs()
        rel = self.loc_rel()

        # LRf1: left congruence algebra for LocAdd
        comm, mult, ma, ms, mb, mt, mc, mr, mu, eq_at_bs = self.begin_field("LRf1")
        ring = self.ring("CR1", comm)
        cm = self.field("CRm", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        ms_c, mt_c, mr_c, mu_c = (self.field("MS6", mult, m, x=tm) for m, tm in ((ms, s), (mt, t), (mr, r), (mu, u)))
        mul = lambda p1, p2: self.multiply(R, p1, p2)
        plus = lambda p1, p2: self.add(R, p1, p2)
        m_ = lambda p1, p2, m1, m2: self.algebra(7, semi, m1, m2, G=R, x=p1, y=p2)
        assoc = lambda p1, p2, p3, m1, m2, m3: self.algebra(8, semi, m1, m2, m3, G=R, x=p1, y=p2, z=p3)
        cm4 = lambda p1, p2, p3, p4, m1, m2, m3, m4: self.algebra("CM4", cm, m1, m2, m3, m4, G=R, x=p1, y=p2, z=p3, w=p4)

        ar, cs, tr, br, ct, sr, rr = mul(a, r), mul(c, s), mul(t, r), mul(b, r), mul(c, t), mul(s, r), mul(r, r)
        mar, mcs, mtr, mbr, mct, msr, mrr = (m_(a, r, ma, mr_c), m_(c, s, mc, ms_c), m_(t, r, mt_c, mr_c),
                                             m_(b, r, mb, mr_c), m_(c, t, mc, mt_c), m_(s, r, ms_c, mr_c), m_(r, r, mr_c, mr_c))
        mat, mbs = m_(a, t, ma, mt_c), m_(b, s, mb, ms_c)

        # First summands: ((a·r)·(t·r))·u = ((a·t)·u)·(r·r) = ((b·s)·u)·(r·r) = ((b·r)·(s·r))·u
        first_eq = self.chain(
            self.congruence(cm4(a, r, t, r, ma, mr_c, mt_c, mr_c), lambda term: mul(term, u)),
            assoc(mul(a, t), rr, u, mat, mrr, mu_c),
            self.congruence(self.algebra("CM2", cm, mrr, mu_c, G=R, x=rr, y=u), lambda term: mul(mul(a, t), term)),
            self.sym(assoc(mul(a, t), u, rr, mat, mu_c, mrr)),
            self.congruence(eq_at_bs, lambda term: mul(term, rr)),
            assoc(mul(b, s), u, rr, mbs, mu_c, mrr),
            self.congruence(self.algebra("CM2", cm, mu_c, mrr, G=R, x=u, y=rr), lambda term: mul(mul(b, s), term)),
            self.sym(assoc(mul(b, s), rr, u, mbs, mrr, mu_c)),
            self.congruence(self.sym(cm4(b, r, s, r, mb, mr_c, ms_c, mr_c)), lambda term: mul(term, u)),
        )
        # Second summands: ((c·s)·(t·r))·u = ((c·t)·(s·r))·u
        second_eq = self.congruence(
            self.chain(
                cm4(c, s, t, r, mc, ms_c, mt_c, mr_c),
                self.congruence(self.algebra("CM2", cm, ms_c, mr_c, G=R, x=s, y=r), lambda term: mul(ct, term)),
                self.congruence(self.algebra("CM2", cm, mr_c, ms_c, G=R, x=r, y=s), lambda term: mul(ct, term)),
            ),
            lambda term: mul(term, u),
        )
        # Expand both sides with R4 twice
        lhs_exp = self.chain(
            self.congruence(self.ring("R4", ring, mar, mcs, mtr, x=ar, y=cs, z=tr), lambda term: mul(term, u)),
            self.ring("R4", ring, m_(ar, tr, mar, mtr), m_(cs, tr, mcs, mtr), mu_c, x=mul(ar, tr), y=mul(cs, tr), z=u),
        )
        rhs_exp = self.chain(
            self.congruence(self.ring("R4", ring, mbr, mct, msr, x=br, y=ct, z=sr), lambda term: mul(term, u)),
            self.ring("R4", ring, m_(br, sr, mbr, msr), m_(ct, sr, mct, msr), mu_c, x=mul(br, sr), y=mul(ct, sr), z=u),
        )
        self.chain(
            lhs_exp,
            self.congruence(first_eq, lambda term: plus(term, mul(mul(cs, tr), u))),
            self.congruence(second_eq, lambda term: plus(mul(mul(br, sr), u), term)),
            self.sym(rhs_exp),
        )
        self.finish_field("LRf1")

        # LRf2: commutativity of LocAdd
        comm, mult, ma, ms, mb, mt = self.begin_field("LRf2")
        ring = self.ring("CR1", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        ms_c, mt_c = self.field("MS6", mult, ms, x=s), self.field("MS6", mult, mt, x=t)
        mat = self.algebra(7, semi, ma, mt_c, G=R, x=a, y=t)
        mbs = self.algebra(7, semi, mb, ms_c, G=R, x=b, y=s)
        self.chain(
            self.field("LR4a", comm, mult, ma, ms, mb, mt),
            self.congruence(self.ring("R8", ring, mat, mbs, x=self.multiply(R, a, t), y=self.multiply(R, b, s)),
                            lambda term: self.ordered(term, self.multiply(R, s, t))),
            self.congruence(self.ring("CR2", comm, ms_c, mt_c, x=s, y=t),
                            lambda term: self.ordered(self.add(R, self.multiply(R, b, s), self.multiply(R, a, t)), term)),
            self.sym(self.field("LR4a", comm, mult, mb, mt, ma, ms, a=b, s=t, b=a, t=s)),
        )
        self.finish_field("LRf2")

        # LRf3a: left congruence for LocAdd
        comm, mult, ma, ms, mb, mt, mc, mr, rel_ab = self.begin_field("LRf3a")
        ring = self.ring("CR1", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        set_car = self.algebra(5, semi, G=R)
        set_S = self.field("MS1", mult)
        add_op = self.op("LocAdd", R, S)
        n1 = self.add(R, self.multiply(R, a, r), self.multiply(R, c, s))
        d1 = self.multiply(R, s, r)
        n2 = self.add(R, self.multiply(R, b, r), self.multiply(R, c, t))
        d2 = self.multiply(R, t, r)
        ms_c, mt_c, mr_c = (self.field("MS6", mult, m, x=tm) for m, tm in ((ms, s), (mt, t), (mr, r)))
        mn1 = self.ring("R6", ring, self.algebra(7, semi, ma, mr_c, G=R, x=a, y=r),
                        self.algebra(7, semi, mc, ms_c, G=R, x=c, y=s),
                        x=self.multiply(R, a, r), y=self.multiply(R, c, s))
        mn2 = self.ring("R6", ring, self.algebra(7, semi, mb, mr_c, G=R, x=b, y=r),
                        self.algebra(7, semi, mc, mt_c, G=R, x=c, y=t),
                        x=self.multiply(R, b, r), y=self.multiply(R, c, t))
        md1 = self.field("MS4", mult, ms, mr, x=s, y=r)
        md2 = self.field("MS4", mult, mt, mr, x=t, y=r)
        wit = self.iff_out(self.field("LR1", set_car, set_S, ma, ms, mb, mt), rel_ab)
        crit = self.field("LR1", set_car, set_S, mn1, md1, mn2, md2, a=n1, s=d1, b=n2, t=d2)
        _, ex_u = self.parts(self.tokens(crit))
        r_pairs = self.using_witness(wit, "u", lambda g_: self.iff_out(
            crit,
            self.ei(self.pair(self.left(g_), self.field(
                "LRf1", comm, mult, ma, ms, mb, mt, mc, mr, self.left(g_), self.right(g_))),
                "u", self.opened(ex_u, "u"), u),
            True,
        ))
        ev1 = self.field("LR4a", comm, mult, ma, ms, mc, mr, a=a, s=s, b=c, t=r)
        ev2 = self.field("LR4a", comm, mult, mb, mt, mc, mr, a=b, s=t, b=c, t=r)
        r_pairs = self.replace(self.sym(ev1), r_pairs, lambda term: self.member(self.ordered(term, self.ordered(n2, d2)), rel))
        self.replace(self.sym(ev2), r_pairs, lambda term: self.member(
            self.ordered(self.ev(add_op, self.ordered(self.ordered(a, s), self.ordered(c, r))), term), rel))
        self.finish_field("LRf3a")

        # LRf3b: ev(LocAdd, ⟨⟨a, s⟩, ⟨b, t⟩⟩) ∈ Car(R) × S
        comm, mult, ma, ms, mb, mt = self.begin_field("LRf3b")
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        set_S = self.field("MS1", mult)
        set_pairs = self.named(9, set_car, set_S, X=self.carrier(R), Y=S)
        set_dom = self.named(9, set_pairs, set_pairs, X=pairs, Y=pairs)
        p1 = self.loc_pair_in(set_car, set_S, a, s, ma, ms)
        p2 = self.loc_pair_in(set_car, set_S, b, t, mb, mt)
        pin = self.pair_in_cartesian((set_pairs, set_pairs), pairs, pairs,
                                     self.ordered(a, s), self.ordered(b, t), p1, p2)
        self.left(self.named(34, set_dom, set_pairs, self.field("LR3a", comm, mult), pin,
                             f=self.op("LocAdd", R, S), X=self.square(pairs), Y=pairs,
                             x=self.ordered(self.ordered(a, s), self.ordered(b, t))))
        self.finish_field("LRf3b")

        # LRf3: pair congruence for LocAdd
        comm, mult, ma, ms, mb, mt, mc, mr, md, mw, rel1, rel2 = self.begin_field("LRf3")
        add_op = self.op("LocAdd", R, S)
        eq_equiv = self.field("LR2", comm, mult)
        step1 = self.field("LRf3a", comm, mult, ma, ms, mb, mt, mc, mr, rel1)
        step2 = self.field("LRf3a", comm, mult, mc, mr, md, mw, mb, mt, rel2, a=c, s=r, b=d, t=w, c=b, r=t)
        step2 = self.replace(self.sym(self.field("LRf2", comm, mult, mb, mt, mc, mr, a=b, s=t, b=c, t=r)), step2,
                             lambda term: self.member(self.ordered(term, self.ev(add_op, self.ordered(self.ordered(d, w), self.ordered(b, t)))), rel))
        step2 = self.replace(self.sym(self.field("LRf2", comm, mult, mb, mt, md, mw, a=b, s=t, b=d, t=w)), step2,
                             lambda term: self.member(self.ordered(self.ev(add_op, self.ordered(self.ordered(b, t), self.ordered(c, r))), term), rel))
        self.quote("ER5", eq_equiv,
                   self.field("LRf3b", comm, mult, ma, ms, mc, mr, a=a, s=s, b=c, t=r),
                   self.field("LRf3b", comm, mult, mb, mt, mc, mr, a=b, s=t, b=c, t=r),
                   self.field("LRf3b", comm, mult, mb, mt, md, mw, a=b, s=t, b=d, t=w),
                   step1, step2,
                   R=rel, X=pairs,
                   x=self.ev(add_op, self.ordered(self.ordered(a, s), self.ordered(c, r))),
                   y=self.ev(add_op, self.ordered(self.ordered(b, t), self.ordered(c, r))),
                   z=self.ev(add_op, self.ordered(self.ordered(b, t), self.ordered(d, w))))
        self.finish_field("LRf3")

        # LRg1: congruence calculation for LocMul
        comm, mult, ma, ms, mb, mt, mc, mr, md, mw, mu, mk, eq1, eq2 = self.begin_field("LRg1")
        cm = self.field("CRm", comm)
        semi = self.algebra(12, self.algebra("CM1", cm, G=R), G=R)
        ms_c, mt_c, mr_c, mw_c, mu_c, mk_c = (self.field("MS6", mult, m, x=tm) for m, tm in
                                              ((ms, s), (mt, t), (mr, r), (mw, w), (mu, u), (mk, k)))
        mul = lambda p1, p2: self.multiply(R, p1, p2)
        m_ = lambda p1, p2, m1, m2: self.algebra(7, semi, m1, m2, G=R, x=p1, y=p2)
        cm4 = lambda p1, p2, p3, p4, m1, m2, m3, m4: self.algebra("CM4", cm, m1, m2, m3, m4, G=R, x=p1, y=p2, z=p3, w=p4)
        ac, tw, at, cw, bd, sr, bs, dr = (mul(a, c), mul(t, w), mul(a, t), mul(c, w),
                                          mul(b, d), mul(s, r), mul(b, s), mul(d, r))
        mac, mtw, mat, mcw = m_(a, c, ma, mc), m_(t, w, mt_c, mw_c), m_(a, t, ma, mt_c), m_(c, w, mc, mw_c)
        mbd, msr, mbs, mdr = m_(b, d, mb, md), m_(s, r, ms_c, mr_c), m_(b, s, mb, ms_c), m_(d, r, md, mr_c)
        self.chain(
            self.congruence(cm4(a, c, t, w, ma, mc, mt_c, mw_c), lambda term: mul(term, mul(u, k))),
            cm4(at, cw, u, k, mat, mcw, mu_c, mk_c),
            self.congruence(eq1, lambda term: mul(term, mul(cw, k))),
            self.congruence(eq2, lambda term: mul(mul(bs, u), term)),
            self.sym(cm4(bs, dr, u, k, mbs, mdr, mu_c, mk_c)),
            self.congruence(self.sym(cm4(b, d, s, r, mb, md, ms_c, mr_c)), lambda term: mul(term, mul(u, k))),
        )
        self.finish_field("LRg1")

        # LRg2: pair congruence for LocMul
        comm, mult, ma, ms, mb, mt, mc, mr, md, mw, rel1, rel2 = self.begin_field("LRg2")
        ring = self.ring("CR1", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        set_car = self.algebra(5, semi, G=R)
        set_S = self.field("MS1", mult)
        mul_op = self.op("LocMul", R, S)
        w1 = self.iff_out(self.field("LR1", set_car, set_S, ma, ms, mb, mt), rel1)
        w2 = self.iff_out(self.field("LR1", set_car, set_S, mc, mr, md, mw, a=c, s=r, b=d, t=w), rel2)
        ac, sr, bd, tw = (self.multiply(R, a, c), self.multiply(R, s, r),
                          self.multiply(R, b, d), self.multiply(R, t, w))
        mac, mbd = self.algebra(7, semi, ma, mc, G=R, x=a, y=c), self.algebra(7, semi, mb, md, G=R, x=b, y=d)
        msr, mtw = self.field("MS4", mult, ms, mr, x=s, y=r), self.field("MS4", mult, mt, mw, x=t, y=w)
        crit = self.field("LR1", set_car, set_S, mac, msr, mbd, mtw, a=ac, s=sr, b=bd, t=tw)
        _, ex_u = self.parts(self.tokens(crit))

        def combine1(g1):
            mu_, eq1_ = self.left(g1), self.right(g1)

            def combine2(g2):
                mk_, eq2_ = self.left(g2), self.right(g2)
                uk = self.multiply(R, u, k)
                muk = self.field("MS4", mult, mu_, mk_, x=u, y=k)
                eq3 = self.field("LRg1", comm, mult, ma, ms, mb, mt, mc, mr, md, mw, mu_, mk_, eq1_, eq2_)
                return self.iff_out(crit, self.ei(self.pair(muk, eq3), "u", self.opened(ex_u, "u"), uk), True)

            return self.using_witness(w2, "k", combine2)

        r_pairs = self.using_witness(w1, "u", combine1)
        ev1 = self.field("LR4b", comm, mult, ma, ms, mc, mr, a=a, s=s, b=c, t=r)
        ev2 = self.field("LR4b", comm, mult, mb, mt, md, mw, a=b, s=t, b=d, t=w)
        r_pairs = self.replace(self.sym(ev1), r_pairs, lambda term: self.member(self.ordered(term, self.ordered(bd, tw)), rel))
        self.replace(self.sym(ev2), r_pairs, lambda term: self.member(
            self.ordered(self.ev(mul_op, self.ordered(self.ordered(a, s), self.ordered(c, r))), term), rel))
        self.finish_field("LRg2")

        # LR5a, LR5b: IsCongruence
        for key, op_name, map_key, pair_key in (
            ("LR5a", "LocAdd", "LR3a", "LRf3"),
            ("LR5b", "LocMul", "LR3b", "LRg2"),
        ):
            comm, mult = self.begin_field(key)
            ring = self.ring("CR1", comm)
            set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
            set_S = self.field("MS1", mult)
            op_term = self.op(op_name, R, S)
            mx, my, mz, mw_ = (self.assume(self.member(tm, pairs)) for tm in (x, y, z, w))
            rxy = self.assume(self.member(self.ordered(x, y), rel))
            rzw = self.assume(self.member(self.ordered(z, w), rel))

            def on_four(p1, p2, p3, p4):
                (a_, s_), q1, ma_, ms_, ex = p1
                (b_, t_), q2, mb_, mt_, ey = p2
                (c_, r_), q3, mc_, mr_, ez = p3
                (d_, w_), q4, md_, mw2, ew = p4
                rel1_ = self.replace(ey, self.replace(ex, rxy, lambda term: self.member(self.ordered(term, y), rel)),
                                     lambda term: self.member(self.ordered(q1, term), rel))
                rel2_ = self.replace(ew, self.replace(ez, rzw, lambda term: self.member(self.ordered(term, w), rel)),
                                     lambda term: self.member(self.ordered(q3, term), rel))
                res = self.field(pair_key, comm, mult, ma_, ms_, mb_, mt_, mc_, mr_, md_, mw2, rel1_, rel2_,
                                 a=a_, s=s_, b=b_, t=t_, c=c_, r=r_, d=d_, w=w_)
                res = self.replace(self.sym(ex), res, lambda term: self.member(
                    self.ordered(self.ev(op_term, self.ordered(term, q3)), self.ev(op_term, self.ordered(q2, q4))), rel))
                res = self.replace(self.sym(ez), res, lambda term: self.member(
                    self.ordered(self.ev(op_term, self.ordered(x, term)), self.ev(op_term, self.ordered(q2, q4))), rel))
                res = self.replace(self.sym(ey), res, lambda term: self.member(
                    self.ordered(self.ev(op_term, self.ordered(x, z)), self.ev(op_term, self.ordered(term, q4))), rel))
                return self.replace(self.sym(ew), res, lambda term: self.member(
                    self.ordered(self.ev(op_term, self.ordered(x, z)), self.ev(op_term, self.ordered(y, term))), rel))

            body = self.loc_components(set_car, set_S, mx, ("a", "s"), lambda *p1:
                   self.loc_components(set_car, set_S, my, ("b", "t"), lambda *p2:
                   self.loc_components(set_car, set_S, mz, ("c", "r"), lambda *p3:
                   self.loc_components(set_car, set_S, mw_, ("d", "u"), lambda *p4: on_four(p1, p2, p3, p4)))))
            law = self.close_all((mx, my, mz, mw_, rxy, rzw), body, ("x", "y", "z", "w"))
            self.quote("CG4", self.field("LR2", comm, mult), self.field(map_key, comm, mult), law,
                       R=rel, f=op_term, X=pairs)
            self.finish_field(key)

    # ------------------------------------------------------------------
    # Section E4: Loc basics (LR6..LR10, LRc0)
    # ------------------------------------------------------------------
    def seed_loc_ring_basics(self):
        R, S, a, b, c, s, t, u, x, z = map(self.atom, ("R", "S", "a", "b", "c", "s", "t", "u", "x", "z"))
        pairs = self.loc_pairs()
        rel = self.loc_rel()
        quot = self.op("Quot", pairs, rel)
        qadd = self.op("QuotOp", self.op("LocAdd", R, S), pairs, rel)
        qmul = self.op("QuotOp", self.op("LocMul", R, S), pairs, rel)
        loc = self.loc_ring()

        for key, rs_key, proj in (("LR6", "RS1", self.carrier), ("LR6a", "RS3", lambda t_: self.op("AddOpr", t_)),
                                  ("LR6b", "RS2", lambda t_: self.op("Opr", t_))):
            comm, mult = self.begin_field(key)
            sq = self.quote("QT1", self.field("LR2", comm, mult), X=pairs, R=rel)
            ma_ = self.quote("QO1", self.field("LR5a", comm, mult), R=rel, f=self.op("LocAdd", R, S), X=pairs)
            mm_ = self.quote("QO1", self.field("LR5b", comm, mult), R=rel, f=self.op("LocMul", R, S), X=pairs)
            sa = self.left(self.predicate_body(self.named(16, ma_, f=qadd, X=self.square(quot), Y=quot)))
            sm = self.left(self.predicate_body(self.named(16, mm_, f=qmul, X=self.square(quot), Y=quot)))
            self.trans(self.congruence(self.definition("Loc", R, S), proj),
                       self.ring(rs_key, sq, sa, sm, X=quot, a=qadd, m=qmul))
            self.finish_field(key)

        # LR7: membership of Car(Loc(R, S))
        comm, mult = self.begin_field("LR7")
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        set_S = self.field("MS1", mult)
        car_eq = self.field("LR6", comm, mult)
        qt2 = self.quote("QT2", self.field("LR2", comm, mult), X=pairs, R=rel, c=z)
        target = self.parts(self.parse(STATEMENTS["LR7"][2]))[1]

        def fwd(mz):
            in_q = self.replace(car_eq, mz, lambda term: self.member(z, term))
            ex_x = self.iff_out(qt2, in_q)

            def use_x(wx):
                mx, z_eq = self.left(wx), self.right(wx)

                def use_as(coords, pair, ma_, ms_, ex):
                    a_, s_ = coords
                    z_eq2 = self.replace(ex, z_eq, lambda term: self.eq(z, self.op("EqClass", rel, term)))
                    return self.nested_witness(target, (("e", a_), ("h", s_)), self.conjoin(ma_, ms_, z_eq2))

                return self.loc_components(set_car, set_S, mx, ("a", "s"), use_as)

            return self.using_witness(ex_x, "x", use_x)

        def bwd(ex_as):
            def use_as(w):
                ma_, ms_, z_eq = self.unpack(w, 2)
                in_c = self.loc_class_in(comm, mult, a, s, ma_, ms_)
                return self.replace(self.sym(z_eq), in_c, lambda term: self.member(term, self.carrier(loc)))

            return self.witness_many(ex_as, ("a", "s"), use_as)

        self.iff_in(self.by_assumption(self.member(z, self.carrier(loc)), fwd),
                    self.by_assumption(target, bwd))
        self.finish_field("LR7")

        # LR8: class equality
        comm, mult, ma, ms, mb, mt = self.begin_field("LR8")
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        set_S = self.field("MS1", mult)
        p1 = self.loc_pair_in(set_car, set_S, a, s, ma, ms)
        p2 = self.loc_pair_in(set_car, set_S, b, t, mb, mt)
        ec5 = self.quote("EC5", self.field("LR2", comm, mult), p1, p2, R=rel, X=pairs,
                         x=self.ordered(a, s), y=self.ordered(b, t))
        lr1 = self.field("LR1", set_car, set_S, ma, ms, mb, mt)
        lhs, mid = self.parts(self.tokens(ec5))
        _, rhs = self.parts(self.tokens(lr1))
        self.iff_in(
            self.by_assumption(lhs, lambda h: self.iff_out(lr1, self.iff_out(ec5, h))),
            self.by_assumption(rhs, lambda h: self.iff_out(ec5, self.iff_out(lr1, h, True), True)),
        )
        self.finish_field("LR8")

        # LR9, LR10: add and op on Loc(R, S)
        for key, def_name, gr_key, cong_key, op_name, val_key in (
            ("LR9", "add", "LR6a", "LR5a", "LocAdd", "LR4a"),
            ("LR10", "op", "LR6b", "LR5b", "LocMul", "LR4b"),
        ):
            comm, mult, ma, ms, mb, mt = self.begin_field(key)
            ring = self.ring("CR1", comm)
            set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
            set_S = self.field("MS1", mult)
            p1 = self.loc_pair_in(set_car, set_S, a, s, ma, ms)
            p2 = self.loc_pair_in(set_car, set_S, b, t, mb, mt)
            ca, cb = self.loc_cls(a, s), self.loc_cls(b, t)
            self.chain(
                self.definition(def_name, loc, ca, cb),
                self.congruence(self.field(gr_key, comm, mult), lambda term: self.ev(term, self.ordered(ca, cb))),
                self.quote("QO2", self.field(cong_key, comm, mult), p1, p2, R=rel, f=self.op(op_name, R, S), X=pairs,
                           x=self.ordered(a, s), y=self.ordered(b, t)),
                self.congruence(self.field(val_key, comm, mult, ma, ms, mb, mt),
                                lambda term: self.op("EqClass", rel, term)),
            )
            self.finish_field(key)

        # LRc0: [a·u, s·u] = [a, s]
        comm, mult, ma, ms, mu = self.begin_field("LRc0")
        cm = self.field("CRm", comm)
        semi = self.algebra(12, self.algebra("CM1", cm, G=R), G=R)
        ms_c, mu_c = self.field("MS6", mult, ms, x=s), self.field("MS6", mult, mu, x=u)
        au, su = self.multiply(R, a, u), self.multiply(R, s, u)
        mau = self.algebra(7, semi, ma, mu_c, G=R, x=a, y=u)
        msu = self.field("MS4", mult, ms, mu, x=s, y=u)
        me = self.field("MS3", mult)
        lr8 = self.field("LR8", comm, mult, mau, msu, ma, ms, a=au, s=su, b=a, t=s)
        _, ex_u = self.parts(self.tokens(lr8))
        cross = self.chain(
            self.algebra(8, semi, ma, mu_c, ms_c, G=R, x=a, y=u, z=s),
            self.congruence(self.algebra("CM2", cm, mu_c, ms_c, G=R, x=u, y=s), lambda term: self.multiply(R, a, term)),
        )
        eq_wit = self.congruence(cross, lambda term: self.multiply(R, term, self.op("unit", R)))
        self.iff_out(lr8, self.ei(self.pair(me, eq_wit), "k", self.opened(ex_u, "k"), self.op("unit", R)), True)
        self.finish_field("LRc0")

    # ------------------------------------------------------------------
    # Section E5: Loc ring laws (LR11a..LR13)
    # ------------------------------------------------------------------
    def seed_loc_ring_laws(self):
        R, S, a, b, c, r, s, t, u, x, y, z = map(
            self.atom, ("R", "S", "a", "b", "c", "r", "s", "t", "u", "x", "y", "z"),
        )
        pairs = self.loc_pairs()
        rel = self.loc_rel()
        loc = self.loc_ring()
        car_loc = self.carrier(loc)
        add_loc = self.additive_structure(loc)
        quot = self.op("Quot", pairs, rel)

        # LR11a0: numerator associativity for LocAdd
        comm, mult, ma, ms, mb, mt, mc, mr = self.begin_field("LR11a0")
        ring = self.ring("CR1", comm)
        cm = self.field("CRm", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        ms_c, mt_c, mr_c = (self.field("MS6", mult, m, x=tm) for m, tm in ((ms, s), (mt, t), (mr, r)))
        mul = lambda p1, p2: self.multiply(R, p1, p2)
        plus = lambda p1, p2: self.add(R, p1, p2)
        m_ = lambda p1, p2, m1, m2: self.algebra(7, semi, m1, m2, G=R, x=p1, y=p2)
        assoc = lambda p1, p2, p3, m1, m2, m3: self.algebra(8, semi, m1, m2, m3, G=R, x=p1, y=p2, z=p3)
        at, bs, br, ct, st, tr = mul(a, t), mul(b, s), mul(b, r), mul(c, t), mul(s, t), mul(t, r)
        mat, mbs, mbr, mct, mst, mtr = (m_(a, t, ma, mt_c), m_(b, s, mb, ms_c), m_(b, r, mb, mr_c),
                                        m_(c, t, mc, mt_c), m_(s, t, ms_c, mt_c), m_(t, r, mt_c, mr_c))
        bsr_eq = self.chain(
            assoc(b, s, r, mb, ms_c, mr_c),
            self.congruence(self.algebra("CM2", cm, ms_c, mr_c, G=R, x=s, y=r), lambda term: mul(b, term)),
            self.sym(assoc(b, r, s, mb, mr_c, ms_c)),
        )
        cst_eq = self.chain(
            self.congruence(self.algebra("CM2", cm, ms_c, mt_c, G=R, x=s, y=t), lambda term: mul(c, term)),
            self.sym(assoc(c, t, s, mc, mt_c, ms_c)),
        )
        self.chain(
            self.congruence(self.ring("R4", ring, mat, mbs, mr_c, x=at, y=bs, z=r), lambda term: plus(term, mul(c, st))),
            self.ring("R7", ring, m_(at, r, mat, mr_c), m_(bs, r, mbs, mr_c), m_(c, st, mc, mst),
                      x=mul(at, r), y=mul(bs, r), z=mul(c, st)),
            self.congruence(assoc(a, t, r, ma, mt_c, mr_c), lambda term: plus(term, plus(mul(bs, r), mul(c, st)))),
            self.congruence(bsr_eq, lambda term: plus(mul(a, tr), plus(term, mul(c, st)))),
            self.congruence(cst_eq, lambda term: plus(mul(a, tr), plus(mul(br, s), term))),
            self.congruence(self.sym(self.ring("R4", ring, mbr, mct, ms_c, x=br, y=ct, z=s)),
                            lambda term: plus(mul(a, tr), term)),
        )
        self.finish_field("LR11a0")

        # LR11a1: class-level associativity of Loc addition
        comm, mult, ma_, ms_, mb_, mt_, mc_, mr_ = self.begin_field("LR11a1")
        ring = self.ring("CR1", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        ms_c, mt_c, mr_c = (self.field("MS6", mult, m, x=tm) for m, tm in ((ms_, s), (mt_, t), (mr_, r)))
        n1 = self.add(R, self.multiply(R, a, t), self.multiply(R, b, s))
        d1 = self.multiply(R, s, t)
        mn1 = self.ring("R6", ring, self.algebra(7, semi, ma_, mt_c, G=R, x=a, y=t),
                        self.algebra(7, semi, mb_, ms_c, G=R, x=b, y=s),
                        x=self.multiply(R, a, t), y=self.multiply(R, b, s))
        md1 = self.field("MS4", mult, ms_, mt_, x=s, y=t)
        n2 = self.add(R, self.multiply(R, b, r), self.multiply(R, c, t))
        d2 = self.multiply(R, t, r)
        mn2 = self.ring("R6", ring, self.algebra(7, semi, mb_, mr_c, G=R, x=b, y=r),
                        self.algebra(7, semi, mc_, mt_c, G=R, x=c, y=t),
                        x=self.multiply(R, b, r), y=self.multiply(R, c, t))
        md2 = self.field("MS4", mult, mt_, mr_, x=t, y=r)
        ca, cb, cc = self.loc_cls(a, s), self.loc_cls(b, t), self.loc_cls(c, r)
        self.chain(
            self.congruence(self.field("LR9", comm, mult, ma_, ms_, mb_, mt_), lambda term: self.add(loc, term, cc)),
            self.field("LR9", comm, mult, mn1, md1, mc_, mr_, a=n1, s=d1, b=c, t=r),
            self.congruence(self.field("LR11a0", comm, mult, ma_, ms_, mb_, mt_, mc_, mr_),
                            lambda term: self.loc_cls(term, self.multiply(R, d1, r))),
            self.congruence(self.algebra(8, semi, ms_c, mt_c, mr_c, G=R, x=s, y=t, z=r),
                            lambda term: self.loc_cls(
                                self.add(R, self.multiply(R, a, d2), self.multiply(R, n2, s)), term)),
            self.sym(self.field("LR9", comm, mult, ma_, ms_, mn2, md2, a=a, s=s, b=n2, t=d2)),
            self.congruence(self.sym(self.field("LR9", comm, mult, mb_, mt_, mc_, mr_, a=b, s=t, b=c, t=r)),
                            lambda term: self.add(loc, ca, term)),
        )
        self.finish_field("LR11a1")

        # LR11a2: associativity of additive structure on Loc
        comm, mult = self.begin_field("LR11a2")
        car_eq = self.field("LR6", comm, mult)
        set_q = self.quote("QT1", self.field("LR2", comm, mult), X=pairs, R=rel)
        set_cl = self.replace(self.sym(car_eq), set_q, self.isset)
        ad2 = self.ring("AD2", set_cl, R=loc)
        mx, my, mz = (self.assume(self.member(tm, self.carrier(add_loc))) for tm in (x, y, z))
        mx0, my0, mz0 = (self.replace(ad2, m, lambda term: self.member(tm, term)) for m, tm in ((mx, x), (my, y), (mz, z)))

        def on_three(p1, p2, p3):
            (a_, s_), ca, ma_, ms_, ex = p1
            (b_, t_), cb, mb_, mt_, ey = p2
            (c_, r_), cc, mc_, mr_, ez = p3
            eq_add = self.field("LR11a1", comm, mult, ma_, ms_, mb_, mt_, mc_, mr_,
                                a=a_, s=s_, b=b_, t=t_, c=c_, r=r_)
            eq_add = self.replace(self.sym(ex), eq_add, lambda term: self.eq(
                self.add(loc, self.add(loc, term, cb), cc), self.add(loc, term, self.add(loc, cb, cc))))
            eq_add = self.replace(self.sym(ey), eq_add, lambda term: self.eq(
                self.add(loc, self.add(loc, x, term), cc), self.add(loc, x, self.add(loc, term, cc))))
            eq_add = self.replace(self.sym(ez), eq_add, lambda term: self.eq(
                self.add(loc, self.add(loc, x, y), term), self.add(loc, x, self.add(loc, y, term))))
            return self.chain(
                self.ring("AD1", set_cl, R=loc, x=self.multiply(add_loc, x, y), y=z),
                self.congruence(self.ring("AD1", set_cl, R=loc, x=x, y=y), lambda term: self.add(loc, term, z)),
                eq_add,
                self.congruence(self.sym(self.ring("AD1", set_cl, R=loc, x=y, y=z)), lambda term: self.add(loc, x, term)),
                self.sym(self.ring("AD1", set_cl, R=loc, x=x, y=self.multiply(add_loc, y, z))),
            )

        self.close_all(
            (mx, my, mz),
            self.with_loc_class(comm, mult, mx0, ("a", "s"), lambda *p1:
            self.with_loc_class(comm, mult, my0, ("b", "t"), lambda *p2:
            self.with_loc_class(comm, mult, mz0, ("c", "r"), lambda *p3: on_three(p1, p2, p3)))),
            ("x", "y", "z"),
        )
        self.finish_field("LR11a2")

        # LR11a: additive semigroup of Loc(R, S)
        comm, mult = self.begin_field("LR11a")
        car_eq = self.field("LR6", comm, mult)
        set_q = self.quote("QT1", self.field("LR2", comm, mult), X=pairs, R=rel)
        set_cl = self.replace(self.sym(car_eq), set_q, self.isset)
        ad2 = self.ring("AD2", set_cl, R=loc)
        set_al = self.replace(self.sym(ad2), set_cl, self.isset)
        qadd_map = self.quote("QO1", self.field("LR5a", comm, mult), R=rel, f=self.op("LocAdd", R, S), X=pairs)
        add_map = self.replace(self.sym(self.field("LR6a", comm, mult)), qadd_map,
                               lambda term: self.op("IsMap", term, self.square(quot), quot))
        add_map = self.replace(self.sym(car_eq), add_map,
                               lambda term: self.op("IsMap", self.op("AddOpr", loc), self.square(term), term))
        set_add_opr = self.left(self.predicate_body(self.named(16, add_map, f=self.op("AddOpr", loc),
                                                               X=self.square(car_loc), Y=car_loc)))
        opr_eq = self.algebra(2, set_cl, set_add_opr, X=car_loc, m=self.op("AddOpr", loc))
        add_map_al = self.replace(self.sym(opr_eq), add_map,
                                  lambda term: self.op("IsMap", term, self.square(car_loc), car_loc))
        add_map_al = self.replace(self.sym(ad2), add_map_al,
                                  lambda term: self.op("IsMap", self.op("Opr", add_loc), self.square(term), term))
        self.algebra(9, set_al, add_map_al, self.field("LR11a2", comm, mult), G=add_loc)
        self.finish_field("LR11a")

        # LR11b0: additive monoid + zero(Loc) = [0, e]
        comm, mult = self.begin_field("LR11b0")
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        semi = self.algebra(12, mon, G=R)
        semi_add = self.field("LR11a", comm, mult)
        set_cl = self.replace(self.sym(self.field("LR6", comm, mult)),
                              self.quote("QT1", self.field("LR2", comm, mult), X=pairs, R=rel), self.isset)
        ad2 = self.ring("AD2", set_cl, R=loc)
        z_cls = self.loc_cls(self.zero(R), self.op("unit", R))
        m0, me = self.ring("R9", ring), self.field("MS3", mult)
        me_c = self.algebra(13, mon, G=R)
        mz_in = self.replace(self.sym(ad2), self.loc_class_in(comm, mult, self.zero(R), self.op("unit", R), m0, me),
                             lambda term: self.member(z_cls, term))
        mx = self.assume(self.member(x, self.carrier(add_loc)))
        mx0 = self.replace(ad2, mx, lambda term: self.member(x, term))

        def id_at(coords, ca, ma_, ms_, ex):
            a_, s_ = coords
            ms_c = self.field("MS6", mult, ms_, x=s_)
            left_eq = self.chain(
                self.ring("AD1", set_cl, R=loc, x=z_cls, y=ca),
                self.field("LR9", comm, mult, m0, me, ma_, ms_, a=self.zero(R), s=self.op("unit", R), b=a_, t=s_),
                self.congruence(self.ring("R18", ring, ms_c, x=s_),
                                lambda term: self.loc_cls(self.add(R, term, self.multiply(R, a_, self.op("unit", R))),
                                                          self.multiply(R, self.op("unit", R), s_))),
                self.congruence(self.algebra(15, mon, ma_, G=R, x=a_),
                                lambda term: self.loc_cls(self.add(R, self.zero(R), term),
                                                          self.multiply(R, self.op("unit", R), s_))),
                self.congruence(self.ring("R11", ring, ma_, x=a_),
                                lambda term: self.loc_cls(term, self.multiply(R, self.op("unit", R), s_))),
                self.congruence(self.algebra(14, mon, ms_c, G=R, x=s_), lambda term: self.loc_cls(a_, term)),
            )
            right_eq = self.chain(
                self.ring("AD1", set_cl, R=loc, x=ca, y=z_cls),
                self.field("LR9", comm, mult, ma_, ms_, m0, me, a=a_, s=s_, b=self.zero(R), t=self.op("unit", R)),
                self.congruence(self.algebra(15, mon, ma_, G=R, x=a_),
                                lambda term: self.loc_cls(self.add(R, term, self.multiply(R, self.zero(R), s_)),
                                                          self.multiply(R, s_, self.op("unit", R)))),
                self.congruence(self.ring("R18", ring, ms_c, x=s_),
                                lambda term: self.loc_cls(self.add(R, a_, term),
                                                          self.multiply(R, s_, self.op("unit", R)))),
                self.congruence(self.ring("R10", ring, ma_, x=a_),
                                lambda term: self.loc_cls(term, self.multiply(R, s_, self.op("unit", R)))),
                self.congruence(self.algebra(15, mon, ms_c, G=R, x=s_), lambda term: self.loc_cls(a_, term)),
            )
            return self.replace(self.sym(ex), self.pair(left_eq, right_eq), lambda term: self.conj(
                self.eq(self.multiply(add_loc, z_cls, term), term),
                self.eq(self.multiply(add_loc, term, z_cls), term)))

        id_law = self.close_all((mx,), self.with_loc_class(comm, mult, mx0, ("a", "s"), id_at), ("x",))
        mon_add = self.algebra(17, semi_add, mz_in, id_law, G=add_loc, u=z_cls)
        u_eq = self.trans(self.definition("zero", loc), self.algebra(16, semi_add, mz_in, id_law, G=add_loc, u=z_cls))
        self.pair(mon_add, u_eq)
        self.finish_field("LR11b0")

        # LR11b1: [a, s] + [-a, s] = [0, e] and [-a, s] + [a, s] = [0, e]
        comm, mult, ma, ms = self.begin_field("LR11b1")
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        ms_c = self.field("MS6", mult, ms, x=s)
        na = self.negative(R, a)
        mna = self.ring("R12", ring, ma, x=a)
        m0 = self.ring("R9", ring)
        me = self.field("MS3", mult)
        ss = self.multiply(R, s, s)
        mss = self.field("MS4", mult, ms, ms, x=s, y=s)

        def zero_cls(p1, p2, mp1, mp2, sum_zero):
            return self.chain(
                self.field("LR9", comm, mult, mp1, ms, mp2, ms, a=p1, s=s, b=p2, t=s),
                self.congruence(self.sym(self.ring("R4", ring, mp1, mp2, ms_c, x=p1, y=p2, z=s)),
                                lambda term: self.loc_cls(term, ss)),
                self.congruence(sum_zero, lambda term: self.loc_cls(self.multiply(R, term, s), ss)),
                self.congruence(self.ring("R18", ring, ms_c, x=s), lambda term: self.loc_cls(term, ss)),
                self.congruence(self.sym(self.ring("R18", ring, self.field("MS6", mult, mss, x=ss), x=ss)),
                                lambda term: self.loc_cls(term, ss)),
                self.congruence(self.sym(self.algebra(14, mon, self.field("MS6", mult, mss, x=ss), G=R, x=ss)),
                                lambda term: self.loc_cls(self.multiply(R, self.zero(R), ss), term)),
                self.field("LRc0", comm, mult, m0, me, mss, a=self.zero(R), s=self.op("unit", R), u=ss),
            )

        self.pair(
            zero_cls(a, na, ma, mna, self.ring("R13", ring, ma, x=a)),
            zero_cls(na, a, mna, ma, self.ring("R14", ring, ma, x=a)),
        )
        self.finish_field("LR11b1")

        # LR11b2: commutativity of additive structure on Loc
        comm, mult = self.begin_field("LR11b2")
        ring = self.ring("CR1", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        set_cl = self.replace(self.sym(self.field("LR6", comm, mult)),
                              self.quote("QT1", self.field("LR2", comm, mult), X=pairs, R=rel), self.isset)
        ad2 = self.ring("AD2", set_cl, R=loc)
        mx = self.assume(self.member(x, self.carrier(add_loc)))
        my = self.assume(self.member(y, self.carrier(add_loc)))
        mx0 = self.replace(ad2, mx, lambda term: self.member(x, term))
        my0 = self.replace(ad2, my, lambda term: self.member(y, term))

        def comm_add(p1, p2):
            (a_, s_), ca, ma_, ms_, ex = p1
            (b_, t_), cb, mb_, mt_, ey = p2
            ms_c, mt_c = self.field("MS6", mult, ms_, x=s_), self.field("MS6", mult, mt_, x=t_)
            eq_c = self.chain(
                self.ring("AD1", set_cl, R=loc, x=ca, y=cb),
                self.field("LR9", comm, mult, ma_, ms_, mb_, mt_, a=a_, s=s_, b=b_, t=t_),
                self.congruence(self.ring("R8", ring,
                                          self.algebra(7, semi, ma_, mt_c, G=R, x=a_, y=t_),
                                          self.algebra(7, semi, mb_, ms_c, G=R, x=b_, y=s_),
                                          x=self.multiply(R, a_, t_), y=self.multiply(R, b_, s_)),
                                lambda term: self.loc_cls(term, self.multiply(R, s_, t_))),
                self.congruence(self.ring("CR2", comm, ms_c, mt_c, x=s_, y=t_),
                                lambda term: self.loc_cls(self.add(R, self.multiply(R, b_, s_), self.multiply(R, a_, t_)), term)),
                self.sym(self.field("LR9", comm, mult, mb_, mt_, ma_, ms_, a=b_, s=t_, b=a_, t=s_)),
                self.sym(self.ring("AD1", set_cl, R=loc, x=cb, y=ca)),
            )
            eq_c = self.replace(self.sym(ex), eq_c, lambda term: self.eq(self.multiply(add_loc, term, cb),
                                                                         self.multiply(add_loc, cb, term)))
            return self.replace(self.sym(ey), eq_c, lambda term: self.eq(self.multiply(add_loc, x, term),
                                                                         self.multiply(add_loc, term, x)))

        self.close_all(
            (mx, my),
            self.with_loc_class(comm, mult, mx0, ("a", "s"), lambda *p1:
            self.with_loc_class(comm, mult, my0, ("b", "t"), lambda *p2: comm_add(p1, p2))),
            ("x", "y"),
        )
        self.finish_field("LR11b2")

        # LR11b: additive abelian group
        comm, mult = self.begin_field("LR11b")
        ring = self.ring("CR1", comm)
        mon_add, z_eq = self.left(self.field("LR11b0", comm, mult)), self.right(self.field("LR11b0", comm, mult))
        u_eq = self.trans(self.sym(self.definition("zero", loc)), z_eq)
        set_cl = self.replace(self.sym(self.field("LR6", comm, mult)),
                              self.quote("QT1", self.field("LR2", comm, mult), X=pairs, R=rel), self.isset)
        ad2 = self.ring("AD2", set_cl, R=loc)

        mg = self.assume(self.member(self.atom("g"), self.carrier(add_loc)))
        mg0 = self.replace(ad2, mg, lambda term: self.member(self.atom("g"), term))

        def inv_at(coords, ca, ma_, ms_, eg):
            a_, s_ = coords
            na_ = self.negative(R, a_)
            mna_ = self.ring("R12", ring, ma_, x=a_)
            cna = self.loc_cls(na_, s_)
            mca_al = self.replace(self.sym(ad2), self.loc_class_in(comm, mult, a_, s_, ma_, ms_),
                                  lambda term: self.member(ca, term))
            mcna_al = self.replace(self.sym(ad2), self.loc_class_in(comm, mult, na_, s_, mna_, ms_),
                                   lambda term: self.member(cna, term))
            s1, s2 = self.left(self.field("LR11b1", comm, mult, ma_, ms_, a=a_, s=s_)), self.right(
                self.field("LR11b1", comm, mult, ma_, ms_, a=a_, s=s_))
            r1 = self.chain(self.ring("AD1", set_cl, R=loc, x=ca, y=cna), s1, self.sym(u_eq))
            r2 = self.chain(self.ring("AD1", set_cl, R=loc, x=cna, y=ca), s2, self.sym(u_eq))
            inv_ca = self.group(3, mca_al, mcna_al, r1, r2, S=add_loc, g=ca, h=cna)
            return self.replace(self.sym(eg), inv_ca, lambda term: self.invertible(add_loc, term))

        all_inv = self.close_all((mg,), self.with_loc_class(comm, mult, mg0, ("a", "s"), inv_at), ("g",))
        grp = self.group("invertible_intro", mon_add, all_inv, G=add_loc)
        self.abelian("AG3", grp, self.field("LR11b2", comm, mult), G=add_loc)
        self.finish_field("LR11b")

        # LR11c0a: class-level associativity of Loc multiplication
        comm, mult, ma_, ms_, mb_, mt_, mc_, mr_ = self.begin_field("LR11c0a")
        ring = self.ring("CR1", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        ms_c, mt_c, mr_c = (self.field("MS6", mult, m, x=tm) for m, tm in ((ms_, s), (mt_, t), (mr_, r)))
        mab = self.algebra(7, semi, ma_, mb_, G=R, x=a, y=b)
        mbc = self.algebra(7, semi, mb_, mc_, G=R, x=b, y=c)
        mst = self.field("MS4", mult, ms_, mt_, x=s, y=t)
        mtr = self.field("MS4", mult, mt_, mr_, x=t, y=r)
        ca, cb, cc = self.loc_cls(a, s), self.loc_cls(b, t), self.loc_cls(c, r)
        self.chain(
            self.congruence(self.field("LR10", comm, mult, ma_, ms_, mb_, mt_), lambda term: self.multiply(loc, term, cc)),
            self.field("LR10", comm, mult, mab, mst, mc_, mr_,
                       a=self.multiply(R, a, b), s=self.multiply(R, s, t), b=c, t=r),
            self.congruence(self.algebra(8, semi, ma_, mb_, mc_, G=R, x=a, y=b, z=c),
                            lambda term: self.loc_cls(term, self.multiply(R, self.multiply(R, s, t), r))),
            self.congruence(self.algebra(8, semi, ms_c, mt_c, mr_c, G=R, x=s, y=t, z=r),
                            lambda term: self.loc_cls(self.multiply(R, a, self.multiply(R, b, c)), term)),
            self.sym(self.field("LR10", comm, mult, ma_, ms_, mbc, mtr,
                                a=a, s=s, b=self.multiply(R, b, c), t=self.multiply(R, t, r))),
            self.congruence(self.sym(self.field("LR10", comm, mult, mb_, mt_, mc_, mr_, a=b, s=t, b=c, t=r)),
                            lambda term: self.multiply(loc, ca, term)),
        )
        self.finish_field("LR11c0a")

        # LR11c0: multiplicative semigroup of Loc(R, S)
        comm, mult = self.begin_field("LR11c0")
        car_eq = self.field("LR6", comm, mult)
        set_cl = self.replace(self.sym(car_eq), self.quote("QT1", self.field("LR2", comm, mult), X=pairs, R=rel), self.isset)
        qmul_map = self.quote("QO1", self.field("LR5b", comm, mult), R=rel, f=self.op("LocMul", R, S), X=pairs)
        mul_map = self.replace(self.sym(self.field("LR6b", comm, mult)), qmul_map,
                               lambda term: self.op("IsMap", term, self.square(quot), quot))
        mul_map = self.replace(self.sym(car_eq), mul_map,
                               lambda term: self.op("IsMap", self.op("Opr", loc), self.square(term), term))
        mx, my, mz = (self.assume(self.member(tm, car_loc)) for tm in (x, y, z))

        def mul_assoc(p1, p2, p3):
            (a_, s_), ca, ma_, ms_, ex = p1
            (b_, t_), cb, mb_, mt_, ey = p2
            (c_, r_), cc, mc_, mr_, ez = p3
            eq_m = self.field("LR11c0a", comm, mult, ma_, ms_, mb_, mt_, mc_, mr_,
                              a=a_, s=s_, b=b_, t=t_, c=c_, r=r_)
            eq_m = self.replace(self.sym(ex), eq_m, lambda term: self.eq(
                self.multiply(loc, self.multiply(loc, term, cb), cc), self.multiply(loc, term, self.multiply(loc, cb, cc))))
            eq_m = self.replace(self.sym(ey), eq_m, lambda term: self.eq(
                self.multiply(loc, self.multiply(loc, x, term), cc), self.multiply(loc, x, self.multiply(loc, term, cc))))
            return self.replace(self.sym(ez), eq_m, lambda term: self.eq(
                self.multiply(loc, self.multiply(loc, x, y), term), self.multiply(loc, x, self.multiply(loc, y, term))))

        law = self.close_all(
            (mx, my, mz),
            self.with_loc_class(comm, mult, mx, ("a", "s"), lambda *p1:
            self.with_loc_class(comm, mult, my, ("b", "t"), lambda *p2:
            self.with_loc_class(comm, mult, mz, ("c", "r"), lambda *p3: mul_assoc(p1, p2, p3)))),
            ("x", "y", "z"),
        )
        self.algebra(9, set_cl, mul_map, law, G=loc)
        self.finish_field("LR11c0")

        # LR11c: multiplicative monoid + unit(Loc) = [e, e]
        comm, mult = self.begin_field("LR11c")
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        semi_loc = self.field("LR11c0", comm, mult)
        e_R = self.op("unit", R)
        me_c, me_S = self.algebra(13, mon, G=R), self.field("MS3", mult)
        e_cls = self.loc_cls(e_R, e_R)
        me_cls = self.loc_class_in(comm, mult, e_R, e_R, me_c, me_S)
        mx = self.assume(self.member(x, car_loc))

        def mul_id(coords, ca, ma_, ms_, ex):
            a_, s_ = coords
            ms_c = self.field("MS6", mult, ms_, x=s_)
            left_eq = self.chain(
                self.field("LR10", comm, mult, me_c, me_S, ma_, ms_, a=e_R, s=e_R, b=a_, t=s_),
                self.congruence(self.algebra(14, mon, ma_, G=R, x=a_), lambda term: self.loc_cls(term, self.multiply(R, e_R, s_))),
                self.congruence(self.algebra(14, mon, ms_c, G=R, x=s_), lambda term: self.loc_cls(a_, term)),
            )
            right_eq = self.chain(
                self.field("LR10", comm, mult, ma_, ms_, me_c, me_S, a=a_, s=s_, b=e_R, t=e_R),
                self.congruence(self.algebra(15, mon, ma_, G=R, x=a_), lambda term: self.loc_cls(term, self.multiply(R, s_, e_R))),
                self.congruence(self.algebra(15, mon, ms_c, G=R, x=s_), lambda term: self.loc_cls(a_, term)),
            )
            return self.replace(self.sym(ex), self.pair(left_eq, right_eq), lambda term: self.conj(
                self.eq(self.multiply(loc, e_cls, term), term),
                self.eq(self.multiply(loc, term, e_cls), term)))

        id_law = self.close_all((mx,), self.with_loc_class(comm, mult, mx, ("a", "s"), mul_id), ("x",))
        self.pair(self.algebra(17, semi_loc, me_cls, id_law, G=loc, u=e_cls),
                  self.algebra(16, semi_loc, me_cls, id_law, G=loc, u=e_cls))
        self.finish_field("LR11c")

        # LR11c1: commutativity of Loc multiplication
        comm, mult = self.begin_field("LR11c1")
        mx, my = self.assume(self.member(x, car_loc)), self.assume(self.member(y, car_loc))

        def mul_comm(p1, p2):
            (a_, s_), ca, ma_, ms_, ex = p1
            (b_, t_), cb, mb_, mt_, ey = p2
            ms_c, mt_c = self.field("MS6", mult, ms_, x=s_), self.field("MS6", mult, mt_, x=t_)
            eq_c = self.chain(
                self.field("LR10", comm, mult, ma_, ms_, mb_, mt_, a=a_, s=s_, b=b_, t=t_),
                self.congruence(self.ring("CR2", comm, ma_, mb_, x=a_, y=b_),
                                lambda term: self.loc_cls(term, self.multiply(R, s_, t_))),
                self.congruence(self.ring("CR2", comm, ms_c, mt_c, x=s_, y=t_),
                                lambda term: self.loc_cls(self.multiply(R, b_, a_), term)),
                self.sym(self.field("LR10", comm, mult, mb_, mt_, ma_, ms_, a=b_, s=t_, b=a_, t=s_)),
            )
            eq_c = self.replace(self.sym(ex), eq_c, lambda term: self.eq(self.multiply(loc, term, cb),
                                                                         self.multiply(loc, cb, term)))
            return self.replace(self.sym(ey), eq_c, lambda term: self.eq(self.multiply(loc, x, term),
                                                                         self.multiply(loc, term, x)))

        self.close_all(
            (mx, my),
            self.with_loc_class(comm, mult, mx, ("a", "s"), lambda *p1:
            self.with_loc_class(comm, mult, my, ("b", "t"), lambda *p2: mul_comm(p1, p2))),
            ("x", "y"),
        )
        self.finish_field("LR11c1")

        # LR11d0: distributivity numerator/denominator calculation
        comm, mult, ma, ms, mb, mt, mc, mr = self.begin_field("LR11d0")
        ring = self.ring("CR1", comm)
        cm = self.field("CRm", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        ms_c, mt_c, mr_c = (self.field("MS6", mult, m, x=tm) for m, tm in ((ms, s), (mt, t), (mr, r)))
        mul = lambda p1, p2: self.multiply(R, p1, p2)
        plus = lambda p1, p2: self.add(R, p1, p2)
        m_ = lambda p1, p2, m1, m2: self.algebra(7, semi, m1, m2, G=R, x=p1, y=p2)
        assoc = lambda p1, p2, p3, m1, m2, m3: self.algebra(8, semi, m1, m2, m3, G=R, x=p1, y=p2, z=p3)
        cm4 = lambda p1, p2, p3, p4, m1, m2, m3, m4: self.algebra("CM4", cm, m1, m2, m3, m4, G=R, x=p1, y=p2, z=p3, w=p4)

        ab, sr, ac, st, br, ct, tr = mul(a, b), mul(s, r), mul(a, c), mul(s, t), mul(b, r), mul(c, t), mul(t, r)
        mab, msr, mac, mst, mbr, mct, mtr = (m_(a, b, ma, mb), m_(s, r, ms_c, mr_c), m_(a, c, ma, mc),
                                             m_(s, t, ms_c, mt_c), m_(b, r, mb, mr_c), m_(c, t, mc, mt_c), m_(t, r, mt_c, mr_c))

        def term_shift(b1, r1, mb1, mr1):
            return self.chain(
                assoc(a, b1, mul(s, r1), ma, mb1, m_(s, r1, ms_c, mr1)),
                self.congruence(self.chain(
                    self.sym(assoc(b1, s, r1, mb1, ms_c, mr1)),
                    self.congruence(self.algebra("CM2", cm, mb1, ms_c, G=R, x=b1, y=s), lambda term: mul(term, r1)),
                    assoc(s, b1, r1, ms_c, mb1, mr1),
                    self.algebra("CM2", cm, ms_c, m_(b1, r1, mb1, mr1), G=R, x=s, y=mul(b1, r1)),
                ), lambda term: mul(a, term)),
                self.sym(assoc(a, mul(b1, r1), s, ma, m_(b1, r1, mb1, mr1), ms_c)),
            )

        num_eq = self.chain(
            self.congruence(term_shift(b, r, mb, mr_c), lambda term: plus(term, mul(ac, st))),
            self.congruence(term_shift(c, t, mc, mt_c), lambda term: plus(mul(mul(a, br), s), term)),
            self.sym(self.ring("R4", ring, m_(a, br, ma, mbr), m_(a, ct, ma, mct), ms_c, x=mul(a, br), y=mul(a, ct), z=s)),
            self.congruence(self.sym(self.ring("R3", ring, ma, mbr, mct, x=a, y=br, z=ct)), lambda term: mul(term, s)),
        )
        den_eq = self.chain(
            assoc(s, t, sr, ms_c, mt_c, msr),
            self.congruence(self.chain(
                self.sym(assoc(t, s, r, mt_c, ms_c, mr_c)),
                self.congruence(self.algebra("CM2", cm, mt_c, ms_c, G=R, x=t, y=s), lambda term: mul(term, r)),
                assoc(s, t, r, ms_c, mt_c, mr_c),
                self.algebra("CM2", cm, ms_c, mtr, G=R, x=s, y=tr),
            ), lambda term: mul(s, term)),
            self.sym(assoc(s, tr, s, ms_c, mtr, ms_c)),
        )
        self.pair(num_eq, den_eq)
        self.finish_field("LR11d0")

        # LR11d1a: class-level left distributivity on Loc(R, S)
        comm, mult, ma_, ms_, mb_, mt_, mc_, mr_ = self.begin_field("LR11d1a")
        ring = self.ring("CR1", comm)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        ms_c, mt_c, mr_c = (self.field("MS6", mult, m, x=tm) for m, tm in ((ms_, s), (mt_, t), (mr_, r)))
        n2 = self.add(R, self.multiply(R, b, r), self.multiply(R, c, t))
        d2 = self.multiply(R, t, r)
        mn2 = self.ring("R6", ring, self.algebra(7, semi, mb_, mr_c, G=R, x=b, y=r),
                        self.algebra(7, semi, mc_, mt_c, G=R, x=c, y=t),
                        x=self.multiply(R, b, r), y=self.multiply(R, c, t))
        md2 = self.field("MS4", mult, mt_, mr_, x=t, y=r)
        mab, mac = self.algebra(7, semi, ma_, mb_, G=R, x=a, y=b), self.algebra(7, semi, ma_, mc_, G=R, x=a, y=c)
        mst, msr = self.field("MS4", mult, ms_, mt_, x=s, y=t), self.field("MS4", mult, ms_, mr_, x=s, y=r)
        an2 = self.multiply(R, a, n2)
        sd2 = self.multiply(R, s, d2)
        man2 = self.algebra(7, semi, ma_, mn2, G=R, x=a, y=n2)
        msd2 = self.field("MS4", mult, ms_, md2, x=s, y=d2)
        d0 = self.field("LR11d0", comm, mult, ma_, ms_, mb_, mt_, mc_, mr_)
        num_eq, den_eq = self.left(d0), self.right(d0)
        ca, cb, cc = self.loc_cls(a, s), self.loc_cls(b, t), self.loc_cls(c, r)
        self.chain(
            self.congruence(self.field("LR9", comm, mult, mb_, mt_, mc_, mr_, a=b, s=t, b=c, t=r),
                            lambda term: self.multiply(loc, ca, term)),
            self.field("LR10", comm, mult, ma_, ms_, mn2, md2, a=a, s=s, b=n2, t=d2),
            self.sym(self.field("LRc0", comm, mult, man2, msd2, ms_, a=an2, s=sd2, u=s)),
            self.congruence(self.sym(num_eq), lambda term: self.loc_cls(term, self.multiply(R, sd2, s))),
            self.congruence(self.sym(den_eq), lambda term: self.loc_cls(
                self.add(R, self.multiply(R, self.multiply(R, a, b), self.multiply(R, s, r)),
                         self.multiply(R, self.multiply(R, a, c), self.multiply(R, s, t))), term)),
            self.sym(self.field("LR9", comm, mult, mab, mst, mac, msr,
                                a=self.multiply(R, a, b), s=self.multiply(R, s, t),
                                b=self.multiply(R, a, c), t=self.multiply(R, s, r))),
            self.congruence(self.sym(self.field("LR10", comm, mult, ma_, ms_, mb_, mt_)),
                            lambda term: self.add(loc, term, self.loc_cls(self.multiply(R, a, c), self.multiply(R, s, r)))),
            self.congruence(self.sym(self.field("LR10", comm, mult, ma_, ms_, mc_, mr_, a=a, s=s, b=c, t=r)),
                            lambda term: self.add(loc, self.multiply(loc, ca, cb), term)),
        )
        self.finish_field("LR11d1a")

        # LR11d1: left distributivity on Loc(R, S)
        comm, mult = self.begin_field("LR11d1")
        mx, my, mz = (self.assume(self.member(tm, car_loc)) for tm in (x, y, z))

        def dist_left(p1, p2, p3):
            (a_, s_), ca, ma_, ms_, ex = p1
            (b_, t_), cb, mb_, mt_, ey = p2
            (c_, r_), cc, mc_, mr_, ez = p3
            eq_l = self.field("LR11d1a", comm, mult, ma_, ms_, mb_, mt_, mc_, mr_,
                              a=a_, s=s_, b=b_, t=t_, c=c_, r=r_)
            eq_l = self.replace(self.sym(ex), eq_l, lambda term: self.eq(
                self.multiply(loc, term, self.add(loc, cb, cc)),
                self.add(loc, self.multiply(loc, term, cb), self.multiply(loc, term, cc))))
            eq_l = self.replace(self.sym(ey), eq_l, lambda term: self.eq(
                self.multiply(loc, x, self.add(loc, term, cc)),
                self.add(loc, self.multiply(loc, x, term), self.multiply(loc, x, cc))))
            return self.replace(self.sym(ez), eq_l, lambda term: self.eq(
                self.multiply(loc, x, self.add(loc, y, term)),
                self.add(loc, self.multiply(loc, x, y), self.multiply(loc, x, term))))

        self.close_all(
            (mx, my, mz),
            self.with_loc_class(comm, mult, mx, ("a", "s"), lambda *p1:
            self.with_loc_class(comm, mult, my, ("b", "t"), lambda *p2:
            self.with_loc_class(comm, mult, mz, ("c", "r"), lambda *p3: dist_left(p1, p2, p3)))),
            ("x", "y", "z"),
        )
        self.finish_field("LR11d1")

        # LR11d: left and right distributivity on Loc(R, S)
        comm, mult = self.begin_field("LR11d")
        left_law = self.field("LR11d1", comm, mult)
        mul_comm = self.field("LR11c1", comm, mult)
        add_grp = self.abelian("AG1", self.field("LR11b", comm, mult), G=add_loc)
        add_semi = self.algebra(12, self.group(16, add_grp, G=add_loc), G=add_loc)
        set_cl = self.replace(self.sym(self.field("LR6", comm, mult)),
                              self.quote("QT1", self.field("LR2", comm, mult), X=pairs, R=rel), self.isset)
        ad2 = self.ring("AD2", set_cl, R=loc)
        mx2, my2, mz2 = (self.assume(self.member(tm, car_loc)) for tm in (x, y, z))
        left_inst = self.apply(self.uis(left_law, x, y, z), mx2, my2, mz2)
        mxy_al = self.algebra(7, add_semi,
                              self.replace(self.sym(ad2), mx2, lambda term: self.member(x, term)),
                              self.replace(self.sym(ad2), my2, lambda term: self.member(y, term)),
                              G=add_loc, x=x, y=y)
        mxy = self.replace(self.ring("AD1", set_cl, R=loc, x=x, y=y),
                           self.replace(ad2, mxy_al, lambda term: self.member(self.multiply(add_loc, x, y), term)),
                           lambda term: self.member(term, car_loc))
        right_inst = self.chain(
            self.apply(self.uis(mul_comm, self.add(loc, x, y), z), mxy, mz2),
            self.apply(self.uis(left_law, z, x, y), mz2, mx2, my2),
            self.congruence(self.apply(self.uis(mul_comm, z, x), mz2, mx2),
                            lambda term: self.add(loc, term, self.multiply(loc, z, y))),
            self.congruence(self.apply(self.uis(mul_comm, z, y), mz2, my2),
                            lambda term: self.add(loc, self.multiply(loc, x, z), term)),
        )
        self.close_all((mx2, my2, mz2), self.pair(left_inst, right_inst), ("x", "y", "z"))
        self.finish_field("LR11d")

        # LR11: IsCommRing(Loc(R, S))
        comm, mult = self.begin_field("LR11")
        is_ring = self.ring("R5", self.field("LR11b", comm, mult),
                            self.left(self.field("LR11c", comm, mult)),
                            self.field("LR11d", comm, mult), R=loc)
        self.ring("CR3", is_ring, self.field("LR11c1", comm, mult), R=loc)
        self.finish_field("LR11")

        # LR12a, LR12b, LR12c
        comm, mult = self.begin_field("LR12a")
        self.right(self.field("LR11b0", comm, mult))
        self.finish_field("LR12a")

        comm, mult = self.begin_field("LR12b")
        self.right(self.field("LR11c", comm, mult))
        self.finish_field("LR12b")

        comm, mult, ma, ms = self.begin_field("LR12c")
        ring = self.ring("CR1", comm)
        ring_loc = self.ring("CR1", self.field("LR11", comm, mult), R=loc)
        na = self.negative(R, a)
        mna = self.ring("R12", ring, ma, x=a)
        mca = self.loc_class_in(comm, mult, a, s, ma, ms)
        mcna = self.loc_class_in(comm, mult, na, s, mna, ms)
        sum0 = self.trans(self.left(self.field("LR11b1", comm, mult, ma, ms)), self.sym(self.field("LR12a", comm, mult)))
        self.ring("R16", ring_loc, mca, mcna, sum0, R=loc, x=self.loc_cls(a, s), y=self.loc_cls(na, s))
        self.finish_field("LR12c")

        # LR13: zero(Loc) = unit(Loc) ↔ zero(R) ∈ S
        comm, mult = self.begin_field("LR13")
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        m0, me_c, me_S = self.ring("R9", ring), self.algebra(13, mon, G=R), self.field("MS3", mult)
        z_eq, u_eq = self.field("LR12a", comm, mult), self.field("LR12b", comm, mult)
        lr8 = self.field("LR8", comm, mult, m0, me_S, me_c, me_S,
                         a=self.zero(R), s=self.op("unit", R), b=self.op("unit", R), t=self.op("unit", R))

        def fwd_13(eq_zu):
            wit = self.iff_out(lr8, self.chain(self.sym(z_eq), eq_zu, u_eq))

            def use_u(g_):
                mu_, eq_u = self.left(g_), self.right(g_)
                mu_c = self.field("MS6", mult, mu_, x=u)
                eq_0_u = self.chain(
                    self.sym(self.ring("R18", ring, mu_c, x=u)),
                    self.congruence(self.sym(self.ring("R18", ring, me_c, x=self.op("unit", R))),
                                    lambda term: self.multiply(R, term, u)),
                    eq_u,
                    self.congruence(self.algebra(15, mon, me_c, G=R, x=self.op("unit", R)),
                                    lambda term: self.multiply(R, term, u)),
                    self.algebra(14, mon, mu_c, G=R, x=u),
                )
                return self.replace(self.sym(eq_0_u), mu_, lambda term: self.member(term, S))

            return self.using_witness(wit, "u", use_u)

        def bwd_13(m0_S):
            _, ex_u = self.parts(self.tokens(lr8))
            eq_0 = self.chain(
                self.congruence(self.ring("R18", ring, me_c, x=self.op("unit", R)),
                                lambda term: self.multiply(R, term, self.zero(R))),
                self.ring("R18", ring, m0, x=self.zero(R)),
                self.sym(self.ring("R19", ring, self.algebra(7, self.algebra(12, mon, G=R), me_c, me_c, G=R,
                                                             x=self.op("unit", R), y=self.op("unit", R)),
                                   x=self.multiply(R, self.op("unit", R), self.op("unit", R)))),
            )
            cls_eq = self.iff_out(lr8, self.ei(self.pair(m0_S, eq_0), "u", self.opened(ex_u, "u"), self.zero(R)), True)
            return self.chain(z_eq, cls_eq, self.sym(u_eq))

        self.iff_in(self.by_assumption(self.eq(self.zero(loc), self.op("unit", loc)), fwd_13),
                    self.by_assumption(self.member(self.zero(R), S), bwd_13))
        self.finish_field("LR13")

    # ------------------------------------------------------------------
    # Section E6: LocMap (LR14a..LR19)
    # ------------------------------------------------------------------
    def seed_loc_map(self):
        R, S, a, c, q, s, u, x, y = map(self.atom, ("R", "S", "a", "c", "q", "s", "u", "x", "y"))
        car = self.carrier(R)
        loc = self.loc_ring()
        car_loc = self.carrier(loc)
        lmap = self.loc_map()
        e_R = self.op("unit", R)
        graph = self.parse(LOC_MAP_GRAPH)

        # LR14a: graph rewrite
        comm, mult = self.begin_field("LR14a")
        me_S = self.field("MS3", mult)
        defn = self.definition("LocMap", R, S)
        direct = self.definition_predicate(defn, "q")
        bound = self.opened(graph, "q")

        def fwd_m(fact):
            def ins(w):
                mx, q_eq = self.left(w), self.right(w)
                at_x = self.loc_cls(x, e_R)
                m_at = self.loc_class_in(comm, mult, x, e_R, mx, me_S)
                return self.nested_witness(bound, (("i", x), ("j", at_x)),
                                           self.conjoin(mx, m_at, self.refl(at_x), q_eq))
            return self.using_witness(fact, "x", ins)

        def bwd_m(fact):
            def ext(w):
                mx, _, y_eq, q_eq = self.unpack(w, 3)
                q_eq2 = self.replace(y_eq, q_eq, lambda term: self.eq(q, self.ordered(x, term)))
                return self.ei(self.pair(mx, q_eq2), "x", self.opened(direct, "x"), x)
            return self.witness_many(fact, ("x", "y"), ext)

        both = self.iff_in(self.by_assumption(direct, fwd_m), self.by_assumption(bound, bwd_m))
        eq_comp = self.mp(self.ax("ZF内包項外延性公理図式",
                                  {"φ¹": (direct, ("q",)), "ψ¹": (bound, ("q",))}), self.gen(both, "q"))
        self.trans(defn, eq_comp)
        self.finish_field("LR14a")

        # LR14b & LR14
        for key in ("LR14b", "LR14"):
            comm, mult, *extra = self.begin_field(key)
            ring = self.ring("CR1", comm)
            set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
            set_loc = self.algebra(5, self.field("LR11c0", comm, mult), G=loc)
            me_S = self.field("MS3", mult)
            at = lambda term: self.loc_cls(term, e_R)
            belongs = lambda mx_: self.loc_class_in(comm, mult, x, e_R, mx_, me_S)
            total = self.unique_graph_value(car, car_loc, at, belongs)
            cond = self.eq(y, at(c))
            gr_eq = self.field("LR14a", comm, mult)
            if key == "LR14b":
                mp1 = self.condition_map("MP1", cond, car, car_loc, set_car, set_loc, total)
                self.replace(self.sym(gr_eq), mp1, lambda term: self.op("IsMap", term, car, car_loc))
            else:
                mx, = extra
                mp2 = self.condition_map("MP2", cond, car, car_loc, set_car, set_loc, total,
                                         mx, belongs(mx), self.refl(at(x)), x=x, y=at(x))
                self.replace(self.sym(gr_eq), mp2, lambda term: self.eq(self.ev(term, x), at(x)))
            self.finish_field(key)

        # LR15: IsRingHom(LocMap(R, S), R, Loc(R, S))
        comm, mult = self.begin_field("LR15")
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        semi = self.algebra(12, mon, G=R)
        me_c, me_S = self.algebra(13, mon, G=R), self.field("MS3", mult)
        map_ = self.field("LR14b", comm, mult)
        u_pres = self.trans(self.field("LR14", comm, mult, me_c, x=e_R), self.sym(self.field("LR12b", comm, mult)))
        mx, my = self.assume(self.member(x, car)), self.assume(self.member(y, car))
        mxy_a = self.ring("R6", ring, mx, my)
        mxy_m = self.algebra(7, semi, mx, my, G=R)
        add_eq = self.chain(
            self.field("LR14", comm, mult, mxy_a, x=self.add(R, x, y)),
            self.congruence(self.sym(self.algebra(15, mon, mx, G=R)),
                            lambda term: self.loc_cls(self.add(R, term, y), e_R)),
            self.congruence(self.sym(self.algebra(15, mon, my, G=R, x=y)),
                            lambda term: self.loc_cls(self.add(R, self.multiply(R, x, e_R), term), e_R)),
            self.congruence(self.sym(self.algebra(15, mon, me_c, G=R, x=e_R)),
                            lambda term: self.loc_cls(self.add(R, self.multiply(R, x, e_R), self.multiply(R, y, e_R)), term)),
            self.sym(self.field("LR9", comm, mult, mx, me_S, my, me_S, a=x, s=e_R, b=y, t=e_R)),
            self.congruence(self.sym(self.field("LR14", comm, mult, mx)), lambda term: self.add(loc, term, self.loc_cls(y, e_R))),
            self.congruence(self.sym(self.field("LR14", comm, mult, my, x=y)), lambda term: self.add(loc, self.ev(lmap, x), term)),
        )
        mul_eq = self.chain(
            self.field("LR14", comm, mult, mxy_m, x=self.multiply(R, x, y)),
            self.congruence(self.sym(self.algebra(15, mon, me_c, G=R, x=e_R)),
                            lambda term: self.loc_cls(self.multiply(R, x, y), term)),
            self.sym(self.field("LR10", comm, mult, mx, me_S, my, me_S, a=x, s=e_R, b=y, t=e_R)),
            self.congruence(self.sym(self.field("LR14", comm, mult, mx)), lambda term: self.multiply(loc, term, self.loc_cls(y, e_R))),
            self.congruence(self.sym(self.field("LR14", comm, mult, my, x=y)), lambda term: self.multiply(loc, self.ev(lmap, x), term)),
        )
        self.ring("RH5", map_, u_pres, self.close_all((mx, my), add_eq, ("x", "y")),
                  self.close_all((mx, my), mul_eq, ("x", "y")), f=lmap, S=loc)
        self.finish_field("LR15")

        # LR16a, LR16b: ev(LocMap, s) is invertible with inverse [e, s]
        for key in ("LR16a", "LR16b"):
            comm, mult, ms = self.begin_field(key)
            ring = self.ring("CR1", comm)
            mon = self.ring("R2", ring)
            ms_c = self.field("MS6", mult, ms, x=s)
            me_c, me_S = self.algebra(13, mon, G=R), self.field("MS3", mult)
            mon_loc = self.left(self.field("LR11c", comm, mult))
            ev_s = self.ev(lmap, s)
            ev_s_eq = self.field("LR14", comm, mult, ms_c, x=s)
            m_evs = self.ring("RH6", self.field("LR15", comm, mult), ms_c, f=lmap, S=loc, x=s)
            inv_cls = self.loc_cls(e_R, s)
            m_inv = self.loc_class_in(comm, mult, e_R, s, me_c, ms)
            right_eq = self.chain(
                self.congruence(ev_s_eq, lambda term: self.multiply(loc, term, inv_cls)),
                self.field("LR10", comm, mult, ms_c, me_S, me_c, ms, a=s, s=e_R, b=e_R, t=s),
                self.congruence(self.algebra(15, mon, ms_c, G=R, x=s),
                                lambda term: self.loc_cls(term, self.multiply(R, e_R, s))),
                self.congruence(self.sym(self.algebra(14, mon, ms_c, G=R, x=s)),
                                lambda term: self.loc_cls(term, self.multiply(R, e_R, s))),
                self.field("LRc0", comm, mult, me_c, me_S, ms, a=e_R, s=e_R, u=s),
                self.sym(self.field("LR12b", comm, mult)),
            )
            left_eq = self.trans(self.ring("CR2", self.field("LR11", comm, mult), m_inv, m_evs, R=loc, x=inv_cls, y=ev_s),
                                 right_eq)
            if key == "LR16a":
                self.group(3, m_evs, m_inv, right_eq, left_eq, S=loc, g=ev_s, h=inv_cls)
            else:
                self.group(5, mon_loc, m_evs, m_inv, right_eq, left_eq, S=loc, g=ev_s, h=inv_cls)
            self.finish_field(key)

        # LR17: [a, s] = ev(LocMap, a) · inv(Loc, ev(LocMap, s))
        comm, mult, ma, ms = self.begin_field("LR17")
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        ms_c = self.field("MS6", mult, ms, x=s)
        me_c, me_S = self.algebra(13, mon, G=R), self.field("MS3", mult)
        self.sym(self.chain(
            self.congruence(self.field("LR14", comm, mult, ma, x=a),
                            lambda term: self.multiply(loc, term, self.inverse(loc, self.ev(lmap, s)))),
            self.congruence(self.field("LR16b", comm, mult, ms),
                            lambda term: self.multiply(loc, self.loc_cls(a, e_R), term)),
            self.field("LR10", comm, mult, ma, me_S, me_c, ms, a=a, s=e_R, b=e_R, t=s),
            self.congruence(self.algebra(15, mon, ma, G=R, x=a),
                            lambda term: self.loc_cls(term, self.multiply(R, e_R, s))),
            self.congruence(self.algebra(14, mon, ms_c, G=R, x=s), lambda term: self.loc_cls(a, term)),
        ))
        self.finish_field("LR17")

        # LR18: injectivity of LocMap ↔ no S-torsion
        comm, mult = self.begin_field("LR18")
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        me_c, me_S, m0 = self.algebra(13, mon, G=R), self.field("MS3", mult), self.ring("R9", ring)
        inj_form, cond_form = self.parts(self.parse(STATEMENTS["LR18"][2]))

        def fwd_18(is_inj):
            mx = self.assume(self.member(x, car))
            ms = self.assume(self.member(s, S))
            xs0 = self.assume(self.eq(self.multiply(R, x, s), self.zero(R)))
            ms_c = self.field("MS6", mult, ms, x=s)
            lr8 = self.field("LR8", comm, mult, mx, me_S, m0, me_S, a=x, s=e_R, b=self.zero(R), t=e_R)
            _, ex_u = self.parts(self.tokens(lr8))
            eq_wit = self.chain(
                self.congruence(self.algebra(15, mon, mx, G=R), lambda term: self.multiply(R, term, s)),
                xs0,
                self.sym(self.ring("R18", ring, ms_c, x=s)),
                self.congruence(self.sym(self.ring("R18", ring, me_c, x=e_R)), lambda term: self.multiply(R, term, s)),
            )
            cls_eq = self.iff_out(lr8, self.ei(self.pair(ms, eq_wit), "u", self.opened(ex_u, "u"), s), True)
            ev_eq = self.chain(self.field("LR14", comm, mult, mx), cls_eq,
                               self.sym(self.field("LR14", comm, mult, m0, x=self.zero(R))))
            return self.close_all((mx, ms, xs0),
                                  self.quote("IJ2", is_inj, mx, m0, ev_eq, f=lmap, X=car, Y=car_loc, x=x, y=self.zero(R)),
                                  ("x", "s"))

        def bwd_18(no_torsion):
            mx, my = self.assume(self.member(x, car)), self.assume(self.member(y, car))
            ev_eq = self.assume(self.eq(self.ev(lmap, x), self.ev(lmap, y)))
            cls_eq = self.chain(self.sym(self.field("LR14", comm, mult, mx)), ev_eq,
                                self.field("LR14", comm, mult, my, x=y))
            wit = self.iff_out(self.field("LR8", comm, mult, mx, me_S, my, me_S, a=x, s=e_R, b=y, t=e_R), cls_eq)

            def use_u(g_):
                mu_, eq_u = self.left(g_), self.right(g_)
                mu_c = self.field("MS6", mult, mu_, x=u)
                ny = self.negative(R, y)
                mny = self.ring("R12", ring, my, x=y)
                diff = self.add(R, x, ny)
                mdiff = self.ring("R6", ring, mx, mny, x=x, y=ny)
                xu_yu = self.chain(
                    self.congruence(self.sym(self.algebra(15, mon, mx, G=R)), lambda term: self.multiply(R, term, u)),
                    eq_u,
                    self.congruence(self.algebra(15, mon, my, G=R, x=y), lambda term: self.multiply(R, term, u)),
                )
                diff_u0 = self.chain(
                    self.ring("R4", ring, mx, mny, mu_c, x=x, y=ny, z=u),
                    self.congruence(self.ring("R20", ring, my, mu_c, x=y, y=u),
                                    lambda term: self.add(R, self.multiply(R, x, u), term)),
                    self.congruence(xu_yu, lambda term: self.add(R, term, self.negative(R, self.multiply(R, y, u)))),
                    self.ring("R13", ring, self.algebra(7, self.algebra(12, mon, G=R), my, mu_c, G=R, x=y, y=u),
                              x=self.multiply(R, y, u)),
                )
                diff0 = self.apply(self.uis(no_torsion, diff, u), mdiff, mu_, diff_u0)
                return self.ring("R15", ring, mx, my, mny, self.trans(diff0, self.sym(self.ring("R13", ring, my, x=y))), z=ny)

            return self.quote("IJ3", self.field("LR14b", comm, mult),
                              self.close_all((mx, my, ev_eq), self.using_witness(wit, "u", use_u), ("x", "y")),
                              f=lmap, X=car, Y=car_loc)

        self.iff_in(self.by_assumption(inj_form, fwd_18), self.by_assumption(cond_form, bwd_18))
        self.finish_field("LR18")

        # LR19: integral domain with 0 ∉ S → LocMap injective
        dom, mult, not_0 = self.begin_field("LR19")
        comm = self.field("DM1", dom)
        mx = self.assume(self.member(x, car))
        ms = self.assume(self.member(s, S))
        xs0 = self.assume(self.eq(self.multiply(R, x, s), self.zero(R)))
        ms_c = self.field("MS6", mult, ms, x=s)
        disj = self.field("DM3", dom, mx, ms_c, xs0, y=s)

        def if_s0(s_eq_0):
            return self.exfalso(self.not_out(not_0, self.replace(s_eq_0, ms, lambda term: self.member(term, S))),
                                self.eq(x, self.zero(R)))

        x0 = self.cases(disj, self.by_assumption(self.eq(x, self.zero(R)), lambda h: h),
                        self.by_assumption(self.eq(s, self.zero(R)), if_s0))
        self.iff_out(self.field("LR18", comm, mult), self.close_all((mx, ms, xs0), x0, ("x", "s")), True)
        self.finish_field("LR19")

    # ------------------------------------------------------------------
    # Section E7: Universal property (LRu0..LR21)
    # ------------------------------------------------------------------
    def seed_loc_universal(self):
        R, S, T, f, g, h, a, b, c, d, s, t, u, x, y = map(
            self.atom, ("R", "S", "T", "f", "g", "h", "a", "b", "c", "d", "s", "t", "u", "x", "y"),
        )
        car = self.carrier(R)
        pairs = self.loc_pairs()
        rel = self.loc_rel()
        loc = self.loc_ring()
        car_loc = self.carrier(loc)
        lmap = self.loc_map()
        car_T = self.carrier(T)
        graph = self.parse(LOC_DESC_GRAPH)
        cond_cy = self.parse(loc_desc_value("c", "y"))

        def quot_val(a_, s_):
            return self.multiply(T, self.ev(f, a_), self.inverse(T, self.ev(f, s_)))

        def quot_in(ring_T, hom, inv_S, a_, s_, ma_, ms_):
            mon_T = self.ring("R2", ring_T, R=T)
            semi_T = self.algebra(12, mon_T, G=T)
            mfa = self.ring("RH6", hom, ma_, S=T, x=a_)
            inv_fs = self.mp(self.ui(inv_S, s_), ms_)
            mifs = self.group(7, mon_T, inv_fs, S=T, g=self.ev(f, s_))
            return self.algebra(7, semi_T, mfa, mifs, G=T, x=self.ev(f, a_), y=self.inverse(T, self.ev(f, s_)))

        def img_comm(comm, hom, mult, a_, b_, ma_, mb_):
            return self.chain(
                self.sym(self.ring("RH4", hom, ma_, mb_, S=T, x=a_, y=b_)),
                self.congruence(self.ring("CR2", comm, ma_, mb_, x=a_, y=b_), lambda term: self.ev(f, term)),
                self.ring("RH4", hom, mb_, ma_, S=T, x=b_, y=a_),
            )

        # LRu0: unique existence of descent map values
        comm, mult, ring_T, hom, inv_S = self.begin_field("LRu0")
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        set_S = self.field("MS1", mult)
        mx = self.assume(self.member(x, pairs))

        def on_pair(coords, pair, ma_, ms_, ex):
            a_, s_ = coords
            out = quot_val(a_, s_)
            out_in = quot_in(ring_T, hom, inv_S, a_, s_, ma_, ms_)

            def prop_y(result):
                p = self.parse(loc_desc_value("x", "y"))
                return self.ps.compute_substituted_tokens(self.fid(p), self.sigma(terms={"y": result}))

            holds = self.nested_witness(prop_y(out), (("i", a_), ("j", s_)),
                                        self.conjoin(ma_, ms_, ex, self.refl(out)))
            cond_u = self.conj(self.member(y, car_T), prop_y(y))
            guard = self.assume(cond_u)

            def uniq_y(w):
                mb_, mt_, x_eq_w, y_eq_w = self.unpack(w, 3)
                eqs = self.equal_coordinates(b, t, a_, s_, tuple(map(self.set_member, (mb_, mt_, ma_, ms_))),
                                             self.trans(self.sym(x_eq_w), ex))
                res = self.replace(self.left(eqs), y_eq_w, lambda term: self.eq(y, quot_val(term, t)))
                return self.replace(self.right(eqs), res, lambda term: self.eq(y, quot_val(a_, term)))

            eq_y_out = self.witness_many(self.right(guard), ("b", "t"), uniq_y)
            return self.cite("一意存在:導入", props={"φ¹": (cond_u, ("y",))}, terms={"t": out},
                             args=(self.pair(out_in, holds), self.close_all((guard,), eq_y_out, ("y",))))

        self.close_all((mx,), self.loc_components(set_car, set_S, mx, ("a", "s"), on_pair), ("x",))
        self.finish_field("LRu0")

        # LRu1, LRu2: IsMap and ev of LOC_DESC_GRAPH
        comm, mult, ring_T, hom, inv_S = self.begin_field("LRu1")
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        set_S = self.field("MS1", mult)
        set_pairs = self.named(9, set_car, set_S, X=car, Y=S)
        set_T = self.algebra(5, self.algebra(12, self.ring("R2", ring_T, R=T), G=T), G=T)
        total = self.field("LRu0", comm, mult, ring_T, hom, inv_S)
        self.condition_map("MP1", cond_cy, pairs, car_T, set_pairs, set_T, total)
        self.finish_field("LRu1")

        comm, mult, ring_T, hom, inv_S, ma, ms = self.begin_field("LRu2")
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        set_S = self.field("MS1", mult)
        set_pairs = self.named(9, set_car, set_S, X=car, Y=S)
        set_T = self.algebra(5, self.algebra(12, self.ring("R2", ring_T, R=T), G=T), G=T)
        total = self.field("LRu0", comm, mult, ring_T, hom, inv_S)
        inp = self.ordered(a, s)
        inp_in = self.loc_pair_in(set_car, set_S, a, s, ma, ms)
        out = quot_val(a, s)
        out_in = quot_in(ring_T, hom, inv_S, a, s, ma, ms)
        tested = self.ps.compute_substituted_tokens(self.fid(cond_cy), self.sigma(terms={"c": inp, "y": out}))
        wit = self.nested_witness(tested, (("i", a), ("j", s)), self.conjoin(ma, ms, self.refl(inp), self.refl(out)))
        self.condition_map("MP2", cond_cy, pairs, car_T, set_pairs, set_T, total, inp_in, out_in, wit, x=inp, y=out)
        self.finish_field("LRu2")

        # LRu3: invariance on related pairs (general IsRing(T)!)
        comm, mult, ring_T, hom, inv_S, ma, ms, mb, mt, related = self.begin_field("LRu3")
        ring = self.ring("CR1", comm)
        semi_R = self.algebra(12, self.ring("R2", ring), G=R)
        set_car = self.algebra(5, semi_R, G=R)
        set_S = self.field("MS1", mult)
        mon_T = self.ring("R2", ring_T, R=T)
        semi_T = self.algebra(12, mon_T, G=T)
        ms_c, mt_c = self.field("MS6", mult, ms, x=s), self.field("MS6", mult, mt, x=t)
        fa, fs, fb, ft = (self.ev(f, tm) for tm in (a, s, b, t))
        mfa, mfs, mfb, mft = (self.ring("RH6", hom, m, S=T, x=tm) for m, tm in ((ma, a), (ms_c, s), (mb, b), (mt_c, t)))
        inv_fs = self.mp(self.ui(inv_S, s), ms)
        inv_ft = self.mp(self.ui(inv_S, t), mt)
        ifs, ift = self.inverse(T, fs), self.inverse(T, ft)
        mifs, mift = self.group(7, mon_T, inv_fs, S=T, g=fs), self.group(7, mon_T, inv_ft, S=T, g=ft)
        wit = self.iff_out(self.field("LR1", set_car, set_S, ma, ms, mb, mt), related)

        def uncross(g_):
            mu_, eq_u = self.left(g_), self.right(g_)
            mu_c = self.field("MS6", mult, mu_, x=u)
            inv_fu = self.mp(self.ui(inv_S, u), mu_)
            fu = self.ev(f, u)
            at, bs = self.multiply(R, a, t), self.multiply(R, b, s)
            mat, mbs = self.algebra(7, semi_R, ma, mt_c, G=R, x=a, y=t), self.algebra(7, semi_R, mb, ms_c, G=R, x=b, y=s)
            eq_T = self.chain(
                self.congruence(self.sym(self.ring("RH4", hom, ma, mt_c, S=T, x=a, y=t)), lambda term: self.multiply(T, term, fu)),
                self.sym(self.ring("RH4", hom, mat, mu_c, S=T, x=at, y=u)),
                self.congruence(eq_u, lambda term: self.ev(f, term)),
                self.ring("RH4", hom, mbs, mu_c, S=T, x=bs, y=u),
                self.congruence(self.ring("RH4", hom, mb, ms_c, S=T, x=b, y=s), lambda term: self.multiply(T, term, fu)),
            )
            return self.field("MC3", mon_T, self.algebra(7, semi_T, mfa, mft, G=T, x=fa, y=ft),
                              self.algebra(7, semi_T, mfb, mfs, G=T, x=fb, y=fs), inv_fu, eq_T,
                              x=self.multiply(T, fa, ft), y=self.multiply(T, fb, fs), z=fu)

        cross = self.using_witness(wit, "u", uncross)
        # fs⁻¹ · ft = ft · fs⁻¹ via MC1
        c_ft_ifs = self.sym(self.field("MC1", mon_T, mft, inv_fs, img_comm(comm, hom, mult, t, s, mt_c, ms_c), x=ft, y=fs))
        lhs, rhs = quot_val(a, s), quot_val(b, t)
        mlhs, mrhs = self.algebra(7, semi_T, mfa, mifs, G=T, x=fa, y=ifs), self.algebra(7, semi_T, mfb, mift, G=T, x=fb, y=ift)
        eq_ft = self.chain(
            self.algebra(8, semi_T, mfa, mifs, mft, G=T, x=fa, y=ifs, z=ft),
            self.congruence(c_ft_ifs, lambda term: self.multiply(T, fa, term)),
            self.sym(self.algebra(8, semi_T, mfa, mft, mifs, G=T, x=fa, y=ft, z=ifs)),
            self.congruence(cross, lambda term: self.multiply(T, term, ifs)),
            self.algebra(8, semi_T, mfb, mfs, mifs, G=T, x=fb, y=fs, z=ifs),
            self.congruence(self.group(8, mon_T, inv_fs, S=T, g=fs), lambda term: self.multiply(T, fb, term)),
            self.algebra(15, mon_T, mfb, G=T, x=fb),
            self.sym(self.algebra(15, mon_T, mfb, G=T, x=fb)),
            self.congruence(self.sym(self.group(9, mon_T, inv_ft, S=T, g=ft)), lambda term: self.multiply(T, fb, term)),
            self.sym(self.algebra(8, semi_T, mfb, mift, mft, G=T, x=fb, y=ift, z=ft)),
        )
        self.field("MC3", mon_T, mlhs, mrhs, inv_ft, eq_ft, x=lhs, y=rhs, z=ft)
        self.finish_field("LRu3")

        # LRu4: compatibility of LOC_DESC_GRAPH with LocRel
        comm, mult, ring_T, hom, inv_S = self.begin_field("LRu4")
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        set_S = self.field("MS1", mult)
        mx, my = self.assume(self.member(x, pairs)), self.assume(self.member(y, pairs))
        rxy = self.assume(self.member(self.ordered(x, y), rel))

        def compat(p1, p2):
            (a_, s_), q1, ma_, ms_, ex = p1
            (b_, t_), q2, mb_, mt_, ey = p2
            rel_p = self.replace(ey, self.replace(ex, rxy, lambda term: self.member(self.ordered(term, y), rel)),
                                 lambda term: self.member(self.ordered(q1, term), rel))
            eq_v = self.chain(
                self.field("LRu2", comm, mult, ring_T, hom, inv_S, ma_, ms_, a=a_, s=s_),
                self.field("LRu3", comm, mult, ring_T, hom, inv_S, ma_, ms_, mb_, mt_, rel_p, a=a_, s=s_, b=b_, t=t_),
                self.sym(self.field("LRu2", comm, mult, ring_T, hom, inv_S, mb_, mt_, a=b_, s=t_)),
            )
            eq_v = self.replace(self.sym(ex), eq_v, lambda term: self.eq(self.ev(graph, term), self.ev(graph, q2)))
            return self.replace(self.sym(ey), eq_v, lambda term: self.eq(self.ev(graph, x), self.ev(graph, term)))

        body = self.loc_components(set_car, set_S, mx, ("a", "s"), lambda *p1:
               self.loc_components(set_car, set_S, my, ("b", "t"), lambda *p2: compat(p1, p2)))
        self.close_all((mx, my, rxy), body, ("x", "y"))
        self.finish_field("LRu4")

        # LRu5a: additive homomorphism calculation for descent map
        comm, mult, ring_T, hom, inv_S, ma, ms, mb, mt = self.begin_field("LRu5a")
        ring = self.ring("CR1", comm)
        semi_R = self.algebra(12, self.ring("R2", ring), G=R)
        mon_T = self.ring("R2", ring_T, R=T)
        semi_T = self.algebra(12, mon_T, G=T)
        ms_c, mt_c = self.field("MS6", mult, ms, x=s), self.field("MS6", mult, mt, x=t)
        fa, fs, fb, ft = (self.ev(f, tm) for tm in (a, s, b, t))
        mfa, mfs, mfb, mft = (self.ring("RH6", hom, m, S=T, x=tm) for m, tm in ((ma, a), (ms_c, s), (mb, b), (mt_c, t)))
        inv_fs, inv_ft = self.mp(self.ui(inv_S, s), ms), self.mp(self.ui(inv_S, t), mt)
        ifs, ift = self.inverse(T, fs), self.inverse(T, ft)
        mifs, mift = self.group(7, mon_T, inv_fs, S=T, g=fs), self.group(7, mon_T, inv_ft, S=T, g=ft)
        mulT = lambda p1, p2: self.multiply(T, p1, p2)
        mT = lambda p1, p2, m1, m2: self.algebra(7, semi_T, m1, m2, G=T, x=p1, y=p2)
        aT = lambda p1, p2, p3, m1, m2, m3: self.algebra(8, semi_T, m1, m2, m3, G=T, x=p1, y=p2, z=p3)
        mat, mbs = self.algebra(7, semi_R, ma, mt_c, G=R, x=a, y=t), self.algebra(7, semi_R, mb, ms_c, G=R, x=b, y=s)
        inv_st_1 = self.chain(
            self.congruence(self.ring("RH4", hom, ms_c, mt_c, S=T, x=s, y=t), lambda term: self.inverse(T, term)),
            self.group(15, mon_T, inv_fs, inv_ft, S=T, g=fs, h=ft),
        )
        inv_st_2 = self.chain(
            self.congruence(self.ring("RH4", hom, ms_c, mt_c, S=T, x=s, y=t), lambda term: self.inverse(T, term)),
            self.field("MC2", mon_T, inv_fs, inv_ft, img_comm(comm, hom, mult, s, t, ms_c, mt_c), x=fs, y=ft),
        )
        # First summand: (fa·ft)·(ft⁻¹·fs⁻¹) = fa·fs⁻¹
        sum1 = self.chain(
            self.sym(aT(mulT(fa, ft), ift, ifs, mT(fa, ft, mfa, mft), mift, mifs)),
            self.congruence(aT(fa, ft, ift, mfa, mft, mift), lambda term: mulT(term, ifs)),
            self.congruence(self.group(8, mon_T, inv_ft, S=T, g=ft), lambda term: mulT(mulT(fa, term), ifs)),
            self.congruence(self.algebra(15, mon_T, mfa, G=T, x=fa), lambda term: mulT(term, ifs)),
        )
        # Second summand: (fb·fs)·(ft⁻¹·fs⁻¹) = (fb·fs)·(fs⁻¹·ft⁻¹) = fb·ft⁻¹
        sum2 = self.chain(
            self.congruence(self.trans(self.sym(inv_st_1), inv_st_2), lambda term: mulT(mulT(fb, fs), term)),
            self.sym(aT(mulT(fb, fs), ifs, ift, mT(fb, fs, mfb, mfs), mifs, mift)),
            self.congruence(aT(fb, fs, ifs, mfb, mfs, mifs), lambda term: mulT(term, ift)),
            self.congruence(self.group(8, mon_T, inv_fs, S=T, g=fs), lambda term: mulT(mulT(fb, term), ift)),
            self.congruence(self.algebra(15, mon_T, mfb, G=T, x=fb), lambda term: mulT(term, ift)),
        )
        self.chain(
            self.congruence(self.ring("RH3", hom, mat, mbs, S=T, x=self.multiply(R, a, t), y=self.multiply(R, b, s)),
                            lambda term: mulT(term, self.inverse(T, self.ev(f, self.multiply(R, s, t))))),
            self.congruence(self.ring("RH4", hom, ma, mt_c, S=T, x=a, y=t),
                            lambda term: mulT(self.add(T, term, self.ev(f, self.multiply(R, b, s))),
                                              self.inverse(T, self.ev(f, self.multiply(R, s, t))))),
            self.congruence(self.ring("RH4", hom, mb, ms_c, S=T, x=b, y=s),
                            lambda term: mulT(self.add(T, mulT(fa, ft), term),
                                              self.inverse(T, self.ev(f, self.multiply(R, s, t))))),
            self.congruence(inv_st_1, lambda term: mulT(self.add(T, mulT(fa, ft), mulT(fb, fs)), term)),
            self.ring("R4", ring_T, mT(fa, ft, mfa, mft), mT(fb, fs, mfb, mfs), mT(ift, ifs, mift, mifs),
                      R=T, x=mulT(fa, ft), y=mulT(fb, fs), z=mulT(ift, ifs)),
            self.congruence(sum1, lambda term: self.add(T, term, mulT(mulT(fb, fs), mulT(ift, ifs)))),
            self.congruence(sum2, lambda term: self.add(T, mulT(fa, ifs), term)),
        )
        self.finish_field("LRu5a")

        # LRu5b: multiplicative homomorphism calculation for descent map
        comm, mult, ring_T, hom, inv_S, ma, ms, mb, mt = self.begin_field("LRu5b")
        mon_T = self.ring("R2", ring_T, R=T)
        semi_T = self.algebra(12, mon_T, G=T)
        ms_c, mt_c = self.field("MS6", mult, ms, x=s), self.field("MS6", mult, mt, x=t)
        fa, fs, fb, ft = (self.ev(f, tm) for tm in (a, s, b, t))
        mfa, mfs, mfb, mft = (self.ring("RH6", hom, m, S=T, x=tm) for m, tm in ((ma, a), (ms_c, s), (mb, b), (mt_c, t)))
        inv_fs, inv_ft = self.mp(self.ui(inv_S, s), ms), self.mp(self.ui(inv_S, t), mt)
        ifs, ift = self.inverse(T, fs), self.inverse(T, ft)
        mifs, mift = self.group(7, mon_T, inv_fs, S=T, g=fs), self.group(7, mon_T, inv_ft, S=T, g=ft)
        mulT = lambda p1, p2: self.multiply(T, p1, p2)
        mT = lambda p1, p2, m1, m2: self.algebra(7, semi_T, m1, m2, G=T, x=p1, y=p2)
        aT = lambda p1, p2, p3, m1, m2, m3: self.algebra(8, semi_T, m1, m2, m3, G=T, x=p1, y=p2, z=p3)
        c_fb_ifs = self.field("MC1", mon_T, mfb, inv_fs, img_comm(comm, hom, mult, b, s, mb, ms_c), x=fb, y=fs)
        inv_st = self.chain(
            self.congruence(self.ring("RH4", hom, ms_c, mt_c, S=T, x=s, y=t), lambda term: self.inverse(T, term)),
            self.field("MC2", mon_T, inv_fs, inv_ft, img_comm(comm, hom, mult, s, t, ms_c, mt_c), x=fs, y=ft),
        )
        self.chain(
            self.congruence(self.ring("RH4", hom, ma, mb, S=T, x=a, y=b),
                            lambda term: mulT(term, self.inverse(T, self.ev(f, self.multiply(R, s, t))))),
            self.congruence(inv_st, lambda term: mulT(mulT(fa, fb), term)),
            aT(fa, fb, mulT(ifs, ift), mfa, mfb, mT(ifs, ift, mifs, mift)),
            self.congruence(self.sym(aT(fb, ifs, ift, mfb, mifs, mift)), lambda term: mulT(fa, term)),
            self.congruence(c_fb_ifs, lambda term: mulT(fa, mulT(term, ift))),
            self.congruence(aT(ifs, fb, ift, mifs, mfb, mift), lambda term: mulT(fa, term)),
            self.sym(aT(fa, ifs, mulT(fb, ift), mfa, mifs, mT(fb, ift, mfb, mift))),
        )
        self.finish_field("LRu5b")

        # LRu6a, LRu6b: induced map preserves addition and multiplication
        def make_hom_law(key, op_loc, op_T, loc_key, calc_key, combine_pair):
            comm, mult, ring_T, hom, inv_S, factor = self.begin_field(key)
            ring = self.ring("CR1", comm)
            semi = self.algebra(12, self.ring("R2", ring), G=R)
            set_car = self.algebra(5, semi, G=R)
            set_S = self.field("MS1", mult)

            def fval(a_, s_, ma_, ms_):
                pin = self.loc_pair_in(set_car, set_S, a_, s_, ma_, ms_)
                return self.trans(self.mp(self.ui(factor, self.ordered(a_, s_)), pin),
                                  self.field("LRu2", comm, mult, ring_T, hom, inv_S, ma_, ms_, a=a_, s=s_))

            mx, my = self.assume(self.member(x, car_loc)), self.assume(self.member(y, car_loc))

            def on_two(p1, p2):
                (a_, s_), ca, ma_, ms_, ex = p1
                (b_, t_), cb, mb_, mt_, ey = p2
                an, sn, man, msn = combine_pair(ring, semi, mult, a_, s_, b_, t_, ma_, ms_, mb_, mt_)
                eq_ = self.chain(
                    self.congruence(self.field(loc_key, comm, mult, ma_, ms_, mb_, mt_, a=a_, s=s_, b=b_, t=t_),
                                    lambda term: self.ev(g, term)),
                    fval(an, sn, man, msn),
                    self.field(calc_key, comm, mult, ring_T, hom, inv_S, ma_, ms_, mb_, mt_, a=a_, s=s_, b=b_, t=t_),
                    self.congruence(self.sym(fval(a_, s_, ma_, ms_)), lambda term: op_T(term, quot_val(b_, t_))),
                    self.congruence(self.sym(fval(b_, t_, mb_, mt_)), lambda term: op_T(self.ev(g, ca), term)),
                )
                eq_ = self.replace(self.sym(ex), eq_, lambda term: self.eq(self.ev(g, op_loc(term, cb)),
                                                                           op_T(self.ev(g, term), self.ev(g, cb))))
                return self.replace(self.sym(ey), eq_, lambda term: self.eq(self.ev(g, op_loc(x, term)),
                                                                            op_T(self.ev(g, x), self.ev(g, term))))

            self.close_all(
                (mx, my),
                self.with_loc_class(comm, mult, mx, ("a", "s"), lambda *p1:
                self.with_loc_class(comm, mult, my, ("b", "t"), lambda *p2: on_two(p1, p2))),
                ("x", "y"),
            )
            self.finish_field(key)

        def add_pair(ring, semi, mult, a_, s_, b_, t_, ma_, ms_, mb_, mt_):
            ms_c, mt_c = self.field("MS6", mult, ms_, x=s_), self.field("MS6", mult, mt_, x=t_)
            an = self.add(R, self.multiply(R, a_, t_), self.multiply(R, b_, s_))
            sn = self.multiply(R, s_, t_)
            man = self.ring("R6", ring, self.algebra(7, semi, ma_, mt_c, G=R, x=a_, y=t_),
                            self.algebra(7, semi, mb_, ms_c, G=R, x=b_, y=s_),
                            x=self.multiply(R, a_, t_), y=self.multiply(R, b_, s_))
            msn = self.field("MS4", mult, ms_, mt_, x=s_, y=t_)
            return an, sn, man, msn

        def mul_pair(ring, semi, mult, a_, s_, b_, t_, ma_, ms_, mb_, mt_):
            an = self.multiply(R, a_, b_)
            sn = self.multiply(R, s_, t_)
            return an, sn, self.algebra(7, semi, ma_, mb_, G=R, x=a_, y=b_), self.field("MS4", mult, ms_, mt_, x=s_, y=t_)

        make_hom_law("LRu6a", lambda p, q_: self.add(loc, p, q_), lambda p, q_: self.add(T, p, q_), "LR9", "LRu5a", add_pair)
        make_hom_law("LRu6b", lambda p, q_: self.multiply(loc, p, q_), lambda p, q_: self.multiply(T, p, q_), "LR10", "LRu5b", mul_pair)

        # LRu6: induced map g is a ring hom
        comm, mult, ring_T, hom, inv_S, map_g, factor = self.begin_field("LRu6")
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        set_car = self.algebra(5, self.algebra(12, mon, G=R), G=R)
        set_S = self.field("MS1", mult)
        mon_T = self.ring("R2", ring_T, R=T)
        e_R = self.op("unit", R)
        me_c, me_S = self.algebra(13, mon, G=R), self.field("MS3", mult)
        pin_e = self.loc_pair_in(set_car, set_S, e_R, e_R, me_c, me_S)
        unit_eq = self.chain(
            self.congruence(self.field("LR12b", comm, mult), lambda term: self.ev(g, term)),
            self.mp(self.ui(factor, self.ordered(e_R, e_R)), pin_e),
            self.field("LRu2", comm, mult, ring_T, hom, inv_S, me_c, me_S, a=e_R, s=e_R),
            self.congruence(self.ring("RH2", hom, S=T), lambda term: self.multiply(T, term, self.inverse(T, self.ev(f, e_R)))),
            self.congruence(self.ring("RH2", hom, S=T), lambda term: self.multiply(T, self.op("unit", T), self.inverse(T, term))),
            self.congruence(self.group(11, mon_T, S=T), lambda term: self.multiply(T, self.op("unit", T), term)),
            self.algebra(15, mon_T, self.algebra(13, mon_T, G=T), G=T, x=self.op("unit", T)),
        )
        self.ring("RH5", map_g, unit_eq,
                  self.field("LRu6a", comm, mult, ring_T, hom, inv_S, factor),
                  self.field("LRu6b", comm, mult, ring_T, hom, inv_S, factor),
                  f=g, R=loc, S=T)
        self.finish_field("LRu6")

        # LRu7: uniqueness
        comm, mult, ring_T, hom_g, ext_g, hom_h, ext_h = self.begin_field("LRu7")
        ring_loc = self.ring("CR1", self.field("LR11", comm, mult), R=loc)
        mon_loc = self.ring("R2", ring_loc, R=loc)
        set_loc = self.algebra(5, self.algebra(12, mon_loc, G=loc), G=loc)
        set_T = self.algebra(5, self.algebra(12, self.ring("R2", ring_T, R=T), G=T), G=T)
        map_g = self.ring("RH1", hom_g, f=g, R=loc, S=T)
        map_h = self.ring("RH1", hom_h, f=h, R=loc, S=T)
        lmap_hom = self.field("LR15", comm, mult)
        mx = self.assume(self.member(x, car_loc))

        def on_cls(coords, ca, ma_, ms_, ex):
            a_, s_ = coords
            ms_c = self.field("MS6", mult, ms_, x=s_)
            ia, is_ = self.ev(lmap, a_), self.ev(lmap, s_)
            mia = self.ring("RH6", lmap_hom, ma_, f=lmap, S=loc, x=a_)
            mis = self.ring("RH6", lmap_hom, ms_c, f=lmap, S=loc, x=s_)
            inv_is = self.field("LR16a", comm, mult, ms_, s=s_)
            miis = self.group(7, mon_loc, inv_is, S=loc, g=is_)
            split = self.field("LR17", comm, mult, ma_, ms_, a=a_, s=s_)

            def forced(fn, hom_fn, ext_fn):
                va = self.mp(self.ui(ext_fn, a_), ma_)
                vs = self.mp(self.ui(ext_fn, s_), ms_c)
                return self.chain(
                    self.congruence(split, lambda term: self.ev(fn, term)),
                    self.ring("RH4", hom_fn, mia, miis, f=fn, R=loc, S=T, x=ia, y=self.inverse(loc, is_)),
                    self.congruence(self.field("RH13", ring_loc, ring_T, hom_fn, mis, inv_is,
                                               f=fn, R=loc, S=T, x=is_),
                                    lambda term: self.multiply(T, self.ev(fn, ia), term)),
                    self.congruence(va, lambda term: self.multiply(T, term, self.inverse(T, self.ev(fn, is_)))),
                    self.congruence(vs, lambda term: self.multiply(T, self.ev(f, a_), self.inverse(T, term))),
                )

            eq_gh = self.trans(forced(g, hom_g, ext_g), self.sym(forced(h, hom_h, ext_h)))
            return self.replace(self.sym(ex), eq_gh, lambda term: self.eq(self.ev(g, term), self.ev(h, term)))

        pw = self.close_all((mx,), self.with_loc_class(comm, mult, mx, ("a", "s"), on_cls), ("x",))
        self.quote("MP3", set_loc, set_T, map_g, map_h, pw, f=g, g=h, X=car_loc, Y=car_T)
        self.finish_field("LRu7")

        # LR20: universal property of localization
        comm, mult, ring_T, hom, inv_S = self.begin_field("LR20")
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        set_car = self.algebra(5, self.algebra(12, mon, G=R), G=R)
        set_S = self.field("MS1", mult)
        mon_T = self.ring("R2", ring_T, R=T)
        set_T = self.algebra(5, self.algebra(12, mon_T, G=T), G=T)
        e_R = self.op("unit", R)
        me_c, me_S = self.algebra(13, mon, G=R), self.field("MS3", mult)
        descent = self.quote("UP1", self.field("LR2", comm, mult), set_T,
                             self.field("LRu1", comm, mult, ring_T, hom, inv_S),
                             self.field("LRu4", comm, mult, ring_T, hom, inv_S),
                             X=pairs, Y=car_T, R=rel, f=graph)
        target_ex = self.parse(STATEMENTS["LR20"][2])
        law_g = self.opened(target_ex, "g")
        law_h = self.opened(target_ex, "h")
        found = self.cite("一意存在:存在",
                          props={"φ¹": (self.opened(self.tokens(descent), "g"), ("g",))}, args=(descent,))
        car_eq = self.field("LR6", comm, mult)

        def make_hom(w):
            map_, factor = self.left(w), self.right(w)
            map_g = self.replace(self.sym(car_eq), map_, lambda term: self.op("IsMap", g, term, car_T))
            hom_g = self.field("LRu6", comm, mult, ring_T, hom, inv_S, map_g, factor)
            mx = self.assume(self.member(x, car))
            rep_in = self.loc_pair_in(set_car, set_S, x, e_R, mx, me_S)
            mfx = self.ring("RH6", hom, mx, S=T)
            val_eq = self.chain(
                self.congruence(self.field("LR14", comm, mult, mx), lambda term: self.ev(g, term)),
                self.mp(self.ui(factor, self.ordered(x, e_R)), rep_in),
                self.field("LRu2", comm, mult, ring_T, hom, inv_S, mx, me_S, a=x, s=e_R),
                self.congruence(self.ring("RH2", hom, S=T), lambda term: self.multiply(T, self.ev(f, x), self.inverse(T, term))),
                self.congruence(self.group(11, mon_T, S=T), lambda term: self.multiply(T, self.ev(f, x), term)),
                self.algebra(15, mon_T, mfx, G=T, x=self.ev(f, x)),
            )
            return self.ei(self.pair(hom_g, self.close_all((mx,), val_eq, ("x",))), "g", law_g, g)

        exists = self.using_witness(found, "g", make_hom)
        lg, lh = self.assume(law_g), self.assume(law_h)
        uniq = self.close_all((lg, lh),
                              self.field("LRu7", comm, mult, ring_T, self.left(lg), self.right(lg),
                                         self.left(lh), self.right(lh)),
                              ("g", "h"))
        self.cite("一意存在:存在と一意性から", props={"φ¹": (law_g, ("g",))}, args=(exists, uniq))
        self.finish_field("LR20")

        # LR21: Loc(R, {e_R}) ≅ R via LocMap
        comm, = self.begin_field("LR21")
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        e_R = self.op("unit", R)
        me_c = self.algebra(13, mon, G=R)
        set_e = self.set_member(me_c)
        se = self.single(e_R)
        mult_e = self.field("MS8", ring)
        loc_e = self.loc_ring(R, se)
        lmap_e = self.loc_map(R, se)
        hom_e = self.field("LR15", comm, mult_e, S=se)
        # Injective via LR18
        mx = self.assume(self.member(x, car))
        ms = self.assume(self.member(s, se))
        xs0 = self.assume(self.eq(self.multiply(R, x, s), self.zero(R)))
        s_is_e = self.iff_out(self.smem(set_e, s), ms)
        x0 = self.chain(
            self.sym(self.algebra(15, mon, mx, G=R)),
            self.congruence(self.sym(s_is_e), lambda term: self.multiply(R, x, term)),
            xs0,
        )
        inj_e = self.iff_out(self.field("LR18", comm, mult_e, S=se), self.close_all((mx, ms, xs0), x0, ("x", "s")), True)
        # Surjective via SJ3
        my = self.assume(self.member(y, self.carrier(loc_e)))

        def reach(coords, ca, ma_, ms_, ey):
            a_, s_ = coords
            s_eq_e = self.iff_out(self.smem(set_e, s_), ms_)
            ev_eq = self.chain(
                self.field("LR14", comm, mult_e, ma_, S=se, x=a_),
                self.congruence(self.sym(s_eq_e), lambda term: self.loc_cls(a_, term, R, se)),
                self.sym(ey),
            )
            ex_f = self.conj(self.member(x, car), self.eq(self.ev(lmap_e, x), y))
            return self.ei(self.pair(ma_, ev_eq), "x", ex_f, a_)

        surj_e = self.quote("SJ3", self.field("LR14b", comm, mult_e, S=se),
                            self.close_all((my,), self.with_loc_class(comm, mult_e, my, ("a", "s"), reach, R=R, S=se), ("y",)),
                            f=lmap_e, X=car, Y=self.carrier(loc_e))
        bij_e = self.quote("BJ3", inj_e, surj_e, f=lmap_e, X=car, Y=self.carrier(loc_e))
        self.qr("RI3", hom_e, bij_e, f=lmap_e, S=loc_e)
        self.finish_field("LR21")

    # ------------------------------------------------------------------
    # Section F: NonZero and Fraction field (NZ1..NZ3, FR1..FR6)
    # ------------------------------------------------------------------
    def seed_fraction_field(self):
        F, R, a, b, f, g, s, t, u, x, y = map(self.atom, ("F", "R", "a", "b", "f", "g", "s", "t", "u", "x", "y"))
        car = self.carrier(R)
        nz = self.op("NonZero", R)
        frac = self.op("Frac", R)
        fmap = self.loc_map(R, nz)

        # NZ1, NZ2
        set_car, = self.begin_field("NZ1")
        defn = self.definition("NonZero", R)
        sep = self.mp(self.ui(self.ax("ZF分出公理図式", {"φ¹": (self.neg(self.eq(x, self.zero(R))), ("x",))}), car), set_car)
        self.replace(self.sym(defn), sep, self.isset)
        self.finish_field("NZ1")

        set_car, = self.begin_field("NZ2")
        defn = self.definition("NonZero", R)
        set_nz = self.field("NZ1", set_car)
        char = self.defined_membership(defn, "x", x, set_nz)
        lhs, rhs = self.parts(self.parse(STATEMENTS["NZ2"][2]))
        self.iff_in(
            self.by_assumption(lhs, lambda h: self.right(self.iff_out(char, h))),
            self.by_assumption(rhs, lambda h: self.iff_out(char, self.pair(self.element(self.set_member(self.left(h))), h), True)),
        )
        self.finish_field("NZ2")

        # NZ3: NonZero(R) is a multiplicative subset of an integral domain
        dom, = self.begin_field("NZ3")
        comm = self.field("DM1", dom)
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        set_car = self.algebra(5, self.algebra(12, mon, G=R), G=R)
        set_nz = self.field("NZ1", set_car)
        sub = self.subset_in(nz, car, self.close_all(
            (mx := self.assume(self.member(x, nz)),), self.left(self.iff_out(self.field("NZ2", set_car), mx)), ("x",)))
        ne_e = self.not_in(self.close(eq_e := self.assume(self.eq(self.op("unit", R), self.zero(R))),
                                      self.not_out(self.field("DM2", dom), self.sym(eq_e))))
        e_in = self.iff_out(self.field("NZ2", set_car, x=self.op("unit", R)),
                            self.pair(self.algebra(13, mon, G=R), ne_e), True)
        mx2, my2 = self.assume(self.member(x, nz)), self.assume(self.member(y, nz))
        px, py = self.iff_out(self.field("NZ2", set_car), mx2), self.iff_out(self.field("NZ2", set_car, x=y), my2)
        prod_car = self.algebra(7, self.algebra(12, mon, G=R), self.left(px), self.left(py), G=R)
        prod_nz = self.field("DM4", dom, self.left(px), self.left(py), self.right(px), self.right(py))
        prod_in = self.iff_out(self.field("NZ2", set_car, x=self.multiply(R, x, y)), self.pair(prod_car, prod_nz), True)
        self.field("MS5", set_nz, sub, e_in, self.close_all((mx2, my2), prod_in, ("x", "y")), S=nz)
        self.finish_field("NZ3")

        # FR1a: right inverse for a non-zero class [a, s] in Loc(R, NonZero(R))
        dom, ma_, ms_, nca = self.begin_field("FR1a")
        comm = self.field("DM1", dom)
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        set_car = self.algebra(5, self.algebra(12, mon, G=R), G=R)
        mult = self.field("NZ3", dom)
        loc_nz = self.loc_ring(R, nz)
        me_S = self.field("MS3", mult, S=nz)
        ms_c = self.field("MS6", mult, ms_, S=nz, x=s)
        a_eq_0 = self.assume(self.eq(a, self.zero(R)))
        ca_is_0 = self.chain(
            self.congruence(a_eq_0, lambda term: self.loc_cls(term, s, R, nz)),
            self.congruence(self.sym(self.ring("R18", ring, ms_c, x=s)), lambda term: self.loc_cls(term, s, R, nz)),
            self.congruence(self.sym(self.algebra(14, mon, ms_c, G=R, x=s)),
                            lambda term: self.loc_cls(self.multiply(R, self.zero(R), s), term, R, nz)),
            self.field("LRc0", comm, mult, self.ring("R9", ring), me_S, ms_, S=nz, a=self.zero(R), s=self.op("unit", R), u=s),
            self.sym(self.field("LR12a", comm, mult, S=nz)),
        )
        na_ = self.not_in(self.close(a_eq_0, self.not_out(nca, ca_is_0)))
        ma_nz = self.iff_out(self.field("NZ2", set_car, x=a), self.pair(ma_, na_), True)
        inv_c = self.loc_cls(s, a, R, nz)
        minv = self.loc_class_in(comm, mult, s, a, ms_c, ma_nz, R=R, S=nz)
        sa_nz = self.field("MS4", mult, ms_, ma_nz, S=nz, x=s, y=a)
        sa_c = self.field("MS6", mult, sa_nz, S=nz, x=self.multiply(R, s, a))
        prod_1 = self.chain(
            self.field("LR10", comm, mult, ma_, ms_, ms_c, ma_nz, S=nz, a=a, s=s, b=s, t=a),
            self.congruence(self.ring("CR2", comm, ma_, ms_c, x=a, y=s),
                            lambda term: self.loc_cls(term, self.multiply(R, s, a), R, nz)),
            self.congruence(self.sym(self.algebra(14, mon, sa_c, G=R, x=self.multiply(R, s, a))),
                            lambda term: self.loc_cls(term, self.multiply(R, s, a), R, nz)),
            self.congruence(self.sym(self.algebra(14, mon, sa_c, G=R, x=self.multiply(R, s, a))),
                            lambda term: self.loc_cls(self.multiply(R, self.op("unit", R), self.multiply(R, s, a)),
                                                      term, R, nz)),
            self.field("LRc0", comm, mult, self.algebra(13, mon, G=R), me_S, sa_nz, S=nz,
                       a=self.op("unit", R), s=self.op("unit", R), u=self.multiply(R, s, a)),
            self.sym(self.field("LR12b", comm, mult, S=nz)),
        )
        ex_y = self.conj(self.member(y, self.carrier(loc_nz)),
                         self.eq(self.multiply(loc_nz, self.loc_cls(a, s, R, nz), y), self.op("unit", loc_nz)))
        self.ei(self.pair(minv, prod_1), "y", ex_y, inv_c)
        self.finish_field("FR1a")

        # FR1: Frac(R) is a field
        dom, = self.begin_field("FR1")
        comm = self.field("DM1", dom)
        ring = self.ring("CR1", comm)
        mon = self.ring("R2", ring)
        set_car = self.algebra(5, self.algebra(12, mon, G=R), G=R)
        mult = self.field("NZ3", dom)
        def_frac = self.definition("Frac", R)
        loc_nz = self.loc_ring(R, nz)
        comm_loc = self.field("LR11", comm, mult, S=nz)
        not_0_nz = self.not_in(self.close(
            m0 := self.assume(self.member(self.zero(R), nz)),
            self.not_out(self.right(self.iff_out(self.field("NZ2", set_car, x=self.zero(R)), m0)), self.refl(self.zero(R))),
        ))
        nontriv = self.not_in(self.close(
            eq01 := self.assume(self.eq(self.zero(loc_nz), self.op("unit", loc_nz))),
            self.not_out(not_0_nz, self.iff_out(self.field("LR13", comm, mult, S=nz), eq01)),
        ))
        mx = self.assume(self.member(x, self.carrier(loc_nz)))
        nx = self.assume(self.neg(self.eq(x, self.zero(loc_nz))))

        def find_rinv(coords, ca, ma_, ms_, ex):
            a_, s_ = coords
            nca = self.replace(ex, nx, lambda term: self.neg(self.eq(term, self.zero(loc_nz))))
            has_inv = self.field("FR1a", dom, ma_, ms_, nca, a=a_, s=s_)
            return self.replace(self.sym(ex), has_inv, lambda term: self.some(
                "y", self.conj(self.member(y, self.carrier(loc_nz)),
                               self.eq(self.multiply(loc_nz, term, y), self.op("unit", loc_nz)))))

        rinv_law = self.close_all((mx, nx), self.with_loc_class(comm, mult, mx, ("a", "s"), find_rinv, R=R, S=nz), ("x",))
        fld_loc = self.field("FD5", comm_loc, nontriv, rinv_law, F=loc_nz)
        self.replace(self.sym(def_frac), fld_loc, lambda term: self.op("IsField", term))
        self.finish_field("FR1")

        # FR2: class equality in Frac(R)
        dom, ma, ms, mb, mt = self.begin_field("FR2")
        comm = self.field("DM1", dom)
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        mult = self.field("NZ3", dom)
        lr8 = self.field("LR8", comm, mult, ma, ms, mb, mt, S=nz)
        ms_c, mt_c = self.field("MS6", mult, ms, S=nz, x=s), self.field("MS6", mult, mt, S=nz, x=t)
        semi = self.algebra(12, self.ring("R2", ring), G=R)
        mat = self.algebra(7, semi, ma, mt_c, G=R, x=a, y=t)
        mbs = self.algebra(7, semi, mb, ms_c, G=R, x=b, y=s)
        lhs, _ = self.parts(self.tokens(lr8))
        rhs = self.eq(self.multiply(R, a, t), self.multiply(R, b, s))

        def fwd_fr2(eq_cls):
            wit = self.iff_out(lr8, eq_cls)

            def cancel_u(g_):
                mu_, eq_u = self.left(g_), self.right(g_)
                pu = self.iff_out(self.field("NZ2", set_car, x=u), mu_)
                return self.field("DM7", dom, self.left(pu), self.right(pu), mat, mbs, eq_u,
                                  a=u, x=self.multiply(R, a, t), y=self.multiply(R, b, s))

            return self.using_witness(wit, "u", cancel_u)

        def bwd_fr2(eq_at_bs):
            _, ex_u = self.parts(self.tokens(lr8))
            me_S = self.field("MS3", mult, S=nz)
            eq_u = self.congruence(eq_at_bs, lambda term: self.multiply(R, term, self.op("unit", R)))
            return self.iff_out(lr8, self.ei(self.pair(me_S, eq_u), "u", self.opened(ex_u, "u"), self.op("unit", R)), True)

        self.iff_in(self.by_assumption(lhs, fwd_fr2), self.by_assumption(rhs, bwd_fr2))
        self.finish_field("FR2")

        # FR3a, FR3b
        dom, = self.begin_field("FR3a")
        comm, mult = self.field("DM1", dom), self.field("NZ3", dom)
        self.replace(self.sym(self.definition("Frac", R)), self.field("LR15", comm, mult, S=nz),
                     lambda term: self.op("IsRingHom", fmap, R, term))
        self.finish_field("FR3a")

        dom, = self.begin_field("FR3b")
        comm, mult = self.field("DM1", dom), self.field("NZ3", dom)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", self.ring("CR1", comm)), G=R), G=R)
        not_0 = self.not_in(self.close(
            m0 := self.assume(self.member(self.zero(R), nz)),
            self.not_out(self.right(self.iff_out(self.field("NZ2", set_car, x=self.zero(R)), m0)), self.refl(self.zero(R))),
        ))
        self.replace(self.sym(self.definition("Frac", R)), self.field("LR19", dom, mult, not_0, S=nz),
                     lambda term: self.op("IsInjection", fmap, car, self.carrier(term)))
        self.finish_field("FR3b")

        # FR4: universal property of Frac(R)
        dom, fld, hom, inj = self.begin_field("FR4")
        comm = self.field("DM1", dom)
        ring = self.ring("CR1", comm)
        set_car = self.algebra(5, self.algebra(12, self.ring("R2", ring), G=R), G=R)
        ring_F = self.ring("CR1", self.field("FD1", fld), R=F)
        mult = self.field("NZ3", dom)
        ms = self.assume(self.member(s, nz))
        ps = self.iff_out(self.field("NZ2", set_car, x=s), ms)
        ms_c, ns = self.left(ps), self.right(ps)
        mfs = self.ring("RH6", hom, ms_c, S=F, x=s)
        fs_is_0 = self.assume(self.eq(self.ev(f, s), self.zero(F)))
        s_is_0 = self.quote("IJ2", inj, ms_c, self.ring("R9", ring),
                            self.trans(fs_is_0, self.sym(self.ring("RH8", ring, ring_F, hom, S=F))),
                            X=car, Y=self.carrier(F), x=s, y=self.zero(R))
        nfs = self.not_in(self.close(fs_is_0, self.not_out(ns, s_is_0)))
        inv_law = self.close_all((ms,), self.field("FD3", fld, mfs, nfs, x=self.ev(f, s)), ("s",))
        univ_loc = self.field("LR20", comm, mult, ring_F, hom, inv_law, S=nz, T=F)
        self.replace(
            self.sym(self.definition("Frac", R)),
            univ_loc,
            lambda term: self.ps.compute_substituted_tokens(
                self.fid(self.parse(
                    "(∃! g. (IsRingHom(g, v, F) ∧ (∀ x. (x ∈ Car(R) → ev(g, ev(LocMap(R, NonZero(R)), x)) = ev(f, x)))))"
                )),
                self.sigma(terms={"v": term}),
            ),
        )
        self.finish_field("FR4")

        # FR5: ring hom from Frac(R) to field F is injective
        dom, fld, hom = self.begin_field("FR5")
        ring_F = self.ring("CR1", self.field("FD1", fld), R=F)
        self.field("FD13", self.field("FR1", dom), ring_F, self.field("FD2", fld), hom, F=frac, S=F, f=g)
        self.finish_field("FR5")

        # FR6: field's own fraction field is isomorphic to itself
        fld, = self.begin_field("FR6")
        dom = self.field("FD11", fld)
        comm = self.field("FD1", fld)
        ring_F = self.ring("CR1", comm, R=F)
        mon_F = self.ring("R2", ring_F, R=F)
        semi_F = self.algebra(12, mon_F, G=F)
        set_F = self.algebra(5, semi_F, G=F)
        nz_F = self.op("NonZero", F)
        frac_F = self.op("Frac", F)
        loc_F = self.loc_ring(F, nz_F)
        fmap_F = self.loc_map(F, nz_F)
        mult_F = self.field("NZ3", dom, R=F)
        hom_F = self.field("FR3a", dom, R=F)
        inj_F = self.field("FR3b", dom, R=F)
        def_frac = self.definition("Frac", F)

        my = self.assume(self.member(y, self.carrier(frac_F)))
        my_loc = self.replace(def_frac, my, lambda term: self.member(y, self.carrier(term)))

        def reach_f(coords, ca, ma_, ms_, ey):
            a_, s_ = coords
            ps = self.iff_out(self.field("NZ2", set_F, R=F, x=s_), ms_)
            ms_c, ns_ = self.left(ps), self.right(ps)
            is_ = self.inverse(F, s_)
            mis_ = self.field("FD7", fld, ms_c, ns_, x=s_)
            q_val = self.multiply(F, a_, is_)
            mq = self.algebra(7, semi_F, ma_, mis_, G=F, x=a_, y=is_)
            me_S = self.field("MS3", mult_F, R=F, S=nz_F)
            lr8 = self.field("LR8", comm, mult_F, mq, me_S, ma_, ms_, R=F, S=nz_F, a=q_val, s=self.op("unit", F), b=a_, t=s_)
            _, ex_u = self.parts(self.tokens(lr8))
            cross = self.chain(
                self.algebra(8, semi_F, ma_, mis_, ms_c, G=F, x=a_, y=is_, z=s_),
                self.congruence(self.right(self.field("FD8", fld, ms_c, ns_, x=s_)), lambda term: self.multiply(F, a_, term)),
            )
            eq_u = self.congruence(cross, lambda term: self.multiply(F, term, self.op("unit", F)))
            cls_eq = self.iff_out(lr8, self.ei(self.pair(me_S, eq_u), "u", self.opened(ex_u, "u"), self.op("unit", F)), True)
            ev_eq = self.chain(self.field("LR14", comm, mult_F, mq, R=F, S=nz_F, x=q_val), cls_eq, self.sym(ey))
            ex_x = self.conj(self.member(x, self.carrier(F)), self.eq(self.ev(fmap_F, x), y))
            return self.ei(self.pair(mq, ev_eq), "x", ex_x, q_val)

        surj_F = self.quote("SJ3", self.ring("RH1", hom_F, f=fmap_F, R=F, S=frac_F),
                            self.close_all((my,), self.with_loc_class(comm, mult_F, my_loc, ("a", "s"), reach_f, R=F, S=nz_F), ("y",)),
                            f=fmap_F, X=self.carrier(F), Y=self.carrier(frac_F))
        bij_F = self.quote("BJ3", inj_F, surj_F, f=fmap_F, X=self.carrier(F), Y=self.carrier(frac_F))
        self.qr("RI3", hom_F, bij_F, f=fmap_F, R=F, S=frac_F)
        self.finish_field("FR6")
