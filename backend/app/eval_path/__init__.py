from fastapi import APIRouter

from ._internal import defocus, routes
from ._internal.memory import EvalPaths

router = APIRouter()
router.include_router(routes.router)
router.include_router(defocus.router)

__all__ = ["EvalPaths", "router"]
