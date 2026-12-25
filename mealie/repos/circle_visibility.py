"""
Who can see a recipe through a circle.

This is the only place that decides it. Lists, search, the recipe page, images, assets, exports and copies
all start from these clauses, so a revoked share or a member who leaves takes effect everywhere at once.
"""

import sqlalchemy as sa
from pydantic import UUID4
from sqlalchemy.orm import aliased

from mealie.db.models.circles import CircleMember, CircleShare
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.db.models.users.users import User


def visible_shares_clause(user_id: UUID4) -> sa.ColumnElement[bool]:
    """
    Shares that `user_id` can see: the recipe still exists, and both this user and the recipe's current owner
    are members of the circle.
    """
    # Aliased, so that a query on recipes that uses this clause can't be mistaken for these tables
    recipe, owner = aliased(RecipeModel), aliased(User)
    viewer_member, owner_member = aliased(CircleMember), aliased(CircleMember)
    return (
        sa.exists()
        .where(
            recipe.id == CircleShare.recipe_id,
            owner.id == recipe.user_id,
            owner_member.user_id == owner.id,
            owner_member.circle_id == CircleShare.circle_id,
            viewer_member.user_id == user_id,
            viewer_member.circle_id == CircleShare.circle_id,
        )
        .correlate(CircleShare)
    )


def visible_circle_recipes_clause(user_id: UUID4, circle_id: UUID4) -> sa.ColumnElement[bool]:
    """Recipes that `user_id` can see in one circle, to pass to the recipe repository as `extra_filter`."""
    return RecipeModel.id.in_(
        sa.select(CircleShare.recipe_id).where(CircleShare.circle_id == circle_id, visible_shares_clause(user_id))
    )
