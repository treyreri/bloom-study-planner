"""Month plans: list, CRUD, calendar grid and the month's flower."""

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.planner import MonthPlan
from app.schemas.garden import MonthGarden
from app.schemas.planner import MonthCalendar, MonthPlanCreate, MonthPlanRead, MonthPlanUpdate
from app.services import common, garden, planner

router = APIRouter(prefix="/months", tags=["months"])


@router.get("/", response_model=list[MonthPlanRead], summary="Мои месяцы")
def list_months(user: CurrentUser, db: DbSession):
    return planner.list_months(db, user)


@router.post(
    "/", response_model=MonthPlanRead, status_code=status.HTTP_201_CREATED,
    summary="Создать месяц (409, если такой месяц уже есть)",
)  # fmt: skip
def create_month(data: MonthPlanCreate, user: CurrentUser, db: DbSession):
    return planner.create_month(db, user, data)


@router.get("/{month_id}", response_model=MonthPlanRead, summary="Один месяц")
def read_month(month_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, MonthPlan, month_id, user)


@router.patch("/{month_id}", response_model=MonthPlanRead, summary="Изменить месяц")
def update_month(month_id: int, data: MonthPlanUpdate, user: CurrentUser, db: DbSession):
    plan = get_owned_or_404(db, MonthPlan, month_id, user)
    return planner.update_month(db, plan, data)


@router.delete("/{month_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить месяц")
def delete_month(month_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, MonthPlan, month_id, user))


@router.get("/{month_id}/calendar", response_model=MonthCalendar, summary="Задачи по дням")
def month_calendar(month_id: int, user: CurrentUser, db: DbSession):
    return planner.month_calendar(db, get_owned_or_404(db, MonthPlan, month_id, user))


@router.get(
    "/{month_id}/garden", response_model=MonthGarden,
    summary="Процент, стадия, цветок и спрайт текущей стадии",
)  # fmt: skip
def month_garden(month_id: int, user: CurrentUser, db: DbSession):
    plan = get_owned_or_404(db, MonthPlan, month_id, user)
    garden.lock_finished_months(db, user.id)  # an ended month shows its fixed bouquet
    db.refresh(plan)
    return garden.month_garden(db, plan)
