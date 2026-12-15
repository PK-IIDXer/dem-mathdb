import Mathlib.SetTheory.ZFC.Class

namespace DemLeanIsSetSpike

abbrev M := Class.{0}

def IsSet (a : M) : Prop := ∃ s : ZFSet.{0}, (s : M) = a

def collect (φ : M → Prop) : M := fun s => φ (s : M)

theorem eligible_iff_isSet (a : M) : (∃ b : M, a ∈ b) ↔ IsSet a := by
  constructor
  · rintro ⟨_, s, hs, _⟩
    exact ⟨s, hs⟩
  · rintro ⟨s, rfl⟩
    exact ⟨Class.univ, Class.mem_univ.mpr ⟨s, rfl⟩⟩

-- DSS: ∀ a. IsSet(a) → (∃ b. a ∈ b)
theorem ax_set_is_element : ∀ a : M, IsSet a → (∃ b : M, a ∈ b) := by
  intro a ha
  exact (eligible_iff_isSet a).mpr ha

theorem comprehension_model (φ : M → Prop) (a : M) :
    a ∈ collect φ ↔ (∃ b : M, a ∈ b) ∧ φ a := by
  constructor
  · rintro ⟨s, rfl, h⟩
    exact ⟨(eligible_iff_isSet _).mpr ⟨s, rfl⟩, h⟩
  · rintro ⟨h, hp⟩
    obtain ⟨s, rfl⟩ := (eligible_iff_isSet a).mp h
    exact ⟨s, rfl, hp⟩

theorem isSet_of_bounded (φ : M → Prop) (b : ZFSet.{0})
    (h : ∀ s : ZFSet.{0}, φ (s : M) → s ∈ b) : IsSet (collect φ) := by
  refine ⟨ZFSet.sep (fun s => φ (s : M)) b, Class.ext fun s => ?_⟩
  change s ∈ ZFSet.sep (fun s => φ (s : M)) b ↔ φ (s : M)
  rw [ZFSet.mem_sep]
  exact ⟨And.right, fun hp => ⟨h s hp, hp⟩⟩

-- DSS: ∀ x. ∀ y. IsSet(x) → IsSet(y) → (∀ z. (z ∈ x ↔ z ∈ y)) → x = y
theorem ax_extensionality : ∀ x y : M, IsSet x → IsSet y →
    (∀ z : M, z ∈ x ↔ z ∈ y) → x = y := by
  intro x y _ _ h
  exact Class.ext fun s => by simpa only [Class.coe_mem] using h (s : M)

-- DSS: IsSet(({|} x. φ¹(x))) → (∀ a. (a ∈ ({|} x. φ¹(x)) ↔ ((∃ b. a ∈ b) ∧ φ¹(a))))
theorem ax_comprehension_mem (φ : M → Prop) : IsSet (collect φ) →
    ∀ a : M, a ∈ collect φ ↔ (∃ b : M, a ∈ b) ∧ φ a := by
  intro _ a
  exact comprehension_model φ a

-- DSS: (∀ x. (φ¹(x) ↔ ψ¹(x))) → ({|} x. φ¹(x)) = ({|} x. ψ¹(x))
theorem ax_comprehension_ext (φ ψ : M → Prop) :
    (∀ x : M, φ x ↔ ψ x) → collect φ = collect ψ := by
  intro h
  exact Class.ext fun s => h (s : M)

-- DSS: ∀ a. IsSet(a) → IsSet(({|} x. (x ∈ a ∧ φ¹(x))))
theorem ax_separation (φ : M → Prop) : ∀ a : M, IsSet a →
    IsSet (collect fun x => x ∈ a ∧ φ x) := by
  rintro _ ⟨a, rfl⟩
  exact isSet_of_bounded _ a fun _ h => Class.coe_mem.mp h.1

-- DSS: ∀ a. ∀ b. IsSet(({|} x. (x = a ∨ x = b)))
theorem ax_pairing : ∀ a b : M, IsSet (collect fun x => x = a ∨ x = b) := by
  classical
  intro a b
  by_cases ha : IsSet a
  · obtain ⟨a, rfl⟩ := ha
    by_cases hb : IsSet b
    · obtain ⟨b, rfl⟩ := hb
      apply isSet_of_bounded _ ({a, b} : ZFSet)
      intro s hs
      rcases hs with hs | hs
      · exact ZFSet.mem_pair.mpr (Or.inl (Class.ofSet.inj hs))
      · exact ZFSet.mem_pair.mpr (Or.inr (Class.ofSet.inj hs))
    · apply isSet_of_bounded _ ({a} : ZFSet)
      intro s hs
      rcases hs with hs | hs
      · exact ZFSet.mem_singleton.mpr (Class.ofSet.inj hs)
      · exact False.elim (hb ⟨s, hs⟩)
  · by_cases hb : IsSet b
    · obtain ⟨b, rfl⟩ := hb
      apply isSet_of_bounded _ ({b} : ZFSet)
      intro s hs
      rcases hs with hs | hs
      · exact False.elim (ha ⟨s, hs⟩)
      · exact ZFSet.mem_singleton.mpr (Class.ofSet.inj hs)
    · apply isSet_of_bounded _ (∅ : ZFSet)
      intro s hs
      exact False.elim (hs.elim (fun hs => ha ⟨s, hs⟩) (fun hs => hb ⟨s, hs⟩))

-- DSS: ∀ a. IsSet(a) → IsSet(({|} x. (∃ w. (w ∈ a ∧ x ∈ w))))
theorem ax_union : ∀ a : M, IsSet a →
    IsSet (collect fun x => ∃ w : M, w ∈ a ∧ x ∈ w) := by
  rintro _ ⟨a, rfl⟩
  apply isSet_of_bounded _ (ZFSet.sUnion a)
  rintro s ⟨w, hw, hsw⟩
  obtain ⟨w, rfl, hw⟩ := hw
  exact ZFSet.mem_sUnion.mpr ⟨w, hw, Class.coe_mem.mp hsw⟩

-- DSS: ∀ a. IsSet(a) → IsSet(({|} x. (IsSet(x) ∧ (∀ w. (w ∈ x → w ∈ a)))))
theorem ax_powerset : ∀ a : M, IsSet a →
    IsSet (collect fun x => IsSet x ∧ ∀ w : M, w ∈ x → w ∈ a) := by
  rintro _ ⟨a, rfl⟩
  apply isSet_of_bounded _ (ZFSet.powerset a)
  intro s hs
  exact ZFSet.mem_powerset.mpr fun w hw =>
    Class.coe_mem.mp (hs.2 (w : M) (Class.coe_mem.mpr hw))

theorem collect_empty : collect (fun _ : M => False) = ((∅ : ZFSet) : M) := by
  apply Class.ext
  intro s
  simp only [collect, Class.coe_apply, ZFSet.notMem_empty, iff_self]

def demEmpty : M := collect (fun _ : M => False)

theorem collect_succ (a : ZFSet.{0}) :
    collect (fun w : M => w ∈ (a : M) ∨ w = (a : M)) = ((insert a a : ZFSet) : M) := by
  apply Class.ext
  intro s
  have hi : (s : M) = (a : M) ↔ s = a := ⟨Class.ofSet.inj, congrArg Class.ofSet⟩
  simpa only [collect, Class.coe_mem, Class.coe_apply, ZFSet.mem_insert_iff, hi] using
    (or_comm : s ∈ a ∨ s = a ↔ s = a ∨ s ∈ a)

-- DSS: ∃ u. (IsSet(u) ∧ (∅ ∈ u ∧ (∀ z. (z ∈ u → ({|} w. (w ∈ z ∨ w = z)) ∈ u))))
theorem ax_infinity : ∃ u : M, IsSet u ∧ (demEmpty ∈ u ∧
    ∀ z : M, z ∈ u → collect (fun w : M => w ∈ z ∨ w = z) ∈ u) := by
  refine ⟨(ZFSet.omega : M), ⟨ZFSet.omega, rfl⟩, ?_, ?_⟩
  · rw [demEmpty, collect_empty]
    exact Class.coe_mem.mpr ZFSet.omega_zero
  · rintro _ ⟨z, rfl, hz⟩
    rw [collect_succ]
    exact Class.coe_mem.mpr (ZFSet.omega_succ hz)

-- DSS: ∀ a. IsSet(a) → (∀ x. (x ∈ a → (∃ y. ((∃ c. y ∈ c) ∧ (φ²(x, y) ∧ (∀ w. ((∃ c. w ∈ c) → φ²(x, w) → w = y))))))) → IsSet(({|} y. (∃ x. (x ∈ a ∧ φ²(x, y)))))
theorem ax_replacement (φ : M → M → Prop) : ∀ a : M, IsSet a →
    (∀ x : M, x ∈ a → ∃ y : M, (∃ c : M, y ∈ c) ∧
      (φ x y ∧ ∀ w : M, (∃ c : M, w ∈ c) → φ x w → w = y)) →
    IsSet (collect fun y => ∃ x : M, x ∈ a ∧ φ x y) := by
  classical
  rintro _ ⟨a, rfl⟩ h
  have he : ∀ i : a, ∃ y : ZFSet.{0}, φ (i.val : M) (y : M) ∧
      ∀ w : ZFSet.{0}, φ (i.val : M) (w : M) → w = y := by
    intro i
    obtain ⟨y, hy, hφ, hu⟩ := h (i.val : M) (Class.coe_mem.mpr i.property)
    obtain ⟨y, rfl⟩ := (eligible_iff_isSet y).mp hy
    refine ⟨y, hφ, fun w hw => ?_⟩
    exact Class.ofSet.inj (hu (w : M) ((eligible_iff_isSet _).mpr ⟨w, rfl⟩) hw)
  choose f hf using he
  apply isSet_of_bounded _ (ZFSet.range f)
  rintro s ⟨x, hx, hφ⟩
  obtain ⟨x, rfl, hx⟩ := hx
  exact ZFSet.mem_range.mpr ⟨⟨x, hx⟩, ((hf ⟨x, hx⟩).2 s hφ).symm⟩

noncomputable def pick (x : M) : ZFSet.{0} := by
  classical
  exact if h : ∃ s : ZFSet.{0}, x s then Classical.choose h else ∅

theorem pick_mem (x : M) (h : ∃ y : M, y ∈ x) : (pick x : M) ∈ x := by
  classical
  have he : ∃ s : ZFSet.{0}, x s := by
    obtain ⟨_, s, _, hs⟩ := h
    exact ⟨s, hs⟩
  unfold pick
  rw [dif_pos he]
  exact Class.coe_mem.mpr (Classical.choose_spec he)

def selected (a : M) : M := collect fun z => ∃ x : M, x ∈ a ∧ z = (pick x : M)

theorem selected_spec (a : M)
    (hn : ∀ x : M, x ∈ a → IsSet x ∧ ∃ y : M, y ∈ x)
    (hd : ∀ x y : M, x ∈ a → y ∈ a → ¬x = y → ¬∃ z : M, z ∈ x ∧ z ∈ y) :
    ∀ x : M, x ∈ a → ∃ z : M, z ∈ x ∧ (z ∈ selected a ∧
      ∀ w : M, w ∈ x → w ∈ selected a → w = z) := by
  intro x hx
  refine ⟨(pick x : M), pick_mem x (hn x hx).2, ?_, ?_⟩
  · exact (comprehension_model _ _).mpr
      ⟨(eligible_iff_isSet _).mpr ⟨pick x, rfl⟩, x, hx, rfl⟩
  · intro w hw hwc
    obtain ⟨_, y, hy, he⟩ := (comprehension_model _ _).mp hwc
    by_cases hxy : x = y
    · subst y
      exact he
    · exact False.elim (hd x y hx hy hxy ⟨w, hw, he.symm ▸ pick_mem y (hn y hy).2⟩)

-- DSS: ∀ a. IsSet(a) → (∀ x. (x ∈ a → (IsSet(x) ∧ (∃ y. y ∈ x)))) → (∀ x. ∀ y. (x ∈ a → y ∈ a → ¬(x = y) → ¬(∃ z. (z ∈ x ∧ z ∈ y)))) → (∃ c. (IsSet(c) ∧ (∀ x. (x ∈ a → (∃ z. (z ∈ x ∧ (z ∈ c ∧ (∀ w. (w ∈ x → w ∈ c → w = z)))))))))
theorem ax_choice : ∀ a : M, IsSet a →
    (∀ x : M, x ∈ a → IsSet x ∧ ∃ y : M, y ∈ x) →
    (∀ x y : M, x ∈ a → y ∈ a → ¬x = y → ¬∃ z : M, z ∈ x ∧ z ∈ y) →
    ∃ c : M, IsSet c ∧ ∀ x : M, x ∈ a → ∃ z : M, z ∈ x ∧ (z ∈ c ∧
      ∀ w : M, w ∈ x → w ∈ c → w = z) := by
  rintro _ ⟨a, rfl⟩ hn hd
  refine ⟨selected (a : M), ?_, selected_spec (a : M) hn hd⟩
  apply isSet_of_bounded _ (ZFSet.range fun i : a => pick (i.val : M))
  rintro s ⟨x, hx, hs⟩
  obtain ⟨x, rfl, hx⟩ := hx
  exact ZFSet.mem_range.mpr ⟨⟨x, hx⟩, (Class.ofSet.inj hs).symm⟩

-- DSS: ∀ a. ∀ b. a ∈ b → IsSet(a)
theorem ax_purity : ∀ a b : M, a ∈ b → IsSet a := by
  rintro _ _ ⟨s, hs, _⟩
  exact ⟨s, hs⟩

-- DSS: ∀ a. (a ∈ ({|} x. φ¹(x)) ↔ ((∃ b. a ∈ b) ∧ φ¹(a)))
theorem ax_class_comprehension (φ : M → Prop) :
    ∀ a : M, a ∈ collect φ ↔ (∃ b : M, a ∈ b) ∧ φ a := comprehension_model φ

-- DSS: ∀ x. ∀ y. (∀ z. (z ∈ x ↔ z ∈ y)) → x = y
theorem ax_class_extensionality : ∀ x y : M, (∀ z : M, z ∈ x ↔ z ∈ y) → x = y := by
  intro x y h
  exact Class.ext fun s => by simpa only [Class.coe_mem] using h (s : M)

theorem russell : ¬IsSet (collect fun x : M => ¬x ∈ x) := by
  intro hs
  let r := collect fun x : M => ¬x ∈ x
  have he : ∃ b : M, r ∈ b := (eligible_iff_isSet r).mpr hs
  have hi : r ∈ r ↔ ¬r ∈ r := by
    exact (comprehension_model _ r).trans (and_iff_right he)
  have hn : ¬r ∈ r := fun h => (hi.mp h) h
  exact hn (hi.mpr hn)

theorem no_universal_set : ¬IsSet (Class.univ : M) := by
  intro h
  exact Class.univ_notMem_univ (Class.mem_univ.mpr h)

-- Mutation: every unrestricted comprehension denotes a set.
theorem mutation_unrestricted_comprehension :
    ¬(∀ φ : M → Prop, IsSet (collect φ)) := by
  intro h
  exact russell (h _)

-- Mutation: separation without the IsSet(a) antecedent.
theorem mutation_separation_without_set_guard :
    ¬(∀ (φ : M → Prop) (a : M), IsSet (collect fun x => x ∈ a ∧ φ x)) := by
  intro h
  have he : collect (fun x : M => x ∈ Class.univ ∧ True) = Class.univ := by
    apply Class.ext
    intro s
    simp only [collect, Class.coe_mem, Class.mem_univ_hom, and_self]
  exact no_universal_set (he ▸ h (fun _ => True) Class.univ)

-- Mutation: replacement without the uniqueness condition.
theorem mutation_replacement_without_uniqueness :
    ¬(∀ (φ : M → M → Prop) (a : M), IsSet a →
      (∀ x : M, x ∈ a → ∃ y : M, (∃ c : M, y ∈ c) ∧ φ x y) →
      IsSet (collect fun y => ∃ x : M, x ∈ a ∧ φ x y)) := by
  intro h
  let a : M := (({∅} : ZFSet) : M)
  have hz : ((∅ : ZFSet) : M) ∈ a := by
    exact Class.coe_mem.mpr (ZFSet.mem_singleton.mpr rfl)
  have he : collect (fun _ : M => ∃ x : M, x ∈ a ∧ True) = Class.univ := by
    apply Class.ext
    intro s
    exact ⟨fun _ => True.intro, fun _ => ⟨((∅ : ZFSet) : M), hz, True.intro⟩⟩
  apply no_universal_set
  rw [← he]
  exact h (fun _ _ => True) a ⟨{∅}, rfl⟩ (fun _ _ =>
    ⟨((∅ : ZFSet) : M), (eligible_iff_isSet _).mpr ⟨∅, rfl⟩, True.intro⟩)

-- Removing IsSet(c) permits a class-sized selection, even for a proper family.
theorem mutation_choice_without_set_bound : ∀ a : M,
    (∀ x : M, x ∈ a → IsSet x ∧ ∃ y : M, y ∈ x) →
    (∀ x y : M, x ∈ a → y ∈ a → ¬x = y → ¬∃ z : M, z ∈ x ∧ z ∈ y) →
    ∃ c : M, ∀ x : M, x ∈ a → ∃ z : M, z ∈ x ∧ (z ∈ c ∧
      ∀ w : M, w ∈ x → w ∈ c → w = z) := by
  intro a hn hd
  exact ⟨selected a, selected_spec a hn hd⟩

-- A false choice mutation: permit an empty member of the family.
theorem mutation_choice_without_nonempty :
    ¬(∀ a : M, IsSet a → (∀ x : M, x ∈ a → IsSet x) →
      (∀ x y : M, x ∈ a → y ∈ a → ¬x = y → ¬∃ z : M, z ∈ x ∧ z ∈ y) →
      ∃ c : M, IsSet c ∧ ∀ x : M, x ∈ a → ∃ z : M, z ∈ x ∧ (z ∈ c ∧
        ∀ w : M, w ∈ x → w ∈ c → w = z)) := by
  intro h
  let e : M := ((∅ : ZFSet) : M)
  let a : M := (({∅} : ZFSet) : M)
  have hm : ∀ x : M, x ∈ a → x = e := by
    rintro _ ⟨x, rfl, hx⟩
    exact congrArg Class.ofSet (ZFSet.mem_singleton.mp hx)
  have he : e ∈ a := Class.coe_mem.mpr (ZFSet.mem_singleton.mpr rfl)
  obtain ⟨c, _, hc⟩ := h a ⟨{∅}, rfl⟩ (fun x hx => ax_purity x a hx)
    (fun x y hx hy hn => False.elim (hn ((hm x hx).trans (hm y hy).symm)))
  obtain ⟨z, hz, _⟩ := hc e he
  exact Class.notMem_empty z (by simpa only [e, Class.coe_empty] using hz)

end DemLeanIsSetSpike
