"""admissions: university applications with their own document checklists (spec §3.10, §4)."""

import datetime as dt

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, Time, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Application(Base):
    """One card = one application: two programmes of one university are two cards."""

    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    university: Mapped[str] = mapped_column(String(200))
    program: Mapped[str] = mapped_column(String(200), default="", server_default="")
    round: Mapped[str] = mapped_column(String(100), default="", server_default="")
    deadline_date: Mapped[dt.date] = mapped_column(Date)
    # null when the university gave only a date: no invented exact time
    deadline_time: Mapped[dt.time | None] = mapped_column(Time)
    timezone: Mapped[str] = mapped_column(String(64))  # IANA name, e.g. America/New_York
    portal_url: Mapped[str] = mapped_column(String(500), default="", server_default="")
    notes: Mapped[str] = mapped_column(Text, default="", server_default="")
    submitted_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    documents: Mapped[list["DocumentItem"]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="(DocumentItem.position, DocumentItem.id)",
    )

    def __str__(self) -> str:
        return f"{self.university} · {self.program}" if self.program else self.university


class DocumentItem(Base):
    __tablename__ = "document_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    ready: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    application: Mapped[Application] = relationship(back_populates="documents")

    def __str__(self) -> str:
        return self.title
