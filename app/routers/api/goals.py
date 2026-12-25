"""Goal Journey: goals, the journey of a goal and milestones (spec §3.19, §5.8)."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import CurrentUser, DbSession, get_owned_or_404
from app.models.goals import Goal, GoalStatus
from app.schemas.goals import (
    GoalCreate,
    GoalJourney,
    GoalRead,
    GoalUpdate,
    MilestoneCreate,
    MilestoneRead,
    MilestoneUpdate,
)
from app.services import common, goals

router = APIRouter(prefix="/goals", tags=["goals"])
milestones = APIRouter(prefix="/milestones", tags=["goals"])


@router.get("/", response_model=list[GoalRead], summary="Цели с прогрессом")
def list_goals(
    user: CurrentUser,
    db: DbSession,
    status_: Annotated[GoalStatus | None, Query(alias="status")] = None,
    long_term: Annotated[bool | None, Query(description="true — вкладка «Долгосрочные»")] = None,
):
    return goals.list_goals(db, user, status_, long_term)


@router.post("/", response_model=GoalRead, status_code=status.HTTP_201_CREATED,
             summary="Создать цель")  # fmt: skip
def create_goal(data: GoalCreate, user: CurrentUser, db: DbSession):
    return goals.goal_read(db, goals.create_goal(db, user, data))


@router.get("/{goal_id}", response_model=GoalRead, summary="Одна цель")
def read_goal(goal_id: int, user: CurrentUser, db: DbSession):
    return goals.goal_read(db, get_owned_or_404(db, Goal, goal_id, user))


@router.patch("/{goal_id}", response_model=GoalRead, summary="Изменить цель")
def update_goal(goal_id: int, data: GoalUpdate, user: CurrentUser, db: DbSession):
    goal = goals.update_goal(db, user, get_owned_or_404(db, Goal, goal_id, user), data)
    return goals.goal_read(db, goal)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить цель")
def delete_goal(goal_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, get_owned_or_404(db, Goal, goal_id, user))


@router.get("/{goal_id}/journey", response_model=GoalJourney,
            summary="Путь цели: milestones с задачами и прогрессом")  # fmt: skip
def goal_journey(goal_id: int, user: CurrentUser, db: DbSession):
    return goals.journey(db, get_owned_or_404(db, Goal, goal_id, user))


@milestones.get("/", response_model=list[MilestoneRead], summary="Milestones (этапы целей)")
def list_milestones(
    user: CurrentUser, db: DbSession, goal_id: Annotated[int | None, Query()] = None
):
    return goals.list_milestones(db, user, goal_id)


@milestones.post("/", response_model=MilestoneRead, status_code=status.HTTP_201_CREATED,
                 summary="Создать milestone")  # fmt: skip
def create_milestone(data: MilestoneCreate, user: CurrentUser, db: DbSession):
    return goals.milestone_read(db, goals.create_milestone(db, user, data))


@milestones.get("/{milestone_id}", response_model=MilestoneRead, summary="Один milestone")
def read_milestone(milestone_id: int, user: CurrentUser, db: DbSession):
    milestone = goals.get_milestone_or_404(db, milestone_id, user)
    return goals.milestone_read(db, milestone, with_tasks=True)


@milestones.patch("/{milestone_id}", response_model=MilestoneRead, summary="Изменить milestone")
def update_milestone(milestone_id: int, data: MilestoneUpdate, user: CurrentUser, db: DbSession):
    milestone = goals.get_milestone_or_404(db, milestone_id, user)
    return goals.milestone_read(db, goals.update_milestone(db, user, milestone, data))


@milestones.delete("/{milestone_id}", status_code=status.HTTP_204_NO_CONTENT,
                   summary="Удалить milestone (задачи остаются)")  # fmt: skip
def delete_milestone(milestone_id: int, user: CurrentUser, db: DbSession):
    common.delete(db, goals.get_milestone_or_404(db, milestone_id, user))
