"""Book album pocket corrections with separate operator and curator roles."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import filing

router = APIRouter(prefix="/refile-tickets", tags=["Paper refile tickets"])


@router.post("", status_code=201)
def propose(body: filing.Proposal, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return filing.add(conn, body, actor["username"])


@router.post("/{ticket}/file")
def sign(ticket: int, body: filing.Attestation, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return filing.file(conn, ticket, body, actor["username"])


@router.post("/{ticket}/withdraw")
def withdraw(ticket: int, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return filing.withdraw(conn, ticket, actor)


@router.get("/{ticket}")
def detail(ticket: int, _actor=Depends(allow())):
    with transaction() as conn:
        return filing.find(conn, ticket)
