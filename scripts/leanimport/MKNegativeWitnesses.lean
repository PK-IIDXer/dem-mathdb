import Lean
import IsSetModelSpike
namespace DemLeanMKNegative
open DemLeanIsSetSpike

theorem eligibility_cannot_be_removed :
    ¬(∀ (φ : M → Prop) (a : M), a ∈ collect φ ↔ φ a) := by
  intro h
  have hm := (h (fun _ => True) Class.univ).mpr trivial
  exact no_universal_set ((eligible_iff_isSet _).mp ⟨_, hm⟩)

theorem one_way_membership_cannot_imply_equality :
    ¬(∀ x y : M, (∀ z : M, z ∈ x → z ∈ y) → x = y) := by
  intro h
  have eq := h ((∅ : ZFSet) : M) Class.univ (by
    intro z hz
    exact False.elim (Class.notMem_empty z (by simpa only [Class.coe_empty] using hz)))
  exact no_universal_set (eq ▸ (show IsSet ((∅ : ZFSet) : M) from ⟨∅, rfl⟩))

end DemLeanMKNegative
