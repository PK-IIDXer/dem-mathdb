import IsSetModelSpike

namespace Countermodel

open DemLeanIsSetSpike

def looseIsSet (_ : M) : Prop := True

def pair (a b : M) : M := collect fun x => x = a ∨ x = b
def union (a : M) : M := collect fun x => ∃ w : M, w ∈ a ∧ x ∈ w
def binaryUnion (a b : M) : M := union (pair a b)

theorem union_univ_empty : binaryUnion Class.univ ∅ = (∅ : M) := by
  apply Class.ext
  intro s
  change (∃ w : M, w ∈ pair Class.univ ∅ ∧ (s : M) ∈ w) ↔ False
  constructor
  · rintro ⟨w, hw, hs⟩
    obtain ⟨he, hp⟩ := (comprehension_model _ w).mp hw
    rcases hp with hp | hp
    · subst w
      exact no_universal_set ((eligible_iff_isSet _).mp he)
    · subst w
      exact Class.notMem_empty _ hs
  · exact False.elim

theorem binary_union_membership_fails :
    ¬(∀ a b : M, looseIsSet a → looseIsSet b → ∀ z : M,
      z ∈ binaryUnion a b ↔ (∃ c : M, z ∈ c) ∧ (z ∈ a ∨ z ∈ b)) := by
  intro h
  let z : M := ((∅ : ZFSet) : M)
  have hz : z ∈ (Class.univ : M) := Class.mem_univ.mpr ⟨∅, rfl⟩
  have he : ∃ c : M, z ∈ c := ⟨Class.univ, hz⟩
  have hu := (h Class.univ ∅ True.intro True.intro z).mpr ⟨he, Or.inl hz⟩
  rw [union_univ_empty] at hu
  exact Class.notMem_empty z hu

def subset (a b : M) : Prop :=
  looseIsSet a ∧ looseIsSet b ∧ ∀ z : M, looseIsSet z → z ∈ a → z ∈ b

theorem subset_union_left_fails :
    ¬(∀ x y z : M, looseIsSet x → looseIsSet y → looseIsSet z →
      subset y x → subset z x → subset y (binaryUnion y z)) := by
  intro h
  have hu : subset Class.univ Class.univ := ⟨True.intro, True.intro, fun _ _ hz => hz⟩
  have he : subset ∅ Class.univ :=
    ⟨True.intro, True.intro, fun w _ hw => False.elim (Class.notMem_empty w hw)⟩
  have bad := (h Class.univ Class.univ ∅ True.intro True.intro True.intro hu he).2.2
  have hz : ((∅ : ZFSet) : M) ∈ (Class.univ : M) := Class.mem_univ.mpr ⟨∅, rfl⟩
  have hb := bad ((∅ : ZFSet) : M) True.intro hz
  rw [union_univ_empty] at hb
  exact Class.notMem_empty _ hb

theorem missing_set_eligibility :
    ¬(∀ a : M, looseIsSet a → ∃ b : M, a ∈ b) := by
  intro h
  exact no_universal_set ((eligible_iff_isSet _).mp (h Class.univ True.intro))

end Countermodel

#print axioms Countermodel.union_univ_empty
#print axioms Countermodel.binary_union_membership_fails
#print axioms Countermodel.subset_union_left_fails
#print axioms Countermodel.missing_set_eligibility
