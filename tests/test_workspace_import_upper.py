"""Upper bounded package roundtrip, including public unique-existence definitions."""
import os

from test_workspace_import import engines, test_seed_roundtrip as roundtrip

SEED_PHASE = os.environ.get("DEM_PACKAGE_IMPORT_PHASE", "public_class_relations")


def test_unique_existence_roundtrip(seeded_session, tmp_path, engines):
    roundtrip(seeded_session, tmp_path, engines)
