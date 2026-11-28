"""Static history gates run without a DB; one check uses the final snapshot."""
import json
from pathlib import Path

import pytest

from public_release_ledger import LEGACY_NAMES, NAME, VERSION, check_releases, check_tree, validate_ledger

ROOT = Path(__file__).resolve().parents[1]


def ledger():
    return json.loads((ROOT / "tests/fixtures/published-releases.json").read_text(encoding="utf-8"))


def candidates():
    from public_release_ledger import fixture_releases
    return fixture_releases(lambda path: (ROOT / path).read_text(encoding="utf-8"))[0]


def legacy_name(current):
    return next(name for name, renamed in LEGACY_NAMES.items() if renamed == current)


def test_static_release_versions():
    check_tree(lambda path: (ROOT / path).read_text(encoding="utf-8"))


def test_grammar_matches_importer():
    from scripts.package_import import NAME as importer_name, VERSION as importer_version
    assert NAME.pattern == importer_name.pattern
    assert VERSION.pattern == importer_version.pattern


def test_snapshot_release_versions(all_seeded_session):
    from sqlalchemy import select
    from dem.db.models import Package, PackageRelease
    from dem.services.package import publish_release
    from beta_fixture import base_phase
    from conftest import _PHASES
    assert _PHASES[-1][0] == base_phase()
    session = all_seeded_session
    actual = {f"{session.get(Package, r.package_id).name}@{r.version}":
              publish_release(session, r.id).content_digest
              for r in session.scalars(select(PackageRelease).order_by(PackageRelease.id))}
    assert not check_releases(ledger(), actual)
    assert actual == candidates()


def synthetic():
    return {"schema_version": 2, "tags": ["beta-2026-11.20", "beta-2026-11.21"],
            "releases": {"example.math@2.0.0": {"digests": {"a" * 64: ["beta-2026-11.21"]}}},
            "legacy_releases": {}, "unfixed_releases": {
                "example.retired@0.0.0": {"tags": ["beta-2026-11.20"]}}, "gaps": []}


def _rule_matrix(row):
    history = ledger()
    proposed = candidates()
    if row == 1:
        proposed = {key: digest for key, entry in history["releases"].items()
                    for digest, tags in entry["digests"].items() if "beta-2026-11.22" in tags}
    elif row == 2:
        pass
    elif row == 3:
        tag = "beta-version-ledger-test"
        while tag in history["tags"]:
            tag += "-next"
        history["tags"].append(tag)
        for key, digest in proposed.items():
            tags = history["releases"].setdefault(key, {"digests": {}})["digests"].setdefault(digest, [])
            if tag not in tags:
                tags.append(tag)
        proposed["dem.public.relations@2.1.0"] = "0" * 64
    elif row in (4, 5):
        proposed = {"dem.public.zfc@" + ("1.2.0" if row == 4 else "1.1.0"): "0" * 64}
    elif row == 6:
        proposed = {"example.new@0.0.0": "a" * 64}
    elif row == 7:
        history = synthetic()
        history["releases"]["example.math@2.0.0"]["digests"] = {"b" + "a" * 63: ["beta-2026-11.21"]}
        proposed = {"example.math@2.0.0": "a" * 64}
    elif row == 8:
        history["releases"]["bad_name@1.0.0"] = {"digests": {"a" * 64: ["beta-2026-11.20"]}}
    elif row == 9:
        next(iter(history["releases"].values()))["digests"] = {"a" * 64: []}
    elif row == 12:
        proposed = {"dem.public.logic@1.0.0": next(iter(history["releases"]["dem.public.logic@1.0.0"]["digests"]))}
    elif row == 13:
        history = synthetic()
        history["unfixed_releases"]["example.unknown@1.0.0"] = {"tags": ["beta-2026-11.20"]}
        proposed = {"example.unknown@0.9.0": "a" * 64}
    elif row == 14:
        history = synthetic()
        history["legacy_releases"][legacy_name("dem.public.class-relations") + "@1.0.0"] = {"digests": {"a" * 64: ["beta-2026-11.20"]}}
        proposed = {"dem.public.class-relations@0.5.0": "a" * 64}
    elif row == 15:
        proposed = {legacy_name("dem.public.natural-deduction") + "@1.0.1": "a" * 64}
    elif row == 16:
        history["legacy_releases"]["example.fourth_name@1.0.0"] = {"digests": {"a" * 64: ["beta-2026-11.20"]}}
    elif row == 17:
        next(iter(history["legacy_releases"].values()))["digests"] = {"a" * 64: ["beta-2026-11.21"]}
    elif row == 18:
        history["tags"].remove("beta-2026-11.20")
    elif row == 19:
        history["tags"].append("beta-2026-11.99")
    else:
        raise AssertionError(row)
    return history, proposed


@pytest.mark.parametrize("row,rule", [(1, "R2"), (2, None), (3, "R1"), (4, "R3"), (5, "R1"),
    (6, None), (7, "R1"), (8, "R4"), (9, "R4"), (12, "R5"), (13, "R3"), (14, "R3"),
    (15, "R4"), (16, "R4"), (17, "R4"), (18, "R4"), (19, "R4")])
def test_rule_matrix(row, rule):
    history, proposed = _rule_matrix(row)
    if rule == "R4":
        with pytest.raises(ValueError, match=rule):
            check_releases(history, proposed)
    else:
        errors = check_releases(history, proposed)
        if rule:
            assert any(e.startswith(rule + ":") for e in errors), errors
        else:
            assert errors == []


def test_r2_rejects_each_historically_published_digest():
    history = ledger()
    for key, entry in history["releases"].items():
        if len(entry["digests"]) > 1:
            for digest in entry["digests"]:
                assert any(e.startswith("R2:") for e in check_releases(history, {key: digest}))


def test_r5_rejects_unfixed_even_with_one_matching_known_digest():
    history = ledger()
    key = "dem.public.logic@1.0.0"
    assert len(history["releases"][key]["digests"]) == 1
    digest = next(iter(history["releases"][key]["digests"]))
    assert any(e.startswith("R5:") for e in check_releases(history, {key: digest}))


def test_unfixed_legacy_version_also_limits_new_name():
    history = synthetic()
    history["unfixed_releases"][legacy_name("dem.public.natural-deduction") + "@9.0.0"] = {"tags": ["beta-2026-11.20"]}
    assert any(e.startswith("R3:") for e in check_releases(history, {"dem.public.natural-deduction@8.0.0": "a" * 64}))


def test_legacy_allowlist_also_rejects_current_grammar_names():
    history = synthetic()
    history["legacy_releases"]["example.valid@1.0.0"] = {"digests": {"a" * 64: ["beta-2026-11.20"]}}
    with pytest.raises(ValueError, match="R4"):
        validate_ledger(history)


def test_matrix_still_checks_digest_change_after_record(monkeypatch):
    history = ledger()
    tag = "beta-2026-11.23"
    if tag not in history["tags"]:
        history["tags"].append(tag)
    for key, digest in candidates().items():
        tags = history["releases"].setdefault(key, {"digests": {}})["digests"].setdefault(digest, [])
        if tag not in tags:
            tags.append(tag)
    monkeypatch.setitem(globals(), "ledger", lambda: json.loads(json.dumps(history)))
    test_rule_matrix(3, "R1")


def test_unreadable_history_rejects_candidates_and_tree():
    history = ledger()
    history["gaps"] = [history["tags"][0]]
    validate_ledger(history)  # Backfill can describe incomplete history.
    with pytest.raises(ValueError, match="R4: ledger has unreadable published tags"):
        check_releases(history, candidates())
    def read(path):
        if path == "tests/fixtures/published-releases.json":
            return json.dumps(history)
        return (ROOT / path).read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="R4: ledger has unreadable published tags"):
        check_tree(read)
