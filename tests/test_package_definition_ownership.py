"""Definition ownership checks use locally created, unpublished releases."""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from dem.api import DemServices
from dem.db.models import Package, PackageRelease, ReleaseDependency, ReleaseLockEntry
from dem.services.package import check_release_dependencies
from dem.types import LogicalDefinitionInput, SymbolTypeName, Token


SEED_PHASE = "public_demo"


@pytest.mark.parametrize("ownership", ["self", "dependency", "undeclared", "null"])
def test_definition_reference_ownership_matrix(fresh_seeded_session: Session, ownership):
    session = fresh_seeded_session
    dem = DemServices(session)
    foundations = list(session.scalars(select(PackageRelease)))
    releases = []
    for name in ("dependency", "owner", "unrelated"):
        package = Package(name=f"test.definition.{name}", owner="test", visibility="private")
        session.add(package)
        session.flush()
        release = PackageRelease(
            package_id=package.id, version="1.0.0",
            dem_runtime_range=">=0.1.0,<0.2.0", manifest={},
        )
        session.add(release)
        session.flush()
        releases.append(release)
    dependency, owner, unrelated = releases
    for required in (dependency, *foundations):
        session.add(ReleaseDependency(
            release_id=owner.id, depends_package_id=required.package_id,
            range=f"={required.version}",
        ))
        session.add(ReleaseLockEntry(release_id=owner.id, locked_release_id=required.id))
    kind = dem.symbols.get_symbol_type_by_name(SymbolTypeName.FREE_PROP_VAR.value)
    phi = dem.symbols.register("phi", kind.id, 0, namespace="test.definition")
    phi.release_id = owner.id
    formula = dem.formulas.register([Token(symbol_id=phi.id)])
    definition = dem.definitions.register(LogicalDefinitionInput(
        "wrap", (phi.id,), formula.id,
    ), namespace="test.definition")
    definition.release_id = definition.new_symbol.release_id = owner.id
    dem.definitions.get_axiom(definition.id).release_id = owner.id
    session.flush()
    assert check_release_dependencies(session, owner.id) == []

    symbol = definition.new_symbol
    targets = {
        "self": owner.id, "dependency": dependency.id,
        "undeclared": unrelated.id, "null": None,
    }
    symbol.release_id = targets[ownership]
    session.flush()
    violations = check_release_dependencies(session, owner.id)
    references = {
        violation.reference for violation in violations
        if violation.source_kind == "definition"
        and violation.source_public_id == definition.public_id
        and violation.target_kind == "symbol"
        and violation.target_public_id == symbol.public_id
    }
    expected = ownership in {"undeclared", "null"}
    assert ("definition.new_symbol_id" in references) == expected
    assert ("definition.new_symbol_id,namespace_id,name" in references) == expected
