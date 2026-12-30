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
