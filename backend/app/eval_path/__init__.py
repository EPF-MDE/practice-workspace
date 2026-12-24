from fastapi import APIRouter

from ._internal import defocus, drafts, ending, routes, solo_break
from ._internal.memory import EvalPaths
from ._internal.path import Screen
from ._internal.progress import Progress, progress

router = APIRouter()
router.include_router(routes.router)
router.include_router(defocus.router)
router.include_router(drafts.router)
router.include_router(solo_break.router)
router.include_router(ending.router)

__all__ = ["EvalPaths", "Progress", "Screen", "progress", "router"]
