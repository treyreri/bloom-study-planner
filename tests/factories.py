"""Small helpers that create rows directly in the test database."""

from datetime import date

from sqlalchemy.orm import Session

from app.models.planner import MonthPlan, Priority, Task
from app.models.study import Subject
from app.models.user import User


def make_plan(db: Session, user: User, year: int, month: int, **extra) -> MonthPlan:
    plan = MonthPlan(user_id=user.id, year=year, month=month, title=f"{month}/{year}", **extra)
    db.add(plan)
    db.commit()
    return plan


def make_task(db: Session, user: User, plan: MonthPlan, day: date | None = None, **extra) -> Task:
    day = day or date(plan.year, plan.month, 1)
    extra.setdefault("priority", Priority.mid)
    extra.setdefault("title", "Задача")
    task = Task(user_id=user.id, month_plan_id=plan.id, date=day, **extra)
    db.add(task)
    db.commit()
    return task


def make_subject(db: Session, user: User, name: str = "SQL") -> Subject:
    subject = Subject(user_id=user.id, name=name)
    db.add(subject)
    db.commit()
    return subject
