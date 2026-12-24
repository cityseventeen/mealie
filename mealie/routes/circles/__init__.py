from fastapi import APIRouter

from mealie.core.settings.circles import get_circles_settings

from . import circles_about, controller_circle_recipes, controller_circles, controller_public_invitations

router = APIRouter()

# While circles are off their routes don't exist, so the API is the same as without them
if get_circles_settings().CIRCLES_ENABLED:
    router.include_router(circles_about.router)
    router.include_router(controller_public_invitations.router)
    router.include_router(controller_circle_recipes.router)
    router.include_router(controller_circles.router)
