"""Operations commands.

    python manage.py migrate                     # apply database migrations
    python manage.py create-admin EMAIL NAME     # create an admin (prompts for a password)
    python manage.py send-queued                 # send emails/texts still in the outbox
    python manage.py seed                        # load sample data into an empty database
"""

from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import select


def create_admin(email: str, name: str) -> int:
    from database import SessionLocal
    from models import User
    from security import hash_password

    password = getpass.getpass("Password (12+ characters): ")
    if len(password) < 12:
        print("Use at least 12 characters.", file=sys.stderr)
        return 1
    if password != getpass.getpass("Repeat password: "):
        print("Passwords didn't match.", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == email.lower()))
        if existing is not None:
            existing.role = "admin"
            existing.password_hash = hash_password(password)
            existing.session_version += 1
            existing.is_active = True
            print(f"Updated {email}: role admin, new password.")
        else:
            db.add(
                User(
                    email=email.lower(),
                    name=name,
                    role="admin",
                    company="HomeLink",
                    password_hash=hash_password(password),
                    specialties=[],
                    service_area=[],
                    badges=[],
                    plan="pay_per_bid",
                    credit_balance=0,
                )
            )
            print(f"Created admin {email}.")
        db.commit()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="HomeLynk operations")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="apply database migrations")
    admin = commands.add_parser("create-admin", help="create or promote an admin account")
    admin.add_argument("email")
    admin.add_argument("name")
    commands.add_parser("send-queued", help="send notifications still in the outbox")
    commands.add_parser("seed", help="load sample data into an empty database")
    from ops import register_all

    register_all(commands)  # more commands from backend/ops/
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is not None:
        return int(handler(args) or 0)

    if args.command == "migrate":
        from database import migrate

        migrate()
        print("Database is up to date.")
        return 0
    if args.command == "create-admin":
        return create_admin(args.email, args.name)
    if args.command == "send-queued":
        from notifications import dispatch_queued

        print(f"Attempted {dispatch_queued()} notifications.")
        return 0
    if args.command == "seed":
        from database import SessionLocal
        from seed import seed_if_empty

        with SessionLocal() as db:
            print("Seeded sample data." if seed_if_empty(db) else "Database already has data; nothing to do.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
