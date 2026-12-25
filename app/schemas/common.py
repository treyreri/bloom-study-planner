"""Shared schemas."""

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Page(BaseModel, Generic[T]):  # noqa: UP046
    """A page of results: `{items, total, page, pages}` (spec §5.10)."""

    items: list[T]
    total: int
    page: int
    pages: int
