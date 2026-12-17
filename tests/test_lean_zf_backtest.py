"""The external proof exporter keeps comprehension binders opaque."""
from sqlalchemy.orm import Session

from dem.db.engine import make_engine
from dem.db.seeds._lean_kit import LeanKit
from scripts.backtest.dem_db import DemDatabase
from scripts.backtest.formula import Renderer, constant_type, parse

SEED_PHASE = "lean_foundation"


def test_nested_comprehension_and_substitution_keep_binder_scope(
    seed_snapshot_factory,
) -> None:
    with seed_snapshot_factory.writable_clone_url(SEED_PHASE) as database_url:
        engine = make_engine(database_url)
        try:
            with Session(engine) as session:
                kit = LeanKit(session)
                var_a = kit.var("a")  # The foundation phase has no vocabulary pool variables yet.
                formula_id = kit.f("{|} x. x ∈ ({|} y. y = x)").id
                substitution_id = kit.f("{|} x. x ∈ ({|} y. y = a)").id
                var_a_id = var_a.id
                session.commit()
        finally:
            engine.dispose()
        with DemDatabase(database_url) as db:
            symbols = db.symbols()
            renderer = Renderer(symbols, db.role_symbol_id("implication"), db.role_symbol_id("universal_quantifier"))
            rendered = renderer.render(parse(db.formula_tokens(formula_id), symbols))
            other = renderer.render(parse(db.formula_tokens(substitution_id), symbols))
            binder = next(s for s in symbols.values() if s.name == "{|}")
            assert constant_type(binder) == "(U → Prop) → U"
            assert rendered.count(f"dem_s{binder.id}") == 2
            assert "(fun (z0 : U)" in rendered and "(fun (z1 : U)" in rendered
            assert "z1 z0" in rendered
            assert f"v{var_a_id}" in other
            assert "Class" not in rendered + other
