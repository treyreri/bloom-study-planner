"""The notification bell of the Today page (old Django /api/v1/notifications/)."""

from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.schemas.notifications import Notifications
from app.services import notifications

router = APIRouter(tags=["dashboard"])


@router.get("/notifications/", response_model=Notifications,
            summary="Колокольчик: дедлайны (скоро и просроченные), просроченные и сегодняшние задачи")  # fmt: skip
def read_notifications(user: CurrentUser, db: DbSession):
    return notifications.notifications(db, user)
