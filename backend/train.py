"""
Train the Verdant crop disease model and install it for the API.

Examples:
    python train.py                                   # archive/data.yaml, 50 epochs, auto device
    python train.py --epochs 100 --device 0           # first CUDA GPU
    python train.py --base-model yolo11n.pt --device cpu
    python train.py --base-model yolo11m.pt --epochs 150 --cos-lr   # best accuracy, needs a GPU
"""
import argparse
import shutil
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_DATA = BACKEND_DIR.parent / 'archive' / 'data.yaml'
MODEL_TARGET = BACKEND_DIR / 'model' / 'best.pt'


def pick_device(requested):
    """Return the requested device, or the best one available for 'auto'."""
    if requested != 'auto':
        return requested
    import torch

    if torch.cuda.is_available():
        return '0'
    if getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available():
        return 'mps'
    return 'cpu'


def train_custom_model(data_yaml, base_model='yolov8n.pt', epochs=50, imgsz=640,
                       batch=16, device='auto', workers=0, patience=30, cos_lr=False):
    """Train a YOLO detector on `data_yaml` and copy best.pt into backend/model/."""
    from ultralytics import YOLO

    device = pick_device(device)
    print(f'Training {base_model} on {data_yaml} for {epochs} epochs (device={device})')

    model = YOLO(base_model)
    model.train(
        data=str(data_yaml),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        project=str(BACKEND_DIR / 'runs' / 'verdant_training'),
        name='crop_disease_model',
        exist_ok=True,
        device=device,
        amp=device != 'cpu',
        workers=workers,
        patience=patience,
        cos_lr=cos_lr,
        plots=False,
    )

    # Ask the trainer where it saved the weights instead of guessing the folder,
    # which changes between Ultralytics versions.
    best = Path(model.trainer.best) if model.trainer and model.trainer.best else None
    if best is None or not best.exists():
        print('Error: training finished but best.pt was not found.', file=sys.stderr)
        return None

    evaluate_on_test_split(best, data_yaml, imgsz, device)

    MODEL_TARGET.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(best, MODEL_TARGET)
    print(f'Best weights: {best}')
    print(f'Installed for the API at: {MODEL_TARGET}')
    print('Start the server with: python manage.py runserver')
    return MODEL_TARGET


def evaluate_on_test_split(weights, data_yaml, imgsz, device):
    """Score the trained weights on the held-out test split, if the dataset has one."""
    import yaml
    from ultralytics import YOLO

    with open(data_yaml, encoding='utf-8') as f:
        if not yaml.safe_load(f).get('test'):
            return None

    metrics = YOLO(str(weights)).val(data=str(data_yaml), split='test', imgsz=imgsz,
                                     device=device, plots=False, verbose=False)
    box = metrics.box
    print(f'Test split: precision={box.mp:.3f} recall={box.mr:.3f} '
          f'mAP50={box.map50:.3f} mAP50-95={box.map:.3f}')
    return metrics


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--data', type=Path, default=DEFAULT_DATA,
                        help=f'dataset data.yaml (default: {DEFAULT_DATA})')
    parser.add_argument('--base-model', default='yolov8n.pt',
                        help='pretrained weights to start from (default: yolov8n.pt)')
    parser.add_argument('--epochs', type=int, default=50)
    parser.add_argument('--imgsz', type=int, default=640)
    parser.add_argument('--batch', type=int, default=16)
    parser.add_argument('--device', default='auto',
                        help="'auto', 'cpu', 'mps', or a CUDA index like '0' (default: auto)")
    parser.add_argument('--workers', type=int, default=0,
                        help='dataloader workers; 0 is safest on Windows (default: 0)')
    parser.add_argument('--patience', type=int, default=30,
                        help='stop after this many epochs without improvement (default: 30)')
    parser.add_argument('--cos-lr', action='store_true', help='use a cosine learning-rate schedule')
    args = parser.parse_args(argv)

    data = args.data.resolve()
    if not data.exists():
        parser.error(f'could not find {data}')

    result = train_custom_model(data, base_model=args.base_model, epochs=args.epochs,
                                imgsz=args.imgsz, batch=args.batch, device=args.device,
                                workers=args.workers, patience=args.patience,
                                cos_lr=args.cos_lr)
    return 0 if result else 1


if __name__ == '__main__':
    sys.exit(main())
