"""Fail-closed, dependency-free public repository leak checks.

Findings contain locations and rule names only; scanned content is never printed.
"""
from __future__ import annotations

import argparse
import fnmatch
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = {
    "pem": re.compile(r"-----BEGIN (?:[A-Z ]*PRIVATE KEY|CERTIFICATE)-----"),
    "aws_key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|sk-[A-Za-z0-9_-]{20,})\b"),
    "windows_user_path": re.compile(r"[A-Za-z]:[\\/]Users[\\/]", re.I),
}
URL = re.compile(r'''[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s@]+@[^\s"'<>]+''', re.I)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
RESERVED_NETS = tuple(ipaddress.ip_network(n) for n in (
    "127.0.0.0/8", "0.0.0.0/32", "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24"))
# Exact existing Docker proxy addresses; restricted to their deployment and tests.
DOCKER_PATHS = {"deploy/beta/compose.yml", "deploy/beta/api.Dockerfile",
                "docs/design/ops/anonymous-beta-operations.md", "tests/test_beta_auto_deploy.py"}
DOCKER_IPS = {"172.30." + "42.0", "172.30." + "42.2", "172.30." + "42.3"}
# Existing non-secret configuration templates and disposable image-build login.
EXAMPLE_URLS = {
    "alembic.ini": {"driver://user:pass" + "@localhost/dbname"},
    "docker-compose.yml": {"postgresql+psycopg://${POSTGRES_USER}:${POSTGRES_PASSWORD}" + "@db:5432/${POSTGRES_DB}"},
    ".github/workflows/docker-image.yml": {"postgresql+psycopg://dem:dem" + "@127.0.0.1:5432/dem_ci"},
}
CI_PASSWORDS = {"long-tests-ci-postgres", "long-tests-ci-dem-dev", "backtest-ci-postgres", "ci-postgres", "ci-dem-dev"}


def reserved_domain(host: str) -> bool:
    host = host.lower().rstrip(".")
    return host in {"example.com", "example.net", "example.org", "example", "invalid"} or host.endswith((".example", ".invalid", ".example.com", ".example.net", ".example.org"))


def allowed_url(value: str, path: str) -> bool:
    if value in EXAMPLE_URLS.get(path, set()):
        return True
    from urllib.parse import urlsplit
    try:
        url = urlsplit(value)
        user, password, host = url.username or "", url.password or "", url.hostname or ""
    except ValueError:
        return False
    docs_host = reserved_domain(host)
    try:
        docs_host |= any(ipaddress.ip_address(host) in n for n in RESERVED_NETS[2:])
    except ValueError:
        pass
    if user in {"example", "user", "username"} and password in {"example", "pass", "password"} and docs_host:
        return True
    return (Path(path).parent.as_posix() == ".github/workflows" and path.endswith(".yml")
            and url.scheme in {"postgresql", "postgresql+psycopg"} and user in {"postgres", "dem_dev"}
            and password in CI_PASSWORDS and host in {"localhost", "127.0.0.1"})


def scan(root: Path, mode: str, terms: list[str]) -> list[dict]:
    if mode == "git":
        names = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]).decode("utf-8").split("\0")
        paths = [root / n for n in sorted(set(names)) if n]
    else:
        paths = sorted(p for p in root.rglob("*") if ".git" not in p.relative_to(root).parts and not p.is_dir())
    term_patterns = [re.compile(r"(?<![A-Za-z0-9_])" + re.escape(t) + r"(?![A-Za-z0-9_])") if t.isascii() else re.compile(re.escape(t)) for t in terms]
    findings = []
    for file in paths:
        path = file.relative_to(root).as_posix()
        def add(line, rule):
            findings.append(dict(path=path, line=line, rule=rule))
        if path.startswith(("archive/", "release/public/", "work/")) or file.suffix.lower() in {".dump", ".db"} or fnmatch.fnmatch(file.name.lower(), "*.sqlite*"):
            add(0, "forbidden_path")
        if (file.name == ".env" or file.name.startswith(".env.")) and not file.name.endswith(".env.example"):
            add(0, "env_file")
        if file.is_symlink():
            add(0, "symlink")
            continue
        data = file.read_bytes()
        # Binary files still receive path checks. Text is decoded conservatively.
        if b"\0" in data:
            continue
        for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            for rule, pattern in PATTERNS.items():
                if pattern.search(line):
                    add(number, rule)
            if any(p.search(line) for p in term_patterns):
                add(number, "forbidden_term")
            if re.search(r"\bdem\.source\.", line):
                add(number, "retired_prefix")
            if any(not allowed_url(m.group(), path) for m in URL.finditer(line)):
                add(number, "credential_url")
            if any(not (m[1].lower().rstrip(".") in {"example.com", "example.net", "example.org", "users.noreply.github.com"} or m[1].lower().rstrip(".").endswith(".invalid")) for m in EMAIL.finditer(line)):
                add(number, "email")
            for match in IP.finditer(line):
                try:
                    address = ipaddress.IPv4Address(match.group())
                except ValueError:
                    continue
                if not any(address in n for n in RESERVED_NETS) and not (path in DOCKER_PATHS and match.group() in DOCKER_IPS):
                    add(number, "ipv4")
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--mode", choices=("git", "fs"), default="git")
    parser.add_argument("--terms-file", default=os.environ.get("DEM_FORBIDDEN_TERMS_FILE"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if not args.terms_file:
            raise ValueError
        terms = [s.strip() for s in Path(args.terms_file).read_text(encoding="utf-8-sig").splitlines() if s.strip() and not s.lstrip().startswith("#")]
        if not terms:
            raise ValueError
    except (OSError, UnicodeError, ValueError):
        print(json.dumps({"error": "valid non-empty terms file required"}) if args.json else "Error: valid non-empty terms file required")
        return 2
    try:
        findings = scan(args.root.resolve(), args.mode, terms)
    except (OSError, UnicodeError, subprocess.SubprocessError):
        print(json.dumps({"error": "scan failed"}) if args.json else "Error: scan failed")
        return 2
    if args.json:
        print(json.dumps({"findings": findings, "count": len(findings)}, ensure_ascii=True))
    else:
        for finding in findings:
            print("{path}:{line}: {rule}".format(**finding))
        print(f"{len(findings)} findings")
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
