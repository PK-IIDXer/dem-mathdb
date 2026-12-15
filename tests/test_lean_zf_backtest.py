"""The external proof exporter keeps comprehension binders opaque."""
from pathlib import Path

from sqlalchemy.orm import Session

from dem.db.seeds._lean_kit import LeanKit
from scripts.backtest.dem_db import DemDatabase
from scripts.backtest.formula import Renderer, constant_type, parse

SEED_PHASE = "lean_foundation"
SEED_DATABASE = "sqlite"


def test_nested_comprehension_and_substitution_keep_binder_scope(
    fresh_seeded_session: Session,
) -> None:
    kit = LeanKit(fresh_seeded_session)
    kit.var("a")  # The foundation phase has no vocabulary pool variables yet.
    formula = kit.f("{|} x. x ∈ ({|} y. y = x)")
    substitution = kit.f("{|} x. x ∈ ({|} y. y = a)")
    fresh_seeded_session.commit()
    database = Path(fresh_seeded_session.get_bind().url.database)
    with DemDatabase(database) as db:
        symbols = db.symbols()
        renderer = Renderer(symbols, db.role_symbol_id("implication"), db.role_symbol_id("universal_quantifier"))
        rendered = renderer.render(parse(db.formula_tokens(formula.id), symbols))
        other = renderer.render(parse(db.formula_tokens(substitution.id), symbols))
        binder = next(s for s in symbols.values() if s.name == "{|}")
        assert constant_type(binder) == "(U → Prop) → U"
        assert rendered.count(f"dem_s{binder.id}") == 2
        assert "(fun (z0 : U)" in rendered and "(fun (z1 : U)" in rendered
        assert "z1 z0" in rendered
        assert f"v{kit.var('a').id}" in other
        assert "Class" not in rendered + other
