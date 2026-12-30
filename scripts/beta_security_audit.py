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


def scan(kind, target):
    args = ["trivy", kind, "--quiet", "--scanners", "vuln", "--format", "json",
            "--list-all-pkgs", "--timeout", "10m", "--ignorefile", os.devnull]
    if kind == "fs":
        args += ["--include-dev-deps"]
    if kind == "image":
        args += ["--image-src", "docker"]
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
        result = inventory(name, scan("rootfs", work), kev)
        result.update(kernel=os.uname().release, reboot_required=Path("/run/reboot-required").exists())
        return result
    if live:
        image = run("docker", "inspect", "--type", "container", "--format",
                    "{{if .State.Running}}{{.Image}}{{end}}", "dem-beta-" + name + "-1")
    else:
        image = candidate(name)
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
        raise ValueError("No image ID")
    return dict(inventory(name, scan("image", image), kev), image=image)


def summarize(report):
    rows = [row for target in report["targets"].values() for row in target["findings"]]
    counts = Counter(row["severity"] for row in rows)
    hits = {cve for row in rows for cve in row["kev"] or []}
    urgent = bool(hits or counts["CRITICAL"] or counts["HIGH"])
    status = "incomplete" if report["errors"] else "urgent" if urgent else "review" if rows else "clear"
    return dict(status=status, **{level.lower(): counts[level] for level in LEVELS},
                kev=len(hits) if "KEV" not in report["errors"] else "unknown")


def display(value):
    # Scanner values are untrusted. Only render bounded, single-line code spans.
    return "`" + re.sub(r"[^A-Za-z0-9._+:/,~ -]", "?", value[:120]) + "`"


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
    priority = [(name, row) for name, result in report["targets"].items()
                for row in result["findings"] if row["severity"] == "CRITICAL" or row["kev"]]
    if priority:
        lines += ["", "### Critical / KEV (first 25)", "",
                  "| Target | ID | Package | Installed | Fix | KEV |",
                  "|---|---|---|---|---|---|"]
        for name, row in priority[:25]:
            kev = "unknown" if row["kev"] is None else ", ".join(row["kev"]) or "-"
            values = [name, row["id"], row["package"], row["installed"], row["fixed"] or "-", kev]
            lines.append("| " + " | ".join(map(display, values)) + " |")
    if report["scope"] != "live":
        lines += ["", "Repository inputs only. Running images and host OS were not inspected."]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope", choices=["locks", "full", "live"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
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
    summary = report["summary"] = summarize(report)
    (args.output / "audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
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
