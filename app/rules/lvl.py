from .loan import LEVEL_LIMITS

# LVL-01: there are exactly three levels; order matters only to tell an
# upgrade from a downgrade (LVL-04 vs LVL-05/LVL-06).
LEVEL_ORDER = ["apprentice", "mage", "archmage"]


def level_change_rejection(current_level: str, new_level: str, books_on_loan: int) -> str | None:
    """LVL-04, LVL-05, LVL-06: the reason a level change is rejected, or None if allowed.

    Upgrading (or setting the same level) is always allowed. Downgrading is allowed
    only if `books_on_loan` does not exceed the new level's limit; otherwise the
    message states that limit and the current count (LVL-06)."""
    if LEVEL_ORDER.index(new_level) >= LEVEL_ORDER.index(current_level):
        return None
    limit = LEVEL_LIMITS[new_level]
    if books_on_loan > limit:
        return (
            f"Cannot downgrade to {new_level}: the limit is {limit} books on loan, "
            f"but this reader has {books_on_loan}"
        )
    return None
