"""Mutation checks for induced rings and general factorization."""

import pytest

from dem.db.seeds import public_ring_restrictions_data
from dem.db.seeds._notation import validate_display_shapes
from dem.db.seeds.public_quotient_rings_data import factorization
from dem.db.seeds.public_ring_restrictions import RingRestrictionProofs
from dem.db.seeds.public_ring_restrictions_data import MULTIPLICATION
from test_public_quotient_rings import PART_B
from test_public_ring_kernels import (
    PART_A, assert_replaying_changed_statement_fails, ring_mutation_snapshot, run_definition_mutation,
)

SEED_PHASE = "public_rings"
PART_C = (public_ring_restrictions_data, RingRestrictionProofs, "begin_restriction")


@pytest.mark.content_mutation
def test_definition_mutation(ring_mutation_snapshot, tmp_path, monkeypatch):
    run_definition_mutation(ring_mutation_snapshot, tmp_path, monkeypatch, (PART_A, PART_B),
                            PART_C, "RingRes", lambda body: body.replace(MULTIPLICATION, "Opr(R)"), "RR1")


def test_replaying_factorization_with_original_codomain_fails(fresh_seeded_session):
    assert_replaying_changed_statement_fails(fresh_seeded_session, "RT3", None, factorization("S"))


def test_induced_ring_display_shapes(fresh_seeded_session):
    validate_display_shapes(fresh_seeded_session)
