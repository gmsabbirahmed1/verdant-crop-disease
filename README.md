# Verdant: Crop Disease Detection 🌿

Verdant detects crop diseases from a photo of a leaf. Upload an image and it marks each
affected leaf, names the most likely disease with a confidence score, and suggests a treatment.
It uses a YOLO11 model fine-tuned on real-world field photos, served by a Django API with a
dark, glassmorphism-styled web interface.

**Live demo: [verdant-crop-disease.onrender.com](https://verdant-crop-disease.onrender.com)**

> The demo runs on Render's free plan. It sleeps after about 15 minutes without visitors, so the
> first visit may take about a minute to wake up, and each image then takes a few seconds.

## Features

- **Disease detection:** recognises 30 leaf classes across 13 plants: 18 diseases and
  12 healthy leaves (Soybean appears twice in the dataset, as "Soyabean" and "Soybean").
- **Bounding boxes:** marks each detected leaf on the image with its label and confidence.
- **Primary diagnosis:** highlights the most probable disease and lists other possibilities.
- **Treatment tips:** a recommended action for each detected disease.
- **Clean results:** merges the same disease seen on different crops (for example potato and
  tomato late blight) and filters out low-confidence noise.
- **Lightweight serving:** the model runs with ONNX Runtime (no PyTorch needed), using about
  200 MB of memory, small enough for free hosting.

## Supported plants

Apple 🍎 · Bell Pepper 🫑 · Blueberry 🫐 · Cherry 🍒 · Corn 🌽 · Grape 🍇 · Peach 🍑 ·
Potato 🥔 · Raspberry · Soybean 🫘 · Squash 🎃 · Strawberry 🍓 · Tomato 🍅

## Model performance

| | |
|---|---|
| Architecture | Ultralytics YOLO11m (medium, 20M parameters), 640 × 640 input |
| Training data | PlantDoc: 1,979 training and 347 validation images |
| Training | Up to 150 epochs with a cosine learning rate and early stopping; best epoch 50, stopped at 80. About 36 minutes on an NVIDIA RTX 5070 |

### Accuracy on the test split

Measured on the **held-out test split**: 239 images that were not used for training or for
choosing the best epoch.

| Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|
| 0.610 | 0.562 | **0.609** | 0.481 |

PlantDoc consists of photos taken in real conditions (cluttered backgrounds, several leaves,
varied lighting), so it is much harder than lab datasets such as PlantVillage, where leaves are
photographed alone on a plain background.

<details>
<summary><b>Per-class results</b> (27 classes in the test split, sorted by mAP50)</summary>

| Class | Test images | Labelled leaves | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|---|---|
| Corn rust leaf | 10 | 10 | 0.813 | 0.900 | **0.972** | 0.845 |
| grape leaf | 8 | 8 | 0.881 | 0.926 | **0.967** | 0.829 |
| grape leaf black rot | 12 | 15 | 0.858 | 0.806 | **0.940** | 0.771 |
| Strawberry leaf | 8 | 30 | 0.743 | 1.000 | **0.904** | 0.770 |
| Peach leaf | 9 | 10 | 0.674 | 0.829 | **0.881** | 0.730 |
| Corn leaf blight | 12 | 12 | 0.810 | 0.711 | **0.856** | 0.748 |
| Raspberry leaf | 7 | 17 | 0.741 | 0.844 | **0.839** | 0.733 |
| Apple rust leaf | 10 | 11 | 0.717 | 0.636 | **0.743** | 0.602 |
| Cherry leaf | 10 | 19 | 0.864 | 0.667 | **0.738** | 0.569 |
| Soyabean leaf | 8 | 20 | 0.526 | 0.650 | **0.738** | 0.648 |
| Apple leaf | 9 | 10 | 0.804 | 0.700 | **0.692** | 0.518 |
| Squash Powdery mildew leaf | 8 | 8 | 0.648 | 0.750 | **0.684** | 0.607 |
| Apple Scab Leaf | 10 | 13 | 0.631 | 0.538 | **0.635** | 0.475 |
| Blueberry leaf | 11 | 22 | 0.865 | 0.292 | **0.618** | 0.427 |
| Tomato leaf | 6 | 42 | 0.648 | 0.619 | **0.592** | 0.308 |
| Tomato leaf mosaic virus | 10 | 14 | 0.477 | 0.523 | **0.576** | 0.438 |
| Tomato leaf yellow virus | 10 | 36 | 0.858 | 0.389 | **0.569** | 0.354 |
| Bell_pepper leaf | 9 | 15 | 0.512 | 0.200 | **0.472** | 0.323 |
| Potato leaf late blight | 8 | 17 | 0.581 | 0.328 | **0.462** | 0.378 |
| Tomato leaf bacterial spot | 8 | 27 | 0.615 | 0.356 | **0.447** | 0.324 |
| Tomato Septoria leaf spot | 11 | 24 | 0.343 | 0.292 | **0.364** | 0.231 |
| Potato leaf | 8 | 10 | 0.297 | 0.400 | **0.320** | 0.261 |
| Corn Gray leaf spot | 4 | 4 | 0.281 | 0.500 | **0.311** | 0.244 |
| Tomato mold leaf | 6 | 16 | 0.294 | 0.188 | **0.298** | 0.228 |
| Bell_pepper leaf spot | 8 | 11 | 0.289 | 0.407 | **0.285** | 0.231 |
| Tomato leaf late blight | 9 | 14 | 0.322 | 0.500 | **0.279** | 0.209 |
| Tomato Early blight leaf | 9 | 19 | 0.384 | 0.211 | **0.251** | 0.184 |

Three classes have no examples in the test split, so they are not scored: Potato leaf early
blight, Soybean leaf (the same plant as "Soyabean leaf"), and Tomato two spotted spider mites leaf.

</details>

**Where it does well:** corn rust and blight, grape, strawberry, peach, raspberry and apple
(mAP50 0.70–0.97).
**Where it struggles:** telling the tomato diseases apart (early blight, late blight, leaf mold,
Septoria), bell pepper leaf spot, and corn gray leaf spot (mAP50 0.25–0.36). These classes look
alike, and some have very few test examples (corn gray leaf spot has 4).

### Speed and memory

| Setup | Time per image |
|---|---|
| NVIDIA RTX 5070, PyTorch | about 7 ms (6 ms model + 1.3 ms pre/post-processing) |
| Desktop CPU, ONNX Runtime, 1 thread | about 0.5 s |
| Render free plan (live demo), ONNX Runtime | about 6 s per image (about 12 s for the first request after a start; waking from sleep takes about 1 minute more) |

The ONNX model used for serving gives the same top diagnosis as the PyTorch model on all 40
test images compared (confidence within 0.3% on average). The server uses about 190 MB of
memory at rest and peaks around 340 MB while analysing an image, which fits the free plan's
512 MB.

## How it works

```
Browser (frontend/)  --POST image-->  Django REST API (/api/detect/)
                                         1. validate the upload (type, size)
                                         2. letterbox to 640 x 640
                                         3. YOLO11m via ONNX Runtime
                                         4. confidence filter + non-max suppression
                                         5. merge equivalent diseases, friendly names
                     <--JSON boxes-----
draws boxes, diagnosis card and treatment tips
```

Django serves the frontend too (via WhiteNoise), so the whole app runs at a single URL.

## Project structure

```
backend/
  backend/            Django settings and URLs
  disease_api/
    views.py          upload validation, API endpoint, result post-processing
    detector.py       ONNX Runtime inference (pre/post-processing, NMS)
    tests.py          unit tests (no model or server needed)
  model/best.onnx     trained model used by the app
  train.py            train a model on the dataset (GPU auto-detected)
  export_onnx.py      export best.pt to best.onnx for serving
  requirements.txt        runtime dependencies (no torch)
  requirements-train.txt  training/export dependencies (torch, ultralytics)
frontend/             static HTML, CSS and JavaScript interface
archive/              PlantDoc dataset (images + YOLO labels, data.yaml)
render.yaml           one-click deployment on Render
Dockerfile            container image for any Docker host
```

## Run it locally

Requires **Python 3.12 or newer**.

```bash
cd backend
python -m venv venv
# Windows:     venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

Start the server in development mode:

```bash
# Windows (PowerShell)
$env:DJANGO_DEBUG = "1"
# macOS/Linux
export DJANGO_DEBUG=1

python manage.py runserver
```

Open **http://127.0.0.1:8000/**, then drag a leaf photo onto the page. You can try images
from `archive/test/images/`.

You can also open `frontend/index.html` directly or serve it with a tool such as VS Code
Live Server (port 5500). The page then calls the API at `http://localhost:8000`.

## API

`POST /api/detect/` with a multipart form field named `image` (JPEG, PNG, WEBP or BMP, up to 10 MB).

```bash
curl -F "image=@leaf.jpg" http://127.0.0.1:8000/api/detect/
```

```json
{
  "detections": [
    {"x1": 18.8, "y1": 60.6, "x2": 413.3, "y2": 341.3,
     "confidence": 0.858, "class_name": "Apple Rust"}
  ]
}
```

Coordinates are pixels in the uploaded image. An empty list means nothing was detected.

| Status | Meaning |
|---|---|
| `200` | Success. |
| `400` | No image, not a valid image, unsupported format, or file too large. |
| `503` | The model file is missing on the server. |
| `500` | Inference failed. Details are logged on the server, not returned. |

## Train your own model

Install the training dependencies. For an NVIDIA GPU, install the CUDA build of PyTorch first
(see [pytorch.org](https://pytorch.org/get-started/locally/)).

```bash
cd backend
pip install -r requirements-train.txt
python train.py --base-model yolo11m.pt --epochs 150 --cos-lr   # writes model/best.pt
python export_onnx.py                                          # writes model/best.onnx
```

`train.py` uses `archive/data.yaml` by default, picks a GPU when one is available, stops early
when the validation score stops improving, and prints precision, recall and mAP on the test
split. Run `python train.py --help` for all options (base model, epochs, batch size, device...).
`export_onnx.py` also removes machine-specific metadata (such as local file paths) from the
exported model.

The server uses `model/best.onnx` when present, otherwise `model/best.pt`. If neither exists,
the API answers `503`; it never falls back to a generic model.

## Deploy for free on Render

The repository includes `render.yaml`, which describes the whole service.

1. Sign in to [Render](https://render.com) with GitHub and give it access to this repository.
2. In the dashboard choose **+ New → Blueprint**, select the repository, and click **Apply**.
3. When the build finishes, the app is live at `https://<service-name>.onrender.com`.
   Every push to `main` redeploys it automatically.

To fit the free plan's 512 MB of memory, the service runs one gunicorn worker with one
thread, ONNX inference on one CPU thread, and a capped number of malloc arenas.

The `Dockerfile` runs the same setup on any container host. Set `DJANGO_SECRET_KEY` and
`DJANGO_ALLOWED_HOSTS` for your domain.

## Configuration

All settings come from environment variables; no secrets are stored in the repository.

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_DEBUG` | `0` | `1` for local development: allows any CORS origin and uses a throwaway secret key. |
| `DJANGO_SECRET_KEY` | none | **Required when debug is off.** Generate one with `python -c "import secrets; print(secrets.token_urlsafe(50))"`. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated host names the server answers to. |
| `CORS_ALLOWED_ORIGINS` | none | Comma-separated origins allowed to call the API from another site. |
| `DJANGO_SECURE_SSL_REDIRECT` | `0` | `1` to have Django redirect HTTP to HTTPS. |
| `DJANGO_HSTS_SECONDS` | `0` | HSTS max-age, once the site is served only over HTTPS. |
| `VERDANT_MODEL_PATH` | `backend/model/best.onnx` | Model file: `.onnx` (ONNX Runtime) or `.pt` (needs `requirements-train.txt`). |
| `VERDANT_ONNX_THREADS` | all cores | CPU threads used for ONNX inference. |
| `VERDANT_MAX_UPLOAD_MB` | `10` | Largest accepted image. |

## Tests

```bash
cd backend
DJANGO_DEBUG=1 python manage.py test      # PowerShell: $env:DJANGO_DEBUG="1"; python manage.py test
```

The tests cover upload validation, error handling, result post-processing and ONNX decoding.
They mock the model, so they need neither a server nor torch. One extra smoke test runs the
real `best.onnx` on a sample image when the model and dataset are present.

## Limitations

- Results are for demonstration and learning. Confirm a diagnosis with a local agricultural
  extension service before treating plants.
- Works best on a clear photo of a single leaf from one of the supported plants. Other
  plants or objects can produce wrong labels.
- The confidence shown is the model's confidence in its prediction, not a measure of how
  severe the infection is.
- Late and early blight are reported without the crop (potato or tomato), because the
  treatment is the same.

## Dataset

The model is trained on the [PlantDoc dataset](https://universe.roboflow.com/joseph-nelson/plantdoc/dataset/1)
(Singh et al., *PlantDoc: A Dataset for Visual Plant Disease Detection*, 2020), exported from
Roboflow and licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The copy
in `archive/` keeps that license.

## License

The project's code is released under the MIT License. The dataset in `archive/` is CC BY 4.0.
Training and exporting use [Ultralytics YOLO](https://github.com/ultralytics/ultralytics),
which is licensed under AGPL-3.0; review its terms before any commercial use of the code or
the trained model.

## Author

Built by [gmsabbirahmed1](https://github.com/gmsabbirahmed1).
