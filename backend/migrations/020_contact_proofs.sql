CREATE TABLE known_contact_proofs (
    proof text PRIMARY KEY,
    volume text NOT NULL REFERENCES album_volumes(volume),
    midpoint real NOT NULL CHECK (midpoint BETWEEN 0 AND 100),
    spread real NOT NULL CHECK (spread BETWEEN 0 AND 100),
    horizon real NOT NULL CHECK (horizon BETWEEN 0 AND 100),
    border real NOT NULL CHECK (border BETWEEN 0 AND 100)
);

CREATE TABLE negatives (
    sleeve text NOT NULL REFERENCES film_sleeves(sleeve),
    frame integer NOT NULL CHECK (frame BETWEEN 1 AND 72),
    capture_ref text UNIQUE NOT NULL,
    midpoint real NOT NULL CHECK (midpoint BETWEEN 0 AND 100),
    spread real NOT NULL CHECK (spread BETWEEN 0 AND 100),
    horizon real NOT NULL CHECK (horizon BETWEEN 0 AND 100),
    border real NOT NULL CHECK (border BETWEEN 0 AND 100),
    PRIMARY KEY(sleeve,frame)
);

CREATE TABLE match_sheets (
    id bigint PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    sleeve text NOT NULL,
    frame integer NOT NULL,
    sample_count integer NOT NULL CHECK (sample_count >= 8),
    evidence jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY(sleeve,frame) REFERENCES negatives(sleeve,frame)
);
