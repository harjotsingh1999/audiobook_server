# PDF to Audiobook API - Server

FastAPI backend for PDF to audiobook conversion using KittenTTS.

## Features

- 📚 PDF upload and parsing (paragraph-based chunking)
- 🔊 Text-to-speech with 8 voices (KittenTTS)
- 🎯 Automatic text splitting for long paragraphs
- 📊 PostgreSQL database for book/chunk storage
- 🔗 Audio concatenation for seamless playback

## Architecture

- **Framework:** FastAPI
- **Database:** PostgreSQL
- **TTS Model:** KittenTTS Nano (ONNX, 23MB)
- **Chunking:** Paragraph-based (natural reading units)
- **TTS Limit:** 350 chars/segment (auto-split enabled)

## Local Development

### Prerequisites

- Python 3.11+
- PostgreSQL 14+
- espeak-ng (for phonemization)

### Setup

```bash
# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set up PostgreSQL
createdb audiobook_db_local
psql audiobook_db_local
CREATE USER audiobook_user WITH PASSWORD 'local_dev_pass';
GRANT ALL PRIVILEGES ON DATABASE audiobook_db_local TO audiobook_user;
\q

# Create .env file
echo "DATABASE_URL=postgresql://audiobook_user:local_dev_pass@localhost/audiobook_db_local" > .env

# Create tables
python create_tables.py

# Run server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### API Documentation

Visit http://localhost:8000/docs for interactive API documentation (Swagger UI).

## Production Deployment

See [ORACLE_CLOUD_DEPLOYMENT.md](../ORACLE_CLOUD_DEPLOYMENT.md) for complete deployment guide.

## API Endpoints

### Books Management
- `POST /books/upload` - Upload PDF
- `GET /books` - List all books
- `GET /books/{book_id}` - Get book details
- `GET /books/{book_id}/chunks` - Get book chunks (paginated)
- `DELETE /books/{book_id}` - Delete book

### Text-to-Speech
- `GET /tts/voices` - List available voices
- `POST /tts/generate` - Generate speech from text
- `POST /tts/generate-chunk/{book_id}/{chunk_index}` - Generate speech for chunk

### Health
- `GET /` - Root health check
- `GET /health` - Database connectivity check

## Project Structure

```
server/
├── app/
│   ├── main.py              # FastAPI app & endpoints
│   ├── models.py            # SQLAlchemy ORM models
│   ├── schemas.py           # Pydantic models
│   ├── database.py          # Database configuration
│   ├── kittentts/           # KittenTTS model code
│   │   ├── model.py         # Simplified ONNX model
│   │   └── text_utils.py    # Text processing
│   ├── services/            # Business logic
│   │   └── tts_service.py   # TTS generation service
│   └── utils/               # Utilities
│       ├── pdf_parser.py    # PDF extraction & cleaning
│       ├── text_chunker.py  # Paragraph-based chunking
│       └── audio_utils.py   # Audio concatenation
├── models/                  # TTS model files
│   └── kitten-tts-nano/
│       ├── onnx/            # ONNX model
│       └── voices/          # Voice embeddings
├── requirements.txt         # Python dependencies
├── create_tables.py         # Database setup script
└── .env                     # Environment variables (not in git)
```

## Environment Variables

Required in `.env`:
```
DATABASE_URL=postgresql://user:password@host/database
```

## Dependencies

Key packages:
- `fastapi` - Web framework
- `uvicorn` - ASGI server
- `sqlalchemy` - ORM
- `psycopg2-binary` - PostgreSQL driver
- `pymupdf` - PDF parsing
- `langdetect` - Language detection
- `phonemizer` - Text-to-phoneme conversion
- `onnxruntime` - ML model inference
- `soundfile` - Audio I/O
- `numpy` - Array operations

## License

MIT

