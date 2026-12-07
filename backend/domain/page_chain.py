"""Preserve the film reel's physical sequence in the paper album."""
from pydantic import BaseModel, Field

from core.errors import DomainError


class Pocket(BaseModel):
    leaf: int = Field(ge=1, le=200)
    pocket: int = Field(ge=1, le=8)
    official_note: str = Field(min_length=3, max_length=160)


def register_pocket(conn, volume, body):
    return conn.execute(
        "INSERT INTO album_pockets(volume,leaf,pocket,official_note) VALUES (%s,%s,%s,%s) RETURNING *",
        (volume, body.leaf, body.pocket, body.official_note),
    ).fetchone()


def pages(conn, volume):
    return conn.execute(
        "SELECT p.*, t.sleeve, t.frame FROM album_pockets p LEFT JOIN refile_tickets t "
        "ON (p.volume,p.leaf,p.pocket)=(t.volume,t.leaf,t.pocket) AND t.stage='filed' "
        "WHERE p.volume=%s ORDER BY p.leaf,p.pocket",
        (volume,),
    ).fetchall()


def check_pocket(conn, volume, leaf, pocket, *, lock=False):
    sql = "SELECT * FROM album_pockets WHERE (volume,leaf,pocket)=(%s,%s,%s)"
    if conn.execute(sql + (" FOR UPDATE" if lock else ""), (volume, leaf, pocket)).fetchone() is None:
        raise DomainError(404, "Physical album pocket is missing")
    occupied = conn.execute(
        "SELECT 1 FROM refile_tickets WHERE (volume,leaf,pocket)=(%s,%s,%s) AND stage='filed'",
        (volume, leaf, pocket),
    ).fetchone()
    if occupied:
        raise DomainError(409, "Physical album pocket is already filed")


def require_order(conn, row):
    filed = conn.execute(
        "SELECT frame,volume,leaf,pocket FROM refile_tickets WHERE sleeve=%s AND stage='filed' ORDER BY frame",
        (row["sleeve"],),
    ).fetchall()
    current_slot = (row["leaf"], row["pocket"])
    for existing in filed:
        if existing["volume"] != row["volume"]:
            raise DomainError(409, "Frames from this physical film sleeve are already bound to another album")
        existing_slot = (existing["leaf"], existing["pocket"])
        if (existing["frame"] < row["frame"]) != (existing_slot < current_slot):
            raise DomainError(409, "Film frame order contradicts the physical page chain")
