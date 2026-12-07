"""Curator-only contact proof ingestion and collection inventory."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import contact_proofs

router = APIRouter(tags=["Contact proof index"])


@router.post("/contact-proofs", status_code=201)
def add(body: contact_proofs.Proof, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return contact_proofs.add(conn, body)


@router.get("/accessions/{accession}/contact-proofs")
def lookup(accession: str, _actor=Depends(allow())):
    with transaction() as conn:
        return contact_proofs.samples(conn, accession)
