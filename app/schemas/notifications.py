"""Schema of GET /notifications/ (the bell on the Today page)."""

import datetime as dt

from pydantic import BaseModel

from app.schemas.planner import TaskRead
from app.schemas.study import DeadlineUpcoming


class Notifications(BaseModel):
    date: dt.date
    upcoming_deadlines: list[DeadlineUpcoming]
    overdue_deadlines: list[DeadlineUpcoming]
    overdue_tasks: list[TaskRead]
    overdue_tasks_count: int
    today_tasks: list[TaskRead]
