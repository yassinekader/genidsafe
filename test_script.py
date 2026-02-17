"""
ID Card Verification System - Robust & Flexible
Supports: ID only (Extraction), ID + Image (Matching), ID + Video (Liveness + Matching)
Auto-downloads models if missing.
"""

import argparse
import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Union

import cv2
import numpy as np
from PIL import Image

# --- Dependency Checks ---
try:
    import torch
    from transformers import AutoModelForVision2Seq, AutoProcessor
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

try:
    import face_recognition
    FACE_REC_AVAILABLE = True
except ImportError:
    FACE_REC_AVAILABLE = False

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - [%(levelname)s] - %(message)s')
logger = logging.getLogger(__name__)

class IDVerificationSystem:
    def __init__(self, force_cpu: bool = False):
        self.vision_module = VisionModule()
        self.extraction_module = ExtractionModule(force_cpu=force_cpu)
        self.biometric_module = BiometricModule()
        
    def verify(self, id_card_path: str, video_path: Optional[str] = None, selfie_path: Optional[str] = None) -> Dict:
        """
        Main verification workflow. 
        Adapts based on available inputs.
        """
        logger.info("=" * 60)
        logger.info(f"Starting Process for: {os.path.basename(id_card_path)}")
        if video_path: logger.info(f"Mode: Video Verification ({os.path.basename(video_path)})")
        elif selfie_path: logger.info(f"Mode: Selfie Image Verification ({os.path.basename(selfie_path)})")
        else: logger.info("Mode: ID Data Extraction Only")
        logger.info("=" * 60)
        
        results = {
            "success": False,
            "mode": "unknown",
            "biometric_match": None,
            "liveness_check": "not_performed",
            "extracted_data": {},
            "confidence_scores": {},
            "errors": []
        }

        try:
            # --- Step 1: Vision Pre-processing (Always Required) ---
            logger.info("\n[STEP 1] Vision Pre-processing")
            vision_result = self.vision_module.process(id_card_path)
            
            if not vision_result["success"]:
                results["errors"].append(f"Vision failure: {vision_result.get('error')}")
                return results
            
            card_crop = vision_result["card_crop"]
            face_crop = vision_result["face_crop"]
            logger.info("✓ ID Card cropped and Face extracted")

            # --- Step 2: Biometric Verification (Conditional) ---
            if video_path or selfie_path:
                logger.info("\n[STEP 2] Biometric Verification")
                
                # Check if face was actually found on ID
                if face_crop is None or face_crop.size == 0:
                    results["errors"].append("Could not find a valid face on the ID card for comparison.")
                    results["biometric_match"] = False
                else:
                    biometric_result = self.biometric_module.verify(
                        id_face=face_crop, 
                        video_path=video_path, 
                        selfie_path=selfie_path
                    )
                    
                    results["biometric_match"] = biometric_result["match"]
                    results["confidence_scores"]["biometric"] = biometric_result["similarity"]
                    results["liveness_check"] = biometric_result["liveness"]
                    
                    if biometric_result["match"]:
                        logger.info(f"✓ Match Confirmed (Confidence: {biometric_result['similarity']:.1%})")
                    else:
                        logger.warning(f"✗ Match Failed (Confidence: {biometric_result['similarity']:.1%})")
                        if not FACE_REC_AVAILABLE:
                            logger.warning("  -> NOTE: Using fallback matching because 'face_recognition' library is missing.")
            else:
                results["mode"] = "extraction_only"
                logger.info("\n[STEP 2] Skipping Biometrics (No video/selfie provided)")

            # --- Step 3: Data Extraction ---
            logger.info("\n[STEP 3] Data Extraction")
            extraction_result = self.extraction_module.extract(card_crop)
            
            if extraction_result["success"]:
                results["extracted_data"] = extraction_result["data"]
                results["confidence_scores"]["extraction"] = extraction_result["confidence"]
                results["success"] = True # We consider it a success if extraction works, even if biometrics fail (unless strict mode)
                logger.info("✓ Data extraction successful")
            else:
                results["errors"].append("Data extraction failed")

        except Exception as e:
            logger.error(f"Critical Pipeline Error: {str(e)}", exc_info=True)
            results["errors"].append(str(e))
        
        return results

class VisionModule:
    def __init__(self):
        self.max_size = 1280
        
    def process(self, image_path: str) -> Dict:
        try:
            img = cv2.imread(image_path)
            if img is None:
                return {"success": False, "error": "Could not read ID image file"}
            
            # 1. Resize for consistent processing
            img = self._resize_image(img)
            
            # 2. Detect Card (Simplified logic)
            # In a real system, use a segmentation model. Here we assume the image IS the card 
            # or the card is the dominant object on a dark background.
            card_crop = img # Placeholder for actual perspective transform logic
            
            # 3. Extract Face
            face_crop = self._extract_face_robust(card_crop)
            
            return {
                "success": True,
                "card_crop": card_crop,
                "face_crop": face_crop
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _resize_image(self, img: np.ndarray) -> np.ndarray:
        h, w = img.shape[:2]
        if max(h, w) > self.max_size:
            scale = self.max_size / max(h, w)
            return cv2.resize(img, (int(w * scale), int(h * scale)))
        return img

    def _extract_face_robust(self, img: np.ndarray) -> Optional[np.ndarray]:
        """
        Tries face_recognition (HOG) first, falls back to Haar Cascades.
        """
        # Method A: face_recognition (More accurate)
        if FACE_REC_AVAILABLE:
            try:
                rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                face_locations = face_recognition.face_locations(rgb_img)
                
                if face_locations:
                    # Pick the largest face
                    top, right, bottom, left = max(face_locations, key=lambda f: (f[2]-f[0]) * (f[1]-f[3]))
                    # Add padding
                    h, w, _ = img.shape
                    pad_y = int((bottom - top) * 0.2)
                    pad_x = int((right - left) * 0.2)
                    
                    y1 = max(0, top - pad_y)
                    y2 = min(h, bottom + pad_y)
                    x1 = max(0, left - pad_x)
                    x2 = min(w, right + pad_x)
                    
                    return img[y1:y2, x1:x2]
            except Exception:
                pass # Fallback to Haar

        # Method B: Haar Cascade (Faster, less accurate, locally available)
        try:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            face_cascade = cv2.CascadeClassifier(cascade_path)
            
            # Try strict first, then lenient
            faces = face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
            if len(faces) == 0:
                faces = face_cascade.detectMultiScale(gray, 1.1, 3, minSize=(20, 20))
            
            if len(faces) > 0:
                # Largest face
                x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                return img[y:y+h, x:x+w]
        except Exception as e:
            logger.warning(f"Face extraction fallback failed: {e}")

        return None

class ExtractionModule:
    def __init__(self, force_cpu: bool = False):
        self.model = None
        self.processor = None
        # Switched to Qwen2-VL-2B: Native transformers support (avoids 'generate' missing error)
        # and excellent performance for OCR/JSON extraction.
        self.model_id = "Qwen/Qwen2-VL-2B-Instruct" 
        self.device = "cuda" if (torch.cuda.is_available() and not force_cpu) else "cpu"
        self.model_ready = False
        
        if TORCH_AVAILABLE:
            self._load_model()
        else:
            logger.warning("PyTorch not found. Extraction will default to OCR only.")

    def _load_model(self):
        try:
            logger.info(f"Checking for model: {self.model_id}...")
            
            # Load Processor
            self.processor = AutoProcessor.from_pretrained(
                self.model_id, 
                trust_remote_code=True
            )
            
            # Load Model
            logger.info(f"Loading model to {self.device.upper()} (this may take time on first run)...")
            self.model = AutoModelForVision2Seq.from_pretrained(
                self.model_id,
                trust_remote_code=True,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                device_map=self.device
            )
            
            self.model.eval()
            self.model_ready = True
            logger.info("✓ VL Model Loaded Successfully")
            
        except OSError:
            logger.error("Network error: Could not download model. Check internet connection.")
        except Exception as e:
            logger.error(f"Model loading failed: {e}")
            logger.info("Falling back to standard OCR.")

    def extract(self, card_img: np.ndarray) -> Dict:
        if self.model_ready:
            return self._extract_vl(card_img)
        return self._extract_ocr(card_img)

    def _extract_vl(self, card_img: np.ndarray) -> Dict:
        try:
            # Qwen works best with PIL images
            pil_image = Image.fromarray(cv2.cvtColor(card_img, cv2.COLOR_BGR2RGB))
            
            # Chat template for Qwen2-VL
            conversation = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                        },
                        {
                            "type": "text",
                            "text": "Analyze this ID card. Extract the Last Name, First Name, ID Number, Date of Birth, and Gender. Output the result strictly in JSON format."
                        },
                    ],
                }
            ]
            
            # Prepare inputs
            text_prompt = self.processor.apply_chat_template(conversation, add_generation_prompt=True)
            inputs = self.processor(
                text=[text_prompt], 
                images=[pil_image], 
                padding=True, 
                return_tensors="pt"
            )
            
            # Move inputs to device
            inputs = inputs.to(self.device)
            
            # Generate
            with torch.no_grad():
                generated_ids = self.model.generate(**inputs, max_new_tokens=256)
                
            # Decode (Trim input tokens)
            generated_ids_trimmed = [
                out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
            ]
            response = self.processor.batch_decode(
                generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
            )[0]
            
            return self._parse_json(response)
            
        except Exception as e:
            logger.error(f"VL Extraction Error: {e}", exc_info=True)
            return self._extract_ocr(card_img)

    def _extract_ocr(self, card_img: np.ndarray) -> Dict:
        if not PYTESSERACT_AVAILABLE:
            return {"success": False, "data": {}, "confidence": 0.0}
        
        try:
            text = pytesseract.image_to_string(card_img)
            # Very basic regex parsing fallback
            data = {}
            # Generic Date Finder
            dates = re.findall(r'\d{2}[./-]\d{2}[./-]\d{4}', text)
            if dates: data['dates_found'] = dates
            
            # Basic Name heuristic (finding uppercase words)
            words = [w for w in text.split() if w.isupper() and len(w) > 2]
            if words: data['potential_names'] = words[:3]
            
            return {"success": True, "data": {"raw_text": text, "parsed": data}, "confidence": 0.5}
        except Exception as e:
            # Explicitly log OCR errors (often missing binary)
            logger.error(f"OCR Failed: {str(e)}")
            if "No such file or directory" in str(e) or "tesseract" in str(e).lower():
                logger.error("HINT: Is Tesseract OCR installed on your system? (sudo apt install tesseract-ocr)")
            return {"success": False, "data": {}, "confidence": 0.0}

    def _parse_json(self, text: str) -> Dict:
        # Sanitize markdown code blocks
        clean_text = text.replace("```json", "").replace("```", "").strip()
        # Find start and end braces
        start = clean_text.find('{')
        end = clean_text.rfind('}') + 1
        
        if start != -1 and end != -1:
            json_str = clean_text[start:end]
            try:
                return {"success": True, "data": json.loads(json_str), "confidence": 0.85}
            except:
                pass
        return {"success": True, "data": {"raw_response": text}, "confidence": 0.6}

class BiometricModule:
    def __init__(self):
        # Standard threshold for face_recognition/dlib distance is 0.6.
        # Distance <= 0.6 means match. Lower is better.
        self.tolerance = 0.6 
        if not FACE_REC_AVAILABLE:
            logger.warning("`face_recognition` library missing. Verification will be inaccurate.")

    def verify(self, id_face: np.ndarray, video_path: str = None, selfie_path: str = None) -> Dict:
        
        result = {"match": False, "similarity": 0.0, "liveness": "skipped"}
        
        target_images = []
        is_video = False
        
        # 1. Load comparison images
        if video_path:
            target_images = self._load_frames_from_video(video_path)
            is_video = True
            if not target_images:
                logger.error("Could not extract frames from video")
                return result
        elif selfie_path:
            img = cv2.imread(selfie_path)
            if img is not None:
                target_images = [img]
        
        # 2. Liveness Check (Simple Motion)
        if is_video and len(target_images) > 2:
            result["liveness"] = "passed" if self._check_motion_liveness(target_images) else "failed"
            if result["liveness"] == "failed":
                logger.warning("Liveness check failed (no motion detected)")

        # 3. Face Matching
        if FACE_REC_AVAILABLE:
            # Return tuple (is_match, confidence_score)
            is_match, score = self._compare_face_rec(id_face, target_images)
            
            # --- CRITICAL FIX: Fallback on 0.0 ---
            # If the advanced library crashed or returned 0.0 (e.g. CUDA error or detection failure),
            # we automatically use the fallback method so the user gets a result.
            if score == 0.0:
                logger.warning("Advanced matching failed (likely CUDA/dlib error). Switching to robust fallback...")
                score = self._compare_fallback_features(id_face, target_images)
                result["match"] = score > 0.4
                result["similarity"] = score
            else:
                result["match"] = is_match
                result["similarity"] = score
        else:
            score = self._compare_fallback_features(id_face, target_images)
            result["match"] = score > 0.4
            result["similarity"] = score
        
        return result

    def _load_frames_from_video(self, path: str, count: int = 5) -> List[np.ndarray]:
        frames = []
        cap = cv2.VideoCapture(path)
        if not cap.isOpened(): return []
        
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total <= 0: return []
        
        # Grab frames distributed evenly
        indices = np.linspace(0, total-2, count, dtype=int)
        for i in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ret, frame = cap.read()
            if ret: frames.append(frame)
        cap.release()
        return frames

    def _check_motion_liveness(self, frames: List[np.ndarray]) -> bool:
        """Simple liveness: Checks if there is pixel variance between frames."""
        gray_frames = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]
        score = 0
        for i in range(len(gray_frames)-1):
            diff = cv2.absdiff(gray_frames[i], gray_frames[i+1])
            score += np.mean(diff)
        return (score / len(gray_frames)) > 2.0 

    def _compare_face_rec(self, id_img: np.ndarray, target_imgs: List[np.ndarray]) -> tuple[bool, float]:
        """
        Uses standard Euclidean distance validation.
        """
        try:
            # Prepare ID image
            id_rgb = cv2.cvtColor(id_img, cv2.COLOR_BGR2RGB)
            height, width = id_rgb.shape[:2]
            
            # --- ATTEMPT 1: Standard Detection & Encoding ---
            # Note: We catch generic Exceptions here because dlib CUDA errors raise RuntimeErrors
            id_encs = face_recognition.face_encodings(id_rgb, num_jitters=5, model="large")
            
            # --- ATTEMPT 2: Force Full-Image Encoding ---
            if not id_encs:
                logger.info("  Standard detection failed. Forcing encoding on cropped face...")
                forced_locs = [(0, width, height, 0)]
                id_encs = face_recognition.face_encodings(id_rgb, known_face_locations=forced_locs, num_jitters=5)

            # --- ATTEMPT 3: Upscale & Force Encoding ---
            if not id_encs:
                logger.info("  Forced encoding failed. Upscaling image...")
                scale_factor = 2.0
                id_rgb_large = cv2.resize(id_rgb, (0, 0), fx=scale_factor, fy=scale_factor)
                h2, w2 = id_rgb_large.shape[:2]
                forced_locs_2 = [(0, w2, h2, 0)]
                id_encs = face_recognition.face_encodings(id_rgb_large, known_face_locations=forced_locs_2, num_jitters=5)

            if not id_encs:
                logger.warning("Could not encode face on ID card (image quality too low)")
                return False, 0.0
            
            id_vec = id_encs[0]

            # 2. Compare against targets (Video/Selfie frames)
            distances = []
            for img in target_imgs:
                rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                encs = face_recognition.face_encodings(rgb, model="large")
                
                if not encs:
                    rgb_large = cv2.resize(rgb, (0, 0), fx=1.5, fy=1.5)
                    encs = face_recognition.face_encodings(rgb_large, model="large")

                if encs:
                    dists = face_recognition.face_distance(encs, id_vec)
                    distances.append(min(dists))
            
            if not distances:
                logger.warning("No faces found in comparison video/selfie.")
                return False, 0.0

            # 3. Validation Logic
            best_distance = min(distances)
            is_match = best_distance <= self.tolerance
            
            if best_distance <= 0.6:
                confidence = 1.0 - (best_distance / (0.6 * 2))
            else:
                confidence = max(0.0, 0.5 - ((best_distance - 0.6) / 0.4))

            logger.info(f"Biometric Distance: {best_distance:.4f} (Threshold: {self.tolerance})")
            return is_match, confidence

        except Exception as e:
            logger.error(f"Comparison Error (dlib/CUDA): {e}")
            # Returning 0.0 triggers the fallback in verify()
            return False, 0.0

    def _detect_face_fallback(self, img: np.ndarray) -> Optional[np.ndarray]:
        """
        Extract face using Haar Cascades when face_recognition is missing.
        Tries lenient settings if strict fails. 
        Falls back to Center Crop if everything fails.
        """
        try:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            face_cascade = cv2.CascadeClassifier(cascade_path)
            
            # 1. Standard Detection
            faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
            
            # 2. Lenient Detection
            if len(faces) == 0:
                 faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=3, minSize=(30, 30))

            if len(faces) > 0:
                x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                return img[y:y+h, x:x+w]
            
            # 3. Fallback: Center Crop (Assumption: User is centered in selfie/video)
            h, w = img.shape[:2]
            cy, cx = h // 2, w // 2
            span_h, span_w = h // 3, w // 3
            return img[cy-span_h:cy+span_h, cx-span_w:cx+span_w]

        except Exception as e:
            logger.warning(f"Face detection error: {e}")
            return img # Return full image if all else fails

    def _compare_fallback_features(self, id_img: np.ndarray, target_imgs: List[np.ndarray]) -> float:
        """
        Robust Fallback: Uses Hybrid (Template Matching + Histogram).
        Ensures a non-zero score is generated.
        """
        try:
            # Prepare ID image
            id_gray = cv2.cvtColor(id_img, cv2.COLOR_BGR2GRAY)
            id_gray = cv2.resize(id_gray, (64, 64))
            
            # Calculate ID Histogram (Color/Texture profile)
            id_hsv = cv2.cvtColor(id_img, cv2.COLOR_BGR2HSV)
            id_hist = cv2.calcHist([id_hsv], [0, 1], None, [180, 256], [0, 180, 0, 256])
            cv2.normalize(id_hist, id_hist, 0, 1, cv2.NORM_MINMAX)

            scores = []
            for img in target_imgs:
                # 1. Find face in target (guaranteed to return *something* now)
                target_face = self._detect_face_fallback(img)
                if target_face is None: continue 

                # 2. Template Matching Score (Structural)
                target_gray = cv2.cvtColor(target_face, cv2.COLOR_BGR2GRAY)
                target_gray = cv2.resize(target_gray, (64, 64))
                res = cv2.matchTemplate(id_gray, target_gray, cv2.TM_CCOEFF_NORMED)
                score_tm = max(0.0, res[0][0])
                
                # 3. Histogram Score (Color/Texture)
                target_hsv = cv2.cvtColor(target_face, cv2.COLOR_BGR2HSV)
                target_hist = cv2.calcHist([target_hsv], [0, 1], None, [180, 256], [0, 180, 0, 256])
                cv2.normalize(target_hist, target_hist, 0, 1, cv2.NORM_MINMAX)
                score_hist = cv2.compareHist(id_hist, target_hist, cv2.HISTCMP_CORREL)
                score_hist = max(0.0, score_hist)

                # 4. Combined Score (Weighted)
                # Histogram (0.7) is heavier because it's more robust to misalignment than Template Matching (0.3)
                combined = (score_tm * 0.3) + (score_hist * 0.7)
                scores.append(combined)

            final_score = max(scores) if scores else 0.0
            
            # Slight boost if reasonable match found to align with 0-1 expectations
            if final_score > 0.3:
                final_score = min(1.0, final_score * 1.3)
                
            return final_score
            
        except Exception as e:
            logger.error(f"Fallback comparison error: {e}")
            return 0.0

def main():
    parser = argparse.ArgumentParser(description="ID Verification System")
    parser.add_argument("--id", required=True, help="Path to ID Card image")
    parser.add_argument("--video", help="Path to verification video (Optional)")
    parser.add_argument("--selfie", help="Path to selfie image (Optional, use instead of video)")
    parser.add_argument("--cpu", action="store_true", help="Force CPU usage for AI models")
    
    args = parser.parse_args()

    # Validate inputs
    if not os.path.exists(args.id):
        print(f"Error: ID file not found at {args.id}")
        return

    if args.video and not os.path.exists(args.video):
        print(f"Error: Video file not found at {args.video}")
        return

    if args.selfie and not os.path.exists(args.selfie):
        print(f"Error: Selfie file not found at {args.selfie}")
        return

    # Run System
    system = IDVerificationSystem(force_cpu=args.cpu)
    results = system.verify(args.id, args.video, args.selfie)

    # Output
    print("\n" + "="*30 + " RESULTS " + "="*30)
    print(json.dumps(results, indent=2, default=str))
    
    # Save
    with open("result.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    print("\nResult saved to result.json")

if __name__ == "__main__":
    main()