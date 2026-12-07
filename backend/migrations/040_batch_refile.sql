-- Batch reassignment (改归) of already attested refile tickets.
--
-- A reassignment moves one or more stage='filed' records from the album they
-- were originally signed into to the album named by the curator.  The original
-- refile_tickets rows (and their folio_witness / reviewed_by attestation) are
-- updated in place, while this ledger keeps one immutable receipt per batch so
-- that retries replay the original result instead of claiming pockets again.

CREATE TABLE refile_reassignments (
    id bigint PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    idempotency_key text NOT NULL UNIQUE,
    request_fingerprint text NOT NULL UNIQUE,
    target_volume text NOT NULL REFERENCES album_volumes(volume),
    actor text NOT NULL,
    status text NOT NULL DEFAULT 'applied' CHECK (status IN ('applied')),
    snapshot jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE refile_reassignment_items (
    id bigint PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    batch_id bigint NOT NULL REFERENCES refile_reassignments(id) ON DELETE CASCADE,
    position integer NOT NULL,
    ticket_id bigint NOT NULL REFERENCES refile_tickets(id),
    sleeve text NOT NULL,
    frame integer NOT NULL,
    folio_witness text,
    reviewed_by text,
    from_volume text NOT NULL,
    from_leaf integer NOT NULL,
    from_pocket integer NOT NULL,
    to_volume text NOT NULL,
    to_leaf integer NOT NULL,
    to_pocket integer NOT NULL,
    UNIQUE (batch_id, position)
);

-- The paper voucher code stays the durable lookup key for frame and signer.
CREATE INDEX refile_tickets_folio_witness_idx ON refile_tickets(folio_witness);
CREATE INDEX refile_reassignment_items_ticket_idx ON refile_reassignment_items(ticket_id);
