"""
Photo encryption / decryption utilities (Fernet AES-128).
Saves both the plain JPG (under images/) and the encrypted .enc file
(under encrypted/) inside the configured users root.
"""
import os
import base64
import hashlib
from cryptography.fernet import Fernet, InvalidToken

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WINDOWS_USERS_ROOT = r"C:\Ayushi\Amrita\Second_year\Sem-4\Mathematics_For_Computing-4\Project\flask\dataset\users"
LOCAL_USERS_ROOT = os.path.join(BASE_DIR, "data", "users")

KEY_FILE = os.path.join(BASE_DIR, "data", ".fris_master.key")


def _users_root():
    target = os.environ.get("FRIS_USER_PHOTO_DIR")
    if not target:
        target = WINDOWS_USERS_ROOT if os.name == "nt" else LOCAL_USERS_ROOT
    try:
        os.makedirs(target, exist_ok=True)
        test_file = os.path.join(target, ".write_test")
        with open(test_file, "w") as f:
            f.write("ok")
        os.remove(test_file)
        return target
    except (OSError, PermissionError):
        os.makedirs(LOCAL_USERS_ROOT, exist_ok=True)
        return LOCAL_USERS_ROOT


def get_plain_dir():
    d = os.path.join(_users_root(), "images")
    os.makedirs(d, exist_ok=True)
    return d


def get_encrypted_dir():
    d = os.path.join(_users_root(), "encrypted")
    os.makedirs(d, exist_ok=True)
    return d


def get_storage_dir():
    return get_encrypted_dir()


def _load_or_create_key():
    os.makedirs(os.path.dirname(KEY_FILE), exist_ok=True)
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as f:
            return f.read().strip()
    key = Fernet.generate_key()
    with open(KEY_FILE, "wb") as f:
        f.write(key)
    try:
        os.chmod(KEY_FILE, 0o600)
    except Exception:
        pass
    return key


def _fernet():
    return Fernet(_load_or_create_key())


def _decode_image_bytes(image_b64_or_bytes):
    if isinstance(image_b64_or_bytes, str):
        if "," in image_b64_or_bytes:
            image_b64_or_bytes = image_b64_or_bytes.split(",", 1)[1]
        try:
            return base64.b64decode(image_b64_or_bytes)
        except Exception:
            return image_b64_or_bytes.encode("utf-8")
    return image_b64_or_bytes


def save_plain_photo(image_b64_or_bytes, username):
    data = _decode_image_bytes(image_b64_or_bytes)
    if not data:
        return None
    safe_name = "".join(c for c in username if c.isalnum() or c in "._-") or "user"
    filename = f"{safe_name}.jpg"
    path = os.path.join(get_plain_dir(), filename)
    with open(path, "wb") as f:
        f.write(data)
    return path


def encrypt_photo(image_b64_or_bytes, username):
    data = _decode_image_bytes(image_b64_or_bytes)
    if not data:
        return None
    encrypted = _fernet().encrypt(data)
    safe_name = "".join(c for c in username if c.isalnum() or c in "._-") or "user"
    filename = f"{safe_name}_{hashlib.md5(data).hexdigest()[:8]}.enc"
    path = os.path.join(get_encrypted_dir(), filename)
    with open(path, "wb") as f:
        f.write(encrypted)
    return path


def decrypt_photo(enc_path, admin_pin):
    expected_pin = os.environ.get("FRIS_ADMIN_PIN", "734916")
    if str(admin_pin) != str(expected_pin):
        return None
    if not enc_path or not os.path.exists(enc_path):
        return None
    try:
        with open(enc_path, "rb") as f:
            encrypted = f.read()
        return _fernet().decrypt(encrypted)
    except (InvalidToken, OSError):
        return None


def verify_admin_pin(pin):
    expected = os.environ.get("FRIS_ADMIN_PIN", "734916")
    return str(pin) == str(expected)