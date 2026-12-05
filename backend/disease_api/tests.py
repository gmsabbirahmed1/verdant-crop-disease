"""
Tests for the disease detection API.

They mock the YOLO model, so they need neither the trained weights nor torch:
    python manage.py test
"""
import io
from pathlib import Path
from unittest import mock, skipUnless

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from . import detector, views

DETECT_URL = '/api/detect/'


def make_image_bytes(fmt='JPEG', size=(64, 48)):
    buf = io.BytesIO()
    Image.new('RGB', size, (34, 139, 34)).save(buf, format=fmt)
    return buf.getvalue()


def upload(content, name='leaf.jpg', content_type='image/jpeg'):
    return SimpleUploadedFile(name, content, content_type=content_type)


def fake_model(raw_detections):
    """A detector whose predict() returns the given (box, confidence, class name) tuples."""
    detections = [
        {'x1': b[0], 'y1': b[1], 'x2': b[2], 'y2': b[3], 'confidence': conf, 'class_name': name}
        for b, conf, name in raw_detections
    ]
    return mock.Mock(**{'predict.return_value': detections})


class PostprocessTests(SimpleTestCase):
    def det(self, name, conf, box=(0, 0, 100, 100)):
        x1, y1, x2, y2 = box
        return {'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2, 'confidence': conf, 'class_name': name}

    def test_drops_low_confidence(self):
        out = views.postprocess_detections([self.det('Apple Scab Leaf', 0.05)])
        self.assertEqual(out, [])

    def test_maps_display_names(self):
        out = views.postprocess_detections([self.det('Tomato leaf yellow virus', 0.9)])
        self.assertEqual(out[0]['class_name'], 'Tomato Yellow Leaf Curl Virus')

    def test_merges_overlapping_same_disease_across_species(self):
        out = views.postprocess_detections([
            self.det('Potato leaf late blight', 0.6, (0, 0, 100, 100)),
            self.det('Tomato leaf late blight', 0.8, (10, 10, 110, 110)),
        ])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]['class_name'], 'Late Blight')
        self.assertEqual(out[0]['confidence'], 0.8)
        self.assertEqual((out[0]['x1'], out[0]['x2']), (0, 110))

    def test_keeps_separate_boxes_that_do_not_overlap(self):
        out = views.postprocess_detections([
            self.det('Apple Scab Leaf', 0.5, (0, 0, 10, 10)),
            self.det('Apple Scab Leaf', 0.7, (200, 200, 260, 260)),
        ])
        self.assertEqual([d['confidence'] for d in out], [0.7, 0.5])

    def test_unknown_class_is_title_cased(self):
        out = views.postprocess_detections([self.det('some_new class', 0.9)])
        self.assertEqual(out[0]['class_name'], 'Some New Class')


class FrontendServingTests(SimpleTestCase):
    def test_site_root_serves_frontend(self):
        resp = self.client.get('/')
        self.assertEqual(resp.status_code, 200)
        body = b''.join(resp.streaming_content) if resp.streaming else resp.content
        self.assertIn(b'<script src="app.js">', body)


class DetectViewTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()
        views._model = None

    def tearDown(self):
        views._model = None

    def test_missing_image_returns_400(self):
        resp = self.client.post(DETECT_URL, {}, format='multipart')
        self.assertEqual(resp.status_code, 400)

    def test_non_image_returns_400(self):
        resp = self.client.post(
            DETECT_URL, {'image': upload(b'not an image', 'x.jpg')}, format='multipart')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('not a valid image', resp.json()['error'])

    def test_unsupported_format_returns_400(self):
        resp = self.client.post(
            DETECT_URL, {'image': upload(make_image_bytes('GIF'), 'x.gif', 'image/gif')},
            format='multipart')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('Unsupported', resp.json()['error'])

    @override_settings(VERDANT_MAX_UPLOAD_BYTES=100)
    def test_too_large_returns_400(self):
        resp = self.client.post(
            DETECT_URL, {'image': upload(make_image_bytes())}, format='multipart')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('too large', resp.json()['error'])

    @override_settings(VERDANT_MODEL_PATH=Path('does/not/exist/best.pt'))
    def test_missing_model_returns_503_without_fallback(self):
        resp = self.client.post(
            DETECT_URL, {'image': upload(make_image_bytes())}, format='multipart')
        self.assertEqual(resp.status_code, 503)

    def test_successful_detection(self):
        model = fake_model(
            [((1.0, 2.0, 30.0, 40.0), 0.91, 'Apple Scab Leaf'), ((0.0, 0.0, 5.0, 5.0), 0.05, 'Apple leaf')],
        )
        with mock.patch.object(views, 'get_model', return_value=model):
            resp = self.client.post(
                DETECT_URL, {'image': upload(make_image_bytes('PNG'), 'leaf.png', 'image/png')},
                format='multipart')

        self.assertEqual(resp.status_code, 200)
        detections = resp.json()['detections']
        self.assertEqual(len(detections), 1)  # the 5% box is filtered out
        self.assertEqual(detections[0]['class_name'], 'Apple Scab')
        self.assertAlmostEqual(detections[0]['confidence'], 0.91)
        # The model receives an in-memory RGB image, not a file path.
        image_arg = model.predict.call_args.args[0]
        self.assertIsInstance(image_arg, Image.Image)
        self.assertEqual(image_arg.mode, 'RGB')

    def test_inference_error_is_not_leaked(self):
        model = mock.Mock(**{'predict.side_effect': RuntimeError('secret internal detail')})
        with mock.patch.object(views, 'get_model', return_value=model), \
                self.assertLogs('disease_api.views', level='ERROR'):
            resp = self.client.post(
                DETECT_URL, {'image': upload(make_image_bytes())}, format='multipart')
        self.assertEqual(resp.status_code, 500)
        self.assertNotIn('secret', resp.json()['error'])


class OnnxDecodeTests(SimpleTestCase):
    """Post-processing of raw YOLO output, without a real model."""

    names = {0: 'Apple Scab Leaf', 1: 'Corn rust leaf'}

    def raw_output(self, rows):
        """rows: (cx, cy, w, h, score_class0, score_class1) in model-input pixels."""
        import numpy as np

        return np.array(rows, dtype=np.float32).T[None]  # (1, 6, anchors)

    def test_letterbox_pads_to_model_size(self):
        array, scale, pad = detector.letterbox(Image.new('RGB', (1280, 640)), (640, 640))
        self.assertEqual(array.shape, (640, 640, 3))
        self.assertEqual(scale, 0.5)
        self.assertEqual(pad, (0, 160))

    def test_boxes_are_mapped_back_to_original_image(self):
        # Original 1280x640 image -> scale 0.5, 160 px padding top and bottom.
        out = self.raw_output([(320, 320, 100, 50, 0.9, 0.1)])
        dets = detector.decode(out, self.names, 0.5, (0, 160), (1280, 640))
        self.assertEqual(len(dets), 1)
        d = dets[0]
        self.assertEqual(d['class_name'], 'Apple Scab Leaf')
        self.assertAlmostEqual(d['confidence'], 0.9, places=5)
        self.assertEqual([round(d[k]) for k in ('x1', 'y1', 'x2', 'y2')], [540, 270, 740, 370])

    def test_below_threshold_is_dropped(self):
        out = self.raw_output([(320, 320, 100, 50, 0.2, 0.1)])
        self.assertEqual(detector.decode(out, self.names, 1.0, (0, 0), (640, 640)), [])

    def test_nms_keeps_best_overlapping_box_per_class(self):
        out = self.raw_output([
            (320, 320, 100, 100, 0.9, 0.0),   # kept
            (322, 322, 100, 100, 0.8, 0.0),   # same class, overlaps -> suppressed
            (321, 321, 100, 100, 0.0, 0.7),   # other class, same place -> kept
        ])
        dets = detector.decode(out, self.names, 1.0, (0, 0), (640, 640))
        self.assertEqual(sorted((d['class_name'], round(d['confidence'], 2)) for d in dets),
                         [('Apple Scab Leaf', 0.9), ('Corn rust leaf', 0.7)])


TRAINED_ONNX = Path(__file__).resolve().parent.parent / 'model' / 'best.onnx'
SAMPLE_LEAF = (Path(__file__).resolve().parents[2] / 'archive' / 'test' / 'images'
               / '4_apple_rust2_19011_matt_bertone_jpg.rf.246161a571287d77d3e10c3b6109ead0.jpg')


@skipUnless(TRAINED_ONNX.exists() and SAMPLE_LEAF.exists(), 'trained ONNX model or sample image missing')
class TrainedModelSmokeTest(SimpleTestCase):
    def test_detects_apple_rust(self):
        model = detector.OnnxDetector(TRAINED_ONNX, threads=1)
        dets = model.predict(Image.open(SAMPLE_LEAF).convert('RGB'))
        top = max(dets, key=lambda d: d['confidence'])
        self.assertEqual(top['class_name'], 'Apple rust leaf')
