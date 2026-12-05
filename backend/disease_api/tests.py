"""
Tests for the disease detection API.

They mock the YOLO model, so they need neither the trained weights nor torch:
    python manage.py test
"""
import io
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from . import views

DETECT_URL = '/api/detect/'


def make_image_bytes(fmt='JPEG', size=(64, 48)):
    buf = io.BytesIO()
    Image.new('RGB', size, (34, 139, 34)).save(buf, format=fmt)
    return buf.getvalue()


def upload(content, name='leaf.jpg', content_type='image/jpeg'):
    return SimpleUploadedFile(name, content, content_type=content_type)


class _Scalar:
    """Mimics a 1-element tensor: supports [0].item() and [0].tolist()."""

    def __init__(self, value):
        self.value = value

    def __getitem__(self, index):
        return self

    def item(self):
        return self.value

    def tolist(self):
        return list(self.value)


def fake_model(raw_detections, names):
    """Build a callable that returns a YOLO-like result for the given boxes."""
    boxes = [
        SimpleNamespace(xyxy=_Scalar(box), conf=_Scalar(conf), cls=_Scalar(cls_id))
        for box, conf, cls_id in raw_detections
    ]
    result = SimpleNamespace(boxes=boxes, names=names)
    return mock.Mock(return_value=[result])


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
            [((1.0, 2.0, 30.0, 40.0), 0.91, 0), ((0.0, 0.0, 5.0, 5.0), 0.05, 1)],
            names={0: 'Apple Scab Leaf', 1: 'Apple leaf'},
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
        image_arg = model.call_args.args[0]
        self.assertIsInstance(image_arg, Image.Image)
        self.assertEqual(image_arg.mode, 'RGB')

    def test_inference_error_is_not_leaked(self):
        model = mock.Mock(side_effect=RuntimeError('secret internal detail'))
        with mock.patch.object(views, 'get_model', return_value=model), \
                self.assertLogs('disease_api.views', level='ERROR'):
            resp = self.client.post(
                DETECT_URL, {'image': upload(make_image_bytes())}, format='multipart')
        self.assertEqual(resp.status_code, 500)
        self.assertNotIn('secret', resp.json()['error'])
