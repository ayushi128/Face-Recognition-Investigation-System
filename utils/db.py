"""Database initialization and helper functions."""
import sqlite3
import os
import json
from werkzeug.security import generate_password_hash, check_password_hash

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'investigation.db')


def get_db():
    """Get a database connection."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize the database with tables and seed data."""
    conn = get_db()
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            face_vector TEXT,
            photo_enc_path TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Add columns to existing tables (idempotent migration)
    for col, ddl in [
        ('photo_enc_path', "ALTER TABLE users ADD COLUMN photo_enc_path TEXT"),
        ('created_at',     "ALTER TABLE users ADD COLUMN created_at DATETIME"),
    ]:
        try:
            c.execute(ddl)
        except sqlite3.OperationalError:
            pass

    c.execute('''
        CREATE TABLE IF NOT EXISTS criminals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            image_path TEXT,
            feature_vector TEXT NOT NULL,
            age INTEGER,
            known_alias TEXT,
            last_seen TEXT,
            enrolled INTEGER DEFAULT 0
        )
    ''')
    try:
        c.execute("ALTER TABLE criminals ADD COLUMN enrolled INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass

    c.execute('''
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description_text TEXT,
            feature_vector TEXT,
            notes TEXT,
            sketch_features TEXT,
            matched_criminal_id INTEGER,
            status TEXT DEFAULT 'open',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Seed default investigator (admin / password123) - hashed
    c.execute("SELECT id, password FROM users WHERE username='admin'")
    row = c.fetchone()
    if not row:
        c.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                  ('admin', generate_password_hash('password123')))
    elif row['password'] == 'password123':
        # Upgrade legacy plaintext to hash
        c.execute("UPDATE users SET password=? WHERE id=?",
                  (generate_password_hash('password123'), row['id']))

        conn.commit()
    conn.close()

    # Seed criminals from criminals.xlsx (real photos -> real face features).
    # Manually enrolled criminals (enrolled=1) are preserved.
    reload_criminals_from_excel()

    print("Database initialized.")


def reload_criminals_from_excel():
    """Wipe non-enrolled criminal rows and re-seed from criminals.xlsx
    PLUS any stray photos in the criminals/images folder.
    Enrolled rows added via the 'Enroll Criminal' UI are preserved."""
    from .criminal_loader import load_criminals_from_excel
    rows = load_criminals_from_excel()
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM criminals WHERE enrolled=0 OR enrolled IS NULL")
    for r in rows:
        c.execute(
            "INSERT INTO criminals (name, image_path, feature_vector, age, known_alias, last_seen, enrolled) "
            "VALUES (?, ?, ?, ?, ?, ?, 0)",
            (r["name"], r.get("image_path"),
             json.dumps(r["feature_vector"]),
             r.get("age"), r.get("alias"), r.get("last_seen")),
        )
    conn.commit()
    conn.close()
    print(f"[db] Refreshed {len(rows)} criminals from Excel + images folder.")

# ---------- Criminals ----------

def get_all_criminals():
    conn = get_db()
    rows = conn.execute("SELECT * FROM criminals").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_criminal_by_id(cid):
    conn = get_db()
    row = conn.execute("SELECT * FROM criminals WHERE id=?", (cid,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_criminal(name, feature_vector, age=None, alias=None, last_seen=None, image_path=None, enrolled=1):
    conn = get_db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO criminals (name, image_path, feature_vector, age, known_alias, last_seen, enrolled) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (name, image_path, json.dumps(feature_vector), age, alias, last_seen, enrolled)
    )
    cid = c.lastrowid
    conn.commit()
    conn.close()
    return cid


# ---------- Cases ----------

def get_all_cases():
    conn = get_db()
    rows = conn.execute("""
        SELECT cases.*, criminals.name as criminal_name
        FROM cases LEFT JOIN criminals ON cases.matched_criminal_id = criminals.id
        ORDER BY cases.created_at DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_case_by_id(cid):
    conn = get_db()
    row = conn.execute("""
        SELECT cases.*, criminals.name as criminal_name
        FROM cases LEFT JOIN criminals ON cases.matched_criminal_id = criminals.id
        WHERE cases.id=?
    """, (cid,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_case(title, description_text, feature_vector, sketch_features=None):
    conn = get_db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO cases (title, description_text, feature_vector, sketch_features) VALUES (?, ?, ?, ?)",
        (title, description_text, json.dumps(feature_vector) if feature_vector else None,
         json.dumps(sketch_features) if sketch_features else None)
    )
    case_id = c.lastrowid
    conn.commit()
    conn.close()
    return case_id


def update_case_notes(case_id, notes):
    conn = get_db()
    conn.execute("UPDATE cases SET notes=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (notes, case_id))
    conn.commit()
    conn.close()


def update_case_match(case_id, criminal_id, status='matched'):
    conn = get_db()
    conn.execute(
        "UPDATE cases SET matched_criminal_id=?, status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
        (criminal_id, status, case_id)
    )
    conn.commit()
    conn.close()


# ---------- Users / Auth ----------

def verify_user(username, password):
    """Verify a login; supports hashed and (legacy) plaintext rows."""
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()
    if not row:
        return None
    stored = row['password']
    ok = False
    try:
        ok = check_password_hash(stored, password)
    except Exception:
        ok = False
    if not ok and stored == password:  # legacy plaintext fallback
        ok = True
    return dict(row) if ok else None


def create_user(username, password, face_vector=None, photo_enc_path=None):
    """Register a new investigator. Returns (user_id, error)."""
    conn = get_db()
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO users (username, password, face_vector, photo_enc_path) VALUES (?, ?, ?, ?)",
            (username, generate_password_hash(password),
             json.dumps(face_vector) if face_vector else None,
             photo_enc_path)
        )
        uid = c.lastrowid
        conn.commit()
        return uid, None
    except sqlite3.IntegrityError:
        return None, "Username already exists"
    finally:
        conn.close()


def get_all_users():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, username, photo_enc_path, created_at FROM users ORDER BY id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_user_by_id(uid):
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_user(uid):
    """Delete a user. Returns True on success."""
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT photo_enc_path FROM users WHERE id=?", (uid,))
    row = c.fetchone()
    if not row:
        conn.close()
        return False
    enc_path = row['photo_enc_path']
    c.execute("DELETE FROM users WHERE id=?", (uid,))
    conn.commit()
    conn.close()
    if enc_path and os.path.exists(enc_path):
        try:
            os.remove(enc_path)
        except OSError:
            pass
    return True