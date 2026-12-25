import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from mealie.core.settings.circles import get_circles_settings
from mealie.db.db_setup import engine

pytestmark = pytest.mark.skipif(
    get_circles_settings().CIRCLES_ENABLED, reason="run without CIRCLES_ENABLED, which is off by default"
)


def test_mealie_is_unchanged_while_circles_are_off(api_client: TestClient):
    assert not [path for path in api_client.get("/openapi.json").json()["paths"] if "circle" in path]
    assert api_client.get("/api/circles").status_code == 404
    assert not [table for table in sa.inspect(engine).get_table_names() if "circle" in table]
