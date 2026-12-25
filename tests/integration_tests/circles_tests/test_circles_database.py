import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext

import mealie.db.models._all_models
import mealie.db.models.circles  # noqa: F401
from mealie.core.config import get_app_settings
from mealie.db.circles_migrations import VERSION_TABLE, upgrade_circles
from mealie.db.db_setup import engine, session_context
from mealie.db.init_db import main as init_db
from mealie.db.models._model_base import SqlAlchemyBase
from mealie.services.backups_v2.backup_v2 import BackupV2

from .conftest import CIRCLES, Person

CIRCLE_TABLES = {
    "circles_circles",
    "circles_members",
    "circles_invitations",
    "circles_shares",
    "circles_copies",
}


def test_migrations_match_the_models():
    def only_circles(name: str | None, type_: str, parents: dict) -> bool:
        return type_ != "table" or name in CIRCLE_TABLES

    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"include_name": only_circles})
        differences = compare_metadata(context, SqlAlchemyBase.metadata)
    ours = [change for change in differences if "circles_" in str(change)]
    assert ours == []


def test_the_two_migration_chains_are_separate():
    with session_context() as session:
        upstream = session.execute(sa.text("SELECT version_num FROM alembic_version")).scalars().all()
        ours = session.execute(sa.text(f"SELECT version_num FROM {VERSION_TABLE}")).scalars().all()
    assert len(upstream) == len(ours) == 1
    assert upstream != ours


def drop_circles_tables() -> None:
    with engine.begin() as connection:
        for table in ("copies", "shares", "invitations", "members", "circles"):
            connection.execute(sa.text(f"DROP TABLE circles_{table}"))
        connection.execute(sa.text(f"DROP TABLE {VERSION_TABLE}"))


def test_backup_and_restore_keep_circles(anna: Person, bruno: Person):
    circle = anna.circle("Family")
    anna.invite(circle, bruno)
    share = anna.share(circle, anna.recipe("In the backup"))
    bruno.post(f"{CIRCLES}/shares/{share}/copy", status=200)
    token = anna.post(f"{CIRCLES}/{circle}/invitations")["token"]
    detail = anna.get(f"{CIRCLES}/{circle}")

    backup = BackupV2(get_app_settings().DB_URL)
    path = backup.backup()
    anna.call("DELETE", f"{CIRCLES}/{circle}", 204)
    # As on a new server, where only Mealie's own tables exist until the restore creates the others
    drop_circles_tables()
    backup.restore(path)
    backup.db_exporter.engine.dispose()

    assert anna.get(f"{CIRCLES}/{circle}") == detail
    assert bruno.sees(circle) == {"In the backup"}
    assert bruno.get(f"{CIRCLES}/shares/{share}")["myRecipe"] == "in-the-backup"
    assert anna.client.post(f"{CIRCLES}/invitations/preview", json={"token": token}).status_code == 200


def test_a_backup_made_before_circles_can_be_restored(anna: Person):
    drop_circles_tables()
    backup = BackupV2(get_app_settings().DB_URL)
    path = backup.backup()
    upgrade_circles()
    circle = anna.circle()

    backup.restore(path)
    backup.db_exporter.engine.dispose()
    assert anna.get(CIRCLES) == []
    anna.get(f"{CIRCLES}/{circle}", 404)
    anna.circle()


def test_starting_twice_changes_nothing(anna: Person):
    circle = anna.circle()
    init_db()
    assert [row["id"] for row in anna.get(CIRCLES)] == [circle]
