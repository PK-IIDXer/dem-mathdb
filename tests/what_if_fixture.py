"""A small world of axioms and proofs for the what-if tests (not a test module).

It needs only the language and inference-rule seeds.  Proofs are built and
validated through the services; no status is written directly.

    theorem  verified proofs                        other
    T1       p1: cites A
    T2       p2: applies p1
    T3       p3a: cites A / p3b: cites B
    T4       p4a: cites A / p4b: cites C
    T5       p5: applies p4a
    T6       none                                   conjecture
    T7       none                                   draft citing A
    T8       p8: cites C                            draft citing A
    T9       p9: cites A and B
    E        pE: cites X                            justifies a descriptive symbol
    T10      p10: cites that defining axiom
    T11      p11: cites a predicate's defining axiom
    T12      p12: cites A                           system:exploration
    T13      p13: applies p12
    T14      p14: applies p1 and cites B
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from dem.api import DemServices
from dem.db.models.inference import Axiom
from dem.db.models.theorem import Proof, Theorem
from dem.db.seed import seed_inference_rules, seed_language
from dem.services.system_tags import EXPLORATION_TAG
from dem.types import (
    AxiomStepInput,
    DescriptiveFunctionDefinitionInput,
    PredicateDefinitionInput,
    SymbolTypeName,
    TheoremStepInput,
    Token,
)


@dataclass
class ImpactWorld:
    dem: DemServices
    body_formula_id: int  # the `x = x` shared by A, B, C and most theorems
    axioms: dict[str, Axiom] = field(default_factory=dict)  # A, B, C, X
    defining: dict[str, Axiom] = field(default_factory=dict)  # descriptive, predicate
    theorems: dict[str, Theorem] = field(default_factory=dict)  # T1..T14, E
    proofs: dict[str, Proof] = field(default_factory=dict)  # verified
    drafts: dict[str, Proof] = field(default_factory=dict)

    def theorem(self, name: str, formula_id: int | None = None) -> Theorem:
        theorem = self.dem.theorems.register(
            f"what-if-{name.lower()}", formula_id or self.body_formula_id
        )
        self.theorems[name] = theorem
        return theorem

    def proof(self, theorem: str, *steps, verify: bool = True) -> Proof:
        proof = self.dem.proofs.create_proof(self.theorems[theorem].id)
        for step in steps:
            self.dem.proofs.add_step(proof.id, step)
        if verify:
            self.dem.proofs.validate(proof.id)
        return proof

    def cite(self, axiom: str) -> AxiomStepInput:
        return AxiomStepInput(self.axioms[axiom].id)

    def apply(self, proof: str) -> TheoremStepInput:
        return TheoremStepInput(self.proofs[proof].id)

    def theorem_names(self, theorem_ids) -> set[str]:
        by_id = {theorem.id: name for name, theorem in self.theorems.items()}
        return {by_id[theorem_id] for theorem_id in theorem_ids}


def build_impact_world(session: Session) -> ImpactWorld:
    seed_language(session)
    seed_inference_rules(session)
    dem = DemServices(session)

    term = dem.symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value)
    x = dem.symbols.register("what-if-x", term.id, 0)
    y = dem.symbols.register("what-if-y", term.id, 0)
    equality = dem.symbols.get_by_role("equality")
    body = dem.formulas.register([Token(symbol_id=s.id) for s in (equality, x, x)])
    world = ImpactWorld(dem, body.id)

    for name in ("A", "B", "C"):
        world.axioms[name] = dem.axioms.register(f"what-if-{name.lower()}", body.id)
    statement = dem.formulas.register(
        dem.definitions.compute_existence_uniqueness_statement_tokens((), x.id, y.id, body.id)
    )
    world.axioms["X"] = dem.axioms.register("what-if-x-witness", statement.id)

    for name, theorem, steps in (
        ("p1", "T1", lambda: [world.cite("A")]),
        ("p2", "T2", lambda: [world.apply("p1")]),
        ("p3a", "T3", lambda: [world.cite("A")]),
        ("p3b", "T3", lambda: [world.cite("B")]),
        ("p4a", "T4", lambda: [world.cite("A")]),
        ("p4b", "T4", lambda: [world.cite("C")]),
        ("p5", "T5", lambda: [world.apply("p4a")]),
        ("p8", "T8", lambda: [world.cite("C")]),
        ("p9", "T9", lambda: [world.cite("A"), world.cite("B")]),
    ):
        if theorem not in world.theorems:
            world.theorem(theorem)
        world.proofs[name] = world.proof(theorem, *steps())

    world.theorem("T6")
    world.theorem("T7")
    world.drafts["T7"] = world.proof("T7", world.cite("A"), verify=False)
    world.drafts["T8"] = world.proof("T8", world.cite("A"), verify=False)

    world.theorem("E", statement.id)
    world.proofs["pE"] = world.proof("E", world.cite("X"))
    descriptive = dem.definitions.register(DescriptiveFunctionDefinitionInput(
        name="what-if-description", param_symbol_ids=(), value_symbol_id=x.id,
        uniqueness_witness_symbol_id=y.id, body_formula_id=body.id,
        existence_uniqueness_proof_id=world.proofs["pE"].id,
    ))
    predicate = dem.definitions.register(
        PredicateDefinitionInput("what-if-predicate", (x.id,), body.id)
    )
    for kind, definition, theorem, proof in (
        ("descriptive", descriptive, "T10", "p10"),
        ("predicate", predicate, "T11", "p11"),
    ):
        axiom = dem.definitions.get_axiom(definition.id)
        world.defining[kind] = axiom
        world.theorem(theorem, axiom.formula_id)
        world.proofs[proof] = world.proof(theorem, AxiomStepInput(axiom.id))

    world.theorem("T12")
    world.proofs["p12"] = world.proof("T12", world.cite("A"))
    world.theorem("T13")
    world.proofs["p13"] = world.proof("T13", world.apply("p12"))
    world.theorem("T14")
    world.proofs["p14"] = world.proof("T14", world.apply("p1"), world.cite("B"))
    tag = dem.tags.get_or_create(EXPLORATION_TAG)
    dem.tags.attach("theorem", world.theorems["T12"].id, tag.id)
    session.flush()
    return world
