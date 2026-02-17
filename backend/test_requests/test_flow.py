import requests
import json
import os
import cv2
import numpy as np
import sys

# Configuration
BASE_URL = "http://localhost:8000/api"
TEST_DIR = "test_assets"
ID_FILENAME = os.path.join(TEST_DIR, "dummy_id.jpg")
VIDEO_FILENAME = os.path.join(TEST_DIR, "dummy_video.webm")

def create_dummy_assets():
    if not os.path.exists(TEST_DIR):
        os.makedirs(TEST_DIR)

    # 1. Create Dummy ID (White background with some text)
    if not os.path.exists(ID_FILENAME):
        print("Creating dummy ID image...")
        img = np.ones((400, 600, 3), dtype=np.uint8) * 255
        # Add a "Face" (Gray circle)
        cv2.circle(img, (100, 150), 60, (100, 100, 100), -1)
        # Add Text
        cv2.putText(img, "ID CARD", (250, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
        cv2.putText(img, "Name: John Doe", (250, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        cv2.imwrite(ID_FILENAME, img)

    # 2. Create Dummy Video (Moving circle)
    if not os.path.exists(VIDEO_FILENAME):
        print("Creating dummy video...")
        fourcc = cv2.VideoWriter_fourcc(*'vp80') # WebM
        out = cv2.VideoWriter(VIDEO_FILENAME, fourcc, 10.0, (640, 480))
        for i in range(20):
            frame = np.ones((480, 640, 3), dtype=np.uint8) * 200
            # Moving face
            cv2.circle(frame, (320 + i*5, 240), 50, (100, 100, 100), -1)
            out.write(frame)
        out.release()

def run_test():
    create_dummy_assets()
    session = requests.Session()

    print(f"Testing against {BASE_URL}")

    # Step 1: Register Info
    print("\n[1] Testing /register/info...")
    payload = {
        "first_name": "Test",
        "last_name": "User",
        "email": "test@example.com",
        "dob": "1990-01-01",
        "id_number": "12345"
    }
    try:
        res = session.post(f"{BASE_URL}/register/info", json=payload)
        res.raise_for_status()
        data = res.json()
        session_id = data.get("session_id")
        print(f"SUCCESS. Session ID: {session_id}")
    except Exception as e:
        print(f"FAILED: {e}")
        return

    # Step 2: Upload ID
    print("\n[2] Testing /register/upload-id...")
    try:
        with open(ID_FILENAME, 'rb') as f:
            files = {'file': ('id.jpg', f, 'image/jpeg')}
            payload = {'session_id': session_id}
            # Timeout increased for ML loading
            res = session.post(f"{BASE_URL}/register/upload-id", data=payload, files=files, timeout=60) 
        
        print(f"Status: {res.status_code}")
        print(f"Response: {res.json()}")
    except Exception as e:
        print(f"FAILED: {e}")

    # Step 3: Verify Video
    print("\n[3] Testing /register/verify-video...")
    try:
        with open(VIDEO_FILENAME, 'rb') as f:
            files = {'file': ('video.webm', f, 'video/webm')}
            payload = {'session_id': session_id}
            res = session.post(f"{BASE_URL}/register/verify-video", data=payload, files=files, timeout=60)
            
        print(f"Status: {res.status_code}")
        print(f"Response: {res.json()}")
    except Exception as e:
        print(f"FAILED: {e}")

if __name__ == "__main__":
    # Ensure requests and opencv are installed
    try:
        import requests
        import cv2
    except ImportError:
        print("Please install requests and opencv-python: pip install requests opencv-python")
        sys.exit(1)
        
    run_test()
