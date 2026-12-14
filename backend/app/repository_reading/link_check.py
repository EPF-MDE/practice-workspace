from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel


class Verification(StrEnum):
    VERIFIED = "verified"
    NOT_VERIFIED = "not-verified"


def verified_if(holds: bool) -> Verification:
    return Verification.VERIFIED if holds else Verification.NOT_VERIFIED


class LinkCheck(BaseModel):
    point: str
    link: str
    exists: Verification
    on_the_evidence_project: Verification
    own_work: Verification
    before_the_reading_day: Verification

    @classmethod
    def not_verified(cls, point: str, link: str) -> LinkCheck:
        return cls(
            point=point,
            link=link,
            exists=Verification.NOT_VERIFIED,
            on_the_evidence_project=Verification.NOT_VERIFIED,
            own_work=Verification.NOT_VERIFIED,
            before_the_reading_day=Verification.NOT_VERIFIED,
        )
