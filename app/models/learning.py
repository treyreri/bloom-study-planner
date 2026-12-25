"""learning: terms (track → topic → term), language dictionaries and the shared practice mode
(spec §3.11, §3.12, §4). Ownership goes through the parents up to the user."""

import datetime as dt

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

# practice directions: a term shows its title; a word goes one way or the other
DIRECTIONS = ("term", "word_translation", "translation_word")


class Track(Base):
    """Направление: Backend, Frontend, AI Engineering…"""

    __tablename__ = "tracks"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(100))

    topics: Mapped[list["Topic"]] = relationship(
        back_populates="track", cascade="all, delete-orphan", order_by="Topic.id"
    )

    def __str__(self) -> str:
        return self.title


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(primary_key=True)
    track_id: Mapped[int] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(100))
    track: Mapped[Track] = relationship(back_populates="topics")
    terms: Mapped[list["Term"]] = relationship(
        back_populates="topic", cascade="all, delete-orphan", order_by="Term.id"
    )

    def __str__(self) -> str:
        return self.title


class Term(Base):
    __tablename__ = "terms"

    id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    definition: Mapped[str] = mapped_column(Text)
    usage: Mapped[str] = mapped_column(Text, default="", server_default="")  # «Когда пригодится»
    code: Mapped[str] = mapped_column(Text, default="", server_default="")  # shown as plain text
    contrast: Mapped[str] = mapped_column(Text, default="", server_default="")  # «С чем спутать»
    url: Mapped[str] = mapped_column(String(500), default="", server_default="")
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    topic: Mapped[Topic] = relationship(back_populates="terms")

    def __str__(self) -> str:
        return self.title


class Language(Base):
    """A separate dictionary per language; any language, with its writing direction."""

    __tablename__ = "languages"
    __table_args__ = (CheckConstraint("direction IN ('ltr', 'rtl')", name="direction_allowed"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    locale: Mapped[str] = mapped_column(String(20), default="", server_default="")  # en, fr, ko…
    direction: Mapped[str] = mapped_column(String(3), default="ltr", server_default="ltr")

    def __str__(self) -> str:
        return self.name


class Word(Base):
    """Same expressions with different meanings are allowed (no unique constraint)."""

    __tablename__ = "words"

    id: Mapped[int] = mapped_column(primary_key=True)
    language_id: Mapped[int] = mapped_column(
        ForeignKey("languages.id", ondelete="CASCADE"), index=True
    )
    expression: Mapped[str] = mapped_column(String(300))
    translation: Mapped[str] = mapped_column(String(300))
    pronunciation: Mapped[str] = mapped_column(String(200), default="", server_default="")
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    language: Mapped[Language] = relationship()
    examples: Mapped[list["Example"]] = relationship(
        back_populates="word", cascade="all, delete-orphan",
        order_by="(Example.position, Example.id)",
    )  # fmt: skip

    def __str__(self) -> str:
        return self.expression


class Example(Base):
    __tablename__ = "examples"

    id: Mapped[int] = mapped_column(primary_key=True)
    word_id: Mapped[int] = mapped_column(ForeignKey("words.id", ondelete="CASCADE"), index=True)
    sentence: Mapped[str] = mapped_column(Text)
    translation: Mapped[str] = mapped_column(Text, default="", server_default="")
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    word: Mapped[Word] = relationship(back_populates="examples")


class Practice(Base):
    """
    One practice session over one topic or one language (exactly one of them) and one direction.
    ordered_ids is fixed by the server at the start; cursor points at the current card;
    retry_ids collects «Ещё раз». Deleted cards are skipped when reached.
    """

    __tablename__ = "practices"
    __table_args__ = (
        CheckConstraint("(topic_id IS NULL) <> (language_id IS NULL)", name="one_target"),
        CheckConstraint(
            "direction IN ('term', 'word_translation', 'translation_word')",
            name="direction_allowed",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"))
    language_id: Mapped[int | None] = mapped_column(ForeignKey("languages.id", ondelete="CASCADE"))
    direction: Mapped[str] = mapped_column(String(20))
    ordered_ids: Mapped[list[int]] = mapped_column(JSONB, default=list, server_default="[]")
    cursor: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    retry_ids: Mapped[list[int]] = mapped_column(JSONB, default=list, server_default="[]")
    is_retry_round: Mapped[bool] = mapped_column(default=False, server_default="false")
    started_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
