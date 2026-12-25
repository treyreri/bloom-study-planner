"""Garden: the flower reference list (worlds, decor etc. come in stage 9)."""

from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.schemas.garden import FlowerRead
from app.services import garden

router = APIRouter(tags=["garden"])


@router.get("/flowers/", response_model=list[FlowerRead], summary="Цветы с адресами спрайтов")
def list_flowers(user: CurrentUser, db: DbSession):
    return garden.list_flowers(db)
