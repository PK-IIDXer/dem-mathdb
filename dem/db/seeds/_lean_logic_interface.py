"""Formula-only contract for the logical axioms consumed by the Lean branch."""
from collections.abc import Iterable

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from dem.db.models.inference import Axiom
from dem.db.models.language import Formula, Symbol
from dem.errors import NotFoundError, ValidationError
from dem.services.formula import FormulaService, compute_hash

LOGIC_AXIOMS = {
    "K": "φ → ψ → φ",
    "S": "(φ → ψ → χ) → (φ → ψ) → φ → χ",
    "forall_elim": "(∀ x. φ¹(x)) → φ¹(f)",
    "forall_distribution": "(∀ x. (φ¹(x) → ψ¹(x))) → (∀ x. φ¹(x)) → (∀ x. ψ¹(x))",
    "eq_refl": "x = x",
    "eq_subst": "x = y → φ¹(x) → φ¹(y)",
    "forall_const_intro": "φ → (∀ x. φ)",
    "peirce": "((φ → ψ) → φ) → φ",
    "bottom_elim": "⊥ → φ",
    "and_intro": "φ → ψ → (φ ∧ ψ)",
    "and_left": "(φ ∧ ψ) → φ",
    "and_right": "(φ ∧ ψ) → ψ",
    "or_left": "φ → (φ ∨ ψ)",
    "or_right": "ψ → (φ ∨ ψ)",
    "or_elim": "(φ → χ) → (ψ → χ) → (φ ∨ ψ) → χ",
    "exists_intro": "φ¹(f) → (∃ x. φ¹(x))",
    "exists_elim": "(∀ x. (φ¹(x) → ψ)) → (∃ x. φ¹(x)) → ψ",
    "not_elim": "¬(φ) → φ → ⊥",
    "not_intro": "(φ → ⊥) → ¬(φ)",
    "iff_left": "(φ ↔ ψ) → φ → ψ",
    "iff_right": "(φ ↔ ψ) → ψ → φ",
    "iff_intro": "(φ → ψ) → (ψ → φ) → (φ ↔ ψ)",
}


def resolve_logic_axioms(session: Session, candidates: Iterable[Axiom]) -> dict[str, int]:
    """Require exactly one distinct candidate per portable formula hash."""
    formulas = FormulaService(session)
    with session.no_autoflush:
        # The identity key identifies the persisted row even if an ORM
        # attribute has an unflushed edit. Values used to match formulas come
        # from SQL columns, never from dirty objects in the identity map.
        candidate_ids = set()
        for axiom in candidates:
            identity = inspect(axiom).identity
            if identity is None:
                raise ValidationError("logical candidates must be persisted axioms")
            candidate_ids.add(identity[0])
        by_hash: dict[str, set[int]] = {}
        rows = session.execute(
            select(Axiom.id, Formula.hash)
            .join(Formula, Formula.id == Axiom.formula_id)
            .where(Axiom.id.in_(candidate_ids))
        ).all()
        if {axiom_id for axiom_id, _ in rows} != candidate_ids:
            raise ValidationError("logical candidate axiom is not stored")
        for axiom_id, formula_hash in rows:
            by_hash.setdefault(formula_hash, set()).add(axiom_id)
        result = {}
        for role, text in LOGIC_AXIOMS.items():
            tokens, _ = formulas.parse_text(text)
            symbol_ids = {t.symbol_id for t in tokens if t.symbol_id is not None}
            public_ids = dict(session.execute(
                select(Symbol.id, Symbol.public_id).where(Symbol.id.in_(symbol_ids))
            ).all())
            if symbol_ids - public_ids.keys():
                raise NotFoundError("Symbol", min(symbol_ids - public_ids.keys()))
            expected_hash = compute_hash(tokens, public_ids)
            matches = by_hash.get(expected_hash, set())
            if len(matches) != 1:
                raise ValidationError(f"logical role {role!r}: expected one axiom, found {len(matches)}")
            result[role] = next(iter(matches))
        return result
