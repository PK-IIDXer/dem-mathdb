"""変異テスト —— 壊した proof を Lean が必ず弾くこと、および pin 切替を
`#print axioms` が検出することを公開コーパス上で固定する。

設計: `docs/design/ops/external-verification-backtest.md` §8

バックテストのバグは「壊れた proof も通ってしまう」形で現れる。翻訳器が正しいことは
Lean が通ることでは示せないので、**壊した DB で Lean が落ちること**を回帰テストにする。

Lean を使わないテストは、各変異が生成される Lean を実際に書き換えることを固定する
(変異の配線が Lean の無い環境で気付かれずに腐らないようにする)。Lean を走らせる
テストは `DEM_BACKTEST_LEAN=1` のときだけ走る。
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, fields
from functools import cache
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, make_url
from sqlalchemy.orm import Session

from dem.db.triggers import TIER_A_TRIGGER_SPECS
from scripts.backtest import check_axioms, export_lean
from scripts.backtest.dem_db import FREE_TERM_VAR, DemDatabase, Step
from scripts.backtest.formula import free_symbol_ids, parse

# 公開パッケージ全体 (proof-pinning を含む) を対象にする。
SEED_PHASE = "public_proof_pinning"

LAKE = shutil.which("lake")
SKELETON = Path("backtest/lean")

# Lean を実際に走らせるので、既定の `pytest -q` からは外す。
requires_lean = pytest.mark.skipif(
    LAKE is None or not os.environ.get("DEM_BACKTEST_LEAN"),
    reason="set DEM_BACKTEST_LEAN=1 with lake on PATH to run the Lean mutation suite",
)

# 変異は検証済みの proof の中身 (`proof_step` とその子表) を書き換える。Tier A の
# DB の保護はそれを拒否するので、使い捨ての clone の中でだけ、その trigger を外して
# から書き換える (設計 §8)。外すのは「proof の中身は draft の間だけ編集できる」
# trigger だけで、proof の status・定理の結論・前提などの保護は残す。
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
    spec
    for spec in TIER_A_TRIGGER_SPECS
    if spec.table in _PROOF_CONTENT_TABLES and spec.name.endswith("_draft_only")
)
_TIER_A_NAMES = frozenset(spec.name for spec in TIER_A_TRIGGER_SPECS)
_GUARD_NAMES = frozenset(spec.name for spec in PROOF_CONTENT_GUARDS)

# Lean の型検査のエラー。`lean` は `<file>.lean:<line>:<col>: error`、`lake build` は
# `error: <file>.lean:<line>:<col>:` の形で出す。lake 自身の失敗 (モジュールが
# 見つからない等) で returncode が非 0 になっただけでは拒否と数えない。
_LEAN_ERROR = re.compile(r"\.lean:\d+:\d+: error|^error: .*\.lean:\d+:\d+:")
# 未解決の名前は型検査の拒否ではなく、書き出しが壊れていることを意味する。
_LEAN_UNRESOLVED = re.compile(
    r"lean\.unknownIdentifier|\bunknown (?:identifier|constant)\b", re.IGNORECASE
)


# ---------------------------------------------------------------- 対象の発見


@dataclass(frozen=True)
class Target:
    """書き換える step と、差し替える値。値は発見時に確定させる。"""

    theorem_id: int
    proof_id: int
    step_ord: int
    value: tuple[int, ...] = ()


@dataclass(frozen=True)
class Targets:
    """変異をかける対象。DB から構造で見つけるので、層が変わっても追随する。"""

    modus_ponens: Target
    theorem_argument: Target
    """value = (arg_ord, 差し替え先の step の ord)"""
    term_substitution: Target
    """value = (source_symbol_id, 差し替え先の formula_id)"""
    generalization: Target
    """value = (差し替え先の変数の symbol_id,)"""
    eigenvariable: Target
    """value = (前提に自由な項変数の symbol_id,)"""
    implication_intro: Target
    """value = (差し替え先の step の ord,)"""
    undischarged: Target
    """value = (Gen に見せかけるときの変数の symbol_id,)"""
    step_conclusion: Target
    """value = (差し替え先の formula_id,)"""
    prop_substitution: Target
    """value = (source_symbol_id, 差し替え先の formula_id)"""
    applied_proof: Target
    """value = (別の定理の proof_id,)"""
    pin_swap: Target
    """value = (元の proof_id, 同じ定理の別の proof_id)"""

    @property
    def theorem_ids(self) -> list[int]:
        return sorted({getattr(self, item.name).theorem_id for item in fields(self)})


# 引用閉包がこれより大きい定理は変異の対象にしない。Lean に渡す量が増えると
# ベースラインのビルドだけで数分かかり、変異テストが実用的でなくなる。
MAX_CLOSURE = 12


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


class _Corpus:
    """対象探しのための読み取りキャッシュ。"""

    def __init__(self, db: DemDatabase) -> None:
        self.db = db
        self.symbols = db.symbols()
        self.theorems = {theorem.id: theorem for theorem in db.theorems()}
        sizes = _closure_sizes(db)
        self.small = sorted(
            (tid for tid in self.theorems if sizes[tid] <= MAX_CLOSURE),
            key=lambda tid: (sizes[tid], tid),
        )
        self.steps = {tid: db.steps(self.theorems[tid].proof_id) for tid in self.small}
        self.term_variables = sorted(
            symbol.id for symbol in self.symbols.values() if symbol.type_name == FREE_TERM_VAR
        )
        self._free: dict[int, frozenset[int]] = {}

    def free(self, formula_id: int) -> frozenset[int]:
        if formula_id not in self._free:
            node = parse(self.db.formula_tokens(formula_id), self.symbols)
            self._free[formula_id] = frozenset(free_symbol_ids(node, self.symbols))
        return self._free[formula_id]

    def replacement(self, formula_id: int) -> int | None:
        """同じ型で最小の別の式。自由記号は元の式の範囲に収める。

        巨大な式に差し替えると Lean が拒否するまでに何分もかかる。元に無い自由記号を
        持ち込むと「未束縛の識別子」で落ちてしまい、型検査の試験にならない。
        """
        allowed = self.free(formula_id)
        rows = self.db.connection.execute(
            text(
                "select id from formula where formula_type_id ="
                " (select formula_type_id from formula where id = :id) and id <> :id"
                " order by token_count, id"
            ),
            {"id": formula_id},
        ).all()
        return next((other for (other,) in rows if self.free(other) <= allowed), None)

    def target(self, theorem_id: int, step: Step, *value: int) -> Target:
        return Target(theorem_id, self.theorems[theorem_id].proof_id, step.ord, value)

    def steps_of(self, rule: str | None = None) -> Iterator[tuple[int, list[Step], Step]]:
        for theorem_id in self.small:
            steps = self.steps[theorem_id]
            for step in steps:
                if rule is None or step.rule_kind == rule:
                    yield theorem_id, steps, step


def _open_assumptions(
    steps: list[Step], discharge: dict[int, int | None]
) -> dict[int, frozenset[int]]:
    """step ごとの開いた仮定。`discharge` は指定 step が落とす式を差し替える。

    `None` は「何も落とさない」。変異後の proof が本当に型検査に通らないものかを
    選ぶためだけに使う。
    """
    by_ord = {step.ord: step for step in steps}
    result: dict[int, frozenset[int]] = {}
    for step in steps:
        if step.kind == "premise":
            result[step.ord] = frozenset()
        elif step.kind == "assumption":
            result[step.ord] = frozenset({step.conclusion_formula_id})
        elif step.rule_kind == "implication_intro":
            assumption_ord, body_ord = step.arg_step_ords
            dropped = discharge.get(step.ord, by_ord[assumption_ord].conclusion_formula_id)
            result[step.ord] = result[body_ord] - {dropped}
        else:
            result[step.ord] = frozenset().union(*(result[i] for i in step.arg_step_ords))
    return result


def _find_modus_ponens(corpus: _Corpus) -> Target | None:
    for theorem_id, _, step in corpus.steps_of("modus_ponens"):
        return corpus.target(theorem_id, step)
    return None


def _find_theorem_argument(corpus: _Corpus) -> Target | None:
    """引数つき theorem step の引数と、その差し替え先の step を一緒に探す。

    差し替え先は、その step より前にあり、仮定 step でなく、結論の式が元の引数と
    異なる step に限る。同じ式の step に差し替えても proof は壊れない。
    """
    for theorem_id, steps, step in corpus.steps_of():
        if step.kind != "theorem":
            continue
        by_ord = {item.ord: item for item in steps}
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
                return corpus.target(theorem_id, step, arg_ord, max(others))
    return None


def _find_term_substitution(corpus: _Corpus) -> Target | None:
    axioms = {axiom.id: axiom for axiom in corpus.db.axioms()}
    for theorem_id, _, step in corpus.steps_of():
        if step.kind != "axiom":
            continue
        for source, target in step.term_substs:
            if source not in corpus.free(axioms[step.axiom_id].formula_id):
                continue
            replacement = corpus.replacement(target)
            if replacement is not None:
                return corpus.target(theorem_id, step, source, replacement)
    return None


def _find_generalization(corpus: _Corpus) -> Target | None:
    """Gen 変数が本体に現れる step。空虚な Gen は変数を替えても意味が変わらない。"""
    for theorem_id, steps, step in corpus.steps_of("generalization"):
        body = next(item for item in steps if item.ord == step.arg_step_ords[0])
        free = corpus.free(body.conclusion_formula_id)
        if step.gen_variable_symbol_id not in free:
            continue
        others = [symbol for symbol in corpus.term_variables if symbol not in free]
        if others:
            return corpus.target(theorem_id, step, others[0])
    return None


def _premise_dependencies(steps: list[Step]) -> dict[int, frozenset[int]]:
    deps: dict[int, frozenset[int]] = {}
    for step in steps:
        if step.kind == "premise":
            deps[step.ord] = frozenset({step.premise_ord})
        else:
            deps[step.ord] = frozenset().union(*(deps[ord_] for ord_ in step.arg_step_ords))
    return deps


def _find_eigenvariable(corpus: _Corpus) -> Target | None:
    """Gen 変数が本体に現れ、本体が項変数を含む前提に依存する proof を探す。

    そこで Gen 変数をその項変数に差し替えると固有変数条件の違反になる。
    """
    for theorem_id, steps, step in corpus.steps_of("generalization"):
        theorem = corpus.theorems[theorem_id]
        if not theorem.premise_formula_ids:
            continue
        body = next(item for item in steps if item.ord == step.arg_step_ords[0])
        if step.gen_variable_symbol_id not in corpus.free(body.conclusion_formula_id):
            continue
        for premise_ord in sorted(_premise_dependencies(steps)[body.ord]):
            for symbol_id in sorted(corpus.free(theorem.premise_formula_ids[premise_ord])):
                if symbol_id in corpus.term_variables:
                    return corpus.target(theorem_id, step, symbol_id)
    return None


def _discharges(corpus: _Corpus) -> Iterator[tuple[int, list[Step], Step, int]]:
    """仮定を実際に使っている ⇒導入。空虚な導入は壊しても正しい proof のままになる。"""
    for theorem_id, steps, step in corpus.steps_of("implication_intro"):
        assumption_ord, body_ord = step.arg_step_ords
        by_ord = {item.ord: item for item in steps}
        assumed = by_ord[assumption_ord].conclusion_formula_id
        if assumed in _open_assumptions(steps, {})[body_ord]:
            yield theorem_id, steps, step, assumed


def _leaves_open(steps: list[Step], step: Step, dropped: int | None, assumed: int) -> bool:
    return assumed in _open_assumptions(steps, {step.ord: dropped})[steps[-1].ord]


def _find_implication_intro(corpus: _Corpus) -> Target | None:
    for theorem_id, steps, step, assumed in _discharges(corpus):
        for other in reversed(steps):
            if (
                other.ord < step.ord
                and other.kind != "assumption"
                and other.conclusion_formula_id != assumed
                and _leaves_open(steps, step, other.conclusion_formula_id, assumed)
            ):
                return corpus.target(theorem_id, step, other.ord)
    return None


def _find_undischarged(corpus: _Corpus) -> Target | None:
    for theorem_id, steps, step, assumed in _discharges(corpus):
        if _leaves_open(steps, step, None, assumed):
            return corpus.target(theorem_id, step, corpus.term_variables[0])
    return None


def _find_step_conclusion(corpus: _Corpus) -> Target | None:
    for theorem_id, _, step in corpus.steps_of("modus_ponens"):
        replacement = corpus.replacement(step.conclusion_formula_id)
        if replacement is not None:
            return corpus.target(theorem_id, step, replacement)
    return None


def _find_prop_substitution(corpus: _Corpus) -> Target | None:
    axioms = {axiom.id: axiom for axiom in corpus.db.axioms()}
    for theorem_id, _, step in corpus.steps_of():
        if step.kind != "axiom":
            continue
        for source, body, _ in step.prop_substs:
            if source not in corpus.free(axioms[step.axiom_id].formula_id):
                continue
            replacement = corpus.replacement(body)
            if replacement is not None:
                return corpus.target(theorem_id, step, source, replacement)
    return None


def _find_applied_proof(corpus: _Corpus) -> Target | None:
    owner = corpus.db.theorem_id_for_proof()
    for theorem_id, _, step in corpus.steps_of():
        if step.kind != "theorem":
            continue
        cited = corpus.theorems[owner[step.applied_proof_id]]
        for other_id in corpus.small:
            other = corpus.theorems[other_id]
            if (
                other.id not in (cited.id, theorem_id)
                and other.conclusion_formula_id != cited.conclusion_formula_id
                and len(other.premise_formula_ids) == len(cited.premise_formula_ids)
                and other.proof_id < corpus.theorems[theorem_id].proof_id
            ):
                return corpus.target(theorem_id, step, other.proof_id)
    return None


def _find_pin_swap(corpus: _Corpus) -> Target | None:
    """複数の証明を持つ定理を引用する証明 (例: 四重否定の縮約) を探す。

    差し替え先は、引用側がまだ使っていない公理を持ち込むものに限る。そうでないと
    `#print axioms` が変わらないことがある。
    """
    db = corpus.db
    owner = db.theorem_id_for_proof()
    verified = db.verified_proofs()
    justifications = db.definition_justifications()

    @cache
    def used(proof_id: int) -> set[int]:
        return db.axiom_closures(proof_id, justifications)[1]

    for proof in verified:
        if proof.theorem_id not in corpus.small:
            continue
        for step in db.steps(proof.proof_id):
            if step.kind != "theorem":
                continue
            cited = owner[step.applied_proof_id]
            for sibling in verified:
                if (
                    sibling.theorem_id == cited
                    and sibling.proof_id != step.applied_proof_id
                    and used(sibling.proof_id) - used(proof.proof_id)
                ):
                    return Target(
                        proof.theorem_id,
                        proof.proof_id,
                        step.ord,
                        (step.applied_proof_id, sibling.proof_id),
                    )
    return None


def _find_targets(database: str) -> Targets:
    finders = {
        "modus_ponens": _find_modus_ponens,
        "theorem_argument": _find_theorem_argument,
        "term_substitution": _find_term_substitution,
        "generalization": _find_generalization,
        "eigenvariable": _find_eigenvariable,
        "implication_intro": _find_implication_intro,
        "undischarged": _find_undischarged,
        "step_conclusion": _find_step_conclusion,
        "prop_substitution": _find_prop_substitution,
        "applied_proof": _find_applied_proof,
        "pin_swap": _find_pin_swap,
    }
    with DemDatabase(database) as db:
        corpus = _Corpus(db)
        found = {name: finder(corpus) for name, finder in finders.items()}
    missing = sorted(name for name, target in found.items() if target is None)
    assert not missing, f"変異の対象が見つからない: {missing}"
    return Targets(**found)


# ---------------------------------------------------------------- 変異 1〜11


def _update_one(connection: Connection, sql: str, target: Target, **params: int) -> None:
    changed = connection.execute(
        text(sql), {"p": target.proof_id, "s": target.step_ord, **params}
    ).rowcount
    assert changed == 1, sql


def _swap_modus_ponens(connection: Connection, target: Target) -> None:
    # arg_ord は主キーなので直接入れ替えると衝突する。参照先の方を交換する。
    referenced = connection.scalars(
        text(
            "select referenced_step_ord from proof_step_arg"
            " where proof_id = :p and step_ord = :s order by arg_ord"
        ),
        {"p": target.proof_id, "s": target.step_ord},
    ).all()
    assert len(referenced) == 2 and referenced[0] != referenced[1]
    for arg_ord, value in enumerate(reversed(referenced)):
        _update_one(
            connection,
            "update proof_step_arg set referenced_step_ord = :value"
            " where proof_id = :p and step_ord = :s and arg_ord = :arg",
            target,
            value=value,
            arg=arg_ord,
        )


def _retarget_theorem_argument(connection: Connection, target: Target) -> None:
    arg_ord, other_ord = target.value
    _update_one(
        connection,
        "update proof_step_arg set referenced_step_ord = :other"
        " where proof_id = :p and step_ord = :s and arg_ord = :arg"
        " and referenced_step_ord <> :other",
        target,
        other=other_ord,
        arg=arg_ord,
    )


def _retarget_term_substitution(connection: Connection, target: Target) -> None:
    source, replacement = target.value
    _update_one(
        connection,
        "update proof_step_subst_term set target_formula_id = :formula"
        " where proof_id = :p and step_ord = :s and source_symbol_id = :source",
        target,
        formula=replacement,
        source=source,
    )


def _retarget_gen_variable(connection: Connection, target: Target) -> None:
    (symbol,) = target.value
    _update_one(
        connection,
        "update proof_step set gen_variable_symbol_id = :symbol"
        " where proof_id = :p and ord = :s and gen_variable_symbol_id <> :symbol",
        target,
        symbol=symbol,
    )


def _retarget_discharged_assumption(connection: Connection, target: Target) -> None:
    (other_ord,) = target.value
    _update_one(
        connection,
        "update proof_step_arg set referenced_step_ord = :other"
        " where proof_id = :p and step_ord = :s and arg_ord = 0",
        target,
        other=other_ord,
    )


def _leave_assumption_undischarged(connection: Connection, target: Target) -> None:
    """⇒導入を落として仮定を開いたままにすると、最終 step の型が定理と一致しない。"""
    (symbol,) = target.value
    where = " where proof_id = :p and step_ord = :s"
    _update_one(connection, "delete from proof_step_arg" + where + " and arg_ord = 0", target)
    _update_one(
        connection,
        "update proof_step_arg set arg_ord = 0" + where + " and arg_ord = 1",
        target,
    )
    _update_one(
        connection,
        "update proof_step set inference_rule_id ="
        " (select id from inference_rule where kind = 'generalization'),"
        " gen_variable_symbol_id = :symbol where proof_id = :p and ord = :s",
        target,
        symbol=symbol,
    )


def _retarget_step_conclusion(connection: Connection, target: Target) -> None:
    (formula,) = target.value
    _update_one(
        connection,
        "update proof_step set conclusion_formula_id = :formula"
        " where proof_id = :p and ord = :s",
        target,
        formula=formula,
    )


def _retarget_prop_substitution(connection: Connection, target: Target) -> None:
    source, replacement = target.value
    _update_one(
        connection,
        "update proof_step_subst_prop set body_formula_id = :formula"
        " where proof_id = :p and step_ord = :s and source_symbol_id = :source",
        target,
        formula=replacement,
        source=source,
    )


def _cite_proof(connection: Connection, target: Target) -> None:
    """`value` の最後が差し替え先の proof。"""
    _update_one(
        connection,
        "update proof_step set applied_proof_id = :cited"
        " where proof_id = :p and ord = :s and applied_proof_id <> :cited",
        target,
        cited=target.value[-1],
    )


# 名前は `Targets` の field 名と一致させる。
TYPE_ERROR_MUTANTS: dict[str, Callable[[Connection, Target], None]] = {
    "modus_ponens": _swap_modus_ponens,
    "theorem_argument": _retarget_theorem_argument,
    "term_substitution": _retarget_term_substitution,
    "generalization": _retarget_gen_variable,
    "eigenvariable": _retarget_gen_variable,  # 固有変数条件の違反 (設計 §5.3)
    "implication_intro": _retarget_discharged_assumption,
    "undischarged": _leave_assumption_undischarged,
    "step_conclusion": _retarget_step_conclusion,
    "prop_substitution": _retarget_prop_substitution,
    "applied_proof": _cite_proof,
}
# 型検査は通るが、依存公理が変わる変異。
MUTANTS = {**TYPE_ERROR_MUTANTS, "pin_swap": _cite_proof}


# ---------------------------------------------------------------- clone と export


@dataclass
class Pristine:
    factory: object
    url: str
    targets: Targets


def _trigger_names(url: str) -> set[str]:
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            return set(
                connection.scalars(text("select tgname from pg_trigger where not tgisinternal"))
            )
    finally:
        engine.dispose()


@contextmanager
def with_mutation(pristine: Pristine, name: str) -> Iterator[str]:
    """基準の DB を複製し、proof の中身の guard だけを外して壊した DB の URL を返す。"""
    factory = pristine.factory
    tag = f"mut_{uuid.uuid4().hex[:8]}"
    try:
        database = factory._worker_database(tag, make_url(pristine.url).database)
        url = factory.admin_url.set(database=database).render_as_string(hide_password=False)
        engine = create_engine(url)
        try:
            with engine.begin() as connection:
                for spec in PROOF_CONTENT_GUARDS:
                    connection.exec_driver_sql(f"DROP TRIGGER {spec.name} ON {spec.table}")
                MUTANTS[name](connection, getattr(pristine.targets, name))
        finally:
            engine.dispose()
        assert len(PROOF_CONTENT_GUARDS) == 3 * len(_PROOF_CONTENT_TABLES)
        assert _TIER_A_NAMES & _trigger_names(url) == _TIER_A_NAMES - _GUARD_NAMES
        # 保護を外したのは複製だけで、基準の DB には全部残っている。
        assert _TIER_A_NAMES <= _trigger_names(pristine.url)
        yield url
    finally:
        factory.drop_worker_database(tag)


def _export(url: str, out: Path, targets: Targets) -> dict[str, str]:
    """対象の定理を書き出し、生成物をファイル名 → 内容で返す。"""
    export_lean.main(
        [
            "--database-url", url,
            "--out", str(out),
            "--theorems", ",".join(str(theorem_id) for theorem_id in targets.theorem_ids),
        ]
    )
    return {
        path.relative_to(out).as_posix(): path.read_text(encoding="utf-8")
        for path in [*sorted((out / "Dem").rglob("*.lean")), out / "AxiomCheck.lean"]
        if path.name != "Prelude.lean"
    }


def _declaration(files: dict[str, str], proof_id: int) -> str:
    source = "\n".join(files[name] for name in sorted(files))
    match = re.search(rf"^theorem dem_p{proof_id} .*?(?=\n\n|\Z)", source, re.M | re.S)
    assert match is not None, f"dem_p{proof_id} が生成されていない"
    return match.group(0)


def _used_axioms(url: str, proof_id: int) -> set[int]:
    with DemDatabase(url) as db:
        assert proof_id in {proof.proof_id for proof in db.verified_proofs()}
        return db.axiom_closures(proof_id, db.definition_justifications())[1]


def _add_eigenvariable_target(session: Session) -> None:
    from dem.api import DemServices
    from dem.types import (
        AxiomStepInput, GenStepInput, MPStepInput, PremiseStepInput,
        PropSubst, Substitution, Token,
    )

    dem = DemServices(session)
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
    session.commit()


@pytest.fixture(scope="module")
def pristine(seed_snapshot_factory) -> Iterator[Pristine]:
    """固有変数の対象を足した基準の DB。複製元にするので接続は残さない。"""
    with seed_snapshot_factory.writable_clone_url(SEED_PHASE) as url:
        engine = create_engine(url)
        try:
            with Session(engine) as session:
                _add_eigenvariable_target(session)
        finally:
            engine.dispose()
        yield Pristine(seed_snapshot_factory.postgresql, url, _find_targets(url))


@pytest.fixture(scope="module")
def baseline_export(
    pristine: Pristine, tmp_path_factory: pytest.TempPathFactory
) -> dict[str, str]:
    return _export(pristine.url, tmp_path_factory.mktemp("baseline"), pristine.targets)


# ---------------------------------------------------------------- Lean を使わないテスト


def test_lean_error_pattern_accepts_type_errors_only() -> None:
    assert _LEAN_ERROR.search("Dem/Theorems/T000.lean:12:4: error: Type mismatch")
    assert _LEAN_ERROR.search("error: Dem/Theorems/T001.lean:12:4: Type mismatch")
    assert not _LEAN_ERROR.search("error: unknown module prefix 'Dem'")
    assert not _LEAN_ERROR.search("error: Lean exited with code 1")
    assert not _LEAN_ERROR.search("Dem/Theorems/T000.lean:12:4: warning: unused variable")


def test_lean_unresolved_pattern_detects_broken_exports() -> None:
    assert _LEAN_UNRESOLVED.search(
        "Dem/Theorems/T000.lean:2:27: error(lean.unknownIdentifier): Unknown constant `dem_p0`"
    )
    assert _LEAN_UNRESOLVED.search(
        "error: Dem/Theorems/T001.lean:2:27: Unknown identifier `dem_s0`"
    )
    assert not _LEAN_UNRESOLVED.search("Dem/Theorems/T000.lean:12:4: error: Type mismatch")


@pytest.mark.parametrize("name", MUTANTS)
def test_mutant_changes_the_exported_lean(
    pristine: Pristine, baseline_export: dict[str, str], tmp_path: Path, name: str
) -> None:
    target = getattr(pristine.targets, name)
    with with_mutation(pristine, name) as url:
        mutated = _export(url, tmp_path / "mutated", pristine.targets)
        if name == "pin_swap":
            after = _used_axioms(url, target.proof_id)
            before = _used_axioms(pristine.url, target.proof_id)
            assert after - before
    assert _declaration(mutated, target.proof_id) != _declaration(
        baseline_export, target.proof_id
    )
    assert _export(pristine.url, tmp_path / "pristine", pristine.targets) == baseline_export


# ---------------------------------------------------------------- Lean 実行


@dataclass
class Project:
    root: Path
    pristine: Pristine

    def export(self, url: str) -> None:
        _export(url, self.root, self.pristine.targets)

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
        """生成された定理モジュールを型検査する。語彙と公理の olean は再利用する。"""
        modules = sorted((self.root / "Dem" / "Theorems").glob("*.lean"))
        assert modules, "定理モジュールが生成されていない"
        if len(modules) > 1:
            # モジュールは鎖で import し合うので、古い olean を使わないように build する。
            return self.build()
        return self._run(["env", "lean", str(modules[0].relative_to(self.root))])


@pytest.fixture(scope="module")
def project(pristine: Pristine, tmp_path_factory: pytest.TempPathFactory) -> Project:
    """変異のベースラインを作る。ここが通ることが正のコントロールでもある。"""
    root = tmp_path_factory.mktemp("backtest") / "lean"
    (root / "Dem").mkdir(parents=True)
    for name in ("lakefile.toml", "lean-toolchain"):
        shutil.copy(SKELETON / name, root / name)
    shutil.copy(SKELETON / "Dem" / "Prelude.lean", root / "Dem" / "Prelude.lean")

    instance = Project(root=root, pristine=pristine)
    print(f"mutation targets: {pristine.targets}")
    instance.export(pristine.url)
    result = instance.build()
    assert result.returncode == 0, f"baseline build failed:\n{result.stdout}{result.stderr}"
    return instance


@requires_lean
def test_baseline_typechecks(project: Project) -> None:
    result = project.check()
    assert result.returncode == 0, result.stdout + result.stderr


@requires_lean
@pytest.mark.parametrize("name", TYPE_ERROR_MUTANTS)
def test_mutant_is_rejected_by_lean(project: Project, name: str) -> None:
    with with_mutation(project.pristine, name) as url:
        project.export(url)
        try:
            result = project.check()
            output = result.stdout + result.stderr
            assert result.returncode != 0, "Lean が壊れた proof を受理した"
            assert not _LEAN_UNRESOLVED.search(output), f"書き出しに未解決の名前がある:\n{output}"
            errors = [line for line in output.splitlines() if _LEAN_ERROR.search(line)]
            assert errors, f"Lean の型エラーではない理由で失敗した:\n{output}"
            print(f"Lean rejected the mutation: {errors[0]}")
        finally:
            project.export(project.pristine.url)


@requires_lean
def test_sibling_proof_pin_changes_lean_axioms(project: Project) -> None:
    """同じ定理の別証明へ引用を差し替えると、型検査は通るが `#print axioms` が変わる。"""
    target = project.pristine.targets.pin_swap
    proof_id = target.proof_id
    before = _used_axioms(project.pristine.url, proof_id)

    with with_mutation(project.pristine, "pin_swap") as url:
        after = _used_axioms(url, proof_id)
        project.export(url)
        try:
            build = project.build()
            assert build.returncode == 0, f"{build.stdout}{build.stderr}"
            output = check_axioms.run_lean(project.root)
            reported = check_axioms.parse_lean_output(output)[proof_id]
            assert reported == after
            assert reported != before
            # 基準の DB と照合すれば不一致になり、変異後の DB とは一致する。
            against_pristine = check_axioms.check_output(project.pristine.url, output)
            assert any(
                message.startswith(f"proof {proof_id}:")
                for message in against_pristine.mismatches
            )
            assert check_axioms.check_output(url, output).mismatches == []
        finally:
            project.export(project.pristine.url)
            project.build()
