"""Unit and mutation tests for deterministic pytest sharding (B-PG5 / M3d)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from scripts.pytest_shards import (
    assign_shards,
    estimate_weight,
    pytest_collection_modifyitems,
    verify_partition,
)


def _sample_nodeids() -> list[str]:
    return [
        "tests/test_beta_admin.py::test_build_reset_backup_restore_and_readonly_status",
        "tests/test_beta_admin.py::test_tampered_dump_with_forged_digest_never_becomes_live",
        "tests/test_beta_writes.py::test_published_write_matrix[a-False]",
        "tests/test_beta_writes.py::test_published_write_matrix[a-True]",
        "tests/test_beta_writes.py::test_published_write_matrix[b-False]",
        "tests/test_beta_writes.py::test_published_write_matrix[b-True]",
        "tests/test_beta_writes.py::test_published_all_releases_reject_writes_and_compute[False]",
        "tests/test_beta_writes.py::test_published_all_releases_reject_writes_and_compute[True]",
        "tests/test_beta_writes.py::test_allowlisted_edges_do_not_change_exports",
        *[f"tests/test_fast.py::test_case_{i}" for i in range(60)],
    ]


def test_assign_shards_is_complete_disjoint_and_order_independent():
    nodeids = _sample_nodeids()
    forward = assign_shards(nodeids, 3)
    reverse = assign_shards(list(reversed(nodeids)), 3)
    assert forward == reverse
    assert set(forward) == set(nodeids)
    assert set(forward.values()) == {0, 1, 2}
    # The two longest beta_admin tests must be placed on separate shards.
    assert (
        forward["tests/test_beta_admin.py::test_build_reset_backup_restore_and_readonly_status"]
        != forward["tests/test_beta_admin.py::test_tampered_dump_with_forged_digest_never_becomes_live"]
    )


def test_verify_partition_accepts_exact_partition():
    safe = _sample_nodeids()
    timing = {"tests/test_timing.py::test_t1", "tests/test_timing.py::test_t2"}
    total = set(safe) | timing
    assignments = assign_shards(safe, 3)
    shards = [{n for n, s in assignments.items() if s == i} for i in range(3)]
    summary = verify_partition(total, timing, shards)
    assert summary["total"] == len(total)
    assert summary["parallel_safe"] == len(safe)
    assert summary["timing_sensitive"] == len(timing)
    assert sum(summary["shard_counts"]) == len(safe)


def test_verify_partition_rejects_dropped_shard_mutation():
    """Mutation check (M3d): dropping a shard or a single test must fail collect-union."""
    safe = _sample_nodeids()
    timing = {"tests/test_timing.py::test_t1"}
    total = set(safe) | timing
    assignments = assign_shards(safe, 3)
    shards = [{n for n, s in assignments.items() if s == i} for i in range(3)]

    with pytest.raises(ValueError, match="missed"):
        verify_partition(total, timing, shards[:-1])

    dropped_one = [set(shards[0]) - {next(iter(shards[0]))}, shards[1], shards[2]]
    with pytest.raises(ValueError, match="missed"):
        verify_partition(total, timing, dropped_one)


def test_verify_partition_rejects_overlaps_and_unknown_nodeids():
    safe = _sample_nodeids()
    timing = {"tests/test_timing.py::test_t1"}
    total = set(safe) | timing
    assignments = assign_shards(safe, 3)
    shards = [{n for n, s in assignments.items() if s == i} for i in range(3)]

    dup_across_shards = [shards[0], shards[1] | {next(iter(shards[0]))}, shards[2]]
    with pytest.raises(ValueError, match="overlaps an earlier shard"):
        verify_partition(total, timing, dup_across_shards)

    overlap_timing = [shards[0] | timing, shards[1], shards[2]]
    with pytest.raises(ValueError, match="overlaps timing-sensitive"):
        verify_partition(total, timing, overlap_timing)

    extra = [shards[0] | {"tests/test_ghost.py::test_unknown"}, shards[1], shards[2]]
    with pytest.raises(ValueError, match="unknown node IDs"):
        verify_partition(total, timing, extra)


def test_assign_shards_rejects_invalid_inputs():
    with pytest.raises(ValueError, match="at least 1"):
        assign_shards(["a::b"], 0)
    with pytest.raises(ValueError, match="duplicate"):
        assign_shards(["a::b", "a::b"], 2)


def test_plugin_filters_and_schedules_heaviest_first():
    nodeids = _sample_nodeids()
    items = [SimpleNamespace(nodeid=n) for n in reversed(nodeids)]
    deselected_calls = []

    class DummyConfig:
        def __init__(self, idx, count):
            self._opts = {"--shard-index": idx, "--shard-count": count}
            self.hook = SimpleNamespace(
                pytest_deselected=lambda items: deselected_calls.append([i.nodeid for i in items])
            )

        def getoption(self, name):
            return self._opts[name]

    pytest_collection_modifyitems(None, DummyConfig(0, 3), items)
    selected_ids = [item.nodeid for item in items]
    expected = {n for n, s in assign_shards(nodeids, 3).items() if s == 0}
    assert set(selected_ids) == expected
    assert len(deselected_calls) == 1
    assert set(deselected_calls[0]) == set(nodeids) - expected
    weights = [estimate_weight(n) for n in selected_ids]
    assert weights == sorted(weights, reverse=True)
