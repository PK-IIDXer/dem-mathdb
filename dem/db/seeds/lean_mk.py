"""The separate, pure MK branch; its data never strengthens the Lean systems."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from dem.db.models import Axiom, AxiomRecord, AxiomSystem, AxiomSystemMember, Namespace, Proof, Theorem
from dem.db.models.theorem import TheoremPremise
from dem.db.seeds._lean_kit import LeanKit, Derivation
from dem.db.seeds.lean_foundation import LEAN_FOUNDATION
from dem.services.formula import compute_hash
from dem.errors import ValidationError

MK_NAMESPACE = "dem.lean.mk"
MK_VERSION = "dem.lean.mk@1.0.0"
MK_SYSTEM = "MK"
CLASS_COMPREHENSION = "MK類内包公理図式"
CLASS_EXTENSIONALITY = "MK類外延性公理"
MK_AXIOMS = (
    (CLASS_COMPREHENSION, "∀ a. (a ∈ ({|} x. φ¹(x)) ↔ ((∃ b. a ∈ b) ∧ φ¹(a)))"),
    (CLASS_EXTENSIONALITY, "∀ x. ∀ y. (∀ z. (z ∈ x ↔ z ∈ y)) → x = y"),
)

def pair(a, b): return f"⟨,⟩[zf]({a}, {b})"
def finite(a, b): return f"{{,}}[zf]({a}, {b})"
def single(a): return f"{{}}[zf]({a})"
def isset(a): return f"IsSet({a})"

class MKKit(LeanKit):
    def get_or_create_theorem_with_formula(self, name, conclusion_formula_id,
            premise_formula_ids=(), *, remarks=None):
        existing = self.session.scalar(select(Theorem).join(Namespace).where(
            Namespace.name == MK_NAMESPACE, Theorem.name == name))
        if existing is not None:
            premises = list(self.session.scalars(select(TheoremPremise.formula_id).where(
                TheoremPremise.theorem_id == existing.id).order_by(TheoremPremise.ord)))
            if existing.conclusion_formula_id != conclusion_formula_id or premises != list(premise_formula_ids):
                raise ValueError(f"existing MK theorem {name!r} has a different statement")
            if existing.status == "proven" and self.verified_proof(existing) is None:
                raise ValueError(f"proven MK theorem {name!r} has no verified proof")
            return existing
        return self.theorems.register(name, conclusion_formula_id, list(premise_formula_ids),
            namespace=MK_NAMESPACE, public_id_key=f"{MK_NAMESPACE}::{name}", remarks=remarks)

    def prove(self, name, conclusion, build, premises=(), *, remarks=None):
        def bounded(d):
            build(d)
            if len(d.records) > 200:
                raise ValueError(f"STOP: {name} has {len(d.records)} steps, exceeding 200")
        return super().prove(name, conclusion, bounded, premises, remarks=remarks)


def _expected_hash(kit, text):
    tokens, _ = kit.formulas.parse_text(text)
    ids = {t.symbol_id for t in tokens if t.symbol_id is not None}
    from dem.db.models import Symbol
    with kit.session.no_autoflush:
        public_ids = dict(kit.session.execute(select(Symbol.id, Symbol.public_id).where(Symbol.id.in_(ids))).all())
    return compute_hash(tokens, public_ids)


def _seed_axioms(session):
    kit = MKKit(session)
    base = kit.axioms.get_system_by_name(LEAN_FOUNDATION)
    base_ids = {a.id for a in kit.axioms.list_system_members(base.id)}
    if len(base_ids) != 34:
        raise ValueError("MK requires the completed 34-member Lean foundation")
    _axiom_contract(kit, base_ids)
    registered = []
    for name, text in MK_AXIOMS:
        existing = session.scalar(select(Axiom).join(Namespace).where(
            Namespace.name == MK_NAMESPACE, Axiom.name == name))
        if existing is not None:
            if kit.formulas.get(existing.formula_id).hash != _expected_hash(kit, text):
                raise ValueError(f"existing MK axiom {name!r} has a different formula")
            record = session.get(AxiomRecord, existing.id)
            if record is not None and record.foundation_version != MK_VERSION:
                raise ValueError("existing MK axiom has a different foundation version")
        else:
            existing = kit.axioms.register(name, kit.f(text).id, namespace=MK_NAMESPACE,
                public_id_key=f"{MK_NAMESPACE}::{name}")
        registered.append(existing)
    system = session.scalar(select(AxiomSystem).where(AxiomSystem.name == MK_SYSTEM))
    wanted = base_ids | {a.id for a in registered}
    if system is None:
        system = kit.axioms.register_system(MK_SYSTEM, namespace=MK_NAMESPACE,
            public_id_key=f"{MK_NAMESPACE}::MK", remarks="純粋なMK。Leanの土台34本と類の2公理")
    present = {a.id for a in kit.axioms.list_system_members(system.id)}
    if present - wanted:
        raise ValueError("existing MK system has unexpected members")
    for axiom_id in wanted - present: kit.axioms.add_to_system(system.id, axiom_id)
    for axiom in registered:
        if session.get(AxiomRecord, axiom.id) is None:
            kit.axioms.record_introduction(axiom.id, reason="L8で承認された類の公理系MKを別の枝として置く",
                theory=(MK_SYSTEM,), source="lean-zf-isset §11.2・§13; IsSetModelSpike.lean",
                relation="独立した MK の系統であり、他の土台へは追加しない。",
                strength="非可述的な類の内包を許す純粋なMK。原子を許す共通の公理ではない",
                foundation_version=MK_VERSION, introduced_by="seed-maintainers", reviewed_by="Claude",
                introduced_at=datetime(2026, 11, 4, tzinfo=timezone.utc))
    return kit


FINITE_MEMBER = "MK:有限対の集合元の所属"
SINGLE_MEMBER = "MK:単集合の集合元の所属"
ORDERED_MEMBER = "MK:順序対の集合元の所属"
LEFT_INJECTIVE = "MK:順序対の左成分の一致"


def _member_helper(kit, name, constructor, rhs):
    term = constructor("a", "b") if name != SINGLE_MEMBER else single("a")
    def build(d):
        sx = d.premise(0)
        eligible = d.mp(sx, d.inst(d.ax("ZF集合元性公理"), "z"))
        full = d.inst_all(d.thm(f"Lean:{'{}[zf]' if name == SINGLE_MEMBER else '{,}[zf]' if name == FINITE_MEMBER else '⟨,⟩[zf]'}の所属"),
                          ("a", "z") if name == SINGLE_MEMBER else ("a", "b", "z"))
        left = f"z ∈ {term}"
        both = f"(∃ i. z ∈ i) ∧ ({rhs})"
        h = d.assume(left)
        parts = d.iff_mp(full, h, left, both)
        result = d.conjunct(parts, "∃ i. z ∈ i", rhs, side=1)
        forward = d.disch(h, result)
        h = d.assume(rhs)
        parts = d.conjunction(eligible, h)
        backward = d.disch(h, d.iff_mp(full, parts, left, both, reverse=True))
        d.equivalent(forward, backward, left, rhs)
    return kit.prove(name, f"z ∈ {term} ↔ ({rhs})", build, (isset("z"),))


def _member(d, name, a, b, z, sz):
    if name == FINITE_MEMBER:
        return d.thm(name, terms={"a": a, "b": b, "z": z}, args=(sz,))
    term = single(a) if name == SINGLE_MEMBER else pair(a,b)
    rhs = f"{z} = {a}" if name == SINGLE_MEMBER else f"{z} = {single(a)} ∨ {z} = {finite(a,b)}"
    eligible_text = f"∃ i. {z} ∈ i"
    eligible = d.mp(sz,d.inst(d.ax("ZF集合元性公理"),z))
    original = "{}[zf]" if name == SINGLE_MEMBER else "⟨,⟩[zf]"
    full = d.inst_all(d.thm(f"Lean:{original}の所属"),(a,z) if name == SINGLE_MEMBER else (a,b,z))
    left = f"{z} ∈ {term}"
    h = d.assume(left)
    both = d.iff_mp(full,h,left,f"({eligible_text}) ∧ ({rhs})")
    forward = d.disch(h,d.conjunct(both,eligible_text,rhs,side=1))
    h = d.assume(rhs)
    both = d.conjunction(eligible,h)
    backward = d.disch(h,d.iff_mp(full,both,left,f"({eligible_text}) ∧ ({rhs})",reverse=True))
    return d.equivalent(forward,backward,left,rhs)


def _or(d, given, left, right, first, second, result):
    h = d.assume(left); l = d.disch(h, first(h))
    h = d.assume(right); r = d.disch(h, second(h))
    return d.rule("or_elim", {"φ": left, "ψ": right, "χ": result}, args=(l, r, given))


def _left_injective(kit):
    sa, sc, equation = isset("a"), isset("c"), f"{pair('a','b')} = {pair('c','d')}"
    def build(d):
        _sa, sc_step, eq = [d.premise(i) for i in range(3)]
        s = single("a")
        ss = d.inst(d.thm("Lean:{}[zf]の集合性"), "a")
        own = _member(d, ORDERED_MEMBER, "a", "b", s, ss)
        refl = d.ax("eq_refl", terms={"x": s})
        branch = d.rule("or_left", {"φ": f"{s} = {s}", "ψ": f"{s} = {finite('a','b')}"}, args=(refl,))
        own_in = d.iff_mp(own, branch, f"{s} ∈ {pair('a','b')}", f"{s} = {s} ∨ {s} = {finite('a','b')}", reverse=True)
        other_in = d.substitute_equal(eq, pair('a','b'), pair('c','d'), f"{s} ∈ p", "p", own_in)
        other = _member(d, ORDERED_MEMBER, "c", "d", s, ss)
        cases = d.iff_mp(other, other_in, f"{s} ∈ {pair('c','d')}", f"{s} = {single('c')} ∨ {s} = {finite('c','d')}")
        target = _member(d, SINGLE_MEMBER, "a", None, "c", sc_step)
        refl_c = d.ax("eq_refl", terms={"x": "c"})
        def at_single(h):
            direct = _member(d, SINGLE_MEMBER, "c", None, "c", sc_step)
            cin = d.iff_mp(direct, refl_c, f"c ∈ {single('c')}", "c = c", reverse=True)
            moved = d.substitute_equal(h, s, single('c'), "c ∈ p ↔ c = a", "p", target)
            return d.iff_mp(moved, cin, f"c ∈ {single('c')}", "c = a")
        def at_pair(h):
            direct = _member(d, FINITE_MEMBER, "c", "d", "c", sc_step)
            chosen = d.rule("or_left", {"φ": "c = c", "ψ": "c = d"}, args=(refl_c,))
            cin = d.iff_mp(direct, chosen, f"c ∈ {finite('c','d')}", "c = c ∨ c = d", reverse=True)
            moved = d.substitute_equal(h, s, finite('c','d'), "c ∈ p ↔ c = a", "p", target)
            return d.iff_mp(moved, cin, f"c ∈ {finite('c','d')}", "c = a")
        _or(d, cases, f"{s} = {single('c')}", f"{s} = {finite('c','d')}", at_single, at_pair, "c = a")
    return kit.prove(LEFT_INJECTIVE, "c = a", build, (sa, sc, equation))


def _seed_helpers(kit):
    _member_helper(kit, FINITE_MEMBER, finite, "z = a ∨ z = b")
    _left_injective(kit)
    _right_injective(kit)
    _pair_class(kit)


RIGHT_INJECTIVE = "MK:順序対の右成分の一致"


def _sym(d, equation, a, b):
    return d.mp(equation, d.inst_all(d.thm("Lean:等号の対称性"), (a, b)))


def _cancel_finite(d, a, b, c, sb, sc, equation):
    left, right = finite(a,b), finite(a,c)
    def member(term, st, container_b):
        character = _member(d, FINITE_MEMBER, a, container_b, term, st)
        refl = d.ax("eq_refl", terms={"x": term})
        chosen = d.rule("or_right", {"φ": f"{term} = {a}", "ψ": f"{term} = {term}"}, args=(refl,))
        return d.iff_mp(character, chosen, f"{term} ∈ {finite(a,container_b)}", f"{term} = {a} ∨ {term} = {term}", reverse=True)
    bin_left = member(b,sb,b)
    bin_right = d.substitute_equal(equation,left,right,f"{b} ∈ p","p",bin_left)
    bc = _member(d,FINITE_MEMBER,a,c,b,sb)
    cases_b = d.iff_mp(bc,bin_right,f"{b} ∈ {right}",f"{b} = {a} ∨ {b} = {c}")
    cin_right = member(c,sc,c)
    cl = _member(d,FINITE_MEMBER,a,b,c,sc)
    cl = d.substitute_equal(equation,left,right,f"{c} ∈ p ↔ ({c} = {a} ∨ {c} = {b})","p",cl)
    cases_c = d.iff_mp(cl,cin_right,f"{c} ∈ {right}",f"{c} = {a} ∨ {c} = {b}")
    def b_eq_a(hb):
        def c_eq_a(hc):
            ac = _sym(d,hc,c,a)
            return d.substitute_equal(ac,a,c,f"{b} = p","p",hb)
        def c_eq_b(hc):return _sym(d,hc,c,b)
        return _or(d,cases_c,f"{c} = {a}",f"{c} = {b}",c_eq_a,c_eq_b,f"{b} = {c}")
    return _or(d,cases_b,f"{b} = {a}",f"{b} = {c}",b_eq_a,lambda h:h,f"{b} = {c}")


def _right_injective(kit):
    equation = f"{pair('a','b')} = {pair('a','d')}"
    def build(d):
        sb, sd, eq = [d.premise(i) for i in range(3)]
        left, right = pair('a','b'), pair('a','d')
        sl = d.inst_all(d.ax("⟨,⟩[zf] 定義公理"),('a','b'))
        sr = d.inst_all(d.ax("⟨,⟩[zf] 定義公理"),('a','d'))
        ul, ur = finite(single('a'),finite('a','b')),finite(single('a'),finite('a','d'))
        eq = d.substitute_equal(sl,left,ul,f"p = {right}","p",eq)
        eq = d.substitute_equal(sr,right,ur,f"{ul} = p","p",eq)
        setl = d.inst_all(d.thm("Lean:{,}[zf]の集合性"),('a','b'))
        setr = d.inst_all(d.thm("Lean:{,}[zf]の集合性"),('a','d'))
        inner = _cancel_finite(d,single('a'),finite('a','b'),finite('a','d'),setl,setr,eq)
        bd = _cancel_finite(d,'a','b','d',sb,sd,inner)
        _sym(d,bd,'b','d')
    return kit.prove(RIGHT_INJECTIVE,'d = b',build,(isset('b'),isset('d'),equation))


PAIR_CLASS = "MK:順序対を走る類の内包"


def _decode_body(term, predicate, variables=('u','v')):
    u,v=variables
    return f"∃ {u}. ({isset(u)} ∧ (∃ {v}. ({isset(v)} ∧ ({term} = {pair(u,v)} ∧ ({predicate(u,v)})))))"


def _decode_pair(d, x, y, sx, sy, predicate):
    # The actual free coordinates are a/b (not the equality axiom's x/y).
    # h/i are fresh eigenvariables; the class parameter is g in the nested use.
    left = _decode_body(pair(x,y),predicate)
    right = predicate(x,y)
    given = d.assume(left)
    first = d.assume_open(given,'h')
    sc = d.conjunct(first,isset('h'),f"∃ v. ({isset('v')} ∧ ({pair(x,y)} = {pair('h','v')} ∧ ({predicate('h','v')})))")
    ev = d.conjunct(first,isset('h'),f"∃ v. ({isset('v')} ∧ ({pair(x,y)} = {pair('h','v')} ∧ ({predicate('h','v')})))",side=1)
    second = d.assume_open(ev,'i')
    sd = d.conjunct(second,isset('i'),f"{pair(x,y)} = {pair('h','i')} ∧ ({predicate('h','i')})")
    rest = d.conjunct(second,isset('i'),f"{pair(x,y)} = {pair('h','i')} ∧ ({predicate('h','i')})",side=1)
    equation = d.conjunct(rest,f"{pair(x,y)} = {pair('h','i')}",predicate('h','i'))
    prop = d.conjunct(rest,f"{pair(x,y)} = {pair('h','i')}",predicate('h','i'),side=1)
    cx = d.thm(LEFT_INJECTIVE,terms={"a":x,"b":y,"c":"h","d":"i"},args=(sx,sc,equation))
    normalized = d.substitute_equal(cx,'h',x,f"{pair(x,y)} = {pair('p','i')}",'p',equation)
    dy = d.thm(RIGHT_INJECTIVE,terms={"a":x,"b":y,"d":"i"},args=(sy,sd,normalized))
    prop = d.substitute_equal(cx,'h',x,predicate('p','i'),'p',prop)
    prop = d.substitute_equal(dy,'i',y,predicate(x,'p'),'p',prop)
    prop = d.exists_elim(ev,d.gen(d.disch(second,prop),'i'),right)
    prop = d.exists_elim(given,d.gen(d.disch(first,prop),'h'),right)
    forward = d.disch(given,prop)
    h = d.assume(right)
    refl = d.ax('eq_refl',terms={'x':pair(x,y)})
    prop = d.conjunction(refl,h)
    prop = d.conjunction(sy,prop)
    prop = d.exists_intro('v',f"{isset('v')} ∧ ({pair(x,y)} = {pair(x,'v')} ∧ ({predicate(x,'v')}))",y,prop)
    prop = d.conjunction(sx,prop)
    prop = d.exists_intro('u',f"{isset('u')} ∧ (∃ v. ({isset('v')} ∧ ({pair(x,y)} = {pair('u','v')} ∧ ({predicate('u','v')}))))",x,prop)
    backward = d.disch(h,prop)
    return d.equivalent(forward,backward,left,right)


def _class_member(d, predicate, term, sethood):
    comp = f"{{|}} q. ({predicate('q')})"
    eligible_text = f"∃ r. {term} ∈ r"
    eligible = d.mp(sethood,d.inst(d.ax('ZF集合元性公理'),term))
    full = d.inst(d.ax(CLASS_COMPREHENSION,{'φ¹':(predicate('q'),'q')}),term)
    left,right=f"{term} ∈ ({comp})",predicate(term)
    h=d.assume(left)
    both=d.iff_mp(full,h,left,f"({eligible_text}) ∧ ({right})")
    forward=d.disch(h,d.conjunct(both,eligible_text,right,side=1))
    h=d.assume(right)
    both=d.conjunction(eligible,h)
    backward=d.disch(h,d.iff_mp(full,both,left,f"({eligible_text}) ∧ ({right})",reverse=True))
    return d.equivalent(forward,backward,left,right)


def _iff_trans(d, first, second, a,b,c):
    h=d.assume(a)
    forward=d.disch(h,d.iff_mp(second,d.iff_mp(first,h,a,b),b,c))
    h=d.assume(c)
    backward=d.disch(h,d.iff_mp(first,d.iff_mp(second,h,b,c,reverse=True),a,b,reverse=True))
    return d.equivalent(forward,backward,a,c)


def _pair_class(kit):
    pred=lambda x,y:f"φ²({x}, {y})"
    body=lambda q:_decode_body(q,pred)
    def build(d):
        sx,sy=d.premise(0),d.premise(1)
        sp=d.inst_all(d.thm('Lean:⟨,⟩[zf]の集合性'),('a','b'))
        first=_class_member(d,body,pair('a','b'),sp)
        second=_decode_pair(d,'a','b',sx,sy,pred)
        _iff_trans(d,first,second,f"{pair('a','b')} ∈ ({{|}} q. ({body('q')}))",body(pair('a','b')),pred('a','b'))
    return kit.prove(PAIR_CLASS,f"{pair('a','b')} ∈ ({{|}} q. ({body('q')})) ↔ ({pred('a','b')})",build,(isset('a'),isset('b')))


@dataclass(frozen=True)
class ClassExistence:
    name: str
    classes: tuple[str, ...]
    elements: tuple[str, ...]
    kind: str

    remarks: str | None = None

    def permuted_triple(self, a, b, c):
        if self.kind == 'cycle': return pair(pair(b,c),a)
        if self.kind == 'transpose': return pair(pair(a,c),b)
        raise ValueError(self.kind)

    def condition(self, x, y=None):
        if self.kind == 'membership': return f"{x} ∈ {y}"
        if self.kind == 'intersection': return f"{x} ∈ a ∧ {x} ∈ b"
        if self.kind == 'complement': return f"¬({x} ∈ a)"
        if self.kind == 'domain': return f"∃ y. ({isset('y')} ∧ {pair(x,'y')} ∈ a)"
        if self.kind == 'product': return f"{x} ∈ g"
        if self.kind == 'inverse': return f"{pair(y,x)} ∈ g"
        raise ValueError(self.kind)

    def element_formula(self, target):
        if self.kind in ('cycle', 'transpose'):
            a,b,c=self.elements
            body=f"{pair(pair(a,b),c)} ∈ {target} ↔ {self.permuted_triple(a,b,c)} ∈ g"
        elif len(self.elements)==2:
            x,y=self.elements
            body=f"{pair(x,y)} ∈ {target} ↔ ({self.condition(x,y)})"
        else:
            x,=self.elements
            body=f"{x} ∈ {target} ↔ ({self.condition(x)})"
        for x in reversed(self.elements): body=f"∀ {x}. {isset(x)} → ({body})"
        return body

    @property
    def statement(self):
        body=f"∃ Z. ({self.element_formula('Z')})"
        for a in reversed(self.classes): body=f"∀ {a}. ({body})"
        return body

    def witness(self):
        if self.kind in ('cycle', 'transpose'): body=_triple_body('q', self)
        elif len(self.elements)==2: body=_decode_body('q',self.condition)
        else: body=self.condition('q')
        return f"{{|}} q. ({body})"

B_AXIOMS = (
    ClassExistence('MK:B1 所属関係の類',(),('x','y'),'membership'),
    ClassExistence('MK:B2 共通部分の類',('a','b'),('x',),'intersection'),
    ClassExistence('MK:B3 補類',('a',),('x',),'complement'),
    ClassExistence('MK:B4 定義域の類',('a',),('x',),'domain'),
    ClassExistence('MK:B5 全体類との直積',('g',),('x','y'),'product'),
    ClassExistence('MK:B6 三つ組の巡回置換の類',('g',),('a','b','c'),'cycle'),
    ClassExistence('MK:B7 三つ組の後ろ二成分の転置の類',('g',),('a','b','c'),'transpose'),
)
CLASS_EXISTENCES = B_AXIOMS + (
    ClassExistence('MK:逆関係の類',('g',),('x','y'),'inverse',
                   'Mendelson, Introduction to Mathematical Logic, 4th ed., Exercise 4.5(a)。B1〜B7とは別の逆関係の類。'),
)


def _triple_body(q, spec):
    return _decode_body(q,lambda u,v:_decode_body(u,
        lambda s,t:f"{spec.permuted_triple(s,t,v)} ∈ g",('s','t')))


def _prove_class(kit,spec):
    def build(d):
        guards=[d.assume(isset(x)) for x in spec.elements]
        if spec.kind in ('cycle', 'transpose'):
            sa,sb,sc=guards
            sab=d.inst_all(d.thm('Lean:⟨,⟩[zf]の集合性'),('a','b'))
            pred=lambda u,v:_decode_body(u,lambda s,t:f"{spec.permuted_triple(s,t,v)} ∈ g",('s','t'))
            first=d.thm(PAIR_CLASS,{'φ²':(pred('u','v'),('u','v'))},
                {'a':pair('a','b'),'b':'c'},args=(sab,sc))
            second=_decode_pair(d,'a','b',sa,sb,lambda s,t:f"{spec.permuted_triple(s,t,'c')} ∈ g")
            result=_iff_trans(d,first,second,
                f"{pair(pair('a','b'),'c')} ∈ ({spec.witness()})",pred(pair('a','b'),'c'),
                f"{spec.permuted_triple('a','b','c')} ∈ g")
        elif len(spec.elements)==2:
            x,y=spec.elements
            result=d.thm(PAIR_CLASS,{'φ²':(spec.condition('u','v'),('u','v'))},
                         {'a':x,'b':y},args=tuple(guards))
        else:
            result=_class_member(d,spec.condition,spec.elements[0],guards[0])
        for variable,guard in reversed(list(zip(spec.elements,guards))):
            result=d.gen(d.disch(guard,result),variable)
        result=d.exists_intro('w',spec.element_formula('w'),spec.witness(),result)
        for variable in reversed(spec.classes): result=d.gen(result,variable)
    return kit.prove(spec.name,spec.statement,build,remarks=spec.remarks)


def _seed_lean_mk(session: Session):
    kit=_seed_axioms(session)
    if _is_complete(kit):
        return MKSummary()
    _seed_helpers(kit)
    for spec in CLASS_EXISTENCES: _prove_class(kit,spec)
    from sqlalchemy import func
    from dem.db.models import ProofStep
    total=session.scalar(select(func.count()).select_from(ProofStep).join(Proof,Proof.id==ProofStep.proof_id).join(Theorem,Theorem.id==Proof.theorem_id).join(Namespace,Theorem.namespace_id==Namespace.id).where(Namespace.name==MK_NAMESPACE))
    if total > 1500: raise ValueError(f"STOP: MK proofs total {total} steps, exceeding 1500")
    if not _is_complete(kit):
        raise ValueError("MK branch did not reach proven/verified completion")
    return MKSummary()


@dataclass(frozen=True)
class MKSummary:
    axiom_names: tuple[str, ...] = tuple(name for name, _ in MK_AXIOMS)
    theorem_names: tuple[str, ...] = tuple(spec.name for spec in CLASS_EXISTENCES)
    helper_names: tuple[str, ...] = (FINITE_MEMBER, LEFT_INJECTIVE, RIGHT_INJECTIVE, PAIR_CLASS)


def _expected_theorems():
    pred=lambda a,b:f"φ²({a}, {b})"
    body=lambda q:_decode_body(q,pred)
    return (
        (FINITE_MEMBER, f"z ∈ {finite('a','b')} ↔ (z = a ∨ z = b)", (isset('z'),)),
        (LEFT_INJECTIVE, 'c = a', (isset('a'), isset('c'), f"{pair('a','b')} = {pair('c','d')}")),
        (RIGHT_INJECTIVE, 'd = b', (isset('b'), isset('d'), f"{pair('a','b')} = {pair('a','d')}")),
        (PAIR_CLASS, f"{pair('a','b')} ∈ ({{|}} q. ({body('q')})) ↔ ({pred('a','b')})", (isset('a'),isset('b'))),
        *((spec.name,spec.statement,()) for spec in CLASS_EXISTENCES),
    )


def _is_complete(kit):
    base=kit.axioms.get_system_by_name(LEAN_FOUNDATION)
    complete=_axiom_contract(kit,{a.id for a in kit.axioms.list_system_members(base.id)})
    for name, statement, premises in _expected_theorems():
        theorem=kit.session.scalar(select(Theorem).join(Namespace).where(
            Namespace.name==MK_NAMESPACE,Theorem.name==name))
        if theorem is None:
            complete=False
            continue
        actual=kit.formulas.get(theorem.conclusion_formula_id).hash
        actual_premises=[kit.formulas.get(fid).hash for fid in kit.session.scalars(
            select(TheoremPremise.formula_id).where(TheoremPremise.theorem_id==theorem.id).order_by(TheoremPremise.ord))]
        if actual!=_expected_hash(kit,statement) or actual_premises!=[_expected_hash(kit,p) for p in premises]:
            raise ValueError(f"existing MK theorem {name!r} has a different statement")
        verified=kit.verified_proof(theorem)
        if theorem.status=='proven' and verified is None:
            raise ValueError(f"proven MK theorem {name!r} has no verified proof")
        if theorem.status!='proven' or verified is None:complete=False
    return complete


def _axiom_contract(kit, base_ids):
    """Read-only preflight, including the incomplete but legitimate seed states."""
    complete=True
    ids=set()
    for name, text in MK_AXIOMS:
        axiom=kit.session.scalar(select(Axiom).join(Namespace).where(
            Namespace.name==MK_NAMESPACE,Axiom.name==name))
        if axiom is None:
            complete=False
            continue
        ids.add(axiom.id)
        if kit.formulas.get(axiom.formula_id).hash!=_expected_hash(kit,text):
            raise ValueError(f"existing MK axiom {name!r} has a different formula")
        record=kit.session.get(AxiomRecord,axiom.id)
        if record is None:complete=False
        elif record.foundation_version!=MK_VERSION:
            raise ValueError("existing MK axiom has a different foundation version")
    system=kit.session.scalar(select(AxiomSystem).where(AxiomSystem.name==MK_SYSTEM))
    if system is None:return False
    present={a.id for a in kit.axioms.list_system_members(system.id)}
    if present-(base_ids|ids):raise ValueError("existing MK system has unexpected members")
    return complete and present==base_ids|ids


def seed_lean_mk(session: Session) -> MKSummary:
    """Extend exactly the completed vocabulary branch, atomically and idempotently."""
    with session.begin_nested():
        return _seed_lean_mk(session)
