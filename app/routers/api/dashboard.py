"""The "Today" dashboard."""

from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.schemas.dashboard import Dashboard
from app.services import dashboard

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=Dashboard, summary="Всё для главной одним запросом")
def read_dashboard(user: CurrentUser, db: DbSession):
    return dashboard.dashboard(db, user)
