from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session as DbSession

from ..clock import now_for
from ..db import get_db
from ..deps import get_current_user
from ..locks import lock_item
from ..models import GrimoireSession, Item, Loan, User
from ..rules.catalog import removal_rejection

router = APIRouter()

# CAT-05: fixed by kind, not chosen by the caller. A grimoire always has exactly
# one copy; an ordinary book always has two (spec section 4).
COPIES_BY_KIND = {"book": 2, "grimoire": 1}


class AddItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1)
    kind: Literal["book", "grimoire"]  # CAT-01: an item is one or the other, nothing else


class ItemResponse(BaseModel):
    item_id: int
    title: str
    kind: str
    copies: int


class ItemDeletedResponse(BaseModel):
    item_id: int
    title: str
    kind: str


@router.post("/items", status_code=201, response_model=ItemResponse)
def add_item(
    body: AddItemRequest,
    current_user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    if current_user.role != "librarian":
        raise HTTPException(status_code=403, detail="Only librarians can add items to the catalog")  # CAT-03, AUTH-05

    item = Item(title=body.title, kind=body.kind, copies=COPIES_BY_KIND[body.kind])
    db.add(item)
    db.commit()
    return ItemResponse(item_id=item.id, title=item.title, kind=item.kind, copies=item.copies)


@router.get("/items", response_model=list[ItemResponse])
def list_items(
    current_user: User = Depends(get_current_user),  # any authenticated user, reader or librarian (CAT-02)
    db: DbSession = Depends(get_db),
):
    items = db.query(Item).order_by(Item.id).all()
    return [ItemResponse(item_id=item.id, title=item.title, kind=item.kind, copies=item.copies) for item in items]


@router.delete("/items/{item_id}", response_model=ItemDeletedResponse)
def remove_item(
    item_id: int = Path(ge=1),
    current_user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    if current_user.role != "librarian":
        raise HTTPException(status_code=403, detail="Only librarians can remove items from the catalog")  # CAT-04, AUTH-05

    # Locked before anything is read: a borrow or session start for this item that is in flight
    # finishes first, and one that arrives later finds the item gone (CAT-04).
    lock_item(db, item_id)

    item = db.get(Item, item_id)
    if item is None:
        db.rollback()
        raise HTTPException(status_code=404, detail="Item not found")

    # A librarian has no clock of their own (design.md section 5): real time, same as
    # now_for() already falls back to for any user whose clock_time is unset or ignored.
    now = now_for(current_user)

    has_active_loan = (
        db.query(Loan).filter(Loan.item_id == item.id, Loan.returned_at.is_(None)).count() > 0
    )
    has_active_session = (
        db.query(GrimoireSession).filter(GrimoireSession.item_id == item.id, GrimoireSession.ends_at > now).count()
        > 0
    )
    reason = removal_rejection(has_active_loan, has_active_session)
    if reason is not None:
        db.rollback()
        raise HTTPException(status_code=409, detail=reason)

    db.delete(item)
    db.commit()
    return ItemDeletedResponse(item_id=item_id, title=item.title, kind=item.kind)
