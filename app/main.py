from fastapi import FastAPI, Depends, UploadFile, File, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database import get_db
from app.models import Book, Chunk
from app.schemas import BookUploadResponse, BookDetail, ChunkListResponse, ChunkDetail
from app.utils.pdf_parser import extract_text_from_pdf, detect_title, validate_language, get_total_pages
from app.utils.text_chunker import chunk_text, get_text_stats
import uuid
from datetime import datetime

# Create FastAPI app
app = FastAPI(
    title="PDF to Audiobook API",
    description="Backend API for PDF to audiobook conversion",
    version="0.1.0"
)

@app.get("/")
def read_root():
    """
    Root endpoint - health check
    """
    return {
        "message": "Welcome to PDF to Audiobook API",
        "status": "running",
        "version": "0.1.0"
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

@app.get("/books")
def get_books(db: Session = Depends(get_db)):
    """
    Get all books
    """
    books = db.query(Book).all()
    return {
        "count": len(books),
        "books": books
    }


@app.post("/books/upload", response_model=BookUploadResponse)
async def upload_pdf(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload a PDF file for processing
    
    Steps:
    1. Validate it's a PDF
    2. Extract text from all pages
    3. Detect title
    4. Validate language (English only)
    5. Chunk the text
    6. Store in database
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
        
        # Chunk the text
        chunks_data = chunk_text(pages_data)
        
        if not chunks_data:
            raise HTTPException(status_code=400, detail="Failed to create text chunks")
        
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
            message=f"Successfully processed PDF: {len(chunks_data)} chunks created"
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


@app.get("/books/{book_id}", response_model=BookDetail)
def get_book(book_id: str, db: Session = Depends(get_db)):
    """
    Get details of a specific book
    """
    book = db.query(Book).filter(Book.id == book_id).first()
    
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    return book


@app.get("/books/{book_id}/chunks", response_model=ChunkListResponse)
def get_book_chunks(
    book_id: str,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    Get chunks for a specific book (paginated)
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


@app.delete("/books/{book_id}")
def delete_book(book_id: str, db: Session = Depends(get_db)):
    """
    Delete a book and all its chunks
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
