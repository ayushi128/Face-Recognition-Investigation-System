
"""Face processing utilities using OpenCV and feature extraction."""
import cv2
import numpy as np
import base64
import json
import re
from io import BytesIO

def decode_base64_image(b64_string):
    """Decode a base64 image string to a numpy array."""
    if ',' in b64_string:
        b64_string = b64_string.split(',')[1]
    img_bytes = base64.b64decode(b64_string)
    nparr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    return img

def extract_face_features(img):
    """8-D feature vector from an image, normalized to [0,1]."""
    if img is None:
        return [0.5] * 8

    gray_full = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Crop to the largest detected face FIRST, so two photos of the same
    # person at different distances/backgrounds yield similar features.
    try:
        faces = _get_face_cascade().detectMultiScale(
            gray_full, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
        if len(faces) > 0:
            x, y, w, h = max(faces, key=lambda b: b[2] * b[3])
            gray = gray_full[y:y + h, x:x + w]
        else:
            gray = gray_full
    except Exception:
        gray = gray_full

    # Resize to standard size
    resized = cv2.resize(gray, (64, 64))
    f1 = float(np.mean(resized[:32, :])) / 255.0
    f2 = float(np.mean(resized[32:, :])) / 255.0
    f3 = float(np.mean(resized[:, :32])) / 255.0
    f4 = float(np.mean(resized[:, 32:])) / 255.0
    f5 = float(np.std(resized)) / 128.0
    edges = cv2.Canny(resized, 50, 150)
    f6 = float(np.sum(edges > 0)) / (64 * 64)
    hist = cv2.calcHist([resized], [0], None, [8], [0, 256])
    hist_norm = hist.flatten() / hist.sum()
    f7 = float(hist_norm[3])
    f8 = float(hist_norm[6])
    return [float(max(0.0, min(1.0, v))) for v in [f1, f2, f3, f4, f5, f6, f7, f8]]


_FACE_CASCADE = None

def _get_face_cascade():
    global _FACE_CASCADE
    if _FACE_CASCADE is None:
        _FACE_CASCADE = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    return _FACE_CASCADE


def detect_faces(img):
    if img is None:
        return []
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return _get_face_cascade().detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))


def has_face(img, debug_label=""):
    """Return True only if a real human face is visible.
    Rejects covered cam (low std / very dark / very bright) and frames
    where Haar cascade finds nothing of reasonable size."""
    if img is None:
        if debug_label:
            print(f"[has_face:{debug_label}] reject - image is None")
        return False
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    std = float(np.std(gray))
    mean = float(np.mean(gray))
    if std < 18.0:
        if debug_label:
            print(f"[has_face:{debug_label}] reject - std={std:.1f} too low (cam covered?)")
        return False
    if mean < 25.0 or mean > 230.0:
        if debug_label:
            print(f"[has_face:{debug_label}] reject - mean brightness {mean:.1f} out of range")
        return False
    min_dim = max(60, int(min(h, w) * 0.15))
    faces = _get_face_cascade().detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=6,
        minSize=(min_dim, min_dim))
    if debug_label:
        print(f"[has_face:{debug_label}] std={std:.1f} mean={mean:.1f} "
              f"faces_found={len(faces)} min_dim={min_dim}")
    return len(faces) > 0


def vectors_distance(v1, v2):
    if not v1 or not v2:
        return 1.0
    a = np.array(v1, dtype=np.float32)
    b = np.array(v2, dtype=np.float32)
    if a.shape != b.shape:
        return 1.0
    return float(np.linalg.norm(a - b))


def liveness_check(frames_data):
    if not frames_data or len(frames_data) < 2:
        return False, "Need at least 2 frames for liveness check"
    frames = []
    for fd in frames_data:
        img = decode_base64_image(fd)
        if img is not None:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            frames.append(gray.astype(np.float32))
    if len(frames) < 2:
        return False, "Could not decode frames"
    diffs = [np.mean(np.abs(frames[i] - frames[i-1])) for i in range(1, len(frames))]
    avg_motion = float(np.mean(diffs))
    if avg_motion > 1.0:
        return True, f"Liveness confirmed (motion score: {avg_motion:.2f})"
    return False, f"No liveness detected (motion score: {avg_motion:.2f}) - Please blink or move"


def spoof_check(img):
    if img is None:
        return False, "No image provided"
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, (128, 128))
    laplacian_var = cv2.Laplacian(resized, cv2.CV_64F).var()
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    sat_mean = np.mean(hsv[:, :, 1])
    is_sharp = laplacian_var > 50
    has_color = sat_mean > 10
    if is_sharp and has_color:
        return True, "Anti-spoof check passed"
    if not is_sharp:
        return False, "Possible spoof: image too blurry (printed photo?)"
    return False, "Possible spoof: low color saturation"


def generate_mock_face_vector():
    return list(np.random.uniform(0, 1, 8).tolist())