from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Base
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Get database URL from environment
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL not found in environment variables!")

# Create database engine
# echo=True shows SQL queries in console (useful for learning/debugging)
engine = create_engine(DATABASE_URL, echo=True)

# Create session factory
# Session is like a "conversation" with the database
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def create_tables():
    """
    Create all tables defined in models
    """
    Base.metadata.create_all(bind=engine)
    print("✅ Database tables created successfully!")

def get_db():
    """
    Dependency that provides a database session
    FastAPI will call this for each request
    """
    db = SessionLocal()
    try:
        yield db  # Provide session to the endpoint
    finally:
        db.close()  # Always close the session
