from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

# Base class for all models
Base = declarative_base()

class Book(Base):
    """
    Represents a book/PDF uploaded by user
    """
    __tablename__ = "books"
    
    # Primary key - will be UUID from server parsing
    id = Column(String, primary_key=True)
    
    # Book metadata
    title = Column(String, nullable=False)
    author = Column(String, nullable=True)
    total_pages = Column(Integer, nullable=True)
    total_chunks = Column(Integer, nullable=False, default=0)
    
    # Processing status
    upload_timestamp = Column(DateTime, default=datetime.utcnow)
    parse_status = Column(String, nullable=False, default='processing')  # 'processing', 'completed', 'failed'
    error_message = Column(Text, nullable=True)
    
    # Relationship: one book has many chunks
    chunks = relationship("Chunk", back_populates="book", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Book(id={self.id}, title={self.title}, status={self.parse_status})>"


class Chunk(Base):
    """
    Represents a text chunk from a book (to be converted to audio)
    """
    __tablename__ = "chunks"
    
    # Primary key - auto-increment
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Foreign key to book
    book_id = Column(String, ForeignKey('books.id', ondelete='CASCADE'), nullable=False)
    
    # Chunk data
    chunk_index = Column(Integer, nullable=False)  # Order in book (0, 1, 2, ...)
    text = Column(Text, nullable=False)
    page_number = Column(Integer, nullable=True)
    char_count = Column(Integer, nullable=True)
    
    # Relationship: chunk belongs to a book
    book = relationship("Book", back_populates="chunks")
    
    def __repr__(self):
        return f"<Chunk(id={self.id}, book_id={self.book_id}, index={self.chunk_index})>"
