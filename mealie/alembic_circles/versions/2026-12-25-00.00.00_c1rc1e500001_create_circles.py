"""create circles

Revision ID: c1rc1e500001
Revises:
Create Date: 2026-12-25 00:00:00

"""

import sqlalchemy as sa
from alembic import op

import mealie.db.migration_types

# revision identifiers, used by Alembic.
revision = "c1rc1e500001"
down_revision: str | None = None
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None

TABLES = ("circles_circles", "circles_members", "circles_invitations", "circles_shares", "circles_copies")

INDEXES = {
    "circles_members": ("circle_id", "user_id"),
    "circles_invitations": ("circle_id", "created_by"),
    "circles_shares": ("circle_id", "recipe_id"),
    "circles_copies": ("source_recipe_id",),
}

UNIQUE_INDEXES = {
    "circles_invitations": "token_hash",
    "circles_copies": "recipe_id",
}


def guid() -> mealie.db.migration_types.GUID:
    return mealie.db.migration_types.GUID()


def timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", mealie.db.migration_types.NaiveDateTime(), nullable=True),
        sa.Column("update_at", mealie.db.migration_types.NaiveDateTime(), nullable=True),
    ]


def upgrade():
    op.create_table(
        "circles_circles",
        sa.Column("id", guid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        *timestamps(),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "circles_members",
        sa.Column("id", guid(), nullable=False),
        sa.Column("circle_id", guid(), nullable=False),
        sa.Column("user_id", guid(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        *timestamps(),
        sa.ForeignKeyConstraint(["circle_id"], ["circles_circles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("circle_id", "user_id", name="circles_members_circle_id_user_id_key"),
    )
    op.create_table(
        "circles_invitations",
        sa.Column("id", guid(), nullable=False),
        sa.Column("circle_id", guid(), nullable=False),
        sa.Column("created_by", guid(), nullable=False),
        sa.Column("token_hash", sa.String(), nullable=False),
        sa.Column("uses_left", sa.Integer(), nullable=False),
        sa.Column("expires_at", mealie.db.migration_types.NaiveDateTime(), nullable=False),
        *timestamps(),
        sa.ForeignKeyConstraint(["circle_id"], ["circles_circles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "circles_shares",
        sa.Column("id", guid(), nullable=False),
        sa.Column("circle_id", guid(), nullable=False),
        sa.Column("recipe_id", guid(), nullable=False),
        *timestamps(),
        sa.ForeignKeyConstraint(["circle_id"], ["circles_circles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recipe_id"], ["recipes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("circle_id", "recipe_id", name="circles_shares_circle_id_recipe_id_key"),
    )
    op.create_table(
        "circles_copies",
        sa.Column("id", guid(), nullable=False),
        sa.Column("recipe_id", guid(), nullable=False),
        sa.Column("source_recipe_id", guid(), nullable=True),
        sa.Column("source_name", sa.String(), nullable=False),
        sa.Column("source_owner", sa.String(), nullable=False),
        sa.Column("source_circle", sa.String(), nullable=False),
        *timestamps(),
        sa.ForeignKeyConstraint(["recipe_id"], ["recipes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_recipe_id"], ["recipes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    for table in TABLES:
        op.create_index(f"ix_{table}_created_at", table, ["created_at"], unique=False)
    for table, columns in INDEXES.items():
        for column in columns:
            op.create_index(f"ix_{table}_{column}", table, [column], unique=False)
    for table, column in UNIQUE_INDEXES.items():
        op.create_index(f"ix_{table}_{column}", table, [column], unique=True)


def downgrade():
    for table in reversed(TABLES):
        op.drop_table(table)
