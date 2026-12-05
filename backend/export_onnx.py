"""
Export the trained model to ONNX for lightweight deployment.

    python export_onnx.py                  # model/best.pt -> model/best.onnx

The server then runs the ONNX file with onnxruntime only (no torch). Metadata
that Ultralytics embeds about the training machine (local file paths, training
arguments) is removed so the published file contains only what inference needs.
"""
import argparse
import shutil
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
MODEL_DIR = BACKEND_DIR / 'model'

# Metadata keys needed at inference time; everything else is dropped.
KEEP_METADATA = {'names', 'imgsz', 'stride', 'task', 'batch', 'channels', 'version', 'end2end'}


def clean_metadata(onnx_path):
    """Keep only inference metadata and describe the model without local paths."""
    import onnx

    model = onnx.load(str(onnx_path))
    kept = [p for p in model.metadata_props if p.key in KEEP_METADATA]
    del model.metadata_props[:]
    model.metadata_props.extend(kept)
    entry = model.metadata_props.add()
    entry.key, entry.value = 'description', 'Verdant crop disease detector (YOLO, PlantDoc)'
    onnx.save(model, str(onnx_path))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--weights', type=Path, default=MODEL_DIR / 'best.pt')
    parser.add_argument('--imgsz', type=int, default=640)
    args = parser.parse_args()

    from ultralytics import YOLO

    exported = Path(YOLO(str(args.weights)).export(
        format='onnx', imgsz=args.imgsz, opset=17, simplify=True, dynamic=False))
    target = MODEL_DIR / 'best.onnx'
    if exported.resolve() != target.resolve():
        shutil.move(str(exported), target)
    clean_metadata(target)
    print(f'Exported {target} ({target.stat().st_size / 1e6:.1f} MB)')


if __name__ == '__main__':
    main()
