"""HTTP contracts for opt-in pagination, without a separate HTTP client dependency."""

import asyncio
import base64
import json
from statistics import median
from time import perf_counter
from urllib.parse import urlencode

import pytest
from sqlalchemy import event, select
from starlette.responses import JSONResponse

from dem.api import DemServices
from dem.db.models.language import Formula, FormulaToken
from dem.db.models.tag import Tag
from dem.db.models.theorem import Proof, ProofStep, ProofStepArg, TheoremPremise
from dem.types import (
    FormulaTypeName,
    LogicalDefinitionInput,
    PremiseStepInput,
    SymbolTypeName,
    Token,
)
from webapi.deps import dem_services
from webapi.main import app
from webapi.schemas import (
    ApplicableTheoremOut,
    AxiomOut,
    DefinitionOut,
    FormulaOut,
    FormulaParseOut,
    FormulaPrintOut,
    ProofStepOut,
    ProofStateOut,
    StepSuggestOut,
    SymbolAliasOut,
    SymbolWithUsageOut,
    TagOut,
    TheoremOut,
)
from demlang.match import match_formula

SEED_PHASE = "public_rationals"


@pytest.fixture(scope="module")
def pagination_session(seeded_session):
    # Register small test definitions with names outside the production corpus
    # so list filtering can be exercised without changing seed content.
    dem = DemServices(seeded_session)
    prop_type = dem.symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
    phi = dem.symbols.register("pagination_phi", prop_type.id, 0)
    psi = dem.symbols.register("pagination_psi", prop_type.id, 0)
    implication = dem.symbols.get_by_role("implication")
    body = dem.formulas.register([Token(symbol_id=s.id) for s in (implication, phi, psi)])
    for i in range(3):
        dem.definitions.register(LogicalDefinitionInput(
            name=f"pagination_definition_{i}",
            param_symbol_ids=(phi.id, psi.id), body_formula_id=body.id,
        ))
    # Seed enough non-system tags to span multiple limit=7 pages and keep
    # terminal-page tests independent of test order or sharding.
    for i in range(8):
        dem.tags.get_or_create(f"pagination_tag_{i}")
    seeded_session.commit()
    return seeded_session


@pytest.fixture
def api(pagination_session):
    dem = DemServices(pagination_session)
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[dem_services] = lambda: dem

    def get(path, params=None, origin=False, *, method="GET", json_body=None):
        async def request():
            messages = []
            headers = [(b"host", b"test")]
            request_body = b""
            if json_body is not None:
                request_body = json.dumps(json_body).encode()
                headers.extend(
                    [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(request_body)).encode()),
                    ]
                )
            if origin:
                headers.append((b"origin", b"http://localhost:5173"))
            scope = {
                "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
                "http_version": "1.1", "method": method, "scheme": "http",
                "path": path, "raw_path": path.encode(), "root_path": "",
                "query_string": urlencode(params or {}, doseq=True).encode(),
                "headers": headers, "server": ("test", 80), "client": ("test", 1234),
            }
            sent = False

            async def receive():
                nonlocal sent
                if not sent:
                    sent = True
                    return {
                        "type": "http.request",
                        "body": request_body,
                        "more_body": False,
                    }
                await asyncio.Event().wait()

            async def send(message):
                messages.append(message)

            await asyncio.wait_for(app(scope, receive, send), timeout=30)
            start = next(m for m in messages if m["type"] == "http.response.start")
            body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
            return start["status"], dict(start["headers"]), body

        return asyncio.run(request())

    try:
        yield dem, get
    finally:
        pagination_session.rollback()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def _token_payload(dem, formula_id):
    return [
        {
            "symbol_id": token.symbol_id,
            "de_bruijn_index": token.de_bruijn_index,
        }
        for token in dem.formulas.get_tokens(formula_id)
    ]


def _sample_proven_theorem(dem):
    theorems = dem.theorems.list_all(status="proven")
    assert theorems
    return theorems[-1]


def test_list_applicable_includes_theorem_with_matching_conclusion(api):
    dem, _ = api
    theorem = _sample_proven_theorem(dem)
    started = perf_counter()
    candidates = dem.theorems.list_applicable(
        theorem.conclusion_formula_id, limit=10_000
    )
    elapsed = perf_counter() - started

    assert theorem.id in {candidate.id for candidate, _, _ in candidates}
    assert elapsed > 0


@pytest.mark.timing_sensitive
def test_applicable_endpoint_response_time_with_goal_and_arguments(api, capsys):
    dem, request = api
    row = dem.session.execute(
        select(
            ProofStep.proof_id,
            ProofStep.ord,
            ProofStep.conclusion_formula_id,
        )
        .join(
            ProofStepArg,
            (ProofStepArg.proof_id == ProofStep.proof_id)
            & (ProofStepArg.step_ord == ProofStep.ord),
        )
        .where(ProofStep.step_kind == "theorem")
        .order_by(ProofStep.proof_id, ProofStep.ord)
        .limit(1)
    ).one()
    argument_ords = list(
        dem.session.scalars(
            select(ProofStepArg.referenced_step_ord)
            .where(
                ProofStepArg.proof_id == row.proof_id,
                ProofStepArg.step_ord == row.ord,
            )
            .order_by(ProofStepArg.arg_ord)
        )
    )
    samples = []
    for _ in range(3):
        started = perf_counter()
        status, _, _ = request(
            "/theorems/applicable",
            {
                "goal_formula_id": row.conclusion_formula_id,
                "proof_id": row.proof_id,
                "arg_step_ords": ",".join(map(str, argument_ords)),
                "limit": 20,
            },
        )
        samples.append(perf_counter() - started)
    elapsed = median(samples)
    with capsys.disabled():
        print(
            f"\n/theorems/applicable response median: {elapsed:.3f}s "
            f"(samples: {', '.join(f'{sample:.3f}s' for sample in samples)})"
        )
    assert status == 200
    assert elapsed < 2.5


@pytest.mark.timing_sensitive
def test_applicable_endpoint_response_time_with_arguments_only(api, capsys):
    dem, request = api
    row = dem.session.execute(
        select(ProofStep.proof_id, ProofStep.ord)
        .join(
            ProofStepArg,
            (ProofStepArg.proof_id == ProofStep.proof_id)
            & (ProofStepArg.step_ord == ProofStep.ord),
        )
        .where(ProofStep.step_kind == "theorem")
        .order_by(ProofStep.proof_id, ProofStep.ord)
        .limit(1)
    ).one()
    argument_ords = list(
        dem.session.scalars(
            select(ProofStepArg.referenced_step_ord)
            .where(
                ProofStepArg.proof_id == row.proof_id,
                ProofStepArg.step_ord == row.ord,
            )
            .order_by(ProofStepArg.arg_ord)
        )
    )
    samples = []
    for _ in range(3):
        started = perf_counter()
        status, _, _ = request(
            "/theorems/applicable",
            {
                "proof_id": row.proof_id,
                "arg_step_ords": ",".join(map(str, argument_ords)),
                "limit": 20,
            },
        )
        samples.append(perf_counter() - started)
    elapsed = median(samples)
    with capsys.disabled():
        print(
            "\n/theorems/applicable arguments-only response median: "
            f"{elapsed:.3f}s "
            f"(samples: {', '.join(f'{sample:.3f}s' for sample in samples)})"
        )
    assert status == 200
    assert elapsed < 2.5


def test_list_applicable_head_filter_preserves_full_scan_matches(api):
    dem, _ = api
    goal_theorem = _sample_proven_theorem(dem)
    goal_tokens = _token_payload(dem, goal_theorem.conclusion_formula_id)
    goal = [Token(**item) for item in goal_tokens]
    theorems = [
        theorem
        for theorem in dem.theorems.list_all(status="proven")
        if dem.session.scalar(
            select(Proof.id).where(
                Proof.theorem_id == theorem.id, Proof.status == "verified"
            )
        ) is not None
    ]
    formula_ids = {theorem.conclusion_formula_id for theorem in theorems}
    tokens_by_formula: dict[int, list[Token]] = {}
    for row in dem.session.scalars(
        select(FormulaToken)
        .where(FormulaToken.formula_id.in_(formula_ids))
        .order_by(FormulaToken.formula_id, FormulaToken.position)
    ):
        tokens_by_formula.setdefault(row.formula_id, []).append(
            Token(symbol_id=row.symbol_id, de_bruijn_index=row.de_bruijn_index)
        )
    all_tokens = [*goal]
    for tokens in tokens_by_formula.values():
        all_tokens.extend(tokens)
    meta = dem.formulas._load_symbol_meta(all_tokens)
    full_scan = {
        theorem.id
        for theorem in theorems
        if match_formula(tokens_by_formula[theorem.conclusion_formula_id], goal, meta)
        is not None
    }
    filtered = {
        theorem.id
        for theorem, _, _ in dem.theorems.list_applicable(
            goal_theorem.conclusion_formula_id, limit=10_000
        )
    }
    assert filtered == full_scan


def test_phase1_formula_parse_and_print_http_contracts(api):
    _, request = api
    status, _, body = request(
        "/formulas/parse", method="POST", json_body={"text": "x = x"}
    )
    assert status == 200
    parsed = json.loads(body)
    assert set(parsed) == set(FormulaParseOut.model_fields)
    assert parsed["tokens"]
    assert all(
        set(token) == {"symbol_id", "de_bruijn_index"}
        for token in parsed["tokens"]
    )

    status, _, body = request(
        "/formulas/print",
        method="POST",
        json_body={"tokens": parsed["tokens"]},
    )
    assert status == 200
    printed = json.loads(body)
    assert set(printed) == set(FormulaPrintOut.model_fields)
    assert printed["text"] == "x = x"

    status, _, body = request(
        "/formulas/parse", method="POST", json_body={"text": "(unknown"}
    )
    assert status == 422
    error = json.loads(body)
    assert error["code"] == "formula.syntax_error"
    assert isinstance(error["details"]["position"], int)


def test_phase1_symbol_and_alias_http_contracts(api):
    dem, request = api
    status, _, body = request("/symbols")
    assert status == 200
    symbols = json.loads(body)
    assert symbols
    assert set(symbols[0]) == set(SymbolWithUsageOut.model_fields)
    assert all(symbol["namespace_name"] for symbol in symbols)
    assert all(symbol["usage_count"] is None for symbol in symbols)

    status, _, body = request("/symbols", {"with_usage": "true"})
    assert status == 200
    symbols_with_usage = json.loads(body)
    assert all(isinstance(symbol["usage_count"], int) for symbol in symbols_with_usage)

    status, _, body = request("/symbol-aliases")
    assert status == 200
    aliases = json.loads(body)
    assert aliases
    assert set(aliases[0]) == set(SymbolAliasOut.model_fields)

    alias_target = dem.symbols.get_by_name("pagination_phi")
    status, _, body = request(
        f"/symbols/{alias_target.id}/aliases",
        method="POST",
        json_body={"alias": "phase1_http_implies"},
    )
    assert status == 201
    created = json.loads(body)
    assert set(created) == set(SymbolAliasOut.model_fields)
    assert created == {
        "id": created["id"],
        "symbol_id": alias_target.id,
        "alias": "phase1_http_implies",
        "source": "user",
    }
    assert any(
        alias["id"] == created["id"]
        for alias in json.loads(request("/symbol-aliases")[2])
    )


def test_phase1_applicable_suggest_and_inferred_step_http_contracts(api):
    dem, request = api
    theorem = _sample_proven_theorem(dem)
    assert request("/theorems/applicable")[0] == 422
    assert request(
        "/theorems/applicable", {"arg_step_ords": "0"}
    )[0] == 422
    status, _, body = request(
        "/theorems/applicable",
        {"goal_formula_id": theorem.conclusion_formula_id, "limit": 100},
    )
    assert status == 200
    applicable = json.loads(body)
    assert applicable
    assert set(applicable[0]) == set(ApplicableTheoremOut.model_fields)
    assert set(applicable[0]["theorem"]) == set(TheoremOut.model_fields)
    assert applicable[0]["theorem"]["namespace_name"]

    existing_step = dem.session.execute(
        select(ProofStep.proof_id, ProofStep.ord)
        .join(Proof, Proof.id == ProofStep.proof_id)
        .where(Proof.status == "verified")
        .order_by(ProofStep.proof_id, ProofStep.ord)
        .limit(1)
    ).one()
    status, _, body = request(
        "/theorems/applicable",
        {
            "proof_id": existing_step.proof_id,
            "arg_step_ords": str(existing_step.ord),
        },
    )
    assert status == 200
    assert isinstance(json.loads(body), list)

    local_theorem = dem.theorems.register(
        "phase1 HTTP contract theorem", theorem.conclusion_formula_id,
        namespace="test.pagination",
    )
    proof = dem.proofs.create_proof(local_theorem.id, name="phase1 HTTP contract")
    axiom = dem.axioms.list_axioms()[0]
    status, _, body = request(
        f"/proofs/{proof.id}/steps/suggest",
        method="POST",
        json_body={
            "kind": "axiom",
            "axiom_id": axiom.id,
            "goal_tokens": _token_payload(dem, axiom.formula_id),
        },
    )
    assert status == 200
    suggestion = json.loads(body)
    assert set(suggestion) == set(StepSuggestOut.model_fields)
    assert set(suggestion["subst"]) == {"prop_substs", "term_substs"}
    assert all(
        set(item) == {
            "source_symbol_id",
            "body_formula_id",
            "formal_param_symbol_ids",
        }
        for item in suggestion["subst"]["prop_substs"]
    )
    assert all(
        set(item) == {"source_symbol_id", "target_formula_id"}
        for item in suggestion["subst"]["term_substs"]
    )
    assert isinstance(suggestion["undetermined"], list)
    assert all(
        set(item) == {"symbol_id", "name", "reason"}
        for item in suggestion["undetermined"]
    )
    assert isinstance(suggestion["defaulted_to_identity"], list)
    assert all(isinstance(item, int) for item in suggestion["defaulted_to_identity"])
    assert isinstance(suggestion["arg_candidates"], list)
    assert all(isinstance(items, list) for items in suggestion["arg_candidates"])

    status, _, body = request(
        f"/proofs/{proof.id}/steps",
        method="POST",
        json_body={
            "kind": "axiom",
            "axiom_id": axiom.id,
            "subst": suggestion["subst"],
        },
    )
    assert status == 201
    step = json.loads(body)
    assert set(step) == set(ProofStepOut.model_fields)
    assert step["conclusion_formula"]["id"] == axiom.formula_id


def test_phase2_proof_state_http_contract(api):
    dem, request = api
    source = _sample_proven_theorem(dem)
    theorem = dem.theorems.register(
        "phase2 state HTTP contract theorem", source.conclusion_formula_id,
        namespace="test.pagination",
    )
    proof = dem.proofs.create_proof(theorem.id, name="phase2 state HTTP contract")

    status, _, body = request(f"/proofs/{proof.id}/state")

    assert status == 200
    state = json.loads(body)
    assert set(state) == set(ProofStateOut.model_fields)
    assert state["goal_tokens"] == _token_payload(dem, theorem.conclusion_formula_id)
    assert state["established"] == []
    assert state["open_assumptions"] == []
    assert state["reached_goal"] is False
    assert state["blocking"] == ["goal_not_reached"]


def test_phase2_mp_followup_http_contract(api):
    dem, request = api
    prop_type = dem.symbols.get_symbol_type_by_name(
        SymbolTypeName.FREE_PROP_VAR.value
    )
    a_symbol = dem.symbols.register("phase2_http_a", prop_type.id, 0)
    b_symbol = dem.symbols.register("phase2_http_b", prop_type.id, 0)
    a = dem.formulas.register([Token(symbol_id=a_symbol.id)])
    b = dem.formulas.register([Token(symbol_id=b_symbol.id)])
    implication = dem.symbols.get_by_role("implication")
    a_to_b = dem.formulas.register(
        [Token(symbol_id=implication.id), Token(symbol_id=a_symbol.id), Token(symbol_id=b_symbol.id)]
    )
    theorem = dem.theorems.register(
        "phase2 MP followup HTTP contract",
        b.id,
        [a.id, a_to_b.id],
    )
    proof = dem.proofs.create_proof(theorem.id)
    dem.proofs.add_step(proof.id, PremiseStepInput(0))
    implication_step = dem.proofs.add_step(proof.id, PremiseStepInput(1))

    status, _, body = request(
        f"/proofs/{proof.id}/steps/{implication_step.ord}/followups"
    )

    assert status == 200
    followups = json.loads(body)
    assert followups == [
        {
            "kind": "mp",
            "antecedent_step_ord": 0,
            "implication_step_ord": 1,
            "conclusion_tokens": _token_payload(dem, b.id),
            "reaches_goal": True,
        }
    ]


def test_read_only_mode_allows_pure_formula_posts_only(api, monkeypatch):
    _, request = api
    monkeypatch.setattr("webapi.main.is_read_only", lambda: True)

    status, _, body = request(
        "/formulas/parse", method="POST", json_body={"text": "x = x"}
    )
    assert status == 200
    parsed = json.loads(body)
    status, _, _ = request(
        "/formulas/print", method="POST", json_body={"tokens": parsed["tokens"]}
    )
    assert status == 200

    status, _, _ = request(
        "/proofs/1/steps/suggest",
        method="POST",
        json_body={"kind": "axiom", "axiom_id": 1},
    )
    assert status == 403
    status, _, _ = request(
        "/proofs/1/steps/suggest-backward",
        method="POST",
        json_body={"kind": "axiom", "axiom_id": 1, "goal_tokens": [{"symbol_id": 1}]},
    )
    assert status == 403


def legacy_rows(dem, path):
    return {
        "/formulas": lambda: (FormulaOut, list(dem.session.scalars(select(Formula).order_by(Formula.id)))),
        "/axioms": lambda: (AxiomOut, dem.axioms.list_axioms()),
        "/theorems": lambda: (TheoremOut, dem.theorems.list_all()),
        "/definitions": lambda: (DefinitionOut, dem.definitions.list_all()),
        "/tags": lambda: (TagOut, dem.tags.list_all()),
    }[path]()


@pytest.mark.parametrize("path", ["/formulas", "/axioms", "/theorems", "/definitions", "/tags"])
def test_legacy_bytes_and_complete_cursor_walk(api, path):
    dem, get = api
    schema, rows = legacy_rows(dem, path)
    status, headers, body = get(path)
    expected = [schema.model_validate(row, from_attributes=True).model_dump(mode="json") for row in rows]
    if path == "/theorems":
        # The ORM row has no premise_formula_ids attribute. Schema validation
        # alone fills an empty default, so read the real ordered premises for
        # this independent reference instead of assuming every theorem is closed.
        premises = {}
        for theorem_id, formula_id in dem.session.execute(
            select(TheoremPremise.theorem_id, TheoremPremise.formula_id)
            .order_by(TheoremPremise.theorem_id, TheoremPremise.ord)
        ):
            premises.setdefault(theorem_id, []).append(formula_id)
        for item in expected:
            item["premise_formula_ids"] = premises.get(item["id"], [])
    assert status == 200
    assert body == JSONResponse(expected).body
    assert b"x-next-cursor" not in headers

    wanted = sorted(expected, key=lambda item: item["id"])
    items, cursors = [], set()
    params = {"limit": 7}
    while True:
        status, headers, body = get(path, params)
        assert status == 200
        page = json.loads(body)
        assert len(page) <= 7
        items.extend(page)
        cursor = headers.get(b"x-next-cursor")
        if cursor is None:
            break
        assert len(page) == 7
        assert cursor not in cursors
        cursors.add(cursor)
        params["cursor"] = cursor.decode()
    assert items == wanted


def test_formula_filters_and_limit_are_applied_in_sql(api):
    dem, get = api
    all_rows = list(dem.session.scalars(select(Formula).order_by(Formula.id)))
    head = dem.symbols.get_by_role("implication").id
    head_ids = set(dem.session.scalars(select(FormulaToken.formula_id).where(
        FormulaToken.position == 0, FormulaToken.symbol_id == head,
    )))
    for kind, domain_kind in (("term", FormulaTypeName.TERM.value), ("proposition", FormulaTypeName.PROPOSITION.value)):
        status, _, body = get("/formulas", {"type": kind})
        assert status == 200
        assert json.loads(body)
        assert [r["id"] for r in json.loads(body)] == [r.id for r in all_rows if r.formula_type.name == domain_kind]
    status, _, body = get("/formulas", {"type": "proposition", "head_symbol_id": head})
    assert status == 200
    assert [r["id"] for r in json.loads(body)] == [r.id for r in all_rows if r.id in head_ids and r.formula_type.name == FormulaTypeName.PROPOSITION.value]

    statements = []
    def count(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)
    engine = dem.session.get_bind()
    event.listen(engine, "before_cursor_execute", count)
    try:
        status, headers, body = get("/formulas", {"limit": 50}, origin=True)
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert status == 200 and len(json.loads(body)) == 50
    assert b"x-next-cursor" in headers
    assert b"X-Next-Cursor" in headers[b"access-control-expose-headers"]
    assert len(statements) == 1 and "LIMIT" in statements[0].upper()
    # A cursor without an explicit limit uses a bounded default page.
    status, _, body = get("/formulas", {"cursor": headers[b"x-next-cursor"].decode()})
    assert status == 200
    assert [r["id"] for r in json.loads(body)] == [r.id for r in all_rows[50:100]]


def test_onboarding_theorem_is_excluded_through_http_list_route(api):
    dem, request = api
    formula_id = dem.theorems.list_all()[0].conclusion_formula_id

    status, _, body = request(
        "/tags", method="POST", json_body={"name": "system:onboarding"}
    )
    assert status == 201
    onboarding_tag = json.loads(body)
    status, _, body = request(
        "/theorems",
        method="POST",
        json_body={
            "name": "pagination_onboarding_hidden_theorem",
            "conclusion_formula_id": formula_id,
            "premise_formula_ids": [],
            "tag_ids": [onboarding_tag["id"]],
        },
    )
    assert status == 201
    theorem = json.loads(body)

    assert onboarding_tag["id"] in {tag["id"] for tag in theorem["tags"]}

    status, _, body = request("/theorems")
    assert status == 200
    assert theorem["id"] not in {row["id"] for row in json.loads(body)}

    for params in ({"limit": 500}, {"search": theorem["name"]}):
        status, _, body = request("/theorems", params)
        assert status == 200
        assert theorem["id"] not in {row["id"] for row in json.loads(body)}

    status, _, body = request(f"/theorems/{theorem['id']}")
    assert status == 200
    assert json.loads(body)["id"] == theorem["id"]

    for params in (
        {"exclude_tag_id": onboarding_tag["id"]},
        {"exclude_tag_id": onboarding_tag["id"], "limit": 1},
        {
            "tag_id": onboarding_tag["id"],
            "exclude_tag_id": onboarding_tag["id"],
        },
    ):
        status, _, body = request("/theorems", params)
        assert status == 200
        assert theorem["id"] not in {row["id"] for row in json.loads(body)}


def test_onboarding_formula_and_proof_reach_verified_through_http(api):
    dem, request = api
    predicate = dem.symbols.get_by_name("φ¹")
    variable = dem.symbols.get_by_name("x")
    context = {"P": predicate.id, "x": variable.id}

    def post(path, payload):
        status, _, body = request(path, method="POST", json_body=payload)
        assert status in {200, 201}
        return json.loads(body)

    parsed_goal = post(
        "/formulas/parse",
        {"text": "forall x. P(x) -> P(x)", "context": {"P": predicate.id}},
    )
    goal = post("/formulas", {"tokens": parsed_goal["tokens"]})
    theorem = post(
        "/theorems",
        {
            "name": "pagination_onboarding_verified_theorem",
            "conclusion_formula_id": goal["id"],
            "premise_formula_ids": [],
            "remarks": json.dumps({"phase1": {"variables": {"x": variable.id}}}),
        },
    )
    proof = post("/proofs", {"theorem_id": theorem["id"]})

    def add_axiom(name, goal_text):
        parsed = post("/formulas/parse", {"text": goal_text, "context": context})
        axiom = dem.axioms.get_by_name(name)
        suggestion = post(
            f"/proofs/{proof['id']}/steps/suggest",
            {"kind": "axiom", "axiom_id": axiom.id, "goal_tokens": parsed["tokens"]},
        )
        assert suggestion["undetermined"] == []
        return post(
            f"/proofs/{proof['id']}/steps",
            {"kind": "axiom", "axiom_id": axiom.id, "subst": suggestion["subst"]},
        )

    add_axiom("ヒルベルト公理K", "P(x) -> ((P(x) -> P(x)) -> P(x))")
    add_axiom("ヒルベルト公理K", "P(x) -> (P(x) -> P(x))")
    add_axiom(
        "hilbert_s",
        "(P(x) -> ((P(x) -> P(x)) -> P(x))) -> "
        "((P(x) -> (P(x) -> P(x))) -> (P(x) -> P(x)))",
    )

    service_followups = dem.proofs.list_step_followups(proof["id"], 2)
    assert [
        (item.antecedent_step_ord, item.implication_step_ord)
        for item in service_followups
    ] == [(0, 2), (1, 3)]

    status, _, body = request(f"/proofs/{proof['id']}/steps/2/followups")
    assert status == 200
    http_followups = json.loads(body)
    assert len(http_followups) == 1
    assert {item["implication_step_ord"] for item in http_followups} == {2}
    first_mp = next(
        item for item in http_followups
        if item["antecedent_step_ord"] == 0 and item["implication_step_ord"] == 2
    )
    post(f"/proofs/{proof['id']}/steps", first_mp)

    status, _, body = request(f"/proofs/{proof['id']}/steps/3/followups")
    assert status == 200
    http_followups = json.loads(body)
    assert len(http_followups) == 1
    assert {item["implication_step_ord"] for item in http_followups} == {3}
    second_mp = next(
        item for item in http_followups
        if item["antecedent_step_ord"] == 1 and item["implication_step_ord"] == 3
    )
    final_mp = post(f"/proofs/{proof['id']}/steps", second_mp)
    post(
        f"/proofs/{proof['id']}/steps",
        {
            "kind": "gen",
            "body_step_ord": final_mp["ord"],
            "gen_variable_symbol_id": variable.id,
        },
    )
    assert post(f"/proofs/{proof['id']}/validate", None)["status"] == "verified"

    status, _, body = request(f"/proofs/{proof['id']}/state")
    assert status == 200
    state = json.loads(body)
    assert state["reached_goal"] is True
    assert state["blocking"] == []


@pytest.mark.parametrize("params", [
    {"limit": 0}, {"limit": -1}, {"limit": 501}, {"limit": "no"},
    {"cursor": ""}, {"cursor": "not base64"}, {"cursor": "MA=="},
    {"cursor": "LTE="}, {"cursor": "MDE="},
    {"cursor": base64.b64encode(str(2**63).encode()).decode()},
    {"type": "invalid"}, {"head_symbol_id": 0}, {"contains_symbol_id": 0},
])
def test_invalid_queries_return_422(api, params):
    _, get = api
    assert get("/formulas", params)[0] == 422


def test_empty_terminal_page_and_insertion_between_pages(api):
    dem, get = api
    previous_last_id = dem.session.scalar(select(Tag.id).order_by(Tag.id.desc()))
    assert previous_last_id is not None
    added = dem.tags.get_or_create("pagination newly inserted tag")
    cursor = base64.b64encode(str(previous_last_id).encode()).decode()
    status, _, body = get("/tags", {"cursor": cursor, "limit": 500})
    ids = [row["id"] for row in json.loads(body)]
    assert status == 200 and ids == [added.id]
    cursor = base64.b64encode(str(max(ids)).encode()).decode()
    status, headers, body = get("/tags", {"cursor": cursor, "limit": 7})
    assert status == 200 and json.loads(body) == []
    assert b"x-next-cursor" not in headers


def test_contains_filter_is_distinct_combines_and_paginates(api):
    dem, get = api
    symbol_id = dem.symbols.get_by_role("implication").id
    expected = list(dem.session.scalars(select(Formula.id).where(
        Formula.id.in_(select(FormulaToken.formula_id).where(FormulaToken.symbol_id == symbol_id))
    ).order_by(Formula.id)))
    assert expected
    actual = []
    params = {"contains_symbol_id": symbol_id, "limit": 17}
    while True:
        status, headers, body = get("/formulas", params)
        assert status == 200
        actual.extend(row["id"] for row in json.loads(body))
        if b"x-next-cursor" not in headers:
            break
        params["cursor"] = headers[b"x-next-cursor"].decode()
    assert actual == expected
    status, _, body = get("/formulas", {"contains_symbol_id": symbol_id,
        "head_symbol_id": symbol_id, "type": "proposition", "limit": 3})
    wanted = list(dem.session.scalars(select(FormulaToken.formula_id).where(
        FormulaToken.position == 0, FormulaToken.symbol_id == symbol_id
    ).order_by(FormulaToken.formula_id).limit(3)))
    assert status == 200 and [row["id"] for row in json.loads(body)] == wanted
    assert json.loads(get("/formulas", {"contains_symbol_id": 999999999})[2]) == []
