"""Runs the migrations of the circles tables, which live in a chain of their own (`mealie/alembic_circles`)."""

from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory

from mealie.core.config import get_app_settings
from mealie.core.root_logger import get_logger
from mealie.core.settings.circles import get_circles_settings

SCRIPT_DIR = Path(__file__).parent.parent / "alembic_circles"
VERSION_TABLE = "circles_alembic_version"


def upgrade_circles(revision: str = "head") -> None:
    db_url = get_app_settings().DB_URL
    if not db_url:
        raise ValueError("No database url found")

    config = Config()
    config.set_main_option("script_location", str(SCRIPT_DIR).replace("%", "%%"))
    config.attributes["version_table"] = VERSION_TABLE

    engine = sa.create_engine(db_url)
    try:
        with engine.begin() as connection:
            context = MigrationContext.configure(connection, opts={"version_table": VERSION_TABLE})
            if revision == "head" and context.get_current_heads() == tuple(
                ScriptDirectory.from_config(config).get_heads()
            ):
                return

            get_logger().info("Migrating the circles tables")
            config.attributes["connection"] = connection
            command.upgrade(config, revision)
    finally:
        engine.dispose()


def upgrade_circles_if_enabled() -> None:
    if get_circles_settings().CIRCLES_ENABLED:
        upgrade_circles()


def prepare_circles_restore(db_dump: dict[str, list[dict]]) -> None:
    """
    Creates the circles tables of a backup before its rows are inserted, at the version the backup was made with.
    Runs whether circles are enabled or not: a restore fails when a table in the backup does not exist.
    """
    if version := db_dump.pop(VERSION_TABLE, None):
        upgrade_circles(version[0]["version_num"])
