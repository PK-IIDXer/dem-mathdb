"""Offline tests of report intake and dispatch. No production credentials or network."""
import io
import json
import re
import sys

import pytest
import yaml

from scripts import beta_security_audit as audit


CVE = "CVE-2026-12345"
CATALOG = {"catalogVersion": "test", "count": 1, "vulnerabilities": [{"cveID": CVE}]}


def trivy(kind, packages, findings=()):
    return {"SchemaVersion": 2, "Results": [
        {"Type": kind, "Packages": [{"Name": p, "Version": v} for p, v in packages],
         "Vulnerabilities": list(findings)}
    ]}


def lock_data(name):
    text = audit.LOCKS[name].read_text(encoding="utf8")
    if name == "npm":
        return trivy("npm", [(k.split("node_modules/")[-1], v["version"])
                             for k, v in json.loads(text)["packages"].items() if k])
    return trivy("pip", re.findall(r"^([\w.-]+)==(\S+)", text, re.M))


@pytest.mark.parametrize("name", list(audit.LOCKS))
def test_lock_coverage(name):
    data = lock_data(name)
    assert audit.inventory(name, data, set())["packages"] > 0
    data["Results"][0]["Packages"] = [{"Name": "other", "Version": "1"}]
    with pytest.raises(ValueError):
        audit.inventory(name, data, set())


@pytest.mark.parametrize("name,kind,pkg", [
    ("api", "debian", "fastapi"), ("db", "debian", "postgresql-18"),
    ("ubuntu", "ubuntu", "libc6"), ("web", "alpine", "musl"),
])
def test_image_coverage(name, kind, pkg):
    data = trivy(kind, [(pkg, "1")])
    if name == "web":
        with pytest.raises(ValueError):
            audit.inventory(name, data, set())
        data["Results"].extend(trivy("gobinary", [("github.com/caddyserver/caddy/v2", "v2")])["Results"])
    assert audit.inventory(name, data, set())["packages"]
    with pytest.raises(ValueError):
        audit.inventory(name, trivy(kind, []), set())


@pytest.mark.parametrize("level,kev,status", [
    ("LOW", True, "urgent"), ("LOW", False, "review"), ("UNKNOWN", False, "review"),
    ("CRITICAL", False, "urgent"), ("HIGH", False, "urgent"),
])
def test_priorities_and_redaction(level, kev, status):
    finding = dict(VulnerabilityID="GHSA-example", PkgName="fastapi", InstalledVersion="1",
                   Severity=level, References=["https://example.invalid/" + CVE], Description="private")
    target = audit.inventory("api", trivy("debian", [("fastapi", "1")], [finding, finding]),
                             audit.catalog(CATALOG) if kev else set())
    assert "private" not in json.dumps(target)
    report = dict(targets={"api": target}, errors={})
    summary = audit.summarize(report)
    assert summary["status"] == status and summary["kev"] == int(kev)
    assert summary[level.lower()] == 1
    report["errors"]["KEV"] = "TimeoutError"
    assert audit.summarize(report)["status"] == "incomplete"
    assert audit.summarize(report)["kev"] == "unknown"


@pytest.mark.parametrize("scope,broken", [("locks", False), ("full", False), ("full", True)])
def test_dispatch(tmp_path, monkeypatch, scope, broken):
    monkeypatch.setattr(sys, "argv", ["audit", scope, "--output", str(tmp_path)])
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "outputs"))
    monkeypatch.setattr(audit.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(
        json.dumps(dict(CATALOG, count=0) if broken else CATALOG).encode()))
    seen = []

    def collect(name, work, live, kev):
        assert not live
        seen.append(name)
        if broken and name == "api":
            raise RuntimeError("do not expose")
        return {"packages": 10, "findings": []}

    monkeypatch.setattr(audit, "collect", collect)
    assert audit.main() == (2 if broken else 0)
    assert seen == list(audit.LOCKS) + (["api", "web", "db"] if scope == "full" else [])
    result = json.loads((tmp_path / "audit.json").read_text())
    assert set(result["errors"]) == ({"api", "KEV"} if broken else set())
    assert "do not expose" not in json.dumps(result)
    assert "status=" + result["summary"]["status"] in (tmp_path / "outputs").read_text()
    assert "Running images" in (tmp_path / "summary").read_text()


@pytest.mark.parametrize("empty", [{}, {"Version": ""}])
def test_go_main_without_version_keeps_caddy_findings(empty):
    report = trivy("alpine", [("musl", "1")])
    module = "github.com/caddyserver/caddy/v2"
    finding = dict(VulnerabilityID=CVE, PkgName=module, InstalledVersion="v2.11.7",
                   Severity="CRITICAL", FixedVersion="v2.11.9")
    go = trivy("gobinary", [(module, "v2.11.7")], [finding])["Results"][0]
    go["Packages"].insert(0, dict(Name="local-build", Relationship="root", **empty))
    report["Results"].append(go)
    web = audit.inventory("web", report, set())
    assert web["packages"] == 2 and web["unversioned_go_roots"] == 1
    result = dict(targets={"web": web}, errors={}, scope="full")
    result["summary"] = audit.summarize(result)
    assert result["summary"]["status"] == "urgent"
    assert CVE in audit.markdown(result) and "v2.11.9" in audit.markdown(result)
    go["Packages"][0]["Relationship"] = "direct"
    with pytest.raises((KeyError, ValueError)):
        audit.inventory("web", report, set())
    go["Packages"] = [dict(Name=module, Relationship="root")]
    with pytest.raises(ValueError, match="Caddy"):
        audit.inventory("web", report, set())


def test_missing_key_diagnostics(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["audit", "locks", "--output", str(tmp_path)])
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(audit.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(json.dumps(CATALOG).encode()))

    def missing(name, *args):
        raise KeyError("Version" if name == "python" else "private")

    monkeypatch.setattr(audit, "collect", missing)
    assert audit.main() == 2
    data = (tmp_path / "audit.json").read_text()
    assert "Missing field Version" in data and "private" not in data
    assert "@" not in audit.display("@user|\n`[x](url)")


def test_live_inventory_and_replacement(monkeypatch):
    from types import SimpleNamespace
    image = "sha256:" + "a" * 64
    calls = []

    def run(*args):
        calls.append(args)
        return image if args[0] == "docker" else "{}"

    monkeypatch.setattr(audit, "run", run)
    monkeypatch.setattr(audit.subprocess, "run", lambda *a, **kw: SimpleNamespace(stderr="12;3"))
    assert audit.running_image("db") == image
    audit.scan("image", image, live=True)
    assert calls[0][-1] == "dem-beta-db-1"
    assert "--offline-scan" in calls[1] and "--disable-telemetry" in calls[1]
    assert calls[1][-1] == image and "docker" in calls[1]
    report = dict(errors={}, targets={"api": {"image": image}, "db": {"image": "changed"}})
    audit.check_live(report)
    assert report["updates"] == {"pending": 12, "security": 3}
    assert set(report["errors"]) == {"db"}
    monkeypatch.setattr(audit, "run", lambda *args: "")
    monkeypatch.setattr(audit.subprocess, "run", lambda *a, **kw: SimpleNamespace(stderr="3;12"))
    audit.check_live(report)
    assert set(report["errors"]) == {"api", "db", "apt-check"}


def test_live_dispatch_is_opt_in(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["audit", "live", "--output", str(tmp_path)])
    monkeypatch.setattr(audit.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(json.dumps(CATALOG).encode()))
    monkeypatch.setattr(audit, "running_image", lambda name: name)
    monkeypatch.setattr(audit, "host_updates", lambda: dict(pending=12, security=2))
    monkeypatch.setattr(audit, "collect", lambda name, *a: dict(
        packages=10, findings=[], image=name, reboot_required=True))
    assert audit.main() == 0
    assert not (tmp_path / "summary.json").exists()
    sys.argv.append("--publish-live")
    assert audit.main() == 0
    brief = json.loads((tmp_path / "summary.json").read_text())
    assert brief["reboot"] and brief["security"] == 2 and brief["delta"] is None
    assert set(json.loads((tmp_path / "audit.json").read_text())["targets"]) == {"api", "web", "db", "ubuntu"}
    sys.argv[1] = "full"
    with pytest.raises(SystemExit):
        audit.main()


def test_live_reference_uses_exact_image_and_package_versions():
    def report(version, digest):
        target = dict(image="sha256:" + digest * 64,
                      findings=[dict(id=CVE, package="example", installed=version)])
        return dict(targets=dict(api=target, web=target, db=target), summary=dict(status="urgent"),
                    scope="full", errors={})

    live = report("2", "a")
    live["scope"] = "live"
    live["targets"]["ubuntu"] = {}
    full = report("1", "b")
    full["targets"]["web"] = live["targets"]["web"]
    result = audit.compare_images(live, full)
    assert set(result) == {"web", "api", "db"}
    assert result["api"] == dict(same_image=False, common=0, live_only=1, full_only=1)
    assert result["web"] == dict(same_image=True, common=1, live_only=0, full_only=0)
    full["errors"]["web"] = "failed"
    with pytest.raises(ValueError):
        audit.compare_images(live, full)


def test_live_timer_is_separate_from_reset():
    folder = audit.ROOT / "deploy/beta/security-audit"
    service = (folder / "dem-beta-security-audit.service").read_text()
    timer = (folder / "dem-beta-security-audit.timer").read_text()
    assert "Fri *-*-* 10:15:00 Asia/Tokyo" in timer and "Persistent=false" in timer
    assert "flock -n operation.lock" in service and "--publish-live" in service
    assert "EnvironmentFile=" not in service and "WEBHOOK" not in service
    assert "MemoryMax=512M" in service and "UMask=0077" in service


def kernel_report(abi, reboot):
    def finding(pkg, ident, fixed=""):
        return dict(id=ident, package=pkg, installed="1", fixed=fixed, severity="CRITICAL", kev=[])

    findings = [finding("linux-aws-7.0-headers-7.0.0-1017", CVE, "7.0.0-1021.22~24.04.1"),
                finding("linux-modules-7.0.0-1017-aws", CVE, "7.0.0-1021.22~24.04.1"),
                finding("linux-tools-common", CVE),
                finding("linux-headers-7.0.0-1021-aws", "CVE-2026-99999"),
                finding("linux-tools-7.0.0-1017-aws", "CVE-2026-99999")]
    ubuntu = dict(kernel=f"7.0.0-{abi}-aws", reboot_required=reboot, packages=5, findings=findings,
                  installed_images={"7.0.0-1021-aws": "7.0.0-1021.22~24.04.1"})
    return dict(scope="live", errors={}, targets=dict(ubuntu=ubuntu))


def test_reboot_reclassifies_without_suppressing_raw_findings():
    old = kernel_report(1017, True)
    new = kernel_report(1021, False)
    assert audit.summarize(old) == audit.summarize(new)
    assert audit.summarize(new)["critical"] == 5
    assert audit.summarize(new)["unique_critical"] == 2
    assert audit.summarize(new)["status"] == "urgent"
    assert audit.triage(old)["reboot_candidates"] == 1
    assert audit.triage(new)["reboot_candidates"] == 0
    groups = audit.triage(new)["kernel"]
    assert [groups[k]["critical"] for k in ("running", "other", "shared")] == [1, 2, 1]
    assert audit.triage(new)["fixes"] == dict(all=0, some=1, unknown=1)
    assert audit.changes(old, new)["running"] == dict(added=0, removed=1)
    assert audit.changes(old, new)["ids"] == dict(added=0, removed=0)
    old["errors"]["web"] = "error"
    assert audit.changes(old, new) is None


def test_installed_image_evidence_is_required():
    status = ("Package: linux-image-7.0.0-1021-aws\nStatus: install ok installed\nVersion: 7.0.0-1021.22~24.04.1\n")
    report = kernel_report(1017, True)
    host = report["targets"]["ubuntu"]
    assert audit.installed_images(status) == host.pop("installed_images")
    assert audit.triage(report)["reboot_candidates"] is None
    for bad in (status.replace("install ok installed", "deinstall ok config-files"),
                status.replace("-aws", "-generic"), status.replace(".22~", ".21~"),
                status.replace("linux-image-", "linux-headers-"),
                status.replace("1021-aws", "1016-aws")):
        host["installed_images"] = audit.installed_images(bad)
        assert audit.triage(report)["reboot_candidates"] == 0
    assert audit.kernel_group("linux-modules-7.0.0-10170-aws", "7.0.0-1017-aws") == "other"
    assert audit.kernel_group("linux-headers-7.0.0-1017-aws", "") == "unknown"


def test_distinct_ranking_and_kev_preview():
    report = kernel_report(1021, False)
    first = report["targets"]["ubuntu"]["findings"][0]
    report["targets"]["api"] = dict(packages=1, findings=[
        dict(first, severity="HIGH"), dict(first, id="GHSA-example", severity="LOW", kev=[CVE])])
    triage = audit.triage(report)
    assert triage["unique"]["high"] == 0 and triage["targets"]["api"]["high"] == 1
    assert triage["unique"]["total"] == 3
    assert audit.highlighted(report)[0][1]["id"] == "GHSA-example"
    assert len(audit.highlighted(report)) == 3


def test_read_only_replay(tmp_path, monkeypatch, capsys):
    old, new = tmp_path / "old.json", tmp_path / "new.json"
    old.write_text(json.dumps(kernel_report(1017, True)))
    new.write_text(json.dumps(kernel_report(1021, False)))
    original = new.read_bytes()
    monkeypatch.setattr(sys, "argv", ["audit", "live", "--replay-live", str(new), "--previous-live", str(old)])
    monkeypatch.setattr(audit.urllib.request, "urlopen", lambda *a, **k: pytest.fail("No network"))
    assert audit.main() == 0
    text = capsys.readouterr().out
    assert "Priority running: +0 / -1" in text and CVE not in text
    assert new.read_bytes() == original
    sys.argv.append("--publish-live")
    with pytest.raises(SystemExit):
        audit.main()


def test_workflow_boundary():
    workflow = yaml.safe_load((audit.ROOT / ".github/workflows/security-audit.yml").read_text(encoding="utf8"))
    triggers = workflow.get("on", workflow.get(True))
    assert set(triggers) == {"schedule", "workflow_dispatch"}
    assert {"cron": "15 0 * * 5"} in triggers["schedule"]
    assert workflow["permissions"] == {"contents": "read"}
    jobs = workflow["jobs"]
    assert "secrets." not in str(jobs["audit"])
    assert "checkout" not in str(jobs["notify"])
    assert jobs["notify"]["permissions"] == {}
    for job in jobs.values():
        assert "refs/heads/main" in job["if"]
        for step in job["steps"]:
            if "uses" in step:
                assert re.fullmatch(r"actions/[\w-]+@[a-f0-9]{40}", step["uses"])
