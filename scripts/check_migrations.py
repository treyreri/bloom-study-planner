"""Run the Alembic cycle (downgrade base -> upgrade head -> check) on a throwaway database.

Never touches the working database: the cycle drops every table, so it runs on
``bloom_migrate_check`` (same server and credentials as TEST_DATABASE_URL), created if missing.

    .venv\\Scripts\\python -m scripts.check_migrations
"""

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, make_url, text

from app.core.config import settings

CHECK_DB = "bloom_migrate_check"
BASE_DIR = Path(__file__).resolve().parent.parent


def main() -> int:
    base = make_url(settings.TEST_DATABASE_URL)
    target = base.set(database=CHECK_DB)
    if target.database == make_url(settings.DATABASE_URL).database:
        print("Refusing to run: the check database is the working database.")
        return 1

    admin = create_engine(base.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": CHECK_DB})
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{CHECK_DB}"'))
    admin.dispose()

    env = {**os.environ, "DATABASE_URL": target.render_as_string(hide_password=False)}
    alembic = str(Path(sys.executable).with_name("alembic"))
    for args in (["downgrade", "base"], ["upgrade", "head"], ["check"]):
        print(f"alembic {' '.join(args)} ({CHECK_DB})", flush=True)
        if subprocess.run([alembic, *args], cwd=BASE_DIR, env=env).returncode:
            return 1
    print("Migrations OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
