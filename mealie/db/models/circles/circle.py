from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import orm
from sqlalchemy.orm import Mapped, mapped_column

from mealie.db.models._model_base import SqlAlchemyBase
from mealie.db.models._model_utils.datetime import NaiveDateTime
from mealie.db.models._model_utils.guid import GUID

# SQLite does not enforce foreign keys in Mealie, so `ondelete` only acts on PostgreSQL. On SQLite a deleted
# user or recipe can leave rows behind here. `circle_visibility` never trusts a row whose user or recipe is gone.


class Circle(SqlAlchemyBase):
    """People from any group who share chosen recipes with each other."""

    __tablename__ = "circles_circles"

    id: Mapped[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    name: Mapped[str] = mapped_column(sa.String, nullable=False)
    description: Mapped[str] = mapped_column(sa.String, nullable=False, default="")

    members: Mapped[list[CircleMember]] = orm.relationship(back_populates="circle", cascade="all, delete-orphan")
    invitations: Mapped[list[CircleInvitation]] = orm.relationship(
        back_populates="circle", cascade="all, delete-orphan"
    )
    shares: Mapped[list[CircleShare]] = orm.relationship(back_populates="circle", cascade="all, delete-orphan")


class CircleMember(SqlAlchemyBase):
    __tablename__ = "circles_members"
    __table_args__ = (sa.UniqueConstraint("circle_id", "user_id", name="circles_members_circle_id_user_id_key"),)

    id: Mapped[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    circle_id: Mapped[GUID] = mapped_column(
        GUID, sa.ForeignKey("circles_circles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    circle: Mapped[Circle] = orm.relationship(back_populates="members")
    user_id: Mapped[GUID] = mapped_column(
        GUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(sa.String, nullable=False)
    """A `CircleRole`. Stored as text, because a restore on PostgreSQL does not drop extra enum types."""


class CircleInvitation(SqlAlchemyBase):
    __tablename__ = "circles_invitations"

    id: Mapped[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    circle_id: Mapped[GUID] = mapped_column(
        GUID, sa.ForeignKey("circles_circles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    circle: Mapped[Circle] = orm.relationship(back_populates="invitations")
    created_by: Mapped[GUID] = mapped_column(
        GUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(sa.String, nullable=False, unique=True, index=True)
    """SHA-256 of the token. The token itself is shown once and never stored."""
    uses_left: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1)
    expires_at: Mapped[datetime] = mapped_column(NaiveDateTime, nullable=False)


class CircleShare(SqlAlchemyBase):
    """Links a recipe to a circle. The recipe stays where it is, and only its owner can edit it."""

    __tablename__ = "circles_shares"
    __table_args__ = (sa.UniqueConstraint("circle_id", "recipe_id", name="circles_shares_circle_id_recipe_id_key"),)

    id: Mapped[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    """Members see this id instead of the recipe's, which opens the unprotected media routes."""
    circle_id: Mapped[GUID] = mapped_column(
        GUID, sa.ForeignKey("circles_circles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    circle: Mapped[Circle] = orm.relationship(back_populates="shares")
    recipe_id: Mapped[GUID] = mapped_column(
        GUID, sa.ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False, index=True
    )


class CircleCopy(SqlAlchemyBase):
    """Remembers where a copied recipe comes from, also after the original or the circle is gone."""

    __tablename__ = "circles_copies"

    id: Mapped[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    recipe_id: Mapped[GUID] = mapped_column(
        GUID, sa.ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    source_recipe_id: Mapped[GUID | None] = mapped_column(
        GUID, sa.ForeignKey("recipes.id", ondelete="SET NULL"), index=True
    )
    source_name: Mapped[str] = mapped_column(sa.String, nullable=False)
    source_owner: Mapped[str] = mapped_column(sa.String, nullable=False)
    source_circle: Mapped[str] = mapped_column(sa.String, nullable=False)
