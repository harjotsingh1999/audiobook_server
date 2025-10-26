"""
Pydantic schemas for API request/response models
"""
from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class BookUploadResponse(BaseModel):
    """Response after uploading a PDF"""
    book_id: str
    title: str
    total_pages: int
    total_chunks: int
    parse_status: str
    message: str
    
    class Config:
        from_attributes = True


class BookDetail(BaseModel):
    """Detailed book information"""
    id: str
    title: str
    author: Optional[str]
    total_pages: Optional[int]
    total_chunks: int
    upload_timestamp: datetime
    parse_status: str
    error_message: Optional[str]
    
    class Config:
        from_attributes = True


class ChunkDetail(BaseModel):
    """Individual chunk information"""
    id: int
    chunk_index: int
    text: str
    page_number: Optional[int]
    char_count: Optional[int]
    
    class Config:
        from_attributes = True


class ChunkListResponse(BaseModel):
    """Response for listing chunks"""
    book_id: str
    total_chunks: int
    chunks: list[ChunkDetail]


class ErrorResponse(BaseModel):
    """Error response model"""
    error: str
    detail: Optional[str] = None


# TTS Schemas
class TTSRequest(BaseModel):
    """Request for TTS generation"""
    text: str
    voice: Optional[str] = "expr-voice-5-m"  # Default male voice
    speed: Optional[float] = 1.0
    
    class Config:
        json_schema_extra = {
            "example": {
                "text": "Hello world, this is a test of the text to speech system.",
                "voice": "expr-voice-5-m",
                "speed": 1.0
            }
        }


class VoiceInfo(BaseModel):
    """Information about available voices"""
    voices: list[str]
    default: str = "expr-voice-5-m"

