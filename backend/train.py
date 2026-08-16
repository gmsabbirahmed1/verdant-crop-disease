import os
import shutil
from ultralytics import YOLO

def train_custom_model(data_yaml_path, epochs=50, imgsz=640, batch=16):
    """
    Trains a custom YOLOv8 model on the provided dataset.
    
    Args:
        data_yaml_path (str): Path to the dataset's data.yaml file.
        epochs (int): Number of training epochs.
        imgsz (int): Image size for training.
        batch (int): Batch size.
    """
    print("🚀 Starting training process for Verdant Crop Disease Detection...")
    
    # 1. Load a pre-trained YOLOv8 model (nano version for speed)
    print("📦 Loading pre-trained YOLOv8n model as a starting point...")
    model = YOLO("yolov8n.pt")
    
    # 2. Train the model
    print(f"🏋️ Training model for {epochs} epochs on dataset: {data_yaml_path}")
    import torch
    # Force CPU training as requested to avoid hanging the PC
    device = "cpu"
    print("⚠️ Training on CPU as requested. This may be slow.")
        
    import os
    os.environ["SYCL_PI_LEVEL_ZERO_USE_IMMEDIATE_COMMANDLISTS"] = "1"
    
    results = model.train(
        data=data_yaml_path,
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        project="verdant_training",
        name="crop_disease_model",
        exist_ok=True,
        device=device,
        amp=False,
        workers=0,
        plots=False
    )
    
    # 3. Locate the trained best.pt weights
    best_weights_path = os.path.join("runs", "detect", "verdant_training", "crop_disease_model", "weights", "best.pt")
    
    if os.path.exists(best_weights_path):
        print(f"\n✅ Training complete! Best model saved at: {best_weights_path}")
        
        # 4. Copy best.pt to the backend's model directory
        target_dir = os.path.join(os.path.dirname(__file__), "model")
        os.makedirs(target_dir, exist_ok=True)
        
        target_path = os.path.join(target_dir, "best.pt")
        
        print(f"📂 Copying best.pt to the API model directory: {target_path}")
        shutil.copy2(best_weights_path, target_path)
        
        print("\n🎉 Success! The custom model is now ready to be used by the Django API.")
        print("You can start your server with: python manage.py runserver")
    else:
        print("\n❌ Error: Training completed but best.pt was not found.")

if __name__ == "__main__":
    print("=" * 60)
    print("Team Verdant - YOLOv8 Custom Model Trainer")
    print("=" * 60)
    
    yaml_path = input("Enter the absolute path to your dataset's data.yaml file: ").strip()
    
    if not os.path.exists(yaml_path):
        print(f"❌ Error: Could not find data.yaml at '{yaml_path}'")
        print("Please check the path and try again. If you downloaded from Roboflow, it should be in the extracted folder.")
    else:
        # Prompt for epochs
        epochs_str = input("Enter number of epochs [default=50]: ").strip()
        epochs = int(epochs_str) if epochs_str.isdigit() else 50
        
        train_custom_model(yaml_path, epochs=epochs)
