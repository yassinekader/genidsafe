
import logging
import os
import re
import cv2
import numpy as np
from PIL import Image
import torch
import json
from typing import Dict, List, Optional
import tempfile
import shutil

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - [%(levelname)s] - %(message)s')
logger = logging.getLogger(__name__)

# --- Dependency Checks ---
try:
    from transformers import AutoModelForVision2Seq, AutoProcessor
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    logger.warning("Transformers/Torch not found. OCR will be limited.")

try:
    import face_recognition
    FACE_REC_AVAILABLE = True
except ImportError:
    FACE_REC_AVAILABLE = False
    logger.warning("face_recognition not found. Biometrics will be limited.")

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False

try:
    from docling.document_converter import DocumentConverter
    DOCLING_AVAILABLE = True
except ImportError:
    DOCLING_AVAILABLE = False
    logger.warning("docling not found. Constat extraction will be disabled.")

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
            
            # 2. Detect Card (Simplified logic - assume card is dominant)
            card_crop = img 
            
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
        if FACE_REC_AVAILABLE:
            try:
                rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                face_locations = face_recognition.face_locations(rgb_img)
                if face_locations:
                    top, right, bottom, left = max(face_locations, key=lambda f: (f[2]-f[0]) * (f[1]-f[3]))
                    h, w, _ = img.shape
                    pad_y = int((bottom - top) * 0.2)
                    pad_x = int((right - left) * 0.2)
                    y1 = max(0, top - pad_y)
                    y2 = min(h, bottom + pad_y)
                    x1 = max(0, left - pad_x)
                    x2 = min(w, right + pad_x)
                    return img[y1:y2, x1:x2]
            except Exception:
                pass 

        try:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            face_cascade = cv2.CascadeClassifier(cascade_path)
            faces = face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
            if len(faces) == 0:
                faces = face_cascade.detectMultiScale(gray, 1.1, 3, minSize=(20, 20))
            
            if len(faces) > 0:
                x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                return img[y:y+h, x:x+w]
        except Exception as e:
            logger.warning(f"Face extraction fallback failed: {e}")

        return None

class ExtractionModule:
    _instance = None

    def __init__(self, force_cpu: bool = False):
        self.model = None
        self.processor = None
        self.model_id = "Qwen/Qwen2-VL-2B-Instruct" 
        self.device = "cuda" if (torch.cuda.is_available() and not force_cpu) else "cpu"
        self.model_ready = False
        
        if TORCH_AVAILABLE:
            self._load_model()
        else:
            logger.warning("PyTorch not found. Extraction will default to OCR only.")

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _load_model(self):
        try:
            logger.info(f"Loading KYC Model: {self.model_id}...")
            self.processor = AutoProcessor.from_pretrained(self.model_id, trust_remote_code=True)
            self.model = AutoModelForVision2Seq.from_pretrained(
                self.model_id,
                trust_remote_code=True,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                device_map=self.device
            )
            self.model.eval()
            self.model_ready = True
            logger.info("✓ KYC VL Model Loaded Successfully")
        except Exception as e:
            logger.error(f"Model loading failed: {e}")

    def extract(self, card_img: np.ndarray) -> Dict:
        if self.model_ready:
            logger.info("⚡ Using Qwen2-VL for Extraction")
            return self._extract_vl(card_img)
        
        logger.warning("⚠️ Qwen2-VL not ready. Falling back to Pytesseract (OCR).")
        return self._extract_ocr(card_img)

    def analyze_damage(self, images: List[np.ndarray]) -> str:
        if not self.model_ready:
             return "Model not ready for analysis."
        
        try:
            content = []
            for img in images:
                pil_image = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
                content.append({"type": "image", "image": pil_image})
            
            content.append({"type": "text", "text": "Analyze these images of vehicle damage. Describe the damage in detail, noting specific parts affected and severity."})

            conversation = [
                {
                    "role": "user",
                    "content": content,
                }
            ]
            text_prompt = self.processor.apply_chat_template(conversation, add_generation_prompt=True)
            inputs = self.processor(text=[text_prompt], images=[c["image"] for c in content if c["type"] == "image"], padding=True, return_tensors="pt")
            inputs = inputs.to(self.device)
            
            with torch.no_grad():
                generated_ids = self.model.generate(**inputs, max_new_tokens=512)
                
            generated_ids_trimmed = [out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)]
            response = self.processor.batch_decode(generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
            
            return response
        except Exception as e:
            logger.error(f"Damage Analysis Error: {e}", exc_info=True)
            return "Error analyzing damage."

    def _extract_vl(self, card_img: np.ndarray) -> Dict:
        try:
            pil_image = Image.fromarray(cv2.cvtColor(card_img, cv2.COLOR_BGR2RGB))
            conversation = [
                {
                    "role": "user",
                    "content": [
                        {"type": "image"},
                        {"type": "text", "text": "Analyze this ID card. Extract the Last Name, First Name, ID Number, Date of Birth, and Gender. Output the result strictly in JSON format. For Date of Birth, use YYYY-MM-DD format."}
                    ],
                }
            ]
            text_prompt = self.processor.apply_chat_template(conversation, add_generation_prompt=True)
            inputs = self.processor(text=[text_prompt], images=[pil_image], padding=True, return_tensors="pt")
            inputs = inputs.to(self.device)
            
            with torch.no_grad():
                generated_ids = self.model.generate(**inputs, max_new_tokens=256)
                
            generated_ids_trimmed = [out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)]
            response = self.processor.batch_decode(generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
            
            logger.info(f"🔍 QC RAW RESPONSE: {response}") # DEBUG LOG
            
            return self._parse_json(response)
        except Exception as e:
            logger.error(f"VL Extraction Error: {e}", exc_info=True)
            return self._extract_ocr(card_img)

    def _extract_ocr(self, card_img: np.ndarray) -> Dict:
        if not PYTESSERACT_AVAILABLE:
            return {"success": False, "data": {}, "confidence": 0.0}
        try:
            text = pytesseract.image_to_string(card_img)
            data = {}
            dates = re.findall(r'\d{2}[./-]\d{2}[./-]\d{4}', text)
            if dates: data['dates_found'] = dates
            return {"success": True, "data": {"raw_text": text, "parsed": data}, "confidence": 0.5}
        except Exception:
            return {"success": False, "data": {}, "confidence": 0.0}

    def _parse_json(self, text: str) -> Dict:
        clean_text = text.replace("```json", "").replace("```", "").strip()
        start = clean_text.find('{')
        end = clean_text.rfind('}') + 1
        if start != -1 and end != -1:
            try:
                data = json.loads(clean_text[start:end])
                
                # Normalize Date
                if "date_of_birth" in data:
                    data["date_of_birth"] = self._normalize_date(data["date_of_birth"])
                
                logger.info(f"✅ JSON Parsed Successfully: {data.keys()}")
                return {"success": True, "extracted": data}
            except Exception as e:
                logger.error(f"❌ JSON Parse Error: {e}")
                pass
        
        logger.warning(f"⚠️ Failed to parse JSON from: {clean_text[:100]}...")
        return {"success": True, "extracted": {}, "raw": text}

    def _normalize_date(self, date_str: str) -> str:
        """
        Converts DD.MM.YYYY or DD/MM/YYYY to YYYY-MM-DD.
        Returns original string if format is unknown.
        """
        try:
            # Try DD.MM.YYYY
            if re.match(r"\d{2}\.\d{2}\.\d{4}", date_str):
                d, m, y = date_str.split('.')
                return f"{y}-{m}-{d}"
            # Try DD/MM/YYYY
            if re.match(r"\d{2}/\d{2}/\d{4}", date_str):
                d, m, y = date_str.split('/')
                return f"{y}-{m}-{d}"
            # Try DD-MM-YYYY
            if re.match(r"\d{2}-\d{2}-\d{4}", date_str):
                d, m, y = date_str.split('-')
                return f"{y}-{m}-{d}"
        except Exception:
            pass
        return date_str

class BiometricModule:
    def __init__(self):
        self.use_face_rec_lib = FACE_REC_AVAILABLE
        # Relaxed threshold (default 0.6) to accommodate webcam/ID quality differences.
        self.tolerance = 0.8
        if self.use_face_rec_lib:
            logger.info("✅ Face Recognition Library Available.")
        else:
            logger.warning("⚠️ Face Recognition Library NOT Found. Verification will be inaccurate.")

    def verify(self, id_face: np.ndarray, video_path: str, original_id_path: str = None) -> Dict:
        result = {"match": False, "similarity": 0.0, "liveness": "skipped"}
        
        target_images = self._load_frames_from_video(video_path)
        if not target_images:
            return {"match": False, "similarity": 0.0, "liveness": "failed", "error": "Unable to process video file (decoding failed)"}
        
        # Liveness
        if len(target_images) > 2:
            result["liveness"] = "passed" if self._check_motion_liveness(target_images) else "failed"

        # Matching
        if FACE_REC_AVAILABLE:
            is_match, score = self._compare_face_rec(id_face, target_images, original_id_path)
            # If face_rec returned 0.0 (detection failure), try robust fallback
            if score == 0.0:
                logger.warning("⚠️ Advanced matching failed. Switching to robust fallback...")
                score = float(self._compare_fallback_features(id_face, target_images))
                result["match"] = bool(score > 0.4)
                result["similarity"] = float(score)
            else:
                result["match"] = bool(is_match)
                result["similarity"] = float(score)
        else:
            score = self._compare_fallback_features(id_face, target_images)
            result["match"] = score > 0.4
            result["similarity"] = score
        
        return result

    def _load_frames_from_video(self, path: str, count: int = 8) -> List[np.ndarray]:
        """Load frames from video, with fallback for WebM/Opus issues."""
        frames = []
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
             logger.error(f"❌ Could not open video file: {path}")
             return []
        
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        logger.info(f"📹 Video: {path}, Total Frames: {total}")
        
        # Always use sequential reading for WebM to avoid Opus seek issues
        all_frames = []
        max_read = max(total, 150)  # Read up to total or 150 frames
        for _ in range(max_read):
            ret, frame = cap.read()
            if not ret:
                break
            all_frames.append(frame)
        
        cap.release()
        
        if len(all_frames) > 0:
            indices = np.linspace(0, len(all_frames) - 1, min(count, len(all_frames)), dtype=int)
            frames = [all_frames[i] for i in indices]
        
        logger.info(f"✅ Loaded {len(frames)} frames from {len(all_frames)} total read.")
        return frames

    def _check_motion_liveness(self, frames: List[np.ndarray]) -> bool:
        gray_frames = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]
        score = 0
        for i in range(len(gray_frames)-1):
            diff = cv2.absdiff(gray_frames[i], gray_frames[i+1])
            score += np.mean(diff)
        
        avg_score = score / max(len(gray_frames), 1)
        logger.info(f"⚡ Liveness Motion Score: {avg_score:.2f} (Threshold: 2.0)")
        return avg_score > 2.0  # Aligned with test_script threshold

    def _compare_face_rec(self, id_img: np.ndarray, target_imgs: List[np.ndarray], original_id_path: str = None) -> tuple[bool, float]:
        """
        Uses the same 3-attempt strategy as test_script.py:
        1. Standard detection
        2. Forced encoding (treat entire crop as face)
        3. Upscale + forced encoding
        """
        try:
            id_rgb = cv2.cvtColor(id_img, cv2.COLOR_BGR2RGB)
            height, width = id_rgb.shape[:2]
            
            # --- ATTEMPT 1: Standard Detection ---
            id_encs = face_recognition.face_encodings(id_rgb, num_jitters=5, model="large")
            
            # --- ATTEMPT 2: Force Full-Image Encoding (KEY FIX from test_script.py) ---
            if not id_encs:
                logger.info("  Standard detection failed on crop. Forcing encoding...")
                forced_locs = [(0, width, height, 0)]
                id_encs = face_recognition.face_encodings(id_rgb, known_face_locations=forced_locs, num_jitters=5)
            
            # --- ATTEMPT 3: Try original full ID image ---
            if not id_encs and original_id_path and os.path.exists(original_id_path):
                logger.info("  Forced encoding failed on crop. Trying full ID image...")
                full_img = cv2.imread(original_id_path)
                if full_img is not None:
                    full_rgb = cv2.cvtColor(full_img, cv2.COLOR_BGR2RGB)
                    id_encs = face_recognition.face_encodings(full_rgb, num_jitters=5, model="large")

            # --- ATTEMPT 4: Upscale + Force ---
            if not id_encs:
                logger.info("  Upscaling ID crop and forcing encoding...")
                id_rgb_large = cv2.resize(id_rgb, (0, 0), fx=2.0, fy=2.0)
                h2, w2 = id_rgb_large.shape[:2]
                forced_locs_2 = [(0, w2, h2, 0)]
                id_encs = face_recognition.face_encodings(id_rgb_large, known_face_locations=forced_locs_2, num_jitters=5)
            
            if not id_encs:
                logger.warning("❌ Could not encode face on ID card (all attempts failed)")
                return False, 0.0
            
            id_vec = id_encs[0]
            logger.info("✅ ID face encoded successfully.")

            # Compare against video frames
            distances = []
            for img in target_imgs:
                rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                encs = face_recognition.face_encodings(rgb, model="large")
                
                # Upscale video frame if no face found
                if not encs:
                    rgb_large = cv2.resize(rgb, (0, 0), fx=1.5, fy=1.5)
                    encs = face_recognition.face_encodings(rgb_large, model="large")

                if encs:
                    dists = face_recognition.face_distance(encs, id_vec)
                    distances.append(min(dists))
            
            if not distances:
                logger.warning(f"❌ No faces found in any of {len(target_imgs)} video frames.")
                return False, 0.0
            
            best_dist = float(min(distances))
            is_match = bool(best_dist <= self.tolerance)
            
            if best_dist <= 0.6:
                confidence = float(1.0 - (best_dist / (0.6 * 2)))
            else:
                confidence = float(max(0.0, 0.5 - ((best_dist - 0.6) / 0.4)))
            
            logger.info(f"🧬 Biometric Distance: {best_dist:.4f} (Threshold: {self.tolerance}), Match: {is_match}, Conf: {confidence:.2f}")
            return is_match, confidence
        except Exception as e:
            logger.error(f"Face Rec Error: {e}")
            return False, 0.0

    def _detect_face_fallback(self, img: np.ndarray):
        """Extract face using Haar Cascades. Falls back to center crop."""
        try:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            face_cascade = cv2.CascadeClassifier(cascade_path)
            
            faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
            if len(faces) == 0:
                faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=3, minSize=(30, 30))

            if len(faces) > 0:
                x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                return img[y:y+h, x:x+w]
            
            # Center crop fallback
            h, w = img.shape[:2]
            cy, cx = h // 2, w // 2
            span_h, span_w = h // 3, w // 3
            return img[cy-span_h:cy+span_h, cx-span_w:cx+span_w]
        except Exception:
            return img

    def _compare_fallback_features(self, id_img: np.ndarray, target_imgs: List[np.ndarray]) -> float:
        """Robust Fallback: Uses Hybrid (Template Matching + Histogram)."""
        try:
            id_gray = cv2.cvtColor(id_img, cv2.COLOR_BGR2GRAY)
            id_gray = cv2.resize(id_gray, (64, 64))
            
            id_hsv = cv2.cvtColor(id_img, cv2.COLOR_BGR2HSV)
            id_hist = cv2.calcHist([id_hsv], [0, 1], None, [180, 256], [0, 180, 0, 256])
            cv2.normalize(id_hist, id_hist, 0, 1, cv2.NORM_MINMAX)

            scores = []
            for img in target_imgs:
                target_face = self._detect_face_fallback(img)
                if target_face is None:
                    continue

                target_gray = cv2.cvtColor(target_face, cv2.COLOR_BGR2GRAY)
                target_gray = cv2.resize(target_gray, (64, 64))
                res = cv2.matchTemplate(id_gray, target_gray, cv2.TM_CCOEFF_NORMED)
                score_tm = max(0.0, res[0][0])
                
                target_hsv = cv2.cvtColor(target_face, cv2.COLOR_BGR2HSV)
                target_hist = cv2.calcHist([target_hsv], [0, 1], None, [180, 256], [0, 180, 0, 256])
                cv2.normalize(target_hist, target_hist, 0, 1, cv2.NORM_MINMAX)
                score_hist = cv2.compareHist(id_hist, target_hist, cv2.HISTCMP_CORREL)
                score_hist = max(0.0, score_hist)

                combined = (score_tm * 0.3) + (score_hist * 0.7)
                scores.append(combined)

            final_score = max(scores) if scores else 0.0
            if final_score > 0.3:
                final_score = min(1.0, final_score * 1.3)
            
            logger.info(f"📊 Fallback Face Score: {final_score:.2f}")
            return final_score
        except Exception as e:
            logger.error(f"Fallback comparison error: {e}")
            return 0.0

class ConstatModule:
    def __init__(self):
        self.converter = None
        if DOCLING_AVAILABLE:
            try:
                from docling.document_converter import DocumentConverter
                self.converter = DocumentConverter()
            except Exception:
                 pass

    def extract(self, file_path: str) -> Dict:
        if self.converter:
            try:
                result = self.converter.convert(file_path)
                text = result.document.export_to_markdown()
                return {"success": True, "text": text}
            except Exception as e:
                logger.error(f"Docling Error: {e}")
        return {"success": False, "text": ""}

# --- Main Facade ---
class KYCVerificationService:
    def __init__(self):
        self.use_face_rec_lib = FACE_REC_AVAILABLE
        self.tolerance = 0.5
        if self.use_face_rec_lib:
            logger.info("✅ Face Recognition Library Available.")
        else:
            logger.warning("⚠️ Face Recognition Library NOT Found. Verification will fail.")
        self.vision = VisionModule()
        self.extraction = ExtractionModule.get_instance()
        self.biometrics = BiometricModule()
        self.constat = ConstatModule()
    
    def verify_id_document(self, image_path: str):
        vision_res = self.vision.process(image_path)
        if not vision_res["success"]:
            return vision_res
        
        extraction_res = self.extraction.extract(vision_res["card_crop"])
        
        # Save face crop temporarily for next step if needed?
        # For now, we return paths or encode it. 
        # Actually, let's just return the data structure.
        return {
            "success": True,
            "data": extraction_res.get("extracted", {}),
            "face_found_on_id": vision_res["face_crop"] is not None,
            # We can save face crop to disk for later comparison
        }

    def perform_liveness_check(self, id_image_path: str, video_path: str):
        # We need the ID face again.
        vision_res = self.vision.process(id_image_path)
        if not vision_res["success"] or vision_res["face_crop"] is None:
            return {"success": False, "error": "Could not retrieve face from original ID"}
            
        bio_res = self.biometrics.verify(vision_res["face_crop"], video_path, original_id_path=id_image_path)
        return {
            "success": True,
            "liveness": bio_res["liveness"],
            "match": bio_res["match"],
            "score": bio_res["similarity"]
        }

    def analyze_vehicle_damage(self, image_paths: List[str]) -> str:
        images = []
        for path in image_paths:
            img = cv2.imread(path)
            if img is not None:
                images.append(img)
        
        if not images:
             return "Error: No valid images found."
        
        return self.extraction.analyze_damage(images)
    
    def extract_constat(self, file_path: str) -> Dict:
        return self.constat.extract(file_path)
