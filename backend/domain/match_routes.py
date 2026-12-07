"""Queue contact-sheet extraction for one negative and read matching evidence."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from core.jobs import enqueue
from domain import match_sheets, negatives

router = APIRouter(tags=["Album candidates"])


@router.post("/sleeves/{sleeve}/negatives/{frame}/match", status_code=202)
def queue(sleeve: str, frame: int, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        negatives.find(conn, sleeve, frame)
        return enqueue(conn, "match_negative", {"sleeve": sleeve, "frame": frame})


@router.get("/match-sheets/{sheet}")
def detail(sheet: int, _actor=Depends(allow())):
    with transaction() as conn:
        return match_sheets.find(conn, sheet)
