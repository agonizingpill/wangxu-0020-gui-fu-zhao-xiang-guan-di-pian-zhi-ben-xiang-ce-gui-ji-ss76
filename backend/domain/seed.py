"""Small synthetic studio accessions and contact proof measurements."""


def seed(conn):
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO photo_accessions(accession,donor_batch,can_rebind) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
            [("ACC-HUAI", "Huai Road studio lot 14", True), ("ACC-LOAN", "Temporary studio loan", False)],
        )
        cursor.executemany(
            "INSERT INTO film_sleeves(sleeve,accession,max_frames) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
            [("FILM-14A", "ACC-HUAI", 36), ("FILM-14B", "ACC-HUAI", 36), ("FILM-LOAN", "ACC-LOAN", 24)],
        )
        volumes = [("VOL-STREET", "ACC-HUAI", "Street album"), ("VOL-INTERIOR", "ACC-HUAI", "Interior album"),
                   ("VOL-LOAN-A", "ACC-LOAN", "Loan album A"), ("VOL-LOAN-B", "ACC-LOAN", "Loan album B")]
        cursor.executemany(
            "INSERT INTO album_volumes(volume,accession,spine_label) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
            volumes,
        )
        cursor.executemany(
            "INSERT INTO album_pockets(volume,leaf,pocket,official_note) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            [(vol, leaf, i, f"Cloth leaf {leaf}, sleeve pocket {i}") for vol, _, _ in volumes for leaf in (5, 6) for i in (1, 2, 3)],
        )
        proofs = []
        for volume, start, typ in [("VOL-STREET", 50, "S"), ("VOL-INTERIOR", 23, "I"),
                                   ("VOL-LOAN-A", 50, "LA"), ("VOL-LOAN-B", 23, "LB")]:
            for i in range(9):
                proofs.append((f"PROOF-{typ}-{i:02}", volume, start + i, start + i * .7,
                               100 - start + (i % 4) * 2, start + (i % 3) - 1))
        cursor.executemany(
            "INSERT INTO known_contact_proofs(proof,volume,midpoint,spread,horizon,border) "
            "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            proofs,
        )
        cursor.executemany(
            "INSERT INTO negatives(sleeve,frame,capture_ref,midpoint,spread,horizon,border) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
            [
                ("FILM-14A", 8, "SCAN-STREET-008", 53, 52.1, 56, 49),
                ("FILM-14A", 9, "SCAN-STREET-009", 54, 52.8, 50, 50),
                ("FILM-14B", 1, "SCAN-STREET-019", 55, 53.5, 52, 51),
                ("FILM-14B", 2, "SCAN-NOISE-020", 0, 100, 0, 100),
                ("FILM-LOAN", 1, "SCAN-TEMP-001", 54, 52.8, 50, 50),
            ],
        )
