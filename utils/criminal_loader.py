
r"""
Loads the criminal database from criminals.xlsx + dataset/criminals/images/.
Also includes ALL images in the folder, even those without an xlsx row.
"""
import os
import re
import json

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WINDOWS_CRIMINALS_ROOT = r"C:\Ayushi\Amrita\Second_year\Sem-4\Mathematics_For_Computing-4\Project\flask\dataset\criminals"
LOCAL_CRIMINALS_ROOT = os.path.join(BASE_DIR, "data", "criminals")


def get_criminals_root():
    target = os.environ.get("FRIS_CRIMINALS_DIR")
    if not target:
        target = WINDOWS_CRIMINALS_ROOT if os.name == "nt" else LOCAL_CRIMINALS_ROOT
    if os.path.isdir(target):
        return target
    return LOCAL_CRIMINALS_ROOT


def get_criminal_images_dir():
    return os.path.join(get_criminals_root(), "images")


def get_criminal_image_path(filename):
    if not filename:
        return None
    p = os.path.join(get_criminal_images_dir(), filename)
    return p if os.path.exists(p) else None


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def _find_image_for(name, image_hint, image_files):
    if image_hint:
        hint = str(image_hint).strip()
        if hint in image_files:
            return hint
        for f in image_files:
            if f.lower() == hint.lower():
                return f
        hint_base = os.path.splitext(hint)[0]
        for f in image_files:
            if os.path.splitext(f)[0].lower() == hint_base.lower():
                return f
    if name:
        norm_name = _norm(name)
        if norm_name:
            for f in image_files:
                if _norm(os.path.splitext(f)[0]) == norm_name:
                    return f
            for f in image_files:
                if norm_name in _norm(os.path.splitext(f)[0]):
                    return f
    return None


def _read_xlsx(path):
    try:
        from openpyxl import load_workbook
    except ImportError:
        print("[criminal_loader] openpyxl not installed; skipping Excel load.")
        return []
    if not os.path.exists(path):
        return []
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        return []
    headers = [str(h).strip().lower() if h is not None else f"col{i}"
               for i, h in enumerate(rows[0])]
    records = []
    for raw in rows[1:]:
        if all(v is None or str(v).strip() == "" for v in raw):
            continue
        rec = {headers[i]: raw[i] for i in range(min(len(headers), len(raw)))}
        records.append(rec)
    return records


def _pick(rec, *keys):
    for k in keys:
        for rk, rv in rec.items():
            if rk == k or rk.replace("_", "").replace(" ", "") == k.replace("_", "").replace(" ", ""):
                if rv is not None and str(rv).strip() != "":
                    return str(rv).strip() if isinstance(rv, str) else rv
    return None

def save_criminal_image(name, photo_b64):
    """Save a captured/uploaded criminal photo into dataset/criminals/images/<safe_name>.jpg.
    Returns the relative filename that was written, or None on failure."""
    import base64
    img_dir = get_criminal_images_dir()
    os.makedirs(img_dir, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", name.strip()) or "criminal"
    filename = f"{safe}.jpg"
    full = os.path.join(img_dir, filename)
    if "," in photo_b64:
        photo_b64 = photo_b64.split(",", 1)[1]
    try:
        with open(full, "wb") as f:
            f.write(base64.b64decode(photo_b64))
        print(f"[criminal_loader] Saved criminal photo -> {full}")
        return filename
    except Exception as e:
        print(f"[criminal_loader] Failed to save photo for '{name}': {e}")
        return None


def append_criminal_xlsx_row(name, alias=None, age=None, last_seen=None,
                             image_filename=None):
    """Append a new criminal row to criminals.xlsx (creates the file if missing)."""
    try:
        from openpyxl import load_workbook, Workbook
    except ImportError:
        print("[criminal_loader] openpyxl not installed; cannot write xlsx")
        return None
    root = get_criminals_root()
    os.makedirs(root, exist_ok=True)
    xlsx_path = os.path.join(root, "criminals.xlsx")
    headers = ["name", "alias", "age", "last_seen", "image"]

    if os.path.exists(xlsx_path):
        wb = load_workbook(xlsx_path)
        ws = wb.active
        existing = [str(c.value).strip().lower() if c.value else "" for c in ws[1]]
        for h in headers:
            if h not in existing:
                ws.cell(row=1, column=len(existing) + 1, value=h)
                existing.append(h)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = "criminals"
        for i, h in enumerate(headers, start=1):
            ws.cell(row=1, column=i, value=h)
        existing = headers[:]

    row_data = {"name": name, "alias": alias, "age": age,
                "last_seen": last_seen, "image": image_filename}
    new_row_idx = ws.max_row + 1
    for col_idx, h in enumerate(existing, start=1):
        if h in row_data:
            ws.cell(row=new_row_idx, column=col_idx, value=row_data[h])
    try:
        wb.save(xlsx_path)
        print(f"[criminal_loader] Appended row for '{name}' -> {xlsx_path}")
        return xlsx_path
    except PermissionError:
        print(f"[criminal_loader] PermissionError writing {xlsx_path} - "
              f"is the file open in Excel? Close it and try again.")
        return None
    except Exception as e:
        print(f"[criminal_loader] Failed to append xlsx row: {e}")
        return None


def remove_criminal_from_xlsx(name, image_filename=None):
    """Remove the row whose name matches (case-insensitive) and delete the
    matching image file from dataset/criminals/images/. Idempotent."""
    try:
        from openpyxl import load_workbook
    except ImportError:
        return False
    root = get_criminals_root()
    xlsx_path = os.path.join(root, "criminals.xlsx")
    removed_row = False
    if os.path.exists(xlsx_path):
        try:
            wb = load_workbook(xlsx_path)
            ws = wb.active
            headers = [str(c.value).strip().lower() if c.value else "" for c in ws[1]]
            try:
                name_col = headers.index("name") + 1
            except ValueError:
                name_col = 1
            target = name.strip().lower()
            rows_to_delete = []
            for r in range(2, ws.max_row + 1):
                v = ws.cell(row=r, column=name_col).value
                if v and str(v).strip().lower() == target:
                    rows_to_delete.append(r)
            for r in reversed(rows_to_delete):
                ws.delete_rows(r, 1)
                removed_row = True
            if removed_row:
                wb.save(xlsx_path)
                print(f"[criminal_loader] Removed '{name}' from {xlsx_path}")
        except Exception as e:
            print(f"[criminal_loader] Failed to remove xlsx row for '{name}': {e}")

    img_dir = get_criminal_images_dir()
    candidates = []
    if image_filename:
        candidates.append(image_filename)
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", name.strip())
    if safe:
        candidates.append(f"{safe}.jpg")
    for fn in candidates:
        full = os.path.join(img_dir, fn)
        if os.path.exists(full):
            try:
                os.remove(full)
                print(f"[criminal_loader] Deleted image -> {full}")
            except Exception as e:
                print(f"[criminal_loader] Failed to delete image {full}: {e}")
    return removed_row

def _name_from_filename(filename):
    base = os.path.splitext(filename)[0]
    base = re.sub(r"[_\-]+", " ", base)
    base = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", base)
    return base.strip().title() or filename


def load_criminals_from_excel():
    root = get_criminals_root()
    xlsx_path = os.path.join(root, "criminals.xlsx")
    img_dir = get_criminal_images_dir()

    records = _read_xlsx(xlsx_path)

    image_files = []
    if os.path.isdir(img_dir):
        image_files = [f for f in os.listdir(img_dir)
                       if f.lower().endswith((".jpg", ".jpeg", ".png", ".bmp"))]
    print(f"[criminal_loader] {len(image_files)} image file(s) in {img_dir}")

    import cv2
    from .face_utils import extract_face_features

    out = []
    used_images = set()

    for rec in records:
        name = _pick(rec, "name", "fullname", "criminal", "criminal_name")
        if not name:
            for k, v in rec.items():
                if v is not None and str(v).strip():
                    name = str(v).strip()
                    break
        if not name:
            continue

        alias = _pick(rec, "alias", "knownalias", "known_alias", "nickname")
        age = _pick(rec, "age")
        last_seen = _pick(rec, "lastseen", "last_seen", "location", "area")
        image_hint = _pick(rec, "image", "photo", "filename", "imagefile",
                           "image_path", "imagepath", "file")

        image_filename = _find_image_for(name, image_hint, image_files)
        feature_vector = [0.5] * 8
        if image_filename:
            used_images.add(image_filename)
            full = os.path.join(img_dir, image_filename)
            img = cv2.imread(full)
            if img is not None:
                feature_vector = extract_face_features(img)

        try:
            age_val = int(age) if age is not None and str(age).strip() else None
        except (TypeError, ValueError):
            age_val = None

        out.append({
            "name": str(name).strip(),
            "alias": str(alias).strip() if alias else None,
            "age": age_val,
            "last_seen": str(last_seen).strip() if last_seen else None,
            "image_path": image_filename,
            "feature_vector": feature_vector,
        })
    print(f"[criminal_loader] Loaded {len(out)} criminal(s) from {xlsx_path}")

    # Names ALWAYS come from criminals.xlsx, never from filenames.
    # Photos with no xlsx row are IGNORED — but we warn so you can fix the xlsx.
    orphan = [f for f in image_files if f not in used_images]
    if orphan:
        print(f"[criminal_loader] WARNING - {len(orphan)} image(s) in {img_dir} "
              f"have no matching row in criminals.xlsx and were ignored: {orphan}")

    return out