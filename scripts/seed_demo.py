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
from app.models.admissions import Application, DocumentItem
from app.models.bag import SubjectItem
from app.models.braindump import BrainDumpItem
from app.models.diary import WeeklyReflection
from app.models.focus import FocusSession, FocusStatus, PomodoroSession
from app.models.garden import STAGES, Flower, Season
from app.models.goals import Goal, Milestone, MilestoneStatus
from app.models.habits import Habit, HabitCheck
from app.models.journal import JournalEntry, JournalPhoto, Tag
from app.models.learning import Example, Language, Term, Topic, Track, Word
from app.models.letters import Letter
from app.models.planner import MonthPlan, Priority, Quote, Task
from app.models.routines import Routine, RoutineStep
from app.models.study import Deadline, DeadlineKind, ScheduleSlot, Subject
from app.models.user import Profile, User
from app.models.wishlist import WishCategory, WishItem, WishStatus
from app.models.writing import Prompt, WritingEntry
from app.services.garden import completion_percent, stage_for_percent
from app.services.letters import unlock_moment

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

    shared = {(p.locale, p.genre, p.question) for p in db.scalars(
        select(Prompt).where(Prompt.owner_id.is_(None))
    )}  # fmt: skip
    for locale, genres in data.get("prompts", {}).items():
        for genre, questions in genres.items():
            for question in questions:
                if (locale, genre, question) not in shared:
                    db.add(Prompt(owner_id=None, locale=locale, genre=genre, question=question))

    existing_quotes = {q.text: q for q in db.scalars(select(Quote))}
    for item in data["quotes"]:
        quote = existing_quotes.get(item["text"])
        if quote is None:
            db.add(Quote(text=item["text"], author=item["author"]))
        else:
            quote.author = item["author"]

    db.commit()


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


def add_months(day: date, months: int) -> date:
    """The same day `months` later; the 31st becomes the last day of a shorter month."""
    index = day.month - 1 + months
    year, month = day.year + index // 12, index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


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

    for name, titles in data.get("subject_items", {}).items():
        for title in titles:
            db.add(SubjectItem(subject_id=subjects[name].id, title=title.strip()))

    for item in data.get("applications", []):
        app = Application(
            user_id=user.id, university=item["university"], program=item["program"],
            round=item["round"], deadline_date=today + timedelta(days=item["due_days"]),
            deadline_time=time.fromisoformat(item["time"]) if item["time"] else None,
            timezone=item["timezone"], portal_url=item["portal_url"],
        )  # fmt: skip
        app.documents = [
            DocumentItem(title=title, position=i, ready=ready)
            for i, (title, ready) in enumerate(item["documents"])
        ]
        db.add(app)

    for item in data.get("tracks", []):
        track = Track(user_id=user.id, title=item["title"])
        track.topics = [
            Topic(title=topic["title"], terms=[Term(**term) for term in topic["terms"]])
            for topic in item["topics"]
        ]
        db.add(track)

    for item in data.get("languages", []):
        language = Language(user_id=user.id, name=item["name"], locale=item["locale"],
                            direction=item["direction"])  # fmt: skip
        db.add(language)
        db.flush()
        for word in item["words"]:
            db.add(Word(
                language_id=language.id, expression=word["expression"],
                translation=word["translation"], pronunciation=word["pronunciation"],
                notes=word["notes"],
                examples=[Example(sentence=s, translation=tr, position=i)
                          for i, (s, tr) in enumerate(word["examples"])],
            ))  # fmt: skip

    languages = {lang.name: lang for lang in db.scalars(
        select(Language).where(Language.user_id == user.id)
    )}  # fmt: skip
    for item in data.get("writing", []):
        db.add(WritingEntry(
            language_id=languages[item["language"]].id, title=item["title"],
            prompt_snapshot=item["prompt"], body=item["body"], status=item["status"],
        ))  # fmt: skip

    now = utc_now()
    for item in data.get("letters", []):
        # one letter waits for its date, the other one's date has already passed (for the demo)
        if "open_in_months" in item:
            open_date = add_months(today, item["open_in_months"])
        else:
            open_date = today - timedelta(days=item["open_days_ago"])
        db.add(Letter(
            user_id=user.id, envelope_title=item["envelope_title"], body=item["body"],
            open_date=open_date, timezone=item["timezone"],
            unlock_at=unlock_moment(open_date, item["timezone"]),
            sealed_at=now - timedelta(days=item["sealed_days_ago"]),
        ))  # fmt: skip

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
                    start_date=today - timedelta(days=item.get("start_days_ago", 30)),
                    due_date=today + timedelta(days=item["due_days"]),
                    long_term=item.get("long_term", False), initial=item.get("initial"),
                    current=item.get("current"), target=item.get("target"),
                    unit=item.get("unit", ""))  # fmt: skip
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
        if item.get("photo"):  # a generated picture, so the demo shows an entry with a photo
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
