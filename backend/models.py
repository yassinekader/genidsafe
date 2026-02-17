from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from database import Base
import datetime

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True) # Hash Identifier
    first_name = Column(String, index=True)
    last_name = Column(String, index=True)
    id_number = Column(String, unique=True, index=True)
    role = Column(String, default="user") # 'user' or 'admin'
    
    id_image_path = Column(String, nullable=True) # Path to ID image
    video_path = Column(String, nullable=True) # Path to Video
    
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    claims = relationship("Claim", back_populates="owner")

class Claim(Base):
    __tablename__ = "claims"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"))
    date = Column(String) # Stored as string for simplicity "YYYY-MM-DD"
    type = Column(String)
    status = Column(String, default="Under Review") # Approved, Rejected, Under Review
    damage_description = Column(Text)
    ai_reasoning = Column(Text)
    constat_text = Column(Text)
    
    constat_path = Column(String, nullable=True) # Path to Constat PDF/Img
    damage_images_path = Column(Text, nullable=True) # JSON list of paths
    
    est_amount = Column(String)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    owner = relationship("User", back_populates="claims")
