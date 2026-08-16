# Verdant Crop Disease Detection 🌿

Verdant is an AI-powered crop disease detection system that identifies diseases from leaf images using a custom-trained YOLO model. The project features a Django REST backend for inference and a modern, glassmorphism-styled frontend.

## Features

- **AI Inference:** Uses Ultralytics YOLO to detect 30 different diseases across 13 plant species (Apple, Tomato, Potato, Corn, Grape, etc.).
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

The backend is built with Django and requires Python.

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
   pip install -r requirements.txt
   ```

4. **Ensure you have the YOLO model weights:**
   The backend expects a model file at `backend/model/best.pt`. If it's missing, it will fallback to `yolov8n.pt` for basic object detection (testing purposes).

5. **Run the Django Development Server:**
   ```bash
   python manage.py runserver
   ```
   The backend API will now be running at `http://127.0.0.1:8000/api/detect/`.

### 2. Frontend Setup

The frontend is completely static and doesn't require any Node.js setup!

1. Open the `frontend` folder.
2. Double-click `index.html` to open it in your browser.
3. *Alternatively*, use a simple local server if you prefer (e.g., Live Server extension in VS Code).

## Usage

1. Ensure the Django backend is running.
2. Open the frontend `index.html` in your browser.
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

## License
MIT License
