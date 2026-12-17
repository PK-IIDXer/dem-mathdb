"""Upper bounded package roundtrip, including public unique-existence definitions."""
import os

from test_workspace_import import engines, test_seed_roundtrip as roundtrip

SEED_PHASE = os.environ.get("DEM_PACKAGE_IMPORT_PHASE", "public_class_relations")


def test_unique_existence_roundtrip(request, tmp_path, engines):
    fixture = "all_seeded_session" if SEED_PHASE == "public_rationals" else "seeded_session"
    roundtrip(request.getfixturevalue(fixture), tmp_path, engines)
