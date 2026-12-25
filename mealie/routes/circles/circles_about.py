from fastapi import APIRouter

from mealie.schema.circles import CirclesInfo

router = APIRouter(prefix="/circles/about", tags=["Circles"])


@router.get("", response_model=CirclesInfo)
def get_circles_info():
    """Tells the web app that circles are on. Answers without a login, like Mealie's own `/api/app/about`."""
    return CirclesInfo(enabled=True)
