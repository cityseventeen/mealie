from functools import cached_property

from fastapi import APIRouter, Query, status
from pydantic import UUID4
from starlette.responses import FileResponse

from mealie.routes._base import BaseCrudController, controller
from mealie.routes._base.pdf import pdf_file_response
from mealie.schema.circles import (
    CircleCopyOut,
    CircleRecipeOut,
    CircleRecipePagination,
    CircleShareCreate,
    CircleShareOut,
    RecipeCircles,
)
from mealie.schema.recipe.recipe_image_types import RecipeImageTypes
from mealie.services.circles.circle_recipe_service import CircleRecipeService
from mealie.services.event_bus_service.event_types import EventOperation, EventRecipeData, EventTypes
from mealie.services.recipe.recipe_pdf_service import RecipePdfRenderer

from ._base import CircleRoute

router = APIRouter(prefix="/circles", tags=["Circles"], route_class=CircleRoute)

PRIVATE = {"Cache-Control": "private, no-store"}
"""Browsers must ask again every time, or an image would stay visible after the share is revoked"""


@controller(router)
class CircleRecipesController(BaseCrudController):
    @cached_property
    def service(self) -> CircleRecipeService:
        return CircleRecipeService(self.repos, self.user, self.household, self.translator)

    # =======================================================================
    # Sharing one's own recipes

    @router.get("/recipes/{recipe_id}", response_model=RecipeCircles)
    def get_recipe_circles(self, recipe_id: UUID4):
        """The circles that one of the current user's recipes is shared with"""
        return self.service.recipe_circles(recipe_id)

    @router.post("/{circle_id}/shares", response_model=CircleShareOut, status_code=status.HTTP_201_CREATED)
    def share_recipe(self, circle_id: UUID4, data: CircleShareCreate):
        return self.service.share(circle_id, data.recipe_id)

    @router.delete("/shares/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
    def unshare_recipe(self, share_id: UUID4) -> None:
        self.service.unshare(share_id)

    # =======================================================================
    # Reading shared recipes

    @router.get("/{circle_id}/recipes", response_model=CircleRecipePagination)
    def get_circle_recipes(
        self,
        circle_id: UUID4,
        search: str | None = Query(None, max_length=200),
        page: int = Query(1, ge=1),
        per_page: int = Query(50, alias="perPage", ge=1, le=100),
    ):
        return self.service.get_page(circle_id, search, page, per_page)

    @router.get("/shares/{share_id}", response_model=CircleRecipeOut)
    def get_shared_recipe(self, share_id: UUID4):
        return self.service.get_one(share_id)

    @router.get("/shares/{share_id}/images/{file_name}", response_class=FileResponse)
    def get_shared_image(self, share_id: UUID4, file_name: RecipeImageTypes):
        return FileResponse(self.service.get_image(share_id, file_name), media_type="image/webp", headers=PRIVATE)

    @router.get("/shares/{share_id}/assets/{file_name}", response_class=FileResponse)
    def get_shared_asset(self, share_id: UUID4, file_name: str):
        file = self.service.get_asset(share_id, file_name)
        # Forced download and no MIME sniffing, as for the owner's assets in `media_recipe.py`
        return FileResponse(
            file,
            filename=file.name,
            content_disposition_type="attachment",
            headers={**PRIVATE, "X-Content-Type-Options": "nosniff"},
        )

    @router.get("/shares/{share_id}/exports/pdf", response_class=FileResponse)
    def get_shared_recipe_as_pdf(self, share_id: UUID4):
        recipe = self.service.get_for_export(share_id)
        return pdf_file_response(RecipePdfRenderer(self.translator).render_recipe(recipe), recipe.slug)

    # =======================================================================
    # Copies

    @router.post("/shares/{share_id}/copy", response_model=CircleCopyOut)
    def copy_shared_recipe(self, share_id: UUID4):
        """Saves a copy in the current user's own space. It stays there when the original is no longer shared."""
        recipe, created = self.service.copy(share_id)
        if created:
            self.publish_event(
                event_type=EventTypes.recipe_created,
                document_data=EventRecipeData(operation=EventOperation.create, recipe_slug=recipe.slug),
                group_id=recipe.group_id,
                household_id=recipe.household_id,
                message=self.t("notifications.generic-created", name=recipe.name),
            )
        return CircleCopyOut(slug=recipe.slug, created=created)
