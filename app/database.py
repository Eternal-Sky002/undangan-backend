import os
from collections.abc import Generator

from fastapi import Request
from sqlalchemy import Engine, MetaData, Table, create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.schema import CreateTable


class Base(DeclarativeBase):
    pass


def normalize_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def create_database(database_url: str | None = None) -> tuple[Engine, sessionmaker[Session]]:
    url = normalize_database_url(
        database_url or os.getenv("DATABASE_URL", "sqlite:///./undangan.db")
    )
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args)

    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def enable_sqlite_foreign_keys(connection, _record):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine, sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def migrate_legacy_rsvp_schema(engine: Engine, rsvp_table: Table) -> None:
    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as connection:
        existing_columns = {
            column["name"] for column in inspect(connection).get_columns("rsvps")
        }
        if "invitation_id" not in existing_columns:
            return

        model_columns = [column.name for column in rsvp_table.columns]
        missing_columns = set(model_columns) - existing_columns - {"guest_count"}
        if missing_columns:
            raise RuntimeError(
                "Cannot migrate legacy rsvps table; missing columns: "
                + ", ".join(sorted(missing_columns))
            )

        temporary_table = rsvp_table.to_metadata(
            MetaData(), name="rsvps_without_invitation_id"
        )
        connection.execute(CreateTable(temporary_table))
        select_list = ", ".join(
            f'"{column}"' if column in existing_columns else "1"
            for column in model_columns
        )
        column_list = ", ".join(f'"{column}"' for column in model_columns)
        connection.execute(
            text(
                f'INSERT INTO "{temporary_table.name}" ({column_list}) '
                f' SELECT {select_list} FROM "rsvps"'
            )
        )
        connection.execute(text('DROP TABLE "rsvps"'))
        connection.execute(
            text(f'ALTER TABLE "{temporary_table.name}" RENAME TO "rsvps"')
        )
        for index in rsvp_table.indexes:
            index.create(connection, checkfirst=True)


def get_db(request: Request) -> Generator[Session, None, None]:
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    with session_factory() as session:
        yield session
