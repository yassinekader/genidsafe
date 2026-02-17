from fastapi import APIRouter, File, UploadFile, HTTPException, Form, Depends
from pydantic import BaseModel
from typing import Optional
import shutil
import os
import uuid
import hashlib
from sqlalchemy.orm import Session
from database import get_db, engine, Base
from models import User, Claim
from services.kyc_engine import KYCVerificationService
from datetime import datetime

# Create tables
Base.metadata.create_all(bind=engine)

router = APIRouter()
kyc_service = KYCVerificationService()

# In-memory session map for multi-step registration (temporary until finalized)
user_sessions = {}

TEMP_DIR = "temp_uploads"
os.makedirs(TEMP_DIR, exist_ok=True)

class UserInfo(BaseModel):
    first_name: str
    last_name: str
    email: str
    dob: Optional[str] = None
    id_number: Optional[str] = None

# Helper to generate hash ID
def generate_user_id(info: UserInfo) -> str:
    raw = f"{info.first_name}_{info.last_name}_{info.id_number}".lower()
    return hashlib.sha256(raw.encode()).hexdigest()[:16]

def compare_user_info(user_info: dict, extracted_data: dict) -> list:
    errors = []
    def normalize(s): return str(s).strip().lower() if s else ""
    u_last = normalize(user_info.get("last_name"))
    e_last = normalize(extracted_data.get("last_name"))
    if u_last and e_last and u_last != e_last:
        errors.append(f"Last name mismatch: '{user_info.get('last_name')}' vs '{extracted_data.get('last_name')}'")
    u_first = normalize(user_info.get("first_name"))
    e_first = normalize(extracted_data.get("first_name"))
    if u_first and e_first and u_first != e_first:
        errors.append(f"First name mismatch: '{user_info.get('first_name')}' vs '{extracted_data.get('first_name')}'")
    return errors

@router.post("/register/info")
async def register_info(info: UserInfo, db: Session = Depends(get_db)):
    # Generate Hash ID
    user_hash = generate_user_id(info)
    
    # Check if user exists, if not create
    user = db.query(User).filter(User.id == user_hash).first()
    if not user:
        user = User(
            id=user_hash,
            first_name=info.first_name,
            last_name=info.last_name,
            id_number=info.id_number,
            role="user" 
        )
        db.add(user)
        db.commit()
    
    # Create temporal session for the flow
    session_id = str(uuid.uuid4())
    user_sessions[session_id] = {
        "info": info.dict(),
        "user_id": user_hash,
        "step": "info_completed"
    }
    return {"session_id": session_id, "user_id": user_hash, "message": "Info received"}

@router.post("/admin/login")
async def admin_login(data: dict):
    username = data.get("username", "")
    password = data.get("password", "")
    if username == "admin" and password == "admin":
        return {"success": True, "role": "admin"}
    raise HTTPException(status_code=401, detail="Invalid admin credentials")

@router.post("/login")
async def login(first_name: str = Form(...), last_name: str = Form(...), id_number: str = Form(...), db: Session = Depends(get_db)):

    # Re-generate hash
    raw = f"{first_name}_{last_name}_{id_number}".lower()
    user_id = hashlib.sha256(raw.encode()).hexdigest()[:16]
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    return {"success": True, "session_id": user.id, "role": user.role, "user": {"first_name": user.first_name, "last_name": user.last_name}}

from fastapi.responses import FileResponse

@router.get("/files/{filename}")
async def get_file(filename: str):
    # Security check: prevent directory traversal
    if ".." in filename or "/" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    
    path = os.path.join(TEMP_DIR, filename)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(path)

@router.post("/register/upload-id")
async def upload_id(session_id: str = Form(...), file: UploadFile = File(...), db: Session = Depends(get_db)):
    if session_id not in user_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    file_path = f"{TEMP_DIR}/{session_id}_id.jpg"
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    user_sessions[session_id]["id_path"] = file_path
    
    # Save to User DB if user_id exists
    if "user_id" in user_sessions[session_id]:
        user = db.query(User).filter(User.id == user_sessions[session_id]["user_id"]).first()
        if user:
            user.id_image_path = file_path
            db.commit()

    result = kyc_service.verify_id_document(file_path)
    
    if not result["success"]:
        return {"success": False, "error": result.get("error")}

    extracted_data = result.get("data", {})
    user_info = user_sessions[session_id]["info"]
    mismatches = compare_user_info(user_info, extracted_data)
    
    if mismatches:
        return {"success": False, "error": "Data mismatch", "details": mismatches}
    
    user_sessions[session_id]["extracted_data"] = extracted_data
    return {"success": True, "extracted": extracted_data, "face_found": result.get("face_found_on_id")}

@router.post("/register/verify-video")
async def verify_video(session_id: str = Form(...), file: UploadFile = File(...), db: Session = Depends(get_db)):
    if session_id not in user_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    if "id_path" not in user_sessions[session_id]:
        raise HTTPException(status_code=400, detail="ID not uploaded yet")

    video_path = f"{TEMP_DIR}/{session_id}_video.webm"
    with open(video_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    id_path = user_sessions[session_id]["id_path"]
    
    # Save Video path to DB
    if "user_id" in user_sessions[session_id]:
        user = db.query(User).filter(User.id == user_sessions[session_id]["user_id"]).first()
        if user:
            user.video_path = video_path
            db.commit()

    verification = kyc_service.perform_liveness_check(id_path, video_path)
    
    status = "approved" if verification.get("success") and verification.get("match") else "rejected"
    reject_reason = verification.get("error") or ("Face mismatch" if not verification.get("match") else None)
    
    user_sessions[session_id]["status"] = status
    return {"success": True, "verification_result": verification, "final_status": status, "reject_reason": reject_reason}

@router.post("/register/analyze-damage")
async def analyze_damage(session_id: str = Form(...), files: list[UploadFile] = File(...)):
    # Note: Added session_id param to track files
    temp_paths = []
    try:
        for file in files:
            temp_filename = f"{TEMP_DIR}/damage_{uuid.uuid4()}_{file.filename}"
            with open(temp_filename, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
            temp_paths.append(temp_filename)
        
        # Store paths in session for later saving to Claim
        if session_id in user_sessions:
            user_sessions[session_id]["damage_paths"] = temp_paths

        description = kyc_service.analyze_vehicle_damage(temp_paths)
        return {"success": True, "damage_description": description}
    except Exception as e:
        return {"success": False, "error": str(e)}
    # Do NOT remove files if we want to save them to claim
    # finally:
    #     for path in temp_paths:
    #         if os.path.exists(path): os.remove(path)

@router.post("/register/upload-constat")
async def upload_constat(session_id: str = Form(...), file: UploadFile = File(...)):
    # Added session_id param
    temp_filename = f"{TEMP_DIR}/constat_{uuid.uuid4()}_{file.filename}"
    with open(temp_filename, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    if session_id in user_sessions:
        user_sessions[session_id]["constat_path"] = temp_filename

    try:
        result = kyc_service.extract_constat(temp_filename)
        return result
    except Exception as e:
        return {"success": False, "error": str(e)}

@router.post("/register/evaluate-claim")
async def evaluate_claim(data: dict, db: Session = Depends(get_db)):
    print(f"DEBUG: evaluate_claim called with keys: {data.keys()}")
    damage_text = data.get("damage_description")
    constat_text = data.get("constat_text")
    session_id = data.get("session_id")
    print(f"DEBUG: session_id type: {type(session_id)}, value: {session_id}")
    
    if not damage_text or not constat_text:
        return {"success": False, "error": "Missing data."}

    from services.evaluation_engine import EvaluationEngine
    engine = EvaluationEngine()
    result = engine.evaluate_claim(damage_text, constat_text)
    
    # Save to DB if we have a valid user session
    if session_id and session_id in user_sessions:
        print(f"DEBUG: Found session {session_id} in user_sessions. User ID: {user_sessions[session_id].get('user_id')}")
        user_id = user_sessions[session_id]["user_id"]
        
        # Retrieve paths from session
        damage_paths = user_sessions[session_id].get("damage_paths", [])
        constat_path = user_sessions[session_id].get("constat_path")
        
        import json
        new_claim = Claim(
            id=f"CLM-{uuid.uuid4().hex[:8].upper()}",
            user_id=user_id,
            date=datetime.now().strftime("%Y-%m-%d"),
            type="Vehicle Accident",
            status="Approved" if result.get("status") == "approved" else "Under Review",
            damage_description=damage_text,
            ai_reasoning=result.get("reasoning"),
            constat_text=constat_text,
            est_amount="$1,200 (Est.)",
            constat_path=constat_path,
            damage_images_path=json.dumps(damage_paths)
        )
        db.add(new_claim)
        db.commit()
        print(f"DEBUG: Claim saved to DB. ID: {new_claim.id}")
    else:
        print(f"DEBUG: Session {session_id} NOT found in user_sessions keys: {list(user_sessions.keys())}")
        
    return result

@router.get("/dashboard/claims/{user_id}")
async def get_claims(user_id: str, db: Session = Depends(get_db)):
    claims = db.query(Claim).filter(Claim.user_id == user_id).all()
    # Serialize
    return {"claims": [
        {
            "id": c.id, "date": c.date, "type": c.type, 
            "status": c.status, "amount": c.est_amount, 
            "damage_description": c.damage_description, 
            "ai_reasoning": c.ai_reasoning
        } for c in claims
    ]}

@router.post("/chat")
async def chat_bot(data: dict, db: Session = Depends(get_db)):
    session_id = data.get("session_id") # This is user_id in the new flow
    message = data.get("message")
    
    # 1. Fetch User Claims
    claims = db.query(Claim).filter(Claim.user_id == session_id).all()
    claims_data = [{
        "id": c.id, "date": c.date, "status": c.status, 
        "damage_description": c.damage_description, 
        "ai_reasoning": c.ai_reasoning
    } for c in claims]
    
    from services.rag_engine import RAGEngine
    rag = RAGEngine()
    response = rag.chat(claims_data, message)
    return {"reply": response}

# --- ADMIN ROUTES ---

@router.get("/admin/claims")
async def admin_get_claims(db: Session = Depends(get_db)):
    # Join with User to get names
    results = db.query(Claim, User).join(User, Claim.user_id == User.id).all()
    data = []
    
    # Helper for filename
    def get_fname(path): return os.path.basename(path) if path else None
    
    import json
    for claim, user in results:
        damage_files = []
        if claim.damage_images_path:
            try:
                paths = json.loads(claim.damage_images_path)
                damage_files = [get_fname(p) for p in paths]
            except: pass
            
        data.append({
            "id": claim.id,
            "user_name": f"{user.first_name} {user.last_name}",
            "date": claim.date,
            "status": claim.status,
            "damage": claim.damage_description,
            "score": 85 if claim.status == "Approved" else 45, 
            "reasoning": claim.ai_reasoning,
            # Files
            "constat_file": get_fname(claim.constat_path),
            "damage_files": damage_files,
            "id_file": get_fname(user.id_image_path),
            "video_file": get_fname(user.video_path)
        })
    return {"claims": data}

@router.post("/admin/verify/{claim_id}")
async def admin_verify_claim(claim_id: str, data: dict, db: Session = Depends(get_db)):
    status = data.get("status") # Approved / Rejected
    claim = db.query(Claim).filter(Claim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    
    claim.status = status
    db.commit()
    return {"success": True}

@router.post("/admin/chat")
async def admin_chat(data: dict, db: Session = Depends(get_db)):
    message = data.get("message")
    # For admin, load ALL claims as context? Or let RAG tool decide? 
    # For now, let's load a summary of all claims
    all_claims = db.query(Claim).all()
    # We can't dump everything into context. 
    # Let's simple pass a high level summary: "Total claims: X, Pending: Y"
    
    total = len(all_claims)
    pending = len([c for c in all_claims if c.status == "Under Review"])
    approved = len([c for c in all_claims if c.status == "Approved"])
    
    context = [
        {"id": "GLOBAL", "date": "Today", "status": "REPORT", 
         "damage_description": f"Total Claims: {total}. Pending: {pending}. Approved: {approved}.", 
         "ai_reasoning": "Global System Report"}
    ]
    
    # Also add top 5 recent claims
    for c in all_claims[:5]:
         context.append({
            "id": c.id, "status": c.status, "damage_description": c.damage_description[:50]+"..."
         })

    from services.rag_engine import RAGEngine
    rag = RAGEngine()
    response = rag.chat(context, message)
    return {"reply": response}
