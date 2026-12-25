"""Study: subjects, deadlines (with the upcoming ones) and the weekly schedule."""

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.study import Deadline, ScheduleSlot, Subject
from app.schemas.study import (
    DeadlineCreate,
    DeadlineRead,
    DeadlineUpcoming,
    DeadlineUpdate,
    ScheduleSlotCreate,
    ScheduleSlotRead,
    ScheduleSlotUpdate,
    SubjectCreate,
    SubjectRead,
    SubjectUpdate,
)
from app.services import common, study

subjects = APIRouter(prefix="/subjects", tags=["study"])
deadlines = APIRouter(prefix="/deadlines", tags=["study"])
schedule = APIRouter(prefix="/schedule", tags=["study"])
CREATED = status.HTTP_201_CREATED
NO_CONTENT = status.HTTP_204_NO_CONTENT


# --- subjects -------------------------------------------------------------------


@subjects.get("/", response_model=list[SubjectRead], summary="Предметы")
def list_subjects(user: CurrentUser, db: DbSession):
    return study.list_subjects(db, user)


@subjects.post("/", response_model=SubjectRead, status_code=CREATED, summary="Создать предмет")
def create_subject(data: SubjectCreate, user: CurrentUser, db: DbSession):
    return study.create_subject(db, user, data)


@subjects.get("/{subject_id}", response_model=SubjectRead, summary="Один предмет")
def read_subject(subject_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, Subject, subject_id, user)


@subjects.patch("/{subject_id}", response_model=SubjectRead, summary="Изменить предмет")
def update_subject(subject_id: int, data: SubjectUpdate, user: CurrentUser, db: DbSession):
    subject = get_owned_or_404(db, Subject, subject_id, user)
    return study.update_subject(db, user, subject, data)


@subjects.delete("/{subject_id}", status_code=NO_CONTENT,
                 summary="Удалить предмет (задачи остаются без предмета)")  # fmt: skip
def delete_subject(subject_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, Subject, subject_id, user))


# --- deadlines ------------------------------------------------------------------


@deadlines.get("/", response_model=list[DeadlineRead], summary="Дедлайны (по дате)")
def list_deadlines(user: CurrentUser, db: DbSession):
    return study.list_deadlines(db, user)


@deadlines.post("/", response_model=DeadlineRead, status_code=CREATED, summary="Создать дедлайн")
def create_deadline(data: DeadlineCreate, user: CurrentUser, db: DbSession):
    return study.create_deadline(db, user, data)


# declared before /{deadline_id}
@deadlines.get("/upcoming", response_model=list[DeadlineUpcoming],
               summary="Ближайшие 3 дедлайна и сколько дней до них")  # fmt: skip
def upcoming_deadlines(user: CurrentUser, db: DbSession):
    return study.upcoming_deadlines(db, user)


@deadlines.get("/{deadline_id}", response_model=DeadlineRead, summary="Один дедлайн")
def read_deadline(deadline_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, Deadline, deadline_id, user)


@deadlines.patch("/{deadline_id}", response_model=DeadlineRead, summary="Изменить дедлайн")
def update_deadline(deadline_id: int, data: DeadlineUpdate, user: CurrentUser, db: DbSession):
    deadline = get_owned_or_404(db, Deadline, deadline_id, user)
    return study.update_deadline(db, user, deadline, data)


@deadlines.delete("/{deadline_id}", status_code=NO_CONTENT, summary="Удалить дедлайн")
def delete_deadline(deadline_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, Deadline, deadline_id, user))


# --- schedule -------------------------------------------------------------------


@schedule.get("/", response_model=list[ScheduleSlotRead], summary="Расписание недели")
def list_slots(user: CurrentUser, db: DbSession):
    return study.list_slots(db, user)


@schedule.post("/", response_model=ScheduleSlotRead, status_code=CREATED, summary="Добавить пару")
def create_slot(data: ScheduleSlotCreate, user: CurrentUser, db: DbSession):
    return study.create_slot(db, user, data)


@schedule.get("/{slot_id}", response_model=ScheduleSlotRead, summary="Одна пара")
def read_slot(slot_id: int, user: CurrentUser, db: DbSession):
    return get_owned_or_404(db, ScheduleSlot, slot_id, user)


@schedule.patch("/{slot_id}", response_model=ScheduleSlotRead, summary="Изменить пару")
def update_slot(slot_id: int, data: ScheduleSlotUpdate, user: CurrentUser, db: DbSession):
    slot = get_owned_or_404(db, ScheduleSlot, slot_id, user)
    return study.update_slot(db, user, slot, data)


@schedule.delete("/{slot_id}", status_code=NO_CONTENT, summary="Удалить пару")
def delete_slot(slot_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, ScheduleSlot, slot_id, user))
