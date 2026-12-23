"""Independent proof-pinning demonstrations over public natural deduction.

Shows a single theorem (triple negation elimination) with two verified proofs
having strictly ordered axiom footprints (a 1-step classical proof citing
double-negation elimination vs. a 3-step intuitionistic proof citing
double-negation introduction and contraposition), together with a citing
theorem (quadruple negation contraction) whose validity in intuitionistic logic
changes solely with which verified proof is pinned.
"""
from sqlalchemy import select

from dem.db.models import Proof, Theorem
from dem.db.seeds._variable_pool import get_variable
from dem.errors import ValidationError
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.types import MPStepInput, PropSubst, Substitution, TheoremStepInput, Token

THEOREM_NAMES = ("三重否定除去", "四重否定の縮約")
TRIPLE_PROOF_NAMES = ("二重否定除去による証明", "二重否定導入と対偶による証明")
QUADRUPLE_PROOF_NAMES = ("古典証明の引用", "直観主義証明の引用")


def seed_public_proof_pinning(session):
    """Add proof-pinning demonstrations with an inexpensive completed-seed check."""
    existing = list(session.scalars(select(Theorem).where(Theorem.name.in_(THEOREM_NAMES))))
    if existing:
        proofs = list(session.scalars(select(Proof).where(Proof.theorem_id.in_([t.id for t in existing]))))
        by_theorem = {t.id: [] for t in existing}
        for proof in proofs:
            by_theorem[proof.theorem_id].append(proof)
        if (len(existing) == len(THEOREM_NAMES)
                and all(t.status == "proven" for t in existing)
                and len(proofs) == 4
                and all(p.status == "verified" for p in proofs)
                and all(len(rows) == 2 for rows in by_theorem.values())):
            return
        raise ValidationError("Incomplete public proof pinning seed")
    _seed(session)


def _seed(session):
    symbols = SymbolService(session)
    formulas = FormulaService(session)
    theorems = TheoremService(session)
    proofs = ProofService(session, authoring_via="seed")

    phi = get_variable(session, "φ")
    psi = get_variable(session, "ψ")
    imp_id = symbols.get_by_role("implication").id
    neg_id = symbols.get_by_name("¬").id

    P = [Token(phi.id)]
    imp = lambda a, b: [Token(imp_id), *a, *b]
    neg = lambda a: [Token(neg_id), *a]
    fid = lambda tokens: formulas.register(tokens).id

    def verified_proof(name):
        theorem = theorems.get_by_name(name)
        verified = [p for p in proofs.list_for_theorem(theorem.id) if p.status == "verified"]
        if len(verified) != 1:
            raise ValidationError(f"Expected one verified proof for {name}, found {len(verified)}")
        return verified[0]

    def prove(theorem, name, steps):
        proof = proofs.create_proof(theorem.id, name=name)
        for step, tokens in steps:
            proofs.add_step(proof.id, step, fid(tokens))
        proofs.validate(proof.id)
        return proof

    dne = verified_proof("二重否定除去")
    dni = verified_proof("二重否定導入")
    contra = verified_proof("対偶")

    not_p = neg(P)
    not2_p = neg(not_p)
    not3_p = neg(not2_p)
    not4_p = neg(not3_p)

    triple_conclusion = imp(not3_p, not_p)
    triple = theorems.register(
        THEOREM_NAMES[0],
        fid(triple_conclusion),
        [],
        description=(
            "Triple negation elimination (¬¬¬φ → ¬φ): carries both a 1-step classical proof "
            "citing double-negation elimination and a 3-step intuitionistic proof citing "
            "double-negation introduction and contraposition."
        ),
        public_id_key="dem.public.proof-pinning::" + THEOREM_NAMES[0],
    )
    triple_classical = prove(
        triple,
        TRIPLE_PROOF_NAMES[0],
        [
            (
                TheoremStepInput(dne.id, Substitution(prop_substs=(PropSubst(phi.id, fid(not_p)),))),
                triple_conclusion,
            ),
        ],
    )
    triple_intuitionistic = prove(
        triple,
        TRIPLE_PROOF_NAMES[1],
        [
            (TheoremStepInput(dni.id), imp(P, not2_p)),
            (
                TheoremStepInput(contra.id, Substitution(prop_substs=(PropSubst(psi.id, fid(not2_p)),))),
                imp(imp(P, not2_p), triple_conclusion),
            ),
            (MPStepInput(0, 1), triple_conclusion),
        ],
    )

    quadruple_conclusion = imp(not4_p, not2_p)
    quadruple = theorems.register(
        THEOREM_NAMES[1],
        fid(quadruple_conclusion),
        [],
        description=(
            "Quadruple negation contraction (¬¬¬¬φ → ¬¬φ): two 1-step proofs citing triple negation "
            "elimination under the same substitution φ := ¬φ, differing only in which verified proof is pinned."
        ),
        public_id_key="dem.public.proof-pinning::" + THEOREM_NAMES[1],
    )
    prove(
        quadruple,
        QUADRUPLE_PROOF_NAMES[0],
        [
            (
                TheoremStepInput(
                    triple_classical.id,
                    Substitution(prop_substs=(PropSubst(phi.id, fid(not_p)),)),
                ),
                quadruple_conclusion,
            ),
        ],
    )
    prove(
        quadruple,
        QUADRUPLE_PROOF_NAMES[1],
        [
            (
                TheoremStepInput(
                    triple_intuitionistic.id,
                    Substitution(prop_substs=(PropSubst(phi.id, fid(not_p)),)),
                ),
                quadruple_conclusion,
            ),
        ],
    )
