"""drop game layer (spec v5.0)

v5.0 removes worlds, decor, Memory Corner, achievements, season collections, the activity
streak and Starlight Valley. The code stopped using these tables first and bloom_dev was
backed up (backups/) before this migration. Downgrade re-creates the empty tables by
running the original migrations again.

Revision ID: 346b497fe99c
Revises: 71d7906d32d9
Create Date: 2026-12-25 19:40:00
"""

import importlib.util
from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "346b497fe99c"
down_revision: str | None = "71d7906d32d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENUM_TYPES = ("decor_kind", "achievement_category", "activity_event", "object_kind")


def _migration(name: str):
    path = Path(__file__).with_name(name)
    spec = importlib.util.spec_from_file_location(f"_bloom_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


VALLEY = "20261225_71d7906d32d9_activity_and_starlight_valley.py"
WORLDS = "20261225_85779e852cf0_worlds_decor_achievements.py"


def upgrade() -> None:
    _migration(VALLEY).downgrade()
    _migration(WORLDS).downgrade()
    for name in ENUM_TYPES:
        op.execute(f"DROP TYPE IF EXISTS {name}")


def downgrade() -> None:
    _migration(WORLDS).upgrade()
    _migration(VALLEY).upgrade()
