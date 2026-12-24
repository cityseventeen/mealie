"""
Migrations of the circles tables. They run after Mealie's own migrations and have their own version table,
so the two chains never depend on each other's order. See `mealie/db/circles_migrations.py`.
"""

from alembic import context

import mealie.db.models._all_models
import mealie.db.models.circles  # noqa: F401
from mealie.db.models._model_base import SqlAlchemyBase

context.configure(
    connection=context.config.attributes["connection"],
    target_metadata=SqlAlchemyBase.metadata,
    version_table=context.config.attributes["version_table"],
    render_as_batch=True,
)

with context.begin_transaction():
    context.run_migrations()
