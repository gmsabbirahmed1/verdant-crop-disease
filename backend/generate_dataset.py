import os
import cv2
import numpy as np
import yaml

def create_synthetic_dataset(base_dir="synthetic_dataset"):
    print("Generating synthetic crop disease dataset...")
    
    # Create directories
    dirs = {
        "train_img": os.path.join(base_dir, "images", "train"),
        "val_img": os.path.join(base_dir, "images", "val"),
        "train_lbl": os.path.join(base_dir, "labels", "train"),
        "val_lbl": os.path.join(base_dir, "labels", "val")
    }
    
    for d in dirs.values():
        os.makedirs(d, exist_ok=True)
        
    classes = ['healthy_leaf', 'diseased_spot']
    
    # Create data.yaml
    data_yaml = {
        'path': os.path.abspath(base_dir).replace('\\', '/'),
        'train': 'images/train',
        'val': 'images/val',
        'nc': len(classes),
        'names': classes
    }
    
    with open(os.path.join(base_dir, "data.yaml"), 'w') as f:
        yaml.dump(data_yaml, f)
        
    def generate_image(filename, img_dir, lbl_dir, is_diseased):
        # Create a green background (leaf)
        img = np.zeros((256, 256, 3), dtype=np.uint8)
        img[:] = (34, 139, 34) # Forest green
        
        labels = []
        if is_diseased:
            # Add brown spots (disease)
            num_spots = np.random.randint(1, 4)
            for _ in range(num_spots):
                x = np.random.randint(30, 226)
                y = np.random.randint(30, 226)
                r = np.random.randint(10, 25)
                
                # Draw spot (brown) OpenCV uses BGR
                cv2.circle(img, (x, y), r, (19, 69, 139), -1) 
                
                # YOLO format: class x_center y_center width height (normalized)
                nx = x / 256.0
                ny = y / 256.0
                nw = (r * 2) / 256.0
                nh = (r * 2) / 256.0
                labels.append(f"1 {nx:.4f} {ny:.4f} {nw:.4f} {nh:.4f}")
        else:
            # Healthy leaf - maybe just add some light green veins
            cv2.line(img, (128, 0), (128, 256), (50, 205, 50), 2)
            # YOLO format for healthy leaf (entire image)
            labels.append("0 0.5000 0.5000 0.9500 0.9500")
            
        cv2.imwrite(os.path.join(img_dir, f"{filename}.jpg"), img)
        with open(os.path.join(lbl_dir, f"{filename}.txt"), 'w') as f:
            f.write("\n".join(labels))

    # Generate Train data
    for i in range(40):
        generate_image(f"train_{i}", dirs["train_img"], dirs["train_lbl"], is_diseased=(i % 2 == 0))
        
    # Generate Val data
    for i in range(10):
        generate_image(f"val_{i}", dirs["val_img"], dirs["val_lbl"], is_diseased=(i % 2 == 0))
        
    print(f"Dataset generated at: {os.path.abspath(base_dir)}")
    print("data.yaml path:", os.path.join(os.path.abspath(base_dir), "data.yaml"))

if __name__ == "__main__":
    create_synthetic_dataset()
