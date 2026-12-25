from collections.abc import Iterable
from datetime import UTC, datetime
from typing import cast

import sqlalchemy as sa
from pydantic import UUID4
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from mealie.db.models.circles import Circle, CircleCopy, CircleInvitation, CircleMember, CircleShare
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.db.models.users.users import User

from .circle_visibility import visible_shares_clause


class RepositoryCircles:
    """
    Data access for circles. Circles cross groups, so nothing here is scoped to a group or household. Callers
    pass the current user instead, and `circle_visibility` decides which recipes that user can see.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    # =======================================================================
    # Circles and members

    def create(self, name: str, description: str, owner_id: UUID4, owner_role: str) -> Circle:
        circle = Circle(name=name, description=description)
        circle.members.append(CircleMember(user_id=owner_id, role=owner_role))
        self.session.add(circle)
        self.session.commit()
        return circle

    def get_for_member(self, circle_id: UUID4, user_id: UUID4) -> tuple[Circle, CircleMember] | None:
        stmt = (
            sa.select(Circle, CircleMember)
            .join(CircleMember, CircleMember.circle_id == Circle.id)
            .where(Circle.id == circle_id, CircleMember.user_id == user_id)
        )
        row = self.session.execute(stmt).one_or_none()
        return (row[0], row[1]) if row else None

    def all_for_member(self, user_id: UUID4) -> list[tuple[Circle, CircleMember]]:
        stmt = (
            sa.select(Circle, CircleMember)
            .join(CircleMember, CircleMember.circle_id == Circle.id)
            .where(CircleMember.user_id == user_id)
            .order_by(sa.func.lower(Circle.name), Circle.id)
        )
        return [(circle, member) for circle, member in self.session.execute(stmt).all()]

    def members(self, circle_id: UUID4) -> list[tuple[CircleMember, User]]:
        """Members whose account still exists, in the order in which they joined"""
        stmt = (
            sa.select(CircleMember, User)
            .join(User, User.id == CircleMember.user_id)
            .where(CircleMember.circle_id == circle_id)
            .order_by(CircleMember.created_at, CircleMember.id)
        )
        return [(member, user) for member, user in self.session.execute(stmt).all()]

    def count_members(self, circle_ids: Iterable[UUID4]) -> dict[UUID4, int]:
        stmt = (
            sa.select(CircleMember.circle_id, sa.func.count())
            .join(User, User.id == CircleMember.user_id)
            .where(CircleMember.circle_id.in_(list(circle_ids)))
            .group_by(CircleMember.circle_id)
        )
        return dict(self.session.execute(stmt).all())

    def add_member(self, circle_id: UUID4, user_id: UUID4, role: str) -> None:
        self.session.add(CircleMember(circle_id=circle_id, user_id=user_id, role=role))
        self.session.commit()

    def change_role(self, circle_id: UUID4, user_id: UUID4, old: str, new: str) -> bool:
        """
        Changes the role if it is still `old`, in a single statement, so that of two requests at the same time only
        the first one counts. Does not commit, so that it can be part of a larger change.
        """
        stmt = (
            sa.update(CircleMember)
            .where(CircleMember.circle_id == circle_id, CircleMember.user_id == user_id, CircleMember.role == old)
            .values(role=new)
            .execution_options(synchronize_session=False)
        )
        return cast(CursorResult, self.session.execute(stmt)).rowcount == 1

    def remove_member(self, circle_id: UUID4, user_id: UUID4) -> None:
        """
        Removes the member with everything they brought in. Their recipes are hidden as soon as the membership
        is gone. The shares go too, so that joining again later doesn't silently share the recipes again.
        """
        owned = sa.select(RecipeModel.id).where(RecipeModel.user_id == user_id)
        self.session.execute(
            sa.delete(CircleShare).where(CircleShare.circle_id == circle_id, CircleShare.recipe_id.in_(owned))
        )
        self.delete_invitations_by(circle_id, user_id)
        self.session.execute(
            sa.delete(CircleMember).where(CircleMember.circle_id == circle_id, CircleMember.user_id == user_id)
        )
        self.session.commit()

    def delete(self, circle: Circle) -> None:
        self.session.delete(circle)
        self.session.commit()

    # =======================================================================
    # Invitations

    def create_invitation(
        self, circle_id: UUID4, created_by: UUID4, token_hash: str, uses: int, expires_at: datetime
    ) -> CircleInvitation:
        invitation = CircleInvitation(
            circle_id=circle_id, created_by=created_by, token_hash=token_hash, uses_left=uses, expires_at=expires_at
        )
        self.session.add(invitation)
        self.session.commit()
        return invitation

    def _usable(self) -> sa.ColumnElement[bool]:
        return sa.and_(CircleInvitation.uses_left > 0, CircleInvitation.expires_at > datetime.now(UTC))

    def invitations(self, circle_id: UUID4) -> list[tuple[CircleInvitation, User]]:
        stmt = (
            sa.select(CircleInvitation, User)
            .join(User, User.id == CircleInvitation.created_by)
            .where(CircleInvitation.circle_id == circle_id, self._usable())
            .order_by(CircleInvitation.expires_at, CircleInvitation.id)
        )
        return [(invitation, user) for invitation, user in self.session.execute(stmt).all()]

    def find_invitation(self, token_hash: str) -> tuple[CircleInvitation, Circle, User] | None:
        """An invitation that can still be used, with its circle and the person who created it"""
        stmt = (
            sa.select(CircleInvitation, Circle, User)
            .join(Circle, Circle.id == CircleInvitation.circle_id)
            .join(User, User.id == CircleInvitation.created_by)
            .where(CircleInvitation.token_hash == token_hash, self._usable())
        )
        row = self.session.execute(stmt).one_or_none()
        return (row[0], row[1], row[2]) if row else None

    def use_invitation(self, invitation_id: UUID4) -> bool:
        """Takes one use, in a single statement so that two people can't both take the last one"""
        stmt = (
            sa.update(CircleInvitation)
            .where(CircleInvitation.id == invitation_id, self._usable())
            .values(uses_left=CircleInvitation.uses_left - 1)
            .execution_options(synchronize_session=False)
        )
        used = cast(CursorResult, self.session.execute(stmt)).rowcount == 1
        self.session.commit()
        return used

    def give_back_invitation(self, invitation_id: UUID4) -> None:
        self.session.execute(
            sa.update(CircleInvitation)
            .where(CircleInvitation.id == invitation_id)
            .values(uses_left=CircleInvitation.uses_left + 1)
            .execution_options(synchronize_session=False)
        )
        self.session.commit()

    def delete_invitation(self, circle_id: UUID4, invitation_id: UUID4) -> bool:
        stmt = sa.delete(CircleInvitation).where(
            CircleInvitation.id == invitation_id, CircleInvitation.circle_id == circle_id
        )
        deleted = cast(CursorResult, self.session.execute(stmt)).rowcount == 1
        self.session.commit()
        return deleted

    def delete_invitations_by(self, circle_id: UUID4, user_id: UUID4) -> None:
        """Does not commit, so that it can be part of a larger change"""
        self.session.execute(
            sa.delete(CircleInvitation).where(
                CircleInvitation.circle_id == circle_id, CircleInvitation.created_by == user_id
            )
        )

    # =======================================================================
    # Shares

    def visible_share(self, share_id: UUID4, user_id: UUID4) -> tuple[CircleShare, Circle] | None:
        stmt = (
            sa.select(CircleShare, Circle)
            .join(Circle, Circle.id == CircleShare.circle_id)
            .where(CircleShare.id == share_id, visible_shares_clause(user_id))
        )
        row = self.session.execute(stmt).one_or_none()
        return (row[0], row[1]) if row else None

    def visible_shares_by_recipe(
        self, circle_id: UUID4, user_id: UUID4, recipe_ids: Iterable[UUID4]
    ) -> dict[UUID4, CircleShare]:
        stmt = sa.select(CircleShare).where(
            CircleShare.circle_id == circle_id,
            CircleShare.recipe_id.in_(list(recipe_ids)),
            visible_shares_clause(user_id),
        )
        return {share.recipe_id: share for share in self.session.execute(stmt).scalars()}

    def count_visible_shares(self, circle_ids: Iterable[UUID4], user_id: UUID4) -> dict[UUID4, int]:
        stmt = (
            sa.select(CircleShare.circle_id, sa.func.count())
            .where(CircleShare.circle_id.in_(list(circle_ids)), visible_shares_clause(user_id))
            .group_by(CircleShare.circle_id)
        )
        return dict(self.session.execute(stmt).all())

    def shares_of_recipe(self, recipe_id: UUID4, user_id: UUID4) -> list[tuple[CircleShare, Circle]]:
        stmt = (
            sa.select(CircleShare, Circle)
            .join(Circle, Circle.id == CircleShare.circle_id)
            .where(CircleShare.recipe_id == recipe_id, visible_shares_clause(user_id))
            .order_by(sa.func.lower(Circle.name), Circle.id)
        )
        return [(share, circle) for share, circle in self.session.execute(stmt).all()]

    def share(self, circle_id: UUID4, recipe_id: UUID4) -> CircleShare:
        """Shares the recipe, or returns the share that exists already"""
        find = sa.select(CircleShare).where(CircleShare.circle_id == circle_id, CircleShare.recipe_id == recipe_id)
        if share := self.session.execute(find).scalar_one_or_none():
            return share

        share = CircleShare(circle_id=circle_id, recipe_id=recipe_id)
        self.session.add(share)
        try:
            self.session.commit()
        except sa.exc.IntegrityError:
            # Another request shared it first
            self.session.rollback()
            return self.session.execute(find).scalar_one()
        return share

    def delete_share(self, share: CircleShare) -> None:
        self.session.delete(share)
        self.session.commit()

    def users_by_id(self, user_ids: Iterable[UUID4]) -> dict[UUID4, User]:
        stmt = sa.select(User).where(User.id.in_(list(user_ids)))
        return {user.id: user for user in self.session.execute(stmt).scalars()}

    # =======================================================================
    # Copies

    def add_copy(
        self, recipe_id: UUID4, source_recipe_id: UUID4, source_name: str, source_owner: str, source_circle: str
    ) -> CircleCopy:
        copy = CircleCopy(
            recipe_id=recipe_id,
            source_recipe_id=source_recipe_id,
            source_name=source_name,
            source_owner=source_owner,
            source_circle=source_circle,
        )
        self.session.add(copy)
        self.session.commit()
        return copy

    def copies_of(self, source_recipe_ids: Iterable[UUID4], user_id: UUID4) -> dict[UUID4, RecipeModel]:
        """The copies this user saved, by the id of the original"""
        stmt = (
            sa.select(CircleCopy.source_recipe_id, RecipeModel)
            .join(RecipeModel, RecipeModel.id == CircleCopy.recipe_id)
            .where(CircleCopy.source_recipe_id.in_(list(source_recipe_ids)), RecipeModel.user_id == user_id)
            .order_by(CircleCopy.created_at)
        )
        return dict(self.session.execute(stmt).all())

    def origin_of(self, recipe_id: UUID4) -> CircleCopy | None:
        stmt = sa.select(CircleCopy).where(CircleCopy.recipe_id == recipe_id)
        return self.session.execute(stmt).scalar_one_or_none()
