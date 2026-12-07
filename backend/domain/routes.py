"""Compose the inquiry and paper-collection workflow routes."""
from fastapi import APIRouter

from domain import (
    collection_routes,
    filing_routes,
    match_routes,
    negative_routes,
    proof_routes,
    reassignment_routes,
)

router = APIRouter()
for group in (
    collection_routes,
    negative_routes,
    proof_routes,
    match_routes,
    filing_routes,
    reassignment_routes,
):
    router.include_router(group.router)
