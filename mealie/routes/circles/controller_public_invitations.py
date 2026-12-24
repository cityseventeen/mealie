from functools import cached_property

from fastapi import APIRouter, Depends, status

from mealie.core.exceptions import NoEntryFound
from mealie.repos.all_repositories import get_repositories
from mealie.repos.repository_circles import RepositoryCircles
from mealie.routes._base import BasePublicController, controller
from mealie.routes._base.permissions import forbidden
from mealie.schema.circles import CircleInvitationPreview, CircleInvitationToken, CircleOut, CircleRegistration
from mealie.schema.user.registration import UserRegistrationCreate
from mealie.services.circles.circle_service import CircleInvitationReader, CircleService
from mealie.services.event_bus_service.event_bus_service import EventBusService
from mealie.services.event_bus_service.event_types import EventTypes, EventUserSignupData
from mealie.services.user_services.registration_service import RegistrationService

from ._base import CircleRoute

router = APIRouter(prefix="/circles/invitations", tags=["Circles"], route_class=CircleRoute)


@controller(router)
class PublicCircleInvitationsController(BasePublicController):
    """For people who hold an invitation and may not have an account yet. The token is the permission."""

    event_bus: EventBusService = Depends(EventBusService.as_dependency)

    @cached_property
    def circle_repo(self) -> RepositoryCircles:
        return RepositoryCircles(self.session)

    @router.post("/preview", response_model=CircleInvitationPreview)
    def preview_invitation(self, data: CircleInvitationToken):
        return CircleInvitationReader(self.circle_repo).preview(data.token)

    @router.post("/register", response_model=CircleOut, status_code=status.HTTP_201_CREATED)
    def register(self, data: CircleRegistration):
        """
        Creates an account and joins the circle. The person gets a group of their own, so their recipes are
        private until they share them.
        """
        reader = CircleInvitationReader(self.circle_repo)
        invitation, circle, inviter = reader.find(data.token)
        invitation_id, circle_id = invitation.id, circle.id
        if not reader.can_register(inviter):
            raise forbidden()

        registration = UserRegistrationCreate(
            group=data.username,
            email=data.email,
            username=data.username,
            full_name=data.full_name,
            password=data.password,
            password_confirm=data.password,
            private=True,
            locale=data.locale,
        )
        # Taken before the account is created, so that an invitation for one person can't create two accounts
        if not self.circle_repo.use_invitation(invitation_id):
            raise NoEntryFound("Invitation not found or expired")
        try:
            user = RegistrationService(
                self.logger, get_repositories(self.session, group_id=None, household_id=None), self.translator
            ).register_user(registration)
        except Exception:
            self.session.rollback()
            self.circle_repo.give_back_invitation(invitation_id)
            raise

        self.event_bus.dispatch(
            integration_id="registration",
            group_id=user.group_id,
            household_id=user.household_id,
            event_type=EventTypes.user_signup,
            document_data=EventUserSignupData(username=user.username, email=user.email),
        )
        return CircleService(self.circle_repo, user.id).join(circle_id)
