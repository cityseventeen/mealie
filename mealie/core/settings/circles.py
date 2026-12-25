from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class CirclesSettings(BaseSettings):
    CIRCLES_ENABLED: bool = False
    """Turns on circles: people from different groups who share chosen recipes with each other"""

    CIRCLES_INVITATION_DAYS: int = Field(default=7, ge=1, le=30)
    """How long an invitation to a circle lasts, unless the person who creates it picks another duration"""

    model_config = SettingsConfigDict(extra="ignore")


@lru_cache
def get_circles_settings() -> CirclesSettings:
    # Importing this module loads the .env file into the environment
    import mealie.core.config  # noqa: F401

    return CirclesSettings()
