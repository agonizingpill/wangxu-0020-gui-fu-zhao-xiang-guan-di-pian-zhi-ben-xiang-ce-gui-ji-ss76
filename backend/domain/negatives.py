"""Record scan descriptors attached to the physical sleeve ordinal."""
from typing import Annotated

from pydantic import BaseModel, Field

from core.errors import DomainError
from domain import collection

Score = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
DESCRIPTORS = ("midpoint", "spread", "horizon", "border")


class Descriptors(BaseModel):
    midpoint: Score
    spread: Score
    horizon: Score
    border: Score


class Negative(Descriptors):
    frame: int = Field(ge=1, le=72)
    capture_ref: str = Field(pattern=r"^[A-Z0-9-]{3,36}$")


def traits(row):
    return [row[name] for name in DESCRIPTORS]


def find(conn, sleeve, frame):
    row = conn.execute("SELECT * FROM negatives WHERE sleeve=%s AND frame=%s", (sleeve, frame)).fetchone()
    if row is None:
        raise DomainError(404, "Negative frame not registered")
    return row


def insert(conn, identifier, body):
    container = collection.sleeve(conn, identifier, lock=True)
    if body.frame > container["max_frames"]:
        raise DomainError(409, "Frame exceeds the registered sleeve length")
    return conn.execute(
        "INSERT INTO negatives(sleeve,frame,capture_ref,midpoint,spread,horizon,border) "
        "VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (identifier, body.frame, body.capture_ref, body.midpoint, body.spread, body.horizon, body.border),
    ).fetchone()
