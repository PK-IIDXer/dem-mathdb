"""The IsSet-based Lean foundation (lean-zf-isset §11).

The classical logical interface is supplied as data. These axioms are not
kernel rules: each generated proof is checked by the unchanged proof service.
The test branch is rooted on public_core, supplied by seed_hilbert_core.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from dem.db.models.foundation_records import AxiomRecord
from dem.db.models.inference import Axiom, AxiomSystem, AxiomSystemMember
from dem.db.models.language import Namespace
from dem.db.seeds._comparison import mark_comparison_system
from dem.db.seeds._lean_logic_interface import resolve_logic_axioms
from dem.services.axiom import AxiomService
from dem.services.formula import FormulaService, compute_hash
from dem.services.symbol import SymbolService
from dem.db.seeds.zf import (
    ZFAxiom, COMMON_ZF_AXIOMS, COMMON_ZF_AXIOM_NAMES, ZF_NAMESPACE,
    seed_zf, is_zf_complete,
)

LEAN_FOUNDATION_NAMESPACE = "dem.lean.foundation"
LEAN_FOUNDATION_VERSION = "dem.lean.foundation@2.0.0"
LEAN_FOUNDATION_WITHOUT_CHOICE = "Leanの土台（選択なし）"
LEAN_FOUNDATION = "Leanの土台"
LEAN_FOUNDATION_WITHOUT_CHOICE_COMPARISON_RANK = 20
CLASSICAL_LOGIC_SYSTEM = "基本古典論理"
LEAN_CHOICE_AXIOM = "Classical.choice"
LEAN_CHOICE_COUNTERPART = "ZF選択公理"
IS_SET = "IsSet"
COMPREHENSION = "{|}"
INTRODUCED_BY = "seed-maintainers"
REVIEWED_BY = "Claude"
INTRODUCED_AT = datetime(2026, 11, 3, tzinfo=timezone.utc)
_THEORY = (LEAN_FOUNDATION_WITHOUT_CHOICE, LEAN_FOUNDATION)
_SOURCE = "lean-zf-isset §11.2・§11.6。Class模型の固定spike IsSetModelSpike.lean"


def apply_lean_foundation_aliases(session: Session) -> None:
    del session




ZF_AXIOMS = (*COMMON_ZF_AXIOMS,
    ZFAxiom(
        'ZF純粋性公理',
        '∀ a. ∀ b. a ∈ b → IsSet(a)',
        '§11',
        'Leanの集合は原子を元に持たないことを明示する',
        '共通の原子を許す公理群とは別に置く',
        '純粋な集合の基盤。原子を許す共通公理に含めない',
    ),
)
ZF_AXIOM_NAMES = tuple(a.name for a in ZF_AXIOMS)


def _axiom_namespace(name):
    return ZF_NAMESPACE if name in COMMON_ZF_AXIOM_NAMES else LEAN_FOUNDATION_NAMESPACE


@dataclass(frozen=True)
class LeanFoundationSummary:
    axiom_names: tuple[str, ...]
    axiom_system_names: tuple[str, ...]


def _hash(formulas: FormulaService, symbols: SymbolService, text: str) -> str:
    tokens, _ = formulas.parse_text(text)
    public_ids = {t.symbol_id: symbols.get(t.symbol_id).public_id for t in tokens if t.symbol_id is not None}
    return compute_hash(tokens, public_ids)


def _is_complete(session: Session, logical_ids: set[int]) -> bool:
    formulas, symbols = FormulaService(session), SymbolService(session)
    existing = {a.name: a for a in session.scalars(select(Axiom).join(Namespace).where(
        or_(and_(Namespace.name == ZF_NAMESPACE, Axiom.name.in_(COMMON_ZF_AXIOM_NAMES)),
            and_(Namespace.name == LEAN_FOUNDATION_NAMESPACE, Axiom.name == 'ZF純粋性公理')),
    ))}
    complete = is_zf_complete(session) and len(existing) == len(ZF_AXIOMS)
    for spec in ZF_AXIOMS:
        axiom = existing.get(spec.name)
        if axiom is None:
            continue
        if formulas.get(axiom.formula_id).hash != _hash(formulas, symbols, spec.text):
            raise ValueError(f"existing axiom {spec.name!r} has a different formula")
        record = session.get(AxiomRecord, axiom.id)
        if record is None:
            complete = False
        elif axiom.namespace.name == LEAN_FOUNDATION_NAMESPACE and record.foundation_version != LEAN_FOUNDATION_VERSION:
            raise ValueError(f"existing axiom {spec.name!r} has a different foundation version")
    for name in _THEORY:
        system = session.scalar(select(AxiomSystem).where(AxiomSystem.name == name))
        if system is None:
            complete = False
            continue
        wanted = logical_ids | {a.id for n, a in existing.items()
                                 if name == LEAN_FOUNDATION or n != LEAN_CHOICE_COUNTERPART}
        present = set(session.scalars(select(AxiomSystemMember.axiom_id).where(
            AxiomSystemMember.axiom_system_id == system.id,
        )))
        if present - wanted:
            raise ValueError(f"existing system {name!r} has unexpected members")
        if present != wanted:
            complete = False
    return complete


def seed_lean_foundation(session: Session, logical_axioms: Iterable[Axiom] | None = None) -> LeanFoundationSummary:
    # Reject an old package before adding even the new primitive symbols.
    for record in session.scalars(select(AxiomRecord).join(Axiom).join(Namespace).where(
        Namespace.name == LEAN_FOUNDATION_NAMESPACE,
    )):
        if record.foundation_version != LEAN_FOUNDATION_VERSION:
            raise ValueError("existing Lean foundation has a different foundation version")
    axioms = AxiomService(session)
    if logical_axioms is None:
        logical_axioms = axioms.list_system_members(axioms.get_system_by_name(CLASSICAL_LOGIC_SYSTEM).id)
    logic = resolve_logic_axioms(session, logical_axioms)
    # Introduction records refer to real systems. Create the two empty
    # systems before registering their shared pool; membership is checked below.
    for name in _THEORY:
        if session.scalar(select(AxiomSystem).where(AxiomSystem.name == name)) is None:
            axioms.register_system(name, remarks="IsSetと内包項によるLeanの基盤。2体系の差は集合の選択公理だけ")
    seed_zf(session)
    summary = LeanFoundationSummary(ZF_AXIOM_NAMES, _THEORY)
    if _is_complete(session, set(logic.values())):
        _mark_comparison(session)
        return summary
    formulas = FormulaService(session, authoring_via="seed")
    registered = {}
    for spec in ZF_AXIOMS:
        existing = session.scalar(select(Axiom).join(Namespace).where(
            Namespace.name == _axiom_namespace(spec.name), Axiom.name == spec.name,
        ))
        if existing is None:
            tokens, _ = formulas.parse_text(spec.text)
            existing = axioms.register(spec.name, formulas.register(tokens).id,
                namespace=LEAN_FOUNDATION_NAMESPACE, remarks=spec.reason)
        registered[spec.name] = existing
    for name in _THEORY:
        system = session.scalar(select(AxiomSystem).where(AxiomSystem.name == name))
        if system is None:
            system = axioms.register_system(name, remarks="IsSetと内包項によるLeanの基盤。2体系の差は集合の選択公理だけ")
        present = {a.id for a in axioms.list_system_members(system.id)}
        wanted = set(logic.values()) | {a.id for n, a in registered.items()
                                       if name == LEAN_FOUNDATION or n != LEAN_CHOICE_COUNTERPART}
        for axiom_id in wanted - present:
            axioms.add_to_system(system.id, axiom_id)
    for spec in ZF_AXIOMS:
        existing = registered[spec.name]
        if session.get(AxiomRecord, existing.id) is None:
            axioms.record_introduction(
                existing.id, reason=spec.reason,
                theory=(LEAN_FOUNDATION,) if spec.name == LEAN_CHOICE_COUNTERPART else _THEORY,
                source=_SOURCE, relation=spec.relation, strength=spec.strength,
                foundation_version=LEAN_FOUNDATION_VERSION, introduced_by=INTRODUCED_BY,
                reviewed_by=REVIEWED_BY, introduced_at=INTRODUCED_AT,
            )
    _mark_comparison(session)
    return summary


def _mark_comparison(session: Session) -> None:
    mark_comparison_system(session, (LEAN_FOUNDATION_WITHOUT_CHOICE,), LEAN_FOUNDATION_WITHOUT_CHOICE_COMPARISON_RANK)
