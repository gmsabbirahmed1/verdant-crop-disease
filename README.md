# Verdant Crop Disease Detection 🌿

Verdant is an AI-powered crop disease detection system that identifies diseases from leaf images using a custom-trained YOLO model. The project features a Django REST backend for inference and a modern, glassmorphism-styled frontend.

## Features

- **AI Inference:** Uses Ultralytics YOLO to recognise 30 leaf classes across 13 plant species (Apple, Tomato, Potato, Corn, Grape, etc.): 18 disease classes and 12 healthy-leaf classes (Soybean appears twice, as "Soyabean" and "Soybean").
- **Smart Post-Processing:** Automatically merges similar diseases (e.g., Potato Late Blight and Tomato Late Blight) and filters out low-confidence noise to present clear, actionable results.
- **Modern UI:** A stunning dark-themed frontend with glassmorphism, animated UI elements, a drag-and-drop upload zone, and confidence bars.
- **Actionable Advice:** Provides recommended treatments and actions based on the specific disease detected.
- **Primary Diagnosis:** Clearly highlights the most probable disease while listing other possibilities for complete transparency.

## Project Structure

- `frontend/`: Contains the static HTML, CSS, and JS files for the UI. No build tools required! Just open `index.html`.
- `backend/`: Django REST API that handles image uploads, runs YOLO inference, and returns processed detections.
- `archive/`: Contains the dataset (images and labels) used to train the YOLO model.

## Installation & Setup

### 1. Backend Setup

The backend is built with Django 6.1 and requires **Python 3.12 or newer**.

1. **Navigate to the backend directory:**
   ```bash
   cd backend
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt          # to run the app (onnxruntime, no torch)
   pip install -r requirements-train.txt    # only if you will train or export the model
   ```
   For GPU training, first install the CUDA build of PyTorch from
   [pytorch.org](https://pytorch.org/get-started/locally/), then install `requirements-train.txt`.

4. **The trained model is included:** `backend/model/best.onnx` (YOLO11m fine-tuned on
   PlantDoc; mAP50 0.61 on the held-out test split). To retrain and re-export it:
   ```bash
   python train.py --base-model yolo11m.pt --epochs 150 --cos-lr   # writes model/best.pt
   python export_onnx.py                                          # writes model/best.onnx
   ```
   The server uses `best.onnx` when present, otherwise `best.pt`. Without either, the API
   answers `503` ("model is not installed"); it never falls back to a generic model.

5. **Run the Django development server** with debug mode on:
   ```bash
   # Windows (PowerShell)
   $env:DJANGO_DEBUG = "1"
   # macOS/Linux
   export DJANGO_DEBUG=1

   python manage.py runserver
   ```
   The backend API will now be running at `http://127.0.0.1:8000/api/detect/`.

### Configuration

All settings come from environment variables; nothing secret is stored in the repository.

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_DEBUG` | `0` | `1` for local development. Allows any CORS origin and uses a throwaway secret key. |
| `DJANGO_SECRET_KEY` | none | **Required when debug is off.** Generate one with `python -c "import secrets; print(secrets.token_urlsafe(50))"`. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated host names the server answers to. |
| `CORS_ALLOWED_ORIGINS` | none | Comma-separated frontend origins allowed in production, e.g. `https://verdant.example.com`. |
| `DJANGO_SECURE_SSL_REDIRECT` | `0` | `1` to have Django redirect HTTP to HTTPS. |
| `DJANGO_HSTS_SECONDS` | `0` | HSTS max-age, once the site is served only over HTTPS. |
| `VERDANT_MODEL_PATH` | `backend/model/best.onnx` | Trained model: `.onnx` (onnxruntime) or `.pt` (needs `requirements-train.txt`). |
| `VERDANT_ONNX_THREADS` | all cores | CPU threads for ONNX inference. |
| `VERDANT_MAX_UPLOAD_MB` | `10` | Largest accepted image. JPEG, PNG, WEBP and BMP are accepted. |

### Running the tests

The tests mock the model, so they do not need `best.pt` or a running server:
```bash
cd backend
DJANGO_DEBUG=1 python manage.py test      # PowerShell: $env:DJANGO_DEBUG="1"; python manage.py test
```

### 2. Frontend Setup

The frontend is completely static and doesn't require any Node.js setup!

- **Easiest:** with the backend running, open `http://127.0.0.1:8000/`. Django serves the page itself.
- Or double-click `frontend/index.html`, or use a local server such as VS Code Live Server
  (port 5500). The page then calls the backend at `http://localhost:8000`.

## Usage

1. Ensure the Django backend is running.
2. Open `http://127.0.0.1:8000/` (or the frontend `index.html`) in your browser.
3. Drag and drop a leaf image into the upload zone or click to select a file.
4. Wait a moment for the AI to analyze the image.
5. View the primary diagnosis, confidence scores, bounding boxes, and recommended treatment tips!

## Supported Plants
- Apple 🍎
- Bell Pepper 🫑
- Blueberry 🫐
- Cherry 🍒
- Corn 🌽
- Grape 🍇
- Peach 🍑
- Potato 🥔
- Raspberry 🫐
- Soybean 🫘
- Strawberry 🍓
- Squash 🎃
- Tomato 🍅

## Free deployment (Render)

The app deploys as a single free web service on [Render](https://render.com): Django serves
the page and the API, and the ONNX model runs with onnxruntime in about 200 MB of memory.
The repository's `render.yaml` describes the whole service.

1. Sign in to Render with GitHub and allow it to access this repository.
2. In the Render dashboard choose **New → Blueprint**, select this repository, and click **Apply**.
   Render reads `render.yaml`, generates `DJANGO_SECRET_KEY`, installs `backend/requirements.txt`,
   and starts the app.
3. After the first build (a few minutes) the app is live at
   `https://verdant-crop-disease.onrender.com`, or a similar name if that one is taken.
   Every push to `main` redeploys automatically.

On the free plan the service sleeps after about 15 minutes without visitors; the next visit
wakes it in about a minute. With the free plan's small CPU share, each image takes a few
seconds to analyse.

The `Dockerfile` runs the same setup on any container host (set `DJANGO_ALLOWED_HOSTS` and
`DJANGO_SECRET_KEY`).

## Dataset

The model is trained on the [PlantDoc dataset](https://universe.roboflow.com/joseph-nelson/plantdoc/dataset/1)
(Singh et al., 2020), exported from Roboflow and licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The copy in `archive/` keeps that license.

## License
The code is released under the MIT License. The dataset in `archive/` is CC BY 4.0 (see above).
