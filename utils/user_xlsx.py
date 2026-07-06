r"""
Append registered investigators to users.xlsx with their facial features.
File lives at: <users_root>/users.xlsx (e.g. dataset\users\users.xlsx).
Columns match the project's 8 conceptual feature sliders.
"""
import os
from .encryption import _users_root

USERS_XLSX_NAME = "users.xlsx"

# 1 name col + 8 feature cols + 1 timestamp = 10 columns
HEADERS = ["name",
           "nose_size", "beard_level",
           "face_shape", "skin_tone",
           "age_est", "hair_length",
           "eye_size", "distinctiveness",
           "created_at"]


def get_users_xlsx_path():
    return os.path.join(_users_root(), USERS_XLSX_NAME)


def append_user_row(username, features):
    r"""Append (or create) a row in users.xlsx for the new investigator.
    features = list of 8 floats matching the slider features above."""
    try:
        from openpyxl import Workbook, load_workbook
    except ImportError:
        print("[user_xlsx] ERROR: openpyxl not installed. Run: pip install openpyxl")
        return None

    from datetime import datetime

    path = get_users_xlsx_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
    except Exception as e:
        print(f"[user_xlsx] ERROR creating folder for {path}: {e}")
        return None

    feats = list(features) if features else [0.0] * 8
    feats = [round(float(v), 6) for v in feats[:8]]
    while len(feats) < 8:
        feats.append(0.0)

    try:
        if os.path.exists(path):
            wb = load_workbook(path)
            ws = wb.active
            existing_headers = [ws.cell(row=1, column=i + 1).value
                                for i in range(len(HEADERS))]
            if existing_headers != HEADERS:
                ws.delete_rows(1, ws.max_row)
                ws.append(HEADERS)
        else:
            wb = Workbook()
            ws = wb.active
            ws.title = "users"
            ws.append(HEADERS)

        ws.append([username] + feats + [datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
        wb.save(path)
        print(f"[user_xlsx] Wrote row for '{username}' to {path}")
        return path
    except PermissionError:
        print(f"[user_xlsx] ERROR: {path} is locked. Close Excel and try again.")
        return None
    except Exception as e:
        print(f"[user_xlsx] ERROR writing {path}: {type(e).__name__}: {e}")
        return None