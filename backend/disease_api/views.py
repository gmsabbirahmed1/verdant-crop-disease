from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.core.files.storage import default_storage
import os
from ultralytics import YOLO

# Create model directory if it doesn't exist
MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'model')
os.makedirs(MODEL_DIR, exist_ok=True)

# Load the YOLO model (using small model for testing if best.pt doesn't exist)
MODEL_PATH = os.path.join(MODEL_DIR, 'best.pt')

if os.path.exists(MODEL_PATH):
    print(f"Loading custom YOLO model from {MODEL_PATH}")
    model = YOLO(MODEL_PATH)
else:
    print(f"Warning: Custom model not found at {MODEL_PATH}. Loading yolov8n.pt for testing.")
    model = YOLO('yolov8n.pt')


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


class DetectDiseaseView(APIView):
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request, *args, **kwargs):
        if 'image' not in request.data:
            return Response({'error': 'No image provided'}, status=400)
            
        file_obj = request.data['image']
        
        # Save temporarily
        file_name = default_storage.save(file_obj.name, file_obj)
        file_path = default_storage.path(file_name)
        
        try:
            # Run inference
            results = model(file_path)
            
            detections = []
            if len(results) > 0:
                result = results[0]
                boxes = result.boxes
                
                for box in boxes:
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    conf = box.conf[0].item()
                    cls_id = int(box.cls[0].item())
                    class_name = result.names[cls_id]
                    
                    detections.append({
                        'x1': x1,
                        'y1': y1,
                        'x2': x2,
                        'y2': y2,
                        'confidence': conf,
                        'class_name': class_name
                    })

            # Post-process: merge similar classes, filter noise
            detections = postprocess_detections(detections)
                    
            return Response({'detections': detections})
        except Exception as e:
            return Response({'error': str(e)}, status=500)
        finally:
            # Clean up
            if os.path.exists(file_path):
                os.remove(file_path)

