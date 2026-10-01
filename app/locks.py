"""Row locks that make a check-then-insert atomic.

GRM-10 and LOAN-13 lock the item; GRM-06, LOAN-02 and LOAN-12 lock the reader. Removing an
item locks the item; changing a reader's level and returning a loan lock that reader (DEC-66).
A dummy UPDATE takes a write lock on the row that a plain SELECT can't get on SQLite,
and is equivalent in effect to SELECT ... FOR UPDATE on PostgreSQL.

Locks are always taken in the same order, reader first and then item, so two requests
can never wait for each other. A request that rejects after locking calls db.rollback()
to release its locks at once instead of holding them until the session is closed.
"""

from sqlalchemy import update
from sqlalchemy.orm import Session as DbSession

from .models import Item, User


def lock_reader(db: DbSession, reader_id: int) -> None:
    """Serialise one reader's own requests; other readers are untouched."""
    db.execute(update(User).where(User.id == reader_id).values(login=User.login))


def lock_item(db: DbSession, item_id: int) -> bool:
    """Serialise requests for one item; other items are untouched (GRM-04, CC-14).

    Returns False when the item no longer exists: it was removed after the caller looked it
    up and before the lock was granted, so the caller must not create anything for it."""
    result = db.execute(update(Item).where(Item.id == item_id).values(title=Item.title))
    return result.rowcount > 0
