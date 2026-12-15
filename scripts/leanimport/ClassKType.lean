import KTable

namespace DemLeanFoundation

def subsetToSet (A s : M) : Set (Elem A) := {x | x.1 ∈ s}

def setToSubset (A : M) (s : Set (Elem A)) : M :=
  DemLeanIsSetSpike.collect (fun x => x ∈ A ∧ ∀ hx : x ∈ A, (⟨x, hx⟩ : Elem A) ∈ s)

theorem ext_members {s t : M} (h : ∀ x : M, x ∈ s ↔ x ∈ t) : s = t :=
  Class.ext (fun z => by simpa only [Class.coe_mem] using h (z : M))

theorem mem_setToSubset {A x : M} {s : Set (Elem A)} :
    x ∈ setToSubset A s ↔ x ∈ A ∧ ∀ hx : x ∈ A, (⟨x, hx⟩ : Elem A) ∈ s := by
  rw [setToSubset, DemLeanIsSetSpike.comprehension_model]
  exact ⟨And.right, fun h => ⟨⟨A, h.1⟩, h⟩⟩

theorem isSet_setToSubset (A : M) (hA : IsSet A) (s : Set (Elem A)) :
    IsSet (setToSubset A s) := by
  rcases hA with ⟨a, rfl⟩
  apply DemLeanIsSetSpike.isSet_of_bounded _ a
  intro z hz
  exact Class.coe_mem.mp hz.1

theorem setToSubset_subset (A : M) (hA : IsSet A) (s : Set (Elem A)) :
    demSubset (setToSubset A s) A :=
  ⟨isSet_setToSubset A hA s, hA, fun _ _ h => (mem_setToSubset.mp h).1⟩

theorem subset_roundtrip (A s : M) (_hA : IsSet A) (hs : demSubset s A) :
    setToSubset A (subsetToSet A s) = s := by
  apply ext_members
  intro x
  constructor
  · intro h
    exact (mem_setToSubset.mp h).2 (mem_setToSubset.mp h).1
  · intro hx
    have hxA := hs.2.2 x (isSet_of_mem hx) hx
    exact mem_setToSubset.mpr ⟨hxA, fun _ => hx⟩

theorem set_roundtrip (A : M) (s : Set (Elem A)) :
    subsetToSet A (setToSubset A s) = s := by
  apply Set.ext
  intro x
  constructor
  · intro h
    exact (mem_setToSubset.mp h).2 x.2
  · intro h
    exact mem_setToSubset.mpr ⟨x.2, fun _ => h⟩

theorem forall_elem_guard (A : M) (p : Elem A → Prop) :
    (∀ x : Elem A, p x) ↔ ∀ (x : M), IsSet x → ∀ hx : x ∈ A, p ⟨x, hx⟩ :=
  ⟨fun h x _ hx => h ⟨x, hx⟩, fun h x => h x.1 (isSet_of_mem x.2) x.2⟩

theorem exists_elem_guard (A : M) (p : M → Prop) :
    (∃ x : Elem A, p x.1) ↔ ∃ x : M, IsSet x ∧ x ∈ A ∧ p x := by
  constructor
  · rintro ⟨x, hx⟩
    exact ⟨x.1, isSet_of_mem x.2, x.2, hx⟩
  · rintro ⟨x, _, hx, hp⟩
    exact ⟨⟨x, hx⟩, hp⟩

theorem forall_set_guard (A : M) (hA : IsSet A) (p : Set (Elem A) → Prop) :
    (∀ s, p s) ↔ ∀ t : M, IsSet t → demSubset t A → p (subsetToSet A t) := by
  constructor
  · exact fun h t _ _ => h (subsetToSet A t)
  · intro h s
    simpa only [set_roundtrip] using h (setToSubset A s)
      (isSet_setToSubset A hA s) (setToSubset_subset A hA s)

theorem exists_set_guard (A : M) (hA : IsSet A) (p : Set (Elem A) → Prop) :
    (∃ s, p s) ↔ ∃ t : M, IsSet t ∧ demSubset t A ∧ p (subsetToSet A t) := by
  constructor
  · rintro ⟨s, hs⟩
    refine ⟨setToSubset A s, isSet_setToSubset A hA s, setToSubset_subset A hA s, ?_⟩
    simpa only [set_roundtrip] using hs
  · rintro ⟨t, _, _, hp⟩
    exact ⟨subsetToSet A t, hp⟩

theorem elem_eq_iff (A : M) (x y : Elem A) : x.1 = y.1 ↔ x = y :=
  ⟨Subtype.ext, fun h => congrArg Subtype.val h⟩

theorem elem_ne_iff (A : M) (x y : Elem A) : x.1 ≠ y.1 ↔ x ≠ y :=
  not_congr (elem_eq_iff A x y)

theorem mem_setToSubset_elem (A : M) (x : Elem A) (s : Set (Elem A)) :
    x.1 ∈ setToSubset A s ↔ x ∈ s :=
  ⟨fun h => (mem_setToSubset.mp h).2 x.2,
    fun h => mem_setToSubset.mpr ⟨x.2, fun _ => h⟩⟩

theorem mem_demEmpty (x : M) : x ∉ demEmpty := by
  intro h
  exact (DemLeanIsSetSpike.comprehension_model _ _).mp h |>.2

theorem isSet_demEmpty : IsSet demEmpty := by
  rw [demEmpty_table_coe]
  exact isSet_coe _

theorem isSet_demSingleton {x : M} (hx : IsSet x) : IsSet (demSingleton x) := by
  rcases hx with ⟨x, rfl⟩
  rw [demSingleton_table_coe]
  exact isSet_coe _

theorem mem_demSingleton {x z : M} (hx : IsSet x) : z ∈ demSingleton x ↔ z = x := by
  change z ∈ DemLeanIsSetSpike.collect (fun w => w = x ∨ w = x) ↔ z = x
  rw [DemLeanIsSetSpike.comprehension_model]
  constructor
  · rintro ⟨_, h | h⟩ <;> exact h
  · intro h
    subst z
    exact ⟨(DemLeanIsSetSpike.eligible_iff_isSet _).mpr hx, Or.inl rfl⟩

theorem mem_demUnion {s t z : M} (hs : IsSet s) (ht : IsSet t) :
    z ∈ demUnion s t ↔ z ∈ s ∨ z ∈ t := by
  rcases hs with ⟨s, rfl⟩
  rcases ht with ⟨t, rfl⟩
  rw [demUnion_table_coe]
  constructor
  · rintro ⟨z, rfl, hz⟩
    rcases ZFSet.mem_union.mp hz with h | h
    · exact Or.inl (Class.coe_mem.mpr h)
    · exact Or.inr (Class.coe_mem.mpr h)
  · rintro (⟨z, rfl, hz⟩ | ⟨z, rfl, hz⟩)
    · exact Class.coe_mem.mpr (ZFSet.mem_union.mpr (Or.inl hz))
    · exact Class.coe_mem.mpr (ZFSet.mem_union.mpr (Or.inr hz))

theorem mem_demInter {s t z : M} (hs : IsSet s) (ht : IsSet t) :
    z ∈ demInter s t ↔ z ∈ s ∧ z ∈ t := by
  rcases hs with ⟨s, rfl⟩
  rcases ht with ⟨t, rfl⟩
  rw [demInter_table_coe]
  constructor
  · rintro ⟨z, rfl, hz⟩
    exact ⟨Class.coe_mem.mpr (ZFSet.mem_inter.mp hz).1,
      Class.coe_mem.mpr (ZFSet.mem_inter.mp hz).2⟩
  · rintro ⟨⟨z, rfl, hz⟩, ht⟩
    exact Class.coe_mem.mpr (ZFSet.mem_inter.mpr ⟨hz, Class.coe_mem.mp ht⟩)

theorem mem_demDiff {s t z : M} (hs : IsSet s) (ht : IsSet t) :
    z ∈ demDiff s t ↔ z ∈ s ∧ z ∉ t := by
  rcases hs with ⟨s, rfl⟩
  rcases ht with ⟨t, rfl⟩
  rw [demDiff_table_coe]
  constructor
  · rintro ⟨z, rfl, hz⟩
    exact ⟨Class.coe_mem.mpr (ZFSet.mem_sdiff.mp hz).1,
      fun h => (ZFSet.mem_sdiff.mp hz).2 (Class.coe_mem.mp h)⟩
  · rintro ⟨⟨z, rfl, hz⟩, ht⟩
    exact Class.coe_mem.mpr (ZFSet.mem_sdiff.mpr ⟨hz, fun h => ht (Class.coe_mem.mpr h)⟩)

theorem setToSubset_empty (A : M) : setToSubset A (∅ : Set (Elem A)) = demEmpty := by
  apply ext_members
  intro z
  rw [mem_setToSubset]
  constructor
  · intro h
    exact False.elim (h.2 h.1)
  · intro h
    exact False.elim (mem_demEmpty _ h)

theorem setToSubset_singleton (A : M) (x : Elem A) :
    setToSubset A ({x} : Set (Elem A)) = demSingleton x.1 := by
  apply ext_members
  intro z
  rw [mem_setToSubset, mem_demSingleton (isSet_of_mem x.2)]
  constructor
  · rintro ⟨hz, h⟩
    exact congrArg Subtype.val (h hz)
  · intro h
    subst z
    exact ⟨x.2, fun _ => Subtype.ext rfl⟩

theorem setToSubset_pair (A : M) (x y : Elem A) :
    setToSubset A ({x,y} : Set (Elem A)) = demUnion (demSingleton x.1) (demSingleton y.1) := by
  apply ext_members
  intro z
  rw [mem_setToSubset, mem_demUnion (isSet_demSingleton (isSet_of_mem x.2))
    (isSet_demSingleton (isSet_of_mem y.2)), mem_demSingleton (isSet_of_mem x.2),
    mem_demSingleton (isSet_of_mem y.2)]
  constructor
  · rintro ⟨hz, h⟩
    rcases h hz with hx | hy
    · exact Or.inl (congrArg Subtype.val hx)
    · exact Or.inr (congrArg Subtype.val hy)
  · rintro (h | h)
    · subst z; exact ⟨x.2, fun _ => Or.inl (Subtype.ext rfl)⟩
    · subst z; exact ⟨y.2, fun _ => Or.inr (Subtype.ext rfl)⟩

theorem setToSubset_union (A : M) (hA : IsSet A) (s t : Set (Elem A)) :
    setToSubset A (s ∪ t) = demUnion (setToSubset A s) (setToSubset A t) := by
  apply ext_members
  intro z
  rw [mem_setToSubset, mem_demUnion (isSet_setToSubset A hA s) (isSet_setToSubset A hA t)]
  constructor
  · rintro ⟨hz, h⟩
    rcases h hz with hs | ht
    · exact Or.inl (mem_setToSubset.mpr ⟨hz, fun _ => hs⟩)
    · exact Or.inr (mem_setToSubset.mpr ⟨hz, fun _ => ht⟩)
  · rintro (hs | ht)
    · exact ⟨(mem_setToSubset.mp hs).1, fun h => Or.inl ((mem_setToSubset.mp hs).2 h)⟩
    · exact ⟨(mem_setToSubset.mp ht).1, fun h => Or.inr ((mem_setToSubset.mp ht).2 h)⟩

theorem setToSubset_inter (A : M) (hA : IsSet A) (s t : Set (Elem A)) :
    setToSubset A (s ∩ t) = demInter (setToSubset A s) (setToSubset A t) := by
  apply ext_members
  intro z
  rw [mem_setToSubset, mem_demInter (isSet_setToSubset A hA s) (isSet_setToSubset A hA t)]
  constructor
  · rintro ⟨hz, h⟩
    exact ⟨mem_setToSubset.mpr ⟨hz, fun hp => (h hp).1⟩,
      mem_setToSubset.mpr ⟨hz, fun hp => (h hp).2⟩⟩
  · rintro ⟨hs, ht⟩
    exact ⟨(mem_setToSubset.mp hs).1,
      fun hp => ⟨(mem_setToSubset.mp hs).2 hp, (mem_setToSubset.mp ht).2 hp⟩⟩

theorem setToSubset_diff (A : M) (hA : IsSet A) (s t : Set (Elem A)) :
    setToSubset A (s \ t) = demDiff (setToSubset A s) (setToSubset A t) := by
  apply ext_members
  intro z
  rw [mem_setToSubset, mem_demDiff (isSet_setToSubset A hA s) (isSet_setToSubset A hA t)]
  constructor
  · rintro ⟨hz, h⟩
    refine ⟨mem_setToSubset.mpr ⟨hz, fun hp => (h hp).1⟩, ?_⟩
    intro ht
    exact (h hz).2 ((mem_setToSubset.mp ht).2 hz)
  · rintro ⟨hs, ht⟩
    refine ⟨(mem_setToSubset.mp hs).1, fun hp => ⟨(mem_setToSubset.mp hs).2 hp, ?_⟩⟩
    intro h
    exact ht (mem_setToSubset.mpr ⟨hp, fun _ => h⟩)

theorem setToSubset_inj (A : M) (s t : Set (Elem A)) :
    setToSubset A s = setToSubset A t ↔ s = t := by
  constructor
  · intro h
    simpa only [set_roundtrip] using congrArg (subsetToSet A) h
  · exact congrArg (setToSubset A)

theorem setToSubset_subset_iff (A : M) (hA : IsSet A) (s t : Set (Elem A)) :
    demSubset (setToSubset A s) (setToSubset A t) ↔ s ⊆ t := by
  constructor
  · intro h x hx
    exact (mem_setToSubset_elem A x t).mp
      (h.2.2 x.1 (isSet_of_mem x.2) ((mem_setToSubset_elem A x s).mpr hx))
  · intro h
    refine ⟨isSet_setToSubset A hA s, isSet_setToSubset A hA t, ?_⟩
    intro z _ hz
    exact mem_setToSubset.mpr ⟨(mem_setToSubset.mp hz).1, fun hp => h ((mem_setToSubset.mp hz).2 hp)⟩

theorem setToSubset_nonempty_iff (A : M) (hA : IsSet A) (s : Set (Elem A)) :
    demNonempty (setToSubset A s) ↔ s.Nonempty := by
  constructor
  · rintro ⟨_, x, _, hx⟩
    exact ⟨⟨x, (mem_setToSubset.mp hx).1⟩, (mem_setToSubset.mp hx).2 (mem_setToSubset.mp hx).1⟩
  · rintro ⟨x, hx⟩
    exact ⟨isSet_setToSubset A hA s, x.1, isSet_of_mem x.2, (mem_setToSubset_elem A x s).mpr hx⟩

theorem setToSubset_subsingleton_iff (A : M) (hA : IsSet A) (s : Set (Elem A)) :
    demSubsingleton (setToSubset A s) ↔ s.Subsingleton := by
  constructor
  · intro h x hx y hy
    apply Subtype.ext
    exact h.2 x.1 (isSet_of_mem x.2) ((mem_setToSubset_elem A x s).mpr hx)
      y.1 (isSet_of_mem y.2) ((mem_setToSubset_elem A y s).mpr hy)
  · intro h
    refine ⟨isSet_setToSubset A hA s, ?_⟩
    intro x _ hx y _ hy
    exact congrArg Subtype.val (h ((mem_setToSubset.mp hx).2 (mem_setToSubset.mp hx).1)
      ((mem_setToSubset.mp hy).2 (mem_setToSubset.mp hy).1))

theorem setToSubset_nontrivial_iff (A : M) (hA : IsSet A) (s : Set (Elem A)) :
    demNontrivial (setToSubset A s) ↔ s.Nontrivial := by
  constructor
  · rintro ⟨_, x, _, hx, y, _, hy, hxy⟩
    exact ⟨⟨x, (mem_setToSubset.mp hx).1⟩, (mem_setToSubset.mp hx).2 (mem_setToSubset.mp hx).1,
      ⟨y, (mem_setToSubset.mp hy).1⟩, (mem_setToSubset.mp hy).2 (mem_setToSubset.mp hy).1,
      fun h => hxy (congrArg Subtype.val h)⟩
  · rintro ⟨x, hx, y, hy, hxy⟩
    exact ⟨isSet_setToSubset A hA s, x.1, isSet_of_mem x.2, (mem_setToSubset_elem A x s).mpr hx,
      y.1, isSet_of_mem y.2, (mem_setToSubset_elem A y s).mpr hy, fun h => hxy (Subtype.ext h)⟩

noncomputable def empty_carrier_equiv : Set (Elem demEmpty) ≃ {s : M // demSubset s demEmpty} where
  toFun s := ⟨setToSubset demEmpty s, setToSubset_subset demEmpty isSet_demEmpty s⟩
  invFun s := subsetToSet demEmpty s.1
  left_inv := set_roundtrip demEmpty
  right_inv s := Subtype.ext (subset_roundtrip demEmpty s.1 isSet_demEmpty s.2)

theorem natZ_succ (n : Nat) : natZ (n + 1) = insert (natZ n) (natZ n) := rfl

theorem natZ_lt_forward {m n : Nat} (h : m < n) : natZ m ∈ natZ n := by
  induction n with
  | zero => exact absurd h (Nat.not_lt_zero _)
  | succ k ih =>
    rw [natZ_succ, ZFSet.mem_insert_iff]
    rcases Nat.lt_succ_iff_lt_or_eq.1 h with h | h
    · exact Or.inr (ih h)
    · exact Or.inl (congrArg natZ h)

theorem natZ_lt {m n : Nat} : m < n ↔ (natZ m : M) ∈ (natZ n : M) := by
  rw [Class.coe_mem]
  constructor
  · exact natZ_lt_forward
  · intro h
    rcases Nat.lt_trichotomy m n with hlt | rfl | hgt
    · exact hlt
    · exact absurd h (ZFSet.mem_irrefl _)
    · exact absurd (natZ_lt_forward hgt) (ZFSet.mem_asymm h)

theorem forall_nat_guard (p : M → Prop) :
    (∀ n : Nat, p (natZ n : M)) ↔ ∀ x : M, IsSet x → x ∈ demOmega → p x := by
  constructor
  · intro h x hx hm
    rcases hx with ⟨x, rfl⟩
    rw [demOmega_table_coe, Class.coe_mem] at hm
    obtain ⟨n, rfl⟩ := natZ_of_mem_omega x hm
    exact h n
  · intro h n
    apply h (natZ n : M) (isSet_coe _)
    rw [demOmega_table_coe, Class.coe_mem]
    exact natZ_mem_omega n

theorem exists_nat_guard (p : M → Prop) :
    (∃ n : Nat, p (natZ n : M)) ↔ ∃ x : M, IsSet x ∧ x ∈ demOmega ∧ p x := by
  constructor
  · rintro ⟨n, hn⟩
    refine ⟨(natZ n : M), isSet_coe _, ?_, hn⟩
    rw [demOmega_table_coe, Class.coe_mem]
    exact natZ_mem_omega n
  · rintro ⟨x, ⟨x, rfl⟩, hm, hp⟩
    rw [demOmega_table_coe, Class.coe_mem] at hm
    obtain ⟨n, rfl⟩ := natZ_of_mem_omega x hm
    exact ⟨n, hp⟩

end DemLeanFoundation
