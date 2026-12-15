"""The generators of the Lean-side checks K0 and K-table (N11-C stage B-1).

Design: `docs/design/todo/lean-import-design.md` §3.2, §3.8, §12.

The generators must not import `dem` and must not write to the database: what
they produce is checked by Lean, and the statements they produce come from the
database.  **This test may import `dem`** -- what is under test is the
generator, not the test.

Running Lean itself needs a built Mathlib checkout, which no test environment
has, so the Lean run is a local, recorded command
(`scripts/leanimport/run_checks.py`, §12) and is not part of the suite.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import shutil
import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models import Definition, Symbol
from dem.db.seeds.lean_foundation import LEAN_FOUNDATION
from dem.db.seeds.lean_vocabulary import STRUCTURE_SPECS
from scripts.leanimport import dry_run, generate, mapping as mapping_module, statement_checks
from scripts.leanimport.gate_analysis import analyze
from scripts.leanimport.mapping import MappingError
from scripts.leanimport.model import LeanFoundation, Renderer
from scripts.backtest.formula import Node, parse

SEED_PHASE = "lean_vocabulary"
SEED_DATABASE = "sqlite"

REPOSITORY = Path(__file__).resolve().parents[1]
MAPPING_PATH = REPOSITORY / "leanimport" / "mapping" / "mathlib-v4.33.1.json"
SOURCES = [
    REPOSITORY / "scripts" / "leanimport" / "generate.py",
    REPOSITORY / "scripts" / "leanimport" / "run_checks.py",
]


def _database_path(session: Session) -> Path:
    url = session.get_bind().url
    assert url.database is not None
    return Path(url.database)


@pytest.fixture
def snapshot(seeded_session: Session, tmp_path: Path) -> Path:
    """A copy of the phase's database, so a write would be visible."""
    seeded_session.flush()
    source = _database_path(seeded_session)
    target = tmp_path / "snapshot.db"
    shutil.copyfile(source, target)
    return target


def test_the_generators_do_not_import_dem() -> None:
    assert SOURCES
    for path in SOURCES:
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            assert not stripped.startswith("import dem"), f"{path}:{lineno}"
            assert not stripped.startswith("from dem"), f"{path}:{lineno}"


def test_mechanical_proof_requires_each_binders_own_sethood_guard() -> None:
    import copy
    from scripts.leanimport.translator import translate

    mapping = mapping_module.load(MAPPING_PATH)
    sources = json.loads((REPOSITORY / "tests/fixtures/leanimport_accepted.json").read_text(encoding="utf-8"))
    source = next(row for row in sources["rows"] if row["name"] == "Set.subset_union_left")
    translation = translate(source, mapping)
    row = {"source": source, "translation": translation}
    assert statement_checks._mechanical_proof(row, translation["formula"], mapping)
    for index in (None, 1):
        malformed = copy.deepcopy(translation["formula"])
        if index is None:
            malformed["body"] = malformed["body"]["children"][1]
        else:
            malformed["body"]["children"][0]["children"][0]["index"] = index
        with pytest.raises(ValueError, match="IsSet guard"):
            statement_checks._mechanical_proof(row, malformed, mapping)


def test_the_table_covers_every_defined_symbol(seeded_session: Session) -> None:
    mapping = mapping_module.load(MAPPING_PATH)
    defined = set(
        seeded_session.scalars(
            select(Symbol.public_id)
            .join(Definition, Definition.new_symbol_id == Symbol.id)
        )
    )
    assert {row.public_id for row in mapping.rows} == defined
    assert len({row.lean_name for row in mapping.rows}) == len(mapping.rows)
    assert mapping.foundation_version == "dem.lean.foundation@2.1.0"
    assert mapping.axiom_system == LEAN_FOUNDATION


def test_generation_covers_the_thirty_axioms_and_every_row(
    snapshot: Path, tmp_path: Path
) -> None:
    before = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    out = tmp_path / "generated"
    report = generate.build(snapshot, MAPPING_PATH, out)

    assert len(report.k0_axioms) == 34
    assert report.dropped == []
    assert len(report.table_rows) == 127
    assert set(report.files) == {"K0.lean", "KTable.lean", "KType.lean"}
    # The generator reads the database; it must not write a byte.
    assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == before

    k0 = (out / "K0.lean").read_text(encoding="utf-8")
    table = (out / "KTable.lean").read_text(encoding="utf-8")
    assert k0.count("theorem k0_") == 34
    assert "sorry" not in k0 and "sorry" not in table
    k_type = (out / "KType.lean").read_text(encoding="utf-8")
    assert "import KTable" in k_type
    for lemma in (
        "subset_roundtrip",
        "set_roundtrip",
        "forall_elem_guard",
        "exists_elem_guard",
        "forall_set_guard",
        "exists_set_guard",
    ):
        assert f"theorem {lemma}" in k_type
    assert "Classical" not in k_type.split("-- BEGIN GENERATED LEAN AXIOM AUDIT")[0]
    for name in ("demEmpty", "demPair", "demSubset", "demProduct", "demEval"):
        assert f"def {name}" in table
        assert f"theorem {name}_table" in table
    # Every statement is about the model, so every definition is generated.
    generated_definition_count = table.count("(DEM の定義") + table.count(
        "(DEM の記述的定義)"
    )
    assert generated_definition_count == 127
    for contents in (k0, table, k_type):
        assert "Lean.collectAxioms name" in contents
        assert "throwError" in contents
        assert contents.rstrip().endswith("-- END GENERATED LEAN AXIOM AUDIT")
    assert "noncomputable def empty_carrier_equiv" in k_type
    assert "theorem eval_mem" in table
    assert "DemLeanIsSetSpike.collect" in table
    mapping = mapping_module.load(MAPPING_PATH)
    assert mapping.structures is not None
    assert len(mapping.structures.classes) == 15
    for item, specification in zip(
        mapping.structures.classes, STRUCTURE_SPECS, strict=True
    ):
        assert item.lean_class == specification.lean_class
        assert [(parent.name, parent.fields) for parent in item.parents] == list(
            specification.parents
        )
        assert item.excluded_fields == specification.excluded_fields
        assert f"theorem demIs{item.lean_class}_table" in table
        assert f"Nonempty ({item.lean_class}Realization" in table
    assert "generated bidirectional realization bridge" not in table
    record = json.loads((out / "generated.json").read_text(encoding="utf-8"))
    assert record["mapping_hash"] == mapping_module.load(MAPPING_PATH).content_hash
    assert record["library_version"] == "v4.33.1"


def test_run_checks_includes_the_structure_spike() -> None:
    source = inspect.getsource(__import__("scripts.leanimport.run_checks", fromlist=["main"]))
    assert 'STRUCTURE_SPIKE = "StructureEncodingSpike.lean"' in source
    assert 'checks = (*BASE_CHECKS, STRUCTURE_SPIKE)' in source
    assert '"fixed_sources"' in source


def test_unique_existence_is_generated_as_a_predicate_binder(snapshot: Path, tmp_path: Path) -> None:
    foundation = LeanFoundation(snapshot, mapping_module.load(MAPPING_PATH))
    try:
        definition = next(d for d in foundation.definitions() if d.kind == "quant_prop")
        param = definition.params[0]
        body = Node(param.id, None, (Node(None, 0, ()),))
        formula = Node(definition.symbol.id, None, (body,))
        renderer = Renderer(foundation)
        assert renderer.render(formula) == f"(demExistsUnique (fun (z0 : M) => (v{param.id} z0)))"
        assert renderer.render(formula, ["outer"]) == f"(demExistsUnique (fun (z1 : M) => (v{param.id} z1)))"
        report = generate.build(snapshot, MAPPING_PATH, tmp_path / "unique")
        table = (tmp_path / "unique/KTable.lean").read_text(encoding="utf-8")
        assert f"def demExistsUnique (v{param.id} : M → Prop) : Prop := (∃ z0 : M," in table
        assert f"theorem demExistsUnique_table : ∀ (v{param.id} : M → Prop), (demExistsUnique v{param.id}) ↔ (ExistsUnique v{param.id}) :=\n  fun _ => Iff.rfl" in table
        assert "∃!" in report.table_rows
    finally:
        foundation.close()


@pytest.mark.parametrize("mutation", [
    "name", "arity", "parameter_count", "parameter_type", "parameter_arity",
    "outer_binder", "equality_index", "left_body", "extra_binder", "unknown_kind",
])
def test_unknown_quant_prop_shapes_are_refused(snapshot: Path, mutation: str) -> None:
    foundation = LeanFoundation(snapshot, mapping_module.load(MAPPING_PATH))
    try:
        definition = next(d for d in foundation.definitions() if d.kind == "quant_prop")
        formula_id = foundation.db.connection.execute(
            "SELECT formula_id FROM axiom WHERE definition_id = ?", (definition.id,)
        ).fetchone()[0]
        tree = parse(foundation.db.formula_tokens(formula_id), foundation.symbols)
        symbol, params, kind = definition.symbol, definition.params, definition.kind
        if mutation == "name": symbol = replace(symbol, name="other_quantifier")
        elif mutation == "arity": symbol = replace(symbol, arity=2)
        elif mutation == "parameter_count": params = ()
        elif mutation == "parameter_type": params = (replace(params[0], type_name="項型自由変数記号"),)
        elif mutation == "parameter_arity": params = (replace(params[0], arity=2),)
        elif mutation == "outer_binder":
            rhs = replace(tree.children[1], symbol_id=tree.children[1].children[0].children[1].symbol_id)
            tree = replace(tree, children=(tree.children[0], rhs))
        elif mutation == "equality_index":
            def weaken(node):
                return replace(node, de_bruijn_index=0) if node.de_bruijn_index == 1 else replace(node, children=tuple(weaken(c) for c in node.children))
            tree = weaken(tree)
        elif mutation == "left_body": tree = replace(tree, children=(tree.children[1], tree.children[1]))
        elif mutation == "extra_binder": tree = replace(tree.children[1], children=(tree,))
        elif mutation == "unknown_kind": kind = "unknown"
        with pytest.raises(MappingError):
            foundation._decompose(kind, symbol, params, tree)
    finally:
        foundation.close()


def test_k0_statements_come_from_the_database(snapshot: Path, tmp_path: Path) -> None:
    """A K0 line names the axiom it was generated from, and only those."""
    report = generate.build(snapshot, MAPPING_PATH, tmp_path / "generated")
    connection = sqlite3.connect(snapshot)
    names = {
        row[0]
        for row in connection.execute(
            """
            select a.name from axiom a
              join axiom_system_member m on m.axiom_id = a.id
              join axiom_system s on s.id = m.axiom_system_id
             where s.name = ? and a.origin_kind = 'primitive'
            """,
            (LEAN_FOUNDATION,),
        )
    }
    connection.close()
    assert set(report.k0_axioms) == names


def test_a_row_that_drops_an_argument_is_refused(snapshot: Path, tmp_path: Path) -> None:
    """A Mathlib expression ignoring an argument would compare the wrong thing."""
    document = json.loads(MAPPING_PATH.read_text(encoding="utf-8"))
    for row in document["table"]:
        if row["lean_name"] == "demPair":
            row["mathlib"] = "({#1} : ZFSet)"
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(MappingError):
        generate.build(snapshot, broken, tmp_path / "out")


def test_sorry_in_the_table_is_refused(snapshot: Path, tmp_path: Path) -> None:
    document = json.loads(MAPPING_PATH.read_text(encoding="utf-8"))
    document["table"][0]["transfer_proof"] = "by sorry"
    broken = tmp_path / "sorry.json"
    broken.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(MappingError, match="sorry"):
        generate.build(snapshot, broken, tmp_path / "out")


def test_an_unmapped_symbol_is_reported_not_guessed(
    snapshot: Path, tmp_path: Path
) -> None:
    document = json.loads(MAPPING_PATH.read_text(encoding="utf-8"))
    removed = document["table"].pop()
    broken = tmp_path / "missing.json"
    broken.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    # The symbol is used by nothing else in this vocabulary, so the rest still
    # generates and the missing row is recorded with its reason.
    report = generate.build(snapshot, broken, tmp_path / "out")
    assert [item["dem_name"] for item in report.dropped] == [removed["dem_name"]]
    assert removed["lean_name"] not in (tmp_path / "out" / "KTable.lean").read_text(
        encoding="utf-8"
    )


def test_statement_checks_are_generated_from_a_database_formula(
    snapshot: Path, tmp_path: Path
) -> None:
    roles = mapping_module.load(MAPPING_PATH).translation_roles
    schema = {"kind": "schema", "arity": 0, "ordinal": 0, "children": []}
    negated = {
        "kind": "symbol",
        "public_id": roles["not"],
        "children": [schema],
    }
    formula = {
        "kind": "symbol",
        "public_id": roles["implies"],
        "children": [
            {
                "kind": "symbol",
                "public_id": roles["not"],
                "children": [negated],
            },
            schema,
        ],
    }
    translations = tmp_path / "translations.json"
    translations.write_text(
        json.dumps(
            {
                "rows": [
                    {
                        "source": {
                            "sample_id": 1001,
                            "name": "of_not_not",
                            "module": "Mathlib.Logic.Basic",
                            "universe_params": 0,
                            "expr": {
                                "kind": "forall",
                                "name": "a",
                                "binder_info": "implicit",
                                "type": {"kind": "sort", "level": {"kind": "zero"}},
                                "body": {
                                    "kind": "forall",
                                    "name": "h",
                                    "binder_info": "explicit",
                                    "type": {
                                        "kind": "app",
                                        "fn": {"kind": "const", "name": "Not", "levels": []},
                                        "arg": {
                                            "kind": "app",
                                            "fn": {"kind": "const", "name": "Not", "levels": []},
                                            "arg": {"kind": "bvar", "index": 0},
                                        },
                                    },
                                    "body": {"kind": "bvar", "index": 1},
                                },
                            },
                        },
                        "translation": {
                            "accepted": True,
                            "formula": formula,
                            "prop_encoding": [
                                {"binder_id": "0", "name": "a", "encoding": "P1", "arity": 0}
                            ],
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "statements"
    out.mkdir()
    mapping = mapping_module.load(MAPPING_PATH)
    report = statement_checks.build_statement_checks(
        snapshot, MAPPING_PATH, mapping, translations, out
    )
    assert report["statement_count"] == 1
    assert "type_of% (@of_not_not)" in (out / "KRoundtrip.lean").read_text(
        encoding="utf-8"
    )
    assert "theorem k_model_0" in (out / "KModel.lean").read_text(
        encoding="utf-8"
    )
    false_witnesses = (out / "KFalseWitnesses.lean").read_text(encoding="utf-8")
    assert report["false_witnesses"] == [
        "reversed_subset_is_false",
        "union_as_intersection_is_false",
        "lt_as_le_is_false",
    ]
    assert "¬ ∀ A s t : M" in false_witnesses
    assert "¬ ∀ s t : Set Nat" in false_witnesses
    assert "¬ ∀ n : Nat" in false_witnesses
    model = (out / "KModel.lean").read_text(encoding="utf-8")
    assert "import KType" in model
    assert "_PROOFS" not in inspect.getsource(statement_checks)
    assert '_replace_theorem_proof(weak_model, "k_model_3"' not in inspect.getsource(
        statement_checks
    )
    assert {
        item["category"] for item in report["mutations"] if item["expected"] == "reject"
    } == {
        "exists_guard_and_to_implies",
        "separation_iff_to_implies",
        "k_type_one_direction_reversed",
        "nonstandard_axiom",
        "nonstandard_axiom_in_definition",
    }
    for filename in ("KModel.lean", "KRoundtrip.lean", "KFalseWitnesses.lean"):
        contents = (out / filename).read_text(encoding="utf-8")
        assert "Lean.collectAxioms name" in contents
        assert contents.rstrip().endswith("-- END GENERATED LEAN AXIOM AUDIT")
    assert "theorem k_roundtrip_0" in (out / "KRoundtrip.lean").read_text(encoding="utf-8")
    leak = (out / "MutationNonstandardAxiom.lean").read_text(encoding="utf-8")
    assert "axiom demLeakAx : False" in leak and "demLeakAx.elim" in leak
    assert "sorry" not in leak
    assert "Lean.collectAxioms name" in leak
    assert "s = setToSubset A (subsetToSet A s)" in (
        out / "MutationKTypeReverse.lean"
    ).read_text(encoding="utf-8")


def test_dry_run_reports_every_rejection_and_missing_constant() -> None:
    document = {
        "rows": [
            {
                "source": {"sample_id": 1, "name": "ok"},
                "translation": {"accepted": True},
            },
            {
                "source": {"sample_id": 2, "name": "bad"},
                "translation": {
                    "accepted": False,
                    "rejection_reason": "対応表に無い定数",
                    "missing_constants": ["Nat.add"],
                },
            },
        ]
    }
    report = dry_run.summarize(document)
    assert (report["total"], report["accepted_count"], report["rejected_count"]) == (
        2,
        1,
        1,
    )
    assert report["missing_constants"] == [{"constant": "Nat.add", "count": 1}]
    assert report["explicit_instance_binder_rejections"] == 0
    assert report["excluded_field_rejections"] == []
    gates = report["all_gates"]
    assert gates["statements"] == [
        {
            "sample_id": 2,
            "declaration": "bad",
            "gates": ["Nat.add"],
            "ranges": ["stage_c_arithmetic"],
        }
    ]
    assert next(
        row for row in gates["single_range_unlocks"]
        if row["range"] == "stage_c_arithmetic"
    )["count"] == 1


def test_all_gate_scan_is_exhaustive_and_classifies_parent_projection_usage() -> None:
    def const(name: str) -> dict:
        return {"kind": "const", "name": name, "levels": []}

    def app(head: dict, *arguments: dict) -> dict:
        result = head
        for argument in arguments:
            result = {"kind": "app", "fn": result, "arg": argument}
        return result

    operation_only = app(
        const("Mul.mul"),
        const("α"),
        app(const("CommSemiring.toSemiring"), const("α"), const("inst")),
        const("x"),
        const("y"),
    )
    passed_to_other = app(
        const("NeedsSemiring"),
        app(const("CommRing.toCommSemiring"), const("α"), const("inst")),
    )
    document = {
        "rows": [
            {
                "source": {"sample_id": 1, "name": "op", "expr": operation_only},
                "translation": {
                    "accepted": False,
                    "rejection_reason": "対応表に無い定数",
                    "missing_constants": ["CommSemiring.toSemiring"],
                },
            },
            {
                "source": {"sample_id": 2, "name": "arg", "expr": passed_to_other},
                "translation": {
                    "accepted": False,
                    "rejection_reason": "対応表に無い定数",
                    "missing_constants": ["CommRing.toCommSemiring"],
                },
            },
        ]
    }
    report = analyze(document, mapping_module.load(MAPPING_PATH))
    assert report["version"] == "all-gates-v1"
    rows = report["parent_instance_projection"]["statements"]
    assert [(row["constant"], row["usage"]) for row in rows] == [
        ("CommSemiring.toSemiring", "operation_only"),
        ("CommRing.toCommSemiring", "derived_instance_argument"),
    ]
    assert "CommRing.toCommSemiring" in report["statements"][1]["gates"]
    assert "NeedsSemiring" in report["statements"][1]["gates"]


def test_literal_sorry_guard_stops_before_running_lean(tmp_path: Path, monkeypatch) -> None:
    from scripts.leanimport import run_checks
    def build_with_literal(database, mapping, out):
        out.mkdir(parents=True, exist_ok=True)
        (out / 'K0.lean').write_text('-- sorry\n', encoding='utf-8')
        return None
    def unexpected_lean(*args, **kwargs):
        pytest.fail('literal guard must reject before starting Lean')
    monkeypatch.setattr(run_checks, 'build', build_with_literal)
    monkeypatch.setattr(run_checks, 'run_check', unexpected_lean)
    with pytest.raises(SystemExit, match='K0.lean contains sorry'):
        run_checks.main(['--db', str(tmp_path / 'unused.db'), '--mapping', str(MAPPING_PATH),
                         '--mathlib', str(tmp_path), '--out', str(tmp_path / 'checks')])


@pytest.mark.parametrize("prefix", [
    "", "  ", "\t", "private ", "public ", "protected ", "meta ", "noncomputable ",
    "@[simp] ", "@[simp]\nprivate noncomputable ",
    "@[attr [nested]] protected ",
    "set_option maxHeartbeats 0 in ", "open Foo in ", "/-- doc -/ ",
])
def test_axiom_audit_rejects_anonymous_examples(prefix: str) -> None:
    from scripts.leanimport.axioms import with_axiom_audit

    with pytest.raises(ValueError, match="anonymous example"):
        with_axiom_audit(f"import Lean\n{prefix}example : True := True.intro\n")
    assert "def exampleName" in with_axiom_audit("def exampleName : Nat := 0\n")
    assert "def example_foo" in with_axiom_audit("def example_foo : Nat := 0\n")


def test_all_generated_sources_have_no_anonymous_examples(snapshot: Path, tmp_path: Path) -> None:
    import re
    from scripts.leanimport.axioms import with_axiom_audit
    from scripts.leanimport.run_checks import STRUCTURE_SPIKE
    from scripts.leanimport.translator import translate

    out = tmp_path / "all-generated"
    generate.build(snapshot, MAPPING_PATH, out)
    mapping = mapping_module.load(MAPPING_PATH)
    extracted = json.loads((REPOSITORY / "tests/fixtures/leanimport_accepted.json").read_text(encoding="utf-8"))
    translations = tmp_path / "translations.json"
    translations.write_text(json.dumps({"rows": [
        {"source": row, "translation": translate(row, mapping)} for row in extracted["rows"]
    ]}, ensure_ascii=False), encoding="utf-8")
    report = statement_checks.build_statement_checks(snapshot, MAPPING_PATH, mapping, translations, out)
    spike = REPOSITORY / "scripts/leanimport" / STRUCTURE_SPIKE
    (out / STRUCTURE_SPIKE).write_text(with_axiom_audit(spike.read_text(encoding="utf-8")), encoding="utf-8")
    expected = {"K0.lean", "KTable.lean", "KType.lean", "KModel.lean", "KRoundtrip.lean", "KFalseWitnesses.lean", STRUCTURE_SPIKE, "IsSetModelSpike.lean"}
    expected.update(item["artifact"] for item in report["mutations"] if item["artifact"].endswith(".lean"))
    paths = list(out.glob("*.lean"))
    assert {path.name for path in paths} == expected
    assert len(list(out.glob("Mutation*.lean"))) == 10  # plus the separation IsSet guard
    for path in paths:
        assert not re.search(r"\bexample\b", path.read_text(encoding="utf-8")), path.name
    for category in ("nonstandard_axiom", "nonstandard_axiom_in_definition"):
        mutation = next(item for item in report["mutations"] if item["category"] == category)
        assert mutation["expected_message"] == "Lean axiom policy"
    model = (out / "KModel.lean").read_text(encoding="utf-8")
    definition_leak = (out / "MutationNonstandardAxiomInDefinition.lean").read_text(encoding="utf-8")
    addition = "\naxiom demLeakAx : False\nnoncomputable def demLeakDef : Nat := demLeakAx.elim"
    assert definition_leak.replace(addition, "", 1) == model
    assert definition_leak.count("demLeakDef") == 1  # No theorem uses this definition.


@pytest.mark.parametrize("returncode,errors,warnings,expected_message,passed", [
    (1, ["test.lean:1:0: error: Lean axiom policy: forbidden"], [], "Lean axiom policy", True),
    (1, ["test.lean:1:0: error: unexpected token"], [], "Lean axiom policy", False),
    (1, ["test.lean:1:0: error: unexpected token"], ["Lean axiom policy"], "Lean axiom policy", False),
    (0, ["test.lean:1:0: error: Lean axiom policy"], [], "Lean axiom policy", False),
    (1, [], [], "Lean axiom policy", False),
    (1, [], [], None, False),
    (1, ["test.lean:1:0: error: type mismatch"], [], None, True),
])
def test_mutation_rejection_requires_the_expected_error(returncode, errors, warnings, expected_message, passed) -> None:
    from scripts.leanimport.run_checks import CheckResult, mutation_check_record

    mutation = {"category": "test", "expected_message": expected_message}
    result = CheckResult("test.lean", returncode, 0.0, list(errors), warnings, "Lean axiom policy")
    record = mutation_check_record(mutation, result)
    assert record["passed"] is passed
    assert (record["failure_reason"] is None) is passed
    assert record["errors"] == errors  # Do not manufacture Lean errors for crashes.
    if returncode and errors and expected_message and not any(expected_message in error for error in errors):
        assert "unexpected reason" in record["failure_reason"]
