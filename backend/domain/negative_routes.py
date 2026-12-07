"""Register high-level scan measurements and retrieve physical negative evidence."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import collection, negatives

router = APIRouter(prefix="/sleeves", tags=["Negative registration"])


@router.post("/{sleeve}/negatives", status_code=201)
def scan(sleeve: str, body: negatives.Negative, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return negatives.insert(conn, sleeve, body)


@router.get("/{sleeve}/negatives")
def scans(sleeve: str, _actor=Depends(allow())):
    with transaction() as conn:
        collection.sleeve(conn, sleeve)
        return conn.execute("SELECT * FROM negatives WHERE sleeve=%s ORDER BY frame", (sleeve,)).fetchall()
