"""Generate the Lean sources of K0 and K-table.

Design: `docs/design/todo/lean-import-design.md` §3.8, §12.

    .\\.venv\\Scripts\\python.exe -m scripts.leanimport.generate \\
        --db <snapshot.db> --mapping leanimport\\mapping\\mathlib-v4.33.1.json \\
        --out work\\n11c

Every *statement* comes from the database.  The correspondence table supplies
the Mathlib expressions and the proofs, and Lean decides whether they hold:
a wrong interpretation makes a statement Lean cannot prove, so nothing in this
file has to be trusted.  ``sorry`` anywhere in the table is refused before a
line is written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass, field, replace
from pathlib import Path

from scripts.backtest.formula import parse
from scripts.leanimport import mapping as mapping_module
from scripts.leanimport.axioms import with_axiom_audit
from scripts.leanimport.mapping import Mapping, MappingError, TableRow, fill
from scripts.leanimport.model import UNIVERSE, Definition, LeanFoundation, Renderer

HEADER = """\
-- 生成物。手で編集しないこと。
-- 生成元: scripts/leanimport/generate.py
-- 設計:   docs/design/todo/lean-import-design.md §3.8
--
-- DB:      {database} (fingerprint {fingerprint})
-- 対応表:  {mapping} (sha256 {mapping_hash})
-- 模型:    {library} {library_version} ({commit}) の mapping 指定の模型
"""


@dataclass
class Report:
    """What was generated, for the run record (§12)."""

    database: str
    database_fingerprint: str
    mapping: str
    mapping_hash: str
    library_version: str
    library_commit: str
    k0_axioms: list[str] = field(default_factory=list)
    k0_default_proofs: list[str] = field(default_factory=list)
    table_rows: list[str] = field(default_factory=list)
    dropped: list[dict] = field(default_factory=list)
    files: dict[str, str] = field(default_factory=dict)
    additional_k0: dict[str, dict] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "database": self.database,
            "database_fingerprint": self.database_fingerprint,
            "mapping": self.mapping,
            "mapping_hash": self.mapping_hash,
            "library_version": self.library_version,
            "library_commit": self.library_commit,
            "k0_axiom_count": len(self.k0_axioms),
            "k0_axioms": self.k0_axioms,
            "k0_default_proofs": self.k0_default_proofs,
            "table_row_count": len(self.table_rows),
            "table_rows": self.table_rows,
            "dropped": self.dropped,
            "files": self.files,
            "additional_k0": self.additional_k0,
        }


def _doc(text: str) -> str:
    return f"/-- {text.replace('-/', '-/ ').replace('/-', '/ -')} -/"


def _binders(names: list[str]) -> str:
    return "".join(f" ({name} : {UNIVERSE})" for name in names)


def _parameter_names(definition: Definition) -> list[str]:
    if definition.kind == "quant_prop":
        return [f"v{param.id}" for param in definition.params]
    return [f"x{index + 1}" for index in range(len(definition.params))]


def _prelude(mapping: Mapping) -> str:
    imports = "\n".join(f"import {name}" for name in mapping.imports)
    return (
        f"{imports}\n\n"
        "set_option linter.unusedVariables false\n\n"
        "namespace DemLeanFoundation\n\n"
        f"/-- 模型の宇宙。型 = 集合 (設計 §2.1 の読み U1)。 -/\n"
        f"abbrev {UNIVERSE} := {mapping.universe}\n"
        f"{mapping.model_preamble}\n"
    )


def generate_k0(foundation: LeanFoundation, report: Report) -> str:
    """One theorem per non-definitional axiom: it holds in the model."""
    renderer = Renderer(foundation)
    mapping = foundation.mapping
    lines = [_prelude(mapping), ""]
    axioms = [
        (axiom, foundation.db.formula_tokens(axiom.formula_id))
        for axiom in foundation.non_definitional_axioms()
    ]
    needed = {token.symbol_id for _, tokens in axioms for token in tokens}
    prerequisites = []
    for definition in reversed(foundation.definitions()):
        if definition.symbol.id not in needed:
            continue
        row = mapping.row(foundation.public_id_of(definition.symbol.id))
        if row is None:
            raise MappingError(f"K0 needs a mapping for definition {definition.name!r}")
        prerequisites.append((definition, row))
        nodes = [definition.body]
        while nodes:
            node = nodes.pop()
            needed.add(node.symbol_id)
            nodes.extend(node.children)
    for definition, row in reversed(prerequisites):
        lines.extend(_definition_lines(renderer, definition, row))
    for index, (axiom, tokens) in enumerate(axioms):
        tree = parse(tokens, foundation.symbols)
        binders, _ = renderer.free_variable_binders(tree)
        statement = renderer.render(tree)
        proof = mapping.axiom_proofs.get(axiom.name)
        if proof is None:
            proof = mapping.default_axiom_proof
            report.k0_default_proofs.append(axiom.name)
        prefix = f"∀ {binders}, " if binders else ""
        lines.append(_doc(f"K0 {axiom.name}"))
        lines.append(f"theorem k0_{index} : {prefix}{statement} :=")
        lines.append(f"  {proof}")
        lines.append("")
        report.k0_axioms.append(axiom.name)
    lines.append("end DemLeanFoundation")
    return with_axiom_audit("\n".join(lines))


def generate_k_table(foundation: LeanFoundation, report: Report) -> str:
    """The generated definitions, their specs and one transfer lemma per row."""
    renderer = Renderer(foundation)
    mapping = foundation.mapping
    lines = [
        _prelude(mapping),
        "",
        "/-- The Lean type represented by a DEM carrier set. -/",
        "abbrev Elem (A : M) := {x : M // x ∈ A}",
        "",
    ]
    structure_predicates = (
        {item.predicate_public_id for item in mapping.structures.classes}
        if mapping.structures is not None
        else set()
    )
    for definition in foundation.definitions():
        # Rows are keyed by the symbol's public ID: that is the identity of a
        # vocabulary entry, and it is what the renderer looks up.
        public_id = foundation.public_id_of(definition.symbol.id)
        row = mapping.row(public_id)
        if row is None:
            report.dropped.append(
                {
                    "dem_name": definition.name,
                    "public_id": public_id,
                    "reason": "対応表に行が無い",
                }
            )
            continue
        lines.extend(_definition_lines(renderer, definition, row))
        if public_id not in structure_predicates:
            lines.extend(_transfer_lines(renderer, definition, row))
        report.table_rows.append(definition.name)
    lines.append(mapping.model_epilogue)
    lines.append("end DemLeanFoundation")
    if mapping.structures is not None:
        from scripts.leanimport.structure_bridges import generate_structure_bridges

        lines.append(generate_structure_bridges(mapping))
    return with_axiom_audit("\n".join(lines))


def generate_k_type(mapping: Mapping) -> str:
    """The one fixed bridge between a carrier set and Lean's element type."""
    if mapping.type_bridge == "class":
        return with_axiom_audit(Path(__file__).with_name("ClassKType.lean").read_text(encoding="utf-8"))
    base = r'''import KTable

set_option linter.unusedVariables false

namespace DemLeanFoundation

/-- Read a DEM subset as a Lean `Set (Elem A)`. -/
def subsetToSet (A s : M) : Set (Elem A) := {x | x.1 ∈ s}

/-- Read a Lean `Set (Elem A)` as the corresponding separated ZF set. -/
def setToSubset (A : M) (s : Set (Elem A)) : M :=
  ZFSet.sep (fun x => ∀ hx : x ∈ A, (⟨x, hx⟩ : Elem A) ∈ s) A

@[simp] theorem mem_setToSubset {A x : M} {s : Set (Elem A)} :
    x ∈ setToSubset A s ↔
      x ∈ A ∧ ∀ hx : x ∈ A, (⟨x, hx⟩ : Elem A) ∈ s := by
  exact ZFSet.mem_sep

theorem setToSubset_subset (A : M) (s : Set (Elem A)) :
    (setToSubset A s : Set M) ⊆ (A : Set M) := by
  intro x hx
  exact (mem_setToSubset.mp hx).1

theorem subset_roundtrip (A s : M) (h : (s : Set M) ⊆ (A : Set M)) :
    setToSubset A (subsetToSet A s) = s := by
  ext x
  simp only [mem_setToSubset, subsetToSet, Set.mem_ofPred_eq]
  constructor
  · exact fun hx => hx.2 hx.1
  · exact fun hx => ⟨h hx, fun _ => hx⟩

theorem set_roundtrip (A : M) (s : Set (Elem A)) :
    subsetToSet A (setToSubset A s) = s := by
  ext x
  simp only [subsetToSet, Set.mem_ofPred_eq, mem_setToSubset]
  constructor
  · exact fun hx => hx.2 x.2
  · exact fun hx => ⟨x.2, fun _ => hx⟩

theorem forall_elem_guard (A : M) (p : Elem A → Prop) :
    (∀ x : Elem A, p x) ↔ ∀ (x : M) (hx : x ∈ A), p ⟨x, hx⟩ := by
  constructor
  · exact fun h x hx => h ⟨x, hx⟩
  · exact fun h x => h x.1 x.2

theorem exists_elem_guard (A : M) (p : M → Prop) :
    (∃ x : Elem A, p x.1) ↔ ∃ (x : M), x ∈ A ∧ p x := by
  constructor
  · rintro ⟨x, hx⟩
    exact ⟨x.1, x.2, hx⟩
  · rintro ⟨x, hx, hp⟩
    exact ⟨⟨x, hx⟩, hp⟩

theorem forall_set_guard (A : M) (p : Set (Elem A) → Prop) :
    (∀ s, p s) ↔
      ∀ (t : M) (ht : (t : Set M) ⊆ (A : Set M)), p (subsetToSet A t) := by
  constructor
  · exact fun h _ _ => h _
  · intro h s
    simpa only [set_roundtrip] using h (setToSubset A s) (setToSubset_subset A s)

theorem exists_set_guard (A : M) (p : Set (Elem A) → Prop) :
    (∃ s, p s) ↔
      ∃ (t : M), (t : Set M) ⊆ (A : Set M) ∧ p (subsetToSet A t) := by
  constructor
  · rintro ⟨s, hs⟩
    exact ⟨setToSubset A s, setToSubset_subset A s, by simpa only [set_roundtrip]⟩
  · rintro ⟨t, ht, hp⟩
    exact ⟨subsetToSet A t, hp⟩

theorem elem_eq_iff (A : M) (x y : Elem A) : x.1 = y.1 ↔ x = y := by
  constructor
  · exact Subtype.ext
  · exact fun h => congrArg Subtype.val h

theorem elem_ne_iff (A : M) (x y : Elem A) : x.1 ≠ y.1 ↔ x ≠ y := by
  exact not_congr (elem_eq_iff A x y)

theorem mem_setToSubset_elem (A : M) (x : Elem A) (s : Set (Elem A)) :
    x.1 ∈ setToSubset A s ↔ x ∈ s := by
  constructor
  · intro h
    exact (mem_setToSubset.mp h).2 x.2
  · intro h
    exact mem_setToSubset.mpr ⟨x.2, fun hx => by simpa using h⟩

theorem empty_setToSubset (A : M) :
    (∅ : M) = setToSubset A (∅ : Set (Elem A)) := by
  ext z
  simp [mem_setToSubset]

theorem singleton_setToSubset (A : M) (x : Elem A) :
    ({x.1} : M) = setToSubset A ({x} : Set (Elem A)) := by
  ext z
  simp only [ZFSet.mem_singleton, mem_setToSubset, Set.mem_singleton_iff]
  constructor
  · intro h
    subst z
    exact ⟨x.2, fun _ => Subtype.ext rfl⟩
  · rintro ⟨_, h⟩
    exact congrArg Subtype.val (h (by assumption))

theorem union_setToSubset (A : M) (s t : Set (Elem A)) :
    setToSubset A s ∪ setToSubset A t = setToSubset A (s ∪ t) := by
  ext z
  simp only [ZFSet.mem_union, mem_setToSubset, Set.mem_union]
  constructor
  · rintro (⟨hzA, hs⟩ | ⟨hzA, ht⟩)
    · exact ⟨hzA, fun hzA' => Or.inl (hs hzA')⟩
    · exact ⟨hzA, fun hzA' => Or.inr (ht hzA')⟩
  · rintro ⟨hzA, h⟩
    rcases h hzA with hs | ht
    · exact Or.inl ⟨hzA, fun _ => hs⟩
    · exact Or.inr ⟨hzA, fun _ => ht⟩

theorem inter_setToSubset (A : M) (s t : Set (Elem A)) :
    setToSubset A s ∩ setToSubset A t = setToSubset A (s ∩ t) := by
  ext z
  simp only [ZFSet.mem_inter, mem_setToSubset, Set.mem_inter_iff]
  constructor
  · rintro ⟨⟨hzA, hs⟩, _, ht⟩
    exact ⟨hzA, fun hzA' => ⟨hs hzA', ht hzA'⟩⟩
  · rintro ⟨hzA, h⟩
    exact ⟨⟨hzA, fun hzA' => (h hzA').1⟩, hzA, fun hzA' => (h hzA').2⟩

theorem diff_setToSubset (A : M) (s t : Set (Elem A)) :
    setToSubset A s \ setToSubset A t = setToSubset A (s \ t) := by
  ext z
  simp only [ZFSet.mem_sdiff, mem_setToSubset, Set.mem_sdiff]
  constructor
  · rintro ⟨⟨hzA, hs⟩, hnt⟩
    exact ⟨hzA, fun hzA' => ⟨hs hzA', fun ht => hnt ⟨hzA, fun _ => ht⟩⟩⟩
  · rintro ⟨hzA, h⟩
    exact ⟨⟨hzA, fun hzA' => (h hzA').1⟩,
      fun ht => (h hzA).2 (ht.2 hzA)⟩

theorem setToSubset_empty (A : M) :
    setToSubset A (∅ : Set (Elem A)) = (∅ : M) :=
  (empty_setToSubset A).symm

theorem setToSubset_singleton (A : M) (x : Elem A) :
    setToSubset A ({x} : Set (Elem A)) = ({x.1} : M) :=
  (singleton_setToSubset A x).symm

theorem setToSubset_pair (A : M) (x y : Elem A) :
    setToSubset A ({x, y} : Set (Elem A)) = ({x.1} : M) ∪ ({y.1} : M) := by
  ext z
  simp only [mem_setToSubset, Set.mem_insert_iff, Set.mem_singleton_iff,
    ZFSet.mem_union, ZFSet.mem_singleton]
  constructor
  · rintro ⟨hzA, h⟩
    rcases h hzA with hx | hy
    · exact Or.inl (congrArg Subtype.val hx)
    · exact Or.inr (congrArg Subtype.val hy)
  · rintro (hx | hy)
    · subst z
      exact ⟨x.2, fun _ => Or.inl (Subtype.ext rfl)⟩
    · subst z
      exact ⟨y.2, fun _ => Or.inr (Subtype.ext rfl)⟩

theorem setToSubset_union (A : M) (s t : Set (Elem A)) :
    setToSubset A (s ∪ t) = setToSubset A s ∪ setToSubset A t :=
  (union_setToSubset A s t).symm

theorem setToSubset_inter (A : M) (s t : Set (Elem A)) :
    setToSubset A (s ∩ t) = setToSubset A s ∩ setToSubset A t :=
  (inter_setToSubset A s t).symm

theorem setToSubset_diff (A : M) (s t : Set (Elem A)) :
    setToSubset A (s \ t) = setToSubset A s \ setToSubset A t :=
  (diff_setToSubset A s t).symm

theorem setToSubset_inj (A : M) (s t : Set (Elem A)) :
    setToSubset A s = setToSubset A t ↔ s = t := by
  constructor
  · intro h
    simpa only [set_roundtrip] using congrArg (subsetToSet A) h
  · exact congrArg (setToSubset A)

theorem setToSubset_subset_iff (A : M) (s t : Set (Elem A)) :
    ((setToSubset A s : Set M) ⊆ (setToSubset A t : Set M)) ↔ s ⊆ t := by
  constructor
  · intro h x hx
    exact (mem_setToSubset_elem A x t).mp (h ((mem_setToSubset_elem A x s).mpr hx))
  · intro h z hz
    rcases mem_setToSubset.mp hz with ⟨hzA, hzs⟩
    exact mem_setToSubset.mpr ⟨hzA, fun hzA' => h (hzs hzA')⟩

theorem setToSubset_nonempty_iff (A : M) (s : Set (Elem A)) :
    ((setToSubset A s : Set M).Nonempty) ↔ s.Nonempty := by
  constructor
  · rintro ⟨x, hx⟩
    exact ⟨⟨x, (mem_setToSubset.mp hx).1⟩,
      (mem_setToSubset.mp hx).2 (mem_setToSubset.mp hx).1⟩
  · rintro ⟨x, hx⟩
    exact ⟨x.1, mem_setToSubset.mpr ⟨x.2, fun _ => hx⟩⟩

theorem setToSubset_subsingleton_iff (A : M) (s : Set (Elem A)) :
    ((setToSubset A s : Set M).Subsingleton) ↔ s.Subsingleton := by
  constructor
  · intro h x hx y hy
    apply Subtype.ext
    exact h ((mem_setToSubset_elem A x s).mpr hx)
      ((mem_setToSubset_elem A y s).mpr hy)
  · intro h x hx y hy
    have hx' := (mem_setToSubset.mp hx).2 (mem_setToSubset.mp hx).1
    have hy' := (mem_setToSubset.mp hy).2 (mem_setToSubset.mp hy).1
    exact congrArg Subtype.val
      (h hx' hy')

theorem setToSubset_nontrivial_iff (A : M) (s : Set (Elem A)) :
    ((setToSubset A s : Set M).Nontrivial) ↔ s.Nontrivial := by
  constructor
  · rintro ⟨x, hx, y, hy, hxy⟩
    exact ⟨⟨x, (mem_setToSubset.mp hx).1⟩,
      (mem_setToSubset.mp hx).2 (mem_setToSubset.mp hx).1,
      ⟨y, (mem_setToSubset.mp hy).1⟩,
      (mem_setToSubset.mp hy).2 (mem_setToSubset.mp hy).1,
      fun h => hxy (congrArg Subtype.val h)⟩
  · rintro ⟨x, hx, y, hy, hxy⟩
    exact ⟨x.1, (mem_setToSubset_elem A x s).mpr hx,
      y.1, (mem_setToSubset_elem A y s).mpr hy,
      fun h => hxy (Subtype.ext h)⟩

theorem subsetToSet_union (A s t : M)
    (hs : (s : Set M) ⊆ (A : Set M))
    (ht : (t : Set M) ⊆ (A : Set M)) :
    subsetToSet A s ∪ subsetToSet A t = subsetToSet A (s ∪ t) := by
  have hst : ((s ∪ t : M) : Set M) ⊆ (A : Set M) := by
    intro z hz
    rcases ZFSet.mem_union.mp hz with hz | hz
    · exact hs hz
    · exact ht hz
  apply (setToSubset_inj A _ _).mp
  rw [setToSubset_union, subset_roundtrip A s hs, subset_roundtrip A t ht]
  rw [subset_roundtrip A (s ∪ t) hst]

theorem subsetToSet_subset_iff (A s t : M)
    (hs : (s : Set M) ⊆ (A : Set M))
    (ht : (t : Set M) ⊆ (A : Set M)) :
    subsetToSet A s ⊆ subsetToSet A t ↔ (s : Set M) ⊆ (t : Set M) := by
  simpa only [subset_roundtrip A s hs, subset_roundtrip A t ht] using
    (setToSubset_subset_iff A (subsetToSet A s) (subsetToSet A t)).symm

theorem natZ_succ (n : Nat) : natZ (n + 1) = insert (natZ n) (natZ n) := rfl

theorem natZ_lt_forward {m n : Nat} (h : m < n) : natZ m ∈ natZ n := by
  induction n with
  | zero => exact absurd h (Nat.not_lt_zero _)
  | succ k ih =>
    rw [natZ_succ, ZFSet.mem_insert_iff]
    rcases Nat.lt_succ_iff_lt_or_eq.1 h with h | h
    · exact Or.inr (ih h)
    · exact Or.inl (congrArg natZ h)

theorem natZ_lt {m n : Nat} : m < n ↔ natZ m ∈ natZ n := by
  constructor
  · exact natZ_lt_forward
  · intro h
    rcases Nat.lt_trichotomy m n with hlt | rfl | hgt
    · exact hlt
    · exact absurd h (ZFSet.mem_irrefl _)
    · exact absurd (natZ_lt_forward hgt) (ZFSet.mem_asymm h)

theorem forall_nat_guard (p : M → Prop) :
    (∀ n : Nat, p (natZ n)) ↔ ∀ x : M, x ∈ ZFSet.omega → p x := by
  constructor
  · intro h x hx
    obtain ⟨n, rfl⟩ := natZ_of_mem_omega x hx
    exact h n
  · exact fun h n => h (natZ n) (natZ_mem_omega n)

theorem exists_nat_guard (p : M → Prop) :
    (∃ n : Nat, p (natZ n)) ↔ ∃ x : M, x ∈ ZFSet.omega ∧ p x := by
  constructor
  · rintro ⟨n, hn⟩
    exact ⟨natZ n, natZ_mem_omega n, hn⟩
  · rintro ⟨x, hx, hp⟩
    obtain ⟨n, rfl⟩ := natZ_of_mem_omega x hx
    exact ⟨n, hp⟩

/-- The empty carrier needs no inhabitedness or choice assumption. -/
noncomputable def empty_carrier_equiv : Set (Elem (∅ : M)) ≃
    {s : M // (s : Set M) ⊆ (↑(∅ : M) : Set M)} where
  toFun s := ⟨setToSubset ∅ s, setToSubset_subset ∅ s⟩
  invFun s := subsetToSet ∅ s.1
  left_inv := set_roundtrip ∅
  right_inv s := Subtype.ext (subset_roundtrip ∅ s.1 s.2)

end DemLeanFoundation'''
    return with_axiom_audit(base)


def _definition_lines(
    renderer: Renderer, definition: Definition, row: TableRow
) -> list[str]:
    names = _parameter_names(definition)
    preamble = [row.preamble, ""] if row.preamble else []
    if definition.kind == "quant_prop":
        body = renderer.render(definition.body)
        return [
            *preamble,
            _doc(f"{definition.name} (DEM の定義: 量化)"),
            f"def {row.lean_name} ({names[0]} : {UNIVERSE} → Prop) : Prop := {body}",
            "",
        ]
    if definition.kind == "predicate":
        body = renderer.render(definition.body, names)
        return [
            *preamble,
            _doc(f"{definition.name} (DEM の定義)"),
            f"def {row.lean_name}{_binders(names)} : Prop := {body}",
            "",
        ]
    if definition.kind == "function":
        body = renderer.render(definition.body, names)
        return [
            *preamble,
            _doc(f"{definition.name} (DEM の定義: 略記)"),
            f"noncomputable def {row.lean_name}{_binders(names)} : {UNIVERSE} := {body}",
            "",
        ]
    # A descriptive definition names the unique object its body describes; in
    # the model that object is taken with Lean's own choice (設計 §3.8).
    value = "v"
    body = renderer.render(definition.body, [*names, value])
    if row.witness is None or row.witness_proof is None:
        raise MappingError(f"row {row.dem_name!r} needs a witness and its proof")
    arguments = list(names)
    witness = fill(row.witness, arguments) if arguments else row.witness
    witness_proof = fill(row.witness_proof, arguments) if arguments else row.witness_proof
    applied = f"({row.lean_name} {' '.join(names)})" if names else row.lean_name
    at_value = renderer.render(definition.body, [*names, applied])
    lam = f"fun{_binders(names)} => " if names else ""
    quantified = f"∀{_binders(names)}, {at_value}" if names else at_value
    return [
        *preamble,
        _doc(f"{definition.name} (DEM の記述的定義)"),
        f"noncomputable def {row.lean_name}{_binders(names)} : {UNIVERSE} :=",
        f"  Classical.epsilon (fun ({value} : {UNIVERSE}) => {body})",
        "",
        _doc(f"{definition.name} の定義本体が {row.lean_name} で成り立つこと"),
        f"theorem {row.lean_name}_spec : {quantified} :=",
        f"  {lam}Classical.epsilon_spec",
        f"    (p := fun ({value} : {UNIVERSE}) => {body})",
        f"    ⟨{witness}, {witness_proof}⟩",
        "",
    ]


def _transfer_lines(
    renderer: Renderer, definition: Definition, row: TableRow
) -> list[str]:
    names = _parameter_names(definition)
    if row.native:
        mapping = renderer.mapping
        assert mapping.native_domain and mapping.native_embedding and mapping.native_projection
        native_arguments = [fill(mapping.native_embedding, [name]) for name in names]
        native_applied = f"({row.lean_name} {' '.join(native_arguments)})" if names else row.lean_name
        native_mathlib = fill(row.mathlib, names, strict=True) if names else row.mathlib
        relation = "↔" if definition.kind == "predicate" else "="
        native_rhs = native_mathlib if definition.kind == "predicate" else fill(mapping.native_embedding, [native_mathlib])
        native_binders = "".join(f" ({name} : {mapping.native_domain})" for name in names)
        native_prefix = f"∀{native_binders}, " if names else ""
        applied = f"({row.lean_name} {' '.join(names)})" if names else row.lean_name
        projected = [fill(mapping.native_projection, [name]) for name in names]
        projected_mathlib = fill(row.mathlib, projected, strict=True) if names else row.mathlib
        projected_rhs = projected_mathlib if definition.kind == "predicate" else fill(mapping.native_embedding, [projected_mathlib])
        primitive = mapping.primitive(mapping.translation_roles["is_set"])
        if primitive is None:
            raise MappingError("native table row has no sethood interpretation")
        guards = "".join(fill(primitive.lean, [name]) + " → " for name in names)
        prefix = f"∀{_binders(names)}, " if names else ""
        return [
            _doc(f"K-table {definition.name}: native set arguments"),
            f"theorem {row.lean_name}_table_coe : {native_prefix}{native_applied} {relation} {native_rhs} :=",
            f"  {row.transfer_proof}", "",
            _doc(f"K-table {definition.name}: guarded model arguments"),
            f"theorem {row.lean_name}_table : {prefix}{guards}({applied} {relation} {projected_rhs}) :=",
            f"  {row.guarded_transfer_proof}", "",
        ]
    applied = f"({row.lean_name} {' '.join(names)})" if names else row.lean_name
    mathlib = fill(row.mathlib, names, strict=True) if names else row.mathlib
    relation = "↔" if definition.kind in {"predicate", "quant_prop"} else "="
    binders = (f" ({names[0]} : {UNIVERSE} → Prop)"
               if definition.kind == "quant_prop" else _binders(names))
    prefix = f"∀{binders}, " if names else ""
    return [
        _doc(f"K-table {definition.name} = Mathlib の {mathlib}"),
        f"theorem {row.lean_name}_table : {prefix}{applied} {relation} {mathlib} :=",
        f"  {row.transfer_proof}",
        "",
    ]


def _fingerprint(foundation: LeanFoundation) -> str:
    from sqlalchemy import text as sql_text

    digest = hashlib.sha256()
    conn = foundation.db.connection
    for query in (
        "select id, public_id, name, arity, symbol_type_id from symbol order by id",
        "select id, name, formula_id, origin_kind, definition_id from axiom order by id",
        "select id, public_id, name, kind, new_symbol_id from definition order by id",
        "select formula_id, position, symbol_id, de_bruijn_index from formula_token order by formula_id, position",
    ):
        for row in conn.execute(sql_text(query)):
            digest.update(repr(tuple(row)).encode("utf-8"))
            digest.update(b"\n")
    return digest.hexdigest()[:20]


def _refuse_sorry(mapping: Mapping) -> None:
    hits = [
        name
        for name, proof in (
            *((row.dem_name, row.transfer_proof) for row in mapping.rows),
            *((row.dem_name, row.witness_proof or "") for row in mapping.rows),
            *((row.dem_name, row.guarded_transfer_proof or "") for row in mapping.rows),
            ("<model preamble>", mapping.model_preamble),
            ("<model epilogue>", mapping.model_epilogue),
            ("<native embedding>", mapping.native_embedding or ""),
            ("<native projection>", mapping.native_projection or ""),
            *mapping.axiom_proofs.items(),
            ("<default>", mapping.default_axiom_proof),
        )
        if "sorry" in proof
    ]
    if hits:
        raise MappingError(f"the correspondence table uses sorry: {sorted(set(hits))}")


def build(database: Path | str, mapping_path: Path, out: Path, *, additional_k0_systems: tuple[str, ...] = ()) -> Report:
    mapping = mapping_module.load(mapping_path)
    _refuse_sorry(mapping)
    foundation = LeanFoundation(database, mapping)
    report = Report(
        database=foundation.db.safe_url,
        database_fingerprint=_fingerprint(foundation),
        mapping=str(mapping_path),
        mapping_hash=mapping.content_hash,
        library_version=mapping.library_version,
        library_commit=mapping.library_commit,
    )
    header = HEADER.format(
        database=foundation.db.database_label,
        fingerprint=report.database_fingerprint,
        mapping=mapping_path.name,
        mapping_hash=mapping.content_hash[:16],
        library=mapping.library,
        library_version=mapping.library_version,
        commit=mapping.library_commit[:7],
    )
    out.mkdir(parents=True, exist_ok=True)
    if "IsSetModelSpike" in mapping.imports:
        spike = Path(__file__).with_name("IsSetModelSpike.lean")
        (out / spike.name).write_bytes(spike.read_bytes())
    try:
        sources = {
            "K0.lean": generate_k0(foundation, report),
            "KTable.lean": generate_k_table(foundation, report),
            "KType.lean": generate_k_type(mapping),
        }
        if len(set(additional_k0_systems)) != len(additional_k0_systems):
            raise MappingError("duplicate additional K0 system")
        for index, system in enumerate(additional_k0_systems, 1):
            if not system or system == mapping.axiom_system:
                raise MappingError("additional K0 needs a distinct, nonempty system")
            extra_mapping = replace(mapping, axiom_system=system)
            extra = LeanFoundation(database, extra_mapping)
            extra_report = replace(report, k0_axioms=[], k0_default_proofs=[])
            artifact = f"K0Extra{index}.lean"
            try:
                sources[artifact] = generate_k0(extra, extra_report)
            finally:
                extra.close()
            report.additional_k0[artifact] = {
                "system": system, "axioms": extra_report.k0_axioms,
                "default_proofs": extra_report.k0_default_proofs,
            }
    finally:
        foundation.close()
    for name, source in sources.items():
        text = f"{header}\n{source}\n"
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        report.files[name] = hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]
    (out / "generated.json").write_text(
        json.dumps(report.as_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", "--db", dest="database_url", required=True)
    parser.add_argument("--mapping", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--additional-k0-system", action="append", default=[])
    args = parser.parse_args(argv)
    report = build(args.database_url, args.mapping, args.out, additional_k0_systems=tuple(args.additional_k0_system))
    print(
        f"K0: {len(report.k0_axioms)} axioms "
        f"({len(report.k0_default_proofs)} with the default proof)"
    )
    print(f"K-table: {len(report.table_rows)} rows, {len(report.dropped)} dropped")
    for item in report.dropped:
        print(f"  dropped {item['dem_name']}: {item['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
