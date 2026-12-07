CREATE TABLE photo_accessions (
    accession text PRIMARY KEY,
    donor_batch text NOT NULL,
    can_rebind boolean NOT NULL
);

CREATE TABLE film_sleeves (
    sleeve text PRIMARY KEY,
    accession text NOT NULL REFERENCES photo_accessions(accession),
    max_frames integer NOT NULL CHECK (max_frames BETWEEN 1 AND 72)
);

CREATE TABLE album_volumes (
    volume text PRIMARY KEY,
    accession text NOT NULL REFERENCES photo_accessions(accession),
    spine_label text NOT NULL
);

CREATE TABLE album_pockets (
    volume text NOT NULL REFERENCES album_volumes(volume),
    leaf integer NOT NULL CHECK (leaf BETWEEN 1 AND 200),
    pocket integer NOT NULL CHECK (pocket BETWEEN 1 AND 8),
    official_note text NOT NULL,
    PRIMARY KEY(volume,leaf,pocket)
);
