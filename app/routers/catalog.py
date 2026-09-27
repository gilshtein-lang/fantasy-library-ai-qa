from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session as DbSession

from ..db import get_db
from ..deps import get_current_user
from ..models import Item, User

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
