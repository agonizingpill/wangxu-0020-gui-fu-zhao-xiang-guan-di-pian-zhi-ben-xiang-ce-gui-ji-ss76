"""Film sleeve accession identity and the archive's paper albums."""
from pydantic import BaseModel, Field

from core.errors import DomainError


class Accession(BaseModel):
    accession: str = Field(pattern=r"^[A-Z0-9-]{3,28}$")
    donor_batch: str = Field(min_length=3, max_length=130)
    can_rebind: bool


class FilmSleeve(BaseModel):
    sleeve: str = Field(pattern=r"^[A-Z0-9-]{3,28}$")
    accession: str = Field(pattern=r"^[A-Z0-9-]{3,28}$")
    max_frames: int = Field(ge=1, le=72)


class Volume(BaseModel):
    volume: str = Field(pattern=r"^[A-Z0-9-]{3,28}$")
    accession: str = Field(pattern=r"^[A-Z0-9-]{3,28}$")
    spine_label: str = Field(min_length=3, max_length=130)


def sleeve(conn, identifier, *, lock=False):
    request = (
        "SELECT s.*, a.can_rebind FROM film_sleeves s JOIN photo_accessions a USING(accession) WHERE s.sleeve=%s"
        + (" FOR UPDATE OF s" if lock else "")
    )
    row = conn.execute(request, (identifier,)).fetchone()
    if row is None:
        raise DomainError(404, "Film sleeve not found")
    return row


def volumes(conn):
    return conn.execute("SELECT * FROM album_volumes ORDER BY volume").fetchall()


def add_accession(conn, body):
    return conn.execute(
        "INSERT INTO photo_accessions(accession,donor_batch,can_rebind) VALUES (%s,%s,%s) RETURNING *",
        (body.accession, body.donor_batch, body.can_rebind),
    ).fetchone()


def add_sleeve(conn, body):
    return conn.execute(
        "INSERT INTO film_sleeves(sleeve,accession,max_frames) VALUES (%s,%s,%s) RETURNING *",
        (body.sleeve, body.accession, body.max_frames),
    ).fetchone()


def add_volume(conn, body):
    return conn.execute(
        "INSERT INTO album_volumes(volume,accession,spine_label) VALUES (%s,%s,%s) RETURNING *",
        (body.volume, body.accession, body.spine_label),
    ).fetchone()


def require_volume(conn, code, owner):
    album = conn.execute("SELECT * FROM album_volumes WHERE volume=%s", (code,)).fetchone()
    if album is None:
        raise DomainError(404, "Paper album not found")
    if album["accession"] != owner["accession"]:
        raise DomainError(409, "Paper album belongs to a different donor accession")
    return album
