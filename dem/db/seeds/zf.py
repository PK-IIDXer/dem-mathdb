"""Shared, atom-compatible ZF data; birth identities predate this namespace."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from dem.db.models import Axiom, AxiomRecord, Definition, Formula, Namespace, Symbol
from dem.db.seed_labels import definition_axiom_name
from dem.identity import new_entity_public_id
from dem.services.axiom import AxiomService
from dem.services.definition import DefinitionPublicIdKeys, DefinitionService
from dem.services.formula import FormulaService, compute_hash
from dem.services.symbol import SymbolService
from dem.types import FunctionDefinitionInput, SymbolTypeName

ZF_NAMESPACE = "dem.zf"
ZF_BIRTH_NAMESPACE = "dem.lean.foundation"
ZF_CONTENT_VERSION = "dem.lean.foundation@2.1.0"
IS_SET = "IsSet"
COMPREHENSION = "{|}"
EMPTY = "∅"
EMPTY_LATEX = r"\emptyset"
_EMPTY_BIRTH_NAME = "∅[zf]"
_EMPTY_BODY = "{|} x. ⊥"
_EMPTY_KEY = f"{ZF_BIRTH_NAMESPACE}::{_EMPTY_BIRTH_NAME}"
_EMPTY_AXIOM_KEY = f"{ZF_BIRTH_NAMESPACE}::{definition_axiom_name(_EMPTY_BIRTH_NAME)}"
_THEORY = ("Leanの土台（選択なし）", "Leanの土台")

@dataclass(frozen=True)
class ZFAxiom:
    name: str
    text: str
    jech: str
    reason: str
    relation: str
    strength: str


COMMON_ZF_AXIOMS = (
    ZFAxiom(
        'ZF集合元性公理',
        '∀ a. IsSet(a) → (∃ b. a ∈ b)',
        '§12.6',
        '集合は何かの元になれる。2026-11-04に承認された追加',
        '元性への一方向。原子を除く逆方向は純粋性に分ける',
        '原子を許すZFの共通部分。IsSetを全真にする反例を排除する',
    ),
    ZFAxiom(
        'ZF外延性公理',
        '∀ x. ∀ y. IsSet(x) → IsSet(y) → (∀ z. (z ∈ x ↔ z ∈ y)) → x = y',
        '1.1',
        '集合どうしの同一性を、原子も含むすべての元で判定する',
        '集合に限る外延性。純粋性を前提としない',
        '原子を許すZFの共通部分。論理だけからは導かれない',
    ),
    ZFAxiom(
        'ZF内包項所属公理図式',
        'IsSet(({|} x. φ¹(x))) → (∀ a. (a ∈ ({|} x. φ¹(x)) ↔ ((∃ b. a ∈ b) ∧ φ¹(a))))',
        '§11',
        '内包項が集合の場合の所属を特徴づける',
        '元になれる対象だけを集める。無制限の集合内包ではない',
        '原子を許すZFの共通部分。論理だけからは導かれない',
    ),
    ZFAxiom(
        'ZF内包項外延性公理図式',
        '(∀ x. (φ¹(x) ↔ ψ¹(x))) → ({|} x. φ¹(x)) = ({|} x. ψ¹(x))',
        '§11',
        '同値な条件で作る内包項を同一視する',
        '空集合等の明示的な定義を使うための項の外延性',
        '原子を許すZFの共通部分。論理だけからは導かれない',
    ),
    ZFAxiom(
        'ZF分出公理図式',
        '∀ a. IsSet(a) → IsSet(({|} x. (x ∈ a ∧ φ¹(x))))',
        '1.3',
        '集合から条件に従い分出した内包項の集合性',
        '対象の図式として任意の式とパラメータを許す',
        '原子を許すZFの共通部分。論理だけからは導かれない',
    ),
    ZFAxiom(
        'ZF対公理',
        '∀ a. ∀ b. IsSet(({|} x. (x = a ∨ x = b)))',
        '1.2',
        '原子を含む対の集合性',
        '非元の入力は内包項の元条件で除かれる',
        '原子を許すZFの共通部分。論理だけからは導かれない',
    ),
    ZFAxiom(
        'ZF和集合公理',
        '∀ a. IsSet(a) → IsSet(({|} x. (∃ w. (w ∈ a ∧ x ∈ w))))',
        '1.4',
        '集合の元の和を集めた内包項の集合性',
        '原子は元を持たず和に寄与しない',
        '原子を許すZFの共通部分。論理だけからは導かれない',
    ),
    ZFAxiom(
        'ZF冪集合公理',
        '∀ a. IsSet(a) → IsSet(({|} x. (IsSet(x) ∧ (∀ w. (w ∈ x → w ∈ a)))))',
        '1.5',
        '集合である部分集合を集める冪の集合性',
        '集合でない対象を冪の候補に含めない',
        '原子を許すZFの共通部分。論理だけからは導かれない',
    ),
    ZFAxiom(
        'ZF無限公理',
        '∃ u. (IsSet(u) ∧ (∅ ∈ u ∧ (∀ z. (z ∈ u → ({|} w. (w ∈ z ∨ w = z)) ∈ u))))',
        '1.6',
        '空集合と後続者について閉じた集合の存在',
        '集合の存在を前提から取り出す無限公理',
        '原子を許すZFの共通部分。論理だけからは導かれない',
    ),
    ZFAxiom(
        'ZF置換公理図式',
        '∀ a. IsSet(a) → (∀ x. (x ∈ a → (∃ y. ((∃ c. y ∈ c) ∧ (φ²(x, y) ∧ (∀ w. ((∃ c. w ∈ c) → φ²(x, w) → w = y))))))) → IsSet(({|} y. (∃ x. (x ∈ a ∧ φ²(x, y)))))',
        '1.7',
        '元になれる対象を値とする一意な関係の像の集合性',
        '原子を値に許す。非元対象を像に要求しない',
        '原子を許すZFの共通部分。論理だけからは導かれない',
    ),
    ZFAxiom(
        'ZF選択公理',
        '∀ a. IsSet(a) → (∀ x. (x ∈ a → (IsSet(x) ∧ (∃ y. y ∈ x)))) → (∀ x. ∀ y. (x ∈ a → y ∈ a → ¬(x = y) → ¬(∃ z. (z ∈ x ∧ z ∈ y)))) → (∃ c. (IsSet(c) ∧ (∀ x. (x ∈ a → (∃ z. (z ∈ x ∧ (z ∈ c ∧ (∀ w. (w ∈ x → w ∈ c → w = z)))))))))',
        '§11',
        '互いに素な非空の集合族の選択集合の存在',
        '選択ありの体系だけに入れる。εの公理ではない',
        '集合の選択。選択なしの体系に含めない',
    ),

 )
COMMON_ZF_AXIOM_NAMES = tuple(a.name for a in COMMON_ZF_AXIOMS)



def _hash(session, text):
    formulas = FormulaService(session)
    tokens, _ = formulas.parse_text(text)
    symbols = SymbolService(session)
    public_ids = {t.symbol_id: symbols.get(t.symbol_id).public_id for t in tokens if t.symbol_id is not None}
    return compute_hash(tokens, public_ids)


def _ensure_symbols(session):
    service = SymbolService(session)
    # Display names may change, while birth keys keep stored formulas comparable.
    for name, birth_name, kind, latex in (
        (IS_SET, "IsSet[zf]", SymbolTypeName.PREDICATE, r"\mathsf{IsSet}"),
        (COMPREHENSION, "{|}[zf]", SymbolTypeName.QUANT_TERM, r"\operatorname{Collect}"),
    ):
        existing = session.scalar(select(Symbol).join(Namespace).where(Namespace.name == ZF_NAMESPACE, Symbol.name == name))
        if existing is not None:
            if existing.symbol_type.name != kind.value or existing.arity != 1 or not existing.is_primitive:
                raise ValueError(f"existing symbol {name!r} has a different shape")
            continue
        service.register(name, service.get_symbol_type_by_name(kind.value).id, arity=1,
            is_primitive=True, notation_kind="prefix", latex_template=latex,
            namespace=ZF_NAMESPACE, public_id_key=f"{ZF_BIRTH_NAMESPACE}::{birth_name}")


def _check_records(session):
    for record in session.scalars(select(AxiomRecord).join(Axiom).join(Namespace).where(Namespace.name == ZF_NAMESPACE)):
        if record.foundation_version != ZF_CONTENT_VERSION:
            raise ValueError("existing shared ZF axiom has a different foundation version")


def _empty_is_complete(session):
    symbol = session.scalar(select(Symbol).join(Namespace).where(
        Namespace.name == ZF_NAMESPACE, Symbol.name == EMPTY))
    if symbol is None:
        return False
    definition = session.scalar(select(Definition).where(Definition.new_symbol_id == symbol.id))
    axiom = session.scalar(select(Axiom).where(Axiom.definition_id == definition.id)) if definition else None
    if (
        symbol.symbol_type.name != SymbolTypeName.FUNCTION.value
        or symbol.arity != 0 or symbol.is_primitive or symbol.latex_template != EMPTY_LATEX
        or symbol.public_id != new_entity_public_id("symbol", ZF_NAMESPACE, EMPTY, _EMPTY_KEY)
        or definition is None or definition.kind != "function"
        or definition.public_id != new_entity_public_id("definition", ZF_NAMESPACE, EMPTY, _EMPTY_KEY)
        or axiom is None or axiom.name != definition_axiom_name(EMPTY)
        or axiom.namespace_id != symbol.namespace_id
        or axiom.public_id != new_entity_public_id("axiom", ZF_NAMESPACE, axiom.name, _EMPTY_AXIOM_KEY)
        or session.get(Formula, axiom.formula_id).hash != _hash(session, f"{EMPTY} = ({_EMPTY_BODY})")
    ):
        raise ValueError("existing shared ZF empty-set definition differs from the seed")
    return True


def _ensure_empty(session):
    if _empty_is_complete(session):
        return
    formulas = FormulaService(session, authoring_via="seed")
    tokens, _ = formulas.parse_text(_EMPTY_BODY)
    DefinitionService(session, authoring_via="seed").register(
        FunctionDefinitionInput(
            name=EMPTY, param_symbol_ids=(), body_formula_id=formulas.register(tokens).id,
            latex_template=EMPTY_LATEX, remarks="偽を条件とする空の内包項。",
        ),
        namespace=ZF_NAMESPACE,
        public_id_keys=DefinitionPublicIdKeys(_EMPTY_KEY, _EMPTY_KEY, _EMPTY_AXIOM_KEY),
    )


def _existing(session):
    return {a.name: a for a in session.scalars(select(Axiom).join(Namespace).where(
        Namespace.name == ZF_NAMESPACE, Axiom.name.in_(COMMON_ZF_AXIOM_NAMES)))}


def is_zf_complete(session, *, include_choice: bool = True):
    _check_records(session)
    existing = _existing(session)
    required = {a.name for a in COMMON_ZF_AXIOMS if include_choice or a.name != 'ZF選択公理'}
    complete = _empty_is_complete(session) and required <= existing.keys()
    for spec in COMMON_ZF_AXIOMS:
        axiom = existing.get(spec.name)
        if axiom is None:
            continue
        if session.get(Formula, axiom.formula_id).hash != _hash(session, spec.text):
            raise ValueError(f"existing shared ZF axiom {spec.name!r} has a different formula")
        if spec.name in required and session.get(AxiomRecord, axiom.id) is None:
            complete = False
    return complete


def seed_zf(session: Session, *, include_choice: bool = True,
            theory: tuple[str, ...] = _THEORY,
            choice_theory: tuple[str, ...] = ("Leanの土台",)) -> tuple[Axiom, ...]:
    """Register the common pool atomically; never migrate an old live package."""
    with session.begin_nested():
        _check_records(session)
        _ensure_symbols(session)
        _ensure_empty(session)
        is_zf_complete(session, include_choice=include_choice)
        service, formulas = AxiomService(session), FormulaService(session, authoring_via="seed")
        existing = _existing(session)
        required = tuple(a for a in COMMON_ZF_AXIOMS if include_choice or a.name != 'ZF選択公理')
        for spec in required:
            axiom = existing.get(spec.name)
            if axiom is None:
                tokens, _ = formulas.parse_text(spec.text)
                axiom = service.register(spec.name, formulas.register(tokens).id,
                    namespace=ZF_NAMESPACE, public_id_key=f"{ZF_BIRTH_NAMESPACE}::{spec.name}", remarks=spec.reason)
                existing[spec.name] = axiom
            if session.get(AxiomRecord, axiom.id) is None:
                service.record_introduction(axiom.id, reason=spec.reason,
                    theory=choice_theory if spec.name == "ZF選択公理" else theory,
                    source="lean-zf-isset §11.2・§11.6。Class模型の固定spike IsSetModelSpike.lean",
                    relation=spec.relation, strength=spec.strength,
                    foundation_version=ZF_CONTENT_VERSION, introduced_by="seed-maintainers", reviewed_by="Claude",
                    introduced_at=datetime(2026, 11, 3, tzinfo=timezone.utc))
        if not is_zf_complete(session, include_choice=include_choice):
            raise ValueError("shared ZF pool is incomplete after registration")
        return tuple(existing[a.name] for a in required)
