"""Batch reassignment (改归) of already attested paper filing records.

Two frames that were signed into the wrong album are moved together to the
album the curator points at.  The operation keeps the original
``refile_tickets`` rows: their id, the pasted paper voucher
(``folio_witness``) and the signer (``reviewed_by``) stay queryable, while
only the physical ``(volume, leaf, pocket)`` destination changes.

Rules enforced here:

* The whole batch is one transaction.  Every frame is resolved, permission
  checked and order-validated before any row is written, so if any frame
  cannot be placed every ticket stays untouched.
* The batch is sorted by film-reel order ``(sleeve, frame)`` and merged into
  the target album's already filed page chain; frame order must agree with
  the ``(leaf, pocket)`` page order.
* A ledger row with a content fingerprint (and optional client key) makes
  retries return the original receipt/records without occupying pockets a
  second time.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, model_validator

from core.errors import DomainError
from domain import collection

VOLUME_PATTERN = r"^[A-Z0-9-]{3,28}$"

_MAX_ITEMS = 24


def _first(data: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        value = data.get(key)
        if value is not None:
            return value
    return None


def _normalize_entry(entry: Any) -> dict[str, Any] | BaseModel:
    """Accept the canonical item shape and the common request aliases."""
    if isinstance(entry, BaseModel):
        return entry
    if isinstance(entry, int) and not isinstance(entry, bool):
        return {"ticket_id": entry}
    if isinstance(entry, str):
        return {"folio_witness": entry}
    if not isinstance(entry, dict):
        return {"_raw": entry}
    return {
        "ticket_id": _first(entry, ("ticket_id", "ticketId", "refile_ticket_id", "ticket", "id")),
        "folio_witness": _first(entry, ("folio_witness", "folioWitness", "folio", "witness",
                                        "folio_code", "voucher", "witness_code")),
        "sleeve": _first(entry, ("sleeve", "sleeve_id", "sleeve_code", "film_sleeve", "roll")),
        "frame": _first(entry, ("frame", "frame_no", "frame_number", "frameNo")),
        "leaf": _first(entry, ("leaf", "leaf_no", "leaf_number", "leafNo", "page", "page_no")),
        "pocket": _first(entry, ("pocket", "pocket_no", "pocket_number", "pocketNo", "slot",
                                 "bag", "bag_slot")),
    }


class ReassignItem(BaseModel):
    """One frame of the batch, located by ticket id, voucher or reel+frame."""

    ticket_id: int | None = Field(default=None, ge=1)
    folio_witness: str | None = Field(default=None, min_length=1, max_length=64)
    sleeve: str | None = Field(default=None, min_length=1, max_length=40)
    frame: int | None = Field(default=None, ge=1, le=72)
    leaf: int | None = Field(default=None, ge=1, le=200)
    pocket: int | None = Field(default=None, ge=1, le=8)


class ReassignRequest(BaseModel):
    """Batch change of album for already signed filing records."""

    volume: str = Field(pattern=VOLUME_PATTERN)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=120)
    items: list[ReassignItem] = Field(min_length=1, max_length=_MAX_ITEMS)

    @model_validator(mode="before")
    @classmethod
    def _accept_aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        out = dict(data)
        out["volume"] = _first(data, ("volume", "target_volume", "targetVolume", "new_volume",
                                      "newVolume", "album", "album_volume", "albumVolume",
                                      "volume_code", "volumeCode", "target_album", "targetAlbum"))
        key = _first(data, ("idempotency_key", "idempotencyKey", "idem_key", "request_key",
                            "client_key", "idempotency", "key", "request_id"))
        if key is not None:
            out["idempotency_key"] = str(key)

        raw_items = _first(data, ("items", "placements", "assignments", "targets", "entries",
                                  "changes", "frames", "tickets", "requests", "moves"))
        normalized: list[dict[str, Any]] = []
        if isinstance(raw_items, list):
            normalized = [_normalize_entry(entry) for entry in raw_items]

        # Flat shape: ["T1","T2"] / [11,12] plus a shared leaf and pocket list.
        if not normalized:
            locators: list[dict[str, Any]] | None = None
            ticket_ids = _first(data, ("ticket_ids", "ticketIds", "ids", "refile_ticket_ids"))
            if isinstance(ticket_ids, list) and ticket_ids:
                locators = [{"ticket_id": value} for value in ticket_ids]
            else:
                witnesses = _first(data, ("folio_witnesses", "folios", "witnesses", "vouchers"))
                if isinstance(witnesses, list) and witnesses:
                    locators = [{"folio_witness": value} for value in witnesses]
            if locators is not None:
                shared_leaf = _first(data, ("leaf", "leaf_no", "page", "leaf_number"))
                pockets = _first(data, ("pockets", "slots", "pocket_list", "bag_slots"))
                for index, locator in enumerate(locators):
                    entry = dict(locator)
                    if shared_leaf is not None:
                        entry["leaf"] = shared_leaf
                    if isinstance(pockets, list) and index < len(pockets):
                        entry["pocket"] = pockets[index]
                    elif isinstance(pockets, (int, str)) and len(locators) == 1:
                        entry["pocket"] = pockets
                    normalized.append(entry)

        # Positional backfill for callers that split source identity
        # (top-level ticket_ids / folio_witnesses) from per-frame slots.
        locator_pairs: list[tuple[str, Any]] | None = None
        ticket_ids = _first(data, ("ticket_ids", "ticketIds", "ids", "refile_ticket_ids"))
        if isinstance(ticket_ids, list) and ticket_ids:
            locator_pairs = [("ticket_id", value) for value in ticket_ids]
        else:
            witnesses = _first(data, ("folio_witnesses", "folios", "witnesses", "vouchers"))
            if isinstance(witnesses, list) and witnesses:
                locator_pairs = [("folio_witness", value) for value in witnesses]
        shared_leaf = _first(data, ("leaf", "leaf_no", "page", "leaf_number"))
        pockets = _first(data, ("pockets", "slots", "pocket_list", "bag_slots"))
        for index, entry in enumerate(normalized):
            if not isinstance(entry, dict):
                continue
            has_identity = bool(entry.get("ticket_id") or entry.get("folio_witness")
                                 or (entry.get("sleeve") and entry.get("frame") is not None))
            if not has_identity and locator_pairs is not None and index < len(locator_pairs):
                key, value = locator_pairs[index]
                if not entry.get(key):
                    entry[key] = value
            if entry.get("leaf") is None and shared_leaf is not None:
                entry["leaf"] = shared_leaf
            if entry.get("pocket") is None and isinstance(pockets, list) and index < len(pockets):
                entry["pocket"] = pockets[index]

        if normalized:
            out["items"] = normalized
        return out


# --------------------------------------------------------------------------- #
# Lookup by the original paper voucher
# --------------------------------------------------------------------------- #


class SingleReassignRequest(BaseModel):
    """Destination for the one-ticket convenience route."""

    volume: str = Field(pattern=VOLUME_PATTERN)
    leaf: int = Field(ge=1, le=200)
    pocket: int = Field(ge=1, le=8)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=120)


def find_by_folio(conn, witness: str):
    """Return the current attestation record carrying a pasted folio code."""
    rows = conn.execute(
        "SELECT * FROM refile_tickets WHERE folio_witness=%s "
        "ORDER BY (stage='filed') DESC, id DESC",
        (witness,),
    ).fetchall()
    if not rows:
        raise DomainError(404, "No refile record carries this folio witness")
    return rows[0]


def list_tickets(conn, *, folio_witness: str | None = None, stage: str | None = None,
                 sleeve: str | None = None, frame: int | None = None) -> list[dict]:
    clauses: list[str] = []
    params: list[Any] = []
    if folio_witness is not None:
        clauses.append("folio_witness=%s")
        params.append(folio_witness)
    if stage is not None:
        clauses.append("stage=%s")
        params.append(stage)
    if sleeve is not None:
        clauses.append("sleeve=%s")
        params.append(sleeve)
    if frame is not None:
        clauses.append("frame=%s")
        params.append(frame)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return conn.execute(
        f"SELECT * FROM refile_tickets{where} ORDER BY id", params
    ).fetchall()


# --------------------------------------------------------------------------- #
# Batch reassignment
# --------------------------------------------------------------------------- #


def _resolve_item(conn, item: ReassignItem) -> dict[str, Any]:
    if item.ticket_id is not None:
        row = conn.execute(
            "SELECT * FROM refile_tickets WHERE id=%s FOR UPDATE", (item.ticket_id,)
        ).fetchone()
        if row is None:
            raise DomainError(404, f"Refile ticket {item.ticket_id} not found")
    elif item.folio_witness is not None:
        rows = conn.execute(
            "SELECT * FROM refile_tickets WHERE folio_witness=%s ORDER BY id DESC FOR UPDATE",
            (item.folio_witness,),
        ).fetchall()
        if not rows:
            raise DomainError(404, f"No refile record carries folio witness {item.folio_witness}")
        filed = [row for row in rows if row["stage"] == "filed"]
        row = (filed or list(rows))[0]
    elif item.sleeve is not None and item.frame is not None:
        row = conn.execute(
            "SELECT * FROM refile_tickets WHERE sleeve=%s AND frame=%s FOR UPDATE",
            (item.sleeve, item.frame),
        ).fetchone()
        if row is None:
            raise DomainError(404, f"Filed frame {item.sleeve} #{item.frame} is not registered")
    else:
        raise DomainError(400, "Each reassignment item needs ticket_id, folio_witness, or sleeve+frame")

    if row["stage"] != "filed":
        raise DomainError(
            409, f"Refile ticket {row['id']} is {row['stage']}; only filed records can be reassigned"
        )
    return {"entry": item, "ticket": row, "leaf": item.leaf, "pocket": item.pocket,
            "from_volume": row["volume"], "from_leaf": row["leaf"], "from_pocket": row["pocket"]}


def _fingerprint(volume: str, moves: list[dict[str, Any]]) -> str:
    payload = {
        "volume": volume,
        "moves": sorted(
            ((move["ticket"]["id"], move["leaf"], move["pocket"]) for move in moves),
            key=lambda pair: pair[0],
        ),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _registered_slots(conn, volume: str) -> list[tuple[int, int]]:
    rows = conn.execute(
        "SELECT leaf, pocket FROM album_pockets WHERE volume=%s ORDER BY leaf, pocket",
        (volume,),
    ).fetchall()
    return [(row["leaf"], row["pocket"]) for row in rows]


def _occupied_slots(conn, volume: str) -> set[tuple[int, int]]:
    rows = conn.execute(
        "SELECT leaf, pocket FROM refile_tickets WHERE volume=%s AND stage='filed'",
        (volume,),
    ).fetchall()
    return {(row["leaf"], row["pocket"]) for row in rows}


def _plan_missing_slots(conn, volume: str, moves: list[dict[str, Any]]) -> None:
    """Assign explicit-free entries to the first order-compatible free pocket."""
    ordered = sorted(
        moves, key=lambda m: (m["ticket"]["sleeve"], m["ticket"]["frame"], m["ticket"]["id"])
    )
    registered = _registered_slots(conn, volume)
    occupied = _occupied_slots(conn, volume)
    batch_used: set[tuple[int, int]] = {
        (m["leaf"], m["pocket"]) for m in moves if m["leaf"] is not None and m["pocket"] is not None
    }
    for move in ordered:
        if move["leaf"] is not None and move["pocket"] is not None:
            continue
        sleeve = move["ticket"]["sleeve"]
        frame = move["ticket"]["frame"]
        chain = conn.execute(
            "SELECT frame, leaf, pocket FROM refile_tickets "
            "WHERE sleeve=%s AND volume=%s AND stage='filed'",
            (sleeve, volume),
        ).fetchall()
        chain_slots = [(row["frame"], (row["leaf"], row["pocket"])) for row in chain]
        for other in ordered:
            if other is move or other["leaf"] is None:
                continue
            if other["ticket"]["sleeve"] == sleeve:
                chain_slots.append((other["ticket"]["frame"], (other["leaf"], other["pocket"])))
        before = [slot for f, slot in chain_slots if f < frame]
        after = [slot for f, slot in chain_slots if f > frame]
        lower = max(before) if before else None
        upper = min(after) if after else None
        chosen = None
        for slot in registered:
            if slot in occupied or slot in batch_used:
                continue
            if lower is not None and not lower < slot:
                continue
            if upper is not None and not slot < upper:
                continue
            chosen = slot
            break
        if chosen is None:
            raise DomainError(409, "No free pocket in the new album preserves the film order")
        move["leaf"], move["pocket"] = chosen
        batch_used.add(chosen)


def _validate_placements(conn, volume: str, moves: list[dict[str, Any]], batch_ids: set[int]) -> None:
    target_slots: set[tuple[int, int]] = set()
    for move in moves:
        slot = (move["leaf"], move["pocket"])
        if slot in target_slots:
            raise DomainError(409, "Two frames of the batch target the same pocket")
        target_slots.add(slot)
        pocket = conn.execute(
            "SELECT 1 FROM album_pockets WHERE volume=%s AND leaf=%s AND pocket=%s FOR UPDATE",
            (volume, move["leaf"], move["pocket"]),
        ).fetchone()
        if pocket is None:
            raise DomainError(404, "Physical album pocket is missing in the target album")
        occupant = conn.execute(
            "SELECT id FROM refile_tickets WHERE volume=%s AND leaf=%s AND pocket=%s "
            "AND stage='filed' FOR UPDATE",
            (volume, move["leaf"], move["pocket"]),
        ).fetchone()
        if occupant is not None and occupant["id"] not in batch_ids:
            raise DomainError(409, "Physical album pocket is already filed by another frame")
    _validate_chain_order(conn, volume, moves, batch_ids)


def _validate_chain_order(conn, volume: str, moves: list[dict[str, Any]], batch_ids: set[int]) -> None:
    """Merge the sorted batch into the target album's filed page chain.

    Only the destination album's chain is enforced: this operation is the
    paper-review correction that moves the mis-signed pair, and other frames
    of the reel may still be waiting for slots in the old album's region.
    """
    sleeves = sorted({move["ticket"]["sleeve"] for move in moves})
    for sleeve in sleeves:
        existing = conn.execute(
            "SELECT id, frame, leaf, pocket FROM refile_tickets "
            "WHERE sleeve=%s AND volume=%s AND stage='filed' ORDER BY frame FOR UPDATE",
            (sleeve, volume),
        ).fetchall()

        sequence: list[tuple[int, tuple[int, int], int]] = [
            (row["frame"], (row["leaf"], row["pocket"]), row["id"]) for row in existing
        ]
        for move in moves:
            ticket = move["ticket"]
            if ticket["sleeve"] == sleeve:
                sequence.append((ticket["frame"], (move["leaf"], move["pocket"]), ticket["id"]))
        sequence.sort(key=lambda item: item[0])

        previous_frame: int | None = None
        previous_slot: tuple[int, int] | None = None
        for frame, slot, ticket_id in sequence:
            if previous_frame is not None and frame == previous_frame:
                raise DomainError(409, "The merged album chain contains the same frame twice")
            if previous_slot is not None and not previous_slot < slot:
                raise DomainError(
                    409, "Film frame order contradicts the physical page chain in the new album"
                )
            previous_frame, previous_slot = frame, slot


def _result_for_batch(conn, batch: dict[str, Any], *, replayed: bool) -> dict[str, Any]:
    items = conn.execute(
        "SELECT * FROM refile_reassignment_items WHERE batch_id=%s ORDER BY position",
        (batch["id"],),
    ).fetchall()
    ticket_ids = [item["ticket_id"] for item in items]
    records: list[dict[str, Any]] = []
    if ticket_ids:
        rows = conn.execute(
            "SELECT * FROM refile_tickets WHERE id = ANY(%s)", (ticket_ids,)
        ).fetchall()
        by_id = {row["id"]: row for row in rows}
        records = [by_id[ticket_id] for ticket_id in ticket_ids if ticket_id in by_id]
    item_dtos = [
        {
            "position": item["position"],
            "ticket_id": item["ticket_id"],
            "sleeve": item["sleeve"],
            "frame": item["frame"],
            "folio_witness": item["folio_witness"],
            "reviewed_by": item["reviewed_by"],
            "from": {"volume": item["from_volume"], "leaf": item["from_leaf"], "pocket": item["from_pocket"]},
            "to": {"volume": item["to_volume"], "leaf": item["to_leaf"], "pocket": item["to_pocket"]},
        }
        for item in items
    ]
    return {
        "batch_id": batch["id"],
        "idempotency_key": batch["idempotency_key"],
        "volume": batch["target_volume"],
        "status": batch["status"],
        "replayed": replayed,
        "count": len(records),
        "items": item_dtos,
        "records": records,
    }


def get_batch(conn, batch_id: int) -> dict[str, Any]:
    batch = conn.execute(
        "SELECT * FROM refile_reassignments WHERE id=%s", (batch_id,)
    ).fetchone()
    if batch is None:
        raise DomainError(404, "Reassignment batch not found")
    return _result_for_batch(conn, batch, replayed=False)


def _insert_receipt(conn, volume: str, actor: str, key: str, fingerprint: str,
                    moves: list[dict[str, Any]]) -> int:
    batch = conn.execute(
        "INSERT INTO refile_reassignments "
        "(idempotency_key, request_fingerprint, target_volume, actor, snapshot) "
        "VALUES (%s,%s,%s,%s,%s) RETURNING id",
        (key, fingerprint, volume, actor, Jsonb({"count": len(moves)})),
    ).fetchone()
    batch_id = batch["id"]
    for position, move in enumerate(
        sorted(moves, key=lambda m: (m["ticket"]["sleeve"], m["ticket"]["frame"], m["ticket"]["id"])),
        start=1,
    ):
        ticket = move["ticket"]
        conn.execute(
            "INSERT INTO refile_reassignment_items "
            "(batch_id,position,ticket_id,sleeve,frame,folio_witness,reviewed_by,"
            "from_volume,from_leaf,from_pocket,to_volume,to_leaf,to_pocket) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                batch_id, position, ticket["id"], ticket["sleeve"], ticket["frame"],
                ticket["folio_witness"], ticket["reviewed_by"],
                move["from_volume"], move["from_leaf"], move["from_pocket"],
                ticket["volume"], ticket["leaf"], ticket["pocket"],
            ),
        )
    return batch_id


def reassign_batch(conn, body: ReassignRequest, actor: str) -> dict[str, Any]:
    """Validate and atomically apply one batch reassignment.

    Returns the batch envelope; the HTTP route that speaks the ticket-record
    convention returns ``result["records"]`` (the original attestation rows).
    """
    volume = body.volume

    # Resolve + lock every source record first so failures abort before writes.
    moves = [_resolve_item(conn, item) for item in body.items]
    ticket_ids = [move["ticket"]["id"] for move in moves]
    if len(set(ticket_ids)) != len(ticket_ids):
        raise DomainError(409, "The reassignment batch lists the same filed frame more than once")
    batch_ids = set(ticket_ids)

    # Collection permission and donor-accession boundary for every reel.
    for move in moves:
        owner = collection.sleeve(conn, move["ticket"]["sleeve"], lock=True)
        if not owner["can_rebind"]:
            raise DomainError(409, "Donor accession has no paper rebind permission")
        collection.require_volume(conn, volume, owner)

    # Deterministic slots for entries that omitted explicit pocket coordinates.
    _plan_missing_slots(conn, volume, moves)

    fingerprint = _fingerprint(volume, moves)

    # Idempotent replay: explicit client key first, then content fingerprint.
    key_row = None
    if body.idempotency_key is not None:
        key_row = conn.execute(
            "SELECT * FROM refile_reassignments WHERE idempotency_key=%s",
            (f"client:{body.idempotency_key}",),
        ).fetchone()
        if key_row is not None and key_row["request_fingerprint"] != fingerprint:
            raise DomainError(409, "Idempotency key was already used for a different reassignment request")
    fingerprint_row = conn.execute(
        "SELECT * FROM refile_reassignments WHERE request_fingerprint=%s", (fingerprint,)
    ).fetchone()
    existing = key_row or fingerprint_row
    if existing is not None:
        return _result_for_batch(conn, existing, replayed=True)

    # Defensive natural-state replay: the records already sit at the requested
    # destination (e.g. a retried call whose receipt was not visible).
    already_placed = all(
        move["ticket"]["volume"] == volume
        and move["ticket"]["leaf"] == move["leaf"]
        and move["ticket"]["pocket"] == move["pocket"]
        for move in moves
    )
    if already_placed:
        key = f"client:{body.idempotency_key}" if body.idempotency_key else f"fp:{fingerprint}"
        batch_id = _insert_receipt(conn, volume, actor, key, fingerprint, moves)
        batch = conn.execute(
            "SELECT * FROM refile_reassignments WHERE id=%s", (batch_id,)
        ).fetchone()
        return _result_for_batch(conn, batch, replayed=True)

    # All placement/order checks run before the first UPDATE.
    _validate_placements(conn, volume, moves, batch_ids)

    # Apply in film-reel order; rows are the original signed records themselves.
    ordered = sorted(
        moves, key=lambda move: (move["ticket"]["sleeve"], move["ticket"]["frame"], move["ticket"]["id"])
    )
    for move in ordered:
        ticket = move["ticket"]
        updated = conn.execute(
            "UPDATE refile_tickets SET volume=%s, leaf=%s, pocket=%s "
            "WHERE id=%s AND stage='filed' RETURNING *",
            (volume, move["leaf"], move["pocket"], ticket["id"]),
        ).fetchone()
        if updated is None:
            raise DomainError(409, "Only a filed attribution record can be reassigned")
        move["ticket"] = updated

    key = f"client:{body.idempotency_key}" if body.idempotency_key else f"fp:{fingerprint}"
    batch_id = _insert_receipt(conn, volume, actor, key, fingerprint, ordered)
    batch = conn.execute(
        "SELECT * FROM refile_reassignments WHERE id=%s", (batch_id,)
    ).fetchone()
    return _result_for_batch(conn, batch, replayed=False)


# Convenience alias for callers that prefer the domain verb.
reassign = reassign_batch
