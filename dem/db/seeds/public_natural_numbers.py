"""Independent von Neumann natural numbers, using only the public ZF layer."""
from sqlalchemy import select
from dem.db.models import Symbol
from dem.services.symbol import SymbolService
from dem.services.formula import FormulaService
from dem.services.definition import DefinitionService, DefinitionPublicIdKeys
from dem.types import FunctionDefinitionInput, SymbolTypeName
from dem.db.seeds.public_relation_proofs import RelationProofs
from dem.db.seeds.public_set_tools import PEIRCE, completed
from dem.db.seeds.public_zfc import THEOREM_NAMES as ZF
from dem.db.seeds.public_natural_numbers_data import STATEMENTS

# The least closed graph is obtained by separation inside ω × X.
H = ('IsSet(X)', 'a ∈ X', 'IsMap(g, X, X)')
BASE = '⟨,⟩(0, a)'
CARTESIAN_DOMAIN = '(ω × X)'


def edge(u, x='x', y='y'):
    return f'⟨,⟩({x}, {y}) ∈ {u}'


def next_edge(u, x='x', y='y'):
    return edge(u, f'succ({x})', f'ev(g, {y})')


def closed(u):
    return (f'{edge(u, "0", "a")} ∧ '
            f'(∀ x. ∀ y. (x ∈ ω → y ∈ X → {edge(u)} → {next_edge(u)}))')


def in_all(q):
    return f'∀ u. (IsSet(u) → ({closed("u")}) → {q} ∈ u)'


GRAPH = f'({{|}} q. (q ∈ {CARTESIAN_DOMAIN} ∧ ({in_all("q")})))'
STEP = '∀ n. (n ∈ ω → ev(f, succ(n)) = ev(g, ev(f, n)))'
EQUATIONS = f'ev(f, 0) = a ∧ ({STEP})'
PROPERTY = f'IsMap(f, ω, X) ∧ ({EQUATIONS})'
REC = 'rec(X, a, g)'
RECURSION_DEFINITION = (
    'rec', ('X', 'a', 'g'),
    f'{{|}} q. (∃ f. (IsMap(f, ω, X) ∧ (({EQUATIONS}) ∧ q ∈ f)))',
    r'\operatorname{rec}_{#1}\left(#2, #3\right)',
)


def fiber(q, n='n', b='b'):
    return f'∀ z. (z ∈ X → {q} = ⟨,⟩({n}, z) → z = {b})'


def value(n='n', b='b'):
    return f'{b} ∈ X ∧ {edge(GRAPH, n, b)}'


def total(n='n'):
    return f'∃! b. ({value(n)})'


RECURSION_STATEMENTS = {
    'set': ('再帰グラフの集合性', H, f'IsSet({GRAPH})'),
    'bound': ('再帰グラフの範囲', H, f'{GRAPH} ⊂ {CARTESIAN_DOMAIN}'),
    'least': ('再帰グラフの最小性', (*H, 'IsSet(f)', closed('f')), f'{GRAPH} ⊂ f'),
    'zero': ('再帰グラフの零の対', H, edge(GRAPH, '0', 'a')),
    'step': ('再帰グラフの後続の対', (*H, 'x ∈ ω', 'y ∈ X', edge(GRAPH)), next_edge(GRAPH)),
    'restrict': ('再帰グラフ上の帰納法',
                 (*H, f'φ¹({BASE})',
                  f'∀ x. ∀ y. (x ∈ ω → y ∈ X → {edge(GRAPH)} → φ¹(⟨,⟩(x, y)) → φ¹(⟨,⟩(succ(x), ev(g, y))))'),
                 f'∀ q. (q ∈ {GRAPH} → φ¹(q))'),
    'zero_fiber': ('再帰グラフの零の値の一意性', H, f'∀ q. (q ∈ {GRAPH} → ({fiber("q", "0", "a")}))'),
    'step_fiber': ('再帰グラフの後続の値の一意性',
                   (*H, 'n ∈ ω', 'b ∈ X', f'∀ q. (q ∈ {GRAPH} → ({fiber("q")}))'),
                   f'∀ q. (q ∈ {GRAPH} → ({fiber("q", "succ(n)", "ev(g, b)")}))'),
    'total': ('再帰グラフの値の一意存在', H, f'∀ n. (n ∈ ω → ({total()}))'),
    'map': ('再帰グラフは写像', H, f'IsMap({GRAPH}, ω, X)'),
    'equations': ('再帰グラフの値の等式', H, EQUATIONS.replace('ev(f,', f'ev({GRAPH},')),
    'closed': ('再帰の等式を満たす写像の閉性', (*H, 'IsMap(f, ω, X)', EQUATIONS), closed('f')),
    'equal': ('再帰の等式を満たす写像と最小グラフ', (*H, 'IsMap(f, ω, X)', EQUATIONS), f'f = {GRAPH}'),
    'R1': ('再帰定理', H, f'∃! f. ({PROPERTY})'),
    'rec_equal': ('再帰写像と最小グラフ', H, f'{REC} = {GRAPH}'),
    'R2': ('再帰写像は写像', H, f'IsMap({REC}, ω, X)'),
    'R3': ('再帰写像の零での値', H, f'ev({REC}, 0) = a'),
    'R4': ('再帰写像の後続での値', (*H, 'n ∈ ω'),
           f'ev({REC}, succ(n)) = ev(g, ev({REC}, n))'),
    'R5': ('再帰写像の一意性', (*H, 'IsMap(f, ω, X)', EQUATIONS), f'f = {REC}'),
}
RECURSION_STATEMENTS = {
    key: ('自然数:' + name, premises, conclusion)
    for key, (name, premises, conclusion) in RECURSION_STATEMENTS.items()
}


DEFINITIONS = (
    ('0', (), '∅', '0'),
    ('succ', ('a',), '{|} w. (w ∈ a ∨ w = a)', r'\operatorname{succ}(#1)'),
    ('ω', (), '{|} n. (∀ u. (IsSet(u) → (∅ ∈ u ∧ (∀ z. (z ∈ u → succ(z) ∈ u))) → n ∈ u))', r'\omega'),
    RECURSION_DEFINITION,
)


THEOREM_NAMES = tuple(name for name, _, _ in (*STATEMENTS.values(), *RECURSION_STATEMENTS.values()))
AXIOM_NAMES = tuple(f"{name} 定義公理" for name, *_ in DEFINITIONS)


def seed_public_natural_numbers(session):
    if completed(session, THEOREM_NAMES, AXIOM_NAMES, (), tuple(name for name, *_ in DEFINITIONS)):
        return
    register_definitions(session)
    proofs = NaturalProofs(session)
    proofs.seed_successor()
    proofs.seed_infinity()
    proofs.seed_induction()
    proofs.seed_peano()
    proofs.seed_order()
    proofs.seed_strong_induction()
    RecursionProofs(session).seed_recursion()


def register_definitions(session):
    ss, fs = SymbolService(session), FormulaService(session)
    for name in ('n',):
        if session.scalar(select(Symbol).where(Symbol.name == name)) is None:
            ss.register(name, ss.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value).id,
                        0, public_id_key='dem.foundation.logic::'+name)
    ds = DefinitionService(session, authoring_via='seed')
    for name, params, body, latex in DEFINITIONS:
        key = 'dem.public.natural-numbers::'+name
        ds.register(FunctionDefinitionInput(name, tuple(ss.get_by_name(p).id for p in params),
                    fs.register(fs.parse_text(body)[0]).id, latex_template=latex),
                    public_id_keys=DefinitionPublicIdKeys(key, key, key))


class NaturalProofs(RelationProofs):
    extra_logic = {'peirce': PEIRCE}

    def __init__(self, session):
        super().__init__(session, 'natural-numbers')

    def succ(self, a): return self.op('succ', a)
    def nat(self, a): return self.member(a, self.atom('ω'))
    def inductive(self, a):
        z = self.atom('z')
        return self.conj(self.member(self.atom('∅'), a), self.all('z', self.imp(self.member(z,a), self.member(self.succ(z),a))))
    def universal(self, n):
        u = self.atom('u')
        return self.all('u', self.imp(self.isset(u),self.imp(self.inductive(u),self.member(n,u))))
    def begin_natural(self, index):
        _, premises, _ = STATEMENTS[index]
        return self.start(tuple(map(self.parse, premises)))

    def theorem(self, index):
        name, premises, conclusion = STATEMENTS[index]
        return self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))

    def nt(self, index, *args, props=None, **terms):
        return self.cite(STATEMENTS[index][0], props=props, terms=terms, args=args)
    def purity(self, mem):
        a,b = self.parts(self.tokens(mem))
        return self.mp(self.uis(self.ax('ZF純粋性公理'),a,b),mem)
    def membership_exists(self, mem):
        a,b = self.parts(self.tokens(mem))
        return self.ei(mem,'w',self.member(a,self.atom('w')),b)
    def comp_membership(self, body, variable, set_comp, term):
        return self.ui(self.mp(self.ax('ZF内包項所属公理図式',{'φ¹':(body,(variable,))}),set_comp),term)
    def equivalent_comps(self, body1, body2, variable, equivalence):
        return self.mp(self.ax('ZF内包項外延性公理図式',{'φ¹':(body1,(variable,)),'ψ¹':(body2,(variable,))}),equivalence)

    def seed_successor(self):
        a,x,w,v = [self.atom(n) for n in ('a','x','w','v')]
        single,pair = self.single(a),self.unordered(a,self.single(a))
        union_body = self.some('w',self.conj(self.member(w,pair),self.member(x,w)))
        body = self.disj(self.member(x,a),self.eq(x,a))
        sa, = self.begin_natural("A1")
        s_single=self.set_single(a)
        ex=self.assume(union_body)
        witness=self.assume(self.opened(union_body,'w'))
        wp,xw=self.left(witness),self.right(witness)
        choices=self.iff_out(self.pmem(sa,s_single,w),wp)
        branches=[]
        for target in (a,single):
            e=self.assume(self.eq(w,target))
            xt=self.transport(e,xw,'v',self.member(x,v))
            if target==a: result=self.or_in(xt,self.eq(x,a))
            else: result=self.or_in(self.iff_out(self.smem(sa,x),xt),self.member(x,a),True)
            branches.append(self.close(e,result))
        forward=self.close(ex,self.ee(ex,'w',witness,self.cases(choices,*branches)))
        d=self.assume(body); branches=[]
        for is_equal in (False,True):
            premise=self.assume(self.eq(x,a) if is_equal else self.member(x,a))
            target=single if is_equal else a
            xt=self.iff_out(self.smem(sa,x),premise,True) if is_equal else premise
            disj=self.or_in(self.refl(target),self.eq(target,a) if is_equal else self.eq(target,single),is_equal)
            tp=self.iff_out(self.pmem(sa,s_single,target),disj,True)
            existential=self.ei(self.pair(tp,xt),'w',self.conj(self.member(w,pair),self.member(x,w)),target)
            branches.append(self.close(premise,existential))
        reverse=self.close(d,self.cases(d,*branches))
        self.gen(self.iff_in(forward,reverse),'x')
        self.theorem("A1")

        sa, = self.begin_natural(1)
        equivalence=self.nt("A1",sa,a=a)
        equal=self.equivalent_comps(union_body,body,'x',equivalence)
        union_set=self.mp(self.ui(self.ax('ZF和集合公理'),pair),self.set_pair(a,single))
        comp_set=self.transport(equal,union_set,'v',self.isset(v))
        self.transport(self.sym(self.definition('succ',a)),comp_set,'v',self.isset(v))
        self.theorem(1)

        sa, = self.begin_natural(2)
        definition=self.definition('succ',a)
        comp_set=self.transport(definition,self.nt(1,sa,a=a),'v',self.isset(v))
        raw=self.comp_membership(body,'x',comp_set,x)
        mem=self.assume(self.member(x,self.succ(a)))
        expanded=self.transport(definition,mem,'v',self.member(x,v))
        forward=self.close(mem,self.right(self.iff_out(raw,expanded)))
        d=self.assume(body)
        xa=self.assume(self.member(x,a)); left=self.close(xa,self.membership_exists(xa))
        eq=self.assume(self.eq(x,a))
        right=self.close(eq,self.transport(self.sym(eq),self.element(sa),'v',self.exists_member(v)))
        element=self.cases(d,left,right)
        expanded=self.iff_out(raw,self.pair(element,d),True)
        reverse=self.close(d,self.transport(self.sym(definition),expanded,'v',self.member(x,v)))
        self.gen(self.iff_in(forward,reverse),'x')
        self.theorem(2)

        sa, = self.begin_natural(3)
        raw=self.ui(self.nt(2,sa,a=a),a)
        self.iff_out(raw,self.or_in(self.refl(a),self.member(a,a),True),True)
        self.theorem(3)

    def seed_infinity(self):
        u,z,n,x,v = [self.atom(k) for k in ('u','z','n','x','v')]
        self.start()
        infinity=self.ax('ZF無限公理')
        witness=self.assume(self.opened(self.tokens(infinity),'u'))
        su,ind=self.left(witness),self.right(witness)
        zero,closure=self.left(ind),self.right(ind)
        zin=self.assume(self.member(z,u))
        rawsucc=self.mp(self.ui(closure,z),zin)
        succin=self.transport(self.sym(self.definition('succ',z)),rawsucc,'v',self.member(v,u))
        closed=self.gen(self.close(zin,succin),'z')
        inductive=self.pair(zero,closed)
        body=self.conj(self.isset(u),self.inductive(u))
        existential=self.ei(self.pair(su,inductive),'u',body,u)
        self.ee(infinity,'u',witness,existential)
        self.theorem("A2")

        self.start()
        infinity=self.nt("A2")
        witness=self.assume(self.opened(self.tokens(infinity),'u'))
        su,iu=self.left(witness),self.right(witness)
        universal=self.universal(n)
        q=self.assume(universal)
        nin=self.apply(self.ui(q,u),su,iu)
        forward=self.close(q,self.pair(nin,q))
        intersection=self.conj(self.member(n,u),universal)
        both=self.assume(intersection); reverse=self.close(both,self.right(both))
        equality=self.equivalent_comps(universal,intersection,'n',self.gen(self.iff_in(forward,reverse),'n'))
        sep=self.mp(self.ui(self.ax('ZF分出公理図式',{'φ¹':(universal,('n',))}),u),su)
        comp_set=self.transport(self.sym(equality),sep,'v',self.isset(v))
        omega=self.transport(self.sym(self.definition('ω')),comp_set,'v',self.isset(v))
        self.ee(infinity,'u',witness,omega); self.theorem(4)

        self.start()
        defined=self.definition('ω')
        comp_set=self.transport(defined,self.nt(4),'v',self.isset(v))
        raw=self.comp_membership(self.universal(x),'x',comp_set,n)
        mem=self.assume(self.nat(n))
        expanded=self.transport(defined,mem,'v',self.member(n,v))
        forward=self.close(mem,self.right(self.iff_out(raw,expanded)))
        q=self.assume(self.universal(n))
        infinity=self.nt("A2")
        witness=self.assume(self.opened(self.tokens(infinity),'u'))
        nin=self.apply(self.ui(q,u),self.left(witness),self.right(witness))
        element=self.ee(infinity,'u',witness,self.membership_exists(nin))
        expanded=self.iff_out(raw,self.pair(element,q),True)
        reverse=self.close(q,self.transport(self.sym(defined),expanded,'v',self.member(n,v)))
        self.gen(self.iff_in(forward,reverse),'n'); self.theorem(5)

        su, empty_in, closed = self.begin_natural(6)
        iu=self.pair(empty_in,closed)
        nw=self.assume(self.nat(n))
        q=self.iff_out(self.ui(self.nt(5),n),nw)
        result=self.apply(self.ui(q,u),su,iu)
        self.subset_in(self.atom('ω'),u,self.gen(self.close(nw,result),'n'))
        self.theorem(6)

        self.start()
        su=self.assume(self.isset(u)); iu=self.assume(self.inductive(u))
        q=self.gen(self.close_many([su,iu],self.left(iu)),'u')
        zero=self.atom('0'); empty=self.atom('∅')
        mem=self.iff_out(self.ui(self.nt(5),empty),q,True)
        self.transport(self.sym(self.definition('0')),mem,'v',self.nat(v)); self.theorem(7)

        nw, = self.begin_natural(8)
        su=self.assume(self.isset(u)); iu=self.assume(self.inductive(u))
        q=self.iff_out(self.ui(self.nt(5),n),nw)
        nin=self.apply(self.ui(q,u),su,iu)
        snin=self.mp(self.ui(self.right(iu),n),nin)
        allu=self.gen(self.close_many([su,iu],snin),'u')
        self.iff_out(self.ui(self.nt(5),self.succ(n)),allu,True)
        self.theorem(8)

        nw, = self.begin_natural(9)
        self.purity(nw)
        self.theorem(9)
    def seed_induction(self):
        n,x,z,v=[self.atom(k) for k in ('n','x','z','v')]
        zero,empty,omega=[self.atom(k) for k in ('0','∅','ω')]
        phi=lambda a:self.op('φ¹',a)
        predicate=self.conj(self.nat(x),phi(x)); subset=self.comp('x',predicate)
        base, step = self.begin_natural(10)
        set_sub=self.mp(self.ui(self.ax('ZF分出公理図式',{'φ¹':(phi(x),('x',))}),omega),self.nt(4))
        in_zero=self.nt(7)
        zero_element=self.membership_exists(in_zero)
        raw=self.comp_membership(predicate,'x',set_sub,zero)
        zero_sub=self.iff_out(raw,self.pair(zero_element,self.pair(in_zero,base)),True)
        empty_sub=self.transport(self.definition('0'),zero_sub,'v',self.member(v,subset))
        mem=self.assume(self.member(z,subset))
        raw=self.comp_membership(predicate,'x',set_sub,z)
        content=self.right(self.iff_out(raw,mem))
        znat,zphi=self.left(content),self.right(content)
        snat=self.nt(8,znat,n=z)
        sphi=self.apply(self.ui(step,z),znat,zphi)
        sraw=self.comp_membership(predicate,'x',set_sub,self.succ(z))
        smem=self.iff_out(sraw,self.pair(self.membership_exists(snat),self.pair(snat,sphi)),True)
        closed=self.gen(self.close(mem,smem),'z')
        minimum=self.nt(6,set_sub,empty_sub,closed,u=subset)
        nw=self.assume(self.nat(n))
        nsub=self.subset_at(minimum,n,nw)
        nraw=self.comp_membership(predicate,'x',set_sub,n)
        pn=self.right(self.right(self.iff_out(nraw,nsub)))
        self.gen(self.close(nw,pn),'n')
        self.theorem(10)

    def induct(self, body, base, step):
        return self.nt(10,base,step,props={'φ¹':(body,('n',))})
    def successor_mem(self, na, x):
        a=self.parts(self.tokens(na))[0]
        sa=self.nt(9,na,n=a)
        return self.ui(self.nt(2,sa,a=a),x)
    def into_successor(self, na, mem):
        x,a=self.parts(self.tokens(mem))
        return self.iff_out(self.successor_mem(na,x),self.or_in(mem,self.eq(x,a)),True)
    def self_successor(self, na):
        a=self.parts(self.tokens(na))[0]
        return self.nt(3,self.nt(9,na,n=a),a=a)
    def zero_false(self, mem):
        x,_=self.parts(self.tokens(mem)); v=self.atom('v')
        mem=self.transport(self.definition('0'),mem,'v',self.member(x,v))
        return self.not_out(self.ui(self.cite(ZF[12]),x),mem)
    def explode(self, contradiction, target):
        return self.mp(self.ax('false',{'φ':target}),contradiction)
    def replace(self, body, **terms):
        from dem.services.proof import apply_substitution_pure
        return apply_substitution_pure(body,{}, {self.symbols[n].id:a for n,a in terms.items()},self.meta)
    def induction_step(self, nn, ih, result):
        return self.gen(self.close_many([nn,ih],result),'n')

    def seed_peano(self):
        n,k,x,y,v=[self.atom(k) for k in ('n','k','x','y','v')]
        zero=self.atom('0'); sn=self.succ(n)
        nn, = self.begin_natural(11)
        eq=self.assume(self.eq(sn,zero))
        mem=self.transport(eq,self.self_successor(nn),'v',self.member(n,v))
        self.not_in(self.close(eq,self.zero_false(mem)))
        self.theorem(11)

        premise, = self.begin_natural(12)
        body=self.disj(self.eq(n,zero),self.some('k',self.conj(self.nat(k),self.eq(n,self.succ(k)))))
        base=self.or_in(self.refl(zero),self.parts(self.replace(body,n=zero))[1])
        nn=self.assume(self.nat(n)); ih=self.assume(body)
        exbody=self.conj(self.nat(k),self.eq(sn,self.succ(k)))
        witness=self.ei(self.pair(nn,self.refl(sn)),'k',exbody,n)
        result=self.or_in(witness,self.eq(sn,zero),True)
        alln=self.induct(body,base,self.induction_step(nn,ih,result))
        self.mp(self.ui(alln,n),premise)
        self.theorem(12)

        premise, = self.begin_natural(13)
        body=self.all('x',self.all('y',self.imp(self.member(x,y),self.imp(self.member(y,n),self.member(x,n)))))
        xy=self.assume(self.member(x,y)); yz=self.assume(self.member(y,zero))
        base=self.gen(self.gen(self.close_many([xy,yz],self.explode(self.zero_false(yz),self.member(x,zero))),'y'),'x')
        nn=self.assume(self.nat(n)); ih=self.assume(body)
        xy=self.assume(self.member(x,y)); ysn=self.assume(self.member(y,sn))
        choices=self.iff_out(self.successor_mem(nn,y),ysn)
        yn=self.assume(self.member(y,n))
        xn=self.apply(self.uis(ih,x,y),xy,yn)
        left=self.close(yn,self.into_successor(nn,xn))
        eq=self.assume(self.eq(y,n)); xn=self.transport(eq,xy,'v',self.member(x,v))
        right=self.close(eq,self.into_successor(nn,xn))
        result=self.gen(self.gen(self.close_many([xy,ysn],self.cases(choices,left,right)),'y'),'x')
        alln=self.induct(body,base,self.induction_step(nn,ih,result))
        self.mp(self.ui(alln,n),premise)
        self.theorem(13)

        premise, = self.begin_natural(14)
        body=self.neg(self.member(n,n))
        zz=self.assume(self.member(zero,zero)); base=self.not_in(self.close(zz,self.zero_false(zz)))
        nn=self.assume(self.nat(n)); ih=self.assume(body)
        ss=self.assume(self.member(sn,sn)); choices=self.iff_out(self.successor_mem(nn,sn),ss)
        snn=self.assume(self.member(sn,n))
        trans=self.nt(13,nn,n=n)
        self_in=self.apply(self.uis(trans,n,sn),self.self_successor(nn),snn)
        left=self.close(snn,self.not_out(ih,self_in))
        equal=self.assume(self.eq(sn,n))
        self_in=self.transport(equal,self.self_successor(nn),'v',self.member(n,v))
        right=self.close(equal,self.not_out(ih,self_in))
        result=self.not_in(self.close(ss,self.cases(choices,left,right)))
        alln=self.induct(body,base,self.induction_step(nn,ih,result))
        self.mp(self.ui(alln,n),premise)
        self.theorem(14)

        mm, nn, eq = self.begin_natural(15)
        msn=self.transport(eq,self.self_successor(mm),'v',self.member(k,v))
        nsm=self.transport(self.sym(eq),self.self_successor(nn),'v',self.member(n,v))
        mchoice=self.iff_out(self.successor_mem(nn,k),msn)
        nchoice=self.iff_out(self.successor_mem(mm,n),nsm)
        mn=self.assume(self.member(k,n)); nm=self.assume(self.member(n,k))
        self_in=self.apply(self.uis(self.nt(13,nn,n=n),n,k),nm,mn)
        false=self.not_out(self.nt(14,nn,n=n),self_in)
        left=self.close(nm,self.explode(false,self.eq(k,n)))
        equal=self.assume(self.eq(n,k)); right=self.close(equal,self.sym(equal))
        branch=self.close(mn,self.cases(nchoice,left,right))
        equal=self.assume(self.eq(k,n)); other=self.close(equal,equal)
        self.cases(mchoice,branch,other)
        self.theorem(15)

        premise, = self.begin_natural(16); body=self.all('x',self.imp(self.member(x,n),self.nat(x)))
        xz=self.assume(self.member(x,zero))
        base=self.gen(self.close(xz,self.explode(self.zero_false(xz),self.nat(x))),'x')
        nn=self.assume(self.nat(n)); ih=self.assume(body)
        xs=self.assume(self.member(x,sn)); choices=self.iff_out(self.successor_mem(nn,x),xs)
        xn=self.assume(self.member(x,n)); left=self.close(xn,self.mp(self.ui(ih,x),xn))
        equal=self.assume(self.eq(x,n)); right=self.close(equal,self.transport(self.sym(equal),nn,'v',self.nat(v)))
        result=self.gen(self.close(xs,self.cases(choices,left,right)),'x')
        alln=self.induct(body,base,self.induction_step(nn,ih,result))
        pointwise=self.mp(self.ui(alln,n),premise)
        self.subset_in(n,self.atom('ω'),pointwise)
        self.theorem(16)

        premise, = self.begin_natural(17); body=self.disj(self.eq(n,zero),self.member(zero,n))
        base=self.or_in(self.refl(zero),self.member(zero,zero))
        nn=self.assume(self.nat(n)); ih=self.assume(body)
        equal=self.assume(self.eq(n,zero))
        zin=self.transport(equal,self.self_successor(nn),'v',self.member(v,sn))
        left=self.close(equal,zin)
        zn=self.assume(self.member(zero,n)); right=self.close(zn,self.into_successor(nn,zn))
        result=self.or_in(self.cases(ih,left,right),self.eq(sn,zero),True)
        alln=self.induct(body,base,self.induction_step(nn,ih,result))
        self.mp(self.ui(alln,n),premise)
        self.theorem(17)

    def seed_order(self):
        n,k,v=[self.atom(k) for k in ('n','k','v')]; zero=self.atom('0'); sn=self.succ(n); sm=self.succ(k)
        mm, premise, before = self.begin_natural(18)
        body=self.imp(self.member(k,n),self.disj(self.member(sm,n),self.eq(sm,n)))
        mz=self.assume(self.member(k,zero))
        base=self.close(mz,self.explode(self.zero_false(mz),self.parts(self.replace(body,n=zero))[1]))
        nn=self.assume(self.nat(n)); ih=self.assume(body)
        msn=self.assume(self.member(k,sn)); choices=self.iff_out(self.successor_mem(nn,k),msn)
        mn=self.assume(self.member(k,n)); sch=self.mp(ih,mn)
        smn=self.assume(self.member(sm,n)); sl=self.close(smn,self.into_successor(nn,smn))
        eq=self.assume(self.eq(sm,n)); sr=self.close(eq,self.transport(self.sym(eq),self.self_successor(nn),'v',self.member(v,sn)))
        left=self.close(mn,self.or_in(self.cases(sch,sl,sr),self.eq(sm,sn)))
        eq=self.assume(self.eq(k,n))
        same=self.transport(eq,self.refl(sm),'v',self.eq(sm,self.succ(v)))
        right=self.close(eq,self.or_in(same,self.member(sm,sn),True))
        result=self.close(msn,self.cases(choices,left,right))
        alln=self.induct(body,base,self.induction_step(nn,ih,result))
        self.apply(self.ui(alln,n),premise,before)
        self.theorem(18)

        m_premise, n_premise = self.begin_natural(19)
        comparison=lambda a,b:self.disj(self.member(a,b),self.disj(self.eq(a,b),self.member(b,a)))
        body=self.all('k',self.imp(self.nat(k),comparison(n,k)))
        mm=self.assume(self.nat(k)); choices=self.nt(17,mm,n=k)
        eq=self.assume(self.eq(k,zero))
        left=self.close(eq,self.or_in(self.or_in(self.sym(eq),self.member(k,zero)),self.member(zero,k),True))
        zm=self.assume(self.member(zero,k)); right=self.close(zm,self.or_in(zm,self.disj(self.eq(zero,k),self.member(k,zero))))
        base=self.gen(self.close(mm,self.cases(choices,left,right)),'k')
        nn=self.assume(self.nat(n)); ih=self.assume(body); mm=self.assume(self.nat(k))
        choices=self.mp(self.ui(ih,k),mm)
        nm=self.assume(self.member(n,k)); nextchoice=self.nt(18,nn,mm,nm,k=n,n=k)
        snm=self.assume(self.member(sn,k)); l=self.close(snm,self.or_in(snm,self.disj(self.eq(sn,k),self.member(k,sn))))
        eq=self.assume(self.eq(sn,k)); r=self.close(eq,self.or_in(self.or_in(eq,self.member(k,sn)),self.member(sn,k),True))
        left=self.close(nm,self.cases(nextchoice,l,r))
        other=self.assume(self.disj(self.eq(n,k),self.member(k,n)))
        eq=self.assume(self.eq(n,k)); msn=self.transport(eq,self.self_successor(nn),'v',self.member(v,sn))
        l=self.close(eq,msn)
        mn=self.assume(self.member(k,n)); r=self.close(mn,self.into_successor(nn,mn))
        msn=self.cases(other,l,r)
        right=self.close(other,self.or_in(self.or_in(msn,self.eq(sn,k),True),self.member(sn,k),True))
        result=self.gen(self.close(mm,self.cases(choices,left,right)),'k')
        alln=self.induct(body,base,self.induction_step(nn,ih,result))
        self.mp(self.ui(self.mp(self.ui(alln,k),m_premise),n),n_premise)
        self.theorem(19)

    def seed_strong_induction(self):
        n,k,v=[self.atom(k) for k in ('n','k','v')]; zero=self.atom('0'); sn=self.succ(n)
        phi=lambda a:self.op('φ¹',a)
        body=self.all('k',self.imp(self.member(k,n),phi(k)))
        hypothesis, = self.begin_natural(20)
        mz=self.assume(self.member(k,zero))
        base=self.gen(self.close(mz,self.explode(self.zero_false(mz),phi(k))),'k')
        nn=self.assume(self.nat(n)); ih=self.assume(body)
        msn=self.assume(self.member(k,sn)); choices=self.iff_out(self.successor_mem(nn,k),msn)
        mn=self.assume(self.member(k,n)); left=self.close(mn,self.mp(self.ui(ih,k),mn))
        equal=self.assume(self.eq(k,n)); pn=self.apply(self.ui(hypothesis,n),nn,ih)
        right=self.close(equal,self.transport(self.sym(equal),pn,'v',phi(v)))
        result=self.gen(self.close(msn,self.cases(choices,left,right)),'k')
        alln=self.induct(body,base,self.induction_step(nn,ih,result))
        nn=self.assume(self.nat(n)); bounded=self.mp(self.ui(alln,n),nn)
        result=self.apply(self.ui(hypothesis,n),nn,bounded)
        self.gen(self.close(nn,result),'n')
        self.theorem(20)

        exists, = self.begin_natural(21)
        minimum_body=self.conj(self.nat(n),self.conj(phi(n),self.all('k',self.imp(self.member(k,n),self.neg(phi(k))))))
        minimum=self.some('n',minimum_body)
        no_min=self.assume(self.imp(minimum,self.atom('⊥')))
        nn=self.assume(self.nat(n))
        lower=self.assume(self.all('k',self.imp(self.member(k,n),self.neg(phi(k)))))
        pn=self.assume(phi(n))
        witness=self.ei(self.pair(nn,self.pair(pn,lower)),'n',minimum_body,n)
        no_phi=self.not_in(self.close(pn,self.mp(no_min,witness)))
        premise=self.gen(self.close_many([nn,lower],no_phi),'n')
        all_not=self.nt(20,premise,props={'φ¹':(self.neg(phi(n)),('n',))})
        witness=self.assume(self.opened(self.tokens(exists),'n'))
        contradiction=self.not_out(self.mp(self.ui(all_not,n),self.left(witness)),self.right(witness))
        contradiction=self.ee(exists,'n',witness,contradiction)
        conditional=self.close(no_min,self.explode(contradiction,minimum))
        self.mp(self.ax('peirce',{'φ':minimum,'ψ':self.atom('⊥')}),conditional)
        self.theorem(21)


class RecursionProofs(NaturalProofs):
    extra_logic = {}

    def __init__(self, session):
        super().__init__(session)
        self.X, self.a, self.g, self.zero, self.omega = map(self.atom, ('X', 'a', 'g', '0', 'ω'))
        self.G = self.parse(GRAPH)
        self.cartesian_domain = self.parse(CARTESIAN_DOMAIN)

    def begin_recursion(self, key):
        _, premises, _ = RECURSION_STATEMENTS[key]
        indices = self.start(tuple(map(self.parse, premises)))
        self.h = indices[:3]
        return indices[3:]

    def end_recursion(self, key):
        name, premises, conclusion = RECURSION_STATEMENTS[key]
        self.finish(name, self.parse(conclusion), premises=tuple(map(self.parse, premises)))

    def rt(self, key, *args, props=None, **terms):
        return self.cite(RECURSION_STATEMENTS[key][0], props=props, terms=terms, args=(*self.h, *args))

    def evaluation(self, x):
        return self.op('ev', self.g, x)

    def graph_edge(self, u, x, y):
        return self.member(self.ordered(x, y), u)

    def next_pair(self, x, y):
        return self.ordered(self.succ(x), self.evaluation(y))

    def value_in_X(self, y, membership):
        sx, _, map_g = self.h
        return self.left(self.named(34, sx, sx, map_g, membership, f=self.g, Y=self.X, x=y))

    def cartesian_domain_set(self):
        return self.named(9, self.nt(4), self.h[0], X=self.omega, Y=self.X)

    def pair_in_product(self, x, y, nat, in_X):
        equiv = self.named(11, self.nt(4), self.h[0], self.purity(nat), self.purity(in_X),
                           X=self.omega, Y=self.X, a=x, b=y)
        return self.iff_out(equiv, self.pair(nat, in_X), True)

    def separation(self, domain, domain_set, variable, condition):
        rule = self.ax('ZF分出公理図式', {'φ¹': (condition, (variable,))})
        return self.mp(self.ui(rule, domain), domain_set)

    def graph_membership(self, q, graph_set):
        body = self.parse(f'q ∈ {CARTESIAN_DOMAIN} ∧ ({in_all("q")})')
        return self.comp_membership(body, 'q', graph_set, q)

    def graph_add(self, term, bounded, universal, graph_set):
        equiv = self.graph_membership(term, graph_set)
        return self.iff_out(equiv, self.pair(self.membership_exists(bounded), self.pair(bounded, universal)), True)

    def graph_contents(self, term, membership, graph_set):
        return self.right(self.iff_out(self.graph_membership(term, graph_set), membership))

    def close_edge(self, result, *assumptions):
        return self.gen(self.gen(self.close_many(assumptions, result), 'y'), 'x')

    def seed_recursion(self):
        self.seed_graph()
        self.seed_fibers()
        self.seed_map()
        self.seed_recursion_theorem()

    def seed_graph(self):
        x, y, u, q, f = map(self.atom, ('x', 'y', 'u', 'q', 'f'))
        base = self.ordered(self.zero, self.a)

        self.begin_recursion('set')
        self.separation(self.cartesian_domain, self.cartesian_domain_set(), 'q', self.parse(in_all('q')))
        self.end_recursion('set')

        self.begin_recursion('bound')
        graph_set = self.rt('set')
        belongs = self.assume(self.member(q, self.G))
        bounded = self.left(self.graph_contents(q, belongs, graph_set))
        self.subset_in(self.G, self.cartesian_domain, self.gen(self.close(belongs, bounded), 'q'))
        self.end_recursion('bound')

        set_f, closes_f = self.begin_recursion('least')
        graph_set = self.rt('set')
        belongs = self.assume(self.member(q, self.G))
        universal = self.right(self.graph_contents(q, belongs, graph_set))
        included = self.apply(self.ui(universal, f), set_f, closes_f)
        self.subset_in(self.G, f, self.gen(self.close(belongs, included), 'q'))
        self.end_recursion('least')

        self.begin_recursion('zero')
        graph_set = self.rt('set')
        set_u = self.assume(self.isset(u))
        closed_u = self.assume(self.parse(closed('u')))
        universal = self.gen(self.close_many((set_u, closed_u), self.left(closed_u)), 'u')
        bounded = self.pair_in_product(self.zero, self.a, self.nt(7), self.h[1])
        self.graph_add(base, bounded, universal, graph_set)
        self.end_recursion('zero')

        nat, in_X, edge_in = self.begin_recursion('step')
        graph_set = self.rt('set')
        old = self.ordered(x, y)
        term = self.next_pair(x, y)
        previous = self.right(self.graph_contents(old, edge_in, graph_set))
        set_u = self.assume(self.isset(u))
        closed_u = self.assume(self.parse(closed('u')))
        old_in_u = self.apply(self.ui(previous, u), set_u, closed_u)
        successor_in_u = self.apply(self.uis(self.right(closed_u), x, y), nat, in_X, old_in_u)
        universal = self.gen(self.close_many((set_u, closed_u), successor_in_u), 'u')
        bounded = self.pair_in_product(self.succ(x), self.evaluation(y),
                                       self.nt(8, nat, n=x), self.value_in_X(y, in_X))
        self.graph_add(term, bounded, universal, graph_set)
        self.end_recursion('step')


    def restricted_membership(self, condition, term, restricted_set):
        q = self.atom('q')
        body = self.conj(self.member(q, self.G), condition)
        return self.comp_membership(body, 'q', restricted_set, term)

    def add_restricted(self, condition, term, membership, property_line, restricted_set):
        equivalence = self.restricted_membership(condition, term, restricted_set)
        return self.iff_out(equivalence, self.pair(self.membership_exists(membership),
                                                  self.pair(membership, property_line)), True)

    def component_equalities(self, left_first, left_second, right_first, right_second,
                             left_nat, left_in_X, right_nat, right_in_X, equality):
        guards = tuple(self.purity(line) for line in (left_nat, left_in_X, right_nat, right_in_X))
        return self.cite(ZF[10], args=(*guards, equality),
                         terms=dict(a=left_first, b=left_second, c=right_first, d=right_second))

    def restrict_to_fiber(self, index, bound, at_zero, preserved):
        condition = self.parse(fiber('q', index, bound))
        return self.rt('restrict', at_zero, preserved, props={'φ¹': (condition, ('q',))})

    def seed_fibers(self):
        q, x, y, z, n, b, v = map(self.atom, ('q', 'x', 'y', 'z', 'n', 'b', 'v'))
        base = self.ordered(self.zero, self.a)
        phi = lambda term: self.op('φ¹', term)

        phi_zero, preserve = self.begin_recursion('restrict')
        graph_set = self.rt('set')
        restricted_set = self.separation(self.G, graph_set, 'q', phi(q))
        restricted = self.comp('q', self.conj(self.member(q, self.G), phi(q)))
        base_restricted = self.add_restricted(phi(q), base, self.rt('zero'), phi_zero, restricted_set)
        nat = self.assume(self.nat(x))
        in_X = self.assume(self.member(y, self.X))
        old_in = self.assume(self.graph_edge(restricted, x, y))
        contents = self.right(self.iff_out(
            self.restricted_membership(phi(q), self.ordered(x, y), restricted_set), old_in))
        old_in_G = self.left(contents)
        next_in_G = self.rt('step', nat, in_X, old_in_G)
        phi_next = self.apply(self.uis(preserve, x, y), nat, in_X, old_in_G, self.right(contents))
        next_in = self.add_restricted(phi(q), self.next_pair(x, y), next_in_G, phi_next, restricted_set)
        restricted_closed = self.pair(base_restricted, self.close_edge(next_in, nat, in_X, old_in))
        included = self.rt('least', restricted_set, restricted_closed, f=restricted)
        in_G = self.assume(self.member(q, self.G))
        restricted_in = self.subset_at(included, q, in_G)
        contents = self.right(self.iff_out(self.restricted_membership(phi(q), q, restricted_set), restricted_in))
        self.gen(self.close(in_G, self.right(contents)), 'q')
        self.end_recursion('restrict')

        self.begin_recursion('zero_fiber')
        zero_nat = self.nt(7)
        in_X = self.assume(self.member(z, self.X))
        equality = self.assume(self.eq(base, self.ordered(self.zero, z)))
        components = self.component_equalities(self.zero, self.a, self.zero, z,
                                              zero_nat, self.h[1], zero_nat, in_X, equality)
        zero_property = self.gen(self.close_many((in_X, equality), self.sym(self.right(components))), 'z')

        nat = self.assume(self.nat(x))
        old_value = self.assume(self.member(y, self.X))
        old_edge = self.assume(self.graph_edge(self.G, x, y))
        old_property = self.assume(self.parse(fiber('⟨,⟩(x, y)', '0', 'a')))
        candidate_value = self.assume(self.member(z, self.X))
        equality = self.assume(self.eq(self.next_pair(x, y), self.ordered(self.zero, z)))
        components = self.component_equalities(self.succ(x), self.evaluation(y), self.zero, z,
                                              self.nt(8, nat, n=x), self.value_in_X(y, old_value),
                                              zero_nat, candidate_value, equality)
        impossible = self.not_out(self.nt(11, nat, n=x), self.left(components))
        result = self.mp(self.ax('false', {'φ': self.eq(z, self.a)}), impossible)
        next_property = self.gen(self.close_many((candidate_value, equality), result), 'z')
        preserved = self.close_edge(next_property, nat, old_value, old_edge, old_property)
        self.restrict_to_fiber('0', 'a', zero_property, preserved)
        self.end_recursion('zero_fiber')

        n_nat, b_in_X, old_fiber = self.begin_recursion('step_fiber')
        zero_nat = self.nt(7)
        next_nat = self.nt(8, n_nat, n=n)
        in_X = self.assume(self.member(z, self.X))
        equality = self.assume(self.eq(base, self.ordered(self.succ(n), z)))
        components = self.component_equalities(self.zero, self.a, self.succ(n), z,
                                              zero_nat, self.h[1], next_nat, in_X, equality)
        impossible = self.not_out(self.nt(11, n_nat, n=n), self.sym(self.left(components)))
        result = self.mp(self.ax('false', {'φ': self.eq(z, self.evaluation(b))}), impossible)
        zero_property = self.gen(self.close_many((in_X, equality), result), 'z')

        nat = self.assume(self.nat(x))
        old_value = self.assume(self.member(y, self.X))
        old_edge = self.assume(self.graph_edge(self.G, x, y))
        old_property = self.assume(self.parse(fiber('⟨,⟩(x, y)', 'succ(n)', 'ev(g, b)')))
        candidate_value = self.assume(self.member(z, self.X))
        equality = self.assume(self.eq(self.next_pair(x, y), self.ordered(self.succ(n), z)))
        components = self.component_equalities(self.succ(x), self.evaluation(y), self.succ(n), z,
                                              self.nt(8, nat, n=x), self.value_in_X(y, old_value),
                                              next_nat, candidate_value, equality)
        same_index = self.nt(15, nat, n_nat, self.left(components), k=x)
        old = self.ordered(x, y)
        old_pair = self.transport(same_index, self.refl(old), 'v', self.eq(old, self.ordered(v, y)))
        same_value = self.apply(self.ui(self.mp(self.ui(old_fiber, old), old_edge), y), old_value, old_pair)
        result = self.transport(same_value, self.sym(self.right(components)),
                                'v', self.eq(z, self.evaluation(v)))
        next_property = self.gen(self.close_many((candidate_value, equality), result), 'z')
        preserved = self.close_edge(next_property, nat, old_value, old_edge, old_property)
        self.restrict_to_fiber('succ(n)', 'ev(g, b)', zero_property, preserved)
        self.end_recursion('step_fiber')


    def unique_value(self, index, witness, membership, pair_in, unique_fiber):
        z = self.atom('z')
        y = self.atom('y')
        pred = lambda term: self.conj(self.member(term, self.X), self.graph_edge(self.G, index, term))
        candidate = self.assume(pred(y))
        candidate_edge = self.right(candidate)
        pair = self.ordered(index, y)
        equality = self.apply(self.ui(self.mp(self.ui(unique_fiber, pair), candidate_edge), y),
                              self.left(candidate), self.refl(pair))
        unique = self.gen(self.close(candidate, equality), 'y')
        return self.cite('一意存在:導入', props={'φ¹': (pred(z), ('z',))}, terms={'t': witness},
                         args=(self.pair(membership, pair_in), unique))

    def seed_map(self):
        n, b, q, z, v = map(self.atom, ('n', 'b', 'q', 'z', 'v'))
        self.begin_recursion('total')
        base = self.unique_value(self.zero, self.a, self.h[1], self.rt('zero'), self.rt('zero_fiber'))
        nat = self.assume(self.nat(n))
        prev = self.assume(self.parse(total()))
        value_predicate = {'φ¹': (self.parse(value('n', 'z')), ('z',))}
        exists = self.cite('一意存在:存在', props=value_predicate, args=(prev,))
        witness = self.assume(self.opened(self.tokens(exists), 'b'))
        b_in_X, old_edge = self.left(witness), self.right(witness)
        in_G = self.assume(self.member(q, self.G))
        z_in_X = self.assume(self.member(z, self.X))
        matches = self.assume(self.eq(q, self.ordered(n, z)))
        candidate_edge = self.transport(matches, in_G, 'v', self.member(v, self.G))
        same_value = self.cite('一意存在:一意性', props=value_predicate,
                               terms={'y': z, 't': b},
                               args=(prev, self.pair(z_in_X, candidate_edge), witness))
        fiber_at_n = self.gen(self.close(in_G, self.gen(self.close_many((z_in_X, matches), same_value), 'z')), 'q')
        next_fiber = self.rt('step_fiber', nat, b_in_X, fiber_at_n)
        next_in_X = self.value_in_X(b, b_in_X)
        next_in_G = self.rt('step', nat, b_in_X, old_edge, x=n, y=b)
        new = self.unique_value(self.succ(n), self.evaluation(b), next_in_X, next_in_G, next_fiber)
        step = self.gen(self.close_many((nat, prev), self.ee(exists, 'b', witness, new)), 'n')
        self.nt(10, base, step, props={'φ¹': (self.parse(total()), ('n',))})
        self.end_recursion('total')

        self.begin_recursion('map')
        facts = self.pair(self.rt('set'), self.rt('bound'))
        relation = self.iff_out(self.definition('IsRelation', self.G, self.omega, self.X), facts, True)
        self.iff_out(self.definition('IsMap', self.G, self.omega, self.X),
                     self.pair(relation, self.rt('total')), True)
        self.end_recursion('map')

        self.begin_recursion('equations')
        x_set, _, _ = self.h
        w_set, map_G = self.nt(4), self.rt('map')
        zero_nat = self.nt(7)
        base_property = self.named(35, w_set, x_set, map_G, zero_nat, f=self.G,
                                   X=self.omega, Y=self.X, x=self.zero, y=self.a)
        base = self.iff_out(base_property, self.pair(self.h[1], self.rt('zero')))
        nat = self.assume(self.nat(n))
        term = self.op('ev', self.G, n)
        in_X_and_edge = self.named(34, w_set, x_set, map_G, nat, f=self.G, X=self.omega, Y=self.X, x=n)
        in_X = self.left(in_X_and_edge)
        next_edge = self.rt('step', nat, in_X, self.right(in_X_and_edge), x=n, y=term)
        succ_nat = self.nt(8, nat, n=n)
        step_property = self.named(35, w_set, x_set, map_G, succ_nat, f=self.G, X=self.omega,
                                   Y=self.X, x=self.succ(n), y=self.evaluation(term))
        equal = self.iff_out(step_property, self.pair(self.value_in_X(term, in_X), next_edge))
        self.pair(base, self.gen(self.close(nat, equal), 'n'))
        self.end_recursion('equations')


    def seed_recursion_theorem(self):
        f, x, y, n, q, v = map(self.atom, ('f', 'x', 'y', 'n', 'q', 'v'))

        map_f, equations = self.begin_recursion('closed')
        set_X = self.h[0]
        set_omega = self.nt(4)
        zero_nat = self.nt(7)
        zero_value = self.named(35, set_omega, set_X, map_f, zero_nat,
                                X=self.omega, Y=self.X, x=self.zero, y=self.a)
        base = self.right(self.iff_out(zero_value, self.left(equations), True))
        nat = self.assume(self.nat(x))
        in_X = self.assume(self.member(y, self.X))
        edge_in = self.assume(self.graph_edge(f, x, y))
        compatibility = self.named(35, set_omega, set_X, map_f, nat, X=self.omega, Y=self.X)
        value = self.iff_out(compatibility, self.pair(in_X, edge_in))
        after = self.mp(self.ui(self.right(equations), x), nat)
        after_y = self.transport(value, after, 'v', self.eq(self.op('ev', f, self.succ(x)), self.evaluation(v)))
        successor = self.named(35, set_omega, set_X, map_f, self.nt(8, nat, n=x),
                               X=self.omega, Y=self.X, x=self.succ(x), y=self.evaluation(y))
        next_in = self.right(self.iff_out(successor, after_y, True))
        self.pair(base, self.close_edge(next_in, nat, in_X, edge_in))
        self.end_recursion('closed')

        map_f, equations = self.begin_recursion('equal')
        relation = self.named(16, map_f, X=self.omega, Y=self.X)
        set_f = self.left(self.iff_out(self.definition('IsRelation', f, self.omega, self.X), relation))
        included = self.rt('least', set_f, self.rt('closed', map_f, equations))
        self.sym(self.named(19, self.nt(4), self.h[0], self.rt('map'), map_f, included,
                            X=self.omega, Y=self.X, f=self.G, g=f))
        self.end_recursion('equal')

        self.begin_recursion('R1')
        property_f = self.parse(PROPERTY)
        holds = self.pair(self.rt('map'), self.rt('equations'))
        hypothesis = self.assume(property_f)
        equal = self.rt('equal', self.left(hypothesis), self.right(hypothesis))
        unique = self.gen(self.close(hypothesis, equal), 'f')
        self.cite('一意存在:導入', {'φ¹': (property_f, ('f',))}, {'t': self.G}, args=(holds, unique))
        self.end_recursion('R1')

        self.begin_recursion('rec_equal')
        definition = self.definition('rec', self.X, self.a, self.g)
        _, body_term = self.parts(self.tokens(definition))
        body = self.opened(body_term, 'q')
        trivial = self.eq(q, q)
        bounded_body = self.conj(self.member(q, self.G), trivial)

        exists = self.assume(body)
        assumption = self.assume(self.opened(body, 'f'))
        map_f, tail = self.left(assumption), self.right(assumption)
        equal = self.rt('equal', map_f, self.left(tail))
        in_G = self.transport(equal, self.right(tail), 'v', self.member(q, v))
        forward = self.close(exists, self.ee(exists, 'f', assumption, self.pair(in_G, self.refl(q))))
        bounded = self.assume(bounded_body)
        contents = self.pair(self.rt('map'), self.pair(self.rt('equations'), self.left(bounded)))
        reverse = self.close(bounded, self.ei(contents, 'f', self.opened(body, 'f'), self.G))
        equal_comps = self.equivalent_comps(body, bounded_body, 'q', self.gen(self.iff_in(forward, reverse), 'q'))
        set_G = self.rt('set')
        set_bounded = self.separation(self.G, set_G, 'q', trivial)
        comp = self.comp('q', bounded_body)
        equiv = self.comp_membership(bounded_body, 'q', set_bounded, q)
        in_comp = self.assume(self.member(q, comp))
        forward = self.close(in_comp, self.left(self.right(self.iff_out(equiv, in_comp))))
        in_G = self.assume(self.member(q, self.G))
        facts = self.pair(self.membership_exists(in_G), self.pair(in_G, self.refl(q)))
        reverse = self.close(in_G, self.iff_out(equiv, facts, True))
        pointwise = self.gen(self.iff_in(forward, reverse), 'q')
        extensionality = self.uis(self.ax('ZF外延性公理'), comp, self.G)
        comp_to_G = self.apply(extensionality, set_bounded, set_G, pointwise)
        self.trans(definition, self.trans(equal_comps, comp_to_G))
        self.end_recursion('rec_equal')

        self.begin_recursion('R2')
        self.transport(self.sym(self.rt('rec_equal')), self.rt('map'), 'v', self.op('IsMap', v, self.omega, self.X))
        self.end_recursion('R2')

        self.begin_recursion('R3')
        zero_value = self.left(self.rt('equations'))
        self.transport(self.sym(self.rt('rec_equal')), zero_value, 'v', self.eq(self.op('ev', v, self.zero), self.a))
        self.end_recursion('R3')

        nat, = self.begin_recursion('R4')
        step = self.mp(self.ui(self.right(self.rt('equations')), n), nat)
        self.transport(self.sym(self.rt('rec_equal')), step, 'v',
                       self.eq(self.op('ev', v, self.succ(n)), self.evaluation(self.op('ev', v, n))))
        self.end_recursion('R4')

        map_f, equations = self.begin_recursion('R5')
        self.trans(self.rt('equal', map_f, equations), self.sym(self.rt('rec_equal')))
        self.end_recursion('R5')
