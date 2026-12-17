"""Run K0 and K-table in one command, and record what was run.

Design: `docs/design/todo/lean-import-design.md` §3.8, §12.

    .\\.venv\\Scripts\\python.exe -m scripts.leanimport.run_checks \\
        --db <snapshot.db> --mathlib work\\n11a\\mathlib4-4.33.1 --out work\\n11c

The checks are deliberately **not** part of CI: they need a built Mathlib, which
is a multi-gigabyte local checkout.  The record this writes
(``<out>/checks.json``) is what a review reads: the Lean and Mathlib versions
actually used, the hash of every generated file and of the correspondence
table, the number of statements checked, and the wall clock of each run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from scripts.leanimport import mapping as mapping_module
from scripts.leanimport.axioms import with_axiom_audit
from scripts.leanimport.generate import build
from scripts.leanimport.statement_checks import build_statement_checks

#: A Lean diagnostic line: `<file>:<line>:<col>: error: ...`.
DIAGNOSTIC = re.compile(r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+): (?P<level>\w+)")

BASE_CHECKS = ("K0.lean", "KTable.lean", "KType.lean")
STRUCTURE_SPIKE = "StructureEncodingSpike.lean"
ISSET_SPIKE = "IsSetModelSpike.lean"


@dataclass
class CheckResult:
    name: str
    returncode: int
    seconds: float
    errors: list[str]
    warnings: list[str]
    output: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0 and not self.errors and not self.warnings


def mutation_check_record(mutation: dict, result: CheckResult) -> dict:
    """Only real Lean errors with the requested reason establish rejection."""
    expected_message = mutation.get("expected_message")
    failure_reason = None
    if result.returncode == 0 or not result.errors:
        failure_reason = "expected this generated mutation to be rejected with a Lean error"
    elif expected_message is not None and not any(
        expected_message in error for error in result.errors
    ):
        failure_reason = f"rejected for unexpected reason: expected error containing {expected_message!r}"
    return {
        "category": mutation["category"],
        "name": result.name,
        "passed": failure_reason is None,
        "returncode": result.returncode,
        "seconds": round(result.seconds, 2),
        "errors": result.errors,
        "expected_message": expected_message,
        "failure_reason": failure_reason,
    }


def _lean_version(mathlib: Path, lake: str) -> str:
    result = subprocess.run(
        [lake, "env", "lean", "--version"],
        cwd=mathlib,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout.strip() or result.stderr.strip()


def _git_commit(mathlib: Path) -> str:
    """The commit of the Mathlib checkout, when it is one.

    An extracted tarball has no ``.git``, and ``git`` would then answer for
    whatever repository encloses the directory -- which would put DEM's own
    commit in the record.  The declared commit in the correspondence table is
    the authoritative one either way.
    """
    top = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=mathlib,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if top.returncode != 0 or Path(top.stdout.strip()).resolve() != mathlib.resolve():
        return "(not a git checkout)"
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=mathlib,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout.strip() if result.returncode == 0 else "(not a git checkout)"


def run_check(
    mathlib: Path,
    source: Path,
    lake: str = "lake",
    *,
    module_root: Path | None = None,
    output_olean: Path | None = None,
) -> CheckResult:
    started = time.monotonic()
    command = [lake, "env", "lean"]
    environment = os.environ.copy()
    if module_root is not None:
        command.extend(["-R", str(module_root.resolve())])
        existing = environment.get("LEAN_PATH", "")
        environment["LEAN_PATH"] = os.pathsep.join(
            item for item in (str(module_root.resolve()), existing) if item
        )
    if output_olean is not None:
        command.extend(["-o", str(output_olean.resolve())])
    command.append(str(source.resolve()))
    result = subprocess.run(
        command,
        cwd=mathlib,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    seconds = time.monotonic() - started
    output = f"{result.stdout}{result.stderr}"
    errors, warnings = [], []
    for line in output.splitlines():
        match = DIAGNOSTIC.match(line)
        if match is None:
            continue
        level = match.group("level")
        if level.startswith("error"):
            errors.append(line)
        elif level.startswith("warning"):
            warnings.append(line)
    return CheckResult(source.name, result.returncode, seconds, errors, warnings, output)


def main(argv: list[str] | None = None) -> int:
    repository = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", "--db", dest="db", required=True)
    parser.add_argument(
        "--mapping",
        type=Path,
        default=repository / "leanimport" / "mapping" / "mathlib-v4.33.1.json",
    )
    parser.add_argument("--mathlib", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--lake", default=os.environ.get("LEANIMPORT_LAKE", "lake"))
    parser.add_argument("--translations", type=Path)
    parser.add_argument("--additional-k0-system", action="append", default=[])
    args = parser.parse_args(argv)

    report = (build(args.db, args.mapping, args.out, additional_k0_systems=tuple(args.additional_k0_system))
              if args.additional_k0_system else build(args.db, args.mapping, args.out))
    mapping = mapping_module.load(args.mapping)
    statements = None
    spike_source = repository / "scripts" / "leanimport" / STRUCTURE_SPIKE
    spike_copy = args.out / STRUCTURE_SPIKE
    shutil_source = with_axiom_audit(spike_source.read_text(encoding="utf-8")).encode("utf-8")
    spike_copy.write_bytes(shutil_source)
    fixed_sources = {STRUCTURE_SPIKE: hashlib.sha256(shutil_source).hexdigest()}
    checks = (*BASE_CHECKS, STRUCTURE_SPIKE)
    extra_mutations = []
    for artifact, item in getattr(report, "additional_k0", {}).items():
        checks = (*checks, artifact)
        if item["system"] == "MK":
            from scripts.leanimport.mk_checks import build_mutations
            extra_mutations.extend(build_mutations(args.out / artifact, args.out))
            witness_name = "MKNegativeWitnesses.lean"
            witness = with_axiom_audit(Path(__file__).with_name(witness_name).read_text(encoding="utf-8"))
            (args.out / witness_name).write_text(witness, encoding="utf-8", newline="\n")
            fixed_sources[witness_name] = hashlib.sha256(witness.encode()).hexdigest()
            checks = (*checks, witness_name)
    if "IsSetModelSpike" in mapping.imports:
        fixed = with_axiom_audit((repository / "scripts" / "leanimport" / ISSET_SPIKE).read_text(encoding="utf-8"))
        (args.out / ISSET_SPIKE).write_text(fixed, encoding="utf-8", newline="\n")
        fixed_sources[ISSET_SPIKE] = hashlib.sha256(fixed.encode()).hexdigest()
        checks = (ISSET_SPIKE, *checks)
    if args.translations is not None:
        statements = build_statement_checks(
            args.db, args.mapping, mapping, args.translations, args.out
        )
        positive_mutations = tuple(
            str(item["artifact"])
            for item in statements["mutations"]
            if item["expected"] == "pass"
            and str(item["artifact"]).endswith(".lean")
        )
        checks = (
            *checks,
            "KModel.lean",
            "KRoundtrip.lean",
            "KFalseWitnesses.lean",
            *positive_mutations,
        )

    for name in checks:
        source = args.out / name
        if "sorry" in source.read_text(encoding="utf-8"):
            raise SystemExit(f"{name} contains sorry")
    results = []
    for name in checks:
        source = args.out / name
        results.append(
            run_check(
                args.mathlib,
                source,
                args.lake,
                module_root=args.out,
                output_olean=(
                    source.with_suffix(".olean")
                    if name in {ISSET_SPIKE, "KTable.lean", "KType.lean"}
                    else None
                ),
            )
        )
        (args.out / f"{name}.log").write_text(
            results[-1].output, encoding="utf-8", newline="\n"
        )

    mutation_results: list[tuple[dict, CheckResult]] = []
    if statements is not None or extra_mutations:
        for mutation in [*(statements["mutations"] if statements else []), *extra_mutations]:
            artifact = str(mutation["artifact"])
            if mutation["expected"] != "reject" or not artifact.endswith(".lean"):
                continue
            source = args.out / artifact
            result = run_check(
                args.mathlib, source, args.lake, module_root=args.out
            )
            (args.out / f"{artifact}.log").write_text(
                result.output, encoding="utf-8", newline="\n"
            )
            mutation_results.append((mutation, result))

    record = {
        "generated": report.as_dict(),
        "statements": statements,
        "toolchain": {
            "lean": _lean_version(args.mathlib, args.lake),
            "mathlib_path": str(args.mathlib),
            "mathlib_commit": _git_commit(args.mathlib),
            "mapping_library_version": mapping.library_version,
            "mapping_library_commit": mapping.library_commit,
        },
        "fixed_sources": fixed_sources,
        "checks": [
            {
                "name": item.name,
                "passed": item.passed,
                "returncode": item.returncode,
                "seconds": round(item.seconds, 2),
                "errors": item.errors,
                "warnings": item.warnings,
            }
            for item in results
        ],
        "mutation_checks": [
            mutation_check_record(mutation, result)
            for mutation, result in mutation_results
        ],
    }
    (args.out / "checks.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    print(f"mapping {args.mapping.name} sha256 {mapping.content_hash[:16]}")
    print(f"K0: {len(report.k0_axioms)} axioms, K-table: {len(report.table_rows)} rows")
    for artifact, item in report.additional_k0.items():
        print(f"{artifact}: {item['system']}, {len(item['axioms'])} axioms")
    for item in results:
        state = "ok" if item.passed else "FAILED"
        print(
            f"{item.name}: {state} in {item.seconds:.1f}s "
            f"({len(item.errors)} errors, {len(item.warnings)} warnings)"
        )
        for line in item.errors:
            print(f"  {line}")
    for mutation, item in mutation_results:
        outcome = mutation_check_record(mutation, item)
        state = "rejected" if outcome["passed"] else f"UNEXPECTED ({outcome['failure_reason']})"
        print(
            f"{mutation['category']}: {state} by {mutation['expected_check']} "
            f"in {item.seconds:.1f}s"
        )
    mutations_ok = all(item["passed"] for item in record["mutation_checks"])
    return 0 if all(item.passed for item in results) and mutations_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
