from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import UUID4, ConfigDict, Field, StringConstraints

from mealie.schema._mealie import MealieModel
from mealie.schema._mealie.mealie_model import MealieOutModel
from mealie.schema.recipe.recipe_nutrition import Nutrition
from mealie.schema.response.pagination import PaginationBase


class CirclesInfo(MealieOutModel):
    enabled: bool
    """Always true: while circles are off, the route that returns this does not exist"""


class CircleRole(StrEnum):
    owner = "owner"
    """One per circle. Can do everything, and is the only one who changes roles or deletes the circle."""
    admin = "admin"
    """Can also invite people, remove members and take recipes out of the circle"""
    member = "member"
    """Can share their own recipes, and read and copy the others'"""


class CircleCreate(MealieModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


class CircleUpdate(CircleCreate): ...


class CircleSummary(MealieOutModel):
    id: UUID4
    name: str
    description: str
    role: CircleRole
    """The current user's role"""
    member_count: int
    recipe_count: int


class CircleMemberOut(MealieOutModel):
    user_id: UUID4
    name: str
    role: CircleRole
    joined_at: datetime | None = None


class CircleOut(CircleSummary):
    members: list[CircleMemberOut]


class CircleMemberUpdate(MealieModel):
    role: CircleRole


# =======================================================================
# Invitations


class CircleInvitationCreate(MealieModel):
    days: int | None = Field(None, ge=1, le=30)
    """How long the invitation lasts. Empty uses CIRCLES_INVITATION_DAYS."""
    uses: int = Field(1, ge=1, le=50)
    """How many people can join with it"""


class CircleInvitationOut(MealieOutModel):
    id: UUID4
    created_by: str
    uses_left: int
    expires_at: datetime


class CircleInvitationCreated(CircleInvitationOut):
    token: str
    """Returned only here. Mealie stores a hash and can't show it again."""


class CircleInvitationToken(MealieModel):
    token: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class CircleInvitationPreview(MealieOutModel):
    circle_name: str
    invited_by: str
    expires_at: datetime
    can_register: bool
    """Whether a person without an account can create one with this invitation"""


class CircleRegistration(CircleInvitationToken):
    """Creates an account with a private group of its own, and joins the circle"""

    username: Annotated[str, StringConstraints(to_lower=True, strip_whitespace=True, min_length=1)]
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    email: Annotated[str, StringConstraints(to_lower=True, strip_whitespace=True, min_length=1)]
    password: Annotated[str, StringConstraints(min_length=8)]
    locale: str = "en-US"


# =======================================================================
# Shared recipes


class CircleShareCreate(MealieModel):
    recipe_id: UUID4


class CircleShareOut(MealieOutModel):
    id: UUID4
    circle_id: UUID4
    circle_name: str
    member_count: int


class CircleCopyOrigin(MealieOutModel):
    """Where a copied recipe comes from. Names are as they were when it was copied."""

    name: str
    owner: str
    circle: str
    copied_at: datetime | None = None


class RecipeCircles(MealieOutModel):
    """What the owner of a recipe sees about it"""

    can_share: bool
    shares: list[CircleShareOut]
    copied_from: CircleCopyOrigin | None = None


class CircleRecipeSummary(MealieOutModel):
    """
    A recipe as the members of a circle see it in a list.

    `id` is the id of the share. The recipe's own id is left out on purpose: whoever has it can open its images
    without logging in, also after the recipe is no longer shared.
    """

    id: UUID4
    circle_id: UUID4
    circle_name: str
    name: str
    owner_name: str
    is_mine: bool
    my_recipe: str | None = None
    """The slug of the current user's own version: the original if it is theirs, or else the copy they saved"""
    can_remove: bool
    """Whether the current user can take the recipe out of the circle"""
    image: str | None = None
    """Changes when the image does. The image itself is at `/api/circles/shares/{id}/images/`."""
    description: str = ""
    recipe_servings: float = 0
    recipe_yield_quantity: float = 0
    recipe_yield: str | None = None
    total_time: str | None = None
    prep_time: str | None = None
    perform_time: str | None = None
    total_time_seconds: int | None = None
    prep_time_seconds: int | None = None
    perform_time_seconds: int | None = None
    categories: list[str] = []
    tags: list[str] = []
    shared_at: datetime | None = None


class CircleRecipePagination(PaginationBase):
    items: list[CircleRecipeSummary]


class CircleFood(MealieOutModel):
    name: str
    plural_name: str | None = None
    model_config = ConfigDict(from_attributes=True)


class CircleUnit(CircleFood):
    fraction: bool = True
    abbreviation: str = ""
    plural_abbreviation: str | None = ""
    use_abbreviation: bool = False
    standard_quantity: float | None = None
    standard_unit: str | None = None


class CircleSubstitution(MealieOutModel):
    substitute_food: CircleFood | None = None
    note: str | None = None
    model_config = ConfigDict(from_attributes=True)


class CircleIngredient(MealieOutModel):
    title: str | None = None
    quantity: float | None = None
    unit: CircleUnit | None = None
    food: CircleFood | None = None
    note: str | None = None
    display: str = ""
    substitutions: list[CircleSubstitution] = []
    reference_id: UUID
    model_config = ConfigDict(from_attributes=True)


class CircleStep(MealieOutModel):
    title: str | None = None
    summary: str | None = None
    text: str
    duration_seconds: int | None = None
    model_config = ConfigDict(from_attributes=True)


class CircleNote(MealieOutModel):
    title: str
    text: str
    reference_id: UUID
    model_config = ConfigDict(from_attributes=True)


class CircleRecipeOut(CircleRecipeSummary):
    """
    A shared recipe with its details. Comments, extras, rating and the ids of the owner's group and household
    stay private to the owner.
    """

    source_url: str | None = None
    tools: list[str] = []
    ingredients: list[CircleIngredient] = []
    steps: list[CircleStep] = []
    notes: list[CircleNote] = []
    nutrition: Nutrition | None = None


class CircleCopyOut(MealieOutModel):
    slug: str
    created: bool
    """False when the user had already saved a copy, which is returned instead of a second one"""
