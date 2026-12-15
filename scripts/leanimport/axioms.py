"""Lean-specific trust policy shared by translation, import, and Lean checks."""
from __future__ import annotations

import re
from typing import Any

ALLOWED_LEAN_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})
AXIOM_REJECTION_REASON = "Lean の公理"

# Anonymous declarations are not retained in Lean's environment. Fail closed,
# including inside comments, rather than silently leaving a proof unaudited.
_EXAMPLE_DECLARATION = re.compile(r"\bexample\b")


class LeanAxiomError(ValueError):
    def __init__(self, detail: str, missing: tuple[str, ...] = ()) -> None:
        self.missing = missing
        super().__init__(f"{AXIOM_REJECTION_REASON}: {detail}")


def validate_axioms(source: dict[str, Any]) -> None:
    """Require an explicit, well-formed dependency list, including for no axioms."""
    if "axioms" not in source:
        raise LeanAxiomError("axioms key is missing")
    axioms = source["axioms"]
    if not isinstance(axioms, list) or any(
        not isinstance(name, str) or not name for name in axioms
    ):
        raise LeanAxiomError("axioms must be a list of nonempty names")
    unexpected = tuple(sorted(set(axioms) - ALLOWED_LEAN_AXIOMS))
    if unexpected:
        raise LeanAxiomError(", ".join(unexpected), unexpected)


def with_axiom_audit(source: str) -> str:
    """Audit every local theorem and definition, including generated helpers.

    Lean's local constant map is used instead of parsing theorem names. Imported
    constants are traversed transitively by collectAxioms when a local declaration
    uses them. Definitions are included to cover the named K-type equivalence.
    """
    if _EXAMPLE_DECLARATION.search(source):
        raise ValueError("cannot audit anonymous example declarations; use a named declaration")
    allowed = ", ".join(f"``{name}" for name in sorted(ALLOWED_LEAN_AXIOMS))
    return "import Lean\n" + source.rstrip() + f'''

-- BEGIN GENERATED LEAN AXIOM AUDIT
open Lean Elab Command in
run_cmd do
  let allowed : Array Name := #[{allowed}]
  let env ← getEnv
  for (name, info) in env.checked.get.constants.map₂.toList do
    if info matches .thmInfo _ | .defnInfo _ | .opaqueInfo _ then
      let axioms ← liftCoreM <| Lean.collectAxioms name
      let unexpected := axioms.filter fun ax => !allowed.contains ax
      unless unexpected.isEmpty do
        throwError "Lean axiom policy: {{name}} depends on {{unexpected}}"
-- END GENERATED LEAN AXIOM AUDIT
'''
