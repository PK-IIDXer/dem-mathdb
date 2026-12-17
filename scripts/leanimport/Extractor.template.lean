/- N11-C B-2: elaborate declarations and serialize their Expr, without source parsing. -/
open Lean Meta

def targets : Array (Nat × Name × Nat × Name × String × String) := #[
  --TARGETS--
]
def js (s : String) := Json.str s
def bi : BinderInfo → String
  | .default => "explicit" | .implicit => "implicit"
  | .strictImplicit => "strict_implicit" | .instImplicit => "instance"
partial def jl : Level → Json
  | .zero => Json.mkObj [("kind", js "zero")]
  | .succ u => Json.mkObj [("kind", js "succ"), ("of", jl u)]
  | .max u v => Json.mkObj [("kind", js "max"), ("left", jl u), ("right", jl v)]
  | .imax u v => Json.mkObj [("kind", js "imax"), ("left", jl u), ("right", jl v)]
  | .param n => Json.mkObj [("kind", js "param"), ("name", js n.toString)]
  | .mvar n => Json.mkObj [("kind", js "mvar"), ("name", js n.name.toString)]
def jlit : Literal → Json
  | .natVal n => Json.mkObj [("kind", js "nat"), ("value", js (toString n))]
  | .strVal s => Json.mkObj [("kind", js "string"), ("value", js s)]
partial def je : Expr → Json
  | .bvar i => Json.mkObj [("kind", js "bvar"), ("index", toJson i)]
  | .fvar n => Json.mkObj [("kind", js "fvar"), ("name", js n.name.toString)]
  | .mvar n => Json.mkObj [("kind", js "mvar"), ("name", js n.name.toString)]
  | .sort u => Json.mkObj [("kind", js "sort"), ("level", jl u)]
  | .const n us => Json.mkObj [("kind", js "const"), ("name", js n.toString),
      ("levels", Json.arr (us.toArray.map jl))]
  | .app f a => Json.mkObj [("kind", js "app"), ("fn", je f), ("arg", je a)]
  | .lam n t b i => Json.mkObj [("kind", js "lambda"), ("name", js n.toString),
      ("binder_info", js (bi i)), ("type", je t), ("body", je b)]
  | .forallE n t b i => Json.mkObj [("kind", js "forall"), ("name", js n.toString),
      ("binder_info", js (bi i)), ("type", je t), ("body", je b)]
  | .letE n t v b d => Json.mkObj [("kind", js "let"), ("name", js n.toString),
      ("type", je t), ("value", je v), ("body", je b), ("nondep", toJson d)]
  | .lit l => Json.mkObj [("kind", js "literal"), ("literal", jlit l)]
  | .mdata _ b => je b
  | .proj n i b => Json.mkObj [("kind", js "proj"), ("type_name", js n.toString),
      ("index", toJson i), ("expr", je b)]

def extract : MetaM Unit := do
  let env ← getEnv
  let mut rows : Array Json := #[]
  for (sid, mod, line, exactName, src, file) in targets do
    let mut cands : Array Name := #[]
    if line == 0 then
      if env.contains exactName then cands := #[exactName]
    else if let some mi := env.getModuleIdx? mod then
      for n in env.header.moduleData[mi.toNat]!.constNames do
        if let some r ← findDeclarationRanges? n then
          if r.selectionRange.pos.line == line then cands := cands.push n
    let last := (src.splitOn ".").getLast!
    match (cands.find? fun n => n.toString.endsWith last && !(n.toString.endsWith "_1")) <|> cands[0]? with
    | none => rows := rows.push (Json.mkObj [("sample_id", toJson sid), ("module", js mod.toString),
        ("file", js file), ("line", toJson line), ("error", js "declaration not found")])
    | some n =>
      let ci ← getConstInfo n; let ty ← instantiateMVars ci.type
      if ty.hasMVar || ty.hasFVar then
        rows := rows.push (Json.mkObj [("sample_id", toJson sid), ("name", js n.toString),
          ("error", js "unresolved metavariable or free variable")])
      else
        let axs ← collectAxioms n
        rows := rows.push (Json.mkObj [("sample_id", toJson sid), ("name", js n.toString),
          ("module", js mod.toString), ("file", js file), ("line", toJson line),
          ("universe_params", toJson ci.levelParams.length),
          ("axioms", Json.arr (axs.map fun x => js x.toString)),
          ("statement", js (toString (← ppExpr ty))), ("expr", je ty)])
  IO.FS.writeFile "leanimport-extract.json" (Json.mkObj [
    ("schema", js "dem.lean.expr.v1"), ("rows", Json.arr rows)]).pretty
set_option maxHeartbeats 0 in
#eval extract
