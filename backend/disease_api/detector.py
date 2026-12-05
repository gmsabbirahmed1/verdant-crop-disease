"""
Lightweight YOLO inference with ONNX Runtime.

Runs a model exported with `python export_onnx.py` using only numpy, Pillow
and onnxruntime, so the server does not need torch or Ultralytics. This keeps
memory use low enough for small hosts such as Render's free tier.

The pre- and post-processing mirror Ultralytics' defaults for detection
(letterbox to the model size with grey padding, conf=0.25, class-aware NMS at
IoU 0.7), so predictions match `YOLO('best.pt')(image)`.
"""
import ast
import os

import numpy as np
from PIL import Image

CONF_THRESHOLD = 0.25
IOU_THRESHOLD = 0.7
MAX_DETECTIONS = 300
PAD_COLOR = (114, 114, 114)


def letterbox(image, size):
    """Resize keeping aspect ratio and pad to `size` (h, w). Returns array, scale, (pad_x, pad_y)."""
    target_h, target_w = size
    w, h = image.size
    scale = min(target_w / w, target_h / h)
    new_w, new_h = round(w * scale), round(h * scale)

    resized = image.resize((new_w, new_h), Image.BILINEAR) if (new_w, new_h) != (w, h) else image
    pad_x = (target_w - new_w) / 2
    pad_y = (target_h - new_h) / 2
    left, top = round(pad_x - 0.1), round(pad_y - 0.1)

    canvas = Image.new('RGB', (target_w, target_h), PAD_COLOR)
    canvas.paste(resized, (left, top))
    return np.asarray(canvas), scale, (left, top)


def nms(boxes, scores, iou_threshold):
    """Plain non-maximum suppression. boxes: (N, 4) xyxy. Returns kept indices."""
    order = scores.argsort()[::-1]
    areas = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    keep = []
    while order.size:
        i = order[0]
        keep.append(i)
        xx1 = np.maximum(boxes[i, 0], boxes[order[1:], 0])
        yy1 = np.maximum(boxes[i, 1], boxes[order[1:], 1])
        xx2 = np.minimum(boxes[i, 2], boxes[order[1:], 2])
        yy2 = np.minimum(boxes[i, 3], boxes[order[1:], 3])
        inter = np.clip(xx2 - xx1, 0, None) * np.clip(yy2 - yy1, 0, None)
        iou = inter / (areas[i] + areas[order[1:]] - inter + 1e-9)
        order = order[1:][iou <= iou_threshold]
    return np.array(keep, dtype=int)


def decode(output, names, scale, pad, image_size,
           conf_threshold=CONF_THRESHOLD, iou_threshold=IOU_THRESHOLD,
           max_detections=MAX_DETECTIONS):
    """
    Turn raw YOLO output (1, 4 + num_classes, anchors) into detections in the
    original image's pixel coordinates.
    """
    preds = output[0].T                      # (anchors, 4 + nc)
    class_scores = preds[:, 4:]
    class_ids = class_scores.argmax(axis=1)
    confidences = class_scores[np.arange(len(preds)), class_ids]

    mask = confidences > conf_threshold
    if not mask.any():
        return []
    preds, class_ids, confidences = preds[mask], class_ids[mask], confidences[mask]

    cx, cy, w, h = preds[:, 0], preds[:, 1], preds[:, 2], preds[:, 3]
    boxes = np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], axis=1)

    # Class-aware NMS: offset boxes per class so different classes never overlap.
    offsets = class_ids[:, None].astype(boxes.dtype) * 7680
    keep = nms(boxes + offsets, confidences, iou_threshold)[:max_detections]

    # Undo letterbox: remove padding, then scale back to the original image.
    boxes = boxes[keep]
    boxes[:, [0, 2]] -= pad[0]
    boxes[:, [1, 3]] -= pad[1]
    boxes /= scale
    img_w, img_h = image_size
    boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, img_w)
    boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, img_h)

    return [
        {
            'x1': float(b[0]), 'y1': float(b[1]), 'x2': float(b[2]), 'y2': float(b[3]),
            'confidence': float(confidences[k]),
            'class_name': names[int(class_ids[k])],
        }
        for b, k in zip(boxes, keep)
    ]


class OnnxDetector:
    """Detector backed by an ONNX model exported from Ultralytics YOLO."""

    def __init__(self, path, threads=None):
        import onnxruntime as ort

        options = ort.SessionOptions()
        # Release memory after each run instead of keeping a growing arena, so the
        # process stays small on hosts with ~512 MB of RAM.
        options.enable_cpu_mem_arena = False
        options.enable_mem_pattern = False
        threads = threads or int(os.environ.get('VERDANT_ONNX_THREADS', '0'))
        if threads:
            options.intra_op_num_threads = threads
            options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(path), options, providers=['CPUExecutionProvider'])
        self.input_name = self.session.get_inputs()[0].name
        _, _, height, width = self.session.get_inputs()[0].shape
        self.size = (int(height), int(width))

        meta = self.session.get_modelmeta().custom_metadata_map
        self.names = {int(k): v for k, v in ast.literal_eval(meta['names']).items()}

    def predict(self, image):
        """Detect objects in an RGB PIL image. Returns a list of detection dicts."""
        array, scale, pad = letterbox(image, self.size)
        blob = array.transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        output = self.session.run(None, {self.input_name: blob})[0]
        return decode(output, self.names, scale, pad, image.size)


class UltralyticsDetector:
    """Detector backed by a PyTorch .pt model (needs ultralytics and torch)."""

    def __init__(self, path):
        from ultralytics import YOLO

        self.model = YOLO(str(path))

    def predict(self, image):
        result = self.model(image, verbose=False)[0]
        detections = []
        for box in result.boxes:
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            detections.append({
                'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2,
                'confidence': box.conf[0].item(),
                'class_name': result.names[int(box.cls[0].item())],
            })
        return detections


def load_detector(path):
    """Pick the detector implementation from the model file's extension."""
    if str(path).lower().endswith('.onnx'):
        return OnnxDetector(path)
    return UltralyticsDetector(path)
