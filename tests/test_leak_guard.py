"""Seedless adversarial fixtures: sensitive examples are assembled at runtime."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import leak_guard

ROOT = Path(__file__).resolve().parents[1]


def run(root, terms, *extra):
    return subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/leak_guard.py"),
                           "--root", str(root), "--mode", "fs", "--terms-file", str(terms), *extra],
                          capture_output=True, text=True, encoding="utf-8")


@pytest.fixture
def tree(tmp_path):
    root = tmp_path / "tree"
    root.mkdir()
    terms = tmp_path / "terms.txt"
    terms.write_text("ForbiddenDummy\n秘密語\n", encoding="utf-8")
    return root, terms


def test_clean(tree):
    root, terms = tree
    (root / "readme.txt").write_text("xForbiddenDummy ForbiddenDummy_x\n", encoding="utf-8")
    result = run(root, terms, "--json")
    assert result.returncode == 0
    assert json.loads(result.stdout) == {"findings": [], "count": 0}


@pytest.mark.parametrize("kind", ["missing", "directory", "empty", "comments", "invalid_utf8"])
def test_invalid_terms(tree, kind):
    root, terms = tree
    if kind == "missing":
        terms.unlink()
    elif kind == "directory":
        terms.unlink()
        terms.mkdir()
    else:
        terms.write_bytes({"empty": b"", "comments": b" # comment\n\n", "invalid_utf8": b"\xff"}[kind])
    assert run(root, terms).returncode == 2


def test_unreadable_terms(tree, monkeypatch, capsys):
    root, terms = tree
    monkeypatch.setattr(sys, "argv", ["guard", "--root", str(root), "--terms-file", str(terms)])
    def denied(*args, **kwargs):
        raise PermissionError
    monkeypatch.setattr(Path, "read_text", denied)
    assert leak_guard.main() == 2
    assert "required" in capsys.readouterr().out


@pytest.mark.parametrize("path,text,rule", [
    ("a.txt", "AK" + "IA" + "A" * 16, "aws_key"),
    ("a.txt", "gh" + "p_" + "a" * 30, "token"),
    ("a.txt", "github_" + "pat_" + "a" * 30, "token"),
    ("a.txt", "xox" + "b-" + "a" * 30, "token"),
    ("a.txt", "s" + "k-" + "a" * 30, "token"),
    ("a.txt", "-----BEGIN " + "PRIVATE KEY-----", "pem"),
    ("a.txt", "-----BEGIN " + "CERTIFICATE-----", "pem"),
    ("a.txt", "https://alice:secret" + "@host.invalid/x", "credential_url"),
    ("a.txt", "postgresql://u:ab/cd" + "@localhost/x", "credential_url"),
    ("a.txt", "POSTGRESQL://u:secret" + "@localhost/x", "credential_url"),
    ("a.txt", "driver://user:pass" + "@localhost/dbname", "credential_url"),
    (".env", "", "env_file"),
    (".env.production", "", "env_file"),
    ("archive/a.txt", "", "forbidden_path"),
    ("release/public/a.txt", "", "forbidden_path"),
    ("work/a.txt", "", "forbidden_path"),
    ("a.dump", "", "forbidden_path"),
    ("a.db", "", "forbidden_path"),
    ("a.sqlite", "", "forbidden_path"),
    ("a.sqlite3", "", "forbidden_path"),
    ("a.sqlite-wal", "", "forbidden_path"),
    ("a.sqlite.bak", "", "forbidden_path"),
    ("a.txt", "dem." + "source." + "module", "retired_prefix"),
    ("a.txt", "alice" + "@mail.test", "email"),
    ("a.txt", "8.8." + "8.8", "ipv4"),
    ("a.txt", "172.30." + "42.2", "ipv4"),
    ("a.txt", "C:" + chr(92) + "Users" + chr(92) + "fixture", "windows_user_path"),
    ("a.txt", "(ForbiddenDummy)", "forbidden_term"),
    ("a.txt", "前秘密語後", "forbidden_term"),
])
def test_mutation_detected(tree, path, text, rule):
    root, terms = tree
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    result = run(root, terms, "--json")
    assert result.returncode == 1
    assert rule in {f["rule"] for f in json.loads(result.stdout)["findings"]}
    if rule == "forbidden_term":
        for term in terms.read_text(encoding="utf-8").splitlines():
            assert term not in result.stdout + result.stderr
        plain = run(root, terms)
        assert text not in plain.stdout + plain.stderr


@pytest.mark.parametrize("path,text", [
    ("a.txt", "a@example.com b@example.net c@example.org d@example.invalid e@users.noreply.github.com"),
    ("a.txt", "192.0.2.1 198.51.100.1 203.0.113.1 127.0.0.1 0.0.0.0"),
    (".env.example", "placeholder"),
    (".github/workflows/tests.yml", "postgresql://postgres:ci-postgres" + "@localhost/postgres"),
    ("a.txt", "postgresql://example:example" + "@example.invalid/postgres"),
])
def test_negative_controls(tree, path, text):
    root, terms = tree
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    assert run(root, terms).returncode == 0


def test_ci_url_scope(tree):
    root, terms = tree
    (root / "a.txt").write_text("postgresql://postgres:ci-postgres" + "@localhost/postgres")
    assert run(root, terms).returncode == 1


def test_symlink_rejected(tree, monkeypatch):
    root, terms = tree
    target = root / "target.txt"
    target.write_text("ok\n", encoding="utf-8")
    link = root / "link.txt"
    try:
        link.symlink_to(target)
    except OSError:
        link.write_text("ok\n", encoding="utf-8")
        orig = Path.is_symlink
        monkeypatch.setattr(Path, "is_symlink", lambda self: self.name == "link.txt" or orig(self))
        findings = leak_guard.scan(root, "fs", ["ForbiddenDummy"])
        assert any(f["path"] == "link.txt" and f["rule"] == "symlink" for f in findings)
        return
    result = run(root, terms, "--json")
    assert result.returncode == 1
    assert any(f["path"] == "link.txt" and f["rule"] == "symlink" for f in json.loads(result.stdout)["findings"])


def test_terms_env_and_required(tree, monkeypatch, capsys):
    root, terms = tree
    monkeypatch.setattr(sys, "argv", ["guard", "--root", str(root), "--mode", "fs"])
    monkeypatch.setenv("DEM_FORBIDDEN_TERMS_FILE", str(terms))
    assert leak_guard.main() == 0
    monkeypatch.delenv("DEM_FORBIDDEN_TERMS_FILE")
    assert leak_guard.main() == 2


def test_repository_self_check(tmp_path):
    terms = tmp_path / "dummy.txt"
    terms.write_text("__dummy_never_present_" + "term_xyz__\n", encoding="utf-8")
    result = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/leak_guard.py"),
                             "--root", str(ROOT), "--terms-file", str(terms)],
                            capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stdout + result.stderr
