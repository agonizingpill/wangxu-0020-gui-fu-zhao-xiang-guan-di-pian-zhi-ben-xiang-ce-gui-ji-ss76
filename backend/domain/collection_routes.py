"""Inspect accession sleeves and physical album maps."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import collection, page_chain

router = APIRouter(tags=["Photo collection"])


@router.post("/accessions", status_code=201)
def register_accession(body: collection.Accession, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return collection.add_accession(conn, body)


@router.get("/sleeves")
def sleeves(_actor=Depends(allow())):
    with transaction() as conn:
        return conn.execute("SELECT * FROM film_sleeves ORDER BY sleeve").fetchall()


@router.post("/sleeves", status_code=201)
def register_sleeve(body: collection.FilmSleeve, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return collection.add_sleeve(conn, body)


@router.get("/volumes")
def volumes(_actor=Depends(allow())):
    with transaction() as conn:
        return collection.volumes(conn)


@router.post("/volumes", status_code=201)
def register(body: collection.Volume, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return collection.add_volume(conn, body)


@router.get("/volumes/{volume}/pages")
def pages(volume: str, _actor=Depends(allow())):
    with transaction() as conn:
        return page_chain.pages(conn, volume)


@router.post("/volumes/{volume}/pages", status_code=201)
def register_pocket(volume: str, body: page_chain.Pocket, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return page_chain.register_pocket(conn, volume, body)
