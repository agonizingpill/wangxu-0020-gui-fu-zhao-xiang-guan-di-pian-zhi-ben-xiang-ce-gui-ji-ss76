"""Propose, withdraw and file independently attested page corrections."""
from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import collection, match_sheets, page_chain


class Proposal(BaseModel):
    sheet: int = Field(gt=0)
    volume: str = Field(pattern=r"^[A-Z0-9-]{3,28}$")
    leaf: int = Field(ge=1, le=200)
    pocket: int = Field(ge=1, le=8)


class Attestation(BaseModel):
    folio_witness: str = Field(pattern=r"^[A-Z0-9-]{4,36}$")


def find(conn, ticket, *, lock=False):
    sql = "SELECT * FROM refile_tickets WHERE id=%s"
    row = conn.execute(sql + (" FOR UPDATE" if lock else ""), (ticket,)).fetchone()
    if row is None:
        raise DomainError(404, "Refile ticket not found")
    return row


def add(conn, body, proposer):
    sheet = match_sheets.find(conn, body.sheet)
    owner = collection.sleeve(conn, sheet["sleeve"], lock=True)
    if not owner["can_rebind"]:
        raise DomainError(409, "Donor accession has no paper rebind permission")
    collection.require_volume(conn, body.volume, owner)
    match_sheets.require_candidate(sheet, body.volume)
    page_chain.check_pocket(conn, body.volume, body.leaf, body.pocket)
    return conn.execute(
        "INSERT INTO refile_tickets(sheet,sleeve,frame,volume,leaf,pocket,proposed_by) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (body.sheet, sheet["sleeve"], sheet["frame"], body.volume, body.leaf, body.pocket, proposer),
    ).fetchone()


def file(conn, ticket, attestation, curator):
    row = find(conn, ticket, lock=True)
    if row["stage"] != "proposed":
        raise DomainError(409, "Only a proposed claim can be filed")
    if row["proposed_by"] == curator:
        raise DomainError(409, "Curator must be independent from the filing proposer")
    collection.sleeve(conn, row["sleeve"], lock=True)
    page_chain.check_pocket(conn, row["volume"], row["leaf"], row["pocket"], lock=True)
    page_chain.require_order(conn, row)
    return conn.execute(
        "UPDATE refile_tickets SET stage='filed',folio_witness=%s,reviewed_by=%s,reviewed_at=now() "
        "WHERE id=%s RETURNING *",
        (attestation.folio_witness, curator, ticket),
    ).fetchone()


def withdraw(conn, ticket, actor):
    row = find(conn, ticket, lock=True)
    if row["stage"] != "proposed" or (actor["role"] != "admin" and actor["username"] != row["proposed_by"]):
        raise DomainError(409, "Only an open ticket can be withdrawn by the original proposer or curator")
    return conn.execute("UPDATE refile_tickets SET stage='withdrawn' WHERE id=%s RETURNING *", (ticket,)).fetchone()


# Batch reassignment (改归) of already filed records is implemented in
# domain.reassignment; re-export it here so filing stays the single entry point
# for refile-ticket operations.
from domain.reassignment import (  # noqa: E402,F401
    ReassignItem,
    ReassignRequest,
    SingleReassignRequest,
    find_by_folio,
    reassign,
    reassign_batch,
)
