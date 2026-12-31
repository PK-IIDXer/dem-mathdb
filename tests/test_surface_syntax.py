from __future__ import annotations

from collections.abc import Iterator
import json
from pathlib import Path
import re

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.db.models.language import FormulaToken, Symbol, SymbolAlias, SymbolType
from dem.services.formula import FormulaService
from dem.services.symbol import SymbolService
from dem.types import FormulaTypeName, SymbolMeta, SymbolTypeName, Token
from demlang import DemlangSyntaxError, Lexer, parse_convenience, parse_core, print_dss
from demlang.match import match_formula
from demlang.printer import _bound_name
from demlang.symbols import SurfaceSymbol, SymbolTable


def _all_formula_tokens(session: Session) -> Iterator[tuple[int, list[Token]]]:
    rows = session.execute(
        select(
            FormulaToken.formula_id,
            FormulaToken.symbol_id,
            FormulaToken.de_bruijn_index,
        )
        .order_by(FormulaToken.formula_id, FormulaToken.position)
        .execution_options(yield_per=10_000)
    )
    formula_id: int | None = None
    tokens: list[Token] = []
    for row_formula_id, symbol_id, de_bruijn_index in rows:
        if formula_id is not None and row_formula_id != formula_id:
            yield formula_id, tokens
            tokens = []
        formula_id = row_formula_id
        tokens.append(
            Token(symbol_id=symbol_id)
            if symbol_id is not None
            else Token(de_bruijn_index=de_bruijn_index)
        )
    if formula_id is not None:
        yield formula_id, tokens


def test_round_trip_all_formulas(all_seeded_session: Session) -> None:
    table = FormulaService(all_seeded_session).surface_symbol_table()
    formula_count = 0
    for formula_id, tokens in _all_formula_tokens(all_seeded_session):
        rendered = print_dss(tokens, table)
        assert parse_core(rendered, table) == tokens, formula_id
        assert parse_convenience(rendered, table) == tokens, formula_id
        formula_count += 1
    assert formula_count == 64198


@pytest.mark.parametrize("parser", (parse_core, parse_convenience))
def test_nonlogical_same_precedence_infix_requires_parentheses(
    all_seeded_session: Session,
    parser,
) -> None:
    table = FormulaService(all_seeded_session).surface_symbol_table()
    text = "y ◇ z ◆ w"

    with pytest.raises(DemlangSyntaxError) as caught:
        parser(text, table)

    assert caught.value.code == "formula.same_precedence_infix"
    assert caught.value.position == text.index("◆")
    left_grouped = parser("(y ◇ z) ◆ w", table)
    right_grouped = parser("y ◇ (z ◆ w)", table)
    assert left_grouped != right_grouped


def test_nonlogical_right_nesting_prints_parentheses_and_round_trips(
    all_seeded_session: Session,
) -> None:
    symbols = SymbolService(all_seeded_session)
    table = FormulaService(all_seeded_session).surface_symbol_table()
    difference = symbols.get_by_name("☆")
    y = symbols.get_by_name("y")
    z = symbols.get_by_name("z")
    w = symbols.get_by_name("w")
    tokens = [
        Token(symbol_id=difference.id),
        Token(symbol_id=y.id),
        Token(symbol_id=difference.id),
        Token(symbol_id=z.id),
        Token(symbol_id=w.id),
    ]

    rendered = print_dss(tokens, table)

    assert rendered == "y ☆ (z ☆ w)"
    assert parse_core(rendered, table) == tokens
    assert parse_convenience(rendered, table) == tokens


@pytest.mark.parametrize(
    ("text", "canonical"),
    (
        ("φ → ψ → ρ", "φ → ψ → ρ"),
        ("φ ∧ ψ ∧ ρ", "φ ∧ ψ ∧ ρ"),
        ("φ ∨ ψ ∧ ρ", "φ ∨ (ψ ∧ ρ)"),
    ),
)
def test_logical_infix_reading_and_printing_are_unchanged(
    all_seeded_session: Session,
    text: str,
    canonical: str,
) -> None:
    table = FormulaService(all_seeded_session).surface_symbol_table()

    core = parse_core(text, table)
    convenience = parse_convenience(text, table)

    assert core == convenience
    assert print_dss(core, table) == canonical


@pytest.mark.parametrize("predicate", ("=", "∈"))
def test_logical_predicates_bind_looser_than_term_operators(
    all_seeded_session: Session,
    predicate: str,
) -> None:
    table = FormulaService(all_seeded_session).surface_symbol_table()
    unparenthesized = parse_convenience(f"x ◆ y {predicate} z", table)
    parenthesized = parse_convenience(f"(x ◆ y) {predicate} z", table)

    assert unparenthesized == parenthesized


def test_printer_avoids_shadowing(all_seeded_session: Session) -> None:
    symbols = SymbolService(all_seeded_session)
    table = FormulaService(all_seeded_session).surface_symbol_table()
    universal = symbols.get_by_role("universal_quantifier")
    equality = symbols.get_by_role("equality")
    free_x = symbols.get_by_name("x")
    tokens = [
        Token(symbol_id=universal.id),
        Token(symbol_id=equality.id),
        Token(de_bruijn_index=0),
        Token(symbol_id=free_x.id),
    ]

    rendered = print_dss(tokens, table)
    assert rendered.startswith(f"{universal.name} x′.")
    assert parse_core(rendered, table) == tokens


def test_printer_avoids_zero_arity_constant_shadowing() -> None:
    table = SymbolTable(
        {
            1: SurfaceSymbol(
                id=1,
                name="∀",
                namespace="dem.foundation.logic",
                meta=SymbolMeta(
                    arity=1,
                    symbol_type_name=SymbolTypeName.QUANT_TERM,
                    output_formula_type=FormulaTypeName.TERM,
                    input_formula_type=FormulaTypeName.TERM,
                    is_quantifier=True,
                ),
            ),
            2: SurfaceSymbol(
                id=2,
                name="x",
                namespace="dem.foundation.logic",
                meta=SymbolMeta(
                    arity=0,
                    symbol_type_name=SymbolTypeName.FUNCTION,
                    output_formula_type=FormulaTypeName.TERM,
                    input_formula_type=FormulaTypeName.TERM,
                    is_quantifier=False,
                ),
            ),
        }
    )
    tokens = [Token(symbol_id=1), Token(symbol_id=2)]

    rendered = print_dss(tokens, table)
    assert rendered == "∀ x′. x"
    assert parse_core(rendered, table) == tokens


def test_bound_name_golden_fixture() -> None:
    fixture_path = Path(__file__).parent / "fixtures" / "bound_names.json"
    cases = json.loads(fixture_path.read_text(encoding="utf-8"))
    for item in cases:
        assert _bound_name(item["depth"], set(item["avoid"])) == item["expected"]


def test_max_binder_depth_15_renders(all_seeded_session: Session) -> None:
    symbols = SymbolService(all_seeded_session)
    table = FormulaService(all_seeded_session).surface_symbol_table()
    universal = symbols.get_by_role("universal_quantifier")
    equality = symbols.get_by_role("equality")
    tokens = [Token(symbol_id=universal.id) for _ in range(15)] + [
        Token(symbol_id=equality.id),
        Token(de_bruijn_index=0),
        Token(de_bruijn_index=14),
    ]

    rendered = print_dss(tokens, table)
    assert parse_core(rendered, table) == tokens
    binder_names = re.findall(r"\S+ ([^.\s]+)\.", rendered)
    formula_names = {
        table.get(token.symbol_id or 0).name for token in tokens if token.is_symbol
    }
    assert not (set(binder_names) & formula_names)
    assert len(binder_names) == 15
    assert len(set(binder_names)) == len(binder_names)


def test_lexer_longest_match(all_seeded_session: Session) -> None:
    table = FormulaService(all_seeded_session).surface_symbol_table()
    lexer = Lexer(table)
    names = sorted(symbol.name for symbol in table.symbols.values())
    prefix_pairs = [
        (short, long)
        for short in names
        for long in names
        if short != long and long.startswith(short)
    ]
    assert set(prefix_pairs) == {
        ("K", "KerRel"), ("Ker", "KerRel"), ("Quot", "QuotMap"), ("Quot", "QuotOp"), ("Quot", "QuotGroup"), ("R", "Res"),
        ("Add", "AddOpr"), ("IsRing", "IsRingHom"), ("a", "add"),
        ("IsRing", "IsRingIso"), ("Quot", "QuotRing"), ("R", "RingRes"), ("IsOrderedRing", "IsOrderedRingIso"),
        ("R", "RealCut"), ("R", "RatUpper"),
        ("W", "WeierSets"), ("W", "WeierEq"), ("W", "WeierLe"), ("W", "WeierEval"),
        ("M", "MonoSeqs"), ("M", "MonoEq"), ("M", "MonoLe"), ("M", "MonoEval"),
        ("P", "PrefixMax"), ("P", "PrefixMin"), ("G", "GridUp"), ("G", "GridLow"),
        ("IntLe", "IntLeft"),
        ("Quot", "QuotLe"), ("R", "RealLift"), ("W", "WeierRat"), ("M", "MonoRat"), ("I", "IntRat"),
        ("S", "SeqRing"), ("N", "NullIdeal"),
        *(("I", long) for long in (
            "IntLeft", "IntRight", "IntSeqs", "IntEq", "IntLe", "IntEval",
            "Image", "IsAbelianGroup", "IsBijection", "IsClassMap", "IsClassRelation", "IsCommMonoid", "IsCommRing",
            "IsCongruence", "IsEquivRel", "IsField", "IsGroup", "IsGroupHom", "IsGroupIso", "IsIdeal",
            "IsInjection", "IsIntegralDomain", "IsInvertible", "IsMap", "IsMonoid", "IsMonoidHom",
            "IsMultSubset", "IsNormalSubgroup", "IsRelation",
            "IsRing", "IsRingHom", "IsRingIso", "IsSemigroup", "IsSet", "IsSubgroup",
            "IsSubring", "IsSurjection",
            "IsPreorder", "IsPartialOrder", "IsTotalOrder", "IsWellOrder", "IsPoset", "IsLinearOrder",
            "IsUpperBound", "IsLowerBound", "IsBoundedAbove", "IsBoundedBelow", "IsGreatest", "IsLeast",
            "IsSupremum", "IsInfimum", "IsDense",
            "IsOrderedRing", "IsOrderedField", "IsArchimedean", "IsCompleteOrderedField", "IsOrderedRingIso",
            "IsSeqLimit", "IsCauchySeq", "IsConvergentSeq",
        )),
        ("n", "neg"), ("r", "ringStr"), ("z", "zero"),
        ("φ", "φ¹"), ("φ", "φ²"), ("φ", "φ³"), ("ψ", "ψ¹"),
        ("∃", "∃!"), ("e", "ev"), ("f", "f′"), ("u", "unit"), ("IsGroup", "IsGroupHom"), ("IsGroup", "IsGroupIso"), ("K", "Ker"), ("i", "id"), ("i", "inv"), ("m", "mag"), ("r", "rec"), ("s", "succ"),
        ("G", "GrRel"), ("G", "GrOp"), ("G", "Groth"), ("G", "GrMap"),
        ("IsMonoid", "IsMonoidHom"), ("M", "Mul"), ("Z", "ZPairMul"),
        ("A", "Add"), ("A", "AddOpr"), ("P", "Preimage"), ("H", "HasLubProperty"),
        ("l", "le"), ("l", "lt"), ("l", "lim"), ("m", "max"), ("m", "min"), ("s", "sup"), ("i", "inf"),
        ("O", "OrdRel"), ("O", "Opr"), ("a", "abs"), ("N", "NatIn"), ("F", "FracOrd"), ("Frac", "FracOrd"),
        ("F", "Frac"), ("Loc", "LocAdd"), ("Loc", "LocMap"), ("Loc", "LocMul"), ("Loc", "LocRel"), ("N", "NonZero"),
    }
    for _short, long in prefix_pairs:
        lexemes = lexer.tokenize(long)
        assert len(lexemes) == 2
        assert lexemes[0].text == long
        assert lexemes[0].symbol_id == table.resolve(long).id
        short_lexemes = lexer.tokenize(_short)
        assert [lexeme.text for lexeme in short_lexemes[:-1]] == [_short]
        assert short_lexemes[0].symbol_id == table.resolve(_short).id


def test_parse_errors_carry_position(all_seeded_session: Session) -> None:
    table = FormulaService(all_seeded_session).surface_symbol_table()
    with pytest.raises(DemlangSyntaxError) as caught:
        parse_core("(unknown", table)
    assert caught.value.position == 1

    with pytest.raises(DemlangSyntaxError) as typed:
        parse_core("x → x", table)
    assert typed.value.position == 2


def test_truncated_higher_arity_pattern_is_not_a_match(
    all_seeded_session: Session,
) -> None:
    symbols = SymbolService(all_seeded_session)
    formulas = FormulaService(all_seeded_session)
    prop_type = symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
    phi2 = symbols.get_by_name("φ²")
    assert phi2.symbol_type_id == prop_type.id and phi2.arity == 2
    x = symbols.get_by_name("x")
    phi = symbols.get_by_name("φ")
    pattern = [Token(symbol_id=phi2.id), Token(symbol_id=x.id)]
    target = [Token(symbol_id=phi.id)]
    meta = formulas._load_symbol_meta([*pattern, *target])
    assert match_formula(pattern, target, meta) is None


def test_builtin_aliases_and_public_variables(all_seeded_session: Session) -> None:
    aliases = {
        row.alias: row.symbol_id
        for row in all_seeded_session.scalars(select(SymbolAlias))
    }
    symbols = SymbolService(all_seeded_session)
    assert aliases["forall"] == symbols.get_by_role("universal_quantifier").id
    assert aliases["->"] == symbols.get_by_role("implication").id

    variable_names = {
        row.name
        for row in all_seeded_session.scalars(
            select(Symbol)
            .join(SymbolType, Symbol.symbol_type_id == SymbolType.id)
            .where(SymbolType.name == SymbolTypeName.FREE_TERM_VAR.value)
        )
    }
    assert variable_names == {"t", "x", "y", "a", "b", "c", "d", "w", "u", "z",
                              "v", "q", "g", "Z", "r", "s", "h", "k", "f", "R", "S", "X", "Y", "W", "i", "j", "l", "m", "e", "n", "G", "H", "K", "N", "M", "T", "I", "F", "p", "f′", "P", "A", "O"}


@pytest.fixture(scope="module", autouse=True)
def synthetic_operator_vocabulary(all_seeded_session):
    symbols = SymbolService(all_seeded_session)
    for name in ("y", "z", "w"):
        if all_seeded_session.scalar(select(Symbol.id).where(Symbol.name == name)) is None:
            symbols.register(name, symbols.get_symbol_type_by_name(SymbolTypeName.FREE_TERM_VAR.value).id, 0)
    symbols.register("ρ", symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value).id, 0)
    for name in ("◇", "◆", "☆"):
        symbols.register(name, symbols.get_symbol_type_by_name(SymbolTypeName.FUNCTION.value).id, 2, notation_kind="infix", precedence=70)
    membership = symbols.get_by_name("∈")
    assert membership.symbol_type.name == SymbolTypeName.PREDICATE.value
    assert (membership.arity, membership.notation_kind, membership.precedence) == (2, "infix", 50)


@pytest.fixture
def ported_session(seed_snapshot_factory):
    import os
    with seed_snapshot_factory.session("public_core") as session:
        yield session

def test_builtin_aliases_and_variable_pool(ported_session: Session) -> None:
    aliases = {
        row.alias: row.symbol_id
        for row in ported_session.scalars(select(SymbolAlias))
    }
    symbols = SymbolService(ported_session)
    assert aliases["forall"] == symbols.get_by_role("universal_quantifier").id
    from dem.symbol_aliases import BUILTIN_ALIASES
    for alias, name in BUILTIN_ALIASES.items():
        assert aliases[alias] == symbols.get_by_name(name).id

    variable_names = {
        row.name
        for row in ported_session.scalars(
            select(Symbol)
            .join(SymbolType, Symbol.symbol_type_id == SymbolType.id)
            .where(SymbolType.name == SymbolTypeName.FREE_TERM_VAR.value)
        )
    }
    from dem.db.models.language import SharedVariable
    shared_names = set(ported_session.scalars(
        select(Symbol.name).join(SharedVariable, SharedVariable.symbol_id == Symbol.id)
        .join(SymbolType, Symbol.symbol_type_id == SymbolType.id)
        .where(SymbolType.name == SymbolTypeName.FREE_TERM_VAR.value)
    ))
    assert variable_names == shared_names
    assert {"x", "y", "t"} <= variable_names
