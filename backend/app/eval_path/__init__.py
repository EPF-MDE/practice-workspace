from fastapi import APIRouter

from ._internal import defocus, drafts, routes
from ._internal.memory import EvalPaths

router = APIRouter()
router.include_router(routes.router)
router.include_router(defocus.router)
router.include_router(drafts.router)

__all__ = ["EvalPaths", "router"]
