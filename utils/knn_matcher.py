
"""KNN-based face matching trained on the real dataset."""
import numpy as np
import json
from sklearn.neighbors import KNeighborsClassifier

FEATURE_DIM = 10

def _build_training_data(criminals, training_samples=None, required_dim=None):
    """
    Build (X, labels) arrays from training samples when available,
    falling back to one-per-criminal centroid vectors.
    Samples whose dimension does not match required_dim are silently skipped.
    """
    X, labels = [], []

    if training_samples:
        for sample in training_samples:
            try:
                fv = sample['feature_vector']
                if isinstance(fv, str):
                    fv = json.loads(fv)
                if required_dim is not None and len(fv) != required_dim:
                    continue
                X.append(fv)
                labels.append(sample['criminal_id'])
            except Exception:
                continue

    if not X:
        for c in criminals:
            try:
                fv = c['feature_vector']
                if isinstance(fv, str):
                    fv = json.loads(fv)
                if required_dim is not None and len(fv) != required_dim:
                    continue
                X.append(fv)
                labels.append(c['id'])
            except Exception:
                continue

    return X, labels


def match_face_knn(query_vector, criminals, threshold=0.35, training_samples=None):
    if not criminals:
        return {'match': False, 'criminal': None, 'distance': 1.0, 'confidence': 0.0, 'all_distances': []}

    required_dim = len(query_vector) if query_vector else FEATURE_DIM
    X, labels = _build_training_data(criminals, training_samples, required_dim=required_dim)
    if not X:
        return {'match': False, 'criminal': None, 'distance': 1.0, 'confidence': 0.0, 'all_distances': []}

    X = np.array(X)
    labels = np.array(labels)

    k = min(5, len(X))
    knn = KNeighborsClassifier(n_neighbors=k, metric='euclidean', weights='distance')
    knn.fit(X, labels)

    q = np.array(query_vector).reshape(1, -1)

    distances, indices = knn.kneighbors(q)
    nearest_dist = distances[0][0]
    nearest_id = labels[indices[0][0]]

    dim = len(query_vector) if query_vector else FEATURE_DIM
    confidence = float(max(0.0, 1.0 - (nearest_dist / np.sqrt(dim))))

    matched = next((c for c in criminals if c['id'] == nearest_id), None)
    is_match = bool(nearest_dist < threshold)

    return {
        'match': is_match,
        'criminal': matched if is_match else None,
        'closest_criminal': matched,
        'distance': float(nearest_dist),
        'confidence': confidence,
        'all_distances': [float(d) for d in distances[0].tolist()],
    }


def admm_simulate(query_vector, criminals, training_samples=None):
    if not criminals:
        return {'match': False, 'criminal': None, 'admm_score': 0.0}

    required_dim = len(query_vector) if query_vector else FEATURE_DIM
    X, labels = _build_training_data(criminals, training_samples, required_dim=required_dim)

    best_score = float('inf')
    best_label = None
    query = np.array(query_vector)

    for fv_raw, label in zip(X, labels):
        try:
            cv = np.array(fv_raw)
            z = cv.copy()
            u = np.zeros_like(query)
            rho = 1.0
            for _ in range(10):
                x = (query + rho * (z - u)) / (1 + rho)
                residual = x + u
                z = np.sign(residual) * np.maximum(np.abs(residual) - 1.0 / rho, 0)
                u = u + x - z
            dist = float(np.linalg.norm(x - cv))
            if dist < best_score:
                best_score = dist
                best_label = label
        except Exception:
            continue

    best_criminal = next((c for c in criminals if c['id'] == best_label), None)
    is_match = bool(best_score < 0.5)

    return {
        'match': is_match,
        'criminal': best_criminal if is_match else None,
        'admm_score': float(best_score),
        'algorithm': 'ADMM',
    }