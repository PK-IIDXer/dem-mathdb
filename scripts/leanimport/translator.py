"""Translate extracted Lean Expr trees to the unique DEM canonical form."""
from __future__ import annotations
import argparse, json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from scripts.leanimport.mapping import Mapping
from scripts.leanimport.axioms import AXIOM_REJECTION_REASON, LeanAxiomError, validate_axioms

VERSION="isset.expr-v1.canonical-v3.axioms-v1.numerals-v1"
MAX_NAT_LITERAL=64
UNIVERSE=("Cardinal","Ordinal","ULift","PLift","Small")
class Reject(Exception):
    def __init__(self, reason, missing=()): self.reason=reason; self.missing=tuple(sorted(set(missing))); super().__init__(reason)
@dataclass(frozen=True)
class D:
    kind:str; value:object=None; children:tuple=()
    def json(self,depth=0):
        if self.kind=="bound": return {"kind":"bound","index":depth-1-int(self.value)}
        if self.kind=="schema": return {"kind":"schema",**self.value,"children":[x.json(depth) for x in self.children]}
        if self.kind in ("forall","exists"): return {"kind":self.kind,"public_id":self.value,"body":self.children[0].json(depth+1)}
        return {"kind":"symbol","public_id":self.value,"children":[x.json(depth) for x in self.children]}
@dataclass
class E:
    kind:str; value:D|None=None; carrier:D|None=None; arity:int=0; ordinal:int=0; structure:object=None

def ha(e):
    a=[]
    while e.get("kind")=="app": a.append(e["arg"]); e=e["fn"]
    return e,list(reversed(a))
def cn(e):
    h,_=ha(e); return h.get("name") if h.get("kind")=="const" else None
def consts(e):
    out=set()
    if e.get("kind")=="const": out.add(e["name"])
    for v in e.values():
        if isinstance(v,dict): out|=consts(v)
        elif isinstance(v,list):
            for x in v:
                if isinstance(x,dict): out|=consts(x)
    return out
def prop_sort(e): return e.get("kind")=="sort" and e["level"].get("kind")=="zero"
def has0(e,n=0):
    if e.get("kind")=="bvar": return int(e["index"])==n
    return any(has0(v,n+(1 if e.get("kind") in ("forall","lambda","let") and k=="body" else 0)) for k,v in e.items() if isinstance(v,dict))

class T:
    def __init__(self,m):
        self.m=m; self.ctx=[]; self.depth=0; self.props=[]; self.seq=Counter()
        self.structures={x.lean_class:x for x in (m.structures.classes if m.structures else ())}
        self.rows_by_lean={x.lean_name:x for x in m.rows}
    def r(self,n,*c): return D("symbol",self.m.translation_roles[n],tuple(c))
    def q(self,n,b): return D(n,self.m.translation_roles[n],(b,))
    def ent(self,e):
        i=int(e["index"])
        if i>=len(self.ctx): raise Reject("中間表現の未束縛変数")
        return self.ctx[-1-i]
    def car(self,e):
        if e.get("kind")=="bvar":
            x=self.ent(e); return x.carrier if x.kind=="type" else None
        return self.r("omega") if cn(e)=="Nat" else None
    def setcar(self,e):
        h,a=ha(e); return self.car(a[0]) if h.get("name")=="Set" and len(a)==1 else None
    def bvar(self,e):
        x=self.ent(e)
        if x.kind=="schema": return D("schema",{"arity":x.arity,"ordinal":x.ordinal})
        if x.value is None: raise Reject(f"{x.kind} 束縛子を項として使用")
        return x.value
    def structure_type(self,e):
        h,a=ha(e); item=self.structures.get(h.get("name"))
        if item is None or not a: return None
        carrier=self.car(a[-1])
        return (item,carrier) if carrier is not None else None
    def instance(self,e):
        found=[]
        def visit(node):
            if node.get("kind")=="bvar":
                try: item=self.ent(node)
                except Reject: return
                if item.kind=="instance" and item not in found: found.append(item)
                return
            if node.get("kind") in ("lambda","forall","let"): return
            for value in node.values():
                if isinstance(value,dict): visit(value)
                elif isinstance(value,list):
                    for child in value:
                        if isinstance(child,dict): visit(child)
        visit(e)
        if len(found)>1: raise Reject("演算が複数の構造 instance に依存")
        return found[0] if found else None
    def row_symbol(self,lean_name,*children):
        row=self.rows_by_lean[lean_name]
        return D("symbol",row.public_id,tuple(children))
    def operation(self,e,n,a):
        inst=self.instance(e)
        if inst is None: return None
        item=inst.structure
        direct={"Add.add":"add","HAdd.hAdd":"add","Mul.mul":"mul","HMul.hMul":"mul","Neg.neg":"neg","Inv.inv":"inv","Zero.zero":"zero","One.one":"one"}
        field=direct.get(n)
        literal=None
        if n in ("OfNat.ofNat","OfScientific.ofScientific"):
            raw=next((x for x in a if x.get("kind")=="literal" and x.get("literal",{}).get("kind")=="nat"),None)
            literal=int(raw["literal"]["value"]) if raw is not None else None
            field={0:"zero",1:"one"}.get(literal)
            if field is None: raise Reject("除外 field natCast を文が使用",(str(n),))
        excluded={
            "Sub.sub":"sub","HSub.hSub":"sub","Div.div":"div","HDiv.hDiv":"div",
            "Pow.pow":"npow","HPow.hPow":"npow","SMul.smul":"nsmul","HSMul.hSMul":"nsmul",
            "NatCast.natCast":"natCast","IntCast.intCast":"intCast",
        }.get(n)
        if excluded is not None:
            raise Reject(f"除外 field {excluded} を文が使用",(str(n),))
        if field is None: return None
        if field not in item.fields:
            raise Reject(f"{item.lean_class} に field {field} が無い",(str(n),))
        graph=D("symbol",item.fields[field],(inst.value,))
        if field in ("zero","one"): return graph
        eval_row=self.rows_by_lean["demEval"]
        if field in ("neg","inv"):
            return D("symbol",eval_row.public_id,(graph,self.term(a[-1])))
        pair=self.row_symbol("demOrderedPair",self.term(a[-2]),self.term(a[-1]))
        return D("symbol",eval_row.public_id,(graph,pair))
    def term(self,e):
        if e.get("kind")=="bvar": return self.bvar(e)
        h,a=ha(e); n=h.get("name")
        if n=="OfScientific.ofScientific": raise Reject("小数の数字")
        operation=self.operation(e,n,a)
        if operation is not None: return operation
        if n=="Set.univ" and a:
            c=self.car(a[0]);
            if c is None: raise Reject("Set.univ の型を集合に具体化できない")
            return c
        if n=="Nat.succ": return self.r("succ",self.term(a[-1]))
        if n=="OfNat.ofNat":
            if len(a)!=3: raise Reject("数字の引数が不正",(n,))
            if a[0].get("kind")!="const" or a[0].get("name")!="Nat":
                raise Reject("数字の型が Nat でない",consts(a[0]))
            literal=a[1]
            if literal.get("kind")!="literal" or literal.get("literal",{}).get("kind")!="nat":
                raise Reject("数字の値を取得できない",(n,))
            digits=literal["literal"].get("value")
            if not isinstance(digits,str): raise Reject("数字の値が不正")
            # Bound before int(): even hostile 5,000-digit input is a rejection.
            if len(digits)>len(str(MAX_NAT_LITERAL)): raise Reject("数字が大きすぎる")
            if not digits or not digits.isascii() or not digits.isdigit() or (len(digits)>1 and digits[0]=="0"):
                raise Reject("数字の値が不正")
            value=int(digits)
            if value>MAX_NAT_LITERAL: raise Reject("数字が大きすぎる")
            inst,args=ha(a[2])
            if inst.get("kind")!="const" or inst.get("name")!="instOfNatNat" or args!=[literal]:
                raise Reject("数字のインスタンスが標準でない",consts(a[2]))
            result=self.r("empty")
            for _ in range(value): result=self.r("succ",result)
            return result
        if n=="EmptyCollection.emptyCollection": return self.r("empty")
        if n in ("Union.union","Inter.inter","SDiff.sdiff"):
            return self.r({"Union.union":"union","Inter.inter":"inter","SDiff.sdiff":"diff"}[n],self.term(a[-2]),self.term(a[-1]))
        if n=="Singleton.singleton": return self.r("singleton",self.term(a[-1]))
        if n=="Insert.insert": return self.r("union",self.r("singleton",self.term(a[-2])),self.term(a[-1]))
        if h.get("kind")=="bvar":
            x=self.ent(h)
            if x.kind!="schema" or len(a)!=x.arity: raise Reject("P1 命題変数が完全適用されていない")
            return D("schema",{"arity":x.arity,"ordinal":x.ordinal},tuple(self.term(z) for z in a))
        raise Reject("対応表に無い定数",(str(n),) if n else ())
    def isprop(self,e):
        h,_=ha(e); n=h.get("name")
        if h.get("kind")=="bvar": return self.ent(h).kind in ("schema","p2")
        return e.get("kind")=="forall" or n in {"False","True","Not","And","Or","Iff","Eq","Ne","HEq","Exists","ExistsUnique","Membership.mem","LE.le","LT.lt","Set.Nonempty","Set.Subsingleton","Set.Nontrivial"}
    def prop(self,e,outer=False):
        if e.get("kind")=="forall": return self.all(e,outer)
        if e.get("kind")=="bvar":
            x=self.ent(e)
            if x.kind=="schema": return self.bvar(e)
            if x.kind=="p2": return self.r("equal",x.value,self.r("succ",self.r("empty")))
        h,a=ha(e); n=h.get("name")
        if n=="False": return self.r("false")
        if n=="True": return self.r("not",self.r("false"))
        if n=="Not": return self.r("not",self.prop(a[0]))
        if n in ("And","Or","Iff"): return self.r({"And":"and","Or":"or","Iff":"iff"}[n],self.prop(a[0]),self.prop(a[1]))
        if n in ("Eq","Ne"):
            return self.terms(a[-2:],lambda z:self.r("not",self.r("equal",*z)) if n=="Ne" else self.r("equal",*z))
        if n=="HEq":
            if len(a)<4: raise Reject("HEq の型引数を取得できない",(n,))
            left_car,right_car=self.car(a[-4]),self.car(a[-2])
            if left_car is None or right_car is None: raise Reject("HEq の型を集合に具体化できない",consts(e))
            return self.terms((a[-3],a[-1]),lambda z:self.r("and",self.r("equal",left_car,right_car),self.r("equal",*z)))
        if n=="Membership.mem": return self.terms(a[-2:],lambda z:self.r("member",*z))
        if n in ("LE.le","LT.lt"): return self.terms(a[-2:],lambda z:self.r("subset" if n=="LE.le" else "member",*z))
        if n in ("Set.Nonempty","Set.Subsingleton","Set.Nontrivial"):
            return self.r({"Set.Nonempty":"nonempty","Set.Subsingleton":"subsingleton","Set.Nontrivial":"nontrivial"}[n],self.term(a[-1]))
        if h.get("kind")=="bvar": return self.term(e)
        if n in ("Exists","ExistsUnique"):
            if len(a)<2 or a[-1].get("kind")!="lambda": raise Reject(f"{n} の述語が lambda でない",(n,))
            return self.exists(a[-2],a[-1],unique=n=="ExistsUnique")
        raise Reject("対応表に無い定数",(str(n),) if n else ())
    def terms(self,items,k):
        items=list(items)
        def go(i,done):
            if i==len(items): return k(tuple(done))
            e=items[i]
            if e.get("kind")!="lambda": return go(i+1,[*done,self.term(e)])
            carrier=self.car(e["type"])
            if carrier is None: raise Reject("分出の台集合を具体化できない",consts(e["type"]))
            # `s` is an output-only continuation binder.  It must increase the
            # DEM depth without shifting the source Expr's de Bruijn context.
            s=D("bound",self.depth); self.depth+=1
            try:
                z=D("bound",self.depth); self.ctx.append(E("term",z,carrier)); self.depth+=1
                try: predicate=self.prop(e["body"])
                finally: self.depth-=1; self.ctx.pop()
                characteristic=self.q("forall",self.r("iff",self.r("member",z,s),self.r("and",self.r("member",z,carrier),predicate)))
                rest=go(i+1,[*done,s])
            finally: self.depth-=1
            return self.q("forall",self.r("implies",self.r("is_set",s),self.r("implies",characteristic,rest)))
        return go(0,[])
    def exists(self,ty,predicate,unique=False):
        set_carrier=self.setcar(ty); carrier=set_carrier or self.car(ty)
        if carrier is None: raise Reject("存在量化の型を集合に具体化できない",consts(ty))
        kind="set" if set_carrier is not None else "term"; x=D("bound",self.depth)
        self.ctx.append(E(kind,x,carrier)); self.depth+=1
        try:
            body=self.prop(predicate["body"])
            guard=self.r("subset" if kind=="set" else "member",x,carrier)
            if unique:
                y=D("bound",self.depth); self.ctx.append(E(kind,y,carrier)); self.depth+=1
                try:
                    other=self.prop(predicate["body"])
                    yguard=self.r("subset" if kind=="set" else "member",y,carrier)
                    uniqueness=self.q("forall",self.r("implies",self.r("is_set",y),self.r("implies",yguard,self.r("implies",other,self.r("equal",y,x)))))
                finally: self.depth-=1; self.ctx.pop()
                body=self.r("and",body,uniqueness)
            result=self.r("and",self.r("is_set",x),self.r("and",guard,body))
        finally: self.depth-=1; self.ctx.pop()
        return self.q("exists",result)
    def all(self,e,outer):
        ty,body=e["type"],e["body"]; name=e.get("name","_"); bid=str(len(self.ctx))
        if ty.get("kind")=="sort" and not prop_sort(ty):
            v=D("bound",self.depth); self.ctx.append(E("type",v,v)); self.depth+=1
            try: z=self.prop(body,outer)
            finally: self.depth-=1; self.ctx.pop()
            return self.q("forall",self.r("implies",self.r("is_set",v),z))
        if prop_sort(ty):
            if outer:
                o=self.seq[0]; self.seq[0]+=1; self.props.append({"binder_id":bid,"name":name,"encoding":"P1","arity":0}); self.ctx.append(E("schema",arity=0,ordinal=o))
                try:return self.prop(body,True)
                finally:self.ctx.pop()
            v=D("bound",self.depth); two=self.r("succ",self.r("succ",self.r("empty"))); self.props.append({"binder_id":bid,"name":name,"encoding":"P2","arity":0}); self.ctx.append(E("p2",v)); self.depth+=1
            try:z=self.prop(body)
            finally:self.depth-=1; self.ctx.pop()
            return self.q("forall",self.r("implies",self.r("is_set",v),self.r("implies",self.r("member",v,two),z)))
        structure=self.structure_type(ty)
        if structure is not None:
            item,carrier=structure
            if e.get("binder_info")!="instance":
                raise Reject("明示 binder の instance 引数",(item.lean_class,))
            v=D("bound",self.depth); self.ctx.append(E("instance",v,carrier,structure=item)); self.depth+=1
            try:z=self.prop(body,outer)
            finally:self.depth-=1; self.ctx.pop()
            predicate=D("symbol",item.predicate_public_id,(carrier,v))
            return self.q("forall",self.r("implies",self.r("is_set",v),self.r("implies",predicate,z)))
        sc,c=self.setcar(ty),self.car(ty)
        if sc is not None or c is not None:
            car=sc or c; kind="set" if sc is not None else "term"; v=D("bound",self.depth); self.ctx.append(E(kind,v,car)); self.depth+=1
            try:z=self.prop(body,outer)
            finally:self.depth-=1; self.ctx.pop()
            return self.q("forall",self.r("implies",self.r("is_set",v),self.r("implies",self.r("subset" if kind=="set" else "member",v,car),z)))
        if self.isprop(ty):
            if has0(body): raise Reject("proof 引数を消さずには扱えない")
            p=self.prop(ty); self.ctx.append(E("proof"))
            try:z=self.prop(body)
            finally:self.ctx.pop()
            return self.r("implies",p,z)
        raise Reject("束縛子の型を集合に具体化できない",consts(ty))

def translate(row,m):
    name=row.get("name","<unknown>"); cs=consts(row.get("expr",{})); u=sorted(x for x in cs if any(x==y or x.startswith(y+".") for y in UNIVERSE))
    try:
        validate_axioms(row)
    except LeanAxiomError as error:
        return {"declaration":name,"accepted":False,"formula":None,"prop_encoding":[],"rejection_reason":AXIOM_REJECTION_REASON,"missing_constants":list(error.missing)}
    if u:return {"declaration":name,"accepted":False,"formula":None,"prop_encoding":[],"rejection_reason":"宇宙","missing_constants":u}
    t=T(m)
    try:return {"declaration":name,"accepted":True,"formula":t.prop(row["expr"],True).json(),"prop_encoding":t.props,"rejection_reason":None,"missing_constants":[]}
    except Reject as x:return {"declaration":name,"accepted":False,"formula":None,"prop_encoding":t.props,"rejection_reason":x.reason,"missing_constants":list(x.missing)}
def main(argv=None):
    from scripts.leanimport.mapping import load
    p=argparse.ArgumentParser(); p.add_argument("--source",type=Path,required=True); p.add_argument("--mapping",type=Path,required=True); p.add_argument("--out",type=Path,required=True); a=p.parse_args(argv)
    d=json.loads(a.source.read_text(encoding="utf-8")); rows=[{"source":x,"translation":translate(x,load(a.mapping))} for x in d["rows"]]; out={"translator_version":VERSION,"source_schema":d["schema"],"rows":rows}; a.out.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8"); print(sum(x["translation"]["accepted"] for x in rows),"accepted"); return 0
if __name__=="__main__": raise SystemExit(main())
