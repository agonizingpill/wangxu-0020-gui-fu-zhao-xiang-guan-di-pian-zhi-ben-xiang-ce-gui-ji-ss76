"""Index verified contact prints used as physical album references."""
from pydantic import Field

from domain.negatives import Descriptors


class Proof(Descriptors):
    proof: str = Field(pattern=r"^[A-Z0-9-]{3,36}$")
    volume: str = Field(pattern=r"^[A-Z0-9-]{3,28}$")


def add(conn, item):
    return conn.execute(
        "INSERT INTO known_contact_proofs(proof,volume,midpoint,spread,horizon,border) "
        "VALUES(%s,%s,%s,%s,%s,%s) RETURNING *",
        (item.proof, item.volume, item.midpoint, item.spread, item.horizon, item.border),
    ).fetchone()


def samples(conn, accession):
    return conn.execute(
        "SELECT p.* FROM known_contact_proofs p JOIN album_volumes v USING(volume) "
        "WHERE v.accession=%s ORDER BY p.proof",
        (accession,),
    ).fetchall()
