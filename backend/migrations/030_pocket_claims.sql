CREATE TABLE refile_tickets (
    id bigint PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    sheet bigint NOT NULL REFERENCES match_sheets(id),
    sleeve text NOT NULL,
    frame integer NOT NULL,
    volume text NOT NULL,
    leaf integer NOT NULL,
    pocket integer NOT NULL,
    proposed_by text NOT NULL,
    folio_witness text,
    reviewed_by text,
    stage text NOT NULL DEFAULT 'proposed' CHECK (stage IN ('proposed','filed','withdrawn')),
    reviewed_at timestamptz,
    FOREIGN KEY(sleeve,frame) REFERENCES negatives(sleeve,frame),
    FOREIGN KEY(volume,leaf,pocket) REFERENCES album_pockets(volume,leaf,pocket),
    CHECK (reviewed_by IS NULL OR proposed_by <> reviewed_by)
);

CREATE UNIQUE INDEX one_active_ticket_per_negative ON refile_tickets(sleeve,frame)
WHERE stage IN ('proposed','filed');

CREATE UNIQUE INDEX one_filed_ticket_per_pocket ON refile_tickets(volume,leaf,pocket)
WHERE stage='filed';
