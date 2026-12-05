import logging
import threading

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


# ============================================================
# Model loading
# ============================================================

class ModelNotAvailable(RuntimeError):
    """Raised when the trained disease model weights cannot be found."""


_model = None
_model_lock = threading.Lock()


def get_model():
    """
    Load the trained YOLO model once, on first use.

    There is deliberately no fallback to a generic pretrained model: a COCO
    model would report objects like "person" or "cup" as crop diseases.
    """
    global _model
    if _model is not None:
        return _model

    with _model_lock:
        if _model is None:
            model_path = settings.VERDANT_MODEL_PATH
            if not model_path.exists():
                raise ModelNotAvailable(
                    f"Trained model weights not found at {model_path}. "
                    "Train one with `python train.py` or download best.pt "
                    "(see README), or set VERDANT_MODEL_PATH."
                )
            # Imported here so the API (and its tests) start without loading torch.
            from ultralytics import YOLO

            logger.info("Loading YOLO model from %s", model_path)
            _model = YOLO(str(model_path))
    return _model


# ============================================================
# Post-processing: Merge similar / confusing disease classes
# ============================================================

# Maps raw model class names (lowercase) → canonical disease group name.
# Diseases caused by the same pathogen across different plants are merged.
DISEASE_MERGE_MAP = {
    # Late blight (Phytophthora infestans) — identical across potato & tomato
    'potato leaf late blight':  'Late Blight',
    'tomato leaf late blight':  'Late Blight',

    # Early blight (Alternaria solani) — identical across potato & tomato
    'potato leaf early blight': 'Early Blight',
    'tomato early blight leaf': 'Early Blight',

    # Soyabean vs Soybean (duplicate naming in dataset)
    'soyabean leaf':            'Soybean Leaf (Healthy)',
    'soybean leaf':             'Soybean Leaf (Healthy)',
}

# Friendly display names for all classes (optional overrides)
DISPLAY_NAMES = {
    'apple scab leaf':                       'Apple Scab',
    'apple leaf':                            'Apple Leaf (Healthy)',
    'apple rust leaf':                       'Apple Rust',
    'bell_pepper leaf spot':                 'Bell Pepper Leaf Spot',
    'bell_pepper leaf':                      'Bell Pepper Leaf (Healthy)',
    'blueberry leaf':                        'Blueberry Leaf (Healthy)',
    'cherry leaf':                           'Cherry Leaf (Healthy)',
    'corn gray leaf spot':                   'Corn Gray Leaf Spot',
    'corn leaf blight':                      'Corn Leaf Blight',
    'corn rust leaf':                        'Corn Rust',
    'peach leaf':                            'Peach Leaf (Healthy)',
    'potato leaf':                           'Potato Leaf (Healthy)',
    'raspberry leaf':                        'Raspberry Leaf (Healthy)',
    'squash powdery mildew leaf':            'Squash Powdery Mildew',
    'strawberry leaf':                       'Strawberry Leaf (Healthy)',
    'tomato septoria leaf spot':             'Tomato Septoria Leaf Spot',
    'tomato leaf bacterial spot':            'Tomato Bacterial Spot',
    'tomato leaf mosaic virus':              'Tomato Mosaic Virus',
    'tomato leaf yellow virus':              'Tomato Yellow Leaf Curl Virus',
    'tomato leaf':                           'Tomato Leaf (Healthy)',
    'tomato mold leaf':                      'Tomato Leaf Mold',
    'tomato two spotted spider mites leaf':  'Tomato Spider Mites',
    'grape leaf black rot':                  'Grape Black Rot',
    'grape leaf':                            'Grape Leaf (Healthy)',
}

# Minimum confidence to keep a detection (filter noise)
MIN_CONFIDENCE = 0.15


def _get_canonical_name(raw_class_name):
    """Return the canonical (merged) display name for a raw model class."""
    key = raw_class_name.lower().strip()
    # Check merge map first (handles cross-species duplicates)
    if key in DISEASE_MERGE_MAP:
        return DISEASE_MERGE_MAP[key]
    # Then check display names
    if key in DISPLAY_NAMES:
        return DISPLAY_NAMES[key]
    # Fallback: title-case the raw name
    return raw_class_name.replace('_', ' ').title()


def _boxes_overlap(a, b, iou_threshold=0.3):
    """Check if two bounding boxes overlap significantly (IoU >= threshold)."""
    x1 = max(a['x1'], b['x1'])
    y1 = max(a['y1'], b['y1'])
    x2 = min(a['x2'], b['x2'])
    y2 = min(a['y2'], b['y2'])
    
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    if inter == 0:
        return False
    
    area_a = (a['x2'] - a['x1']) * (a['y2'] - a['y1'])
    area_b = (b['x2'] - b['x1']) * (b['y2'] - b['y1'])
    union = area_a + area_b - inter
    
    return (inter / union) >= iou_threshold if union > 0 else False


def _merge_box(a, b):
    """Return the union bounding box of two detections."""
    return {
        'x1': min(a['x1'], b['x1']),
        'y1': min(a['y1'], b['y1']),
        'x2': max(a['x2'], b['x2']),
        'y2': max(a['y2'], b['y2']),
    }


def postprocess_detections(detections):
    """
    Post-process raw YOLO detections:
    1. Filter out low-confidence noise
    2. Normalize class names to canonical forms
    3. Merge overlapping detections of the same disease group
    """
    if not detections:
        return detections

    # Step 1: Filter low confidence
    filtered = [d for d in detections if d['confidence'] >= MIN_CONFIDENCE]

    # Step 2: Add canonical names
    for d in filtered:
        d['class_name'] = _get_canonical_name(d['class_name'])

    # Step 3: Merge overlapping detections with the same canonical name
    merged = []
    used = set()

    # Sort by confidence descending so we keep the best detection
    filtered.sort(key=lambda d: d['confidence'], reverse=True)

    for i, det_a in enumerate(filtered):
        if i in used:
            continue

        current = dict(det_a)  # copy

        for j in range(i + 1, len(filtered)):
            if j in used:
                continue

            det_b = filtered[j]

            # Same disease group AND overlapping boxes → merge
            if det_a['class_name'] == det_b['class_name'] and _boxes_overlap(current, det_b):
                box = _merge_box(current, det_b)
                current.update(box)
                # Keep the higher confidence
                current['confidence'] = max(current['confidence'], det_b['confidence'])
                used.add(j)

        used.add(i)
        merged.append(current)

    # Sort final results: highest confidence first
    merged.sort(key=lambda d: d['confidence'], reverse=True)

    return merged


def load_upload_as_image(file_obj):
    """
    Validate an uploaded file and return it as an RGB PIL image.

    Returns (image, None) on success or (None, error_message) on failure.
    The upload is read from memory; nothing is written to disk.
    """
    max_bytes = settings.VERDANT_MAX_UPLOAD_BYTES
    if file_obj.size > max_bytes:
        return None, f'Image is too large (max {max_bytes // (1024 * 1024)} MB).'

    try:
        # verify() catches truncated/corrupt files but leaves the image unusable,
        # so open it a second time for the real decode.
        with Image.open(file_obj) as probe:
            fmt = probe.format
            probe.verify()
        if fmt not in settings.VERDANT_ALLOWED_IMAGE_FORMATS:
            return None, 'Unsupported image type. Use JPEG, PNG, WEBP or BMP.'

        file_obj.seek(0)
        image = Image.open(file_obj)
        # Apply the EXIF rotation so box coordinates match what the browser shows.
        image = ImageOps.exif_transpose(image).convert('RGB')
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        return None, 'The uploaded file is not a valid image.'

    return image, None


def run_inference(model, image):
    """Run the model on a PIL image and return raw detections as dicts."""
    results = model(image, verbose=False)

    detections = []
    if len(results) > 0:
        result = results[0]
        for box in result.boxes:
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            detections.append({
                'x1': x1,
                'y1': y1,
                'x2': x2,
                'y2': y2,
                'confidence': box.conf[0].item(),
                'class_name': result.names[int(box.cls[0].item())],
            })
    return detections


class DetectDiseaseView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request, *args, **kwargs):
        file_obj = request.FILES.get('image')
        if file_obj is None:
            return Response({'error': 'No image provided'}, status=400)

        image, error = load_upload_as_image(file_obj)
        if error:
            return Response({'error': error}, status=400)

        try:
            model = get_model()
        except ModelNotAvailable as exc:
            logger.error('%s', exc)
            return Response(
                {'error': 'The disease detection model is not installed on the server.'},
                status=503,
            )

        try:
            detections = run_inference(model, image)
        except Exception:
            logger.exception('Inference failed')
            return Response({'error': 'Failed to analyse the image.'}, status=500)

        # Post-process: merge similar classes, filter noise
        return Response({'detections': postprocess_detections(detections)})
