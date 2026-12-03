"""Database engine, session factory, declarative base and migrations."""

from __future__ import annotations

import logging
from collections.abc import Iterator

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from settings import BASE_DIR, settings

log = logging.getLogger("homelynk")

DATABASE_URL = settings.database_url

engine = create_engine(
    DATABASE_URL,
    # Postgres: give up on an unreachable server after 5 s, so /api/health and the first
    # request fail fast instead of hanging on the operating system's TCP timeout.
    connect_args={"check_same_thread": False} if settings.is_sqlite else {"connect_timeout": 5},
    pool_pre_ping=not settings.is_sqlite,
)

if settings.is_sqlite:

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate(target=None) -> None:
    """Bring the schema up to date with Alembic.

    Databases created by the first release (tables made with create_all, no
    alembic_version table) are stamped at revision 0001 first, then upgraded.
    """
    from alembic import command
    from alembic.config import Config

    config = Config(str(BASE_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BASE_DIR / "migrations"))
    config.attributes["configure_logger"] = False
    with (target or engine).begin() as connection:
        config.attributes["connection"] = connection
        tables = set(inspect(connection).get_table_names())
        if "users" in tables and "alembic_version" not in tables:
            log.info("Existing database without migration history; marking it as revision 0001.")
            command.stamp(config, "0001")
        command.upgrade(config, "head")
