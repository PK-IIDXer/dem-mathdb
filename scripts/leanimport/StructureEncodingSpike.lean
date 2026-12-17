import Mathlib.Algebra.Ring.Parity
import Mathlib.AlgebraicGeometry.EllipticCurve.NormalForms
import Mathlib.SetTheory.ZFC.Basic

set_option linter.unusedVariables false
set_option linter.style.haveILetI false

namespace DemLeanStructureSpike

abbrev M := ZFSet.{0}
abbrev Elem (A : M) := {x : M // x ∈ A}

noncomputable def evalGraph (f x : M) : M :=
  ZFSet.sep
    (fun z => ∃ u, ((ZFSet.pair x u ∈ f ∧ ∀ w, ZFSet.pair x w ∈ f → w = u) ∧ z ∈ u))
    (ZFSet.sUnion (ZFSet.sUnion (ZFSet.sUnion f)))

theorem evalGraph_of_unique {f x y : M}
    (hy : ZFSet.pair x y ∈ f)
    (hu : ∀ w, ZFSet.pair x w ∈ f → w = y) :
    evalGraph f x = y := by
  ext z
  constructor
  · simp only [evalGraph, ZFSet.mem_sep]
    rintro ⟨_, u, ⟨_, unique⟩, hzu⟩
    simpa [unique y hy] using hzu
  · intro hzy
    rw [evalGraph, ZFSet.mem_sep]
    constructor
    · rw [ZFSet.mem_sUnion]
      refine ⟨y, ?_, hzy⟩
      rw [ZFSet.mem_sUnion]
      refine ⟨{x, y}, ?_, by simp⟩
      rw [ZFSet.mem_sUnion]
      exact ⟨ZFSet.pair x y, hy, by simp [ZFSet.pair]⟩
    · exact ⟨y, ⟨hy, hu⟩, hzy⟩

theorem evalGraph_mem {domain codomain f x : M}
    (hf : ZFSet.IsFunc domain codomain f) (hx : x ∈ domain) :
    evalGraph f x ∈ codomain := by
  obtain ⟨y, hy, hu⟩ := hf.2 x hx
  have hyc : y ∈ codomain := (ZFSet.pair_mem_prod.mp (hf.1 hy)).2
  simpa only [evalGraph_of_unique hy hu] using hyc

structure UnaryGraph (A : M) where
  graph : M
  typed : graph ∈ ZFSet.funs A A

structure BinaryGraph (A : M) where
  graph : M
  typed : graph ∈ ZFSet.funs (ZFSet.prod A A) A

noncomputable def UnaryGraph.apply {A : M} (f : UnaryGraph A) (x : Elem A) : Elem A :=
  ⟨evalGraph f.graph x.1, evalGraph_mem (ZFSet.mem_funs.mp f.typed) x.2⟩

noncomputable def BinaryGraph.apply {A : M} (f : BinaryGraph A)
    (x y : Elem A) : Elem A :=
  ⟨evalGraph f.graph (ZFSet.pair x.1 y.1),
    evalGraph_mem (ZFSet.mem_funs.mp f.typed) (ZFSet.pair_mem_prod.mpr ⟨x.2, y.2⟩)⟩

theorem UnaryGraph.apply_eq_unique {A : M} {f : UnaryGraph A} {x y : Elem A}
    (hy : ZFSet.pair x.1 y.1 ∈ (f : UnaryGraph A).graph) :
    (f.apply x).1 = y.1 := by
  apply evalGraph_of_unique hy
  intro w hw
  exact (ZFSet.mem_funs.mp f.typed).2 x.1 x.2 |>.unique hw hy

theorem BinaryGraph.apply_eq_unique {A : M} {f : BinaryGraph A} {x y z : Elem A}
    (hz : ZFSet.pair (ZFSet.pair x.1 y.1) z.1 ∈ (f : BinaryGraph A).graph) :
    (f.apply x y).1 = z.1 := by
  apply evalGraph_of_unique hz
  intro w hw
  exact (ZFSet.mem_funs.mp f.typed).2 (ZFSet.pair x.1 y.1)
    (ZFSet.pair_mem_prod.mpr ⟨x.2, y.2⟩) |>.unique hw hz

structure SemiringTuple (A : M) where
  add : BinaryGraph A
  zero : Elem A
  mul : BinaryGraph A
  one : Elem A

structure IsSemiring {A : M} (d : SemiringTuple A) : Prop where
  add_assoc : ∀ a b c, d.add.apply (d.add.apply a b) c = d.add.apply a (d.add.apply b c)
  zero_add : ∀ a, d.add.apply d.zero a = a
  add_zero : ∀ a, d.add.apply a d.zero = a
  add_comm : ∀ a b, d.add.apply a b = d.add.apply b a
  mul_assoc : ∀ a b c, d.mul.apply (d.mul.apply a b) c = d.mul.apply a (d.mul.apply b c)
  one_mul : ∀ a, d.mul.apply d.one a = a
  mul_one : ∀ a, d.mul.apply a d.one = a
  zero_mul : ∀ a, d.mul.apply d.zero a = d.zero
  mul_zero : ∀ a, d.mul.apply a d.zero = d.zero
  left_distrib : ∀ a b c,
    d.mul.apply a (d.add.apply b c) = d.add.apply (d.mul.apply a b) (d.mul.apply a c)
  right_distrib : ∀ a b c,
    d.mul.apply (d.add.apply a b) c = d.add.apply (d.mul.apply a c) (d.mul.apply b c)

@[instance_reducible] noncomputable def semiringOf {A : M}
    (d : SemiringTuple A) (h : IsSemiring d) :
    Semiring (Elem A) := by
  letI addSemigroup : AddSemigroup (Elem A) := {
    add := d.add.apply
    add_assoc := h.add_assoc }
  letI zero : Zero (Elem A) := ⟨d.zero⟩
  letI nsmul : NSMul (Elem A) := ⟨nsmulRec⟩
  letI addMonoid : AddMonoid (Elem A) :=
    AddMonoid.mk h.zero_add h.add_zero
  letI addCommMonoid : AddCommMonoid (Elem A) :=
    AddCommMonoid.mk h.add_comm
  letI semigroup : Semigroup (Elem A) := {
    mul := d.mul.apply
    mul_assoc := h.mul_assoc }
  letI one : One (Elem A) := ⟨d.one⟩
  letI npow : NPow (Elem A) := ⟨npowRecAuto⟩
  letI monoid : Monoid (Elem A) := Monoid.mk h.one_mul h.mul_one
  letI natCast : NatCast (Elem A) := ⟨Nat.unaryCast⟩
  exact Semiring.mk h.zero_mul h.mul_zero h.left_distrib h.right_distrib

def SemiringComponentsMatch {A : M} (d : SemiringTuple A)
    (inst : Semiring (Elem A)) : Prop :=
  letI := inst
  (fun a b => a + b) = d.add.apply ∧
    (0 : Elem A) = d.zero ∧
    (fun a b => a * b) = d.mul.apply ∧
    (1 : Elem A) = d.one

structure SemiringRealization {A : M} (d : SemiringTuple A) where
  inst : Semiring (Elem A)
  component_eqs : SemiringComponentsMatch d inst

theorem isSemiring_iff_realization {A : M} (d : SemiringTuple A) :
    IsSemiring d ↔ Nonempty (SemiringRealization d) := by
  constructor
  · intro h
    refine ⟨⟨semiringOf d h, ?_⟩⟩
    unfold SemiringComponentsMatch
    refine ⟨?_, ?_, ?_, ?_⟩
    · funext a b
      change d.add.apply a b = d.add.apply a b
      rfl
    · change d.zero = d.zero
      rfl
    · funext a b
      change d.mul.apply a b = d.mul.apply a b
      rfl
    · change d.one = d.one
      rfl
  · rintro ⟨w⟩
    letI : Semiring (Elem A) := w.inst
    have component_eqs := w.component_eqs
    simp only [SemiringComponentsMatch] at component_eqs
    rcases component_eqs with ⟨add_eq, zero_eq, mul_eq, one_eq⟩
    constructor
    · intro a b c
      simpa only [add_eq] using add_assoc a b c
    · intro a
      simpa only [add_eq, zero_eq] using zero_add a
    · intro a
      simpa only [add_eq, zero_eq] using add_zero a
    · intro a b
      simpa only [add_eq] using add_comm a b
    · intro a b c
      simpa only [mul_eq] using mul_assoc a b c
    · intro a
      simpa only [mul_eq, one_eq] using one_mul a
    · intro a
      simpa only [mul_eq, one_eq] using mul_one a
    · intro a
      simpa only [mul_eq, zero_eq] using zero_mul a
    · intro a
      simpa only [mul_eq, zero_eq] using mul_zero a
    · intro a b c
      simpa only [add_eq, mul_eq] using left_distrib a b c
    · intro a b c
      simpa only [add_eq, mul_eq] using right_distrib a b c

structure RingTuple (A : M) extends SemiringTuple A where
  neg : UnaryGraph A

structure IsRing {A : M} (d : RingTuple A) : Prop extends IsSemiring d.toSemiringTuple where
  neg_add_cancel : ∀ a,
    d.toSemiringTuple.add.apply (d.neg.apply a) a = d.toSemiringTuple.zero

structure CommMonoidTuple (A : M) where
  mul : BinaryGraph A
  one : Elem A

structure IsCommMonoid {A : M} (d : CommMonoidTuple A) : Prop where
  mul_assoc : ∀ a b c, d.mul.apply (d.mul.apply a b) c = d.mul.apply a (d.mul.apply b c)
  one_mul : ∀ a, d.mul.apply d.one a = a
  mul_one : ∀ a, d.mul.apply a d.one = a
  mul_comm : ∀ a b, d.mul.apply a b = d.mul.apply b a

/-- The two direct parents are separate tuple components, as in Mathlib's
`CommRing extends Ring, CommMonoid`. -/
structure CommRingTuple (A : M) where
  ring : RingTuple A
  commMonoid : CommMonoidTuple A

structure IsCommRing {A : M} (d : CommRingTuple A) : Prop where
  ring_laws : IsRing d.ring
  commMonoid_laws : IsCommMonoid d.commMonoid
  mul_coherence : d.commMonoid.mul.apply = d.ring.toSemiringTuple.mul.apply
  one_coherence : d.commMonoid.one = d.ring.toSemiringTuple.one

@[instance_reducible] noncomputable def commRingOf {A : M}
    (d : CommRingTuple A) (h : IsCommRing d) :
    CommRing (Elem A) := by
  letI semiring : Semiring (Elem A) :=
    semiringOf d.ring.toSemiringTuple h.ring_laws.toIsSemiring
  letI neg : Neg (Elem A) := ⟨d.ring.neg.apply⟩
  letI sub : Sub (Elem A) := ⟨SubNegMonoid.sub'⟩
  letI zsmul : ZSMul (Elem A) := ⟨zsmulRec⟩
  letI intCast : IntCast (Elem A) := ⟨Int.castDef⟩
  have negCancel : ∀ a : Elem A, -a + a = 0 := by
    intro a
    change d.ring.toSemiringTuple.add.apply (d.ring.neg.apply a) a =
      d.ring.toSemiringTuple.zero
    exact h.ring_laws.neg_add_cancel a
  letI ring : Ring (Elem A) := Ring.mk (neg_add_cancel := negCancel)
  have mulComm : ∀ a b : Elem A, a * b = b * a := by
    intro a b
    change d.ring.toSemiringTuple.mul.apply a b =
      d.ring.toSemiringTuple.mul.apply b a
    rw [← h.mul_coherence]
    exact h.commMonoid_laws.mul_comm a b
  exact CommRing.mk mulComm

def CommRingComponentsMatch {A : M} (d : CommRingTuple A)
    (inst : CommRing (Elem A)) : Prop :=
  letI := inst
  (fun a b => a + b) = d.ring.toSemiringTuple.add.apply ∧
    (0 : Elem A) = d.ring.toSemiringTuple.zero ∧
    (fun a b => a * b) = d.ring.toSemiringTuple.mul.apply ∧
    (1 : Elem A) = d.ring.toSemiringTuple.one ∧
    (fun a => -a) = d.ring.neg.apply ∧
    (fun a b => a * b) = d.commMonoid.mul.apply ∧
    (1 : Elem A) = d.commMonoid.one

structure CommRingRealization {A : M} (d : CommRingTuple A) where
  inst : CommRing (Elem A)
  component_eqs : CommRingComponentsMatch d inst

theorem isCommRing_iff_realization {A : M} (d : CommRingTuple A) :
    IsCommRing d ↔ Nonempty (CommRingRealization d) := by
  constructor
  · intro h
    refine ⟨⟨commRingOf d h, ?_⟩⟩
    unfold CommRingComponentsMatch
    refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
    · funext a b
      change d.ring.toSemiringTuple.add.apply a b =
        d.ring.toSemiringTuple.add.apply a b
      rfl
    · change d.ring.toSemiringTuple.zero = d.ring.toSemiringTuple.zero
      rfl
    · funext a b
      change d.ring.toSemiringTuple.mul.apply a b =
        d.ring.toSemiringTuple.mul.apply a b
      rfl
    · change d.ring.toSemiringTuple.one = d.ring.toSemiringTuple.one
      rfl
    · funext a
      change d.ring.neg.apply a = d.ring.neg.apply a
      rfl
    · funext a b
      change d.ring.toSemiringTuple.mul.apply a b = d.commMonoid.mul.apply a b
      exact congrFun (congrFun h.mul_coherence.symm a) b
    · change d.ring.toSemiringTuple.one = d.commMonoid.one
      exact h.one_coherence.symm
  · rintro ⟨w⟩
    letI : CommRing (Elem A) := w.inst
    have component_eqs := w.component_eqs
    simp only [CommRingComponentsMatch] at component_eqs
    rcases component_eqs with
      ⟨add_eq, zero_eq, ring_mul_eq, ring_one_eq, neg_eq, comm_mul_eq, comm_one_eq⟩
    constructor
    · constructor
      · constructor
        · intro a b c
          simpa only [add_eq] using add_assoc a b c
        · intro a
          simpa only [add_eq, zero_eq] using zero_add a
        · intro a
          simpa only [add_eq, zero_eq] using add_zero a
        · intro a b
          simpa only [add_eq] using add_comm a b
        · intro a b c
          simpa only [ring_mul_eq] using mul_assoc a b c
        · intro a
          simpa only [ring_mul_eq, ring_one_eq] using one_mul a
        · intro a
          simpa only [ring_mul_eq, ring_one_eq] using mul_one a
        · intro a
          simpa only [ring_mul_eq, zero_eq] using zero_mul a
        · intro a
          simpa only [ring_mul_eq, zero_eq] using mul_zero a
        · intro a b c
          simpa only [add_eq, ring_mul_eq] using left_distrib a b c
        · intro a b c
          simpa only [add_eq, ring_mul_eq] using right_distrib a b c
      · intro a
        simpa only [add_eq, zero_eq, neg_eq] using neg_add_cancel a
    · constructor
      · intro a b c
        simpa only [comm_mul_eq] using mul_assoc a b c
      · intro a
        simpa only [comm_mul_eq, comm_one_eq] using one_mul a
      · intro a
        simpa only [comm_mul_eq, comm_one_eq] using mul_one a
      · intro a b
        simpa only [comm_mul_eq] using mul_comm a b
    · exact comm_mul_eq.symm.trans ring_mul_eq
    · exact comm_one_eq.symm.trans ring_one_eq

theorem semiring_first_gate_path {A : M} (d : SemiringTuple A) (h : IsSemiring d) :
    letI := semiringOf d h
    ∀ {a b : Elem A}, Odd a → Even b → Odd (a + b) := by
  letI := semiringOf d h
  intro a b ha hb
  exact @Odd.add_even (Elem A) (semiringOf d h) a b ha hb

theorem commRing_first_gate_path {A : M} (d : CommRingTuple A) (h : IsCommRing d) :
    letI := commRingOf d h
    ∀ (W : WeierstrassCurve (Elem A)) [W.IsCharThreeJNeZeroNF], W.b₄ = 0 := by
  letI := commRingOf d h
  intro W inst
  exact @WeierstrassCurve.b₄_of_isCharThreeJNeZeroNF (Elem A) (commRingOf d h) W inst

end DemLeanStructureSpike
