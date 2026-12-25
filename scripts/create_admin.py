"""
Create an administrator, or make an existing user an administrator.

    python -m scripts.create_admin --username admin --email admin@example.com

The password is asked interactively (it is never passed on the command line).
"""

import argparse
import getpass

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.user import User
from app.schemas.user import UserCreate
from app.services import users as user_service


def main() -> None:
    parser = argparse.ArgumentParser(description="Создать администратора Mooni")
    parser.add_argument("--username", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()

    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.username == args.username))
        if existing is not None:
            existing.is_admin = True
            db.commit()
            print(f"Пользователь {existing.username} теперь администратор.")
            return
        password = getpass.getpass("Пароль: ")
        password2 = getpass.getpass("Пароль ещё раз: ")
        data = UserCreate(
            username=args.username, email=args.email, password=password, password2=password2
        )
        user = user_service.create_user(db, data, is_admin=True)
        print(f"Администратор {user.username} создан.")


if __name__ == "__main__":
    main()
