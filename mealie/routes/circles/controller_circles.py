from functools import cached_property

from fastapi import APIRouter, status
from pydantic import UUID4

from mealie.repos.repository_circles import RepositoryCircles
from mealie.routes._base import BaseUserController, controller
from mealie.schema.circles import (
    CircleCreate,
    CircleInvitationCreate,
    CircleInvitationCreated,
    CircleInvitationOut,
    CircleInvitationToken,
    CircleMemberUpdate,
    CircleOut,
    CircleSummary,
    CircleUpdate,
)
from mealie.services.circles.circle_service import CircleService

from ._base import CircleRoute

router = APIRouter(prefix="/circles", tags=["Circles"], route_class=CircleRoute)


@controller(router)
class CirclesController(BaseUserController):
    @cached_property
    def service(self) -> CircleService:
        return CircleService(RepositoryCircles(self.session), self.user.id)

    @router.get("", response_model=list[CircleSummary])
    def get_all(self):
        """The circles the current user is a member of"""
        return self.service.get_all()

    @router.post("", response_model=CircleOut, status_code=status.HTTP_201_CREATED)
    def create_one(self, data: CircleCreate):
        return self.service.create_one(data)

    @router.post("/invitations/accept", response_model=CircleOut)
    def accept_invitation(self, data: CircleInvitationToken):
        return self.service.accept(data.token)

    @router.get("/{circle_id}", response_model=CircleOut)
    def get_one(self, circle_id: UUID4):
        return self.service.get_one(circle_id)

    @router.put("/{circle_id}", response_model=CircleOut)
    def update_one(self, circle_id: UUID4, data: CircleUpdate):
        return self.service.update_one(circle_id, data)

    @router.delete("/{circle_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_one(self, circle_id: UUID4) -> None:
        """Deletes the circle. The recipes stay with their owners, and saved copies stay too."""
        self.service.delete_one(circle_id)

    @router.post("/{circle_id}/leave", status_code=status.HTTP_204_NO_CONTENT)
    def leave(self, circle_id: UUID4) -> None:
        self.service.leave(circle_id)

    @router.put("/{circle_id}/members/{user_id}", response_model=CircleOut)
    def set_member_role(self, circle_id: UUID4, user_id: UUID4, data: CircleMemberUpdate):
        """Changes a member's role. Giving the owner role away makes the current owner an admin."""
        return self.service.set_role(circle_id, user_id, data.role)

    @router.delete("/{circle_id}/members/{user_id}", response_model=CircleOut)
    def remove_member(self, circle_id: UUID4, user_id: UUID4):
        return self.service.remove_member(circle_id, user_id)

    @router.get("/{circle_id}/invitations", response_model=list[CircleInvitationOut])
    def get_invitations(self, circle_id: UUID4):
        return self.service.get_invitations(circle_id)

    @router.post(
        "/{circle_id}/invitations", response_model=CircleInvitationCreated, status_code=status.HTTP_201_CREATED
    )
    def create_invitation(self, circle_id: UUID4, data: CircleInvitationCreate):
        return self.service.create_invitation(circle_id, data, self.user.full_name or self.user.username or "?")

    @router.delete("/{circle_id}/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_invitation(self, circle_id: UUID4, invitation_id: UUID4) -> None:
        self.service.delete_invitation(circle_id, invitation_id)
