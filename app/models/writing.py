"""Writing with prompts (spec §3.13) and Future Me letters (spec §3.18, §4).

A Prompt with no owner belongs to the shared editorial set; own prompts have owner_id.
A writing entry keeps a copy of its prompt, so later edits of the set do not change it.
A letter's unlock moment is fixed in UTC when it is sealed (midnight of open_date in its zone).
"""

import datetime as dt

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.learning import Language

GENRES = ("choice", "alt_life", "letter", "mystery", "debate")


class Prompt(Base):
    __tablename__ = "prompts"
    __table_args__ = (
        CheckConstraint(
            "genre IN ('choice', 'alt_life', 'letter', 'mystery', 'debate')",
            name="genre_allowed",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    locale: Mapped[str] = mapped_column(String(20), index=True)
    genre: Mapped[str] = mapped_column(String(20))
    question: Mapped[str] = mapped_column(Text)

    def __str__(self) -> str:
        return self.question[:60]


class PromptSeen(Base):
    """History of shown prompts: the draw avoids repeats until the set is used up."""

    __tablename__ = "prompt_seen"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    prompt_id: Mapped[int] = mapped_column(ForeignKey("prompts.id", ondelete="CASCADE"))
    shown_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class WritingEntry(Base):
    __tablename__ = "writing_entries"
    __table_args__ = (CheckConstraint("status IN ('draft', 'done')", name="status_allowed"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    language_id: Mapped[int] = mapped_column(
        ForeignKey("languages.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200), default="", server_default="")
    prompt_snapshot: Mapped[str | None] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(String(10), default="draft", server_default="draft")
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    language: Mapped[Language] = relationship()


class Letter(Base):
    """Never shown in the admin; the text is returned only for a draft or an opened letter."""

    __tablename__ = "letters"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    envelope_title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    open_date: Mapped[dt.date] = mapped_column(Date)
    timezone: Mapped[str] = mapped_column(String(64))
    unlock_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    sealed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    opened_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
