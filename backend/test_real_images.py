import requests
import json

test_images = [
    r"c:\Users\SABBIR\Desktop\verdant-crop-disease\archive\test\images\052609_20Hartman_20Crabapple_20scab_20single_20leaf_JPG_jpg.rf.28e5ae89118129c271d86a720d3f5985.jpg",
    r"c:\Users\SABBIR\Desktop\verdant-crop-disease\archive\test\images\0605_Rust_induced_leafspot_jpg.rf.a85c1065886eed3e64f960f470360c53.jpg",
    r"c:\Users\SABBIR\Desktop\verdant-crop-disease\archive\test\images\apple_20scab_20leaf_jpg.rf.1f233f18b404f1313a86d5f2e166293f.jpg",
]

for i, img_path in enumerate(test_images):
    short_name = img_path.split("\\")[-1][:50]
    print(f"TEST {i+1}: {short_name}...")
    with open(img_path, "rb") as f:
        r = requests.post("http://127.0.0.1:8000/api/detect/", files={"image": f})
    data = r.json()
    dets = data.get("detections", [])
    print(f"  Status: {r.status_code} | Detections: {len(dets)}")
    for d in dets:
        name = d["class_name"]
        conf = d["confidence"] * 100
        print(f"    -> {name} ({conf:.1f}%)")
    if not dets:
        print("    -> No disease detected (leaf may appear healthy)")
    print()
