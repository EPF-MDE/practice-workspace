from fastapi import APIRouter

from ._internal import defocus, drafts, routes
from ._internal.memory import EvalPaths
from ._internal.path import Current, Screen
from ._internal.progress import Progress, progress

router = APIRouter()
router.include_router(routes.router)
router.include_router(defocus.router)
router.include_router(drafts.router)

__all__ = ["Current", "EvalPaths", "Progress", "Screen", "progress", "router"]
