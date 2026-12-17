"""Recognize only errors raised by DEM's installed mathematical guards."""
from dem.db.package_triggers import PUBLISHED_GUARDS
from dem.db.triggers import (
    TIER_A_GUARD_MESSAGES,
    TIER_B_IMMUTABILITY_GUARD_MESSAGES,
)


MESSAGES = {message: name for name, message in TIER_B_IMMUTABILITY_GUARD_MESSAGES.items()}
MESSAGES.update({message: name for name, message in TIER_A_GUARD_MESSAGES.items()})
MESSAGES["formula is not well-formed"] = "formula_wellformed"
MESSAGES.update({f"published release is immutable: {guard.name}": guard.name for guard in PUBLISHED_GUARDS})


def known_guard(exc):
    original = exc.orig
    # Neither generic constraint violations nor arbitrary text containing a
    # message qualify. PostgreSQL context/SQL is never returned to the caller.
    if getattr(original, "sqlstate", None) == "23514" or getattr(original, "pgcode", None) == "23514":
        return MESSAGES.get(getattr(getattr(original, "diag", None), "message_primary", None))
    return None
