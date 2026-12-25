from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import HTTPException, Request, Response, status
from fastapi.routing import APIRoute

from mealie.core.exceptions import NoEntryFound, PermissionDenied
from mealie.routes._base.permissions import forbidden, not_found
from mealie.schema.response.responses import ErrorResponse
from mealie.services.circles.circle_service import CircleConflict
from mealie.services.recipe.mealie_export import InvalidMealieExportError


class CircleRoute(APIRoute):
    """Turns the services' exceptions into responses, so that every circle route answers alike"""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def circle_handler(request: Request) -> Response:
            try:
                return await handler(request)
            except NoEntryFound as e:
                raise not_found() from e
            except PermissionDenied as e:
                raise forbidden() from e
            except InvalidMealieExportError as e:
                # Raised while a copy is saved, with a message that is translated already
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=ErrorResponse.respond(str(e))) from e
            except CircleConflict as e:
                raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": e.code}) from e

        return circle_handler
