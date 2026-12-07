"""Generate immutable donor-scoped contact proof comparisons."""
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain import collection, contact_proofs, negatives, projection


def run(conn, sleeve, frame):
    owner = collection.sleeve(conn, sleeve)
    negative = negatives.find(conn, sleeve, frame)
    indexed = contact_proofs.samples(conn, owner["accession"])
    evidence = projection.neighbors(negative, indexed)
    return conn.execute(
        "INSERT INTO match_sheets(sleeve,frame,sample_count,evidence) VALUES (%s,%s,%s,%s) "
        "RETURNING id,sleeve,frame,sample_count,evidence",
        (sleeve, frame, len(indexed), Jsonb(evidence)),
    ).fetchone()


def find(conn, sheet):
    result = conn.execute("SELECT * FROM match_sheets WHERE id=%s", (sheet,)).fetchone()
    if result is None:
        raise DomainError(404, "Match sheet not found")
    return result


def require_candidate(sheet, volume):
    if not any(row["volume"] == volume and row["eligible"] for row in sheet["evidence"]["ranked"]):
        raise DomainError(409, "Album does not meet the contact-proof distance and residual limits")
