
"""SVG composite face sketch generation based on feature vectors."""

def generate_face_svg(nose_size=50, beard_level=50, face_shape=50,
                      skin_tone=50, eye_size=50, hair_length=50,
                      distinctiveness=50):
    """
    Generate an SVG composite face sketch based on feature parameters.
    All inputs are 0-100 scale.
    Returns SVG string.
    """
    # Normalize to 0-1
    ns = nose_size / 100.0
    bl = beard_level / 100.0
    fs = face_shape / 100.0
    st = skin_tone / 100.0
    es = eye_size / 100.0
    hl = hair_length / 100.0
    dist = distinctiveness / 100.0

    # Face dimensions (rounder vs. angular)
    face_w = int(120 + fs * 40)  # 120-160px wide
    face_h = int(150 - fs * 30)  # 120-150px tall (round = shorter)
    cx, cy = 200, 180

    # Skin color (dark to light)
    skin_r = int(100 + st * 130)
    skin_g = int(70 + st * 100)
    skin_b = int(50 + st * 80)
    skin_color = f"rgb({skin_r},{skin_g},{skin_b})"
    skin_dark = f"rgb({max(0,skin_r-30)},{max(0,skin_g-25)},{max(0,skin_b-20)})"

    # Eye dimensions
    eye_rx = int(12 + es * 10)
    eye_ry = int(7 + es * 7)
    eye_y = cy - 20
    left_eye_x = cx - 35
    right_eye_x = cx + 35

    # Nose dimensions
    nose_w = int(15 + ns * 25)
    nose_h = int(20 + ns * 20)
    nose_y = cy + 10

    # Beard (polygon points, varies height based on level)
    beard_h = int(bl * 50)

    # Hair
    hair_length_px = int(hl * 80)

    # Build SVG
    svg_parts = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" viewBox="0 0 400 400">
  <defs>
    <radialGradient id="faceGrad" cx="50%" cy="40%" r="60%">
      <stop offset="0%" style="stop-color:{skin_color};stop-opacity:1" />
      <stop offset="100%" style="stop-color:{skin_dark};stop-opacity:1" />
    </radialGradient>
  </defs>
  <!-- Background -->
  <rect width="400" height="400" fill="#1a1a2e" rx="12"/>
  
  <!-- Grid lines (detective aesthetic) -->
  <line x1="200" y1="80" x2="200" y2="320" stroke="#ffffff10" stroke-width="1"/>
  <line x1="80" y1="180" x2="320" y2="180" stroke="#ffffff10" stroke-width="1"/>
''']

    # Hair (if long enough)
    if hl > 0.1:
        hair_top = cy - face_h // 2 - hair_length_px // 2
        svg_parts.append(f'''  <!-- Hair -->
  <ellipse cx="{cx}" cy="{cy - face_h // 2 + 5}" rx="{face_w // 2 + 5}" ry="{hair_length_px + 20}" 
           fill="#2c1810" stroke="#1a0f08" stroke-width="2"/>
''')

    # Face shape
    svg_parts.append(f'''  <!-- Face -->
  <ellipse cx="{cx}" cy="{cy}" rx="{face_w // 2}" ry="{face_h // 2}" 
           fill="url(#faceGrad)" stroke="{skin_dark}" stroke-width="2"/>
''')

    # Forehead/jaw definition
    jaw_w = int(face_w * 0.6)
    svg_parts.append(f'''  <!-- Jaw definition -->
  <ellipse cx="{cx}" cy="{cy + face_h // 2 - 15}" rx="{jaw_w // 2}" ry="20" 
           fill="{skin_dark}" opacity="0.3"/>
''')

    # Eyes
    svg_parts.append(f'''  <!-- Left Eye -->
  <ellipse cx="{left_eye_x}" cy="{eye_y}" rx="{eye_rx}" ry="{eye_ry}" 
           fill="white" stroke="#333" stroke-width="1.5"/>
  <circle cx="{left_eye_x}" cy="{eye_y}" r="{eye_ry - 2}" fill="#3d2b1f"/>
  <circle cx="{left_eye_x}" cy="{eye_y}" r="{max(1, eye_ry - 5)}" fill="#111"/>
  <circle cx="{left_eye_x + 3}" cy="{eye_y - 2}" r="2" fill="white"/>
  
  <!-- Left Eyebrow -->
  <path d="M {left_eye_x - eye_rx - 3} {eye_y - eye_ry - 8} Q {left_eye_x} {eye_y - eye_ry - 14} {left_eye_x + eye_rx + 3} {eye_y - eye_ry - 8}"
        stroke="#2c1810" stroke-width="3" fill="none" stroke-linecap="round"/>
  
  <!-- Right Eye -->
  <ellipse cx="{right_eye_x}" cy="{eye_y}" rx="{eye_rx}" ry="{eye_ry}" 
           fill="white" stroke="#333" stroke-width="1.5"/>
  <circle cx="{right_eye_x}" cy="{eye_y}" r="{eye_ry - 2}" fill="#3d2b1f"/>
  <circle cx="{right_eye_x}" cy="{eye_y}" r="{max(1, eye_ry - 5)}" fill="#111"/>
  <circle cx="{right_eye_x + 3}" cy="{eye_y - 2}" r="2" fill="white"/>
  
  <!-- Right Eyebrow -->
  <path d="M {right_eye_x - eye_rx - 3} {eye_y - eye_ry - 8} Q {right_eye_x} {eye_y - eye_ry - 14} {right_eye_x + eye_rx + 3} {eye_y - eye_ry - 8}"
        stroke="#2c1810" stroke-width="3" fill="none" stroke-linecap="round"/>
''')

    # Nose
    nose_x = cx
    svg_parts.append(f'''  <!-- Nose -->
  <path d="M {nose_x} {nose_y} 
           C {nose_x - nose_w // 3} {nose_y + nose_h // 2}, {nose_x - nose_w // 2} {nose_y + nose_h}, {nose_x - nose_w // 2} {nose_y + nose_h}
           M {nose_x} {nose_y}
           C {nose_x + nose_w // 3} {nose_y + nose_h // 2}, {nose_x + nose_w // 2} {nose_y + nose_h}, {nose_x + nose_w // 2} {nose_y + nose_h}"
        stroke="{skin_dark}" stroke-width="2" fill="none"/>
  <!-- Nostrils -->
  <ellipse cx="{nose_x - nose_w // 2 + 4}" cy="{nose_y + nose_h}" rx="{nose_w // 5}" ry="4" fill="{skin_dark}" opacity="0.6"/>
  <ellipse cx="{nose_x + nose_w // 2 - 4}" cy="{nose_y + nose_h}" rx="{nose_w // 5}" ry="4" fill="{skin_dark}" opacity="0.6"/>
''')

    # Mouth
    mouth_y = nose_y + nose_h + 20
    svg_parts.append(f'''  <!-- Mouth -->
  <path d="M {cx - 25} {mouth_y} Q {cx} {mouth_y + 10} {cx + 25} {mouth_y}" 
        stroke="{skin_dark}" stroke-width="2.5" fill="none" stroke-linecap="round"/>
  <path d="M {cx - 18} {mouth_y + 2} Q {cx} {mouth_y - 4} {cx + 18} {mouth_y + 2}" 
        stroke="{skin_dark}" stroke-width="1" fill="none" opacity="0.4"/>
''')

    # Ears
    ear_y = cy
    ear_rx, ear_ry = 12, 22
    svg_parts.append(f'''  <!-- Ears -->
  <ellipse cx="{cx - face_w // 2 - 5}" cy="{ear_y}" rx="{ear_rx}" ry="{ear_ry}" 
           fill="{skin_color}" stroke="{skin_dark}" stroke-width="1.5"/>
  <ellipse cx="{cx + face_w // 2 + 5}" cy="{ear_y}" rx="{ear_rx}" ry="{ear_ry}" 
           fill="{skin_color}" stroke="{skin_dark}" stroke-width="1.5"/>
''')

    # Beard
    if bl > 0.1:
        beard_opacity = min(1.0, bl)
        beard_color = "#2c1810"
        jaw_bottom = cy + face_h // 2
        svg_parts.append(f'''  <!-- Beard -->
  <path d="M {cx - face_w // 2 + 15} {jaw_bottom - 20} 
           Q {cx - face_w // 3} {jaw_bottom + beard_h // 2}
           {cx} {jaw_bottom + beard_h}
           Q {cx + face_w // 3} {jaw_bottom + beard_h // 2}
           {cx + face_w // 2 - 15} {jaw_bottom - 20}" 
        fill="{beard_color}" opacity="{beard_opacity * 0.8}" stroke="none"/>
  <!-- Mustache -->
  <path d="M {cx - 22} {mouth_y - 3} Q {cx - 10} {mouth_y - 10} {cx} {mouth_y - 5} Q {cx + 10} {mouth_y - 10} {cx + 22} {mouth_y - 3}"
        fill="{beard_color}" opacity="{max(0.2, bl * 0.7)}" stroke="none"/>
''')

    # Scar (if distinctiveness is high)
    if dist > 0.7:
        scar_x = left_eye_x + 5
        scar_y1 = eye_y - 10
        scar_y2 = eye_y + 15
        svg_parts.append(f'''  <!-- Scar -->
  <line x1="{scar_x}" y1="{scar_y1}" x2="{scar_x + 5}" y2="{scar_y2}"
        stroke="#8B0000" stroke-width="2" stroke-linecap="round" opacity="0.8"/>
''')

    # Labels/annotations (detective aesthetic)
    svg_parts.append(f'''  <!-- Detective annotations -->
  <text x="10" y="390" font-family="monospace" font-size="10" fill="#00ff88" opacity="0.7">
    COMPOSITE SKETCH | CASE FILE | CLASSIFIED
  </text>
  <text x="300" y="390" font-family="monospace" font-size="10" fill="#ff6b35" opacity="0.7">
    FV-{int(ns*100):03d}-{int(bl*100):03d}
  </text>
  
  <!-- Corner marks -->
  <path d="M 10 10 L 30 10 M 10 10 L 10 30" stroke="#00ff88" stroke-width="1.5" opacity="0.5"/>
  <path d="M 390 10 L 370 10 M 390 10 L 390 30" stroke="#00ff88" stroke-width="1.5" opacity="0.5"/>
  <path d="M 10 390 L 30 390 M 10 390 L 10 370" stroke="#00ff88" stroke-width="1.5" opacity="0.5"/>
  <path d="M 390 390 L 370 390 M 390 390 L 390 370" stroke="#00ff88" stroke-width="1.5" opacity="0.5"/>
</svg>''')

    return ''.join(svg_parts)
