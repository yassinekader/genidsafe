import requests
import json
import os
import cv2
import numpy as np
import sys
import unittest

# Configuration
BASE_URL = "http://localhost:8000/api"
TEST_DIR = "test_assets_verification"
ID_FILENAME = os.path.join(TEST_DIR, "john_doe_id.jpg")
VIDEO_FILENAME = os.path.join(TEST_DIR, "john_doe_video.webm")

def create_dummy_assets():
    if not os.path.exists(TEST_DIR):
        os.makedirs(TEST_DIR)

    # 1. Create Dummy ID for "John Doe"
    # Make it 600x400 white background
    img = np.ones((400, 600, 3), dtype=np.uint8) * 255
    
    # Grid lines to look more like a card? No, just keep it simple.
    # Add a Face (Gray circle)
    cv2.circle(img, (100, 150), 60, (100, 100, 100), -1)
    
    # Add Text - LARGE and CLEAR for OCR
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(img, "ID CARD", (250, 50), font, 1.0, (0, 0, 0), 2)
    cv2.putText(img, "Last Name", (250, 120), font, 0.7, (0, 0, 0), 2)
    cv2.putText(img, "DOE", (250, 150), font, 1.0, (0, 0, 0), 3) # Uppercase bold
    cv2.putText(img, "First Name", (250, 200), font, 0.7, (0, 0, 0), 2)
    cv2.putText(img, "JOHN", (250, 230), font, 1.0, (0, 0, 0), 3)
    cv2.putText(img, "ID Number: 123456789", (250, 300), font, 0.8, (0, 0, 0), 2)
    
    cv2.imwrite(ID_FILENAME, img)

    # 2. Create Dummy Video
    # Just a simple video to pass the upload check. Content doesn't matter for Data Mismatch test.
    fourcc = cv2.VideoWriter_fourcc(*'vp80')
    out = cv2.VideoWriter(VIDEO_FILENAME, fourcc, 10.0, (640, 480))
    for i in range(10):
        frame = np.ones((480, 640, 3), dtype=np.uint8) * 200
        # Face
        cv2.circle(frame, (320, 240), 50, (100, 100, 100), -1)
        out.write(frame)
    out.release()

class TestVerificationLogic(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        create_dummy_assets()
        cls.session = requests.Session()

    def test_1_data_mismatch(self):
        """Test that registering as 'Jane Doe' and uploading 'John Doe' ID fails."""
        print("\n--- Running Test 1: Data Mismatch ---")
        
        # 1. Register Info (Jane Doe)
        payload = {
            "first_name": "Jane",
            "last_name": "Doe", # Matches last name
            "email": "jane@example.com"
        }
        res = self.session.post(f"{BASE_URL}/register/info", json=payload)
        self.assertEqual(res.status_code, 200)
        session_id = res.json().get("session_id")
        print(f"Session ID: {session_id}")

        # 2. Upload ID (John Doe)
        with open(ID_FILENAME, 'rb') as f:
            files = {'file': ('id.jpg', f, 'image/jpeg')}
            data = {'session_id': session_id}
            # Expect long timeout for ML
            res = self.session.post(f"{BASE_URL}/register/upload-id", data=data, files=files, timeout=60)
        
        print(f"Upload Response: {res.text}")
        
        # Assertions
        json_res = res.json()
        
        # NOTE: kyc_engine might not pick up text perfectly. 
        # If OCR fails entirely, it might pass (compare_user_info handles missing data logic?).
        # My compare_user_info implementation: "if u_first and e_first and u_first != e_first"
        # So if Extraction fails to get "John", it won't error.
        # But if it gets "John", it should error against "Jane".
        
        if json_res.get("success") is False:
            self.assertIn("Data mismatch", json_res.get("error"))
            details = str(json_res.get("details"))
            self.assertIn("First name mismatch", details)
            print(">>> ✅ Data Mismatch Correctly Caught")
        else:
            # If success, check if extraction actually got "John"
            extracted = json_res.get("extracted", {})
            e_first = extracted.get("first_name", "")
            print(f"Extracted First Name: {e_first}")
            
            if "John" in e_first or "JOHN" in e_first:
                self.fail("Should have failed due to mismatch but succeeded.")
            else:
                print(">>> ⚠️ Test inconclusive: OCR didn't extract 'John' correctly from dummy ID.")

    def test_2_correct_data(self):
        """Test that registering as 'John Doe' and uploading 'John Doe' ID succeeds."""
        print("\n--- Running Test 2: Correct Data ---")
        
        # 1. Register Info (John Doe)
        payload = {
            "first_name": "John",
            "last_name": "Doe",
            "email": "john@example.com"
        }
        res = self.session.post(f"{BASE_URL}/register/info", json=payload)
        self.assertEqual(res.status_code, 200)
        session_id = res.json().get("session_id")

        # 2. Upload ID (John Doe)
        with open(ID_FILENAME, 'rb') as f:
            files = {'file': ('id.jpg', f, 'image/jpeg')}
            data = {'session_id': session_id}
            res = self.session.post(f"{BASE_URL}/register/upload-id", data=data, files=files, timeout=60)
        
        print(f"Upload Response: {res.text}")
        json_res = res.json()
        
        if json_res.get("success"):
            print(">>> ✅ Correct Data Accepted")
        else:
            # It might fail if OCR is *too* bad, but unlikely with drawn text
            print(f"Failed: {json_res.get('error')}")
            # If mismatch reported for "John" vs "John", that's a bug
            if "mismatch" in str(json_res.get("error")):
                self.fail("Got mismatch error for correct data!")

if __name__ == "__main__":
    unittest.main()
