from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database import get_db
from app.models import Book, Chunk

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
