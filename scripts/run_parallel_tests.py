from __future__ import annotations

import argparse
import locale
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path(sys.executable)
OUTCOME_PATTERN = re.compile(
    r"(?P<count>\d+) "
    r"(?P<name>passed|failed|skipped|errors?|xfailed|xpassed|deselected)"
)


@dataclass(frozen=True)
class StageResult:
    name: str
    return_code: int
    counts: dict[str, int]
    no_tests_accepted: bool = False

    @property
    def succeeded(self) -> bool:
        return self.return_code == 0 or self.no_tests_accepted

    @property
    def executed(self) -> int:
        return sum(
            count
            for outcome, count in self.counts.items()
            if outcome != "deselected"
        )


def _parse_counts(output: str) -> dict[str, int]:
    for line in reversed(output.splitlines()):
        matches = list(OUTCOME_PATTERN.finditer(line))
        if matches and " in " in line:
            counts: dict[str, int] = {}
            for match in matches:
                name = match.group("name")
                if name == "error":
                    name = "errors"
                counts[name] = int(match.group("count"))
            return counts
    return {}


def _run_stage(
    name: str,
    command: list[str],
    *,
    accept_no_tests: bool = False,
) -> StageResult:
    print(f"\n=== {name} ===", flush=True)
    print(subprocess.list2cmdline(command), flush=True)
    process = subprocess.Popen(
        command,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding=locale.getpreferredencoding(False),
        errors="replace",
    )
    assert process.stdout is not None
    lines: list[str] = []
    for line in process.stdout:
        print(line, end="", flush=True)
        lines.append(line)
    return_code = process.wait()
    return StageResult(
        name=name,
        return_code=return_code,
        counts=_parse_counts("".join(lines)),
        no_tests_accepted=accept_no_tests and return_code == 5,
    )


def _describe(result: StageResult) -> str:
    if result.no_tests_accepted:
        status = "passed (no selected tests)"
    else:
        status = "passed" if result.succeeded else "failed"
    counts = ", ".join(
        f"{count} {name}" for name, count in sorted(result.counts.items())
    )
    detail = counts or "counts unavailable"
    return (
        f"{result.name}: {status}, pytest exit {result.return_code}, "
        f"{detail}, executed {result.executed}"
    )


def _timing_arguments(pytest_arguments: list[str]) -> tuple[list[str], set[str]]:
    """Identify pytest options and omit xdist scheduling options from the serial stage."""
    timing_arguments = []
    option_names = set()
    skip_value = False
    for index, argument in enumerate(pytest_arguments):
        if argument == "--":
            timing_arguments.extend(pytest_arguments[index:])
            break
        if skip_value:
            skip_value = False
            continue
        option, equals, _ = argument.partition("=")
        option_names.add(option)
        if option in {"--dist", "--maxschedchunk"}:
            skip_value = not equals
        else:
            timing_arguments.append(argument)
    return timing_arguments, option_names


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run parallel-safe tests, then timing-sensitive tests serially.",
        allow_abbrev=False,
    )
    parser.add_argument("-n", "--workers", default="4")
    parser.add_argument("--basetemp", required=True)
    parser.add_argument("--shard-index", type=int, default=None)
    parser.add_argument("--shard-count", type=int, default=None)
    parser.add_argument("--skip-timing-sensitive", action="store_true")
    parser.add_argument("--only-timing-sensitive", action="store_true")
    arguments, pytest_arguments = parser.parse_known_args()
    try:
        arguments.workers = (os.cpu_count() or 1) if arguments.workers == "auto" else int(arguments.workers)
    except ValueError:
        parser.error("workers must be a positive integer or auto")
    if arguments.workers < 1:
        parser.error("workers must be at least 1")
    if arguments.skip_timing_sensitive and arguments.only_timing_sensitive:
        parser.error("--skip-timing-sensitive and --only-timing-sensitive are mutually exclusive")
    if (arguments.shard_index is None) != (arguments.shard_count is None):
        parser.error("--shard-index and --shard-count must be supplied together")
    if arguments.shard_count is not None:
        if arguments.shard_count < 1:
            parser.error("--shard-count must be at least 1")
        if not (0 <= arguments.shard_index < arguments.shard_count):
            parser.error(f"--shard-index must satisfy 0 <= index < {arguments.shard_count}")
        if arguments.only_timing_sensitive:
            parser.error("--shard-index/--shard-count cannot be combined with --only-timing-sensitive")

    basetemp = Path(arguments.basetemp)
    if not basetemp.is_absolute():
        basetemp = ROOT / basetemp
    basetemp.mkdir(parents=True, exist_ok=True)

    common = [str(PYTHON), "-m", "pytest"]
    timing_arguments, option_names = _timing_arguments(pytest_arguments)
    scheduling = []
    if "--dist" not in option_names:
        scheduling.extend(["--dist", "load"])
    if "--maxschedchunk" not in option_names:
        scheduling.extend(["--maxschedchunk", "1"])
    shard_arguments = []
    if arguments.shard_count is not None:
        shard_arguments = [
            "-p",
            "scripts.pytest_shards",
            f"--shard-index={arguments.shard_index}",
            f"--shard-count={arguments.shard_count}",
        ]
    parallel_junit = []
    timing_junit = []
    if option_names.isdisjoint({"--junitxml", "--junit-xml"}):
        parallel_junit = [f"--junitxml={basetemp / 'junit-parallel-safe.xml'}"]
        timing_junit = [f"--junitxml={basetemp / 'junit-timing-sensitive.xml'}"]

    stages: list[StageResult] = []
    if not arguments.only_timing_sensitive:
        stages.append(
            _run_stage(
                "parallel-safe",
                [
                    *common,
                    "-m",
                    "not timing_sensitive",
                    "-n",
                    str(arguments.workers),
                    *scheduling,
                    *shard_arguments,
                    f"--basetemp={basetemp / 'parallel-safe'}",
                    *parallel_junit,
                    *pytest_arguments,
                ],
                accept_no_tests=True,
            )
        )
    if not arguments.skip_timing_sensitive:
        stages.append(
            _run_stage(
                "timing-sensitive",
                [
                    *common,
                    "-m",
                    "timing_sensitive",
                    "-p",
                    "no:xdist",
                    f"--basetemp={basetemp / 'timing-sensitive'}",
                    *timing_junit,
                    *timing_arguments,
                ],
                accept_no_tests=True,
            )
        )

    print("\n=== summary ===", flush=True)
    for stage in stages:
        print(_describe(stage), flush=True)
    print(f"total executed: {sum(stage.executed for stage in stages)}", flush=True)
    return 0 if all(stage.succeeded for stage in stages) else 1


if __name__ == "__main__":
    raise SystemExit(main())
