import re
import shutil
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import UUID4, BaseModel

from mealie.core.exceptions import NoEntryFound, PermissionDenied
from mealie.db.models.circles import Circle, CircleShare
from mealie.db.models.recipe.recipe import RecipeModel
from mealie.lang.providers import Translator
from mealie.repos.all_repositories import get_repositories
from mealie.repos.circle_visibility import visible_circle_recipes_clause
from mealie.repos.repository_circles import RepositoryCircles
from mealie.repos.repository_factory import AllRepositories
from mealie.schema.circles import (
    CircleCopyOrigin,
    CircleIngredient,
    CircleNote,
    CircleRecipeOut,
    CircleRecipePagination,
    CircleRecipeSummary,
    CircleShareOut,
    CircleStep,
    RecipeCircles,
)
from mealie.schema.household.household import HouseholdOut
from mealie.schema.recipe.recipe import RecipeDraft, RecipeOut, RecipeSummary
from mealie.schema.recipe.recipe_image_types import RecipeImageTypes
from mealie.schema.recipe.recipe_ingredient import RecipeIngredient
from mealie.schema.response.pagination import OrderDirection, PaginationQuery
from mealie.schema.user.user import PrivateUser
from mealie.services._base_service import BaseService
from mealie.services.recipe.recipe_data_service import RecipeDataService
from mealie.services.recipe.recipe_service import RecipeService

from .circle_service import MANAGERS, CircleService, display_name

SHARED_FIELDS = {
    "recipe_servings",
    "recipe_yield_quantity",
    "recipe_yield",
    "total_time",
    "prep_time",
    "perform_time",
    "total_time_seconds",
    "prep_time_seconds",
    "perform_time_seconds",
}
"""Recipe fields that a circle shows unchanged"""

UNIT_FIELDS = {
    "name",
    "plural_name",
    "abbreviation",
    "plural_abbreviation",
    "use_abbreviation",
    "fraction",
    "standard_quantity",
    "standard_unit",
}


def _without_linked_recipe(ingredient: RecipeIngredient) -> RecipeIngredient:
    """
    An ingredient can be another recipe, which is loaded in full. Being linked from a shared recipe does not share
    it, so only its name is kept.
    """
    if ingredient.referenced_recipe is None:
        return ingredient
    parts = (ingredient.referenced_recipe.name, ingredient.note)
    return RecipeIngredient(
        title=ingredient.title,
        quantity=ingredient.quantity,
        unit=ingredient.unit,
        note=", ".join(part for part in parts if part),
        reference_id=ingredient.reference_id,
    )


def _shared_view[R: RecipeSummary](recipe: R, share: CircleShare) -> R:
    """
    The recipe with every link to its own files replaced by the circle's protected routes.

    This covers each text of the recipe, not only those that usually have links: whoever finds the recipe's id in
    any of them can open its files without logging in, also after the recipe is no longer shared.
    """
    recipe_id = f"(?:{recipe.id}|{recipe.id.hex})"

    def replace(value: Any) -> Any:
        if isinstance(value, str):
            links = f"/api/circles/shares/{share.id}/"
            value = re.sub(f"/api/media/recipes/{recipe_id}/", links, value, flags=re.IGNORECASE)
            return re.sub(recipe_id, str(share.id), value, flags=re.IGNORECASE)
        if isinstance(value, list):
            return [replace(item) for item in value]
        if isinstance(value, BaseModel):
            return value.model_copy(update={name: replace(getattr(value, name)) for name in type(value).model_fields})
        return value

    return replace(recipe)


class CircleRecipeService(BaseService):
    """
    Recipes in circles, on behalf of one user.

    `repos` belong to the user's own group and household: copies are created there. Shared recipes are read through
    `all_repos`, which has no group filter, and only ever after `circle_visibility` allowed it.
    """

    def __init__(
        self, repos: AllRepositories, user: PrivateUser, household: HouseholdOut, translator: Translator
    ) -> None:
        self.repos = repos
        self.user = user
        self.household = household
        self.translator = translator
        self.circle_repo = RepositoryCircles(repos.session)
        self.circles = CircleService(self.circle_repo, user.id)
        self.all_repos = get_repositories(repos.session, group_id=None, household_id=None)
        super().__init__()

    # =======================================================================
    # Reading

    def _visible_share(self, share_id: UUID4) -> tuple[CircleShare, Circle]:
        found = self.circle_repo.visible_share(share_id, self.user.id)
        if found is None:
            raise NoEntryFound("Shared recipe not found")
        return found

    def _original(self, share: CircleShare) -> RecipeOut:
        recipe = self.all_repos.recipes.get_one(share.recipe_id, "id")
        if recipe is None:
            raise NoEntryFound("Shared recipe not found")
        return recipe.model_copy(
            update={"recipe_ingredient": [_without_linked_recipe(row) for row in recipe.recipe_ingredient]}
        )

    def _summary_fields(
        self,
        recipe: RecipeSummary,
        share: CircleShare,
        circle: Circle,
        role: str,
        owner_name: str,
        copy: RecipeModel | None,
    ) -> dict[str, Any]:
        is_mine = recipe.user_id == self.user.id
        return {
            **recipe.model_dump(include=SHARED_FIELDS),
            "id": share.id,
            "circle_id": circle.id,
            "circle_name": circle.name,
            "name": recipe.name,
            "description": recipe.description or "",
            "owner_name": owner_name,
            "is_mine": is_mine,
            "my_recipe": recipe.slug if is_mine else (copy.slug if copy else None),
            "can_remove": is_mine or role in MANAGERS,
            "image": recipe.image,
            "categories": [category.name for category in recipe.recipe_category],
            "tags": [tag.name for tag in recipe.tags],
            "shared_at": share.created_at,
        }

    def get_page(self, circle_id: UUID4, search: str | None, page: int, per_page: int) -> CircleRecipePagination:
        circle, member = self.circles.membership(circle_id)
        # No order while searching: the repository sorts by relevance then
        order = {} if search else {"order_by": "name", "order_direction": OrderDirection.asc}
        found = self.all_repos.recipes.page_all(
            PaginationQuery(page=page, per_page=per_page, **order),
            search=search or None,
            extra_filter=visible_circle_recipes_clause(self.user.id, circle_id),
        )

        recipe_ids = [recipe.id for recipe in found.items]
        shares = self.circle_repo.visible_shares_by_recipe(circle_id, self.user.id, recipe_ids)
        owners = self.circle_repo.users_by_id({recipe.user_id for recipe in found.items})
        copies = self.circle_repo.copies_of(recipe_ids, self.user.id)
        return CircleRecipePagination(
            page=found.page,
            per_page=found.per_page,
            total=found.total,
            total_pages=found.total_pages,
            items=[
                CircleRecipeSummary(
                    **self._summary_fields(
                        _shared_view(recipe, shares[recipe.id]),
                        shares[recipe.id],
                        circle,
                        member.role,
                        display_name(owners[recipe.user_id]),
                        copies.get(recipe.id),
                    )
                )
                for recipe in found.items
                # Skips a recipe that stopped being shared between the two queries
                if recipe.id in shares and recipe.user_id in owners
            ],
        )

    def _owner_name(self, recipe: RecipeSummary) -> str:
        return display_name(self.circle_repo.users_by_id([recipe.user_id])[recipe.user_id])

    def get_one(self, share_id: UUID4) -> CircleRecipeOut:
        share, circle = self._visible_share(share_id)
        _, member = self.circles.membership(circle.id)
        recipe = _shared_view(self._original(share), share)
        copy = self.circle_repo.copies_of([recipe.id], self.user.id).get(recipe.id)
        return CircleRecipeOut(
            **self._summary_fields(recipe, share, circle, member.role, self._owner_name(recipe), copy),
            source_url=recipe.org_url,
            tools=[tool.name for tool in recipe.tools],
            ingredients=[CircleIngredient.model_validate(row) for row in recipe.recipe_ingredient],
            steps=[CircleStep.model_validate(step) for step in recipe.recipe_instructions],
            notes=[CircleNote.model_validate(note) for note in recipe.notes],
            nutrition=recipe.nutrition,
        )

    def get_for_export(self, share_id: UUID4) -> RecipeOut:
        share, _ = self._visible_share(share_id)
        return _shared_view(self._original(share), share)

    def get_image(self, share_id: UUID4, image_type: RecipeImageTypes) -> Path:
        share, _ = self._visible_share(share_id)
        return self._existing_file(RecipeOut.directory_from_id(share.recipe_id) / "images", image_type.value)

    def get_asset(self, share_id: UUID4, file_name: str) -> Path:
        share, _ = self._visible_share(share_id)
        return self._existing_file(RecipeOut.directory_from_id(share.recipe_id) / "assets", file_name)

    @staticmethod
    def _existing_file(folder: Path, file_name: str) -> Path:
        file = (folder / file_name).resolve()
        if not file.is_relative_to(folder.resolve()) or not file.is_file():
            raise NoEntryFound("File not found")
        return file

    # =======================================================================
    # Sharing

    def _own_recipe(self, recipe_id: UUID4) -> RecipeOut:
        recipe = get_repositories(self.repos.session, group_id=self.user.group_id, household_id=None).recipes.get_one(
            recipe_id, "id"
        )
        if recipe is None:
            raise NoEntryFound("Recipe not found")
        return recipe

    def share(self, circle_id: UUID4, recipe_id: UUID4) -> CircleShareOut:
        circle, _ = self.circles.membership(circle_id)
        if self._own_recipe(recipe_id).user_id != self.user.id:
            raise PermissionDenied("Only the owner of a recipe can share it")
        share = self.circle_repo.share(circle_id, recipe_id)
        return self._share_out(share, circle, self.circle_repo.count_members([circle_id]))

    def _share_out(self, share: CircleShare, circle: Circle, member_counts: dict[UUID4, int]) -> CircleShareOut:
        return CircleShareOut(
            id=share.id,
            circle_id=circle.id,
            circle_name=circle.name,
            member_count=member_counts.get(circle.id, 0),
        )

    def unshare(self, share_id: UUID4) -> None:
        share, circle = self._visible_share(share_id)
        recipe = self.all_repos.recipes.get_one(share.recipe_id, "id")
        if recipe is None or recipe.user_id != self.user.id:
            _, member = self.circles.membership(circle.id)
            if member.role not in MANAGERS:
                raise PermissionDenied("Only the owner of the recipe or an admin of the circle can do this")
        self.circle_repo.delete_share(share)

    def recipe_circles(self, recipe_id: UUID4) -> RecipeCircles:
        """The circles that one of the user's recipes is in, and where it was copied from"""
        recipe = self._own_recipe(recipe_id)
        if recipe.user_id != self.user.id:
            return RecipeCircles(can_share=False, shares=[])

        found = self.circle_repo.shares_of_recipe(recipe_id, self.user.id)
        counts = self.circle_repo.count_members([circle.id for _, circle in found])
        origin = self.circle_repo.origin_of(recipe_id)
        return RecipeCircles(
            can_share=True,
            shares=[self._share_out(share, circle, counts) for share, circle in found],
            copied_from=CircleCopyOrigin(
                name=origin.source_name,
                owner=origin.source_owner,
                circle=origin.source_circle,
                copied_at=origin.created_at,
            )
            if origin
            else None,
        )

    # =======================================================================
    # Copies

    def _copy_ingredient(self, ingredient: RecipeIngredient) -> dict[str, Any]:
        substitutes = []
        for substitution in ingredient.substitutions:
            # A substitute links to a food by id, and that food belongs to the other group
            parts = (substitution.substitute_food.name if substitution.substitute_food else None, substitution.note)
            substitutes.append({"note": ", ".join(part for part in parts if part)})
        return {
            "title": ingredient.title,
            "quantity": ingredient.quantity,
            "unit": ingredient.unit.model_dump(include=UNIT_FIELDS) if ingredient.unit else None,
            "food": ingredient.food.model_dump(include={"name", "plural_name"}) if ingredient.food else None,
            "note": ingredient.note,
            "original_text": ingredient.original_text,
            "substitutions": substitutes,
            "reference_id": str(ingredient.reference_id),
        }

    def copy(self, share_id: UUID4) -> tuple[RecipeOut, bool]:
        """
        Saves a copy in the user's own space, or returns the one they saved before.

        The copy goes through Mealie's own import, which matches foods, units, tags and categories with the user's,
        and never links to those of the other group.
        """
        share, circle = self._visible_share(share_id)
        original = self._original(share)
        if original.user_id == self.user.id:
            raise PermissionDenied("This recipe is yours already")
        if existing := self.circle_repo.copies_of([original.id], self.user.id).get(original.id):
            return self._own_recipe(existing.id), False

        circle_name, owner_name = circle.name, self._owner_name(original)
        copy_id = uuid4()

        def replace(text: str | None) -> str:
            return re.sub(re.escape(str(original.id)), str(copy_id), text or "", flags=re.IGNORECASE)

        service = RecipeService(self.repos, self.user, self.household, self.translator)
        copy = service.create_from_mealie_export(
            {
                **original.model_dump(include=SHARED_FIELDS),
                "id": str(copy_id),
                "name": original.name,
                "description": replace(original.description),
                "orgURL": original.org_url,
                "recipe_category": [{"name": row.name, "slug": row.slug} for row in original.recipe_category],
                "tags": [{"name": row.name, "slug": row.slug} for row in original.tags],
                "tools": [{"name": row.name, "slug": row.slug} for row in original.tools],
                "recipe_ingredient": [self._copy_ingredient(row) for row in original.recipe_ingredient],
                "recipe_instructions": [
                    {
                        "title": step.title,
                        "summary": step.summary,
                        "text": replace(step.text),
                        "duration_seconds": step.duration_seconds,
                        "ingredient_references": [ref.model_dump() for ref in step.ingredient_references],
                        "note_references": [ref.model_dump() for ref in step.note_references],
                    }
                    for step in original.recipe_instructions
                ],
                "notes": [
                    {"title": note.title, "text": replace(note.text), "reference_id": note.reference_id}
                    for note in original.notes
                ],
                "nutrition": original.nutrition.model_dump(),
            },
            include_tags=True,
            include_categories=True,
        )
        # Recorded before the files are copied: if that fails, the copy still knows its origin
        self.circle_repo.add_copy(copy.id, original.id, original.name, owner_name, circle_name)
        self._copy_files(original, copy, service)
        return self._own_recipe(copy.id), True

    def _copy_files(self, original: RecipeOut, copy: RecipeOut, service: RecipeService) -> None:
        source, target = RecipeDataService(original.id), RecipeDataService(copy.id)
        try:
            if original.image:
                for image_type in RecipeImageTypes:
                    shutil.copyfile(source.dir_image / image_type.value, target.dir_image / image_type.value)
                self.repos.recipes.update_image(copy.slug)

            assets = [asset for asset in original.assets if asset.file_name]
            for asset in assets:
                file = self._existing_file(source.dir_assets, asset.file_name or "")
                shutil.copyfile(file, target.dir_assets / file.name)
            if assets:
                service.patch_one(copy.slug, RecipeDraft(assets=assets))
        except OSError, NoEntryFound:
            self.logger.exception(f"Could not copy every file of a shared recipe to {copy.slug}")
