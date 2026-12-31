"""Public A-only seed orchestration.

The public seed deliberately contains only the generic language, the three
kernel inference rules, the eight reviewed Hilbert schemas, and independently
constructed introductory demonstrations and natural deduction, in separate packages.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.seed import seed_inference_rules, seed_language
from dem.db.models import AxiomSystem
from dem.db.seed_labels import axiom_system_lookup_names
from dem.db.seeds.hilbert import (
    HILBERT_CLASSICAL_AXIOM_NAMES,
    HILBERT_CLASSICAL_AXIOM_SYSTEM_NAME,
    HILBERT_CORE_AXIOM_NAMES,
    HILBERT_CORE_AXIOM_SYSTEM_NAME,
    seed_hilbert_core,
)

__all__ = [
    "PublicSeedSummary",
    "refresh_symbol_display",
    "refresh_symbol_usage_counts",
    "seed_all",
]


@dataclass(frozen=True)
class PublicSeedSummary:
    axiom_names: tuple[str, ...]
    axiom_system_names: tuple[str, ...]
    theorem_names: tuple[str, ...] = ()


def refresh_symbol_usage_counts(session: Session) -> None:
    """Recalculate completion-ranking counts on a populated database."""
    from dem.services.symbol import SymbolService

    SymbolService(session).recalculate_usage_counts()


def refresh_symbol_display(session: Session) -> None:
    """Apply content-neutral display metadata and built-in aliases."""
    from dem.db.seeds._aliases import apply_builtin_aliases
    from dem.db.seeds._notation import apply_symbol_notation, validate_display_shapes

    apply_symbol_notation(session)
    validate_display_shapes(session)
    apply_builtin_aliases(session)


def seed_public_core(session: Session) -> PublicSeedSummary:
    """Create the complete public A-only seed."""
    existing_core = session.scalar(select(AxiomSystem.id).where(
        AxiomSystem.name.in_(axiom_system_lookup_names(HILBERT_CORE_AXIOM_SYSTEM_NAME)),
    ))
    seed_language(session)
    seed_inference_rules(session)
    seed_hilbert_core(session)
    refresh_symbol_display(session)
    if existing_core is None:
        refresh_symbol_usage_counts(session)
    return PublicSeedSummary(
        axiom_names=(*HILBERT_CORE_AXIOM_NAMES, *HILBERT_CLASSICAL_AXIOM_NAMES),
        axiom_system_names=(
            HILBERT_CORE_AXIOM_SYSTEM_NAME,
            HILBERT_CLASSICAL_AXIOM_SYSTEM_NAME,
        ),
    )


def seed_public_demos(session: Session) -> PublicSeedSummary:
    from dem.db.seeds.public_demo import seed_public_demo, DEMO_NAMES
    from dem.db.seeds.public_packages import assign_public_releases
    seed_public_core(session)
    seed_public_demo(session)
    assign_public_releases(session)
    return PublicSeedSummary(
        axiom_names=(*HILBERT_CORE_AXIOM_NAMES, *HILBERT_CLASSICAL_AXIOM_NAMES),
        axiom_system_names=(HILBERT_CORE_AXIOM_SYSTEM_NAME, HILBERT_CLASSICAL_AXIOM_SYSTEM_NAME),
        theorem_names=DEMO_NAMES,
    )


def seed_public_natural_deductions(session: Session) -> PublicSeedSummary:
    from dem.db.seeds.public_natural_deduction import (
        AXIOM_NAMES, SYSTEM_NAMES, THEOREM_NAMES, seed_public_natural_deduction,
    )
    from dem.db.seeds.public_packages import assign_public_releases
    previous = seed_public_demos(session)
    seed_public_natural_deduction(session)
    assign_public_releases(session)
    return PublicSeedSummary(
        axiom_names=(*previous.axiom_names, *AXIOM_NAMES),
        axiom_system_names=(*previous.axiom_system_names, *SYSTEM_NAMES),
        theorem_names=(*previous.theorem_names, *THEOREM_NAMES),
    )


def _extend(session, previous, seed, axioms, systems, theorems=()):
    from dem.db.seeds.public_packages import assign_public_releases
    seed(session)
    assign_public_releases(session)
    return PublicSeedSummary((*previous.axiom_names, *axioms),
                             (*previous.axiom_system_names, *systems),
                             (*previous.theorem_names, *theorems))


def seed_public_equivalences(session):
    from dem.db.seeds.public_equivalence import seed_public_equivalence, AXIOM_NAMES, SYSTEM_NAMES
    return _extend(session, seed_public_natural_deductions(session), seed_public_equivalence, AXIOM_NAMES, SYSTEM_NAMES)


def seed_public_sets(session):
    from dem.db.seeds.public_zfc import seed_public_zfc, AXIOMS, SYSTEM_NAMES, THEOREM_NAMES
    return _extend(session, seed_public_equivalences(session), seed_public_zfc,
                   tuple(a[0] for a in AXIOMS), SYSTEM_NAMES, THEOREM_NAMES)


def seed_public_classes(session):
    from dem.db.seeds.public_mk import seed_public_mk, AXIOMS, THEOREM_NAMES
    return _extend(session, seed_public_sets(session), seed_public_mk,
                   tuple(a[0] for a in AXIOMS), ('MK',), THEOREM_NAMES)



def seed_public_unique_existence_layer(session):
    from dem.db.seeds.public_unique_existence import THEOREM_NAMES, seed_public_unique_existence
    return _extend(session, seed_public_equivalences(session), seed_public_unique_existence,
                   (), (), THEOREM_NAMES)


def seed_public_set_relations(session):
    from dem.db.seeds.public_relations import THEOREM_NAMES, seed_public_relations
    from dem.db.seeds.public_unique_existence import THEOREM_NAMES as UNIQUE_NAMES, seed_public_unique_existence
    previous = _extend(session, seed_public_sets(session), seed_public_unique_existence, (), (), UNIQUE_NAMES)
    return _extend(session, previous, seed_public_relations, (), (), THEOREM_NAMES)


def seed_public_class_relations_layer(session):
    from dem.db.seeds.public_class_relations import THEOREM_NAMES, seed_public_class_relations
    from dem.db.seeds.public_mk import AXIOMS, THEOREM_NAMES as MK_NAMES, seed_public_mk
    previous = _extend(session, seed_public_set_relations(session), seed_public_mk,
                       tuple(a[0] for a in AXIOMS), ("MK",), MK_NAMES)
    return _extend(session, previous, seed_public_class_relations, (), (), THEOREM_NAMES)


def seed_public_algebra_layer(session):
    from dem.db.seeds.public_algebra import THEOREM_NAMES, seed_public_algebra
    return _extend(session, seed_public_class_relations_layer(session), seed_public_algebra, (), (), THEOREM_NAMES)


def seed_public_natural_numbers_layer(session):
    from dem.db.seeds.public_natural_numbers import AXIOM_NAMES, THEOREM_NAMES, seed_public_natural_numbers
    return _extend(session, seed_public_algebra_layer(session), seed_public_natural_numbers,
                   AXIOM_NAMES, (), THEOREM_NAMES)


def seed_public_arithmetic_layer(session):
    from dem.db.seeds.public_arithmetic import AXIOM_NAMES, THEOREM_NAMES, seed_public_arithmetic
    return _extend(session, seed_public_natural_numbers_layer(session), seed_public_arithmetic,
                   AXIOM_NAMES, (), THEOREM_NAMES)


def seed_public_groups_layer(session):
    from dem.db.seeds.public_groups import THEOREM_NAMES, seed_public_groups
    return _extend(session, seed_public_arithmetic_layer(session), seed_public_groups, (), (), THEOREM_NAMES)


def seed_public_rings_layer(session):
    from dem.db.seeds.public_rings import THEOREM_NAMES, seed_public_rings
    return _extend(session, seed_public_groups_layer(session), seed_public_rings, (), (), THEOREM_NAMES)


def seed_public_fields_layer(session):
    from dem.db.seeds.public_fields import THEOREM_NAMES, seed_public_fields
    return _extend(session, seed_public_rings_layer(session), seed_public_fields, (), (), THEOREM_NAMES)


def seed_public_orders_layer(session):
    from dem.db.seeds.public_orders import THEOREM_NAMES, seed_public_orders
    return _extend(session, seed_public_fields_layer(session), seed_public_orders, (), (), THEOREM_NAMES)


def seed_public_ordered_rings_layer(session):
    from dem.db.seeds.public_ordered_rings import THEOREM_NAMES, seed_public_ordered_rings
    return _extend(session, seed_public_orders_layer(session), seed_public_ordered_rings, (), (), THEOREM_NAMES)


def seed_public_integers_layer(session):
    from dem.db.seeds.public_integers import THEOREM_NAMES, seed_public_integers
    return _extend(session, seed_public_ordered_rings_layer(session), seed_public_integers, (), (), THEOREM_NAMES)


def seed_public_rationals_layer(session):
    from dem.db.seeds.public_rationals import THEOREM_NAMES, seed_public_rationals
    return _extend(session, seed_public_integers_layer(session), seed_public_rationals, (), (), THEOREM_NAMES)


def seed_public_reals_layer(session):
    from dem.db.seeds.public_reals import THEOREM_NAMES, seed_public_reals
    return _extend(session, seed_public_rationals_layer(session), seed_public_reals, (), (), THEOREM_NAMES)


def seed_public_real_constructions_layer(session):
    from dem.db.seeds.public_real_constructions import THEOREM_NAMES, seed_public_real_constructions
    return _extend(session, seed_public_reals_layer(session), seed_public_real_constructions, (), (), THEOREM_NAMES)


def seed_public_proof_pinning_layer(session):
    from dem.db.seeds._notation import validate_display_shapes
    from dem.db.seeds.public_proof_pinning import THEOREM_NAMES, seed_public_proof_pinning
    summary = _extend(session, seed_public_real_constructions_layer(session), seed_public_proof_pinning, (), (), THEOREM_NAMES)
    validate_display_shapes(session)
    return summary


def seed_all(session):
    return seed_public_proof_pinning_layer(session)
