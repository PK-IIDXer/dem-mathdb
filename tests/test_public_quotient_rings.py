"""Mutation checks for quotient rings."""

import pytest

from dem.db.seeds import public_quotient_rings_data
from dem.db.seeds._notation import validate_display_shapes
from dem.db.seeds.public_quotient_rings import QuotientRingProofs
from dem.db.seeds.public_quotient_rings_data import ADDITION, MULTIPLICATION
from dem.db.seeds.public_ring_ideals_data import IDEAL_GROUP
from test_public_ring_kernels import (
    PART_A, assert_replaying_changed_statement_fails, ring_mutation_snapshot, run_definition_mutation,
)

SEED_PHASE = "public_rings"
PART_B = (public_quotient_rings_data, QuotientRingProofs, "begin_quotient_ring")


@pytest.mark.content_mutation
@pytest.mark.parametrize(("symbol", "change", "first_failure"), [
    ("QuotRing", lambda body: body.replace(MULTIPLICATION, ADDITION), "QR4"),
    ("IsRingIso", lambda body: body.split(" ∧ ")[0], "RI1"),
])
def test_definition_mutation(ring_mutation_snapshot, tmp_path, monkeypatch, symbol, change, first_failure):
    run_definition_mutation(ring_mutation_snapshot, tmp_path, monkeypatch, (PART_A,),
                            PART_B, symbol, change, first_failure)


def test_replaying_congruence_with_subgroup_fails(fresh_seeded_session):
    assert_replaying_changed_statement_fails(fresh_seeded_session, "QR3", 1, IDEAL_GROUP)


def test_quotient_display_shapes(fresh_seeded_session):
    validate_display_shapes(fresh_seeded_session)
