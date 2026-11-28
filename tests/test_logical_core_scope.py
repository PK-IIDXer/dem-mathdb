from types import SimpleNamespace

import pytest

from dem.api.context import DemServices
from dem.services.proof import ProofService
from dem.types import (
    AssumptionStepInput,
    AxiomStepInput,
    GenStepInput,
    ImplicationIntroStepInput,
    MPStepInput,
    SymbolTypeName,
    TheoremStepInput,
    Token,
)


SEED_PHASE = "public_core"


@pytest.fixture(scope="module")
def core(seeded_session):
    dem = DemServices(seeded_session)
    prop_type = dem.symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
    term_type = dem.symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value)
    p, q, r, a = (
        dem.symbols.register(f"core_scope_{name}", prop_type.id, 0).id
        for name in ("P", "Q", "R", "A")
    )
    x = dem.symbols.register("core_scope_x", term_type.id, 0).id
    imp = dem.symbols.get_by_role("implication").id
    forall = dem.symbols.get_by_role("universal_quantifier").id

    def formula(*symbols):
        return dem.formulas.register([Token(symbol_id=symbol) for symbol in symbols]).id

    axiom = dem.axioms.register("core_scope_A", formula(a))
    empty = dem.axioms.register_system("core_scope_empty")
    with_axiom = dem.axioms.register_system("core_scope_with_A")
    dem.axioms.add_to_system(with_axiom.id, axiom.id)

    def prove(name, goal, *steps):
        theorem = dem.theorems.register(f"core_scope_{name}", goal)
        proof = dem.proofs.create_proof(theorem.id)
        for step in steps:
            if isinstance(step, tuple):
                dem.proofs.add_step(proof.id, *step)
            else:
                dem.proofs.add_step(proof.id, step)
        dem.proofs.validate(proof.id)
        assert dem.proofs.get(proof.id).status == "verified"
        return theorem.id, proof.id

    def assert_core_only(theorem_id, proof_id):
        assert dem.proofs.list_used_axioms(proof_id) == []
        assert dem.proofs.is_valid_in_system(proof_id, empty.id)
        assert theorem_id in {
            theorem.id for theorem in dem.axioms.list_theorems_provable_in_system(empty.id)
        }

    return SimpleNamespace(
        dem=dem, p=p, q=q, r=r, a=a, x=x, imp=imp, forall=forall,
        formula=formula, prove=prove, assert_core_only=assert_core_only,
        axiom=axiom, empty=empty, with_axiom=with_axiom,
    )


def test_l1_k_in_empty_system(core):
    p, q, imp, formula = core.p, core.q, core.imp, core.formula
    core.assert_core_only(*core.prove(
        "K", formula(imp, p, imp, q, p),
        (AssumptionStepInput(), formula(p)),
        (AssumptionStepInput(), formula(q)),
        ImplicationIntroStepInput(1, 0),
        ImplicationIntroStepInput(0, 2),
    ))


def test_l2_s_in_empty_system(core):
    p, q, r, imp, formula = core.p, core.q, core.r, core.imp, core.formula
    core.assert_core_only(*core.prove(
        "S", formula(imp, imp, p, imp, q, r, imp, imp, p, q, imp, p, r),
        (AssumptionStepInput(), formula(imp, p, imp, q, r)),
        (AssumptionStepInput(), formula(imp, p, q)),
        (AssumptionStepInput(), formula(p)),
        MPStepInput(2, 0),  # Q → R
        MPStepInput(2, 1),  # Q
        MPStepInput(4, 3),  # R
        ImplicationIntroStepInput(2, 5),
        ImplicationIntroStepInput(1, 6),
        ImplicationIntroStepInput(0, 7),
    ))


def test_l3_vacuous_generalization_in_empty_system(core):
    q = core.q
    core.assert_core_only(*core.prove(
        "gen", core.formula(core.imp, q, core.forall, q),
        (AssumptionStepInput(), core.formula(q)),
        GenStepInput(0, core.x),
        ImplicationIntroStepInput(0, 1),
    ))


@pytest.fixture(scope="module")
def axiom_proof(core):
    goal = core.formula(core.imp, core.q, core.a)
    _, proof_id = core.prove(
        "direct", goal,
        (AssumptionStepInput(), core.formula(core.q)),
        AxiomStepInput(core.axiom.id),
        ImplicationIntroStepInput(0, 1),
    )
    return goal, proof_id


def test_l4_implication_body_keeps_axiom_dependency(core, axiom_proof):
    proofs = core.dem.proofs
    _, proof_id = axiom_proof
    assert proofs.list_used_axioms(proof_id) == [core.axiom]
    assert not proofs.is_valid_in_system(proof_id, core.empty.id)
    assert proofs.is_valid_in_system(proof_id, core.with_axiom.id)


def test_l5_theorem_citation_keeps_transitive_axiom_dependency(core, axiom_proof, seeded_session):
    goal, applied_proof_id = axiom_proof
    _, proof_id = core.prove("transitive", goal, TheoremStepInput(applied_proof_id))
    assert ProofService(seeded_session).list_used_axioms(proof_id) == [core.axiom]
