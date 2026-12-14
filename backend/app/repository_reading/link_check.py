from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel


class LinkVerification(StrEnum):
    VERIFIED = "verified"
    NOT_VERIFIED = "not-verified"


def verified_if(holds: bool) -> LinkVerification:
    return LinkVerification.VERIFIED if holds else LinkVerification.NOT_VERIFIED


class LinkCheck(BaseModel):
    point: str
    link: str
    exists: LinkVerification
    on_the_evidence_project: LinkVerification
    own_work: LinkVerification
    before_the_reading_day: LinkVerification

    @classmethod
    def not_verified(cls, point: str, link: str) -> LinkCheck:
        return cls(
            point=point,
            link=link,
            exists=LinkVerification.NOT_VERIFIED,
            on_the_evidence_project=LinkVerification.NOT_VERIFIED,
            own_work=LinkVerification.NOT_VERIFIED,
            before_the_reading_day=LinkVerification.NOT_VERIFIED,
        )
