"""A second logical basis built here, without importing any public release seed.

The fourteen schemas deliberately duplicate mathematical specifications, not
the production interface table: a wrong interface formula must fail this test.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from dem.db.models.inference import Axiom, AxiomSystem
from dem.db.models.language import Namespace, Symbol
from dem.db.models.theorem import Proof, ProofStep, Theorem
from dem.db.seeds._variable_pool import SeedSymbolService, ensure_variable
from dem.db.seeds.lean_foundation import (
    LEAN_FOUNDATION_WITHOUT_CHOICE,
    seed_lean_foundation,
)
from dem.db.seeds.lean_vocabulary import seed_lean_vocabulary
from dem.services.axiom import AxiomService
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.types import (
    AxiomStepInput,
    MPStepInput,
    PremiseStepInput,
    QuantPropDefinitionInput,
    SymbolTypeName,
)


ALTERNATE_NAMESPACE = "dem.lean.logic"
ALTERNATE_SCHEMAS = (
    "⊥ → φ",
    "φ → ψ → (φ ∧ ψ)",
    "(φ ∧ ψ) → φ",
    "(φ ∧ ψ) → ψ",
    "φ → (φ ∨ ψ)",
    "ψ → (φ ∨ ψ)",
    "(φ → χ) → (ψ → χ) → (φ ∨ ψ) → χ",
    "φ¹(f) → (∃ x. φ¹(x))",
    "(∀ x. (φ¹(x) → ψ)) → (∃ x. φ¹(x)) → ψ",
    "¬(φ) → φ → ⊥",
    "(φ → ⊥) → ¬(φ)",
    "(φ ↔ ψ) → φ → ψ",
    "(φ ↔ ψ) → ψ → φ",
    "(φ → ψ) → (ψ → φ) → (φ ↔ ψ)",
)


def seed_alternate_logic(
    session: Session, namespace: str = ALTERNATE_NAMESPACE,
    birth_namespace: str = "test.second.birth",
    name_prefix: str = "schema",
) -> list[Axiom]:
    """Extend language + Hilbert only, keeping every proof kernel-validated."""
    symbols = SeedSymbolService(session)
    ensure_variable(session, "f")
    for name, type_name, arity in (
        ("φ²", SymbolTypeName.FREE_PROP_VAR, 2),
    ):
        if session.scalar(select(Symbol).where(Symbol.name == name)) is None:
            symbols.register(
                name=name,
                symbol_type_id=symbols.get_symbol_type_by_name(type_name.value).id,
                arity=arity,
            )
    formulas = FormulaService(session, authoring_via="seed")
    axioms = AxiomService(session)

    def formula(text):
        tokens, _ = formulas.parse_text(text)
        return formulas.register(tokens).id

    candidates = list(session.scalars(select(Axiom).order_by(Axiom.id)))
    assert len(candidates) == 8, "alternate basis must start from Hilbert alone"
    # The public Hilbert core uses t; this interface deliberately uses f.
    # Keep the core intact and supply the exact additional schema as data.
    candidates[2] = axioms.register(
        f"{name_prefix}-forall-elim", formula("(∀ x. φ¹(x)) → φ¹(f)"),
        namespace=namespace, public_id_key=f"{birth_namespace}::forall-elim",
    )
    replacements = []
    for index, text in enumerate(ALTERNATE_SCHEMAS):
        replacements.append(axioms.register(
            f"{name_prefix}-{index}", formula(text), namespace=namespace,
            public_id_key=f"{birth_namespace}::{index}",
        ))
    candidates.extend(replacements)
    # Two traps with permuted premises. The unary forall theorem is an extra
    # trap for the requested mutation (a); it has no premise order to permute.
    traps = (
        ("存在除去", "ψ", ("∃ x. φ¹(x)", "∀ x. (φ¹(x) → ψ)"), replacements[8], (1, 0)),
        ("選言除去", "χ", ("φ ∨ ψ", "ψ → χ", "φ → χ"), replacements[6], (2, 1, 0)),
        ("全称除去", "φ¹(f)", ("∀ x. φ¹(x)",), candidates[2], (0,)),
    )
    theorems = TheoremService(session, authoring_via="seed")
    proofs = ProofService(session, authoring_via="seed")
    for name, conclusion, premises, axiom, order in traps:
        theorem = theorems.register(
            name, formula(conclusion), [formula(p) for p in premises],
            namespace=namespace, public_id_key=f"test.rule.trap::{name}",
        )
        proof = proofs.create_proof(theorem.id)
        for index in range(len(premises)):
            proofs.add_step(proof.id, PremiseStepInput(index))
        step = proofs.add_step(proof.id, AxiomStepInput(axiom.id)).ord
        for index in order:
            step = proofs.add_step(proof.id, MPStepInput(index, step)).ord
        proofs.validate(proof.id)
    if session.scalar(select(Symbol).where(Symbol.name == "∃!")) is None:
        phi1 = SymbolService(session).get_by_name("φ¹")
        DefinitionService(session, authoring_via="seed").register(
            QuantPropDefinitionInput(
                "∃!",
                phi1.id,
                formula("∃ x. (φ¹(x) ∧ (∀ y. (φ¹(y) → y = x)))"),
            ),
            namespace=namespace,
            public_id_keys=DefinitionPublicIdKeys(
                "dem.foundation.logic::∃!",
                "dem.foundation.logic::∃!",
                "dem.foundation.logic::∃! 定義公理",
            ),
        )
    return candidates


def seed_alternate_lean_foundation(session: Session) -> None:
    system = session.scalar(select(AxiomSystem).where(
        AxiomSystem.name == LEAN_FOUNDATION_WITHOUT_CHOICE,
    ))
    if system is not None:
        seed_lean_foundation(session, AxiomService(session).list_system_members(system.id))
        return
    seed_lean_primitives(session)
    seed_lean_foundation(session, seed_alternate_logic(session))


def seed_lean_primitives(session: Session) -> None:
    """Membership is foundation data, supplied only to the Lean test branch."""
    symbols = SeedSymbolService(session)
    if session.scalar(select(Symbol.id).where(Symbol.name == "∈")) is None:
        membership = symbols.register(
            "∈", symbols.get_symbol_type_by_name(SymbolTypeName.PREDICATE.value).id,
            2, is_primitive=True, notation_kind="infix", precedence=50,
            latex_template=r"\in", remarks="所属",
        )
        for alias in ("in", r"\in"):
            symbols.add_alias(membership.id, alias, source="builtin")


def seed_alternate_lean_vocabulary(session: Session) -> None:
    seed_lean_vocabulary(session)


def assert_only_lean_theorem_citations(seeded_session: Session) -> None:
    """Inspect every citation, including unused steps of every Lean proof."""
    LEAN = "dem.lean.foundation"
    cited_proof, cited_theorem, cited_namespace = aliased(Proof), aliased(Theorem), aliased(Namespace)
    citations = list(seeded_session.execute(
        select(Theorem.name, ProofStep.ord, cited_namespace.name)
        .select_from(ProofStep).join(Proof, Proof.id == ProofStep.proof_id)
        .join(Theorem, Theorem.id == Proof.theorem_id)
        .join(Namespace, Namespace.id == Theorem.namespace_id)
        .join(cited_proof, cited_proof.id == ProofStep.applied_proof_id)
        .join(cited_theorem, cited_theorem.id == cited_proof.theorem_id)
        .join(cited_namespace, cited_namespace.id == cited_theorem.namespace_id)
        .where(Namespace.name == LEAN, ProofStep.step_kind == "theorem")
    ).all())
    assert citations
    assert all(namespace == LEAN for _, _, namespace in citations), citations
