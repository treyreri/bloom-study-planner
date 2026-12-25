"""All REST routers under /api/v1."""

from fastapi import APIRouter

from app.routers.api import (
    auth,
    braindump,
    dashboard,
    diary,
    focus,
    garden,
    goals,
    habits,
    journal,
    months,
    notifications,
    profile,
    review,
    routines,
    study,
    tasks,
    valley,
    wishlist,
    worlds,
)

api_router = APIRouter(prefix="/api/v1")
for router in (
    auth.router,
    profile.router,
    dashboard.router,
    notifications.router,
    months.router,
    tasks.router,
    study.subjects,
    study.deadlines,
    study.schedule,
    habits.router,
    focus.router,
    diary.router,
    garden.router,
    journal.router,
    journal.tags,
    braindump.router,
    wishlist.router,
    goals.router,
    goals.milestones,
    routines.router,
    focus.sessions,
    review.router,
    worlds.router,
    valley.router,
):
    api_router.include_router(router)
