from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from mealie.core.settings.circles import get_circles_settings
from mealie.schema.recipe.recipe import RecipeOut
from tests.fixtures.fixture_users import build_unique_user
from tests.utils.factories import random_string
from tests.utils.fixture_schemas import TestUser

CIRCLES = "/api/circles"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if get_circles_settings().CIRCLES_ENABLED:
        return
    for item in items:
        if "circles_tests" in item.path.parts and item.path.name != "test_circles_disabled.py":
            item.add_marker(pytest.mark.skip(reason="run with CIRCLES_ENABLED=true"))


@dataclass
class Person:
    """A user in a group of their own, with a client that sends their token"""

    user: TestUser
    client: TestClient

    @property
    def id(self) -> str:
        return str(self.user.user_id)

    def call(self, method: str, path: str, status: int = 200, **kwargs: Any) -> Response:
        response = self.client.request(method, path, headers=self.user.token, **kwargs)
        assert response.status_code == status, f"{method} {path}: {response.status_code} {response.text}"
        return response

    def get(self, path: str, status: int = 200) -> Any:
        return self.call("GET", path, status).json()

    def post(self, path: str, json: dict | None = None, status: int = 201) -> Any:
        return self.call("POST", path, status, json=json or {}).json()

    def recipe(self, name: str | None = None, **fields: Any) -> RecipeOut:
        slug = self.post("/api/recipes", {"name": name or random_string()})
        if fields:
            self.call("PATCH", f"/api/recipes/{slug}", json=fields)
        return RecipeOut.model_validate(self.get(f"/api/recipes/{slug}"))

    def circle(self, name: str | None = None) -> str:
        return self.post(CIRCLES, {"name": name or random_string()})["id"]

    def invite(self, circle_id: str, person: Person) -> None:
        token = self.post(f"{CIRCLES}/{circle_id}/invitations")["token"]
        person.post(f"{CIRCLES}/invitations/accept", {"token": token}, status=200)

    def share(self, circle_id: str, recipe: RecipeOut) -> str:
        return self.post(f"{CIRCLES}/{circle_id}/shares", {"recipeId": str(recipe.id)})["id"]

    def sees(self, circle_id: str, search: str = "") -> set[str]:
        page = self.get(f"{CIRCLES}/{circle_id}/recipes?perPage=100&search={search}")
        assert page["total"] == len(page["items"])
        return {item["name"] for item in page["items"]}


@pytest.fixture
def person(session, api_client: TestClient) -> Callable[[], Person]:
    return lambda: Person(build_unique_user(session, random_string(12), api_client), api_client)


@pytest.fixture
def anna(person) -> Person:
    return person()


@pytest.fixture
def bruno(person) -> Person:
    return person()


@pytest.fixture
def carla(person) -> Person:
    return person()
