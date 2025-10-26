from fastapi import FastAPI, Depends, UploadFile, File, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database import get_db
from app.models import Book, Chunk
from app.schemas import (
    BookUploadResponse, BookDetail, ChunkListResponse, ChunkDetail,
    TTSRequest, VoiceInfo
)
from app.utils.pdf_parser import extract_text_from_pdf, detect_title, validate_language, get_total_pages
from app.utils.text_chunker import chunk_text, get_text_stats
from app.services.tts_service import tts_service
import uuid
from datetime import datetime

# Create FastAPI app
app = FastAPI(
    title="PDF to Audiobook API",
    description="""
    Backend API for PDF to audiobook conversion using KittenTTS
    
    ## Features
    - 📚 Upload and parse PDF files (paragraph-based chunking)
    - 🔊 Convert text to speech (8 voices available)
    - 🎯 Automatic text splitting for long paragraphs
    - 📊 Book and chunk management
    
    ## Chunking Strategy
    - Chunks = Paragraphs (natural reading units)
    - TTS auto-splits paragraphs into <350 char segments
    - Audio is concatenated seamlessly
    
    ## Usage
    1. Upload a PDF using POST /books/upload
    2. Get chunks using GET /books/{book_id}/chunks
    3. Generate audio using POST /tts/generate or POST /tts/generate-chunk
    """,
    version="0.2.0"
)

@app.on_event("startup")
async def startup_event():
    """Preload the TTS model on startup"""
    print("\n" + "="*50)
    print("🚀 Starting server...")
    print("="*50)
    try:
        # This will trigger TTS service initialization
        voices = tts_service.available_voices
        print(f"✅ TTS Service loaded with {len(voices)} voices")
        print(f"   Voices: {voices}")
    except Exception as e:
        print(f"❌ Error loading TTS service: {e}")
        import traceback
        traceback.print_exc()
    print("="*50 + "\n")

@app.get("/")
def read_root():
    """
    Root endpoint - health check
    """
    return {
        "message": "Welcome to PDF to Audiobook API",
        "status": "running",
        "version": "0.2.0",
        "chunking": "paragraph-based",
        "tts_limit": "350 chars per segment (auto-split enabled)"
    }

@app.get("/health")
def health_check(db: Session = Depends(get_db)):
    """
    Health check endpoint that also verifies database connection
    """
    try:
        # Try a simple query to verify DB connection
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(e)
        }

# ============================================================================
# Books Management Endpoints
# ============================================================================

@app.get("/books", tags=["Books"])
def get_books(db: Session = Depends(get_db)):
    """
    **Get all books**
    
    Returns a list of all books in the database with their metadata.
    """
    books = db.query(Book).all()
    return {
        "count": len(books),
        "books": books
    }


@app.post("/books/upload", response_model=BookUploadResponse, tags=["Books"])
async def upload_pdf(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    **Upload a PDF file for processing**
    
    Steps:
    1. Validate it's a PDF
    2. Extract text from all pages
    3. Detect title
    4. Validate language (English only)
    5. Chunk by paragraphs (natural reading units)
    6. Store in database
    
    **New**: Paragraph-based chunking for optimal reading and TTS
    """
    # Validate file type
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
    
    try:
        # Read PDF bytes
        pdf_bytes = await file.read()
        
        if len(pdf_bytes) == 0:
            raise HTTPException(status_code=400, detail="Empty PDF file")
        
        # Extract text from PDF
        pages_data = extract_text_from_pdf(pdf_bytes)
        
        if not pages_data:
            raise HTTPException(status_code=400, detail="Could not extract text from PDF")
        
        # Combine all text for language detection
        full_text = " ".join([p["text"] for p in pages_data])
        
        if not full_text.strip():
            raise HTTPException(status_code=400, detail="PDF appears to be empty or contains only images")
        
        # Validate language
        is_english, detected_lang = validate_language(full_text)
        if not is_english:
            raise HTTPException(
                status_code=400,
                detail=f"Only English PDFs are supported. Detected language: {detected_lang or 'unknown'}"
            )
        
        # Detect title (pass filename as fallback)
        title = detect_title(pages_data, filename=file.filename)
        
        # Get total pages
        total_pages = get_total_pages(pdf_bytes)
        
        # Chunk the text (PARAGRAPH-BASED now!)
        chunks_data = chunk_text(pages_data)
        
        if not chunks_data:
            raise HTTPException(status_code=400, detail="Failed to create text chunks")
        
        # Get stats
        stats = get_text_stats(chunks_data)
        print(f"📊 Chunking stats: {stats}")
        
        # Generate unique ID for the book
        book_id = str(uuid.uuid4())
        
        # Create book record
        book = Book(
            id=book_id,
            title=title,
            author=None,  # We can add author detection later
            total_pages=total_pages,
            total_chunks=len(chunks_data),
            upload_timestamp=datetime.utcnow(),
            parse_status='completed',
            error_message=None
        )
        
        db.add(book)
        db.flush()  # Get the book ID before adding chunks
        
        # Create chunk records
        for chunk_data in chunks_data:
            chunk = Chunk(
                book_id=book_id,
                chunk_index=chunk_data["chunk_index"],
                text=chunk_data["text"],
                page_number=chunk_data["page_number"],
                char_count=chunk_data["char_count"]
            )
            db.add(chunk)
        
        # Commit everything
        db.commit()
        db.refresh(book)
        
        return BookUploadResponse(
            book_id=book.id,
            title=book.title,
            total_pages=book.total_pages,
            total_chunks=book.total_chunks,
            parse_status=book.parse_status,
            message=f"Successfully processed PDF: {len(chunks_data)} chunks created (avg {stats['avg_chunk_size']} chars)"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # If anything fails, try to record the error
        book_id = str(uuid.uuid4())
        book = Book(
            id=book_id,
            title=file.filename,
            total_chunks=0,
            parse_status='failed',
            error_message=str(e)
        )
        db.add(book)
        db.commit()
        
        raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(e)}")


@app.get("/books/{book_id}", response_model=BookDetail, tags=["Books"])
def get_book(book_id: str, db: Session = Depends(get_db)):
    """
    **Get details of a specific book**
    
    Returns book metadata including title, author, page count, chunk count, and processing status.
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    return book


@app.get("/books/{book_id}/chunks", response_model=ChunkListResponse, tags=["Books"])
def get_book_chunks(
    book_id: str,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    **Get chunks for a specific book (paginated)**
    
    Returns text chunks from a book with pagination support.
    Now returns paragraph-based chunks!
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    # Get chunks with pagination
    chunks = db.query(Chunk).filter(
        Chunk.book_id == book_id
    ).order_by(
        Chunk.chunk_index
    ).offset(skip).limit(limit).all()
    
    return ChunkListResponse(
        book_id=book_id,
        total_chunks=book.total_chunks,
        chunks=[ChunkDetail.model_validate(c) for c in chunks]
    )


@app.delete("/books/{book_id}", tags=["Books"])
def delete_book(book_id: str, db: Session = Depends(get_db)):
    """
    **Delete a book and all its chunks**
    
    Permanently removes a book and all associated chunks from the database.
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    db.delete(book)
    db.commit()
    
    return {
        "message": f"Book '{book.title}' deleted successfully",
        "book_id": book_id
    }


# ============================================================================
# TTS (Text-to-Speech) Endpoints
# ============================================================================

@app.get("/tts/voices", response_model=VoiceInfo, tags=["Text-to-Speech"])
def get_voices():
    """
    **Get list of available TTS voices**
    
    Returns all available voices with their IDs.
    
    ### Voice Naming Convention:
    - `expr-voice-X-m`: Male voice (X = 2-5)
    - `expr-voice-X-f`: Female voice (X = 2-5)
    
    Higher numbers (4, 5) are generally more expressive.
    """
    return VoiceInfo(
        voices=tts_service.available_voices,
        default="expr-voice-5-m"
    )


@app.post(
    "/tts/generate",
    response_class=Response,
    responses={
        200: {
            "description": "Audio file generated successfully",
            "content": {"audio/wav": {"example": "Binary WAV audio data"}}
        },
        400: {"description": "Bad request (invalid text, voice, or speed)"},
        500: {"description": "TTS generation failed"}
    },
    tags=["Text-to-Speech"],
    summary="Generate speech from text"
)
def generate_speech(request: TTSRequest):
    """
    **Generate speech audio from text using KittenTTS**
    
    ### How to use in Swagger UI:
    1. Click "Try it out" button
    2. Edit the JSON request body below
    3. Click "Execute"
    4. Click "Download" to save the audio file
    
    ### Request Body Example:
    ```json
    {
        "text": "Hello! Welcome to the audiobook API.",
        "voice": "expr-voice-5-m",
        "speed": 1.0
    }
    ```
    
    ### Available Voices:
    - `expr-voice-2-m`, `expr-voice-3-m`, `expr-voice-4-m`, `expr-voice-5-m` (Male)
    - `expr-voice-2-f`, `expr-voice-3-f`, `expr-voice-4-f`, `expr-voice-5-f` (Female)
    
    ### Parameters:
    - **text**: Text to convert to speech (no hard limit, auto-splits if >350 chars)
    - **voice**: Voice ID (see /tts/voices for full list)
    - **speed**: Speech speed (0.5 = slow, 1.0 = normal, 2.0 = fast)
    
    ### Auto-Splitting:
    - If text >350 chars, it's automatically split into segments
    - Audio segments are concatenated seamlessly
    - Returns a single WAV file
    
    ### Returns:
    - WAV audio file (24kHz, mono)
    - Content-Type: `audio/wav`
    """
    try:
        if not request.text.strip():
            raise HTTPException(status_code=400, detail="Text cannot be empty")
        
        # Validate speed
        if not (0.5 <= request.speed <= 2.0):
            raise HTTPException(
                status_code=400,
                detail="Speed must be between 0.5 and 2.0"
            )
        
        # Generate audio (with auto-splitting for long text)
        audio_bytes = tts_service.generate_audio(
            text=request.text,
            voice=request.voice,
            speed=request.speed,
            auto_split=True  # Enable automatic splitting
        )
        
        # Return as WAV file
        return Response(
            content=audio_bytes,
            media_type="audio/wav",
            headers={
                "Content-Disposition": "inline; filename=speech.wav"
            }
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {str(e)}")


@app.post("/tts/generate-chunk/{book_id}/{chunk_index}", tags=["Text-to-Speech"])
def generate_chunk_audio(
    book_id: str,
    chunk_index: int,
    voice: str = "expr-voice-5-m",
    speed: float = 1.0,
    db: Session = Depends(get_db)
):
    """
    **Generate audio for a specific book chunk (paragraph)**
    
    This is the main endpoint for audiobook playback:
    1. Fetches the chunk (paragraph) from the database
    2. Automatically splits into TTS-friendly segments if needed
    3. Generates audio for each segment
    4. Concatenates into a single audio file
    5. Returns the audio
    
    ### How it works:
    - Chunk = 1 paragraph (~500-1500 chars)
    - If paragraph >350 chars, it's auto-split into sentences
    - Each sentence group <350 chars gets converted to audio
    - All audio segments are concatenated
    - Client receives 1 seamless WAV file per chunk
    
    ### Args:
        book_id: Book UUID
        chunk_index: Index of the chunk (0-based)
        voice: Voice to use (default: expr-voice-5-m)
        speed: Speech speed (default: 1.0)
        
    ### Returns:
        Audio file (WAV format, 24kHz mono)
    """
    # Get the chunk
    chunk = db.query(Chunk).filter(
        Chunk.book_id == book_id,
        Chunk.chunk_index == chunk_index
    ).first()
    
    if not chunk:
        raise HTTPException(
            status_code=404,
            detail=f"Chunk {chunk_index} not found for book {book_id}"
        )
    
    try:
        print(f"🎬 Generating audio for chunk {chunk_index} ({chunk.char_count} chars)")
        
        # Generate audio (with automatic splitting for long paragraphs)
        audio_bytes = tts_service.generate_audio(
            text=chunk.text,
            voice=voice,
            speed=speed,
            auto_split=True  # Enable automatic splitting
        )
        
        # Return as WAV file
        return Response(
            content=audio_bytes,
            media_type="audio/wav",
            headers={
                "Content-Disposition": f"inline; filename=chunk_{chunk_index}.wav"
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {str(e)}")
