"""
Face Recognition Investigation System
Flask Backend + HTML/CSS/JS Frontend
Run with: python app.py
"""
import os
import json
import base64
from flask import (Flask, render_template, request, jsonify,
                   session, redirect, url_for, flash, send_file, abort)
from io import BytesIO

# Utils
from utils.db import (
    init_db, get_all_criminals, get_criminal_by_id, create_criminal,
    get_all_cases, get_case_by_id, create_case,
    update_case_notes, update_case_match,
    verify_user, create_user, get_all_users, get_user_by_id, delete_user,
)
from utils.face_utils import (
    decode_base64_image, extract_face_features,
    detect_faces, has_face, vectors_distance,
    liveness_check, spoof_check,
    generate_mock_face_vector
)
from utils.knn_matcher import match_face_knn, admm_simulate
from utils.ai_features import text_to_feature_vector, combine_features, sliders_to_feature_vector
from utils.sketch import generate_face_svg
from utils.encryption import (encrypt_photo, decrypt_photo, verify_admin_pin, get_storage_dir, save_plain_photo)
from utils.criminal_loader import (
    get_criminal_image_path, save_criminal_image,
    append_criminal_xlsx_row, remove_criminal_from_xlsx,
)
from utils.user_xlsx import append_user_row

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'templates'),
    static_folder=os.path.join(BASE_DIR, 'static')
)
app.secret_key = os.environ.get('SESSION_SECRET', 'face-recon-secret-key-2024')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/investigator/login', methods=['GET', 'POST'])
def investigator_login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        user = verify_user(username, password)
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = 'investigator'
            return redirect(url_for('face_login'))
        flash('Invalid credentials.', 'error')
    return render_template('investigator_login.html')

@app.route('/investigator/register', methods=['POST'])
def investigator_register():
    username = request.form.get('reg_username', '').strip()
    password = request.form.get('reg_password', '').strip()
    photo_b64 = request.form.get('reg_photo', '').strip()
    if not username or len(username) < 3:
        flash('Username must be at least 3 characters.', 'error')
        return redirect(url_for('investigator_login'))
    if not password or len(password) < 6:
        flash('Password must be at least 6 characters.', 'error')
        return redirect(url_for('investigator_login'))
        print(f"[register] Attempting signup for username='{username}', "
          f"photo_provided={bool(photo_b64)}")

    face_vector = None
    enc_path = None
    if photo_b64:
        img = decode_base64_image(photo_b64)
        if img is not None:
            face_vector = extract_face_features(img)
            print(f"[register] Extracted face vector: {face_vector}")
        try:
            save_plain_photo(photo_b64, username)
        except Exception as e:
            print(f"[register] Plain save error: {e}")
        try:
            enc_path = encrypt_photo(photo_b64, username)
        except Exception as e:
            print(f"[register] Encryption error: {e}")

    uid, err = create_user(username, password, face_vector=face_vector, photo_enc_path=enc_path)
    if err:
        print(f"[register] DB create_user failed: {err}")
        flash(err, 'error')
        return redirect(url_for('investigator_login'))

    try:
        result_path = append_user_row(username, face_vector or [0.0] * 8)
        if result_path:
            print(f"[register] xlsx row appended OK -> {result_path}")
        else:
            print(f"[register] xlsx write returned None — see [user_xlsx] error above")
    except Exception as e:
        print(f"[register] users.xlsx write error: {type(e).__name__}: {e}")

    try:
        append_user_row(username, face_vector or [0.5] * 8)
    except Exception as e:
        print(f"users.xlsx write error: {type(e).__name__}: {e}")
    flash(f'Account created. Login as "{username}".', 'success')
    return redirect(url_for('investigator_login'))

@app.route('/investigator/logout')
def investigator_logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/investigator/face-login', methods=['GET'])
def face_login():
    if not session.get('user_id'):
        return redirect(url_for('investigator_login'))
    return render_template('face_login.html')

@app.route('/api/face-login/verify', methods=['POST'])
def api_face_login_verify():
    if not session.get('user_id'):
        return jsonify({'success': False, 'error': 'Not authenticated'}), 401
    data = request.get_json()
    frames = data.get('frames', [])
    single_frame = data.get('frame')
    is_demo = bool(data.get('demo'))

    if is_demo:
        session['face_verified'] = True
        return jsonify({'success': True, 'liveness': 'Demo mode',
                        'spoof': 'Demo mode', 'identity': 'Demo mode'})

    if not single_frame:
        return jsonify({'success': False,
                        'liveness': 'No frame received',
                        'spoof': 'No frame received',
                        'identity': 'No frame received'}), 200

    img = decode_base64_image(single_frame)
    if img is None:
        return jsonify({'success': False,
                        'liveness': 'Could not decode frame',
                        'spoof': 'Could not decode frame',
                        'identity': 'Could not decode frame'}), 200

    if not has_face(img, debug_label="face_login"):
        return jsonify({'success': False,
                        'liveness': 'No face visible - uncover the camera',                        'spoof': 'No face detected',
                        'identity': 'No face detected'}), 200

    spoof_passed, spoof_msg = spoof_check(img)
    if len(frames) >= 2:
        liveness_passed, liveness_msg = liveness_check(frames)
    else:
        liveness_passed, liveness_msg = False, "Need motion frames"

    identity_passed = True
    identity_msg = "No stored face on file — skipping identity check"
    user = get_user_by_id(session['user_id'])
    stored_vec_json = user.get('face_vector') if user else None
    if stored_vec_json:
        try:
            stored_vec = json.loads(stored_vec_json)
        except Exception:
            stored_vec = None
        if stored_vec:
            current_vec = extract_face_features(img)
            d = vectors_distance(stored_vec, current_vec)
            if d <= 0.85:
                identity_msg = f"Identity match (distance {d:.3f})"
                identity_passed = True
            else:
                identity_msg = f"Face does not match account on file (distance {d:.3f})"
                identity_passed = False

    success = liveness_passed and spoof_passed and identity_passed
    if success:
        session['face_verified'] = True
    return jsonify({'success': success,
                    'liveness': liveness_msg, 'spoof': spoof_msg,
                    'identity': identity_msg,
                    'liveness_passed': liveness_passed,
                    'spoof_passed': spoof_passed,
                    'identity_passed': identity_passed})

@app.route('/investigator/workspace')
def investigator_workspace():
    if not session.get('user_id'):
        return redirect(url_for('investigator_login'))
    cases = get_all_cases()
    return render_template('workspace.html', cases=cases, username=session.get('username'))

@app.route('/victim')
def victim_kiosk():
    return render_template('victim_kiosk.html')

@app.route('/api/victim/scan', methods=['POST'])
def api_victim_scan():
    data = request.get_json()
    frame = data.get('frame')
    use_demo = data.get('demo', False)
    print(f"[victim_scan] called demo={use_demo} frame_provided={bool(frame)}")
    if use_demo:
        feature_vector = generate_mock_face_vector()
    else:
        if not frame:
            print("[victim_scan] reject - no frame in request")
            return jsonify({'success': False,
                            'error': 'No camera frame received. Please allow camera access.'})
        img = decode_base64_image(frame)
        if img is None:
            print("[victim_scan] reject - could not decode frame")
            return jsonify({'success': False, 'error': 'Could not process image'})
        if not has_face(img, debug_label="victim_scan"):
            return jsonify({'success': False,
                            'error': 'No face visible. Please uncover the camera and look directly at it.'})
        feature_vector = extract_face_features(img)
    criminals = get_all_criminals()
    enrolled = [c for c in criminals if c.get('enrolled')]
    pool = enrolled if enrolled else criminals
    knn_result = match_face_knn(feature_vector, pool, threshold=0.35)
    admm_result = admm_simulate(feature_vector, pool)
    is_blocked = bool(knn_result['match'])
    matched = knn_result.get('criminal') if is_blocked else None
    response = {
        'success': True,
        'blocked': is_blocked,
        'feature_vector': feature_vector,
        'knn': {'match': bool(knn_result['match']),
                'distance': float(knn_result['distance']),
                'confidence': float(knn_result['confidence'])},
        'admm': {'match': bool(admm_result['match']),
                 'score': float(admm_result.get('admm_score', 0))}
    }
    if is_blocked and matched:
        response['criminal'] = {
            'id': matched['id'], 'name': matched['name'],
            'alias': matched.get('known_alias', ''),
            'last_seen': matched.get('last_seen', '')
        }
    return jsonify(response)

@app.route('/victim/describe')
def victim_describe():
    feature_vector = session.get('scan_vector', [0.5] * 8)
    return render_template('describe.html', feature_vector=json.dumps(feature_vector))

@app.route('/api/features/extract', methods=['POST'])
def api_extract_features():
    data = request.get_json()
    nose_size = float(data.get('nose_size', 50))
    beard_level = float(data.get('beard_level', 50))
    face_shape = float(data.get('face_shape', 50))
    skin_tone = float(data.get('skin_tone', 50))
    age_est = float(data.get('age_est', 50))
    hair_length = float(data.get('hair_length', 50))
    eye_size = float(data.get('eye_size', 50))
    distinctiveness = float(data.get('distinctiveness', 50))
    description_text = data.get('description_text', '')
    slider_vector = sliders_to_feature_vector(nose_size, beard_level, face_shape, skin_tone,
        age_est, hair_length, eye_size, distinctiveness)
    text_vector = text_to_feature_vector(description_text)
    combined_vector = combine_features(slider_vector, text_vector)
    sketch_svg = generate_face_svg(nose_size=nose_size, beard_level=beard_level, face_shape=face_shape,
        skin_tone=skin_tone, eye_size=eye_size, hair_length=hair_length, distinctiveness=distinctiveness)
    return jsonify({'success': True, 'slider_vector': slider_vector,
                    'text_vector': text_vector, 'combined_vector': combined_vector,
                    'sketch_svg': sketch_svg})

@app.route('/api/case/create', methods=['POST'])
def api_create_case():
    data = request.get_json()
    title = data.get('title', 'Untitled Case')
    description_text = data.get('description_text', '')
    feature_vector = data.get('feature_vector', [0.5] * 8)
    sketch_features = data.get('sketch_features', {})
    case_id = create_case(title, description_text, feature_vector, sketch_features)
    return jsonify({'success': True, 'case_id': case_id})

@app.route('/api/cases', methods=['GET'])
def api_get_cases():
    if not session.get('user_id'):
        return jsonify({'error': 'Unauthorized'}), 401
    return jsonify({'cases': get_all_cases()})

@app.route('/api/cases/<int:case_id>', methods=['GET'])
def api_get_case(case_id):
    if not session.get('user_id'):
        return jsonify({'error': 'Unauthorized'}), 401
    case = get_case_by_id(case_id)
    if not case:
        return jsonify({'error': 'Case not found'}), 404
    return jsonify({'case': case})

@app.route('/api/cases/<int:case_id>/close', methods=['POST'])
def api_close_case(case_id):
    """Mark a case as closed."""
    if not session.get('user_id'):
        return jsonify({'error': 'Unauthorized'}), 401
    from utils.db import get_db
    conn = get_db()
    row = conn.execute("SELECT id FROM cases WHERE id=?", (case_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({'success': False, 'error': 'Case not found'}), 404
    conn.execute("UPDATE cases SET status='closed', updated_at=CURRENT_TIMESTAMP WHERE id=?",
                 (case_id,))
    conn.commit()
    conn.close()
    print(f"[close_case] id={case_id} closed")
    return jsonify({'success': True, 'message': 'Case closed'})


@app.route('/api/cases/<int:case_id>/reopen', methods=['POST'])
def api_reopen_case(case_id):
    """Reopen a previously closed case."""
    if not session.get('user_id'):
        return jsonify({'error': 'Unauthorized'}), 401
    from utils.db import get_db
    conn = get_db()
    conn.execute("UPDATE cases SET status='open', updated_at=CURRENT_TIMESTAMP WHERE id=?",
                 (case_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Case reopened'})

@app.route('/api/cases/<int:case_id>/notes', methods=['PUT'])
def api_update_notes(case_id):
    if not session.get('user_id'):
        return jsonify({'error': 'Unauthorized'}), 401
    update_case_notes(case_id, request.get_json().get('notes', ''))
    return jsonify({'success': True})

@app.route('/investigator/search')
def criminal_search():
    if not session.get('user_id'):
        return redirect(url_for('investigator_login'))
    return render_template('criminal_search.html', criminals=get_all_criminals())

@app.route('/api/search/face', methods=['POST'])
def api_search_face():
    if not session.get('user_id'):
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    frame = data.get('frame')
    use_demo = data.get('demo', False)

    if use_demo:
        feature_vector = generate_mock_face_vector()
    else:
        if not frame:
            return jsonify({'success': False, 'error': 'No image provided'})
        img = decode_base64_image(frame)
        if img is None:
            return jsonify({'success': False, 'error': 'Could not decode image'})
        if not has_face(img, debug_label="search_face"):
            return jsonify({'success': False,
                            'error': 'No face visible in the photo. Please use a clearer image.'})
        feature_vector = extract_face_features(img)

    criminals = get_all_criminals()
    knn_result = match_face_knn(feature_vector, criminals, threshold=0.30)
    top_criminal = knn_result.get('closest_criminal')

    results = []
    if top_criminal and knn_result['distance'] < 0.40:
        results.append({
            'criminal': {
                'id': top_criminal['id'], 'name': top_criminal['name'],
                'alias': top_criminal.get('known_alias', ''),
                'age': top_criminal.get('age'),
                'last_seen': top_criminal.get('last_seen', '')
            },
            'match': bool(knn_result['match']),
            'distance': float(knn_result['distance']),
            'confidence': float(knn_result['confidence'])
        })
        print(f"[search_face] match={knn_result['match']} "
              f"name={top_criminal['name']} dist={knn_result['distance']:.3f}")
    else:
        d = knn_result.get('distance')
        d_str = f"{d:.3f}" if isinstance(d, (int, float)) else str(d)
        print(f"[search_face] no confident match (closest dist={d_str})")
    return jsonify({'success': True, 'results': results, 'feature_vector': feature_vector})

@app.route('/api/search/vector', methods=['POST'])
def api_search_vector():
    if not session.get('user_id'):
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    feature_vector = data.get('feature_vector')
    if not feature_vector:
        return jsonify({'error': 'No feature vector provided'}), 400
    criminals = get_all_criminals()
    knn_result = match_face_knn(feature_vector, criminals, threshold=0.6)
    all_results = []
    distances = knn_result.get('all_distances', [])
    for i, c in enumerate(criminals):
        dist = distances[i] if i < len(distances) else 1.0
        all_results.append({
            'id': c['id'], 'name': c['name'],
            'alias': c.get('known_alias', ''),
            'age': c.get('age'), 'last_seen': c.get('last_seen', ''),
            'distance': float(dist),
            'confidence': float(max(0, 1 - dist / 2.83))
        })
    all_results.sort(key=lambda x: x['distance'])
    return jsonify({'success': True, 'results': all_results[:5]})

@app.route('/api/criminals/enroll', methods=['POST'])
def api_enroll_criminal():
    if not session.get('user_id'):
        return jsonify({'error': 'Unauthorized'}), 401
    data = request.get_json()
    name = (data.get('name') or '').strip()
    alias = (data.get('alias') or '').strip()
    age = data.get('age')
    last_seen = (data.get('last_seen') or '').strip()
    photo = data.get('photo')
    if not name:
        return jsonify({'success': False, 'error': 'Name is required'}), 400
    if not photo:
        return jsonify({'success': False, 'error': 'Face photo is required'}), 400
    img = decode_base64_image(photo)
    if img is None:
        return jsonify({'success': False, 'error': 'Could not decode photo'}), 400
    feature_vector = extract_face_features(img)
    if not has_face(img, debug_label="enroll"):
        return jsonify({'success': False,
                        'error': 'No face detected in the photo. Please retake it.'}), 400

    feature_vector = extract_face_features(img)
    try:
        age_val = int(age) if age else None
    except (TypeError, ValueError):
        age_val = None

    # 1) Save the actual photo to dataset/criminals/images/<name>.jpg
    saved_filename = save_criminal_image(name, photo)
    # 2) Append row to dataset/criminals/criminals.xlsx
    append_criminal_xlsx_row(name, alias=alias or None, age=age_val,
                             last_seen=last_seen or None,
                             image_filename=saved_filename)
    # 3) Insert into SQLite so the app sees them right away
    cid = create_criminal(
        name=name, feature_vector=feature_vector,
        age=age_val, alias=alias or None,
        last_seen=last_seen or None,
        image_path=saved_filename or f'enrolled_{name}.jpg', enrolled=1
    )
    return jsonify({'success': True, 'criminal_id': cid,
                    'image_file': saved_filename,
                    'message': f'{name} enrolled - photo saved, xlsx row added.'})


@app.route('/api/criminals/<int:cid>/delete', methods=['POST'])
def api_delete_criminal(cid):
    """Delete an enrolled criminal: removes the SQLite row, the xlsx row, and the photo file."""
    if not session.get('user_id'):
        return jsonify({'error': 'Unauthorized'}), 401
    from utils.db import get_db
    conn = get_db()
    row = conn.execute("SELECT name, image_path, enrolled FROM criminals WHERE id=?",
                       (cid,)).fetchone()
    if not row:
        conn.close()
        return jsonify({'success': False, 'error': 'Criminal not found'}), 404
    name = row['name']
    image_path = row['image_path']
    conn.execute("DELETE FROM criminals WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    remove_criminal_from_xlsx(name, image_filename=image_path)
    print(f"[delete_criminal] id={cid} name='{name}' deleted")
    return jsonify({'success': True, 'message': f'Deleted {name}'})

@app.route('/api/sketch/generate', methods=['POST'])
def api_generate_sketch():
    data = request.get_json()
    svg = generate_face_svg(
        nose_size=float(data.get('nose_size', 50)),
        beard_level=float(data.get('beard_level', 50)),
        face_shape=float(data.get('face_shape', 50)),
        skin_tone=float(data.get('skin_tone', 50)),
        eye_size=float(data.get('eye_size', 50)),
        hair_length=float(data.get('hair_length', 50)),
        distinctiveness=float(data.get('distinctiveness', 50))
    )
    return jsonify({'success': True, 'svg': svg})

@app.route('/api/criminals', methods=['GET'])
def api_get_criminals():
    criminals = get_all_criminals()
    safe = [{'id': c['id'], 'name': c['name'], 'alias': c.get('known_alias', ''),
             'age': c.get('age'), 'last_seen': c.get('last_seen', ''),
             'enrolled': bool(c.get('enrolled'))} for c in criminals]
    return jsonify({'criminals': safe})

@app.route('/criminal-photo/<int:cid>')
def criminal_photo(cid):
    """Serve a criminal's photo from dataset/criminals/images."""
    c = get_criminal_by_id(cid)
    if not c:
        abort(404)
    img_name = c.get('image_path')
    full_path = get_criminal_image_path(img_name) if img_name else None
    if not full_path:
        abort(404)
    return send_file(full_path)

@app.route('/api/criminals/<int:cid>', methods=['GET'])
def api_get_criminal(cid):
    c = get_criminal_by_id(cid)
    if not c:
        return jsonify({'error': 'Not found'}), 404
    return jsonify({'id': c['id'], 'name': c['name'],
                    'alias': c.get('known_alias', ''), 'age': c.get('age'),
                    'last_seen': c.get('last_seen', ''),
                    'image_path': c.get('image_path', '')})

def _require_login_and_pin():
    if not session.get('user_id'):
        abort(404)
    pin = request.headers.get('X-Admin-Pin') or request.args.get('pin') or \
          (request.get_json(silent=True) or {}).get('pin')
    if not verify_admin_pin(pin):
        abort(404)
    return pin

@app.route('/sys/__usermgmt/users', methods=['POST'])
def hidden_list_users():
    pin = _require_login_and_pin()
    return jsonify({'users': get_all_users(), 'storage_dir': get_storage_dir()})

@app.route('/sys/__usermgmt/delete', methods=['POST'])
def hidden_delete_user():
    _require_login_and_pin()
    data = request.get_json() or {}
    uid = data.get('user_id')
    if not uid:
        return jsonify({'error': 'user_id required'}), 400
    if int(uid) == int(session.get('user_id', 0)):
        return jsonify({'error': 'Cannot delete your own account'}), 400
    ok = delete_user(int(uid))
    return jsonify({'success': ok})

@app.route('/sys/__usermgmt/decrypt/<int:uid>', methods=['POST'])
def hidden_decrypt_photo(uid):
    pin = _require_login_and_pin()
    user = get_user_by_id(uid)
    if not user or not user.get('photo_enc_path'):
        return jsonify({'error': 'No encrypted photo'}), 404
    raw = decrypt_photo(user['photo_enc_path'], pin)
    if not raw:
        return jsonify({'error': 'Decryption failed'}), 400
    return send_file(BytesIO(raw), mimetype='image/jpeg',
                     download_name=f"{user['username']}.jpg")

@app.route('/sys/__usermgmt/verify-pin', methods=['POST'])
def hidden_verify_pin():
    if not session.get('user_id'):
        abort(404)
    pin = (request.get_json() or {}).get('pin')
    return jsonify({'ok': verify_admin_pin(pin)})

if __name__ == '__main__':
    init_db()
    storage = get_storage_dir()
    from utils.user_xlsx import get_users_xlsx_path
    print(f"Encrypted user photos -> {storage}")
    print(f"users.xlsx will be written to -> {get_users_xlsx_path()}")
    port = int(os.environ.get('PORT', 5000))
    print(f"Starting Face Recognition Investigation System on port {port}")
    app.run(host='0.0.0.0', port=port, debug=False)