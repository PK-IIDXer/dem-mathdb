"""Enumerate the running API and exercise every write-capable route."""
import pytest
from sqlalchemy import event, select

from dem.db.models import Base, Symbol, Axiom, AxiomSystem, Definition, Theorem, Proof, Package, PackageRelease
from dem.db.seeds.public_packages import package_name
from dem.types import SymbolTypeName
from webapi import beta, contact
from webapi.main import app, READ_ONLY_POST_PATHS, SAFE_METHODS
from beta2_support import base_api, digests, content_digests, request, report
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


def reset_admission(monkeypatch, enabled):
    # Each matrix row is an independent request, not a rate-limit test.
    monkeypatch.setattr(beta, "runtime", beta.Runtime())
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
)


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("package", [
    "dem.public.logic", "dem.public.natural-deduction", "dem.public.equivalence",
    "dem.public.zfc", "dem.public.mk", *RELATION_PACKAGES,
])
def test_published_write_matrix(base_api, monkeypatch, enabled, package):
    api = base_api
    with api.transaction() as dem:
        symbol = dem.session.scalar(select(Symbol).where(Symbol.arity == 2).order_by(Symbol.id))
        release_id = dem.session.scalar(select(PackageRelease.id).join(Package).where(Package.name == package))
        relation_package = package in RELATION_PACKAGES
        if relation_package:
            assert release_id is not None
            owned_symbol = dem.session.scalar(
                select(Symbol).where(Symbol.release_id == release_id, Symbol.arity == 2).order_by(Symbol.id)
            )
            if package == package_name("public-natural-numbers"):
                owned_symbol = dem.session.scalar(
                    select(Symbol).where(Symbol.release_id == release_id, Symbol.name == "succ")
                )
                assert owned_symbol is not None
            if package == package_name("public-groups"):
                owned_symbol = dem.session.scalar(
                    select(Symbol).where(Symbol.release_id == release_id, Symbol.name == "inv")
                )
                assert owned_symbol is not None
            if package == package_name("public-rings"):
                owned_symbol = dem.session.scalar(
                    select(Symbol).where(Symbol.release_id == release_id, Symbol.name == "neg")
                )
                assert owned_symbol is not None
            if owned_symbol is not None:
                symbol = owned_symbol
        axiom = dem.session.scalar(select(Axiom).where(Axiom.release_id == release_id).order_by(Axiom.id))
        # The original logic package contains no theorem; its demos exercise that path.
        theorem = dem.session.scalar(select(Theorem).where(Theorem.release_id == release_id).order_by(Theorem.id))
        if relation_package:
            assert axiom is not None and theorem is not None
        if theorem is None: theorem = dem.session.scalar(select(Theorem).order_by(Theorem.id))
        proof = dem.session.scalar(select(Proof).where(Proof.theorem_id == theorem.id, Proof.status == "verified"))
        member = Base.metadata.tables["axiom_system_member"]
        # The relations and algebra packages introduce definitions and theorems.
        # Use MK for the member routes because those packages own no systems.
        system_owner = AxiomSystem.name == "MK" if relation_package else AxiomSystem.release_id == release_id
        system_id, member_axiom_id = dem.session.execute(
            select(member.c.axiom_system_id, member.c.axiom_id)
            .join(AxiomSystem, AxiomSystem.id == member.c.axiom_system_id)
            .where(system_owner)
            .order_by(member.c.axiom_system_id, member.c.axiom_id)
        ).first()
        tag = dem.tags.get_or_create("beta-matrix-existing")
        for kind, row in (("axiom", axiom), ("theorem", theorem)):
            dem.tags.attach(kind, row.id, tag.id)
        notation = {"notation_kind": symbol.notation_kind, "precedence": symbol.precedence}
        changed_notation = ({"notation_kind": "prefix"} if symbol.notation_kind == "infix"
                            else {"notation_kind": "infix", "precedence": 25})
        ids = dict(symbol=symbol.id, type=symbol.symbol_type_id, axiom=axiom.id,
                   formula=axiom.formula_id, theorem=theorem.id, proof=proof.id,
                   system=system_id, member=member_axiom_id, tag=tag.id)
        tokens = [{"symbol_id": t.symbol_id, "de_bruijn_index": t.de_bruijn_index} for t in dem.formulas.get_tokens(axiom.formula_id)]
        free = dem.session.scalar(select(Symbol.id).join(Symbol.symbol_type).where(
            Base.metadata.tables["symbol_type"].c.name == SymbolTypeName.FREE_TERM_VAR.value, Symbol.arity == 0).order_by(Symbol.id))
    publish_all(api.engine)
    before_archive = digests(api)
    with api.session() as dem:
        assert before_archive == {r.id: r.content_digest for r in dem.session.scalars(
            select(PackageRelease).where(PackageRelease.published_at.is_not(None)).order_by(PackageRelease.id))}
    before = content_digests(api)
    reset_admission(monkeypatch, enabled)
    user_symbol = accepted("POST", "/symbols", {"name": "matrix-user-symbol", "symbol_type_id": ids["type"], "arity": 2, **notation})
    user_axiom = accepted("POST", "/axioms", {"name": "matrix-user-axiom", "formula_id": ids["formula"]})
    user_system = accepted("POST", "/axiom-systems", {"name": "matrix-user-system"})
    user_theorem = accepted("POST", "/theorems", {"name": "matrix-user-theorem", "conclusion_formula_id": ids["formula"]})
    user_proof = accepted("POST", "/proofs", {"theorem_id": user_theorem["id"]})
    fresh_tag = accepted("POST", "/tags", {"name": "matrix-user-tag"})
    latest = content_digests(api)
    assert latest == before
    rows = []
    exercised = {("POST", path) for path in ("/symbols", "/axioms", "/axiom-systems", "/theorems", "/tags")}

    def check(method, route, path, body, *, user_path=None, user_body=None, expected="reject"):
        nonlocal latest
        reset_admission(monkeypatch, enabled)
        snapshot = latest
        if not rows:
            assert snapshot == content_digests(api), "STOP: digest carry precondition changed"
        status, response, _ = request(method, path, body)
        after = content_digests(api)
        latest = after
        # If this assertion fails, stop: do not repair the core guards here.
        assert after == snapshot == before, ("STOP: published content changed", method, path, body, status, response)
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
            latest = content_digests(api)
            assert latest == before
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
    latest = content_digests(api)
    assert latest == before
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
    proof_id = exploration["proof"]["id"]
    accepted("POST", f"/proofs/{proof_id}/steps", {"kind": "premise", "premise_ord": 0})
    latest = content_digests(api)
    assert latest == before
    check("POST", "/explorations/{ref}/steps/{step_ord}/promote", f"/explorations/{ids['theorem']}/steps/0/promote", {"name": "matrix-promoted"}, user_path=f"/explorations/{exploration['theorem']['id']}/steps/0/promote")
    exercised.add(("POST", "/explorations"))
    assert exercised == PROTECTED | USER_OR_COMPUTATION
    assert digests(api) == before_archive


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("definition_name", ["∅", "0", "succ", "ω", "rec", "1", "+", "·", "^", "Add", "Mul", "ℓcar", "ℓop", "mag", "Car", "Opr", "op", "unit", "IsSemigroup", "IsMonoid", "IsInvertible", "inv", "IsGroup", "IsGroupHom", "IsSubgroup", "IsNormalSubgroup", "Ker",
    "ℓadd", "ringStr", "AddOpr", "add", "zero", "neg", "IsAbelianGroup", "IsRing", "IsCommRing", "IsRingHom",
])
def test_published_definition_and_theorems_reject_writes(base_api, monkeypatch, enabled, definition_name):
    with base_api.session() as dem:
        session = dem.session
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
        group_checks = {"IsInvertible": (1, 2, 3), "inv": (5, 6, 9, 15), "IsGroup": (16, 17, 18, 27),
                        "IsGroupHom": ("H4", "H7", "H9", "H10"), "IsSubgroup": ("SG5", "SG7", "SG8"),
                        "IsNormalSubgroup": ("NS2", "NS3"), "Ker": ("K1", "K6", "K7", "K8")}
        if definition_name in group_checks:
            from dem.db.seeds.public_groups_data import STATEMENTS as GROUP_STATEMENTS

            names = tuple(GROUP_STATEMENTS[key][0] for key in group_checks[definition_name])
        ring_checks = {
            "ℓadd": ("RS0a", "RS0b"), "ringStr": ("RS1", "RS2", "RS3", "R25"), "AddOpr": ("RS3", "AD1"),
            "add": ("R3", "R8"), "zero": ("R9", "R10", "RH8"), "neg": ("R13", "R17", "RH9"),
            "IsAbelianGroup": ("AG1", "AG2", "AG3", "AG4"), "IsRing": ("R1", "R2", "R3", "R4", "R5"),
            "IsCommRing": ("CR1", "CR2", "CR3", "CR4"), "IsRingHom": ("RH1", "RH2", "RH5", "RH11"),
        }
        if definition_name in ring_checks:
            from dem.db.seeds.public_rings_data import STATEMENTS as RING_STATEMENTS

            names = tuple(RING_STATEMENTS[key][0] for key in ring_checks[definition_name])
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

    publish_all(base_api.engine)
    before = digests(base_api)
    for method, path, body in cases:
        reset_admission(monkeypatch, enabled)
        status, response, _ = request(method, path, body)
        assert 400 <= status < 500, (method, path, status, response)
    assert digests(base_api) == before
