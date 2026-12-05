"""
Assemble a Hugging Face Space (Docker SDK) from this repository.

    python deploy/build_space.py
    hf upload <your-username>/<space-name> dist/hf-space . --repo-type=space

The output folder contains only what the container needs: Dockerfile, the
backend (with the trained model), the frontend, and a Space README. The dataset,
virtualenvs and training runs are left out.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'dist' / 'hf-space'
MODEL = ROOT / 'backend' / 'model' / 'best.pt'

_IGNORE_NAMES = shutil.ignore_patterns(
    'venv', '.venv', '__pycache__', '*.pyc', 'runs', 'db.sqlite3',
    'datasets', 'synthetic_dataset', '*.zip',
)


def IGNORE(directory, names):
    """Skip dev artifacts, and every .pt file except the trained model."""
    ignored = set(_IGNORE_NAMES(directory, names))
    keep = MODEL.parent
    if Path(directory).resolve() != keep.resolve():
        ignored.update(n for n in names if n.endswith('.pt'))
    return ignored

SPACE_README = """---
title: Verdant Crop Disease Detection
emoji: 🌿
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: Detect crop leaf diseases from a photo with YOLO11
---

# Verdant: crop disease detection

Upload a photo of a single leaf (Apple, Bell Pepper, Blueberry, Cherry, Corn,
Grape, Peach, Potato, Raspberry, Soybean, Squash, Strawberry or Tomato) to get
the most likely disease, a confidence score and a suggested treatment.

- Model: Ultralytics YOLO11m fine-tuned on the
  [PlantDoc dataset](https://universe.roboflow.com/joseph-nelson/plantdoc/dataset/1)
  (CC BY 4.0).
- Runs on the free CPU tier: the first request after the Space wakes up takes
  longer while the model loads.
- Results are for demonstration only. Confirm a diagnosis with a local
  agricultural extension service before treating plants.
"""


def main():
    if not MODEL.exists():
        sys.exit(f'Missing {MODEL}. Train the model first: python backend/train.py')

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    shutil.copy2(ROOT / 'Dockerfile', OUT / 'Dockerfile')
    shutil.copy2(ROOT / '.dockerignore', OUT / '.dockerignore')
    shutil.copytree(ROOT / 'backend', OUT / 'backend', ignore=IGNORE)
    shutil.copytree(ROOT / 'frontend', OUT / 'frontend', ignore=IGNORE)
    (OUT / 'README.md').write_text(SPACE_README, encoding='utf-8')

    size_mb = sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()) / 1e6
    print(f'Space ready at {OUT} ({size_mb:.1f} MB)')
    print('Upload with:')
    print(f'  hf upload <your-username>/<space-name> "{OUT}" . --repo-type=space')


if __name__ == '__main__':
    main()
