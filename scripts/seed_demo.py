"""
Demo data and reference tables from scripts/demo.json (spec §7).

    python -m scripts.seed_demo

Safe to run again: reference rows are updated, nothing is duplicated; the demo user
("demo" / "bloom-demo-2026") is re-created with dates around today.
"""

import calendar
import json
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.core.timeutils import local_today, utc_now
from app.models.achievements import Achievement, AchievementCategory
from app.models.braindump import BrainDumpItem
from app.models.diary import WeeklyReflection
from app.models.focus import FocusSession, FocusStatus, PomodoroSession
from app.models.garden import STAGES, Flower, Season
from app.models.goals import Goal, Milestone, MilestoneStatus
from app.models.habits import Habit, HabitCheck
from app.models.journal import JournalEntry, JournalPhoto, Tag
from app.models.planner import MonthPlan, Priority, Quote, Task
from app.models.routines import Routine, RoutineStep
from app.models.study import Deadline, DeadlineKind, ScheduleSlot, Subject
from app.models.user import Profile, User
from app.models.valley import (
    ActivityDay,
    ActivityEvent,
    GameWorld,
    ObjectKind,
    Territory,
    WorldObject,
)
from app.models.wishlist import WishCategory, WishItem, WishStatus
from app.models.worlds import (
    Decor,
    DecorKind,
    GardenWorld,
    MemoryLink,
    SeasonCollection,
    UserDecor,
)
from app.services import achievements, valley
from app.services.garden import completion_percent, stage_for_percent

DEMO_FILE = Path(__file__).with_name("demo.json")
DEMO_PHOTO = "journal/demo-photo.png"  # fixed name: a re-run overwrites it, no orphan files


def flower_sprite(code: str, stage: str) -> str:
    """Sprite path from spec §6.6: static/img/flowers/<code>/<stage>.svg."""
    return f"/static/img/flowers/{code}/{stage}.svg"


def load_reference(db: Session, data: dict | None = None) -> None:
    data = data or json.loads(DEMO_FILE.read_text(encoding="utf-8"))

    seasons: dict[str, Season] = {}
    for item in data["seasons"]:
        season = db.scalar(select(Season).where(Season.name == item["name"])) or Season()
        season.name = item["name"]
        season.start_month = item["start_month"]
        season.end_month = item["end_month"]
        db.add(season)
        seasons[season.name] = season
    db.flush()

    for item in data["flowers"]:
        flower = db.scalar(select(Flower).where(Flower.code == item["code"])) or Flower()
        flower.code = item["code"]
        flower.title = item["title"]
        flower.order = item["order"]
        flower.season_id = seasons[item["season"]].id if item["season"] else None
        for stage in STAGES:
            setattr(flower, f"sprite_{stage}", flower_sprite(item["code"], stage))
        db.add(flower)

    db.flush()
    load_garden_reference(db, data, seasons)
    load_valley_reference(db, data)

    existing_quotes = {q.text: q for q in db.scalars(select(Quote))}
    for item in data["quotes"]:
        quote = existing_quotes.get(item["text"])
        if quote is None:
            db.add(Quote(text=item["text"], author=item["author"]))
        else:
            quote.author = item["author"]

    db.commit()


def load_garden_reference(db: Session, data: dict, seasons: dict[str, Season]) -> None:
    """Decor, worlds, season collections and achievements (stage 9); matched by code / theme."""
    flowers = {f.code: f for f in db.scalars(select(Flower))}
    decors: dict[str, Decor] = {}
    for item in data.get("decors", []):
        decor = db.scalar(select(Decor).where(Decor.code == item["code"])) or Decor()
        decor.code, decor.title = item["code"], item["title"]
        decor.image = f"/static/img/pixel/{item['code']}.svg"
        decor.kind = DecorKind(item["kind"])
        db.add(decor)
        decors[decor.code] = decor
    for item in data.get("worlds", []):
        world = (
            db.scalar(select(GardenWorld).where(GardenWorld.theme == item["theme"]))
            or GardenWorld()
        )
        world.theme, world.title, world.description = (
            item["theme"],
            item["title"],
            item["description"],
        )
        world.order, world.unlock_rule = item["order"], item["rule"]
        world.background = f"world-{item['theme']}"
        world.season_id = seasons[item["season"]].id if item["season"] else None
        world.flowers = [flowers[c] for c in item["flowers"] if c in flowers]
        db.add(world)
    db.flush()
    for item in data.get("collections", []):
        season = seasons[item["season"]]
        collection = db.scalar(
            select(SeasonCollection).where(
                SeasonCollection.season_id == season.id, SeasonCollection.title == item["title"]
            )
        ) or SeasonCollection(season_id=season.id, title=item["title"])
        collection.decors = [decors[c] for c in item["decors"]]
        db.add(collection)
    for item in data.get("achievements", []):
        ach = (
            db.scalar(select(Achievement).where(Achievement.code == item["code"])) or Achievement()
        )
        ach.code, ach.title, ach.description = item["code"], item["title"], item["description"]
        ach.icon, ach.rule = item["icon"], item["rule"]
        ach.category = AchievementCategory(item["category"])
        ach.reward_decor_id = decors[item["reward"]].id if item.get("reward") else None
        ach.season_id = seasons[item["season"]].id if item.get("season") else None
        db.add(ach)


def load_valley_reference(db: Session, data: dict) -> None:
    """Starlight Valley: game worlds, territories with JSON unlock rules, objects (stage 10)."""
    decors = {d.code: d for d in db.scalars(select(Decor))}
    for item in data.get("game_worlds", []):
        world = db.scalar(select(GameWorld).where(GameWorld.code == item["code"])) or GameWorld()
        world.code, world.title, world.description = (
            item["code"],
            item["title"],
            item["description"],
        )
        world.background, world.order, world.is_active = item["background"], item["order"], True
        db.add(world)
        db.flush()
        for order, t in enumerate(item["territories"], start=1):
            query = select(Territory).where(
                Territory.world_id == world.id, Territory.code == t["code"]
            )
            territory = db.scalar(query) or Territory()
            territory.world_id, territory.code, territory.title = world.id, t["code"], t["title"]
            territory.description, territory.order = t["description"], order
            territory.background = f"/static/img/valley/{t['code']}/background.svg"
            territory.map_x, territory.map_y = t["map"]
            territory.unlock_rule = {"type": "activity_streak", "days": t["days"]}
            db.add(territory)
            db.flush()
            existing = {o.code: o for o in db.scalars(
                select(WorldObject).where(WorldObject.territory_id == territory.id))}  # fmt: skip
            for o in t["objects"]:
                obj = existing.get(o["code"]) or WorldObject(territory_id=territory.id)
                obj.code, obj.kind, obj.title = o["code"], ObjectKind(o["kind"]), o["title"]
                obj.description = o["description"]
                obj.image = o.get("image") or f"/static/img/valley/objects/{o['code']}.svg"
                obj.pos_x, obj.pos_y = o["x"], o["y"]
                obj.is_hidden = bool(o.get("hidden"))
                obj.reward_decor_id = decors[o["reward"]].id if o.get("reward") else None
                db.add(obj)


def demo_photo() -> bytes:
    """A 320×320 pixel «photo» for the demo diary: a sakura bouquet in the park."""
    from scripts.build_sprites import C, bloom, png

    scene = {(x, y): C["sky-blue"] if y < 22 else C["mint"] for x in range(32) for y in range(32)}
    scene |= {(x, y): C["glow"] for x in range(24, 28) for y in range(3, 7)}  # sun
    scene |= bloom("sakura")
    scale = 10
    big = {
        (x * scale + i, y * scale + j): color
        for (x, y), color in scene.items()
        for i in range(scale)
        for j in range(scale)
    }
    return png(big, 32 * scale)


def _months_back(first: date, n: int) -> date:
    for _ in range(n):
        first = (first - timedelta(days=1)).replace(day=1)
    return first


def load_demo_user(db: Session, data: dict | None = None, today: date | None = None) -> User:
    """Re-create the demo user with subjects, months, tasks, habits, sessions and reflections."""
    data = (data or json.loads(DEMO_FILE.read_text(encoding="utf-8")))["demo"]
    today = today or local_today()
    rng = random.Random(42)  # the same demo every time
    info = data["user"]

    existing = db.scalar(select(User).where(User.username == info["username"]))
    if existing is not None:
        if existing.email != info["email"]:
            raise SystemExit(f"Пользователь {info['username']} уже существует и не является демо.")
        db.delete(existing)  # cascades to all demo data
        db.flush()

    user = User(
        username=info["username"],
        email=info["email"],
        hashed_password=hash_password(info["password"]),
    )
    user.profile = Profile(
        display_name=info["display_name"],
        accent_color=info["accent_color"],
        semester_goal=info["semester_goal"],
        last_active_at=utc_now(),
    )
    db.add(user)
    db.flush()

    subjects = {}
    for item in data["subjects"]:
        subjects[item["name"]] = Subject(user_id=user.id, **item)
        db.add(subjects[item["name"]])
    db.flush()
    subject_list = list(subjects.values())

    for item in data["schedule"]:
        start = time.fromisoformat(item["start"])
        end = (datetime.combine(today, start) + timedelta(minutes=90)).time()
        db.add(
            ScheduleSlot(
                user_id=user.id,
                subject_id=subjects[item["subject"]].id,
                weekday=item["weekday"],
                start_time=start,
                end_time=end,
            )
        )

    for item in data["deadlines"]:
        db.add(
            Deadline(
                user_id=user.id,
                subject_id=subjects[item["subject"]].id,
                title=item["title"],
                kind=DeadlineKind(item["kind"]),
                due_date=today + timedelta(days=item["days"]),
            )
        )

    flowers = {f.code: f for f in db.scalars(select(Flower))}
    titles = data["task_titles"]

    def add_task(plan: MonthPlan, day: date, done: bool, **fields) -> None:
        fields.setdefault("title", rng.choice(titles))
        if "subject_id" not in fields:
            subject = rng.choice([*subject_list, None])
            fields["subject_id"] = subject.id if subject else None
        fields.setdefault("priority", Priority(rng.choice(["low", "mid", "mid", "high"])))
        done_at = datetime.combine(day, time(13), tzinfo=settings.tz) if done else None
        db.add(
            Task(user_id=user.id, month_plan_id=plan.id, date=day, is_done=done, done_at=done_at,
                 **fields)
        )  # fmt: skip

    first = today.replace(day=1)
    for item in data["past_months"]:
        day = _months_back(first, item["months_ago"])
        flower = flowers.get(item["flower"])
        plan = MonthPlan(
            user_id=user.id,
            year=day.year,
            month=day.month,
            title=item["title"],
            main_goal="Не отставать от программы",
            focus_goals=["Сдавать лабораторные вовремя", "Спорт 3 раза в неделю"],
            flower_id=flower.id if flower else None,
        )
        db.add(plan)
        db.flush()
        total, done = 20, round(20 * item["done_share"])
        last = calendar.monthrange(day.year, day.month)[1]
        for i in range(total):
            add_task(plan, day.replace(day=rng.randint(1, last)), i < done)
        plan.final_stage = stage_for_percent(completion_percent(done, total))

    current = data["current_month"]
    season_flower = next(
        (f for f in flowers.values() if f.season and f.season.contains(today.month)), None
    )
    plan = MonthPlan(
        user_id=user.id,
        year=today.year,
        month=today.month,
        title=current["title"],
        main_goal=current["main_goal"],
        focus_goals=current["focus_goals"],
        flower_id=season_flower.id if season_flower else None,
    )
    db.add(plan)
    db.flush()
    for n in range(1, calendar.monthrange(today.year, today.month)[1] + 1):
        day = today.replace(day=n)
        if day == today:
            continue
        for _ in range(rng.choice([0, 1, 1, 2, 3])):
            add_task(plan, day, day < today and rng.random() < 0.8)
    for item in data["today_tasks"]:
        subject = subjects.get(item["subject"]) if item["subject"] else None
        add_task(
            plan,
            today,
            item["done"],
            title=item["title"],
            subject_id=subject.id if subject else None,
            priority=Priority(item["priority"]),
        )

    habits_by_title: dict[str, Habit] = {}
    for item in data["habits"]:
        habit = Habit(user_id=user.id, title=item["title"], emoji=item["emoji"])
        db.add(habit)
        db.flush()
        habits_by_title[habit.title] = habit
        for days_ago in range(1, 40):
            full = item["chance"] >= 1.0
            if (full and days_ago <= 7) or (not full and rng.random() < item["chance"]):
                db.add(HabitCheck(habit_id=habit.id, date=today - timedelta(days=days_ago)))

    now = utc_now()
    for days_ago in range(10):
        for _ in range(rng.randint(1, 3)):
            db.add(
                PomodoroSession(
                    user_id=user.id,
                    subject_id=rng.choice(subject_list).id,
                    started_at=now - timedelta(days=days_ago, hours=rng.randint(1, 8)),
                    duration_min=rng.choice([25, 25, 50]),
                )
            )

    monday = today - timedelta(days=today.weekday())
    for item in data["reflections"]:
        fields = {k: v for k, v in item.items() if k != "weeks_ago"}
        db.add(
            WeeklyReflection(
                user_id=user.id, week_start=monday - timedelta(weeks=item["weeks_ago"]), **fields
            )
        )

    month_last = calendar.monthrange(today.year, today.month)[1]
    for item in data.get("goals", []):
        goal = Goal(user_id=user.id, title=item["title"], description=item["description"],
                    start_date=today - timedelta(days=30),
                    due_date=today + timedelta(days=item["due_days"]))  # fmt: skip
        db.add(goal)
        db.flush()
        for order, ms in enumerate(item["milestones"]):
            milestone = Milestone(goal_id=goal.id, title=ms["title"], order=order,
                                  status=MilestoneStatus(ms["status"]))  # fmt: skip
            db.add(milestone)
            db.flush()
            for title, shift, done in ms["tasks"]:
                # kept inside the current month so the tasks belong to its plan
                day = today.replace(day=min(max(today.day + shift, 1), month_last))
                add_task(plan, day, done, title=title, milestone_id=milestone.id)

    for item in data.get("routines", []):
        routine = Routine(user_id=user.id, title=item["title"], icon=item["icon"])
        routine.steps = [
            RoutineStep(order=i, title=title,
                        habit_id=habits_by_title[habit].id if habit in habits_by_title else None)
            for i, (title, habit) in enumerate(item["steps"])
        ]  # fmt: skip
        db.add(routine)

    focus_tasks = db.scalars(
        select(Task).where(Task.month_plan_id == plan.id, Task.date == today)
    ).all()
    for days_ago, minutes in data.get("focus_sessions", []):
        started = utc_now() - timedelta(days=days_ago, hours=3)
        task = focus_tasks[days_ago % len(focus_tasks)] if focus_tasks else None
        db.add(FocusSession(
            user_id=user.id, task_id=task.id if task else None,
            planned_min=minutes, actual_min=minutes, started_at=started,
            ended_at=started + timedelta(minutes=minutes), status=FocusStatus.finished,
        ))  # fmt: skip

    tags: dict[str, Tag] = {}
    for item in data.get("journal", []):
        day = today - timedelta(days=item["days_ago"])
        if item.get("years_ago"):
            day = _years_back(day, item["years_ago"])
        for name in item["tags"]:
            tags.setdefault(name, Tag(user_id=user.id, name=name))
        entry = JournalEntry(
            user_id=user.id,
            title=item["title"],
            text=item["text"],
            date=day,
            mood=item["mood"],
            tags=[tags[name] for name in item["tags"]],
        )
        if item.get("photo"):  # earns «Первое фото в дневнике» → the photo frame
            target = settings.MEDIA_DIR / DEMO_PHOTO
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(demo_photo())
            entry.photos = [JournalPhoto(image_path=DEMO_PHOTO)]
        db.add(entry)

    for item in data.get("braindump", []):
        db.add(
            BrainDumpItem(
                user_id=user.id, text=item["text"], is_processed=item.get("processed", False)
            )
        )

    for item in data.get("wishlist", []):
        done = item.get("done_days_ago")
        db.add(
            WishItem(
                user_id=user.id,
                title=item["title"],
                category=WishCategory(item["category"]),
                description=item.get("description", ""),
                date=today - timedelta(days=(done or 0) + 14),
                status=WishStatus.done if done is not None else WishStatus.active,
                done_at=today - timedelta(days=done) if done is not None else None,
            )
        )

    db.commit()

    # activity days in a row up to today, then the valley opens what the streak has reached
    events = list(ActivityEvent)
    for n in range(data.get("activity_streak_days", 0)):
        event = events[n % len(events)]
        db.add(ActivityDay(user_id=user.id, date=today - timedelta(days=n), first_event=event))
    db.commit()
    valley.check_unlocks(db, user)

    # what the demo history has earned: achievements, decor, worlds (stage 9)
    achievements.check(db, user)
    worlds_by_theme = {w.theme: w for w in db.scalars(select(GardenWorld))}
    inventory = {
        ud.decor.code: ud
        for ud in db.scalars(select(UserDecor).where(UserDecor.user_id == user.id))
    }
    entries = db.scalars(select(JournalEntry).where(JournalEntry.user_id == user.id)
                         .order_by(JournalEntry.date.desc()).limit(2)).all()  # fmt: skip
    for code, theme, x, y in data.get("placed_decor", []):
        item, world = inventory.get(code), worlds_by_theme.get(theme)
        if item is None or world is None:
            continue
        item.world_id, item.pos_x, item.pos_y, item.is_placed = world.id, x, y, True
        if item.decor.kind is DecorKind.memory:
            item.memories = [MemoryLink(entry_id=e.id) for e in entries]
    db.commit()
    return user


def _years_back(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def main() -> None:
    with SessionLocal() as db:
        load_reference(db)
        load_demo_user(db)
    print("Справочники загружены: сезоны, цветы, цитаты.")
    print("Демо-пользователь: demo / bloom-demo-2026")


if __name__ == "__main__":
    main()
