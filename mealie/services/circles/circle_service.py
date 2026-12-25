import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from pydantic import UUID4

from mealie.core.config import get_app_settings
from mealie.core.exceptions import NoEntryFound, PermissionDenied
from mealie.core.settings.circles import get_circles_settings
from mealie.db.models.circles import Circle, CircleInvitation, CircleMember
from mealie.db.models.users.users import User
from mealie.repos.repository_circles import RepositoryCircles
from mealie.schema.circles import (
    CircleCreate,
    CircleInvitationCreate,
    CircleInvitationCreated,
    CircleInvitationOut,
    CircleInvitationPreview,
    CircleMemberOut,
    CircleOut,
    CircleRole,
    CircleSummary,
    CircleUpdate,
)
from mealie.services._base_service import BaseService

MANAGERS = {CircleRole.owner, CircleRole.admin}


class CircleConflict(Exception):
    """The request is valid, but not in the circle's current state. `code` tells the client which rule stopped it."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def display_name(user: User) -> str:
    return user.full_name or user.username or "?"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class CircleInvitationReader(BaseService):
    """What a person can do with an invitation before they have an account"""

    def __init__(self, repo: RepositoryCircles) -> None:
        self.repo = repo
        super().__init__()

    def find(self, token: str) -> tuple[CircleInvitation, Circle, User]:
        found = self.repo.find_invitation(hash_token(token))
        if found is None:
            raise NoEntryFound("Invitation not found or expired")
        return found

    def can_register(self, inviter: User) -> bool:
        # The same permission that lets a person invite someone to their own group in Mealie
        return get_app_settings().ALLOW_PASSWORD_LOGIN and bool(inviter.can_invite or inviter.admin)

    def preview(self, token: str) -> CircleInvitationPreview:
        invitation, circle, inviter = self.find(token)
        return CircleInvitationPreview(
            circle_name=circle.name,
            invited_by=display_name(inviter),
            expires_at=invitation.expires_at,
            can_register=self.can_register(inviter),
        )


class CircleService(CircleInvitationReader):
    """
    Circles, their members and invitations, on behalf of one user.

    A circle the user is not in looks the same as one that does not exist.
    """

    def __init__(self, repo: RepositoryCircles, user_id: UUID4) -> None:
        self.user_id = user_id
        super().__init__(repo)

    # =======================================================================
    # Circles

    def _ensure_owner(self, circle_id: UUID4) -> None:
        """
        Passes the circle on when its owner's account was deleted: to the longest-standing admin, or to the
        longest-standing member if there is no admin.
        """
        members = [member for member, _ in self.repo.members(circle_id)]
        if any(member.role == CircleRole.owner for member in members):
            return
        admins = [member for member in members if member.role == CircleRole.admin]
        if heirs := admins or members:
            heirs[0].role = CircleRole.owner
            self.repo.session.commit()

    def membership(self, circle_id: UUID4) -> tuple[Circle, CircleMember]:
        found = self.repo.get_for_member(circle_id, self.user_id)
        if found is None:
            raise NoEntryFound("Circle not found")
        return found

    def _managed(self, circle_id: UUID4) -> tuple[Circle, CircleMember]:
        self.membership(circle_id)
        self._ensure_owner(circle_id)
        circle, member = self.membership(circle_id)
        if member.role not in MANAGERS:
            raise PermissionDenied("Only the owner and the admins can do this")
        return circle, member

    def _owned(self, circle_id: UUID4) -> Circle:
        circle, member = self._managed(circle_id)
        if member.role != CircleRole.owner:
            raise PermissionDenied("Only the owner can do this")
        return circle

    def get_all(self) -> list[CircleSummary]:
        found = self.repo.all_for_member(self.user_id)
        ids = [circle.id for circle, _ in found]
        members = self.repo.count_members(ids)
        recipes = self.repo.count_visible_shares(ids, self.user_id)
        return [
            CircleSummary(
                id=circle.id,
                name=circle.name,
                description=circle.description,
                role=CircleRole(member.role),
                member_count=members.get(circle.id, 0),
                recipe_count=recipes.get(circle.id, 0),
            )
            for circle, member in found
        ]

    def get_one(self, circle_id: UUID4) -> CircleOut:
        self.membership(circle_id)
        self._ensure_owner(circle_id)
        circle, member = self.membership(circle_id)
        members = self.repo.members(circle_id)
        return CircleOut(
            id=circle.id,
            name=circle.name,
            description=circle.description,
            role=CircleRole(member.role),
            member_count=len(members),
            recipe_count=self.repo.count_visible_shares([circle.id], self.user_id).get(circle.id, 0),
            members=[
                CircleMemberOut(
                    user_id=user.id, name=display_name(user), role=CircleRole(row.role), joined_at=row.created_at
                )
                for row, user in members
            ],
        )

    def create_one(self, data: CircleCreate) -> CircleOut:
        circle = self.repo.create(data.name, data.description, self.user_id, CircleRole.owner)
        return self.get_one(circle.id)

    def update_one(self, circle_id: UUID4, data: CircleUpdate) -> CircleOut:
        circle, _ = self._managed(circle_id)
        circle.name = data.name
        circle.description = data.description
        self.repo.session.commit()
        return self.get_one(circle_id)

    def delete_one(self, circle_id: UUID4) -> None:
        self.repo.delete(self._owned(circle_id))

    # =======================================================================
    # Members

    def leave(self, circle_id: UUID4) -> None:
        circle, member = self.membership(circle_id)
        if member.role == CircleRole.owner:
            if len(self.repo.members(circle_id)) > 1:
                raise CircleConflict("owner_must_transfer")
            # Nobody else is left who could see or manage the circle
            self.repo.delete(circle)
            return
        self.repo.remove_member(circle_id, self.user_id)

    def _other_member(self, circle_id: UUID4, user_id: UUID4) -> CircleMember:
        found = self.repo.get_for_member(circle_id, user_id)
        if found is None:
            raise NoEntryFound("Member not found")
        if user_id == self.user_id:
            raise CircleConflict("not_on_yourself")
        return found[1]

    def set_role(self, circle_id: UUID4, user_id: UUID4, role: CircleRole) -> CircleOut:
        self._owned(circle_id)
        old_role = self._other_member(circle_id, user_id).role
        # The owner gives up the role before someone else gets it, so there are never two of them
        own_role = CircleRole.admin if role == CircleRole.owner else CircleRole.owner
        if not (
            self.repo.change_role(circle_id, self.user_id, CircleRole.owner, own_role)
            and self.repo.change_role(circle_id, user_id, old_role, role)
        ):
            self.repo.session.rollback()
            raise PermissionDenied("The roles in this circle have just changed")
        if role == CircleRole.member:
            # Someone who can no longer invite people should not have open invitations either
            self.repo.delete_invitations_by(circle_id, user_id)
        self.repo.session.commit()
        return self.get_one(circle_id)

    def remove_member(self, circle_id: UUID4, user_id: UUID4) -> CircleOut:
        _, own_membership = self._managed(circle_id)
        member = self._other_member(circle_id, user_id)
        if member.role in MANAGERS and own_membership.role != CircleRole.owner:
            raise PermissionDenied("Only the owner can remove an admin")
        self.repo.remove_member(circle_id, user_id)
        return self.get_one(circle_id)

    # =======================================================================
    # Invitations

    def get_invitations(self, circle_id: UUID4) -> list[CircleInvitationOut]:
        self._managed(circle_id)
        return [
            CircleInvitationOut(
                id=invitation.id,
                created_by=display_name(user),
                uses_left=invitation.uses_left,
                expires_at=invitation.expires_at,
            )
            for invitation, user in self.repo.invitations(circle_id)
        ]

    def create_invitation(
        self, circle_id: UUID4, data: CircleInvitationCreate, inviter_name: str
    ) -> CircleInvitationCreated:
        self._managed(circle_id)
        token = secrets.token_urlsafe(32)
        days = data.days or get_circles_settings().CIRCLES_INVITATION_DAYS
        invitation = self.repo.create_invitation(
            circle_id, self.user_id, hash_token(token), data.uses, datetime.now(UTC) + timedelta(days=days)
        )
        return CircleInvitationCreated(
            id=invitation.id,
            created_by=inviter_name,
            uses_left=invitation.uses_left,
            expires_at=invitation.expires_at,
            token=token,
        )

    def delete_invitation(self, circle_id: UUID4, invitation_id: UUID4) -> None:
        self._managed(circle_id)
        if not self.repo.delete_invitation(circle_id, invitation_id):
            raise NoEntryFound("Invitation not found")

    def accept(self, token: str) -> CircleOut:
        invitation, circle, _ = self.find(token)
        circle_id = circle.id
        if self.repo.get_for_member(circle_id, self.user_id):
            # Joining twice must not take the invitation away from someone else
            return self.get_one(circle_id)
        if not self.repo.use_invitation(invitation.id):
            raise NoEntryFound("Invitation not found or expired")
        return self.join(circle_id)

    def join(self, circle_id: UUID4) -> CircleOut:
        """Only for callers that took a use of an invitation to this circle"""
        self.repo.add_member(circle_id, self.user_id, CircleRole.member)
        return self.get_one(circle_id)
