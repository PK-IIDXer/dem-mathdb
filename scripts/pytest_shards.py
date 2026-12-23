"""Deterministic pytest sharding plugin and collect-union verifier (B-PG5 / M3d)."""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
from collections.abc import Sequence

import pytest

# Longest/most-specific prefixes first. Weights are coarse relative durations in
# seconds calibrated from CI PostgreSQL JUnit timings, used only for
# deterministic Longest-Processing-Time bin packing of the heaviest tests; all
# other tests are assigned by SHA-256 of their node ID.
HEAVY_TEST_WEIGHTS: tuple[tuple[str, int], ...] = (
    ("tests/test_public_workspace_roundtrip.py::test_workspace_roundtrip", 980),
    ("tests/test_beta_admin.py::test_tampered_dump_with_forged_digest_never_becomes_live", 400),
    ("tests/test_beta_admin.py::test_build_reset_backup_restore_and_readonly_status", 380),
    ("tests/test_lean_mk_portability.py::test_mk_portable_hashes_and_all_proofs_match", 290),
    ("tests/test_beta_writes.py::test_allowlisted_edges_do_not_change_exports", 260),
    ("tests/test_beta_mathematics.py::test_invalid_proofs_never_verify[", 240),
    ("tests/test_beta_mathematics.py::test_malformed_formulas_are_atomic[", 210),
    ("tests/test_beta_writes.py::test_published_write_matrix[", 160),
    ("tests/test_beta_writes.py::test_published_all_releases_reject_writes_and_compute[", 125),
    ("tests/test_public_ring_restrictions.py::test_definition_mutation", 125),
    ("tests/test_backtest_corpus.py::", 115),
    ("tests/test_beta_mathematics.py::", 110),
    ("tests/test_beta_guard_matrix.py::", 95),
    ("tests/test_beta_base.py::", 85),
    ("tests/test_public_quotients.py::test_definition_mutation[", 85),
    ("tests/test_public_quotient_rings.py::test_definition_mutation[", 75),
    ("tests/test_public_groups.py::test_definition_mutation[", 65),
    ("tests/test_public_quotient_groups.py::test_definition_mutation[", 65),
    ("tests/test_public_ring_kernels.py::test_definition_mutation[", 55),
    ("tests/test_public_rings.py::test_definition_mutation[", 50),
    ("tests/test_beta_compatibility.py::", 50),
    ("tests/test_pg_write_audit.py::", 40),
    ("tests/test_beta_admin_lifecycle.py::", 35),
)

_COLLECT_WARNING_OR_ERROR = re.compile(
    r"(?im)^.*(?:warnings summary|ERROR collecting|[0-9]+ warnings?\b|[0-9]+ errors?\b)"
)


def estimate_weight(nodeid: str) -> int:
    for prefix, weight in HEAVY_TEST_WEIGHTS:
        if nodeid.startswith(prefix):
            return weight
    return 0


def assign_shards(nodeids: Sequence[str], shard_count: int) -> dict[str, int]:
    """Partition unique node IDs deterministically into ``shard_count`` shards."""
    if shard_count < 1:
        raise ValueError(f"shard_count must be at least 1, got {shard_count}")
    unique = set(nodeids)
    if len(unique) != len(nodeids):
        raise ValueError("duplicate node IDs supplied to assign_shards")

    heavy: list[tuple[int, str]] = []
    regular: list[str] = []
    for nodeid in unique:
        weight = estimate_weight(nodeid)
        if weight > 0:
            heavy.append((weight, nodeid))
        else:
            regular.append(nodeid)

    assignments: dict[str, int] = {}
    shard_loads = [0] * shard_count
    # Longest Processing Time (LPT) first for deterministic heavy-test balancing.
    for weight, nodeid in sorted(heavy, key=lambda pair: (-pair[0], pair[1])):
        target = min(range(shard_count), key=lambda idx: (shard_loads[idx], idx))
        assignments[nodeid] = target
        shard_loads[target] += weight

    for nodeid in regular:
        digest = hashlib.sha256(nodeid.encode("utf-8")).digest()
        assignments[nodeid] = int.from_bytes(digest[:8], "big") % shard_count

    return assignments


def verify_partition(
    total: set[str],
    timing: set[str],
    shard_sets: Sequence[set[str]],
) -> dict[str, object]:
    """Assert that shards + timing-sensitive tests form a disjoint partition of total."""
    if not total:
        raise ValueError("total collected test set is empty")
    if not shard_sets:
        raise ValueError("at least one shard set is required")
    extra_timing = timing - total
    if extra_timing:
        raise ValueError(
            f"timing-sensitive tests not in total ({len(extra_timing)}): "
            f"{sorted(extra_timing)[:5]}"
        )

    expected_safe = total - timing
    seen: set[str] = set()
    for index, shard in enumerate(shard_sets):
        timing_overlap = shard & timing
        if timing_overlap:
            raise ValueError(
                f"shard {index} overlaps timing-sensitive ({len(timing_overlap)}): "
                f"{sorted(timing_overlap)[:5]}"
            )
        shard_overlap = shard & seen
        if shard_overlap:
            raise ValueError(
                f"shard {index} overlaps an earlier shard ({len(shard_overlap)}): "
                f"{sorted(shard_overlap)[:5]}"
            )
        extra_in_shard = shard - total
        if extra_in_shard:
            raise ValueError(
                f"shard {index} contains unknown node IDs ({len(extra_in_shard)}): "
                f"{sorted(extra_in_shard)[:5]}"
            )
        if len(expected_safe) >= len(shard_sets) and not shard:
            raise ValueError(f"shard {index} is unexpectedly empty")
        seen |= shard

    missing = expected_safe - seen
    if missing:
        raise ValueError(
            f"shards missed {len(missing)} parallel-safe test(s): {sorted(missing)[:5]}"
        )
    if seen | timing != total:
        raise ValueError("union of shards and timing-sensitive does not equal total")

    return {
        "total": len(total),
        "parallel_safe": len(expected_safe),
        "timing_sensitive": len(timing),
        "shard_counts": [len(s) for s in shard_sets],
        "shard_weights": [sum(estimate_weight(n) for n in s) for s in shard_sets],
    }


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("sharding")
    group.addoption(
        "--shard-index",
        action="store",
        type=int,
        default=None,
        help="0-based shard index to execute (requires --shard-count).",
    )
    group.addoption(
        "--shard-count",
        action="store",
        type=int,
        default=None,
        help="Total number of shards (requires --shard-index).",
    )


def pytest_configure(config: pytest.Config) -> None:
    shard_index = config.getoption("--shard-index")
    shard_count = config.getoption("--shard-count")
    if (shard_index is None) != (shard_count is None):
        raise pytest.UsageError(
            "--shard-index and --shard-count must be supplied together"
        )
    if shard_count is not None:
        if shard_count < 1:
            raise pytest.UsageError(
                f"--shard-count must be at least 1, got {shard_count}"
            )
        if not (0 <= shard_index < shard_count):
            raise pytest.UsageError(
                f"--shard-index must satisfy 0 <= index < {shard_count}, got {shard_index}"
            )


def pytest_collection_modifyitems(
    session: pytest.Session,
    config: pytest.Config,
    items: list[pytest.Item],
) -> None:
    shard_count = config.getoption("--shard-count")
    if shard_count is None:
        return
    shard_index = config.getoption("--shard-index")
    assignments = assign_shards([item.nodeid for item in items], shard_count)
    selected: list[pytest.Item] = []
    deselected: list[pytest.Item] = []
    for item in items:
        if assignments[item.nodeid] == shard_index:
            selected.append(item)
        else:
            deselected.append(item)
    # Schedule heaviest tests first so xdist starts critical-path tests at t=0.
    selected.sort(key=lambda item: (-estimate_weight(item.nodeid), item.nodeid))
    if deselected:
        config.hook.pytest_deselected(items=deselected)
    items[:] = selected


def collect_nodeids(extra_args: Sequence[str] = ()) -> set[str]:
    command = [sys.executable, "-m", "pytest", "--collect-only", "-q", "-W", "error", *extra_args]
    result = subprocess.run(
        command,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if result.returncode != 0 or _COLLECT_WARNING_OR_ERROR.search(result.stdout):
        print(result.stdout)
        raise SystemExit(
            f"Collection failed or emitted warnings/errors for {command!r} "
            f"(exit {result.returncode})"
        )
    ids = [
        line.strip()
        for line in result.stdout.splitlines()
        if "::" in line and not line.startswith(" ")
    ]
    if len(ids) != len(set(ids)):
        raise SystemExit(f"Duplicate node IDs collected for {command!r}")
    return set(ids)


def verify_cli(shard_count: int) -> int:
    total = collect_nodeids()
    safe = collect_nodeids(["-m", "not timing_sensitive"])
    timing = collect_nodeids(["-m", "timing_sensitive"])
    if safe & timing or (safe | timing) != total:
        raise SystemExit("Marker split 'not timing_sensitive' / 'timing_sensitive' is not a disjoint union")

    shard_sets = [
        collect_nodeids([
            "-m",
            "not timing_sensitive",
            "-p",
            "scripts.pytest_shards",
            f"--shard-index={index}",
            f"--shard-count={shard_count}",
        ])
        for index in range(shard_count)
    ]
    summary = verify_partition(total, timing, shard_sets)

    sqlite_probe = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"],
        env={**os.environ, "DEM_TEST_DATABASE": "sqlite"},
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if sqlite_probe.returncode == 0 or "retired" not in sqlite_probe.stdout.lower():
        raise SystemExit(
            f"DEM_TEST_DATABASE=sqlite was not rejected as retired:\n{sqlite_probe.stdout}"
        )

    line = (
        f"Collection verified: total={summary['total']}, "
        f"parallel-safe={summary['parallel_safe']}, "
        f"timing-sensitive={summary['timing_sensitive']}, "
        f"shards={summary['shard_counts']}, "
        f"heavy-weights={summary['shard_weights']}; "
        f"zero warnings/errors; DEM_TEST_DATABASE=sqlite rejected."
    )
    print(line)
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    verify_parser = sub.add_parser(
        "verify",
        help="Verify collect-union completeness, pairwise disjointness, and sqlite rejection.",
    )
    verify_parser.add_argument("--shard-count", type=int, default=3)
    args = parser.parse_args(argv)
    if args.command == "verify":
        return verify_cli(args.shard_count)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
