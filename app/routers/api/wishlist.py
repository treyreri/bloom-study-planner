"""Wishlist."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.wishlist import WishItem
from app.schemas.wishlist import WishCreate, WishDone, WishFilters, WishRead, WishUpdate
from app.services import wishlist

router = APIRouter(prefix="/wishlist", tags=["wishlist"])


@router.get("/", response_model=list[WishRead], summary="Желания (фильтр по категории и статусу)")
def list_wishes(user: CurrentUser, db: DbSession, filters: Annotated[WishFilters, Depends()]):
    return wishlist.list_wishes(db, user, filters)


@router.post("/", response_model=WishRead, status_code=status.HTTP_201_CREATED,
             summary="Новое желание")  # fmt: skip
def create_wish(data: WishCreate, user: CurrentUser, db: DbSession):
    return wishlist.create_wish(db, user, data)


@router.get("/{wish_id}", response_model=WishRead, summary="Одно желание")
def read_wish(wish_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, WishItem, wish_id, user)


@router.patch("/{wish_id}", response_model=WishRead, summary="Изменить желание")
def update_wish(wish_id: int, data: WishUpdate, user: CurrentUser, db: DbSession):
    return wishlist.update_wish(db, get_owned_or_404(db, WishItem, wish_id, user), data)


@router.delete("/{wish_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить желание")
def delete_wish(wish_id: int, user: CurrentUser, db: DbSession):
    wishlist.delete_wish(db, get_owned_or_404(db, WishItem, wish_id, user))


@router.post("/{wish_id}/done", response_model=WishRead, summary="Отметить реализованным")
def mark_done(wish_id: int, user: CurrentUser, db: DbSession, data: WishDone | None = None):
    return wishlist.mark_done(db, get_owned_or_404(db, WishItem, wish_id, user), data or WishDone())


@router.post("/{wish_id}/image", response_model=WishRead,
             summary="Изображение желания (JPEG, PNG или WebP, до 5 МБ)")  # fmt: skip
async def set_image(
    wish_id: int, user: CurrentUser, db: DbSession, image: Annotated[UploadFile, File()]
):
    return await wishlist.set_image(db, get_owned_or_404(db, WishItem, wish_id, user), image)
