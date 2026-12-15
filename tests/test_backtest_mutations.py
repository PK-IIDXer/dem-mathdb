"""変異テスト —— 壊した proof を Lean が必ず弾くことを固定する。

設計: `docs/design/ops/external-verification-backtest.md` §8

バックテストのバグは「壊れた proof も通ってしまう」形で現れる。翻訳器が正しいことは
Lean が通ることでは示せないので、**壊した DB で Lean が落ちること**を回帰テストにする。

Lean toolchain が無い環境では丸ごと skip する。
"""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from dem.db.triggers import TIER_A_TRIGGER_SPECS
from scripts.backtest import export_lean
from scripts.backtest.dem_db import DemDatabase

# MP・Gen・⇒導入と項代入が揃う最小の層。
# 前提に依存する Gen は、試験が未公開の定理として作る。
SEED_PHASE = "public_demo"
SEED_DATABASE = "sqlite"

LAKE = shutil.which("lake")
SKELETON = Path("backtest/lean")

# Lean を実際に走らせるので、既定の `pytest -q` からは外す。
# 実行するときは `DEM_BACKTEST_LEAN=1` を立てる (数分かかる)。
pytestmark = [
    pytest.mark.skipif(LAKE is None, reason="Lean toolchain (lake) not on PATH"),
    pytest.mark.skipif(
        not os.environ.get("DEM_BACKTEST_LEAN"),
        reason="set DEM_BACKTEST_LEAN=1 to run the Lean mutation suite",
    ),
]


# 変異は検証済みの proof の中身 (`proof_step` とその子表) を書き換える。Tier A の
# DB の保護 (`dem/db/triggers.py`) は verified の proof の中身の書き換えを拒否するので、
# 使い捨てのコピーの中でだけ、その trigger を外してから書き換える (設計 §8)。
# 外すのは「proof の中身は draft の間だけ編集できる」trigger だけで、proof の status・
# 定理の結論・前提などの保護は残す。名前は定義から引くので、改名すれば下の検査で止まる。
_PROOF_CONTENT_TABLES = frozenset(
    {
        "proof_step",
        "proof_step_arg",
        "proof_step_subst_term",
        "proof_step_subst_prop",
        "proof_step_subst_prop_param",
    }
)
PROOF_CONTENT_GUARDS = tuple(
    spec.name
    for spec in TIER_A_TRIGGER_SPECS
    if spec.table in _PROOF_CONTENT_TABLES and spec.name.endswith("_draft_only")
)

# Lean の型検査のエラーは `<file>.lean:<line>:<col>: error` の形で出る。lake 自身の
# 失敗 (モジュールが見つからない等) で returncode が非 0 になっただけでは拒否と数えない。
_LEAN_ERROR = re.compile(r"\.lean:\d+:\d+: error")


def _lift_proof_content_guards(connection: sqlite3.Connection) -> None:
    """使い捨てのコピーで、proof の中身の draft-only trigger だけを外す。"""
    present = {
        row[0]
        for row in connection.execute("select name from sqlite_master where type = 'trigger'")
    }
    assert len(PROOF_CONTENT_GUARDS) == 3 * len(_PROOF_CONTENT_TABLES)
    missing = sorted(set(PROOF_CONTENT_GUARDS) - present)
    assert not missing, f"Tier A の trigger がコピーに無い: {missing}"
    for name in PROOF_CONTENT_GUARDS:
        connection.execute(f'drop trigger "{name}"')
    remaining = present - set(PROOF_CONTENT_GUARDS)
    kept = {spec.name for spec in TIER_A_TRIGGER_SPECS} - set(PROOF_CONTENT_GUARDS)
    assert kept <= remaining, f"外していない Tier A の trigger が消えた: {sorted(kept - remaining)}"


# ---------------------------------------------------------------- 対象の発見

@dataclass(frozen=True)
class Targets:
    """変異をかける対象。DB から構造で見つけるので、層が変わっても追随する。"""

    modus_ponens: int
    generalization: int
    implication_intro: int
    theorem_with_args: tuple[int, int, int, int, int] | None
    """(theorem_id, proof_id, theorem step の ord, arg_ord, 差し替え先の step の ord)"""
    term_substitution: int | None
    eigenvariable: tuple[int, int, int] | None
    """(theorem_id, gen step の ord, 前提に自由な項変数の symbol_id)"""

    @property
    def theorem_ids(self) -> list[int]:
        ids = {self.modus_ponens, self.generalization, self.implication_intro}
        if self.theorem_with_args is not None:
            ids.add(self.theorem_with_args[0])
        if self.term_substitution is not None:
            ids.add(self.term_substitution)
        if self.eigenvariable is not None:
            ids.add(self.eigenvariable[0])
        return sorted(ids)


def _closure_sizes(db: DemDatabase) -> dict[int, int]:
    edges = db.citation_edges()
    sizes: dict[int, int] = {}
    for theorem in db.theorems():
        seen = {theorem.id}
        pending = [theorem.id]
        while pending:
            for cited in edges.get(pending.pop(), set()):
                if cited not in seen:
                    seen.add(cited)
                    pending.append(cited)
        sizes[theorem.id] = len(seen)
    return sizes


# 引用閉包がこれより大きい定理は変異の対象にしない。Lean に渡す量が増えると
# ベースラインのビルドだけで数分かかり、変異テストが実用的でなくなる。
MAX_CLOSURE = 8


def _smallest(steps_by_theorem: dict[int, list], sizes: dict[int, int], predicate) -> int | None:
    """述語を満たす定理のうち、引用閉包が最小のもの。Lean の実行時間を抑える。"""
    matches = [
        theorem_id
        for theorem_id, steps in steps_by_theorem.items()
        if sizes[theorem_id] <= MAX_CLOSURE and predicate(steps)
    ]
    if not matches:
        return None
    return min(matches, key=lambda theorem_id: (sizes[theorem_id], theorem_id))


def _find_targets(database: str) -> Targets:
    with DemDatabase(database) as db:
        sizes = _closure_sizes(db)
        steps_by_theorem = {
            theorem.id: db.steps(theorem.proof_id) for theorem in db.theorems()
        }
        has = lambda kind: lambda steps: any(step.rule_kind == kind for step in steps)
        modus_ponens = _smallest(steps_by_theorem, sizes, has("modus_ponens"))
        generalization = _smallest(steps_by_theorem, sizes, has("generalization"))
        implication_intro = _smallest(steps_by_theorem, sizes, has("implication_intro"))
        theorem_with_args = _find_theorem_argument_target(db, sizes, steps_by_theorem)
        term_substitution = _smallest(
            steps_by_theorem, sizes, lambda steps: any(step.term_substs for step in steps)
        )
        eigenvariable = _find_eigenvariable_target(db, sizes, steps_by_theorem)

    assert modus_ponens is not None, "MP を含む proof が無い"
    assert generalization is not None, "Gen を含む proof が無い"
    assert implication_intro is not None, "⇒導入を含む proof が無い"
    return Targets(
        modus_ponens=modus_ponens,
        generalization=generalization,
        implication_intro=implication_intro,
        theorem_with_args=theorem_with_args,
        term_substitution=term_substitution,
        eigenvariable=eigenvariable,
    )


def _find_theorem_argument_target(
    db: DemDatabase, sizes: dict[int, int], steps_by_theorem: dict[int, list]
) -> tuple[int, int, int, int, int] | None:
    """引数つき theorem step の引数と、その差し替え先の step を一緒に探す。

    差し替え先は、その step より前にあり、仮定 step でなく、結論の式が元の引数と
    異なる step に限る。同じ式の step に差し替えても proof は壊れないので、Lean が
    受理しても翻訳器の欠陥にならない。対象の定理だけを選んで最初の引数で差し替え先を
    探すと、差し替え先が無いことがあり、変異が skip されて検査が抜けていた。
    """
    candidates: list[tuple[int, int, int, int, int, int]] = []
    for theorem in db.theorems():
        if sizes[theorem.id] > MAX_CLOSURE:
            continue
        steps = steps_by_theorem[theorem.id]
        by_ord = {step.ord: step for step in steps}
        for step in steps:
            if step.kind != "theorem":
                continue
            for arg_ord, referenced in enumerate(step.arg_step_ords):
                conclusion = by_ord[referenced].conclusion_formula_id
                others = [
                    other.ord
                    for other in steps
                    if other.ord < step.ord
                    and other.kind != "assumption"
                    and other.conclusion_formula_id != conclusion
                ]
                if others:
                    candidates.append(
                        (
                            sizes[theorem.id],
                            theorem.id,
                            step.ord,
                            arg_ord,
                            max(others),
                            theorem.proof_id,
                        )
                    )
                    break
    if not candidates:
        return None
    _, theorem_id, step_ord, arg_ord, other_ord, proof_id = min(candidates)
    return theorem_id, proof_id, step_ord, arg_ord, other_ord


def _find_eigenvariable_target(
    db: DemDatabase, sizes: dict[int, int], steps_by_theorem: dict[int, list]
) -> tuple[int, int, int] | None:
    """Gen 変数が本体に現れ、本体が項変数を含む前提に依存する proof を探す。

    そこで Gen 変数をその項変数に差し替えると固有変数条件の違反になる。
    """
    from scripts.backtest.formula import free_symbol_ids, parse

    symbols = db.symbols()
    candidates: list[tuple[int, int, int, int]] = []
    for theorem in db.theorems():
        if not theorem.premise_formula_ids or sizes[theorem.id] > MAX_CLOSURE:
            continue
        steps = steps_by_theorem[theorem.id]
        premise_deps = _premise_dependencies(steps)
        for step in steps:
            if step.rule_kind != "generalization":
                continue
            body_ord = step.arg_step_ords[0]
            body = next(body for body in steps if body.ord == body_ord)
            body_node = parse(db.formula_tokens(body.conclusion_formula_id), symbols)
            if step.gen_variable_symbol_id not in free_symbol_ids(body_node, symbols):
                continue
            for premise_ord in sorted(premise_deps[body_ord]):
                formula_id = theorem.premise_formula_ids[premise_ord]
                node = parse(db.formula_tokens(formula_id), symbols)
                for symbol_id in sorted(free_symbol_ids(node, symbols)):
                    if symbols[symbol_id].type_name == "項型自由変数記号":
                        candidates.append((sizes[theorem.id], theorem.id, step.ord, symbol_id))
                        break
    if not candidates:
        return None
    _, theorem_id, step_ord, symbol_id = min(candidates)
    return theorem_id, step_ord, symbol_id


def _premise_dependencies(steps) -> dict[int, frozenset[int]]:
    deps: dict[int, frozenset[int]] = {}
    for step in steps:
        if step.kind == "premise":
            deps[step.ord] = frozenset({step.premise_ord})
        elif step.arg_step_ords:
            deps[step.ord] = frozenset().union(*(deps[ord_] for ord_ in step.arg_step_ords))
        else:
            deps[step.ord] = frozenset()
    return deps


# ---------------------------------------------------------------- Lean 実行

@dataclass
class Project:
    root: Path
    pristine_database: Path
    targets: Targets

    @property
    def theorem_ids(self) -> list[int]:
        return self.targets.theorem_ids

    def export(self, database: Path) -> None:
        export_lean.main(
            [
                "--db",
                str(database),
                "--out",
                str(self.root),
                "--theorems",
                ",".join(str(theorem_id) for theorem_id in self.theorem_ids),
            ]
        )

    def _run(self, arguments: list[str]) -> subprocess.CompletedProcess[str]:
        assert LAKE is not None
        return subprocess.run(
            [LAKE, *arguments],
            cwd=self.root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def build(self) -> subprocess.CompletedProcess[str]:
        return self._run(["build"])

    def check(self) -> subprocess.CompletedProcess[str]:
        """生成された定理モジュールだけを型検査する。語彙と公理の olean は再利用する。"""
        modules = sorted((self.root / "Dem" / "Theorems").glob("*.lean"))
        assert modules, "定理モジュールが生成されていない"
        failures: list[str] = []
        for module in modules:
            result = self._run(["env", "lean", str(module.relative_to(self.root))])
            if result.returncode != 0:
                failures.append(result.stdout + result.stderr)
        return subprocess.CompletedProcess(
            args=[], returncode=1 if failures else 0, stdout="\n".join(failures), stderr=""
        )

    def with_mutation(self, mutate: Callable[[sqlite3.Connection], None]) -> Path:
        mutated = self.root.parent / "mutated.db"
        if mutated.exists():
            mutated.unlink()
        shutil.copy(self.pristine_database, mutated)
        assert mutated.resolve() != self.pristine_database.resolve()
        connection = sqlite3.connect(mutated)
        try:
            _lift_proof_content_guards(connection)
            mutate(connection)
            connection.commit()
        finally:
            connection.close()
        # 保護を外したのはコピーだけで、基準の DB には trigger が残っている。
        pristine = sqlite3.connect(self.pristine_database)
        try:
            kept = {
                row[0]
                for row in pristine.execute(
                    "select name from sqlite_master where type = 'trigger'"
                )
            }
        finally:
            pristine.close()
        assert set(PROOF_CONTENT_GUARDS) <= kept
        self.export(mutated)
        return mutated


def _add_eigenvariable_target(seeded_session: Session) -> None:
    from dem.api import DemServices
    from dem.types import (
        AxiomStepInput, GenStepInput, MPStepInput, PremiseStepInput,
        PropSubst, Substitution, Token,
    )

    dem = DemServices(seeded_session)
    x = dem.symbols.get_by_name("x")
    y = dem.symbols.get_by_name("y")
    equality = dem.symbols.get_by_role("equality")
    premise = dem.formulas.register([
        Token(symbol_id=equality.id), Token(symbol_id=x.id), Token(symbol_id=x.id),
    ])
    other = dem.formulas.register([
        Token(symbol_id=equality.id), Token(symbol_id=y.id), Token(symbol_id=y.id),
    ])
    implication = dem.symbols.get_by_role("implication")
    universal = dem.symbols.get_by_role("universal_quantifier")
    goal = dem.formulas.register([
        Token(symbol_id=universal.id), Token(symbol_id=implication.id),
        Token(symbol_id=equality.id), Token(de_bruijn_index=0), Token(de_bruijn_index=0),
        *dem.proofs._tokens_for_formula(premise.id),
    ])
    theorem = dem.theorems.register(
        "eigenvariable mutation target", goal.id, [premise.id], namespace="test.backtest",
    )
    proof = dem.proofs.create_proof(theorem.id)
    dem.proofs.add_step(proof.id, PremiseStepInput(0))
    substitution = Substitution(prop_substs=(
        PropSubst(dem.symbols.get_by_name("φ").id, premise.id),
        PropSubst(dem.symbols.get_by_name("ψ").id, other.id),
    ))
    dem.proofs.add_step(proof.id, AxiomStepInput(
        dem.axioms.get_by_name("hilbert_k").id, substitution,
    ))
    dem.proofs.add_step(proof.id, MPStepInput(0, 1))
    dem.proofs.add_step(proof.id, GenStepInput(2, y.id))
    dem.proofs.validate(proof.id)
    seeded_session.commit()


@pytest.fixture(scope="module")
def project(seeded_session: Session, tmp_path_factory: pytest.TempPathFactory) -> Project:
    """変異のベースラインを作る。ここが通ることが正のコントロールでもある。"""
    _add_eigenvariable_target(seeded_session)
    url = seeded_session.get_bind().url
    assert url.database is not None
    workspace = tmp_path_factory.mktemp("backtest")
    pristine = workspace / "pristine.db"
    shutil.copy(url.database, pristine)

    root = workspace / "lean"
    root.mkdir()
    for name in ("lakefile.toml", "lean-toolchain"):
        shutil.copy(SKELETON / name, root / name)
    (root / "Dem").mkdir()
    shutil.copy(SKELETON / "Dem" / "Prelude.lean", root / "Dem" / "Prelude.lean")

    instance = Project(
        root=root, pristine_database=pristine, targets=_find_targets(str(pristine))
    )
    assert instance.targets.eigenvariable is not None
    print(f"mutation targets: {instance.targets}")
    instance.export(pristine)
    result = instance.build()
    assert result.returncode == 0, f"baseline build failed:\n{result.stdout}{result.stderr}"
    return instance


def _assert_rejected(project: Project, mutate: Callable[[sqlite3.Connection], None]) -> None:
    project.with_mutation(mutate)
    try:
        result = project.check()
        assert result.returncode != 0, "Lean が壊れた proof を受理した"
        errors = [line for line in result.stdout.splitlines() if _LEAN_ERROR.search(line)]
        assert errors, f"Lean の型エラーではない理由で失敗した:\n{result.stdout}"
        print(f"Lean rejected the mutation: {errors[0]}")
    finally:
        project.export(project.pristine_database)


# ---------------------------------------------------------------- 変異 1〜8

def test_baseline_typechecks(project: Project) -> None:
    result = project.check()
    assert result.returncode == 0, result.stdout


def test_swapped_modus_ponens_arguments_are_rejected(project: Project) -> None:
    theorem_id = project.targets.modus_ponens
    def mutate(connection: sqlite3.Connection) -> None:
        proof_id, step_ord = _first_step(connection, theorem_id, rule="modus_ponens")
        # arg_ord は主キーなので直接入れ替えると衝突する。参照先の方を交換する。
        referenced = [
            row[0]
            for row in connection.execute(
                "select referenced_step_ord from proof_step_arg"
                " where proof_id = ? and step_ord = ? order by arg_ord",
                (proof_id, step_ord),
            )
        ]
        assert len(referenced) == 2
        for arg_ord, value in enumerate(reversed(referenced)):
            connection.execute(
                "update proof_step_arg set referenced_step_ord = ?"
                " where proof_id = ? and step_ord = ? and arg_ord = ?",
                (value, proof_id, step_ord, arg_ord),
            )

    _assert_rejected(project, mutate)


def test_retargeted_theorem_argument_is_rejected(project: Project) -> None:
    target = project.targets.theorem_with_args
    if target is None:
        pytest.skip("差し替え先のある引数つき theorem step を持つ proof がこの層に無い")
    _, proof_id, step_ord, arg_ord, other_ord = target

    def mutate(connection: sqlite3.Connection) -> None:
        changed = connection.execute(
            "update proof_step_arg set referenced_step_ord = ?"
            " where proof_id = ? and step_ord = ? and arg_ord = ?"
            " and referenced_step_ord != ?",
            (other_ord, proof_id, step_ord, arg_ord, other_ord),
        ).rowcount
        assert changed == 1, "theorem step の引数を差し替えられなかった"

    _assert_rejected(project, mutate)


def test_retargeted_term_substitution_is_rejected(project: Project) -> None:
    theorem_id = project.targets.term_substitution
    if theorem_id is None:
        pytest.skip("項代入を持つ proof がこの層に無い")

    def mutate(connection: sqlite3.Connection) -> None:
        row = connection.execute(
            """
            select t.proof_id, t.step_ord, t.source_symbol_id, t.target_formula_id
              from proof_step_subst_term t
              join proof p on p.id = t.proof_id
             where p.theorem_id = ? order by t.step_ord limit 1
            """,
            (theorem_id,),
        ).fetchone()
        proof_id, step_ord, source, target = row
        replacement = connection.execute(
            # 差し替え先は最小の式にする。巨大な式に差し替えると Lean が拒否するまでに
            # 何分もかかり、テストが実用にならない。
            "select id from formula where formula_type_id ="
            " (select formula_type_id from formula where id = ?) and id != ?"
            " order by token_count, id limit 1",
            (target, target),
        ).fetchone()
        if replacement is None:
            pytest.skip("差し替え先の項が無い")
        connection.execute(
            "update proof_step_subst_term set target_formula_id = ?"
            " where proof_id = ? and step_ord = ? and source_symbol_id = ?",
            (replacement[0], proof_id, step_ord, source),
        )

    _assert_rejected(project, mutate)


def test_retargeted_generalization_variable_is_rejected(project: Project) -> None:
    theorem_id = project.targets.generalization
    def mutate(connection: sqlite3.Connection) -> None:
        proof_id, step_ord = _first_step(connection, theorem_id, rule="generalization")
        current = connection.execute(
            "select gen_variable_symbol_id from proof_step where proof_id = ? and ord = ?",
            (proof_id, step_ord),
        ).fetchone()[0]
        other = connection.execute(
            """
            select s.id from symbol s join symbol_type st on st.id = s.symbol_type_id
             where st.name = '項型自由変数記号' and s.id != ? order by s.id limit 1
            """,
            (current,),
        ).fetchone()
        connection.execute(
            "update proof_step set gen_variable_symbol_id = ? where proof_id = ? and ord = ?",
            (other[0], proof_id, step_ord),
        )

    _assert_rejected(project, mutate)


def test_generalizing_over_a_premise_variable_is_rejected(project: Project) -> None:
    """固有変数条件の違反。Lean はこれを型不一致として弾く (設計 §5.3)。"""
    target = project.targets.eigenvariable
    if target is None:
        pytest.skip("前提に依存する Gen を持つ proof がこの層に無い")
    theorem_id, step_ord, symbol_id = target

    def mutate(connection: sqlite3.Connection) -> None:
        proof_id = connection.execute(
            "select id from proof where theorem_id = ? and status = 'verified' order by id limit 1",
            (theorem_id,),
        ).fetchone()[0]
        connection.execute(
            "update proof_step set gen_variable_symbol_id = ? where proof_id = ? and ord = ?",
            (symbol_id, proof_id, step_ord),
        )

    _assert_rejected(project, mutate)


def test_retargeted_implication_intro_assumption_is_rejected(project: Project) -> None:
    theorem_id = project.targets.implication_intro
    def mutate(connection: sqlite3.Connection) -> None:
        proof_id, step_ord = _first_step(connection, theorem_id, rule="implication_intro")
        other = connection.execute(
            "select ord from proof_step where proof_id = ? and ord < ? and step_kind != 'assumption'"
            " order by ord desc limit 1",
            (proof_id, step_ord),
        ).fetchone()
        if other is None:
            pytest.skip("差し替え先の step が無い")
        connection.execute(
            "update proof_step_arg set referenced_step_ord = ?"
            " where proof_id = ? and step_ord = ? and arg_ord = 0",
            (other[0], proof_id, step_ord),
        )

    _assert_rejected(project, mutate)


def test_undischarged_assumption_is_rejected(project: Project) -> None:
    """⇒導入を落として仮定を開いたままにすると、最終 step の型が定理と一致しない。"""
    theorem_id = project.targets.implication_intro
    def mutate(connection: sqlite3.Connection) -> None:
        proof_id, step_ord = _first_step(connection, theorem_id, rule="implication_intro")
        # ⇒導入を MP に見せかけず、単に本体をそのまま結論とする step へ縮退させる。
        body = connection.execute(
            "select referenced_step_ord from proof_step_arg"
            " where proof_id = ? and step_ord = ? and arg_ord = 1",
            (proof_id, step_ord),
        ).fetchone()[0]
        connection.execute(
            "delete from proof_step_arg where proof_id = ? and step_ord = ? and arg_ord = 0",
            (proof_id, step_ord),
        )
        connection.execute(
            "update proof_step_arg set arg_ord = 0"
            " where proof_id = ? and step_ord = ? and arg_ord = 1",
            (proof_id, step_ord),
        )
        connection.execute(
            "update proof_step set inference_rule_id ="
            " (select id from inference_rule where kind = 'generalization'),"
            " gen_variable_symbol_id ="
            " (select s.id from symbol s join symbol_type st on st.id = s.symbol_type_id"
            "   where st.name = '項型自由変数記号' order by s.id limit 1)"
            " where proof_id = ? and ord = ?",
            (proof_id, step_ord),
        )
        assert body is not None

    _assert_rejected(project, mutate)


def test_retargeted_step_conclusion_is_rejected(project: Project) -> None:
    theorem_id = project.targets.modus_ponens
    def mutate(connection: sqlite3.Connection) -> None:
        proof_id, step_ord = _first_step(connection, theorem_id, rule="modus_ponens")
        current = connection.execute(
            "select conclusion_formula_id from proof_step where proof_id = ? and ord = ?",
            (proof_id, step_ord),
        ).fetchone()[0]
        replacement = connection.execute(
            # 差し替え先は最小の式にする。巨大な式に差し替えると Lean が拒否するまでに
            # 何分もかかり、テストが実用にならない。
            "select id from formula where formula_type_id ="
            " (select formula_type_id from formula where id = ?) and id != ?"
            " order by token_count, id limit 1",
            (current, current),
        ).fetchone()
        connection.execute(
            "update proof_step set conclusion_formula_id = ? where proof_id = ? and ord = ?",
            (replacement[0], proof_id, step_ord),
        )

    _assert_rejected(project, mutate)


def _first_step(connection: sqlite3.Connection, theorem_id: int, *, rule: str) -> tuple[int, int]:
    row = connection.execute(
        """
        select s.proof_id, s.ord from proof_step s
          join proof p on p.id = s.proof_id
          join inference_rule r on r.id = s.inference_rule_id
         where p.theorem_id = ? and p.status = 'verified' and r.kind = ?
         order by s.ord limit 1
        """,
        (theorem_id, rule),
    ).fetchone()
    assert row is not None, f"theorem {theorem_id} に {rule} の step が無い"
    return row[0], row[1]
