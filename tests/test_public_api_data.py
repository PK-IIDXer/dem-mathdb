from __future__ import annotations

import asyncio
import gzip
import json
from pathlib import Path
import re

import pytest
from sqlalchemy import select

from dem.db.models.inference import AxiomSystem
from dem.db.models.theorem import Proof, Theorem
from dem.services.system_tags import visible_theorem_clause
from scripts.build_public_site import build_site, readonly_session
from scripts import public_api_data as data

SEED_PHASE = "public_demo"


def raw_entries(body: bytes) -> dict[str, bytes]:
    """Read JSON value slices without reserializing them for comparison."""
    source = body.decode("utf-8")
    decoder = json.JSONDecoder()
    assert source[0] == "{" and source[-1] == "}"
    pos, values = 1, {}
    while pos < len(source) - 1:
        key, pos = decoder.raw_decode(source, pos)
        assert source[pos] == ":"
        start = pos + 1
        _, pos = decoder.raw_decode(source, start)
        assert key not in values
        values[key] = source[start:pos].encode("utf-8")
        if source[pos] == ",":
            pos += 1
    return values


async def assert_matches(application, files):
    checked = 0
    for filename, body in files.items():
        for path, saved in raw_entries(body).items():
            # A fresh normal request runs the real route and response model.
            actual = await data.get_body(application, path)
            assert saved == actual, (filename, path)
            checked += 1
    return checked


@pytest.fixture(scope="module")
def captured(seeded_session):
    url = seeded_session.get_bind().engine.url.render_as_string(hide_password=False)
    with readonly_session(url) as session, data.public_api(session) as application:
        files = asyncio.run(data.capture_data(session, application))
    return url, files


def test_every_visible_proof_and_every_response_byte_matches(captured):
    url, files = captured
    with readonly_session(url) as session, data.public_api(session) as application:
        pairs = session.execute(select(Theorem.public_id, Proof.public_id)
                                .join(Proof, Proof.theorem_id == Theorem.id)
                                .where(visible_theorem_clause(Theorem.id))).all()
        assert pairs
        assert set(files) == {"common.json", *(f"proofs/{t}/{p}.json" for t, p in pairs)}
        assert set(raw_entries(files["common.json"])) == set(data.COMMON_PATHS)
        assert asyncio.run(assert_matches(application, files)) > len(pairs)
        systems = json.loads(raw_entries(files["common.json"])["/axiom-systems"])
        for t, p in pairs:
            entries = raw_entries(files[f"proofs/{t}/{p}.json"])
            theorem = json.loads(entries[f"/theorems/{t}"])
            tid = theorem["id"]
            assert {f"/theorems/{tid}", f"/theorems/{tid}/premises", f"/theorems/{tid}/proofs",
                    f"/theorems/{tid}/used-in-theorems"} <= entries.keys()
            proof = next(v for v in json.loads(entries[f"/theorems/{tid}/proofs"]) if v["public_id"] == p)
            pid = proof["id"]
            assert {f"/proofs/{pid}" + suffix for suffix in (
                "", "/steps", "/state", "/formulas", "/direct-dependencies")} <= entries.keys()
            if proof["status"] == "verified":
                assert f"/proofs/{pid}/used-axioms" in entries
            # Independent of the generator: every system the seed ranked.
            initial_system_ids = {s["id"] for s in systems if s["comparison_rank"] is not None}
            first_verified = next((v for v in json.loads(entries[f"/theorems/{tid}/proofs"])
                                   if v["status"] == "verified"), None)
            expected_checks = ({f"/proofs/{first_verified['id']}/is-valid-in-system/{sid}"
                                for sid in initial_system_ids} if first_verified else set())
            assert {path for path in entries if "/is-valid-in-system/" in path} == expected_checks


def test_comparison_systems_come_from_seed_ranks(seed_snapshot_factory):
    # Ranking travels with foundation data; capture_data must pick up exactly the
    # ranked systems in ascending rank order without hard-coding system names.
    from sqlalchemy.orm import Session
    from dem.db.engine import make_engine

    with seed_snapshot_factory.writable_clone_url("public_demo") as url:
        engine = make_engine(url)
        try:
            with Session(engine) as session:
                systems = list(session.scalars(select(AxiomSystem).order_by(AxiomSystem.id)))
                assert len(systems) >= 2
                systems[0].comparison_rank = 30
                systems[1].comparison_rank = 10
                expected_names = [(systems[1].name, 10), (systems[0].name, 30)]
                session.commit()
        finally:
            engine.dispose()
        with readonly_session(url) as ro_session, data.public_api(ro_session) as application:
            files = asyncio.run(data.capture_data(ro_session, application))
            captured_systems = json.loads(raw_entries(files["common.json"])["/axiom-systems"])
            assert [(s["name"], s["comparison_rank"]) for s in data.initial_comparison_systems(captured_systems)] == expected_names
            proof_file = next(name for name in files if name.startswith("proofs/"))
            entries = raw_entries(files[proof_file])
            checks = {path for path in entries if "/is-valid-in-system/" in path}
            assert len(checks) == 2
            assert asyncio.run(assert_matches(application, files)) > 2


def test_status_mutation_is_detected(captured, monkeypatch):
    url, _ = captured
    original = data.response_map
    changed = False

    def corrupt(responses):
        nonlocal changed
        responses = responses.copy()
        for path, body in responses.items():
            if not changed and re.fullmatch(r"/proofs/\d+", path):
                value = json.loads(body)
                value["status"] = "draft" if value["status"] != "draft" else "verified"
                responses[path] = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
                changed = True
        return original(responses)

    monkeypatch.setattr(data, "response_map", corrupt)
    with readonly_session(url) as session, data.public_api(session) as application:
        corrupted = asyncio.run(data.capture_data(session, application))
        assert changed
        # The exact same all-entry acceptance test must reject a forged status.
        with pytest.raises(AssertionError):
            asyncio.run(assert_matches(application, corrupted))


def test_content_address_gzip_and_determinism(captured, tmp_path):
    url, files = captured
    with readonly_session(url) as session, data.public_api(session) as application:
        assert asyncio.run(data.capture_data(session, application)) == files
    first = data.write_data(tmp_path / "one", files)
    second = data.write_data(tmp_path / "two", files)
    assert first == second
    for path in (tmp_path / "one").rglob("*"):
        if path.is_file():
            body = path.read_bytes()
            assert body == (tmp_path / "two" / path.relative_to(tmp_path / "one")).read_bytes()
            if path.suffix == ".gz":
                assert gzip.decompress(body) == path.with_suffix("").read_bytes()
    changed = {**files, "common.json": files["common.json"] + b" "}
    assert data.write_data(tmp_path / "changed", changed)["data_path"] != first["data_path"]


def test_subset_and_html_meta(captured, tmp_path):
    url, files = captured
    filename = next(name for name in files if name.startswith("proofs/"))
    proof_id = Path(filename).stem
    with readonly_session(url) as session, data.public_api(session) as application:
        subset = asyncio.run(data.capture_data(session, application, {proof_id}))
        assert set(subset) == {"common.json", filename}
        with pytest.raises(ValueError):
            asyncio.run(data.capture_data(session, application, {"missing"}))
    frontend = tmp_path / "frontend"
    (frontend / "assets").mkdir(parents=True)
    for family in ("Main-Regular", "Math-Italic", "SansSerif-Regular", "Main-Bold"):
        (frontend / "assets" / f"KaTeX_{family}-hash.woff2").write_bytes(b"font")
    (frontend / "index.html").write_text('<html><head><title>DEM</title></head><body><div id="root"></div></body></html>')
    output = tmp_path / "site"
    result = build_site(url, frontend, "https://example.test", output, proof_ids={proof_id})
    assert result["data_proofs"] == 1
    for html in output.rglob("index.html"):
        assert f'<meta name="dem-public-data" content="{result["data_path"]}">' in html.read_text(encoding="utf-8")

    proof_html = output / "theorems" / filename.split("/")[1] / "proofs" / proof_id / "index.html"
    html = proof_html.read_text(encoding="utf-8")
    assert html.count('rel="preload"') == 3
    assert html.count('as="font" type="font/woff2" crossorigin="anonymous"') == 3
    assert 'KaTeX_Main-Bold' not in html
    assert 'rel="preload"' not in (output / "index.html").read_text(encoding="utf-8")
