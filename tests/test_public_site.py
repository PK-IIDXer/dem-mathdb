from functools import partial
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
from threading import Thread
from urllib.request import urlopen
from xml.etree import ElementTree as ET

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from dem.db.models.definition import Definition
from dem.api import DemServices
from dem.db.models.inference import Axiom, AxiomSystem, AxiomSystemMember
from dem.db.models.language import Symbol
from dem.db.models.theorem import Proof, ProofStep, Theorem, TheoremPremise
from dem.services.exploration import ExplorationService
from dem.services.formula import FormulaService
from dem.services.system_tags import visible_theorem_clause
from dem.types import Token, LogicalDefinitionInput, SymbolTypeName
from scripts.build_public_site import (
    FIXED, SITE_NAME, Page, build_site, description, normalize_base_url,
    public_path, readonly_session, render_page,
)
from scripts.serve_public_site import PublicSiteHandler

SEED_PHASE = "public_demo"
BASE = "https://public.example.test"


class Document(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.meta, self.links = {}, []
        self.title, self.canonical, self.in_title = "", None, False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            key = attrs.get("name", attrs.get("property"))
            assert key not in self.meta
            self.meta[key] = attrs.get("content")
        if tag == "link" and attrs.get("rel") == "canonical":
            assert self.canonical is None
            self.canonical = attrs["href"]
        if tag == "a":
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data


@pytest.fixture
def frontend(tmp_path):
    build = tmp_path / "frontend"
    (build / "assets").mkdir(parents=True)
    (build / "assets/app.js").write_bytes(b"/* built asset */")
    (build / "index.html").write_text(
        '<html><head><title>Deus Ex Machina</title>'
        '<script type="module" src="/assets/app.js"></script></head>'
        '<body><div id="root"></div></body></html>', encoding="utf-8")
    return build


def db_url(session):
    return session.get_bind().engine.url.render_as_string(hide_password=False)


def file_bytes(directory):
    return {p.relative_to(directory).as_posix(): p.read_bytes()
            for p in directory.rglob("*") if p.is_file()}


@pytest.fixture
def content_session(seed_snapshot_factory):
    # The builder opens a separate read-only connection, so use a dedicated
    # disposable PostgreSQL clone where committed edits are visible.
    from sqlalchemy.orm import Session
    from dem.db.engine import make_engine

    with seed_snapshot_factory.writable_clone_url("public_demo") as url:
        engine = make_engine(url)
        try:
            with Session(engine) as session:
                yield session
        finally:
            engine.dispose()


def test_generated_pages(content_session, frontend, tmp_path):
    session = content_session
    dem = DemServices(session)
    kind = dem.symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
    parameter = dem.symbols.register("public_test_parameter", kind.id, 0)
    body = dem.formulas.register([Token(symbol_id=parameter.id)])
    dem.definitions.register(LogicalDefinitionInput(
        name="public_test_definition", param_symbol_ids=(parameter.id,), body_formula_id=body.id))
    conjecture = dem.theorems.register("Public conjecture", body.id, premise_formula_ids=[body.id])
    dem.proofs.create_proof(conjecture.id)
    note = ExplorationService(session).create('hidden <&" note')
    theorem = session.scalar(select(Theorem).where(visible_theorem_clause(Theorem.id)))
    theorem.name = 'Visible <tag> & "quotes" \'single\''
    symbol = session.scalar(select(Symbol).order_by(Symbol.id))
    symbol.remarks = '注記 <&" ' + "長い説明" * 60
    session.commit()
    formulas = FormulaService(session)

    def printed(fid):
        return formulas.print_text([Token(symbol_id=t.symbol_id, de_bruijn_index=t.de_bruijn_index)
                                    for t in formulas.get_tokens(fid)])

    expected = {path: (name, desc) for path, name, desc in FIXED}
    for model, kind in ((Symbol, "symbols"), (Axiom, "axioms"),
                        (Definition, "definitions"), (AxiomSystem, "axiom-systems")):
        entities = list(session.scalars(select(model)))
        assert entities, f"Test phase must exercise {kind}"
        for e in entities:
            if model == Symbol:
                desc = e.remarks or f"記号「{e.name}」。"
            elif model == Axiom:
                desc = printed(e.formula_id)
            elif model == Definition:
                axiom = session.scalar(select(Axiom).where(Axiom.definition_id == e.id))
                desc = printed(e.display_formula_id or axiom.formula_id)
            else:
                count = session.scalar(select(func.count()).select_from(AxiomSystemMember)
                                       .where(AxiomSystemMember.axiom_system_id == e.id))
                desc = f"{e.name}。公理 {count} 個。"
            expected[f"/{kind}/{e.public_id}"] = (e.name, desc)
    visible = list(session.scalars(select(Theorem).where(visible_theorem_clause(Theorem.id))))
    for t in visible:
        path = f"/theorems/{t.public_id}"
        premises = list(session.scalars(select(TheoremPremise).where(TheoremPremise.theorem_id == t.id)
                                        .order_by(TheoremPremise.ord)))
        statement = printed(t.conclusion_formula_id)
        if premises:
            statement = "前提: " + "、".join(printed(p.formula_id) for p in premises) + "。結論: " + statement
        status = "証明済み" if t.status == "proven" else "予想"
        expected[path] = (t.name, f"{status}。{statement}")
        for p in session.scalars(select(Proof).where(Proof.theorem_id == t.id)):
            count = session.scalar(select(func.count()).select_from(ProofStep).where(ProofStep.proof_id == p.id))
            status = {"verified": "検証済み", "draft": "下書き", "rejected": "却下"}[p.status]
            expected[f"{path}/proofs/{p.public_id}"] = (t.name + "の証明", f"{t.name}の証明。{count} ステップ。{status}。")
    session.rollback()
    output = tmp_path / "site"
    summary = build_site(db_url(session), frontend, BASE, output)
    documents = {}
    for path, (name, desc) in expected.items():
        html = (output / path.lstrip("/") / "index.html").read_text(encoding="utf-8")
        doc = documents[path] = Document(html)
        assert doc.title == (f"{name} — {SITE_NAME}" if name else SITE_NAME)
        assert doc.canonical == BASE + path
        assert 0 < len(doc.meta["description"]) <= 160
        if desc is not None:
            assert doc.meta["description"] == description(desc)
        assert doc.meta["og:title"] == doc.title
        assert doc.meta["og:description"] == doc.meta["description"]
        assert doc.meta["og:url"] == doc.canonical
        assert doc.meta["og:type"] == "website"
        assert doc.meta["og:site_name"] == SITE_NAME
        assert doc.meta["og:locale"] == "ja_JP"
        assert doc.meta["twitter:card"] == "summary"
        assert "og:image" not in doc.meta
        assert '<main data-public-static="true">' in html
        assert '<script type="module" src="/assets/app.js"></script>' in html
        assert all(link in expected for link in doc.links)
    theorem_html = (output / "theorems" / theorem.public_id / "index.html").read_text(encoding="utf-8")
    assert '&lt;tag&gt; &amp; &quot;quotes&quot; &#x27;single&#x27;' in theorem_html
    assert '<tag>' not in theorem_html
    assert printed(theorem.conclusion_formula_id) in unescape(theorem_html)
    assert "証明済み" in theorem_html or "予想" in theorem_html
    for t in visible:
        parent = f"/theorems/{t.public_id}"
        for path in documents:
            if path.startswith(parent + "/proofs/"):
                assert path in documents[parent].links
                assert parent in documents[path].links
    assert not (output / "theorems" / note.theorem.public_id).exists()
    assert len(list(output.rglob("index.html"))) == len(expected)
    assert not any((output / "proofs" / p.public_id).exists() for p in session.scalars(select(Proof)))
    urls = {e.text for e in ET.parse(output / "sitemap.xml").iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
    assert urls == {BASE + path for path in expected}
    assert summary["sitemap_urls"] == len(expected)
    assert summary["output_bytes"] == sum(len(b) for b in file_bytes(output).values())
    assert (output / "robots.txt").read_text() == f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n"
    assert (output / "assets/app.js").read_bytes() == (frontend / "assets/app.js").read_bytes()
    reached, pending = set(), ["/"]
    while pending:
        path = pending.pop()
        if path not in reached:
            reached.add(path)
            pending.extend(documents[path].links)
    assert reached == set(expected)


def test_readonly_and_deterministic(seeded_session, frontend, tmp_path):
    url = db_url(seeded_session)
    db = make_url(url)
    before = sha256(Path(db.database).read_bytes()).digest() if db.get_backend_name() == "sqlite" else None
    for statement in ("CREATE TABLE public_build_write_probe (id INTEGER)",
                      "UPDATE theorem SET name = name WHERE 1 = 0"):
        with readonly_session(url) as session:
            if db.get_backend_name() == "postgresql":
                assert session.scalar(text("SHOW transaction_read_only")) == "on"
            with pytest.raises(DBAPIError) as exc:
                session.execute(text(statement))
            assert "read" in str(exc.value).lower()
    build_site(url, frontend, BASE, tmp_path / "one")
    build_site(url, frontend, BASE, tmp_path / "two")
    assert file_bytes(tmp_path / "one") == file_bytes(tmp_path / "two")
    if before is not None:
        assert sha256(Path(db.database).read_bytes()).digest() == before


def test_server(frontend, tmp_path, seeded_session):
    output = tmp_path / "site"
    build_site(db_url(seeded_session), frontend, BASE, output)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(PublicSiteHandler, directory=str(output)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for path, filename, content_type in (
            ("/theorems", "theorems/index.html", "text/html"),
            ("/theorems/", "theorems/index.html", "text/html"),
            ("/unknown", "index.html", "text/html"),
            ("/sitemap.xml", "sitemap.xml", "application/xml"),
            ("/robots.txt", "robots.txt", "text/plain"),
            ("/assets/app.js", "assets/app.js", None),
        ):
            with urlopen(f"http://127.0.0.1:{server.server_port}{path}") as response:
                assert response.status == 200
                assert response.read() == (output / filename).read_bytes()
                if content_type:
                    assert response.headers.get_content_type() == content_type
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_cli_requires_base_url():
    result = subprocess.run([sys.executable, "scripts/build_public_site.py", "--database-url", "sqlite:///unused",
                             "--frontend", "unused", "--output", "unused"], capture_output=True, text=True)
    assert result.returncode == 2
    assert "--base-url" in result.stderr


@pytest.mark.parametrize("url", ["", "ftp://host", "https://host/sub", "https://host/?x=1",
                                      "https://host/#a", "https://" + "user:pass" + "@host", "https://bad host"])
def test_invalid_base_url(url):
    with pytest.raises(ValueError):
        normalize_base_url(url)


def test_output_and_template_preconditions(frontend, tmp_path, seeded_session):
    for output in (frontend, frontend / "nested", tmp_path):
        with pytest.raises(ValueError):
            build_site(db_url(seeded_session), frontend, BASE, output)
    assert normalize_base_url(BASE + "/") == BASE
    assert description("x" * 161) == "x" * 159 + "…"
    with pytest.raises(ValueError):
        public_path("theorems", "../../escape")
    with pytest.raises(ValueError):
        render_page('<title>x</title><div id="root">old</div>', Page("/", "", "", "fixed"), BASE)


def test_sqlite_missing_file_is_not_created(tmp_path):
    path = tmp_path / "missing.db"
    with pytest.raises(DBAPIError):
        with readonly_session("sqlite:///" + path.as_posix()):
            pass
    assert not path.exists()


def test_fixed_titles_match_frontend():
    import re

    page_files = ("HomePage", "TheoremsPage", "AxiomsPage", "DefinitionsPage", "SymbolsPage",
                  "ProofsPage", "TheoremSearchPage", "TermsPage", "PrivacyPolicyPage",
                  "DisclaimerPage", "SourcesLicensesPage")
    frontend = Path("frontend/src")
    messages = {
        language: (frontend / "i18n/messages" / f"{language}.ts").read_text(encoding="utf-8")
        for language in ("ja", "en")
    }
    # Accept only plain, single-line literals in the source formats used here.
    literal = r'''(?:'[^'\\\r\n]*'|"[^"\\\r\n]*")'''
    title_call = re.compile(
        rf"usePageTitle\([ \t]*(?:({literal})|t\([ \t]*({literal})[ \t]*\))[ \t]*\);?"
    )

    for (url, title, _), filename in zip(FIXED, page_files, strict=True):
        source = (frontend / "pages" / f"{filename}.tsx").read_text(encoding="utf-8")
        calls = list(re.finditer(r"(?<![\w$])usePageTitle\s*\(", source))
        assert len(calls) == 1, f"{filename}: expected one usePageTitle call, found {len(calls)}"
        start = calls[0].start()
        before_call = source[source.rfind("\n", 0, start) + 1:start]
        assert not before_call.strip(), f"{filename}: expected usePageTitle on its own line"
        assert source.rfind("/*", 0, start) <= source.rfind("*/", 0, start), (
            f"{filename}: usePageTitle is inside a block comment"
        )
        call_line = source[start:].split("\n", 1)[0].rstrip()
        call = title_call.fullmatch(call_line)
        assert call, f"{filename}: unsupported usePageTitle argument: {call_line}"

        raw_title, translation = call.groups()
        if translation is not None:
            key = translation[1:-1]
            assert re.fullmatch(r"[A-Za-z_$][\w$]*", key), f"{filename}: invalid translation key {key!r}"
            escaped_key = re.escape(key)
            property_name = rf"(?:'{escaped_key}'|\"{escaped_key}\"|{escaped_key})"
            for language, catalog in messages.items():
                # Count declarations before testing their values, including function entries.
                entries = list(re.finditer(rf"(?<![\w$'\"]){property_name}[ \t]*:", catalog))
                assert len(entries) == 1, (
                    f"{filename}: {language}.ts: expected one entry for {key}, found {len(entries)}"
                )
                entry = entries[0]
                entry_start = entry.start()
                before_entry = catalog[catalog.rfind("\n", 0, entry_start) + 1:entry_start]
                assert catalog.rfind("/*", 0, entry_start) <= catalog.rfind("*/", 0, entry_start), (
                    f"{filename}: {language}.ts: {key} is inside a block comment"
                )
                value = catalog[entry.end():].split("\n", 1)[0]
                raw_value = re.fullmatch(rf"[ \t]*({literal})[ \t]*,?[ \t]*", value)
                assert not before_entry.strip() and raw_value, (
                    f"{filename}: {language}.ts: expected a plain string literal for {key}"
                )
                if language == "ja":
                    raw_title = raw_value[1]
                else:
                    assert raw_value[1][1:-1], f"{filename}: en.ts: empty title for {key}"

        actual = raw_title[1:-1]
        assert actual == title, f"{filename} title for {url}: expected {title!r}, got {actual!r}"
