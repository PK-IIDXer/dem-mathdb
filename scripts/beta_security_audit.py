"""Read-only beta vulnerability inventory. Never publish raw scanner output."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BETA = ROOT / "deploy/beta"
LOCKS = {
    "python": BETA / "requirements.lock",
    "test-tools": ROOT / "requirements-test.lock",
    "npm": ROOT / "frontend/package-lock.json",
}
KEV_URL = "https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json"
LEVELS = ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN")


def run(*args):
    return subprocess.check_output(args, text=True, timeout=900).strip()


def catalog(data):
    items = data["vulnerabilities"]
    ids = {item["cveID"] for item in items}
    if (not ids or len(ids) != data["count"]
            or not all(re.fullmatch(r"CVE-\d{4}-\d{4,}", i) for i in ids)):
        raise ValueError("Invalid KEV inventory")
    return ids


def scan(kind, target, *, live=False):
    args = ["trivy", kind, "--quiet", "--scanners", "vuln", "--format", "json",
            "--list-all-pkgs", "--timeout", "10m", "--ignorefile", os.devnull]
    if kind == "fs":
        args += ["--include-dev-deps"]
    if kind == "image":
        args += ["--image-src", "docker"]
    if live:
        args += ["--parallel", "1", "--disable-telemetry", "--offline-scan"]
    return json.loads(run(*args, str(target)))


def normalize(s):
    return re.sub(r"[-_.]+", "-", s.lower())


def inventory(name, report, kev):
    """Require evidence the intended package ecosystem was actually scanned."""
    if report["SchemaVersion"] != 2:
        raise ValueError("Unsupported scanner schema")
    packages = set()
    go_modules = set()
    unversioned_roots = 0
    types = set()
    rows = {}
    for result in report["Results"]:
        if result.get("Packages"):
            types.add(result["Type"])
        for package in result.get("Packages") or []:
            pkg = package["Name"]
            if not isinstance(pkg, str) or not pkg:
                raise ValueError("Invalid package name")
            # Trivy omits empty versions for locally built Go main modules.
            # Count these separately. They cannot prove Caddy coverage.
            kind = result["Type"]
            if (kind == "gobinary" and package.get("Relationship") == "root"
                    and package.get("Version", "") == ""):
                unversioned_roots += 1
                continue
            version = package["Version"]
            if not isinstance(version, str) or not version.strip():
                raise ValueError("Invalid package version")
            if kind == "gobinary":
                go_modules.add(pkg)
            packages.add((pkg, version))
        for v in result.get("Vulnerabilities") or []:
            ident, pkg, version = v["VulnerabilityID"], v["PkgName"], v["InstalledVersion"]
            level = v.get("Severity") or "UNKNOWN"
            if level not in LEVELS or not all(isinstance(x, str) and x for x in (ident, pkg, version)):
                raise ValueError("Invalid finding")
            aliases = {ident} if ident.startswith("CVE-") else set(re.findall(
                r"CVE-\d{4}-\d{4,}", " ".join(v.get("References") or [])))
            rows[ident, pkg, version] = dict(id=ident, package=pkg, installed=version,
                                            fixed=v.get("FixedVersion") or "", severity=level,
                                            kev=sorted(aliases & kev) if kev is not None else None)
    names = {p.lower() for p, _ in packages}
    if not packages:
        raise ValueError("Empty inventory")
    if name in LOCKS:
        if name == "npm":
            lock = json.loads(LOCKS[name].read_text(encoding="utf8"))["packages"]
            direct = set(lock[""].get("dependencies", {})) | set(lock[""].get("devDependencies", {}))
            if "npm" not in types or not direct or any(
                (pkg, lock["node_modules/" + pkg]["version"]) not in packages for pkg in direct
            ):
                raise ValueError("Incomplete npm inventory")
        else:
            pins = re.findall(r"^([\w.-]+)==(\S+)", LOCKS[name].read_text(encoding="utf8"), re.M)
            actual = {(normalize(p), v) for p, v in packages}
            if not pins or any((normalize(p), v) not in actual for p, v in pins):
                raise ValueError("Incomplete Python inventory")
    elif name == "web":
        if "alpine" not in types or "github.com/caddyserver/caddy/v2" not in go_modules:
            raise ValueError("Missing Caddy inventory")
    elif name == "api":
        if "debian" not in types or "fastapi" not in names:
            raise ValueError("Missing API inventory")
    elif name == "db":
        if "debian" not in types or not any(p.startswith("postgresql-") for p in names):
            raise ValueError("Missing PostgreSQL inventory")
    elif name == "ubuntu" and ("ubuntu" not in types or "libc6" not in names):
        raise ValueError("Missing Ubuntu inventory")
    return {"packages": len(packages), "unversioned_go_roots": unversioned_roots,
            "findings": list(rows.values())}


def candidate(name):
    if name == "db":
        images = re.findall(r"^\s*image:\s*(postgres:[\w.-]+)\s*$",
                            (BETA / "compose.yml").read_text(encoding="utf8"), re.M)
        image, = images
        run("docker", "pull", image)
    else:
        image = "dem-audit-" + name
        run("docker", "build", "--pull", "-q", "-f", BETA / (name + ".Dockerfile"),
            "-t", image, ROOT)
    return run("docker", "image", "inspect", "--format", "{{.Id}}", image)


def running_image(name):
    image = run("docker", "inspect", "--type", "container", "--format",
                "{{if .State.Running}}{{.Image}}{{end}}", "dem-beta-" + name + "-1")
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
        raise ValueError("No running image")
    return image


def host_updates():
    # apt-check reads the local package lists. It prints total;security on stderr.
    result = subprocess.run(["/usr/lib/update-notifier/apt-check"], capture_output=True,
                            text=True, timeout=90, check=True)
    match = re.fullmatch(r"(\d+);(\d+)", result.stderr.strip())
    if not match or int(match[2]) > int(match[1]):
        raise ValueError("Invalid apt-check result")
    return dict(pending=int(match[1]), security=int(match[2]))


def collect(name, work, live, kev):
    if name in LOCKS:
        filename = "package-lock.json" if name == "npm" else "requirements.txt"
        shutil.copyfile(LOCKS[name], work / filename)
        if name == "npm":
            shutil.copyfile(ROOT / "frontend/package.json", work / "package.json")
        return inventory(name, scan("fs", work), kev)
    if name == "ubuntu":
        for path in ("etc/os-release", "var/lib/dpkg/status"):
            (work / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile("/" + path, work / path)
        result = inventory(name, scan("rootfs", work, live=True), kev)
        result.update(kernel=os.uname().release, reboot_required=Path("/run/reboot-required").exists(),
                      installed_images=installed_images((work / "var/lib/dpkg/status").read_text(encoding="utf8")))
        return result
    image = running_image(name) if live else candidate(name)
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
        raise ValueError("No image ID")
    return dict(inventory(name, scan("image", image, live=live), kev), image=image)


def check_live(report):
    """Keep partial results, but never label a changed deployment complete."""
    try:
        report["updates"] = host_updates()
    except Exception as exc:
        report["errors"]["apt-check"] = type(exc).__name__
    for name in ("api", "web", "db"):
        if name in report["targets"]:
            try:
                if running_image(name) != report["targets"][name]["image"]:
                    report["errors"][name] = "Image changed during scan"
            except Exception as exc:
                report["errors"][name] = type(exc).__name__


def write_report(path, report):
    # The notification timer must see either the previous or the complete new run.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


RELEASE = re.compile(r"(\d+\.\d+\.\d+)-(\d+)-([a-z0-9][a-z0-9-]*)")
KERNEL_PACKAGE = re.compile(
    r"linux-(?:image(?:-unsigned)?|modules(?:-extra)?|headers|tools|cloud-tools)-"
    r"(\d+\.\d+\.\d+-\d+-[a-z0-9][a-z0-9-]*)")
AWS_PACKAGE = re.compile(r"linux-aws-(?:\d+\.\d+-)?(?:headers|tools)-(\d+\.\d+\.\d+-\d+)")


def installed_images(status):
    images = {}
    for stanza in status.split("\n\n"):
        if not stanza.startswith("Package: linux-image-"):
            continue
        fields = dict(line.split(": ", 1) for line in stanza.splitlines()
                      if line.startswith(("Package: ", "Status: ", "Version: ")))
        release = fields["Package"].removeprefix("linux-image-")
        if (RELEASE.fullmatch(release) and fields.get("Status") == "install ok installed"
                and fields.get("Version")):
            images[release] = fields["Version"]
    return images


def kernel_group(pkg, running):
    match = KERNEL_PACKAGE.fullmatch(pkg)
    aws = AWS_PACKAGE.fullmatch(pkg)
    if match or aws:
        if not RELEASE.fullmatch(running):
            return "unknown"
        release = match[1] if match else aws[1] + "-aws"
        return "running" if release == running else "other"
    if pkg in {"linux-tools-common", "linux-cloud-tools-common", "linux-libc-dev"}:
        return "shared"
    return "unknown" if pkg.startswith("linux-") else "userspace"


def staged_fixes(host):
    """Only count exact fixed builds of a newer ABI on the same kernel line."""
    running = RELEASE.fullmatch(host.get("kernel", ""))
    if not running or host.get("reboot_required") is not True:
        return set()
    versions = set()
    for release, version in host.get("installed_images", {}).items():
        candidate = RELEASE.fullmatch(release)
        if (candidate and candidate[1] == running[1] and candidate[3] == running[3]
                and int(candidate[2]) > int(running[2])):
            versions.add(version)
    return versions


def priority(row):
    return row["severity"] in {"HIGH", "CRITICAL"} or bool(row["kev"])


def distinct(rows):
    """One scanner ID per scope, at its highest reported severity."""
    highest = {}
    for row in rows:
        ident = row["id"]
        rank = LEVELS.index(row["severity"])
        highest[ident] = min(rank, highest.get(ident, rank))
    counts = Counter(highest.values())
    return dict(total=len(highest), **{level.lower(): counts[i] for i, level in enumerate(LEVELS)})


def triage(report):
    targets = report["targets"]
    host = targets.get("ubuntu", {})
    groups = {key: [] for key in ("running", "other", "shared", "unknown", "userspace")}
    staged = staged_fixes(host)
    waiting = set()
    for row in host.get("findings", []):
        group = kernel_group(row["package"], host.get("kernel", ""))
        groups[group].append(row)
        if group == "running" and priority(row) and row.get("fixed") in staged:
            waiting.add(row["id"])
    fixes = {}
    for target in targets.values():
        for row in target["findings"]:
            if priority(row):
                fixes.setdefault(row["id"], set()).add(bool((row.get("fixed") or "").strip()))
    coverage = Counter("some" if len(v) == 2 else "all" if True in v else "unknown"
                       for v in fixes.values())
    can_check = host and (host.get("reboot_required") is False or (
        host.get("reboot_required") is True and "installed_images" in host
        and RELEASE.fullmatch(host.get("kernel", ""))))
    return dict(unique=distinct(r for t in targets.values() for r in t["findings"]),
                targets={name: distinct(t["findings"]) for name, t in targets.items()},
                kernel={key: distinct(rows) for key, rows in groups.items()} if host else {},
                fixes={k: coverage[k] for k in ("all", "some", "unknown")},
                reboot_candidates=len(waiting) if can_check else None)


def active_ids(report):
    host = report["targets"].get("ubuntu", {})
    if not RELEASE.fullmatch(host.get("kernel", "")):
        return None
    return {r["id"] for r in host["findings"]
            if priority(r) and kernel_group(r["package"], host["kernel"]) == "running"}


def changes(previous, report):
    if previous["scope"] != "live" or previous["errors"] or report["errors"]:
        return None
    def delta(before, after):
        return dict(added=len(after - before), removed=len(before - after))
    before, after = priorities(previous), priorities(report)
    result = delta(before, after)
    result["ids"] = delta({r[2] for r in before}, {r[2] for r in after})
    old, new = active_ids(previous), active_ids(report)
    if old is not None and new is not None:
        result["running"] = delta(old, new)
    return result


def priorities(report):
    # Updating a package without fixing the same advisory is not a new alert.
    return {(name, row["package"], row["id"], row["severity"], tuple(row["kev"] or []))
            for name, target in report["targets"].items() for row in target["findings"]
            if priority(row)}


def compare_images(live, reference):
    """Compare only like targets. No host details or reference strings go to Slack."""
    if (reference.get("scope") != "full" or reference.get("errors") != {}
            or reference["summary"]["status"] not in {"clear", "review", "urgent"}):
        raise ValueError("Expected a complete full audit")
    comparison = {}
    for name in ("api", "web", "db"):
        candidate = reference["targets"][name]
        actual = live["targets"][name]
        for target in (candidate, actual):
            if not re.fullmatch(r"sha256:[a-f0-9]{64}", target["image"]):
                raise ValueError("Invalid comparison image")
        deployed, built = [
            {(r["id"], r["package"], r["installed"]) for r in t["findings"]}
            for t in (actual, candidate)
        ]
        comparison[name] = dict(same_image=actual["image"] == candidate["image"],
                                common=len(deployed & built), live_only=len(deployed - built),
                                full_only=len(built - deployed))
    return comparison


def publish_live(output, report):
    # Only a complete live scan can serve as the next comparison baseline.
    baseline = output / "last-complete.json"
    delta = None
    if not report["errors"] and baseline.exists():
        previous = json.loads(baseline.read_text(encoding="utf8"))
        if previous["scope"] != "live" or previous["errors"]:
            raise ValueError("Invalid comparison baseline")
        delta = changes(previous, report)
    analysis = report.get("triage") or triage(report)
    report["delta"] = delta
    write_report(output / "audit.json", report)
    brief = dict(time=report["time"], summary=report["summary"], errors=len(report["errors"]),
                 security=report.get("updates", {}).get("security"), delta=delta,
                 reboot=report["targets"].get("ubuntu", {}).get("reboot_required"),
                 triage={**analysis, "targets": {k: analysis["targets"][k]
                         for k in ("ubuntu", "api", "web", "db") if k in analysis["targets"]}})
    write_report(output / "summary.json", brief)
    if not report["errors"]:
        write_report(baseline, report)


def summarize(report):
    rows = [row for target in report["targets"].values() for row in target["findings"]]
    counts = Counter(row["severity"] for row in rows)
    hits = {cve for row in rows for cve in row["kev"] or []}
    urgent = bool(hits or counts["CRITICAL"] or counts["HIGH"])
    maintenance = (report.get("updates", {}).get("security")
                   or report["targets"].get("ubuntu", {}).get("reboot_required"))
    status = "incomplete" if report["errors"] else "urgent" if urgent else "review" if rows or maintenance else "clear"
    unique = distinct(rows)
    return dict(status=status, **{level.lower(): counts[level] for level in LEVELS},
                unique_critical=unique["critical"], unique_high=unique["high"],
                kev=len(hits) if "KEV" not in report["errors"] else "unknown")


def display(value):
    # Scanner values are untrusted. Only render bounded, single-line code spans.
    return "`" + re.sub(r"[^A-Za-z0-9._+:/,~ -]", "?", value[:120]) + "`"


def triage_lines(analysis, delta=None):
    counts = analysis["unique"]
    fixes = analysis["fixes"]
    lines = ["### Distinct advisory IDs (highest severity per scope)",
             f"Critical {counts['critical']} / High {counts['high']} / all {counts['total']}",
             "", "| Scope | Critical | High | All |", "|---|---:|---:|---:|"]
    for name, values in list(analysis["targets"].items()) + list(analysis["kernel"].items()):
        lines.append(f"| {name} | {values['critical']} | {values['high']} | {values['total']} |")
    lines += ["", "Priority IDs with a listed fix across affected priority rows: "
              f"all {fixes['all']}, some {fixes['some']}, unknown {fixes['unknown']}."]
    if analysis["kernel"]:
        candidates = analysis["reboot_candidates"]
        lines += ["", "Ubuntu groups overlap by ID. Running means ABI match, not verified exposure.",
                  f"Priority IDs with an installed reboot candidate: {candidates if candidates is not None else 'unknown'}."]
    if delta:
        for k in ("ids", "running"):
            if k in delta:
                lines.append(f"Priority {k}: +{delta[k]['added']} / -{delta[k]['removed']}")
    return lines


def highlighted(report):
    # Show one representative per target and ID. Never let old kernel headers
    # crowd out KEV matches or the deployed application in a bounded preview.
    def order(item):
        name, row = item
        group = kernel_group(row["package"], report["targets"][name].get("kernel", "")) if name == "ubuntu" else ""
        return (not row["kev"], group in ("shared", "other"), not row.get("fixed"),
                name == "ubuntu", name, row["id"], row["package"])
    rows = [(name, r) for name, t in report["targets"].items() for r in t["findings"]
            if r["severity"] == "CRITICAL" or r["kev"]]
    representatives = {}
    for name, row in sorted(rows, key=order):
        representatives.setdefault((name, row["id"]), (name, row))
    return list(representatives.values())


def markdown(report):
    summary = report["summary"]
    lines = ["## DEM beta security audit · " + report["scope"],
             " ".join(f"{k}={v}" for k, v in summary.items()), "",
             "Counts are per target. KEV counts distinct CVEs. See audit.json for fixes.",
             "", "| Target | Packages | Findings |", "|---|---:|---:|"]
    for name, result in report["targets"].items():
        lines.append(f"| {name} | {result['packages']} | {len(result['findings'])} |")
    for name, error in report["errors"].items():
        lines.append(f"| {name} | incomplete | {error} |")
    for name, result in report["targets"].items():
        if result.get("unversioned_go_roots"):
            lines.append(f"\n{name}: unversioned Go roots excluded from package counts: "
                         f"{result['unversioned_go_roots']}.")
    lines += [""] + triage_lines(report.get("triage") or triage(report), report.get("delta"))
    examples = highlighted(report)
    if examples:
        lines += ["", "### Critical / KEV (one example per target and ID, first 25)", "",
                  "| Target | ID | Package | Installed | Fix | KEV |",
                  "|---|---|---|---|---|---|"]
        for name, row in examples[:25]:
            kev = "unknown" if row["kev"] is None else ", ".join(row["kev"]) or "-"
            values = [name, row["id"], row["package"], row["installed"], row["fixed"] or "-", kev]
            lines.append("| " + " | ".join(map(display, values)) + " |")
    if report["scope"] != "live":
        lines += ["", "Repository inputs only. Running images and host OS were not inspected."]
    else:
        host = report["targets"].get("ubuntu", {})
        updates = report.get("updates", {})
        lines += ["", f"Kernel {host.get('kernel', '?')} / reboot required {host.get('reboot_required', '?')}",
                  f"APT pending {updates.get('pending', '?')} / security {updates.get('security', '?')} (local lists)"]
        for name, values in report.get("comparison", {}).items():
            lines.append(f"{name} vs full: " + " ".join(f"{k}={v}" for k, v in values.items()))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope", choices=["locks", "full", "live"])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--replay-live", type=Path, help="Print counts from an existing live report offline")
    parser.add_argument("--previous-live", type=Path, help="Previous complete live report for offline comparison")
    parser.add_argument("--publish-live", action="store_true",
                        help="Queue an aggregate for the existing beta notification service")
    parser.add_argument("--reference-full", type=Path, help="Compare live images to a local full audit JSON")
    args = parser.parse_args()
    if args.replay_live:
        if args.scope != "live" or args.output or args.publish_live or args.reference_full:
            parser.error("Offline replay only accepts live and --previous-live")
        report = json.loads(args.replay_live.read_text(encoding="utf8"))
        if report["scope"] != "live" or not set(report["targets"]) <= {"ubuntu", "api", "web", "db"}:
            parser.error("Expected a live report")
        delta = None
        if args.previous_live:
            previous = json.loads(args.previous_live.read_text(encoding="utf8"))
            delta = changes(previous, report)
            if delta is None:
                parser.error("Comparison requires two complete live reports")
        print("Incomplete audit" if report["errors"] else "Offline replay of live findings")
        print("\n".join(triage_lines(triage(report), delta)))
        return 2 if report["errors"] else 0
    if not args.output or args.previous_live:
        parser.error("Scanning requires --output; --previous-live requires --replay-live")
    if (args.publish_live or args.reference_full) and args.scope != "live":
        parser.error("--publish-live and --reference-full require live")
    if args.reference_full and args.reference_full.resolve() == (args.output / "audit.json").resolve():
        parser.error("Reference would be overwritten")
    args.output.mkdir(mode=0o700, parents=True, exist_ok=True)
    live = args.scope == "live"
    report = dict(scope=args.scope, time=datetime.now(timezone.utc).isoformat(),
                  commit=None if live else os.getenv("GITHUB_SHA"), targets={}, errors={})
    kev = None
    try:
        with urllib.request.urlopen(KEV_URL, timeout=30) as response:
            data = json.load(response)
        kev = catalog(data)
        report["kev_version"] = data["catalogVersion"]
    except Exception as exc:
        report["errors"]["KEV"] = type(exc).__name__
    names = ["ubuntu"] if live else list(LOCKS)
    if args.scope != "locks":
        names.extend(["api", "web", "db"])
    for name in names:
        print("Auditing", name, flush=True)
        try:
            with tempfile.TemporaryDirectory() as work:
                report["targets"][name] = collect(name, Path(work), live, kev)
        except Exception as exc:
            report["errors"][name] = type(exc).__name__
            if isinstance(exc, KeyError) and exc.args and exc.args[0] in (
                "SchemaVersion", "Results", "Type", "Name", "Version", "VulnerabilityID",
                "PkgName", "InstalledVersion", "packages", "version",
            ):
                report["errors"][name] = f"Missing field {exc.args[0]}"
            if type(exc) is ValueError and str(exc).startswith(("Missing ", "Incomplete ", "Empty ")):
                print(str(exc))
    if live:
        check_live(report)
        if args.reference_full:
            try:
                if args.reference_full.stat().st_size > 8 * 1024 * 1024:
                    raise ValueError("Oversized reference")
                reference = json.loads(args.reference_full.read_text(encoding="utf8"))
                report["comparison"] = compare_images(report, reference)
            except Exception as exc:
                report["errors"]["comparison"] = type(exc).__name__
    summary = report["summary"] = summarize(report)
    report["triage"] = triage(report)
    if args.publish_live:
        publish_live(args.output, report)
    else:
        write_report(args.output / "audit.json", report)
    print(markdown(report))
    if not live and os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as stream:
            print(markdown(report), file=stream)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as stream:
            for key, value in summary.items():
                print(f"{key}={value}", file=stream)
    return {"incomplete": 2, "urgent": 1}.get(summary["status"], 0)


if __name__ == "__main__":
    raise SystemExit(main())
