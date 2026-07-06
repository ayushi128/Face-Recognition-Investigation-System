"""AI feature extraction - converts text description to feature vector."""

FEATURE_DIM = 10

FEATURE_KEYWORDS = {
    0: {'large': 0.9, 'big': 0.85, 'broad': 0.8, 'wide': 0.75, 'small': 0.1, 'tiny': 0.05, 'narrow': 0.2, 'thin': 0.15, 'medium': 0.5, 'normal': 0.5},
    1: {'beard': 0.8, 'bearded': 0.85, 'stubble': 0.5, 'mustache': 0.4, 'facial hair': 0.7, 'clean shaven': 0.05, 'shaved': 0.05, 'no beard': 0.05, 'full beard': 0.95, 'heavy beard': 0.9},
    2: {'round': 0.9, 'circular': 0.85, 'chubby': 0.8, 'full': 0.7, 'sharp': 0.1, 'angular': 0.1, 'square': 0.2, 'oval': 0.6, 'heart': 0.4},
    3: {'dark skin': 0.1, 'brown skin': 0.3, 'tan': 0.5, 'light skin': 0.8, 'fair': 0.9, 'pale': 0.95},
    4: {'young': 0.1, 'teen': 0.05, 'teenager': 0.05, 'middle aged': 0.5, 'middle-aged': 0.5, 'old': 0.9, 'elderly': 0.95, 'senior': 0.9, 'young adult': 0.2},
    5: {'bald': 0.0, 'shaved head': 0.05, 'short hair': 0.2, 'cropped': 0.15, 'medium hair': 0.5, 'shoulder length': 0.7, 'long hair': 0.9, 'very long': 0.95},
    6: {'narrow eyes': 0.1, 'squinting': 0.15, 'small eyes': 0.1, 'wide eyes': 0.9, 'large eyes': 0.85, 'big eyes': 0.8},
    7: {'scar': 0.8, 'tattoo': 0.9, 'mole': 0.7, 'birthmark': 0.75, 'distinctive': 0.8, 'unusual': 0.7, 'plain': 0.1, 'ordinary': 0.1, 'average': 0.2},
    8: {'sharp': 0.9, 'high contrast': 0.85, 'clear': 0.8, 'blurry': 0.1, 'soft focus': 0.2, 'vivid': 0.85, 'dull': 0.2},
    9: {'colorful': 0.9, 'vibrant': 0.85, 'saturated': 0.8, 'pale': 0.15, 'washed out': 0.1, 'neutral': 0.5, 'tanned': 0.6},
}

def text_to_feature_vector(description_text):
    if not description_text:
        return [0.5] * FEATURE_DIM
    text_lower = description_text.lower()
    vector = [0.5] * FEATURE_DIM
    for dim, keywords in FEATURE_KEYWORDS.items():
        best_val, best_len = None, 0
        for kw, val in keywords.items():
            if kw in text_lower and len(kw) > best_len:
                best_val, best_len = val, len(kw)
        if best_val is not None:
            vector[dim] = best_val
    return vector

def combine_features(slider_features, text_features, weights=(0.6, 0.4)):
    sw, tw = weights
    return [sw * s + tw * t for s, t in zip(slider_features, text_features)]

def sliders_to_feature_vector(nose_size, beard_level, face_shape, skin_tone=0.5, age_est=0.5,
                               hair_length=0.5, eye_size=0.5, distinctiveness=0.5,
                               sharpness=0.5, saturation=0.5):
    return [
        nose_size / 100,
        beard_level / 100,
        face_shape / 100,
        skin_tone / 100,
        age_est / 100,
        hair_length / 100,
        eye_size / 100,
        distinctiveness / 100,
        sharpness / 100,
        saturation / 100,
    ]