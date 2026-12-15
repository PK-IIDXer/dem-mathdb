"""Text-first proof authoring for Lean vocabulary, validated by ProofService."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence, TypeAlias

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models.language import Formula, Symbol
from dem.db.models.theorem import Proof, Theorem, TheoremPremise
from dem.db.seeds._namespaced import FoundationIdentity, FoundationSymbolService, ensure_foundation_variable
from dem.db.seeds._lean_logic_interface import LOGIC_AXIOMS, resolve_logic_axioms
from dem.db.seeds.lean_foundation import LEAN_FOUNDATION_WITHOUT_CHOICE, ZF_AXIOM_NAMES
from dem.db.seeds.zf import COMMON_ZF_AXIOM_NAMES, ZF_NAMESPACE
from dem.errors import ValidationError
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService
from dem.services.proof import ProofService
from dem.services.symbol import SymbolService
from dem.services.theorem import TheoremService
from dem.types import (
    AssumptionStepInput,
    AxiomStepInput,
    GenStepInput,
    ImplicationIntroStepInput,
    MPStepInput,
    PremiseStepInput,
    PropSubst,
    Substitution,
    TermSubst,
    TheoremStepInput,
    Token,
)


#: The Lean foundation's own namespace.  Its rows are born here, so a birth key
#: is the namespace and the name; nothing recomputes a public ID elsewhere.
LEAN_FOUNDATION_NAMESPACE = "dem.lean.foundation"
LEAN_FOUNDATION = FoundationIdentity(LEAN_FOUNDATION_NAMESPACE, LEAN_FOUNDATION_NAMESPACE)

#: Term variables come from the frozen shared pool.  A pool variable this
#: branch has to create lives in the Lean foundation's namespace -- the branch
#: adds no row to the shared logical layer -- but keeps the pool's birth key, so
#: its public ID stays compatible with the shared variable pool
#: (lean-import-design §5.2 B: nothing recomputes a public ID from a namespace).
_POOL_IDENTITY = FoundationIdentity(LEAN_FOUNDATION_NAMESPACE, "dem.foundation.logic")


#: A propositional substitution written as text: the body alone, or the body
#: with the name(s) of its formal parameters.
PropSpec: TypeAlias = "str | tuple[str, str] | tuple[str, Sequence[str]]"

#: The pool variable
#: `Derivation.inst` and `Derivation.exists_elim` reserve as their formal
#: parameter (so no formula of this layer may use it free).
FORMAL_PARAMETER = "p"


def variable_name(name: str) -> str:
    """Retain the Lean seed's historical term-parameter spelling."""
    return "f" if name == "t" else name


@dataclass(frozen=True)
class StepRecord:
    ord: int
    kind: str
    text: str


class LeanKit:
    """Services, symbol lookup and formula parsing for the Lean foundation."""

    def __init__(self, session: Session, *, theorem_birth_keys: Mapping[str, str] | None = None) -> None:
        self.session = session
        self.theorem_birth_keys = theorem_birth_keys or {}
        self.symbols = SymbolService(session)
        self.lean_symbols = FoundationSymbolService(session, LEAN_FOUNDATION)
        self.formulas = FormulaService(session, authoring_via="seed")
        self.axioms = AxiomService(session)
        self.theorems = TheoremService(session, authoring_via="seed")
        self.proofs = ProofService(session, authoring_via="seed")
        members = self.axioms.list_system_members(
            self.axioms.get_system_by_name(LEAN_FOUNDATION_WITHOUT_CHOICE).id
        )
        self.logic = resolve_logic_axioms(
            session, (a for a in members if a.name not in ZF_AXIOM_NAMES)
        )

    # -- symbols -------------------------------------------------------------

    def var(self, name: str) -> Symbol:
        """The shared pool's term variable ``name``, created if absent."""
        return ensure_foundation_variable(
            self.session,
            variable_name(name),
            identity=_POOL_IDENTITY,
        )

    def vars(self, names: str) -> tuple[Symbol, ...]:
        return tuple(self.var(name) for name in names.split())

    def sym(self, name: str) -> Symbol:
        return self.symbols.get_by_name(variable_name(name))

    # -- formulas ------------------------------------------------------------

    def f(self, text: str, remarks: str | None = None) -> Formula:
        tokens, _ = self.formulas.parse_text(text)
        return self.formulas.register(tokens, remarks=remarks)

    def tokens_of(self, formula_id: int) -> list[Token]:
        return [
            Token(symbol_id=row.symbol_id)
            if row.symbol_id is not None
            else Token(de_bruijn_index=row.de_bruijn_index)
            for row in self.formulas.get_tokens(formula_id)
        ]

    def show(self, formula_id: int) -> str:
        return self.formulas.print_text(self.tokens_of(formula_id))

    def open_binder(self, formula_id: int, variable: Symbol) -> Formula:
        """``∀ x. Body`` (or ``∃``) with its binder opened as ``variable``.

        Only used to build the ``φ¹`` of a quantifier instantiation: the kernel
        re-derives the step from that substitution, so an error here is a
        rejected step rather than an accepted proof.
        """
        tokens = self.tokens_of(formula_id)
        meta = self.formulas._load_symbol_meta(tokens)
        head = meta[tokens[0].symbol_id or 0]
        if not head.is_quantifier:
            raise ValidationError("formula does not start with a quantifier")

        def visit(pos: int, depth: int) -> tuple[list[Token], int]:
            token = tokens[pos]
            if token.is_bound_var:
                if token.de_bruijn_index == depth:
                    return [Token(symbol_id=variable.id)], pos + 1
                return [token], pos + 1
            symbol = meta[token.symbol_id or 0]
            output = [token]
            cursor = pos + 1
            children = 1 if symbol.is_quantifier else symbol.arity
            for _ in range(children):
                child, cursor = visit(cursor, depth + 1 if symbol.is_quantifier else depth)
                output.extend(child)
            return output, cursor

        opened, cursor = visit(1, 0)
        if cursor != len(tokens):
            raise ValidationError("malformed quantified formula")
        return self.formulas.register(opened)

    # -- substitutions -------------------------------------------------------

    def subst(
        self,
        props: Mapping[str, PropSpec] | None = None,
        terms: Mapping[str, str] | None = None,
    ) -> Substitution:
        prop_substs = []
        for name, spec in (props or {}).items():
            if isinstance(spec, str):
                body, params = spec, ()
            else:
                body, raw = spec
                params = (raw,) if isinstance(raw, str) else tuple(raw)
            prop_substs.append(
                PropSubst(
                    self.sym(name).id,
                    self.f(body).id,
                    tuple(self.sym(param).id for param in params),
                )
            )
        term_substs = [
            TermSubst(self.sym(name).id, self.f(text).id)
            for name, text in (terms or {}).items()
        ]
        return Substitution(prop_substs=tuple(prop_substs), term_substs=tuple(term_substs))

    # -- theorems ------------------------------------------------------------

    def verified_proof(self, theorem: Theorem) -> Proof | None:
        return next(
            (
                proof
                for proof in self.proofs.list_for_theorem(theorem.id)
                if proof.status == "verified"
            ),
            None,
        )

    def theorem(self, name: str) -> Theorem:
        row = self.session.scalar(select(Theorem).where(Theorem.name == name))
        if row is None:
            raise ValidationError(f"theorem {name!r} has not been seeded")
        return row

    def get_or_create_theorem(
        self,
        name: str,
        conclusion: str,
        premises: Sequence[str] = (),
        *,
        remarks: str | None = None,
    ) -> Theorem:
        return self.get_or_create_theorem_with_formula(
            name,
            self.f(conclusion).id,
            [self.f(text).id for text in premises],
            remarks=remarks,
        )

    def get_or_create_theorem_with_formula(
        self,
        name: str,
        conclusion_formula_id: int,
        premise_formula_ids: Sequence[int] = (),
        *,
        remarks: str | None = None,
    ) -> Theorem:
        conclusion_formula = self.formulas.get(conclusion_formula_id)
        premise_formulas = [self.formulas.get(formula_id) for formula_id in premise_formula_ids]
        existing = self.session.scalar(select(Theorem).where(Theorem.name == name))
        if existing is not None:
            premise_ids = list(
                self.session.scalars(
                    select(TheoremPremise.formula_id)
                    .where(TheoremPremise.theorem_id == existing.id)
                    .order_by(TheoremPremise.ord)
                )
            )
            if existing.conclusion_formula_id != conclusion_formula.id or premise_ids != [
                formula.id for formula in premise_formulas
            ]:
                raise ValidationError(f"existing theorem {name!r} has a different statement")
            return existing
        return self.theorems.register(
            name,
            conclusion_formula.id,
            [formula.id for formula in premise_formulas],
            remarks=remarks,
            namespace=LEAN_FOUNDATION_NAMESPACE,
            public_id_key=self.theorem_birth_keys.get(name),
        )

    def prove(
        self,
        name: str,
        conclusion: str,
        build,
        premises: Sequence[str] = (),
        *,
        remarks: str | None = None,
    ) -> Proof:
        """Register ``name`` if absent and build its proof once.

        ``build`` receives a `Derivation` and adds the steps; the kernel
        derives every conclusion and `ProofService.validate` accepts or
        rejects the result.
        """
        theorem = self.get_or_create_theorem(name, conclusion, premises, remarks=remarks)
        verified = self.verified_proof(theorem)
        if verified is not None:
            return verified
        proof = self.proofs.create_proof(theorem.id, remarks=remarks)
        derivation = Derivation(self, proof.id)
        try:
            build(derivation)
            self.proofs.validate(proof.id)
        except Exception as exc:
            # The steps are rolled back with the transaction, so the derivation
            # so far is the only record of where the proof went wrong.
            raise ValidationError(
                f"proof of {name!r} rejected: {exc}\n{derivation.dump()}"
            ) from exc
        return proof


class Derivation:
    """The steps of one proof.  Every method returns the new step's ordinal."""

    def __init__(self, kit: LeanKit, proof_id: int) -> None:
        self.kit = kit
        self.proof_id = proof_id
        self.records: list[StepRecord] = []
        self.conclusions: list[int] = []

    # -- steps ---------------------------------------------------------------

    def _add(self, kind: str, step_input, conclusion_formula_id: int | None = None) -> int:
        step = self.kit.proofs.add_step(self.proof_id, step_input, conclusion_formula_id)
        self.conclusions.append(step.conclusion_formula_id)
        self.records.append(
            StepRecord(step.ord, kind, self.kit.show(step.conclusion_formula_id))
        )
        return step.ord

    def inst(self, step: int, term: str) -> int:
        """Eliminate the leading ``∀`` of ``step``, instantiated at ``term``.

        The instantiated body comes from the step's own conclusion, so a proof
        never has to spell out a ``φ¹`` for an instantiation.  ``p`` is reserved
        as the formal parameter, so no formula of this layer may use it free.
        """
        parameter = self.kit.var(FORMAL_PARAMETER)
        body = self.kit.open_binder(self.conclusions[step], parameter)
        substitution = Substitution(
            prop_substs=(
                PropSubst(self.kit.sym("φ¹").id, body.id, (parameter.id,)),
            ),
            term_substs=(TermSubst(self.kit.sym("f").id, self.kit.f(term).id),),
        )
        axiom = self._add("axiom", AxiomStepInput(self.kit.logic["forall_elim"], substitution))
        return self.mp(step, axiom)

    def inst_all(self, step: int, terms: Sequence[str]) -> int:
        for term in terms:
            step = self.inst(step, term)
        return step

    def guarded_inst(self, step: int, term: str, sethood: int) -> int:
        """Instantiate ∀x (IsSet(x) → P(x)) with a proved guard."""
        return self.mp(sethood, self.inst(step, term))

    def conjunction(self, left: int, right: int) -> int:
        return self.rule("and_intro", {"φ": self.text(left), "ψ": self.text(right)}, args=(left, right))

    def conjunct(self, step: int, left: str, right: str, *, side: int = 0) -> int:
        return self.rule("and_left" if side == 0 else "and_right", {"φ": left, "ψ": right}, args=(step,))

    def equivalent(self, forward: int, backward: int, left: str, right: str) -> int:
        return self.rule("iff_intro", {"φ": left, "ψ": right}, args=(forward, backward))

    def iff_mp(self, equivalence: int, given: int, left: str, right: str, *, reverse: bool = False) -> int:
        return self.rule("iff_right" if reverse else "iff_left", {"φ": left, "ψ": right}, args=(equivalence, given))

    def exists_intro(self, variable: str, body: str, witness: str, given: int) -> int:
        return self.rule("exists_intro", {"φ¹": (body, variable)}, {"f": witness}, args=(given,))

    def guarded_exists_intro(self, variable: str, body: str, witness: str, sethood: int, given: int) -> int:
        guarded = self.conjunction(sethood, given)
        return self.exists_intro(variable, f"IsSet({variable}) ∧ ({body})", witness, guarded)

    def substitute_equal(self, equation: int, left: str, right: str, body: str, parameter: str, given: int) -> int:
        return self.rule("eq_subst", {"φ¹": (body, parameter)}, {"x": left, "y": right}, args=(equation, given))

    def assume_open(self, existential: int, variable: str) -> int:
        """Assume the body of the ``∃`` at ``existential``, opened at ``variable``.

        The assumption is read off the step, so a long axiom body is never
        transcribed into a proof.
        """
        body = self.kit.open_binder(self.conclusions[existential], self.kit.var(variable))
        return self._add("assumption", AssumptionStepInput(), body.id)

    def exists_elim(self, existential: int, implication: int, conclusion: str) -> int:
        """``∀x(φ(x) → ψ)`` and ``∃x φ(x)`` give ``ψ``.

        ``φ¹`` is taken from the existential step, so only ``ψ`` is written out.
        """
        parameter = self.kit.var(FORMAL_PARAMETER)
        body = self.kit.open_binder(self.conclusions[existential], parameter)
        substitution = Substitution(
            prop_substs=(
                PropSubst(self.kit.sym("φ¹").id, body.id, (parameter.id,)),
                PropSubst(self.kit.sym("ψ").id, self.kit.f(conclusion).id),
            )
        )
        axiom = self._add("axiom", AxiomStepInput(self.kit.logic["exists_elim"], substitution))
        return self.mp(existential, self.mp(implication, axiom))

    def ax(
        self,
        name: str,
        props: Mapping[str, PropSpec] | None = None,
        terms: Mapping[str, str] | None = None,
    ) -> int:
        if name in LOGIC_AXIOMS:
            axiom_id = self.kit.logic[name]
        elif name in COMMON_ZF_AXIOM_NAMES:
            axiom_id = self.kit.axioms.get_by_name(name, namespace=ZF_NAMESPACE).id
        else:
            axiom_id = self.kit.axioms.get_by_name(name).id
        return self._add("axiom", AxiomStepInput(axiom_id, self.kit.subst(props, terms)))

    def rule(
        self,
        role: str,
        props: Mapping[str, PropSpec] | None = None,
        terms: Mapping[str, str] | None = None,
        args: Sequence[int] = (),
    ) -> int:
        """Expand a logical rule into an axiom instance and MPs."""
        if role == "explosion":
            return self.ax("bottom_elim", props, terms)
        if role == "or_idempotent":
            phi = (props or {}).get("φ", "φ")
            given = self.assume(f"({phi}) ∨ ({phi})")
            left = self.assume(phi)
            identity = self.disch(left, left)
            picked = self.rule("or_elim", {"φ": phi, "ψ": phi, "χ": phi}, args=(identity, identity, given))
            forward = self.disch(given, picked)
            right = self.assume(phi)
            introduced = self.rule("or_left", {"φ": phi, "ψ": phi}, args=(right,))
            backward = self.disch(right, introduced)
            return self.rule("iff_intro", {"φ": phi, "ψ": f"({phi}) ∨ ({phi})"}, args=(backward, forward))
        if role == "swap_antecedent":
            phi, psi, chi = ((props or {}).get(k, k) for k in ("φ", "ψ", "χ"))
            first = f"({phi}) → ({psi}) → ({chi})"
            second = f"({psi}) → ({phi}) → ({chi})"

            def direction(source: str, outer: str, inner: str) -> int:
                given = self.assume(source)
                a = self.assume(outer)
                b = self.assume(inner)
                result = self.mp(a, self.mp(b, given))
                return self.disch(given, self.disch(a, self.disch(b, result)))
            forward = direction(first, psi, phi)
            backward = direction(second, phi, psi)
            return self.rule("iff_intro", {"φ": first, "ψ": second}, args=(forward, backward))
        # Quantified schemas use f, the shared pool variable also known as t.
        step = self.ax(role, props, terms)
        for argument in args:
            step = self.mp(argument, step)
        return step

    def thm(
        self,
        name: str,
        props: Mapping[str, PropSpec] | None = None,
        terms: Mapping[str, str] | None = None,
        args: Sequence[int] = (),
    ) -> int:
        theorem = self.kit.theorem(name)
        proof = self.kit.verified_proof(theorem)
        if proof is None:
            raise ValidationError(f"theorem {name!r} has no verified proof")
        return self._add(
            "theorem",
            TheoremStepInput(proof.id, self.kit.subst(props, terms), tuple(args)),
        )

    def premise(self, ord_: int) -> int:
        return self._add("premise", PremiseStepInput(ord_))

    def assume(self, text: str) -> int:
        return self._add("assumption", AssumptionStepInput(), self.kit.f(text).id)

    def mp(self, antecedent: int, implication: int) -> int:
        return self._add("mp", MPStepInput(antecedent, implication))

    def gen(self, body: int, variable: str | Symbol) -> int:
        symbol = variable if isinstance(variable, Symbol) else self.kit.var(variable)
        return self._add("gen", GenStepInput(body, symbol.id))

    def disch(self, assumption: int, body: int) -> int:
        return self._add("imp_intro", ImplicationIntroStepInput(assumption, body))

    # -- convenience ---------------------------------------------------------

    def text(self, ord_: int) -> str:
        return self.records[ord_].text

    def dump(self) -> str:
        return "\n".join(f"{r.ord:>4} {r.kind:<10} {r.text}" for r in self.records)
