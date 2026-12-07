"""HTTP surface for atomic batch reassignment of signed album records.

The primary route lives under the existing ``/refile-tickets`` collection and
returns the original attestation records (the same rows that carry the folio
witness and signer).  A resource-style alias returns the full idempotent
batch receipt, and the original paper voucher code is an independent lookup
key for frame number and signer.
"""
from fastapi import APIRouter, Depends, Query, Request

from core.access import allow
from core.db import transaction
from domain import reassignment

router = APIRouter(tags=["Batch refile reassignment"])


def _idem_key_from_headers(headers) -> str | None:
    key = headers.get("idempotency-key") or headers.get("x-idempotency-key")
    return key.strip()[:120] if key and key.strip() else None


def _apply(body: reassignment.ReassignRequest, actor: dict, headers=None) -> dict:
    if body.idempotency_key is None and headers is not None:
        header_key = _idem_key_from_headers(headers)
        if header_key:
            body = body.model_copy(update={"idempotency_key": header_key})
    with transaction() as conn:
        return reassignment.reassign_batch(conn, body, actor["username"])


@router.post("/refile-tickets/reassign")
def reassign_tickets(
    body: reassignment.ReassignRequest,
    request: Request,
    actor=Depends(allow("operator", "admin")),
):
    """Move a batch of filed frames to the curator-named album.

    Returns the original signed ticket records in film-reel order; retrying the
    same request (or repeating the Idempotency-Key header) returns the same
    records and never claims a pocket twice.
    """
    return _apply(body, actor, request.headers)["records"]


@router.post("/refile-tickets/{ticket_id}/reassign")
def reassign_one_ticket(
    ticket_id: int,
    body: reassignment.SingleReassignRequest,
    request: Request,
    actor=Depends(allow("operator", "admin")),
):
    """Convenience form moving one already filed ticket to a new pocket."""
    batch = reassignment.ReassignRequest(
        volume=body.volume,
        idempotency_key=body.idempotency_key,
        items=[reassignment.ReassignItem(ticket_id=ticket_id, leaf=body.leaf, pocket=body.pocket)],
    )
    result = _apply(batch, actor, request.headers)
    return result["records"][0]


@router.post("/refile-tickets/batch-reassign")
def batch_reassign_alias(body: reassignment.ReassignRequest, actor=Depends(allow("operator", "admin"))):
    return _apply(body, actor)["records"]


@router.post("/refile-tickets/batch")
def batch_alias(body: reassignment.ReassignRequest, actor=Depends(allow("operator", "admin"))):
    return _apply(body, actor)["records"]


@router.post("/refile-tickets/reassign-batch")
def reassign_batch_alias(body: reassignment.ReassignRequest, actor=Depends(allow("operator", "admin"))):
    return _apply(body, actor)["records"]


@router.post("/refile/reassign")
def refile_reassign_alias(body: reassignment.ReassignRequest, actor=Depends(allow("operator", "admin"))):
    return _apply(body, actor)["records"]


@router.post("/reassign")
def reassign_short_alias(body: reassignment.ReassignRequest, actor=Depends(allow("operator", "admin"))):
    return _apply(body, actor)["records"]


@router.post("/filing/reassign")
def filing_reassign_alias(body: reassignment.ReassignRequest, actor=Depends(allow("operator", "admin"))):
    return _apply(body, actor)["records"]


@router.post("/reassignments", status_code=200)
def create_reassignment(
    body: reassignment.ReassignRequest,
    request: Request,
    actor=Depends(allow("operator", "admin")),
):
    """Resource-style batch receipt with idempotency and before/after slots."""
    return _apply(body, actor, request.headers)


@router.get("/refile-reassignments/{batch_id}")
def reassignment_detail(batch_id: int, _actor=Depends(allow())):
    with transaction() as conn:
        return reassignment.get_batch(conn, batch_id)


@router.get("/refile-tickets/by-folio/{folio_witness}")
def ticket_by_folio(folio_witness: str, _actor=Depends(allow())):
    """Look up the frame and signer behind a pasted paper voucher code."""
    with transaction() as conn:
        return reassignment.find_by_folio(conn, folio_witness)


@router.get("/refile-tickets/folio/{folio_witness}")
def ticket_by_folio_alt(folio_witness: str, _actor=Depends(allow())):
    with transaction() as conn:
        return reassignment.find_by_folio(conn, folio_witness)


@router.get("/folio-witnesses/{folio_witness}")
def folio_witness_lookup(folio_witness: str, _actor=Depends(allow())):
    with transaction() as conn:
        return reassignment.find_by_folio(conn, folio_witness)


@router.get("/folios/{folio_witness}")
def folio_lookup_alias(folio_witness: str, _actor=Depends(allow())):
    with transaction() as conn:
        return reassignment.find_by_folio(conn, folio_witness)


@router.get("/refile-tickets")
def list_refile_tickets(
    folio_witness: str | None = Query(default=None),
    folio: str | None = Query(default=None),
    stage: str | None = Query(default=None, pattern="^(proposed|filed|withdrawn)$"),
    sleeve: str | None = Query(default=None),
    frame: int | None = Query(default=None, ge=1, le=72),
    _actor=Depends(allow()),
):
    with transaction() as conn:
        return reassignment.list_tickets(
            conn,
            folio_witness=folio_witness or folio,
            stage=stage,
            sleeve=sleeve,
            frame=frame,
        )
