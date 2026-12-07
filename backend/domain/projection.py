"""Fit two principal axes on known proofs and rank the nearest reference per album."""
from collections import Counter
from hashlib import sha256
import json

import numpy as np
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

from core.errors import DomainError
from domain.negatives import traits

RESIDUAL_LIMIT = 0.9
DISTANCE_LIMIT = 1.8


def neighbors(query, proofs):
    by_volume = Counter(row["volume"] for row in proofs)
    if len(proofs) < 8 or len(by_volume) < 2 or min(by_volume.values()) < 3:
        raise DomainError(409, "At least eight known proofs from two same-accession albums are required")
    sample = np.asarray([traits(row) for row in proofs], dtype=np.float64)
    if np.count_nonzero(np.std(sample, axis=0) > 1e-8) < 2:
        raise DomainError(409, "Contact proof index lacks feature variation")
    scaler = StandardScaler().fit(sample)
    normalized = scaler.transform(sample)
    if np.linalg.matrix_rank(normalized) < 2:
        raise DomainError(409, "Contact proof descriptors have fewer than two independent axes")
    pca = PCA(n_components=2, svd_solver="full").fit(normalized)
    point = scaler.transform([traits(query)])
    reduced = pca.transform(point)
    residual = float(np.linalg.norm(point - pca.inverse_transform(reduced)))
    distances = np.linalg.norm(pca.transform(normalized) - reduced, axis=1)
    best = {}
    for ref, distance in zip(proofs, distances, strict=True):
        candidate = (float(distance), ref["proof"])
        if ref["volume"] not in best or candidate < best[ref["volume"]]:
            best[ref["volume"]] = candidate
    ranked = [
        {
            "volume": volume, "nearest_proof": proof, "distance": round(distance, 5),
            "eligible": residual <= RESIDUAL_LIMIT and distance <= DISTANCE_LIMIT,
        }
        for volume, (distance, proof) in sorted(best.items(), key=lambda item: (item[1], item[0]))
    ]
    fingerprint = sha256(json.dumps([[p["proof"], p["volume"], traits(p)] for p in proofs]).encode()).hexdigest()
    return {
        "ranked": ranked, "reconstruction_residual": round(residual, 5),
        "axis_variance_ratio": [round(float(ratio), 5) for ratio in pca.explained_variance_ratio_],
        "training_sha256": fingerprint,
    }
