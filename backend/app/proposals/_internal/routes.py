from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app.auth import require_key

from .scheduler import Batch, BatchUnknown, Proposals


class ReplyOut(BaseModel):
    kept: int


def _opened_by_the_key(request: Request) -> Proposals:
    proposals: Proposals = request.app.state.proposals
    if proposals.key is None:
        raise HTTPException(404)
    require_key(request, proposals.key)
    return proposals


async def _raw_text(request: Request) -> str:
    return (await request.body()).decode(errors="replace")


router = APIRouter(prefix="/api/proposals/batches", include_in_schema=False)


@router.post("", response_model=Batch)
def lend_the_next_batch(
    proposals: Proposals = Depends(_opened_by_the_key),
) -> Batch | Response:
    return proposals.lend() or Response(status_code=204)


@router.post("/{batch_id}/reply")
def take_the_reply(
    batch_id: str,
    proposals: Proposals = Depends(_opened_by_the_key),
    text: str = Depends(_raw_text),
) -> ReplyOut:
    try:
        return ReplyOut(kept=proposals.take_reply(batch_id, text))
    except BatchUnknown as unknown:
        raise HTTPException(410, str(unknown)) from unknown
