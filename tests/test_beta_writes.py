"""Enumerate the running API and exercise every write-capable route."""
import pytest
from sqlalchemy import event, select

from dem.db.models import Base, Symbol, Axiom, AxiomSystem, Definition, Theorem, Proof, Package, PackageRelease
from dem.db.package_triggers import DETAILS, ENTITIES
from dem.db.seeds.public_catalog import PACKAGE_ENTITIES
from dem.db.seeds.public_packages import PACKAGES, package_name
from dem.services.formula import FormulaService
from dem.services.tag import TagService
from dem.types import SymbolTypeName
from webapi import beta, contact
from webapi.main import app, READ_ONLY_POST_PATHS, SAFE_METHODS
from beta2_support import base_api, published_api, digests, content_digests, no_committed_writes, request, report
from pg_write_audit import ALLOWLISTED_B_FK_EDGES, PgWriteAuditor
from scripts.beta_base import publish_all

from beta_fixture import base_phase
SEED_PHASE = base_phase()

# Explicit classifications: a new route must be assigned and exercised below.
PROTECTED = {
    ("POST", "/symbols/{id}/aliases"),
    ("PATCH", "/symbols/{id}/notation"),
    ("PATCH", "/symbols/{id}/latex-template"),
    ("PATCH", "/axioms/{id}/description"),
    ("POST", "/axioms/{id}/tags"),
    ("DELETE", "/axioms/{id}/tags/{tag_id}"),
    ("POST", "/axiom-systems/{id}/members"),
    ("DELETE", "/axiom-systems/{id}/members/{axiom_id}"),
    ("PATCH", "/theorems/{id}/description"),
    ("POST", "/theorems/{id}/tags"),
    ("DELETE", "/theorems/{id}/tags/{tag_id}"),
    ("POST", "/proofs"),
    ("POST", "/proofs/{id}/steps"),
}
DEFINITION_ROUTES = {
    ("POST", "/definitions"), ("PATCH", "/definitions/{id}/description"),
    ("POST", "/definitions/{id}/tags"), ("DELETE", "/definitions/{id}/tags/{tag_id}"),
}
USER_OR_COMPUTATION = {
    ("POST", "/symbols"), ("POST", "/symbol-roles"),
    ("POST", "/formulas"), ("POST", "/formulas/validate"), ("POST", "/formulas/search"),
    ("POST", "/axioms"), ("POST", "/axiom-systems"), ("POST", "/theorems"),
    ("POST", "/proofs/{id}/validate"),
    ("POST", "/proofs/{id}/steps/suggest"), ("POST", "/proofs/{id}/steps/suggest-backward"),
    ("POST", "/proofs/compute-substituted-tokens"), ("POST", "/proofs/compute-gen-tokens"),
    ("POST", "/explorations"), ("POST", "/explorations/{ref}/steps/{step_ord}/promote"),
    ("POST", "/tags"),
}
NON_DATABASE_WRITES = {("POST", "/contact")}


def actual_writes():
    result = set()
    for included in app.routes:
        routes = included.effective_route_contexts() if hasattr(included, "effective_route_contexts") else [included]
        for route in routes:
            for method in getattr(route, "methods", ()):
                if method not in SAFE_METHODS and not (method == "POST" and route.path in READ_ONLY_POST_PATHS):
                    result.add((method, route.path))
    return result


def test_write_route_classification_is_exhaustive():
    classified = PROTECTED | DEFINITION_ROUTES | USER_OR_COMPUTATION | NON_DATABASE_WRITES
    assert actual_writes() == classified
    assert len(classified) == sum(map(len, (PROTECTED, DEFINITION_ROUTES, USER_OR_COMPUTATION, NON_DATABASE_WRITES)))


@pytest.mark.parametrize("enabled", [False, True])
def test_contact_does_not_write_mathematical_database(base_api, monkeypatch, tmp_path, enabled):
    api = base_api
    publish_all(api.engine)
    before = digests(api)
    reset_admission(monkeypatch, enabled)
    monkeypatch.setenv("DEM_BETA_CONTACT_DIR", str(tmp_path))
    monkeypatch.setattr(contact, "runtime", contact.ContactRuntime())
    statements = []
    def record(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)
    event.listen(api.engine, "before_cursor_execute", record)
    try:
        status, response, _ = request("POST", "/contact", {"kind": "bug", "message": "Independent intake"})
    finally:
        event.remove(api.engine, "before_cursor_execute", record)
    assert statements == [], "Contact must not even query the mathematical database"
    assert digests(api) == before
    assert status == (202 if enabled else 404), response
    assert len(list(tmp_path.glob("contact-*.json"))) == int(enabled)


def accepted(method, path, body=None):
    status, response, _ = request(method, path, body)
    assert 200 <= status < 300, (method, path, body, status, response)
    return response


def reset_admission(monkeypatch, enabled, *, carry_capacity=False):
    # Each matrix row is an independent request, not a rate-limit test.
    previous_capacity = beta.runtime.capacity if carry_capacity else None
    runtime = beta.Runtime()
    if previous_capacity is not None:
        runtime.capacity = previous_capacity
    monkeypatch.setattr(beta, "runtime", runtime)
    if enabled:
        monkeypatch.setenv("DEM_BETA", "1")
    else:
        monkeypatch.delenv("DEM_BETA", raising=False)


RELATION_PACKAGES = (
    package_name("public-unique-existence"),
    package_name("public-relations"),
    package_name("public-class-relations"),
    package_name("public-algebra"),
    package_name("public-natural-numbers"),
    package_name("public-arithmetic"),
    package_name("public-groups"),
    package_name("public-rings"),
    package_name("public-fields"),
    package_name("public-orders"),
    package_name("public-ordered-rings"),
    package_name("public-integers"),
    package_name("public-rationals"),
    package_name("public-reals"),
    package_name("public-real-constructions"),
)


ALL_RELEASE_PACKAGES = tuple(spec["name"] for spec in PACKAGES)
REPRESENTATIVE_PACKAGES = (
    "dem.public.logic", "dem.public.zfc", "dem.public.unique-existence", RELATION_PACKAGES[-1],
)
ORIGINAL_MATRIX_PACKAGES = {
    "dem.public.logic", "dem.public.natural-deduction", "dem.public.equivalence",
    "dem.public.zfc", "dem.public.mk", *RELATION_PACKAGES,
}
OWNED_KINDS = {name: set() for name in ALL_RELEASE_PACKAGES}
for phase in PACKAGE_ENTITIES.values():
    OWNED_KINDS[package_name(phase["package"])].update(
        kind for kind, public_ids in phase["entities"].items() if public_ids
    )


def select_package_targets(session, package, tag_id=None):
    release_id = session.execute(
        select(PackageRelease.id).join(Package).where(Package.name == package)
    ).scalar_one()

    def first_owned(model, *conditions):
        return session.scalar(
            select(model).where(model.release_id == release_id, *conditions).order_by(model.id).limit(1)
        )

    # Keep the original matrix's symbol and member choices for its releases.
    default_symbol = session.scalar(select(Symbol).where(Symbol.arity == 2).order_by(Symbol.id).limit(1))
    symbol = default_symbol
    if package in RELATION_PACKAGES:
        special = {
            package_name("public-natural-numbers"): "succ",
            package_name("public-groups"): "inv",
            package_name("public-rings"): "neg",
            package_name("public-integers"): "ℤ",
            package_name("public-fields"): "IsField",
            package_name("public-orders"): "le",
            package_name("public-ordered-rings"): "IsOrderedRing",
            package_name("public-rationals"): "ℚ",
            package_name("public-reals"): "ℝ",
            package_name("public-real-constructions"): "lim",
        }
        if package in special:
            symbol = first_owned(Symbol, Symbol.name == special[package])
            assert symbol is not None, package
        else:
            symbol = first_owned(Symbol, Symbol.arity == 2) or default_symbol
    elif package not in ORIGINAL_MATRIX_PACKAGES:
        symbol = first_owned(Symbol)
        if "symbol" in OWNED_KINDS[package]:
            assert symbol is not None, package

    axiom = first_owned(Axiom)
    theorem = first_owned(Theorem)
    definition = first_owned(Definition)
    if package in RELATION_PACKAGES:
        assert axiom is not None and theorem is not None, package
    for kind, row in (("axiom", axiom), ("theorem", theorem), ("definition", definition)):
        if kind in OWNED_KINDS[package]:
            assert row is not None, (package, kind)
    # Logic and equivalence exercise the theorem routes on a borrowed theorem.
    if theorem is None and package in ORIGINAL_MATRIX_PACKAGES:
        theorem = session.scalar(select(Theorem).order_by(Theorem.id).limit(1))
    proof = None
    if theorem is not None:
        proof = session.scalar(select(Proof).where(Proof.theorem_id == theorem.id, Proof.status == "verified"))
        assert proof is not None, (package, theorem.id)

    member = Base.metadata.tables["axiom_system_member"]
    system_owner = AxiomSystem.name == "MK" if package in RELATION_PACKAGES else AxiomSystem.release_id == release_id
    system_member = session.execute(
        select(member.c.axiom_system_id, member.c.axiom_id)
        .join(AxiomSystem, AxiomSystem.id == member.c.axiom_system_id)
        .where(system_owner)
        .order_by(member.c.axiom_system_id, member.c.axiom_id)
        .limit(1)
    ).first()
    if package in ORIGINAL_MATRIX_PACKAGES:
        assert system_member is not None, package
    if system_member is None:
        system = first_owned(AxiomSystem)
        system_id, member_axiom_id = (system.id if system else None), None
        if "axiom_system" in OWNED_KINDS[package]:
            assert system is not None, package
    else:
        system_id, member_axiom_id = system_member

    if tag_id is not None:
        tags = TagService(session)
        for kind, row in (("axiom", axiom), ("theorem", theorem)):
            if row is not None:
                tags.attach(kind, row.id, tag_id)

    notation = changed_notation = None
    if symbol is not None:
        notation = {"notation_kind": symbol.notation_kind, "precedence": symbol.precedence}
        if symbol.notation_kind == "infix":
            changed_notation = {"notation_kind": "prefix"}
        else:
            changed_notation = {"notation_kind": "infix", "precedence": 25}
    formula_id = axiom.formula_id if axiom is not None else (
        theorem.conclusion_formula_id if theorem is not None else None
    )
    tokens = []
    if formula_id is not None:
        tokens = [
            {"symbol_id": t.symbol_id, "de_bruijn_index": t.de_bruijn_index}
            for t in FormulaService(session).get_tokens(formula_id)
        ]
    free = session.scalar(select(Symbol.id).join(Symbol.symbol_type).where(
        Base.metadata.tables["symbol_type"].c.name == SymbolTypeName.FREE_TERM_VAR.value,
        Symbol.arity == 0,
    ).order_by(Symbol.id).limit(1))
    return dict(
        release_id=release_id, symbol=symbol.id if symbol else None,
        type=symbol.symbol_type_id if symbol else None, notation=notation,
        changed_notation=changed_notation, axiom=axiom.id if axiom else None, formula=formula_id,
        theorem=theorem.id if theorem else None, proof=proof.id if proof else None,
        definition=definition.id if definition else None, system=system_id,
        member=member_axiom_id, tag=tag_id, tokens=tokens, free=free,
    )


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("package", REPRESENTATIVE_PACKAGES)
def test_published_write_matrix(base_api, monkeypatch, enabled, package):
    api = base_api
    with api.transaction() as dem:
        tag = dem.tags.get_or_create("beta-matrix-existing")
        ids = select_package_targets(dem.session, package, tag_id=tag.id)
        notation, changed_notation, tokens, free = (
            ids["notation"], ids["changed_notation"], ids["tokens"], ids["free"],
        )
    publish_all(api.engine)
    auditor = PgWriteAuditor.install(api.engine)
    before_archive = digests(api)
    with api.session() as dem:
        assert before_archive == {r.id: r.content_digest for r in dem.session.scalars(
            select(PackageRelease).where(PackageRelease.published_at.is_not(None)).order_by(PackageRelease.id))}
    before = content_digests(api)

    def check_unfrozen_digests():
        assert content_digests(api) == before

    with auditor.watch_r4_sql():
        reset_admission(monkeypatch, enabled)
        user_symbol = accepted("POST", "/symbols", {"name": "matrix-user-symbol", "symbol_type_id": ids["type"], "arity": 2, **notation})
        auditor.assert_step(expect_no_writes=False, context_label="setup POST /symbols", check_unfrozen_digests=check_unfrozen_digests)
        user_axiom = accepted("POST", "/axioms", {"name": "matrix-user-axiom", "formula_id": ids["formula"]})
        auditor.assert_step(expect_no_writes=False, context_label="setup POST /axioms", check_unfrozen_digests=check_unfrozen_digests)
        user_system = accepted("POST", "/axiom-systems", {"name": "matrix-user-system"})
        auditor.assert_step(expect_no_writes=False, context_label="setup POST /axiom-systems", check_unfrozen_digests=check_unfrozen_digests)
        user_theorem = accepted("POST", "/theorems", {"name": "matrix-user-theorem", "conclusion_formula_id": ids["formula"]})
        auditor.assert_step(expect_no_writes=False, context_label="setup POST /theorems", check_unfrozen_digests=check_unfrozen_digests)
        user_proof = accepted("POST", "/proofs", {"theorem_id": user_theorem["id"]})
        auditor.assert_step(expect_no_writes=False, context_label="setup POST /proofs", check_unfrozen_digests=check_unfrozen_digests)
        fresh_tag = accepted("POST", "/tags", {"name": "matrix-user-tag"})
        auditor.assert_step(expect_no_writes=False, context_label="setup POST /tags", check_unfrozen_digests=check_unfrozen_digests)
        rows = []
        exercised = {("POST", path) for path in ("/symbols", "/axioms", "/axiom-systems", "/theorems", "/tags")}

        def check(method, route, path, body, *, user_path=None, user_body=None, expected="reject"):
            reset_admission(monkeypatch, enabled)
            with no_committed_writes(api.engine):
                status, response, _ = request(method, path, body)
            auditor.assert_step(expect_no_writes=True, context_label=f"{method} {path}")
            if expected == "reject":
                assert 400 <= status < 500, (method, path, body, status, response)
            elif expected == "accept":
                assert 200 <= status < 300, (method, path, body, status, response)
            else:
                assert status in expected, (method, path, body, status, response)
            user_status = None
            if user_path is not None:
                reset_admission(monkeypatch, enabled)
                user_status, user_response, _ = request(method, user_path, user_body if user_body is not None else body)
                assert 200 <= user_status < 300, (method, user_path, user_body, user_status, user_response)
                auditor.assert_step(
                    expect_no_writes=False,
                    context_label=f"user {method} {user_path}",
                    check_unfrozen_digests=check_unfrozen_digests,
                )
            rows.append(dict(method=method, route=route, base_status=status, user_status=user_status, response=response))
            exercised.add((method, route))
            report(f"writes-{api.engine.dialect.name}-{enabled}-{package}", rows)

        for suffix, body in (("aliases", {"alias": "matrix-extra-alias"}),
                             ("notation", changed_notation),
                             ("latex-template", {"latex_template": "\\mathrm{matrix}"})):
            method = "POST" if suffix == "aliases" else "PATCH"
            check(method, "/symbols/{id}/" + suffix, f"/symbols/{ids['symbol']}/{suffix}", body,
                  user_path=f"/symbols/{user_symbol['id']}/{suffix}")
        for kind, base_id, user in (("axioms", ids["axiom"], user_axiom), ("theorems", ids["theorem"], user_theorem)):
            check("PATCH", f"/{kind}/{{id}}/description", f"/{kind}/{base_id}/description", {"description": "matrix replacement"}, user_path=f"/{kind}/{user['id']}/description")
            check("POST", f"/{kind}/{{id}}/tags", f"/{kind}/{base_id}/tags", {"tag_id": fresh_tag["id"]}, user_path=f"/{kind}/{user['id']}/tags")
            check("DELETE", f"/{kind}/{{id}}/tags/{{tag_id}}", f"/{kind}/{base_id}/tags/{ids['tag']}", None, user_path=f"/{kind}/{user['id']}/tags/{fresh_tag['id']}")
        check("POST", "/axiom-systems/{id}/members", f"/axiom-systems/{ids['system']}/members", {"axiom_id": user_axiom["id"]}, user_path=f"/axiom-systems/{user_system['id']}/members")
        # Use an existing member so deletion actually attempts a change.
        accepted("POST", f"/axiom-systems/{user_system['id']}/members", {"axiom_id": ids["member"]})
        auditor.assert_step(expect_no_writes=False, context_label="setup user system member", check_unfrozen_digests=check_unfrozen_digests)
        check("DELETE", "/axiom-systems/{id}/members/{axiom_id}", f"/axiom-systems/{ids['system']}/members/{ids['member']}", None, user_path=f"/axiom-systems/{user_system['id']}/members/{ids['member']}")
        check("POST", "/proofs", "/proofs", {"theorem_id": ids["theorem"]}, user_path="/proofs", user_body={"theorem_id": user_theorem["id"]})
        check("POST", "/proofs/{id}/steps", f"/proofs/{ids['proof']}/steps", {"kind": "axiom", "axiom_id": ids["axiom"]}, user_path=f"/proofs/{user_proof['id']}/steps")
        # Validating an already verified proof is an intentional, immutable no-op.
        check("POST", "/proofs/{id}/validate", f"/proofs/{ids['proof']}/validate", None, expected="accept")
        check("POST", "/formulas", "/formulas", {"tokens": tokens}, expected="accept")
        check("POST", "/formulas/validate", "/formulas/validate", {"tokens": tokens}, expected="accept")
        check("POST", "/formulas/search", "/formulas/search", {"pattern": "⊥"}, expected="accept")
        check("POST", "/proofs/compute-substituted-tokens", "/proofs/compute-substituted-tokens", {"formula_id": ids["formula"]}, expected="accept")
        assert free is not None
        check("POST", "/proofs/compute-gen-tokens", "/proofs/compute-gen-tokens", {"body_formula_id": ids["formula"], "gen_variable_symbol_id": free}, expected="accept")
        for suffix in ("suggest", "suggest-backward"):
            body = {"kind": "axiom", "axiom_id": ids["axiom"], "goal_tokens": tokens}
            check("POST", "/proofs/{id}/steps/" + suffix, f"/proofs/{ids['proof']}/steps/{suffix}", body, expected="accept")
        # Role assignment is global; use an existing schema-derived role to test
        # conflict in ordinary mode and explicit disablement in beta mode.
        with api.session() as dem:
            role = dem.session.execute(select(Base.metadata.tables["symbol_role"])).mappings().first()
        check("POST", "/symbol-roles", "/symbol-roles", {"role": role["role"], "symbol_id": role["symbol_id"]})
        reset_admission(monkeypatch, enabled)
        exploration = accepted("POST", "/explorations", {"name": "matrix-exploration", "premise_formula_ids": [ids["formula"]]})
        auditor.assert_step(expect_no_writes=False, context_label="setup POST /explorations", check_unfrozen_digests=check_unfrozen_digests)
        proof_id = exploration["proof"]["id"]
        accepted("POST", f"/proofs/{proof_id}/steps", {"kind": "premise", "premise_ord": 0})
        auditor.assert_step(expect_no_writes=False, context_label="setup POST /proofs/{id}/steps", check_unfrozen_digests=check_unfrozen_digests)
        check("POST", "/explorations/{ref}/steps/{step_ord}/promote", f"/explorations/{ids['theorem']}/steps/0/promote", {"name": "matrix-promoted"}, user_path=f"/explorations/{exploration['theorem']['id']}/steps/0/promote")
        exercised.add(("POST", "/explorations"))
        assert exercised == PROTECTED | USER_OR_COMPUTATION
    auditor.assert_catalog_unchanged()
    assert content_digests(api) == before
    assert digests(api) == before_archive


def test_allowlisted_edges_do_not_change_exports(published_api):
    """P-B1c: inserting a user row along each of the 9 allowlisted B-edges leaves exports unchanged."""
    from dem.types import AxiomStepInput, Token

    api = published_api
    auditor = PgWriteAuditor.install(api.engine)
    before = content_digests(api)
    exercised_edges = set()

    def record_edge(edge, label):
        auditor.assert_step(expect_no_writes=False, context_label=label)
        assert content_digests(api) == before, f"P-B1c violation on {edge}"
        exercised_edges.add(edge)

    with api.session() as dem:
        base_axiom = dem.session.scalar(select(Axiom).where(Axiom.release_id.is_not(None)).order_by(Axiom.id).limit(1))
        base_symbol = dem.session.scalar(select(Symbol).where(Symbol.release_id.is_not(None), Symbol.arity == 0).order_by(Symbol.id).limit(1))
        base_prop_type = dem.symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
        imp = dem.symbols.get_by_role("implication")
        base_formula_id = base_axiom.formula_id
        base_axiom_id = base_axiom.id
        base_symbol_id = base_symbol.id
        base_prop_type_id = base_prop_type.id
        imp_id = imp.id

    # 1. symbol.symbol_type_id -> symbol_type.id (B)
    with api.transaction() as dem:
        user_sym = dem.symbols.register("pb1c-user-sym", base_prop_type_id, 0, namespace="local.workspace")
        user_sym_id = user_sym.id
    record_edge(("symbol", "symbol_type_id", "symbol_type", "id"), "symbol.symbol_type_id")

    # 2 & 3. formula.formula_type_id -> formula_type.id (B) and formula_token.symbol_id -> symbol.id (B)
    with api.transaction() as dem:
        dem.formulas.register([Token(symbol_id=imp_id), Token(symbol_id=user_sym_id), Token(symbol_id=user_sym_id)])
    record_edge(("formula", "formula_type_id", "formula_type", "id"), "formula.formula_type_id")
    exercised_edges.add(("formula_token", "symbol_id", "symbol", "id"))
    assert base_symbol_id > 0

    # 4. axiom.formula_id -> formula.id (B)
    with api.transaction() as dem:
        dem.axioms.register("pb1c-user-axiom", base_formula_id, namespace="local.workspace")
    record_edge(("axiom", "formula_id", "formula", "id"), "axiom.formula_id")

    # 5. axiom_system_member.axiom_id -> axiom.id (B)
    with api.transaction() as dem:
        user_sys = dem.axioms.register_system("pb1c-user-system", namespace="local.workspace")
        dem.axioms.add_to_system(user_sys.id, base_axiom_id)
    record_edge(("axiom_system_member", "axiom_id", "axiom", "id"), "axiom_system_member.axiom_id")

    # 6 & 7. theorem.conclusion_formula_id -> formula.id (B) and theorem_premise.formula_id -> formula.id (B)
    with api.transaction() as dem:
        user_thm = dem.theorems.register("pb1c-user-theorem", base_formula_id, [base_formula_id], namespace="local.workspace")
        user_thm_id = user_thm.id
    record_edge(("theorem", "conclusion_formula_id", "formula", "id"), "theorem.conclusion_formula_id")
    exercised_edges.add(("theorem_premise", "formula_id", "formula", "id"))

    # 8 & 9. proof_step.axiom_id -> axiom.id (B) and proof_step.conclusion_formula_id -> formula.id (B)
    with api.transaction() as dem:
        user_proof = dem.proofs.create_proof(user_thm_id)
        dem.proofs.add_step(user_proof.id, AxiomStepInput(base_axiom_id), base_formula_id)
    record_edge(("proof_step", "axiom_id", "axiom", "id"), "proof_step.axiom_id")
    exercised_edges.add(("proof_step", "conclusion_formula_id", "formula", "id"))

    assert exercised_edges == ALLOWLISTED_B_FK_EDGES
    auditor.assert_catalog_unchanged()


DEFINITION_NAMES = ['∅', '0', 'succ', 'ω', 'rec', '1', '+', '·', '^', 'Add', 'Mul', 'ℓcar', 'ℓop', 'mag', 'Car', 'Opr', 'op', 'unit', 'IsSemigroup', 'IsMonoid', 'IsCommMonoid', 'IsMonoidHom', 'IsInvertible', 'inv', 'IsGroup', 'IsGroupHom', 'IsSubgroup', 'IsNormalSubgroup', 'Ker', 'IsAbelianGroup', 'GrRel', 'GrOp', 'Groth', 'GrMap', 'ℓadd', 'ringStr', 'AddOpr', 'add', 'zero', 'neg', 'IsRing', 'IsCommRing', 'IsRingHom', 'IsIdeal', 'IsSubring', 'QuotRing', 'IsRingIso', 'RingRes', 'ZPairMul', 'ℤ', 'ιℤ', 'LeqN', 'ordN', 'LeqZ', 'IsIntegralDomain', 'IsField', 'IsMultSubset', 'LocRel', 'LocAdd', 'LocMul', 'Loc', 'LocMap', 'NonZero', 'Frac', 'IsPreorder', 'IsPartialOrder', 'IsTotalOrder', 'IsWellOrder', 'ℓord', 'OrdRel', 'ordStr', 'le', 'lt', 'IsPoset', 'IsLinearOrder', 'IsUpperBound', 'IsLowerBound', 'IsBoundedAbove', 'IsBoundedBelow', 'IsGreatest', 'IsLeast', 'IsSupremum', 'IsInfimum', 'sup', 'inf', 'max', 'min', 'IsDense', 'HasLubProperty', 'ordRingStr', 'IsOrderedRing', 'IsOrderedField', 'abs', 'NatIn', 'IsArchimedean', 'IsCompleteOrderedField', 'FracOrd', 'ordFrac', 'IsOrderedRingIso', 'ℚ', 'ιℚ', 'SeqRing', 'IsSeqLimit', 'IsCauchySeq', 'CauchyRing', 'NullIdeal', 'LeqR', 'ℝ', 'ιℝ', 'IsConvergentSeq', 'lim', 'DedCuts', 'RealCut', 'DedEval', 'WeierSets', 'RatUpper', 'WeierEq', 'WeierLe', 'WeierEval', 'MonoSeqs', 'MonoEq', 'MonoLe', 'MonoEval', 'PrefixMax', 'PrefixMin', 'GridUp', 'GridLow', 'IntLeft', 'IntRight', 'IntSeqs', 'IntEq', 'IntLe', 'IntEval', 'QuotLe', 'RealLift', 'DedLe', 'DedRat', 'WeierRat', 'MonoRat', 'IntRat', 'IsEquivRel', 'EqClass', 'Quot', 'QuotMap', 'IsCongruence', 'QuotOp', 'Image', 'IsInjection', 'IsSurjection', 'IsBijection', 'KerRel', 'Cos', 'QuotGroup', 'IsGroupIso', 'Res']


def definition_write_cases(session, definition_name):
    symbol = session.scalar(select(Symbol).where(Symbol.name == definition_name))
    definition = session.scalar(select(Definition).where(Definition.new_symbol_id == symbol.id))
    names = (
        "ZF:空集合の集合性", "ZF:空集合は元を持たない", "ZF:空集合の一意性",
        "ZF:空でない集合は元を持つ", "ZF:空集合は単集合でない", "MK:空類の一意性",
    )
    if definition_name != "∅":
        names = ("自然数:零は自然数", "自然数:後続は自然数", "自然数:ωの集合性")
    if definition_name == "rec":
        from dem.db.seeds.public_natural_numbers import RECURSION_STATEMENTS

        names = tuple(name for name, _, _ in RECURSION_STATEMENTS.values())
    arithmetic_checks = {
        "1": ("C0",), "+": ("C1", "D2", "A4"), "·": ("C2", "D4", "M4"),
        "^": ("C3", "D6", "P4"), "Add": ("G1", "G3", "G5", "G7"), "Mul": ("G2", "G4", "G6", "G8"),
    }
    if definition_name in arithmetic_checks:
        from dem.db.seeds.public_arithmetic_data import STATEMENTS

        names = tuple(STATEMENTS[key][0] for key in arithmetic_checks[definition_name])
    algebra_checks = {
        "ℓcar": (21, 1), "ℓop": (21, 2), "mag": (1, 2), "Car": (1,), "Opr": (2,), "op": (3, 4),
        "unit": (16, 19), "IsSemigroup": (8, 10, 11), "IsMonoid": (12, 17, 18, 20),
    }
    if definition_name in algebra_checks:
        from dem.db.seeds.public_algebra import STATEMENTS as ALGEBRA_STATEMENTS

        names = tuple(ALGEBRA_STATEMENTS[index - 1][0] for index in algebra_checks[definition_name])
    monoid_checks = {"IsCommMonoid": ("CM1", "CM2", "CM4"), "IsMonoidHom": ("MH1", "MH2", "MH7")}
    if definition_name in monoid_checks:
        from dem.db.seeds.public_algebra import MONOID_STATEMENTS

        names = tuple(MONOID_STATEMENTS[key][0] for key in monoid_checks[definition_name])
    completion_checks = {"GrRel": ("GR1", "GR2"), "GrOp": ("GR3", "GR4"), "Groth": ("GR9", "GR10", "GR18"),
                         "GrMap": ("GR14", "GR16")}
    if definition_name in completion_checks:
        from dem.db.seeds.public_grothendieck_data import GROUPS_STATEMENTS

        names = tuple(GROUPS_STATEMENTS[key][0] for key in completion_checks[definition_name])
    group_checks = {"IsInvertible": (1, 2, 3), "inv": (5, 6, 9, 15), "IsGroup": (16, 17, 18, 27),
                    "IsGroupHom": ("H4", "H7", "H9", "H10"), "IsSubgroup": ("SG5", "SG7", "SG8"),
                    "IsNormalSubgroup": ("NS2", "NS3"), "Ker": ("K1", "K6", "K7", "K8"),
                    "IsAbelianGroup": ("AG1", "AG2", "AG3", "AG4", "AG5")}
    if definition_name in group_checks:
        from dem.db.seeds.public_groups_data import ABELIAN_STATEMENTS, STATEMENTS as GROUP_STATEMENTS

        statements = GROUP_STATEMENTS | ABELIAN_STATEMENTS
        names = tuple(statements[key][0] for key in group_checks[definition_name])
    ring_checks = {
        "ℓadd": ("RS0a", "RS0b"), "ringStr": ("RS1", "RS2", "RS3", "R25"), "AddOpr": ("RS3", "AD1"),
        "add": ("R3", "R8"), "zero": ("R9", "R10", "RH8"), "neg": ("R13", "R17", "RH9"),
        "IsRing": ("R1", "R2", "R3", "R4", "R5"),
        "IsCommRing": ("CR1", "CR2", "CR3", "CR4"), "IsRingHom": ("RH1", "RH2", "RH5", "RH11"),
    }
    ring_checks.update({
        "IsIdeal": ("ID4", "RK2"), "IsSubring": ("SR4", "RK6"), "QuotRing": ("QR8", "QR9"),
        "IsRingIso": ("RI3", "RT2"), "RingRes": ("RR3", "RT3"),
    })
    if definition_name in ring_checks:
        from dem.db.seeds.public_rings import EXTENSION_DATA
        from dem.db.seeds.public_rings_data import STATEMENTS as RING_STATEMENTS

        statements = RING_STATEMENTS | {key: row for section in EXTENSION_DATA
                                        for key, row in section.STATEMENTS.items()}
        names = tuple(statements[key][0] for key in ring_checks[definition_name])
    integer_checks = {"ZPairMul": ("Z7", "Z8", "Z9"), "ℤ": ("Z2", "Z15", "Z16"),
                      "ιℤ": ("E1", "E2", "E4", "E6"), "LeqN": ("NO1", "NO6"),
                      "ordN": ("NO2", "NO7"), "LeqZ": ("ZO1", "ZO2", "ZO7")}
    if definition_name in integer_checks:
        from dem.db.seeds.public_integers_data import STATEMENTS as INTEGER_STATEMENTS

        names = tuple(INTEGER_STATEMENTS[key][0] for key in integer_checks[definition_name])
    field_checks = {
        "IsIntegralDomain": ("DM1", "DM2", "DM5"), "IsField": ("FD1", "FD2", "FD4"),
        "IsMultSubset": ("MS1", "MS3", "MS5"), "LocRel": ("LR1", "LR2"),
        "LocAdd": ("LR3a", "LR4a"), "LocMul": ("LR3b", "LR4b"),
        "Loc": ("LR6", "LR11", "LR20"), "LocMap": ("LR14", "LR15"),
        "NonZero": ("NZ1", "NZ2", "NZ3"), "Frac": ("FR1", "FR4"),
    }
    if definition_name in field_checks:
        from dem.db.seeds.public_fields_data import STATEMENTS as FIELD_STATEMENTS

        names = tuple(FIELD_STATEMENTS[key][0] for key in field_checks[definition_name])
    order_checks = {
        "IsPreorder": ("OR3", "OR4"), "IsPartialOrder": ("OR7", "EX4"),
        "IsTotalOrder": ("OR10", "EX3"), "IsWellOrder": ("OR13", "EX2"),
        "ℓord": ("OS0a", "OS0b"), "OrdRel": ("OS2", "OS5"), "ordStr": ("OS1", "OS2"),
        "le": ("OS5", "PS2"), "lt": ("LT1", "LT3"), "IsPoset": ("PS1", "PS3"),
        "IsLinearOrder": ("LO2", "LO3"), "IsUpperBound": ("UB1", "UB2"),
        "IsLowerBound": ("LB1", "LB2"), "IsBoundedAbove": ("UB4", "UB5"),
        "IsBoundedBelow": ("LB4", "LB5"), "IsGreatest": ("GT1", "GT2"), "IsLeast": ("LS1", "LS2"),
        "IsSupremum": ("SP2", "SP3"), "IsInfimum": ("IF2", "IF3"),
        "sup": ("SP4", "SP5"), "inf": ("IF4", "IF5"), "max": ("MX1", "MX7"), "min": ("MN1", "MN7"),
        "IsDense": ("DN1", "DN2"), "HasLubProperty": ("LUB1", "LUB2"),
    }
    if definition_name in order_checks:
        from dem.db.seeds.public_orders_data import STATEMENTS as ORDER_STATEMENTS

        names = tuple(ORDER_STATEMENTS[key][0] for key in order_checks[definition_name])
    ordered_ring_checks = {
        "ordRingStr": ("ORS1", "ORS4"), "IsOrderedRing": ("ORG5", "ORG16"),
        "IsOrderedField": ("OF4", "OF6"), "abs": ("AB8", "AB9"), "NatIn": ("NI5", "NI10"),
        "IsArchimedean": ("AR4", "AR6"), "IsCompleteOrderedField": ("AR5", "SQ1"),
        "FracOrd": ("FO1", "FO9"), "ordFrac": ("FO3", "FO8"),
        "IsOrderedRingIso": ("ORI1", "ORI5"),
    }
    if definition_name in ordered_ring_checks:
        from dem.db.seeds.public_ordered_rings_data import STATEMENTS as ORDERED_RING_STATEMENTS

        names = tuple(ORDERED_RING_STATEMENTS[key][0] for key in ordered_ring_checks[definition_name])
    rational_checks = {"ℚ": ("Q1", "Q10", "QU2"), "ιℚ": ("QE1", "QE2", "QE3")}
    if definition_name in rational_checks:
        from dem.db.seeds.public_rationals_data import STATEMENTS as RATIONAL_STATEMENTS

        names = tuple(RATIONAL_STATEMENTS[key][0] for key in rational_checks[definition_name])
    real_checks = {
        "SeqRing": ("SR5", "SR34"), "IsSeqLimit": ("LM1", "LM4"),
        "IsCauchySeq": ("CS1", "CS5"), "CauchyRing": ("CR1", "CR2"),
        "NullIdeal": ("NL1", "NL5"), "LeqR": ("RE7", "LQ2"),
        "ℝ": ("RF2", "CO4"), "ιℝ": ("EM2", "EM3"),
    }
    if definition_name in real_checks:
        from dem.db.seeds.public_reals_data import STATEMENTS as REAL_STATEMENTS

        names = tuple(REAL_STATEMENTS[key][0] for key in real_checks[definition_name])
    construction_checks = {
        "lim": ("LIM3", "LIM4"), "IsConvergentSeq": ("LIM1", "LIM2"),
        "WeierSets": ("WE1", "WE2"), "RatUpper": ("WE3", "WE4"),
        "WeierEq": ("WE24", "WE25"), "WeierLe": ("WE26", "WE27"), "WeierEval": ("WE11", "WE12"),
        "MonoSeqs": ("BM1", "BM2"), "MonoEq": ("BM20", "BM21"),
        "MonoLe": ("BM22", "BM23"), "MonoEval": ("BM4", "BM5"),
        "PrefixMax": ("PX6", "PX7"), "PrefixMin": ("PN6", "PN7"),
        "GridUp": ("GA2", "GA3"), "GridLow": ("GA6", "GA7"),
        "IntLeft": ("NI1", "NI38"), "IntRight": ("NI2", "NI5"),
        "IntSeqs": ("NI3", "NI4"), "IntEq": ("NI26", "NI27"),
        "IntLe": ("NI28", "NI29"), "IntEval": ("NI23", "NI24"),
        "QuotLe": ("QD1", "QD4"), "RealLift": ("QD5", "QD6"), "DedLe": ("DQ1", "DQ2"),
        "DedRat": ("DQ7", "DQ8"), "WeierRat": ("WQ7", "WQ8"),
        "MonoRat": ("MQ7", "MQ8"), "IntRat": ("IQ7", "IQ8"),
        "DedCuts": ("DC1", "DC2"), "RealCut": ("DC11", "DC12"), "DedEval": ("DC9", "DC10"),
    }
    if definition_name in construction_checks:
        from dem.db.seeds.public_real_constructions_data import STATEMENTS as CONSTRUCTION_STATEMENTS

        names = tuple(CONSTRUCTION_STATEMENTS[key][0] for key in construction_checks[definition_name])
    quotient_checks = {
        "IsEquivRel": ("ER1", "ER4"), "EqClass": ("EC2", "EC5"), "Quot": ("QT2", "UP1"),
        "QuotMap": ("PR1", "PR2"), "IsCongruence": ("CG1", "CG3"), "QuotOp": ("QO1", "QO2"),
        "Image": ("IM2", "IM4"), "IsInjection": ("IJ1", "IJ2"), "IsSurjection": ("SJ1", "SJ2"),
        "IsBijection": ("BJ1", "BJ2"), "KerRel": ("KR1", "HT1"),
    }
    if definition_name in quotient_checks:
        from dem.db.seeds.public_quotients_data import QUOTIENT_STATEMENTS, MAP_PROPERTY_STATEMENTS

        statements = QUOTIENT_STATEMENTS | MAP_PROPERTY_STATEMENTS
        names = tuple(statements[key][0] for key in quotient_checks[definition_name])
    quotient_group_checks = {
        "Cos": ("CS1", "CS2"), "QuotGroup": ("QG4", "QG5"),
        "IsGroupIso": ("GI1", "GI2"), "Res": ("RS2", "RS3"),
    }
    if definition_name in quotient_group_checks:
        from dem.db.seeds.public_quotient_groups_data import STATEMENTS_A, STATEMENTS_B

        statements = STATEMENTS_A | STATEMENTS_B
        names = tuple(statements[key][0] for key in quotient_group_checks[definition_name])
    theorems = list(session.scalars(select(Theorem).where(Theorem.name.in_(names))))
    assert len(theorems) == len(names)
    cases = [
        ("POST", f"/symbols/{symbol.id}/aliases", {"alias": "alternate-empty"}),
        ("PATCH", f"/symbols/{symbol.id}/latex-template", {"latex_template": "E"}),
        ("PATCH", f"/definitions/{definition.id}/description", {"description": "Changed definition"}),
    ]
    for theorem in theorems:
        cases.extend([
            ("PATCH", f"/theorems/{theorem.id}/description", {"description": "Changed theorem"}),
            ("POST", "/proofs", {"theorem_id": theorem.id}),
        ])
    return cases


PROTECTED_DEFINITION_ROUTES = DEFINITION_ROUTES - {("POST", "/definitions")}
COMPUTATION_ROUTES = {
    ("POST", "/proofs/{id}/validate"),
    ("POST", "/formulas"),
    ("POST", "/formulas/validate"),
    ("POST", "/formulas/search"),
    ("POST", "/proofs/compute-substituted-tokens"),
    ("POST", "/proofs/compute-gen-tokens"),
    ("POST", "/proofs/{id}/steps/suggest"),
    ("POST", "/proofs/{id}/steps/suggest-backward"),
}
PROMOTE_ROUTE = "/explorations/{ref}/steps/{step_ord}/promote"


def protected_write_cases(ids, user_axiom_id, fresh_tag_id, role, reference_axiom):
    fresh_tag = {"tag_id": fresh_tag_id}
    tag_id = ids["tag"]
    if (symbol := ids["symbol"]) is not None:
        yield "POST", "/symbols/{id}/aliases", f"/symbols/{symbol}/aliases", {"alias": "matrix-extra-alias"}
        # For prefix-only symbols, the infix attempt exercises validation.
        # The latex-template update also reaches the publication trigger.
        yield "PATCH", "/symbols/{id}/notation", f"/symbols/{symbol}/notation", ids["changed_notation"]
        yield "PATCH", "/symbols/{id}/latex-template", f"/symbols/{symbol}/latex-template", {"latex_template": r"\mathrm{matrix}"}
    for kind in ("axiom", "theorem", "definition"):
        if (entity_id := ids[kind]) is not None:
            route = f"/{kind}s/{{id}}"
            path = f"/{kind}s/{entity_id}"
            yield "PATCH", route + "/description", path + "/description", {"description": "matrix replacement"}
            yield "POST", route + "/tags", path + "/tags", fresh_tag
            yield "DELETE", route + "/tags/{tag_id}", path + f"/tags/{tag_id}", None
    if (system := ids["system"]) is not None:
        yield "POST", "/axiom-systems/{id}/members", f"/axiom-systems/{system}/members", {"axiom_id": user_axiom_id}
        if (member := ids["member"]) is not None:
            yield "DELETE", "/axiom-systems/{id}/members/{axiom_id}", f"/axiom-systems/{system}/members/{member}", None
    if (theorem := ids["theorem"]) is not None:
        yield "POST", "/proofs", "/proofs", {"theorem_id": theorem}
        yield "POST", PROMOTE_ROUTE, f"/explorations/{theorem}/steps/0/promote", {"name": "matrix-promoted"}
    if ids["proof"] is not None:
        axiom_id = ids["axiom"] if ids["axiom"] is not None else reference_axiom["axiom"]
        yield "POST", "/proofs/{id}/steps", f"/proofs/{ids['proof']}/steps", {"kind": "axiom", "axiom_id": axiom_id}
    yield "POST", "/symbol-roles", "/symbol-roles", role


def computation_cases(ids, reference_axiom):
    proof = ids["proof"] if ids["proof"] is not None else reference_axiom["proof"]
    formula_target = ids if ids["formula"] is not None else reference_axiom
    formula, tokens = formula_target["formula"], formula_target["tokens"]
    axiom = ids if ids["axiom"] is not None else reference_axiom
    assert proof is not None and ids["free"] is not None

    yield "/proofs/{id}/validate", f"/proofs/{proof}/validate", None
    yield "/formulas", "/formulas", {"tokens": tokens}
    yield "/formulas/validate", "/formulas/validate", {"tokens": tokens}
    yield "/proofs/compute-substituted-tokens", "/proofs/compute-substituted-tokens", {"formula_id": formula}
    yield "/proofs/compute-gen-tokens", "/proofs/compute-gen-tokens", {
        "body_formula_id": formula, "gen_variable_symbol_id": ids["free"],
    }
    body = {"kind": "axiom", "axiom_id": axiom["axiom"], "goal_tokens": axiom["tokens"]}
    for suffix in ("suggest", "suggest-backward"):
        yield "/proofs/{id}/steps/" + suffix, f"/proofs/{proof}/steps/{suffix}", body
    yield "/formulas/search", "/formulas/search", {"pattern": "⊥"}


@pytest.mark.parametrize("enabled", [False, True])
def test_published_all_releases_reject_writes_and_compute(base_api, monkeypatch, enabled):
    with base_api.transaction() as dem:
        releases = list(dem.session.execute(
            select(Package.name, PackageRelease.id).join(PackageRelease).order_by(PackageRelease.id)
        ))
        assert sorted(name for name, _ in releases) == sorted(ALL_RELEASE_PACKAGES), releases
        release_ids = dict(releases)
        tag = dem.tags.get_or_create("beta-matrix-existing")
        targets = {
            package: select_package_targets(dem.session, package, tag_id=tag.id)
            for package in ALL_RELEASE_PACKAGES
        }
        assert {package: ids["release_id"] for package, ids in targets.items()} == release_ids
        for ids in targets.values():
            if ids["definition"] is not None:
                dem.tags.attach("definition", ids["definition"], tag.id)
        cases = [
            (definition_name, method, path, body)
            for definition_name in DEFINITION_NAMES
            for method, path, body in definition_write_cases(dem.session, definition_name)
        ]
        role_row = dem.session.execute(select(Base.metadata.tables["symbol_role"])).mappings().first()
        role = {"role": role_row["role"], "symbol_id": role_row["symbol_id"]}

    publish_all(base_api.engine)
    reference_axiom = next(ids for ids in targets.values() if ids["axiom"] is not None)
    reset_admission(monkeypatch, enabled)
    user_axiom = accepted("POST", "/axioms", {
        "name": "matrix-user-axiom", "formula_id": reference_axiom["formula"],
    })
    fresh_tag = accepted("POST", "/tags", {"name": "matrix-user-tag"})
    before = digests(base_api)
    assert set(before) == set(release_ids.values()), (release_ids, before)

    exercised = set()

    def check(target, method, path, body, expected_class):
        reset_admission(monkeypatch, enabled, carry_capacity=True)
        with no_committed_writes(base_api.engine):
            status, response, _ = request(method, path, body)
        assert status // 100 == expected_class, (target, method, path, status, response)

    for package, ids in targets.items():
        for method, route, path, body in protected_write_cases(
            ids, user_axiom["id"], fresh_tag["id"], role, reference_axiom,
        ):
            check(package, method, path, body, 4)
            exercised.add((method, route))
        for route, path, body in computation_cases(ids, reference_axiom):
            check(package, "POST", path, body, 2)
            exercised.add(("POST", route))
    for definition_name, method, path, body in cases:
        check(definition_name, method, path, body, 4)

    assert PROTECTED | PROTECTED_DEFINITION_ROUTES | COMPUTATION_ROUTES | {
        ("POST", "/symbol-roles"), ("POST", PROMOTE_ROUTE),
    } == exercised
    assert digests(base_api) == before


def assert_all_rows_published(session):
    tables = Base.metadata.tables
    releases = tables["package_release"]
    shared_symbols = select(tables["shared_variable"].c.symbol_id)
    misowned_shared = list(session.scalars(select(Symbol.id).where(
        Symbol.id.in_(shared_symbols), Symbol.release_id.is_not(None)
    ).order_by(Symbol.id)))
    assert not misowned_shared, ("shared_variable", misowned_shared)

    def published(release_id):
        return select(releases.c.id).where(
            releases.c.id == release_id, releases.c.published_at.is_not(None)
        ).exists()

    for name in ENTITIES:
        table = tables[name]
        assert session.scalar(select(table.c.id).limit(1)) is not None, (name, "empty")
        query = select(table.c.id).where(~published(table.c.release_id))
        if name == "symbol":
            query = query.where(table.c.id.not_in(shared_symbols))
        offenders = list(session.scalars(query.order_by(table.c.id)))
        assert not offenders, (name, offenders)

    for name, (parent_name, fk) in DETAILS.items():
        table, parent = tables[name], tables[parent_name]
        if parent_name == "package_release":
            owned = published(table.c[fk])
        else:
            owned = select(parent.c.id).where(
                parent.c.id == table.c[fk], published(parent.c.release_id)
            ).exists()
        identity = tuple(table.primary_key.columns)
        offenders = session.execute(select(*identity).where(~owned).order_by(*identity)).all()
        assert not offenders, (name, offenders)


def test_published_all_rows_belong_to_published_releases(published_api):
    with published_api.session() as dem:
        assert_all_rows_published(dem.session)
