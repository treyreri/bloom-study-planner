"""Garden: the flower reference list and the fixed bouquets of «Мой сад» (spec §5.7)."""

from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.schemas.garden import Bouquet, FlowerRead
from app.services import garden

router = APIRouter(tags=["garden"])


@router.get("/flowers/", response_model=list[FlowerRead], summary="Цветы с адресами спрайтов")
def list_flowers(user: CurrentUser, db: DbSession):
    return garden.list_flowers(db)


@router.get("/garden/bouquets", response_model=list[Bouquet],
            summary="Зафиксированные месяцы и стадии цветов")  # fmt: skip
def bouquets(user: CurrentUser, db: DbSession):
    return garden.bouquets(db, user.id)
