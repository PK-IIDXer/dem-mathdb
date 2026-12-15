import Lean
import Mathlib.SetTheory.ZFC.Class
import IsSetModelSpike
import Mathlib.Data.Set.Subsingleton
import Mathlib.Algebra.Ring.Parity

set_option linter.unusedVariables false

namespace DemLeanFoundation

/-- 模型の宇宙。型 = 集合 (設計 §2.1 の読み U1)。 -/
abbrev M := Class.{0}


/-- K0 ヒルベルト公理K -/
theorem k0_0 : ∀ (v11 : Prop) (v12 : Prop), (v11 → (v12 → v11)) :=
  by tauto

/-- K0 ヒルベルト公理S -/
theorem k0_1 : ∀ (v11 : Prop) (v12 : Prop) (v13 : Prop), ((v11 → (v12 → v13)) → ((v11 → v12) → (v11 → v13))) :=
  by tauto

/-- K0 全称除去公理 -/
theorem k0_2 : ∀ (v14 : M → Prop) (v18 : M), ((∀ z0 : M, (v14 z0)) → (v14 v18)) :=
  fun p f h => h f

/-- K0 全称分配公理 -/
theorem k0_3 : ∀ (v14 : M → Prop) (v15 : M → Prop), ((∀ z0 : M, ((v14 z0) → (v15 z0))) → ((∀ z0 : M, (v14 z0)) → (∀ z0 : M, (v15 z0)))) :=
  fun p q h g x => h x (g x)

/-- K0 等号反射律公理 -/
theorem k0_4 : ∀ (v16 : M), (v16 = v16) :=
  by tauto

/-- K0 等号代入公理 -/
theorem k0_5 : ∀ (v14 : M → Prop) (v16 : M) (v17 : M), ((v16 = v17) → ((v14 v16) → (v14 v17))) :=
  fun p x y h hx => h ▸ hx

/-- K0 定数命題の全称導入公理 -/
theorem k0_6 : ∀ (v11 : Prop), (v11 → (∀ z0 : M, v11)) :=
  fun p h _ => h

/-- K0 パース公理 -/
theorem k0_7 : ∀ (v11 : Prop) (v12 : Prop), (((v11 → v12) → v11) → v11) :=
  by tauto

/-- K0 矛盾除去公理 -/
theorem k0_8 : ∀ (v11 : Prop), (False → v11) :=
  by tauto

/-- K0 連言導入公理 -/
theorem k0_9 : ∀ (v11 : Prop) (v12 : Prop), (v11 → (v12 → (v11 ∧ v12))) :=
  by tauto

/-- K0 連言除去公理（左） -/
theorem k0_10 : ∀ (v11 : Prop) (v12 : Prop), ((v11 ∧ v12) → v11) :=
  by tauto

/-- K0 連言除去公理（右） -/
theorem k0_11 : ∀ (v11 : Prop) (v12 : Prop), ((v11 ∧ v12) → v12) :=
  by tauto

/-- K0 選言導入公理（左） -/
theorem k0_12 : ∀ (v11 : Prop) (v12 : Prop), (v11 → (v11 ∨ v12)) :=
  by tauto

/-- K0 選言導入公理（右） -/
theorem k0_13 : ∀ (v11 : Prop) (v12 : Prop), (v12 → (v11 ∨ v12)) :=
  by tauto

/-- K0 選言除去公理 -/
theorem k0_14 : ∀ (v11 : Prop) (v12 : Prop) (v13 : Prop), ((v11 → v13) → ((v12 → v13) → ((v11 ∨ v12) → v13))) :=
  by tauto

/-- K0 存在導入公理 -/
theorem k0_15 : ∀ (v14 : M → Prop) (v18 : M), ((v14 v18) → (∃ z0 : M, (v14 z0))) :=
  fun p f h => ⟨f, h⟩

/-- K0 存在除去公理 -/
theorem k0_16 : ∀ (v12 : Prop) (v14 : M → Prop), ((∀ z0 : M, ((v14 z0) → v12)) → ((∃ z0 : M, (v14 z0)) → v12)) :=
  fun q p h hex => hex.elim (fun x hx => h x hx)

/-- K0 否定除去公理 -/
theorem k0_17 : ∀ (v11 : Prop), ((¬ v11) → (v11 → False)) :=
  by tauto

/-- K0 否定導入公理 -/
theorem k0_18 : ∀ (v11 : Prop), ((v11 → False) → (¬ v11)) :=
  by tauto

/-- K0 同値除去公理（左） -/
theorem k0_19 : ∀ (v11 : Prop) (v12 : Prop), ((v11 ↔ v12) → (v11 → v12)) :=
  by tauto

/-- K0 同値除去公理（右） -/
theorem k0_20 : ∀ (v11 : Prop) (v12 : Prop), ((v11 ↔ v12) → (v12 → v11)) :=
  by tauto

/-- K0 同値導入公理 -/
theorem k0_21 : ∀ (v11 : Prop) (v12 : Prop), ((v11 → v12) → ((v12 → v11) → (v11 ↔ v12))) :=
  by tauto

/-- K0 ZF外延性公理 -/
theorem k0_22 : (∀ z0 : M, (∀ z1 : M, (True → (True → ((∀ z2 : M, ((z2 ∈ z0) ↔ (z2 ∈ z1))) → (z0 = z1)))))) :=
  fun x y _ _ h => DemLeanIsSetSpike.ax_class_extensionality x y h

/-- K0 ZF内包項所属公理図式 -/
theorem k0_23 : ∀ (v14 : M → Prop), (True → (∀ z0 : M, ((z0 ∈ (DemLeanIsSetSpike.collect (fun (z1 : M) => (v14 z1)))) ↔ ((∃ z1 : M, (z0 ∈ z1)) ∧ (v14 z0))))) :=
  fun p _ a => DemLeanIsSetSpike.comprehension_model p a

/-- K0 ZF内包項外延性公理図式 -/
theorem k0_24 : ∀ (v14 : M → Prop) (v15 : M → Prop), ((∀ z0 : M, ((v14 z0) ↔ (v15 z0))) → ((DemLeanIsSetSpike.collect (fun (z0 : M) => (v14 z0))) = (DemLeanIsSetSpike.collect (fun (z0 : M) => (v15 z0))))) :=
  DemLeanIsSetSpike.ax_comprehension_ext

/-- K0 ZF分出公理図式 -/
theorem k0_25 : ∀ (v14 : M → Prop), (∀ z0 : M, (True → True)) :=
  by intros; trivial

/-- K0 ZF対公理 -/
theorem k0_26 : (∀ z0 : M, (∀ z1 : M, True)) :=
  by intros; trivial

/-- K0 ZF和集合公理 -/
theorem k0_27 : (∀ z0 : M, (True → True)) :=
  by intros; trivial

/-- K0 ZF冪集合公理 -/
theorem k0_28 : (∀ z0 : M, (True → True)) :=
  by intros; trivial

/-- K0 ZF無限公理 -/
theorem k0_29 : (∃ z0 : M, (True ∧ ((DemLeanIsSetSpike.demEmpty ∈ z0) ∧ (∀ z1 : M, ((z1 ∈ z0) → ((DemLeanIsSetSpike.collect (fun (z2 : M) => ((z2 ∈ z1) ∨ (z2 = z1)))) ∈ z0)))))) :=
  by
    obtain ⟨u, _, h⟩ := DemLeanIsSetSpike.ax_infinity
    exact ⟨u, True.intro, h⟩

/-- K0 ZF置換公理図式 -/
theorem k0_30 : ∀ (v19 : M → M → Prop), (∀ z0 : M, (True → ((∀ z1 : M, ((z1 ∈ z0) → (∃ z2 : M, ((∃ z3 : M, (z2 ∈ z3)) ∧ ((v19 z1 z2) ∧ (∀ z3 : M, ((∃ z4 : M, (z3 ∈ z4)) → ((v19 z1 z3) → (z3 = z2))))))))) → True))) :=
  by intros; trivial

/-- K0 ZF選択公理 -/
theorem k0_31 : (∀ z0 : M, (True → ((∀ z1 : M, ((z1 ∈ z0) → (True ∧ (∃ z2 : M, (z2 ∈ z1))))) → ((∀ z1 : M, (∀ z2 : M, ((z1 ∈ z0) → ((z2 ∈ z0) → ((¬ (z1 = z2)) → (¬ (∃ z3 : M, ((z3 ∈ z1) ∧ (z3 ∈ z2))))))))) → (∃ z1 : M, (True ∧ (∀ z2 : M, ((z2 ∈ z0) → (∃ z3 : M, ((z3 ∈ z2) ∧ ((z3 ∈ z1) ∧ (∀ z4 : M, ((z4 ∈ z2) → ((z4 ∈ z1) → (z4 = z3))))))))))))))) :=
  by
    intro a _ hn hd
    obtain ⟨c, hc⟩ := DemLeanIsSetSpike.mutation_choice_without_set_bound a (fun x hx => ⟨DemLeanIsSetSpike.ax_purity x a hx, (hn x hx).2⟩) hd
    exact ⟨c, True.intro, hc⟩

/-- K0 ZF純粋性公理 -/
theorem k0_32 : (∀ z0 : M, (∀ z1 : M, ((z0 ∈ z1) → True))) :=
  by intros; trivial

end DemLeanFoundation

-- BEGIN GENERATED LEAN AXIOM AUDIT
open Lean Elab Command in
run_cmd do
  let allowed : Array Name := #[``Classical.choice, ``Quot.sound, ``propext]
  let env ← getEnv
  for (name, info) in env.checked.get.constants.map₂.toList do
    if info matches .thmInfo _ | .defnInfo _ | .opaqueInfo _ then
      let axioms ← liftCoreM <| Lean.collectAxioms name
      let unexpected := axioms.filter fun ax => !allowed.contains ax
      unless unexpected.isEmpty do
        throwError "Lean axiom policy: {name} depends on {unexpected}"
-- END GENERATED LEAN AXIOM AUDIT
