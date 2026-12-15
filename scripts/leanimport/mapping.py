"""The correspondence table: the foundation's data, not this package's code.

Design: `docs/design/todo/lean-import-design.md` §3.2.

One file per Mathlib version, holding the version and commit it was written
against, the four interpretations a human is allowed to write (``∈``, ``=``,
the logical core and ``ε``; §3.8) and one row per defined symbol of the Lean
foundation.  Rows are keyed by **public ID**, so a row cannot silently follow a
renamed symbol, and the file's content hash is recorded with every check run.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


class MappingError(Exception):
    """The correspondence table does not match the database."""


@dataclass(frozen=True)
class Primitive:
    """A hand-written interpretation of a primitive symbol."""

    public_id: str
    dem_name: str
    #: ``#1``/``#2`` for arguments, or ``{v}``/``{body}`` for a binder.
    lean: str
    is_binder: bool


@dataclass(frozen=True)
class TableRow:
    """One row of the correspondence table."""

    public_id: str
    dem_name: str
    #: The identifier the generated Lean uses.  A name, so that the proofs in
    #: this file can cite one another; the generator never invents one.
    lean_name: str
    #: The Mathlib expression, with ``#1``… for the symbol's arguments.
    mathlib: str
    #: For a descriptive definition: a term satisfying the definition's body,
    #: and a proof that it does.  Lean checks the proof.
    witness: str | None
    witness_proof: str | None
    #: The proof of the transfer lemma.  Lean checks it; ``sorry`` is refused.
    transfer_proof: str
    #: Lean declarations this row needs before its own, when the
    #: correspondence is a theorem rather than a rewrite (ω, for one).
    preamble: str
    note: str
    native: bool = False
    guarded_transfer_proof: str | None = None


@dataclass(frozen=True)
class StructureParent:
    name: str
    fields: tuple[str, ...]
    public_id: str


@dataclass(frozen=True)
class StructureClass:
    lean_class: str
    group: str
    parents: tuple[StructureParent, ...]
    direct_fields: tuple[str, ...]
    fields: dict[str, str]
    laws: tuple[str, ...]
    excluded_fields: tuple[str, ...]
    predicate_public_id: str


@dataclass(frozen=True)
class StructureVocabulary:
    head_public_id: str
    tail_public_id: str
    classes: tuple[StructureClass, ...]


@dataclass(frozen=True)
class Mapping:
    path: Path
    content_hash: str
    foundation_version: str
    axiom_system: str
    namespace: str
    source_system: str
    source_system_version: str
    library: str
    library_version: str
    library_commit: str
    imports: tuple[str, ...]
    universe: str
    translation_roles: dict[str, str]
    primitives: tuple[Primitive, ...]
    rows: tuple[TableRow, ...]
    structures: StructureVocabulary | None
    axiom_proofs: dict[str, str]
    default_axiom_proof: str
    model_preamble: str = ""
    native_domain: str | None = None
    native_embedding: str | None = None
    native_projection: str | None = None
    model_epilogue: str = ""
    type_bridge: str = "zfset"

    def primitive(self, public_id: str) -> Primitive | None:
        return self._by_public_id.get(public_id)

    def row(self, public_id: str) -> TableRow | None:
        return self._rows_by_public_id.get(public_id)

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "_by_public_id", {item.public_id: item for item in self.primitives}
        )
        object.__setattr__(
            self, "_rows_by_public_id", {item.public_id: item for item in self.rows}
        )


def _require(mapping: dict, key: str, where: str):
    if key not in mapping:
        raise MappingError(f"{where}: missing {key!r}")
    return mapping[key]


def load(path: Path | str) -> Mapping:
    path = Path(path)
    raw_bytes = path.read_bytes()
    document = json.loads(raw_bytes.decode("utf-8"))
    foundation = _require(document, "foundation", str(path))
    model = _require(document, "model", str(path))

    primitives = []
    for entry in _require(document, "primitives", str(path)):
        lean = entry.get("lean")
        binder = entry.get("binder")
        if (lean is None) == (binder is None):
            raise MappingError(
                f"primitive {entry.get('dem_name')!r} needs exactly one of lean/binder"
            )
        primitives.append(
            Primitive(
                public_id=_require(entry, "public_id", "primitive"),
                dem_name=entry.get("dem_name", ""),
                lean=lean or binder,
                is_binder=binder is not None,
            )
        )

    rows = []
    for entry in _require(document, "table", str(path)):
        if not isinstance(entry.get("native", False), bool):
            raise MappingError("table row: native must be boolean")
        if entry.get("native") and (
            not all(isinstance(model.get(key), str) and model[key]
                    for key in ("native_domain", "native_embedding", "native_projection"))
            or not isinstance(entry.get("guarded_transfer_proof"), str)
        ):
            raise MappingError("native table row needs a domain, embedding, projection and guarded proof")
        rows.append(
            TableRow(
                public_id=_require(entry, "public_id", "table row"),
                dem_name=entry.get("dem_name", ""),
                lean_name=_require(entry, "lean_name", "table row"),
                mathlib=_require(entry, "mathlib", "table row"),
                witness=entry.get("witness"),
                witness_proof=entry.get("witness_proof"),
                transfer_proof=_require(entry, "transfer_proof", "table row"),
                preamble=entry.get("preamble", ""),
                note=entry.get("note", ""),
                native=entry.get("native", False),
                guarded_transfer_proof=entry.get("guarded_transfer_proof"),
            )
        )

    structures = None
    raw_structures = document.get("structure_vocabulary")
    if raw_structures is not None:
        tuple_data = _require(raw_structures, "tuple", "structure_vocabulary")
        head = _require(tuple_data, "head", "structure_vocabulary.tuple")
        tail = _require(tuple_data, "tail", "structure_vocabulary.tuple")
        classes = []
        for entry in _require(raw_structures, "classes", "structure_vocabulary"):
            parents = tuple(
                StructureParent(str(item[0]), tuple(item[1]), str(item[2]))
                for item in _require(entry, "parents", "structure class")
            )
            item = StructureClass(
                lean_class=_require(entry, "class", "structure class"),
                group=_require(entry, "group", "structure class"),
                parents=parents,
                direct_fields=tuple(_require(entry, "direct", "structure class")),
                fields=dict(_require(entry, "fields", "structure class")),
                laws=tuple(_require(entry, "laws", "structure class")),
                excluded_fields=tuple(_require(entry, "excluded", "structure class")),
                predicate_public_id=_require(entry, "predicate", "structure class"),
            )
            classes.append(item)
        structures = StructureVocabulary(str(head[0]), str(tail[0]), tuple(classes))

        rows.extend(
            (
                TableRow(
                    public_id=str(head[0]),
                    dem_name=str(head[1]),
                    lean_name=str(head[2]),
                    mathlib=f"({head[2]} #1)",
                    witness="(ZFSet.sep (fun z => ∃ a b, #1 = demOrderedPair a b ∧ z ∈ a) (demSUnion (demSUnion #1)))",
                    witness_proof="fun z => ZFSet.mem_sep",
                    transfer_proof="fun _ => rfl",
                    preamble="",
                    note="固定右入れ子 tuple の先頭射影",
                ),
                TableRow(
                    public_id=str(tail[0]),
                    dem_name=str(tail[1]),
                    lean_name=str(tail[2]),
                    mathlib=f"({tail[2]} #1)",
                    witness="(ZFSet.sep (fun z => ∃ a b, #1 = demOrderedPair a b ∧ z ∈ b) (demSUnion (demSUnion #1)))",
                    witness_proof="fun z => ZFSet.mem_sep",
                    transfer_proof="fun _ => rfl",
                    preamble="",
                    note="固定右入れ子 tuple の末尾射影",
                ),
            )
        )
        for item in classes:
            for parent in item.parents:
                lean_name = f"dem{item.lean_class}Parent{parent.name}"
                rows.append(
                    TableRow(parent.public_id, f"parent[{item.lean_class}.{parent.name}]", lean_name, f"({lean_name} #1)", None, None, "fun _ => rfl", "", "固定した親成分射影")
                )
            for field_name, public_id in item.fields.items():
                lean_name = f"dem{item.lean_class}{field_name[0].upper()}{field_name[1:]}"
                rows.append(
                    TableRow(public_id, f"field[{item.lean_class}.{field_name}]", lean_name, f"({lean_name} #1)", None, None, "fun _ => rfl", "", "固定した数学的 data field 射影")
                )
            predicate_name = f"demIs{item.lean_class}"
            rows.append(
                TableRow(item.predicate_public_id, f"Is{item.lean_class}[zf]", predicate_name, f"Nonempty ({item.lean_class}Realization #1 #2)", None, None, "generated bidirectional realization bridge", "", "固定 tuple と型・coherence・法則の双方向実現同値")
            )

    type_bridge = model.get("type_bridge", "zfset")
    if type_bridge not in {"zfset", "class"}:
        raise MappingError(f"Unknown type bridge: {type_bridge!r}")
    return Mapping(
        path=path,
        content_hash=hashlib.sha256(raw_bytes).hexdigest(),
        foundation_version=_require(foundation, "version", "foundation"),
        axiom_system=_require(foundation, "axiom_system", "foundation"),
        namespace=_require(foundation, "namespace", "foundation"),
        source_system=_require(model, "source_system", "model"),
        source_system_version=_require(model, "source_system_version", "model"),
        library=_require(model, "library", "model"),
        library_version=_require(model, "library_version", "model"),
        library_commit=_require(model, "library_commit", "model"),
        imports=tuple(_require(model, "imports", "model")),
        universe=_require(model, "universe", "model"),
        translation_roles=dict(_require(document, "translation_roles", str(path))),
        primitives=tuple(primitives),
        rows=tuple(rows),
        structures=structures,
        axiom_proofs=dict(document.get("axiom_proofs", {})),
        default_axiom_proof=document.get("default_axiom_proof", "by tauto"),
        model_preamble=model.get("preamble", ""),
        native_domain=model.get("native_domain"),
        native_embedding=model.get("native_embedding"),
        native_projection=model.get("native_projection"),
        model_epilogue=model.get("epilogue", ""),
        type_bridge=type_bridge,
    )


def fill(template: str, arguments: list[str], *, strict: bool = False) -> str:
    """Substitute ``#1``… in a template.

    ``strict`` requires every argument to appear: a Mathlib expression that
    drops one of the symbol's arguments is a wrong row, while a proof term is
    free to ignore them.
    """
    used = set()
    result = template
    for index in range(len(arguments), 0, -1):
        placeholder = f"#{index}"
        if placeholder in result:
            used.add(index)
            result = result.replace(placeholder, arguments[index - 1])
    missing = set(range(1, len(arguments) + 1)) - used
    if missing and strict:
        raise MappingError(
            f"template {template!r} does not use argument(s) {sorted(missing)}"
        )
    return result
