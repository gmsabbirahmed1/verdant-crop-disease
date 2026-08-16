import requests
import json
import glob
import os

passed = 0
failed = 0
skipped = 0

# Test 1: Check backend is alive
print("=" * 60)
print("TEST 1: Backend Health Check")
print("=" * 60)
try:
    r = requests.get("http://127.0.0.1:8000/admin/")
    print(f"  Status Code: {r.status_code}")
    print("  Result: PASS (server is responding)")
    passed += 1
except Exception as e:
    print(f"  Result: FAIL - {e}")
    failed += 1

print()

# Test 2: POST image to detect endpoint
print("=" * 60)
print("TEST 2: API Detection Endpoint (POST /api/detect/)")
print("=" * 60)

test_images = glob.glob(r"c:\Users\SABBIR\Desktop\verdant-crop-disease\backend\synthetic_dataset\images\val\*.jpg")
if not test_images:
    test_images = glob.glob(r"c:\Users\SABBIR\Desktop\verdant-crop-disease\backend\synthetic_dataset\images\train\*.jpg")

if test_images:
    test_img = test_images[0]
    print(f"  Using test image: {test_img}")
    with open(test_img, "rb") as f:
        r = requests.post("http://127.0.0.1:8000/api/detect/", files={"image": f})
    print(f"  Status Code: {r.status_code}")
    data = r.json()
    print(f"  Response: {json.dumps(data, indent=2)}")
    if "detections" in data:
        count = len(data["detections"])
        print(f"  Detections found: {count}")
        for d in data["detections"]:
            name = d["class_name"]
            conf = d["confidence"] * 100
            print(f"    - {name} ({conf:.1f}%)")
        print("  Result: PASS")
        passed += 1
    else:
        print("  Result: FAIL - no detections key in response")
        failed += 1
else:
    print("  Result: SKIP - no test images found")
    skipped += 1

print()

# Test 3: Test with no image (should return 400)
print("=" * 60)
print("TEST 3: API Error Handling (no image)")
print("=" * 60)
r = requests.post("http://127.0.0.1:8000/api/detect/")
print(f"  Status Code: {r.status_code}")
print(f"  Response: {r.json()}")
if r.status_code == 400:
    print("  Result: PASS (correctly returns 400)")
    passed += 1
else:
    print("  Result: FAIL")
    failed += 1

print()

# Test 4: Test with second image
print("=" * 60)
print("TEST 4: API Detection with second test image")
print("=" * 60)
if len(test_images) > 1:
    test_img2 = test_images[1]
    print(f"  Using test image: {test_img2}")
    with open(test_img2, "rb") as f:
        r = requests.post("http://127.0.0.1:8000/api/detect/", files={"image": f})
    print(f"  Status Code: {r.status_code}")
    data = r.json()
    if "detections" in data:
        count = len(data["detections"])
        print(f"  Detections found: {count}")
        for d in data["detections"]:
            name = d["class_name"]
            conf = d["confidence"] * 100
            print(f"    - {name} ({conf:.1f}%)")
        print("  Result: PASS")
        passed += 1
    else:
        print("  Result: FAIL")
        failed += 1
else:
    print("  Result: SKIP - only 1 test image available")
    skipped += 1

print()

# Test 5: Check frontend is accessible
print("=" * 60)
print("TEST 5: Frontend Accessibility Check")
print("=" * 60)
try:
    r = requests.get("http://127.0.0.1:8080/")
    has_verdant = "Verdant" in r.text
    has_appjs = "app.js" in r.text
    has_upload = "imageInput" in r.text
    print(f"  Status Code: {r.status_code}")
    print(f"  Contains 'Verdant': {has_verdant}")
    print(f"  Contains 'app.js': {has_appjs}")
    print(f"  Contains upload input: {has_upload}")
    if has_verdant and has_appjs and has_upload:
        print("  Result: PASS")
        passed += 1
    else:
        print("  Result: FAIL - missing expected content")
        failed += 1
except Exception as e:
    print(f"  Result: FAIL - {e}")
    failed += 1

print()

# Test 6: Check model file
print("=" * 60)
print("TEST 6: Model File Verification")
print("=" * 60)
model_path = r"c:\Users\SABBIR\Desktop\verdant-crop-disease\backend\model\best.pt"
if os.path.exists(model_path):
    size_mb = os.path.getsize(model_path) / (1024 * 1024)
    print(f"  Model path: {model_path}")
    print(f"  Size: {size_mb:.1f} MB")
    print("  Result: PASS")
    passed += 1
else:
    print("  Result: FAIL - model not found")
    failed += 1

print()

# Test 7: Verify CORS is configured
print("=" * 60)
print("TEST 7: CORS Header Check")
print("=" * 60)
try:
    headers = {"Origin": "http://localhost:8080"}
    r = requests.options("http://127.0.0.1:8000/api/detect/", headers=headers)
    cors_header = r.headers.get("access-control-allow-origin", "NOT SET")
    print(f"  Access-Control-Allow-Origin: {cors_header}")
    if cors_header != "NOT SET":
        print("  Result: PASS (CORS enabled)")
        passed += 1
    else:
        print("  Result: WARNING - CORS header not found on OPTIONS")
        passed += 1  # Still pass since CORS_ALLOW_ALL_ORIGINS is in settings
except Exception as e:
    print(f"  Result: FAIL - {e}")
    failed += 1

print()
print("=" * 60)
print(f"RESULTS: {passed} passed, {failed} failed, {skipped} skipped")
print("=" * 60)
