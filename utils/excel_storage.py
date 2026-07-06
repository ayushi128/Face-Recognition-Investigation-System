"""Excel-based storage helpers for users, criminals, and suspects."""
import os
import cv2
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_DIR = os.path.join(BASE_DIR, 'dataset')
USERS_DIR = os.path.join(DATASET_DIR, 'users')
CRIMINALS_DIR = os.path.join(DATASET_DIR, 'criminals')

USERS_XLSX = os.path.join(USERS_DIR, 'users.xlsx')
CRIMINALS_XLSX = os.path.join(CRIMINALS_DIR, 'criminals.xlsx')
SUSPECTS_XLSX = os.path.join(CRIMINALS_DIR, 'suspects.xlsx')

FEATURE_DIM = 10
MATCH_THRESHOLD = 0.35


def _ensure_dirs():
    os.makedirs(USERS_DIR, exist_ok=True)
    os.makedirs(CRIMINALS_DIR, exist_ok=True)


def _load_workbook_or_create(path, headers):
    """Load an existing workbook or create a new one with the given headers."""
    import openpyxl
    if os.path.exists(path):
        wb = openpyxl.load_workbook(path)
        ws = wb.active
    else:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(headers)
    return wb, ws


def save_user_to_excel(username, features):
    """Save a user's username and 10D feature vector to users.xlsx."""
    _ensure_dirs()
    headers = ['username'] + [f'f{i+1}' for i in range(FEATURE_DIM)]
    wb, ws = _load_workbook_or_create(USERS_XLSX, headers)
    row = [username] + [round(float(f), 6) for f in features]
    ws.append(row)
    wb.save(USERS_XLSX)


def save_criminal_to_excel(name, features):
    """Save a criminal's name and 10D feature vector to criminals.xlsx."""
    _ensure_dirs()
    headers = ['name'] + [f'f{i+1}' for i in range(FEATURE_DIM)]
    wb, ws = _load_workbook_or_create(CRIMINALS_XLSX, headers)
    row = [name] + [round(float(f), 6) for f in features]
    ws.append(row)
    wb.save(CRIMINALS_XLSX)


def _load_suspects():
    """Return list of dicts with keys: suspect_id, f1..f10, row_num (1-indexed, header=1)."""
    import openpyxl
    if not os.path.exists(SUSPECTS_XLSX):
        return []
    wb = openpyxl.load_workbook(SUSPECTS_XLSX)
    ws = wb.active
    suspects = []
    for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if row[0] is None:
            continue
        try:
            features = [float(v) for v in row[1:FEATURE_DIM + 1]]
            suspects.append({'suspect_id': row[0], 'features': features, 'row_num': idx})
        except Exception:
            continue
    return suspects


def save_suspect_to_excel(features):
    """
    Save an unknown face as a new suspect in suspects.xlsx.
    Returns the assigned suspect_id string (e.g. 'Suspect 3').
    """
    _ensure_dirs()
    headers = ['suspect_id'] + [f'f{i+1}' for i in range(FEATURE_DIM)]
    wb, ws = _load_workbook_or_create(SUSPECTS_XLSX, headers)

    existing = list(ws.iter_rows(min_row=2, values_only=True))
    next_num = len(existing) + 1
    suspect_id = f'Suspect {next_num}'

    row = [suspect_id] + [round(float(f), 6) for f in features]
    ws.append(row)
    wb.save(SUSPECTS_XLSX)
    return suspect_id


def find_similar_suspect(features):
    """
    Check suspects.xlsx for a face similar to the given features.
    Returns the matching suspect dict (with 'suspect_id', 'features', 'row_num')
    or None if no close match found.
    """
    suspects = _load_suspects()
    if not suspects:
        return None

    query = np.array(features)
    best = None
    best_dist = float('inf')

    for s in suspects:
        dist = float(np.linalg.norm(query - np.array(s['features'])))
        if dist < best_dist:
            best_dist = dist
            best = s

    if best is not None and best_dist < MATCH_THRESHOLD:
        return best
    return None


def move_suspect_to_criminal(name, matched_suspect):
    """
    Remove a matched suspect from suspects.xlsx and add them to criminals.xlsx
    under their real name.
    """
    import openpyxl

    if matched_suspect and os.path.exists(SUSPECTS_XLSX):
        wb = openpyxl.load_workbook(SUSPECTS_XLSX)
        ws = wb.active
        target_row = matched_suspect['row_num']
        ws.delete_rows(target_row)
        wb.save(SUSPECTS_XLSX)

    save_criminal_to_excel(name, matched_suspect['features'])


def save_image(path, image):
    """Save a cv2 image to the given path, creating directories as needed."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cv2.imwrite(path, image)