"""Execute the contact-proof match in the worker."""
from core.errors import DomainError
from domain import match_sheets


def run(conn, kind, payload):
    if kind == "match_negative":
        return match_sheets.run(conn, payload["sleeve"], payload["frame"])
    raise DomainError(422, "Unknown photo collection task")
