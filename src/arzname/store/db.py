"""Engine creation. SQLite now; a PostgreSQL URL later is only a settings change."""

from typing import Any

from sqlalchemy import Engine, create_engine, event

from arzname.store.models import Base


def make_engine(url: str = "sqlite:///data/arzname.db") -> Engine:
    engine = create_engine(url)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _foreign_keys_on(dbapi_connection: Any, _record: Any) -> None:
            # SQLite ignores foreign keys unless asked, per connection.
            dbapi_connection.execute("PRAGMA foreign_keys=ON")

    return engine


def create_all(engine: Engine) -> None:
    """Create the tables directly. Tests use this; real databases use Alembic migrations."""
    Base.metadata.create_all(engine)
