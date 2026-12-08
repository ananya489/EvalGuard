"""Migrations build the same schema as the ORM models (Module 15).

The rest of the suite creates tables with ``Base.metadata.create_all``, so
this test is what catches a broken or incomplete migration. It uses its own
temporary database and never touches the development or test databases.
"""

import uuid

from pathlib import Path

import pytest

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app.core.config import settings
from app.db.base import Base

import app.models  # noqa: F401  (register every model on Base.metadata)


ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


@pytest.fixture
def scratch_database_url():

    name = f"evalguard_migration_check_{uuid.uuid4().hex[:8]}"
    admin_url = settings.TEST_DATABASE_URL.set(database="postgres")
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")

    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))

    try:
        yield settings.TEST_DATABASE_URL.set(database=name)
    finally:
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _run(config: Config, engine, action, revision):

    with engine.begin() as connection:
        config.attributes["connection"] = connection
        action(config, revision)


def test_migrations_match_models_and_downgrade_cleanly(scratch_database_url):

    config = Config(str(ALEMBIC_INI))
    engine = create_engine(scratch_database_url)

    try:
        _run(config, engine, command.upgrade, "head")

        with engine.connect() as connection:
            diffs = compare_metadata(
                MigrationContext.configure(connection, opts={"compare_type": True}),
                Base.metadata,
            )

        assert diffs == [], f"Models and migrations differ: {diffs}"

        _run(config, engine, command.downgrade, "base")

        remaining = set(inspect(engine).get_table_names()) - {"alembic_version"}
        assert remaining == set()

        # Re-applying after a full downgrade must also work.
        _run(config, engine, command.upgrade, "head")

    finally:
        engine.dispose()
