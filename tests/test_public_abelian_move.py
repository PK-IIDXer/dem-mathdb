"""Check that the ownership change preserves published mathematical identities."""
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import aliased

from dem.db.models import Axiom, AxiomSystem, Base, Definition, Formula, Package, PackageRelease, Proof, Symbol, Theorem
from dem.db.models.language import FormulaToken
from dem.db.models.theorem import (
    ProofStep, ProofStepArg, ProofStepSubstProp, ProofStepSubstPropParam, ProofStepSubstTerm,
)
from dem.identity import public_id_from_key
from dem.services.formula import compute_hash
from dem.services.proof import ProofService
from dem.types import Token

SEED_PHASE = "public_rings"
MODELS = (Symbol, Definition, Axiom, AxiomSystem, Theorem, Proof)
FIXTURE = Path(__file__).parent / "fixtures/public-abelian-move.json"


def digest(records):
    return hashlib.sha256(json.dumps(records, separators=(",", ":")).encode()).hexdigest()


def proof_signatures(session, only=None):
    parent = aliased(Proof)
    applied = aliased(Proof)
    inference_rule = Base.metadata.tables["inference_rule"]
    steps = defaultdict(list)
    references = defaultdict(set)
    query = (
        select(parent.public_id, ProofStep.ord, ProofStep.step_kind, Formula.hash, ProofStep.premise_ord,
               Axiom.public_id, applied.public_id, inference_rule.c.name, Symbol.public_id)
        .select_from(ProofStep)
        .join(parent, parent.id == ProofStep.proof_id)
        .join(Formula, Formula.id == ProofStep.conclusion_formula_id)
        .outerjoin(Axiom, Axiom.id == ProofStep.axiom_id)
        .outerjoin(applied, applied.id == ProofStep.applied_proof_id)
        .outerjoin(inference_rule, inference_rule.c.id == ProofStep.inference_rule_id)
        .outerjoin(Symbol, Symbol.id == ProofStep.gen_variable_symbol_id)
        .order_by(parent.public_id, ProofStep.ord)
    )
    for pid, *row in session.execute(query):
        if only is None or pid in only:
            steps[pid].append(row)
    symbols = dict(session.execute(select(Symbol.id, Symbol.public_id)).all())
    formulas = dict(session.execute(select(Formula.id, Formula.hash)).all())
    lookup = {"source_symbol_id": symbols, "formal_param_symbol_id": symbols,
              "target_formula_id": formulas, "body_formula_id": formulas}
    for model, fields in (
        (ProofStepArg, (ProofStepArg.arg_ord, ProofStepArg.referenced_step_ord)),
        (ProofStepSubstTerm, (ProofStepSubstTerm.source_symbol_id, ProofStepSubstTerm.target_formula_id)),
        (ProofStepSubstProp, (ProofStepSubstProp.source_symbol_id, ProofStepSubstProp.body_formula_id)),
        (ProofStepSubstPropParam, (ProofStepSubstPropParam.source_symbol_id, ProofStepSubstPropParam.ord,
                                 ProofStepSubstPropParam.formal_param_symbol_id)),
    ):
        statement = select(Proof.public_id, model.step_ord, *fields).join(Proof, Proof.id == model.proof_id)
        for pid, step, *values in session.execute(statement):
            if only is None or pid in only:
                normalized = tuple(lookup[field.key][value] if field.key in lookup else value
                                   for field, value in zip(fields, values, strict=True))
                references[pid].add((model.__tablename__, step, *normalized))
    proofs = ProofService(session)
    return {
        pid: [len(steps[pid]), digest([steps[pid], sorted(references[pid])]),
              sorted(ax.public_id for ax in proofs.list_used_axioms(proof_id))]
        for proof_id, pid in session.execute(select(Proof.id, Proof.public_id))
        if only is None or pid in only
    }


def identities(session, phase_owner):
    known = {
        (kind, pid): entry["package"]
        for entry in phase_owner.values()
        for kind, ids in entry["entities"].items()
        for pid in ids
    }
    releases = dict(session.execute(select(PackageRelease.id, Package.name).join(Package)).all())
    return {
        model.__tablename__: {
            pid: releases.get(release_id) if releases else known.get((model.__tablename__, pid))
            for pid, release_id in session.execute(select(model.public_id, model.release_id))
        }
        for model in MODELS
    }


def assert_preserved_hashes(hashes, expected):
    assert set(expected) <= set(hashes)


def test_abelian_move_preserves_published_identities(fresh_seeded_session):
    from dem.db.seeds.public_catalog import PACKAGE_ENTITIES

    session = fresh_seeded_session
    before = json.loads(FIXTURE.read_text(encoding="utf-8"))
    after = identities(session, PACKAGE_ENTITIES)
    moves = {(kind, pid) for kind, pid in before["moves"]}
    changed = {
        (kind, pid)
        for kind, rows in before["identities"].items()
        for pid, owner in rows.items()
        if after[kind][pid] != owner
    }
    assert changed == moves and len(changed) == 13
    for kind, pid in moves:
        assert before["identities"][kind][pid] == "dem.public.rings"
        assert after[kind][pid] == "dem.public.groups"
    assert_preserved_hashes(session.scalars(select(Formula.hash)), before["formulas"])
    assert proof_signatures(session, before["proofs"]) == before["proofs"]


def test_abelian_birth_key_mutation_changes_formula_hashes(fresh_seeded_session):
    session = fresh_seeded_session
    before = json.loads(FIXTURE.read_text(encoding="utf-8"))
    symbols = dict(session.execute(select(Symbol.id, Symbol.public_id)).all())
    abelian = session.scalar(select(Symbol.id).where(Symbol.name == "IsAbelianGroup"))
    assert symbols[abelian] == public_id_from_key("symbol", "dem.public.rings::IsAbelianGroup")
    formulas = set(before["abelian_formulas"])
    mutated = dict(symbols)
    mutated[abelian] = public_id_from_key("symbol", "dem.public.groups::IsAbelianGroup")
    rows = session.execute(
        select(Formula.hash, FormulaToken.symbol_id, FormulaToken.de_bruijn_index)
        .select_from(FormulaToken).join(Formula).where(Formula.hash.in_(formulas))
        .order_by(Formula.hash, FormulaToken.position)
    )
    tokens = defaultdict(list)
    for formula_hash, symbol_id, index in rows:
        tokens[formula_hash].append(Token(symbol_id=symbol_id, de_bruijn_index=index))
    assert set(tokens) == formulas
    assert len(tokens) == 31
    assert all(compute_hash(body, symbols) == key for key, body in tokens.items())
    hashes = {compute_hash(body, mutated) for body in tokens.values()}
    assert hashes.isdisjoint(formulas)
    with pytest.raises(AssertionError):
        assert_preserved_hashes(set(before["formulas"]) - formulas | hashes, before["formulas"])
