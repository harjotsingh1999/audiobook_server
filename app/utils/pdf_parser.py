"""
PDF parsing utilities using PyMuPDF
"""
import pymupdf
from langdetect import detect, LangDetectException
from typing import Tuple, List, Optional
import re


def clean_text(text: str) -> str:
    """
    Clean extracted text for better TTS readability
    
    Removes:
    - Superscript citation numbers (1, 2, 3, etc.)
    - Multiple consecutive spaces
    - Extra newlines
    - Page numbers that appear alone
    
    Args:
        text: Raw text from PDF
        
    Returns:
        Cleaned text
    """
    # Remove superscript citation numbers (usually single digits)
    # Only remove 1-2 digit numbers attached directly to punctuation
    text = re.sub(r'\.(\d{1,2})\b', '.', text)  # sentence.4 -> sentence.
    text = re.sub(r',(\d{1,2})\b', ',', text)   # word,3 -> word,
    text = re.sub(r'(\w)(\d{1,2})\.', r'\1.', text)  # phones2. -> phones.
    
    # Note: We don't remove standalone numbers because they might be legitimate
    # (e.g., "150 daily sessions" should keep the 150)
    
    # Fix hyphenated words at line breaks (com-\npany -> company)
    text = re.sub(r'(\w+)-\s*\n\s*(\w+)', r'\1\2', text)
    
    # Replace multiple newlines with single space
    text = re.sub(r'\n+', ' ', text)
    
    # Replace multiple spaces with single space
    text = re.sub(r'\s+', ' ', text)
    
    # Clean up common artifacts
    text = text.replace('�', '')  # Remove replacement characters
    
    return text.strip()


def extract_text_from_pdf(pdf_bytes: bytes) -> List[dict]:
    """
    Extract text from PDF with page numbers
    
    Args:
        pdf_bytes: PDF file content as bytes
        
    Returns:
        List of dicts with page_number and text for each page
    """
    pages_data = []
    
    try:
        # Open PDF from bytes
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            
            # Clean the text for better TTS readability
            cleaned_text = clean_text(text)
            
            pages_data.append({
                "page_number": page_num + 1,  # 1-indexed
                "text": cleaned_text
            })
        
        doc.close()
        return pages_data
        
    except Exception as e:
        raise ValueError(f"Failed to parse PDF: {str(e)}")


def detect_title(pages_data: List[dict], filename: Optional[str] = None) -> str:
    """
    Try to detect the book title from the first few pages
    
    Strategy:
    1. Look for title in metadata mentions (e.g., "BookName was previously published")
    2. Look for standalone capitalized text
    3. Extract from table of contents
    4. Use filename as fallback
    
    Args:
        pages_data: List of page data dicts
        filename: Original filename (fallback)
        
    Returns:
        Detected title or "Unknown Title"
    """
    if not pages_data:
        return filename or "Unknown Title"
    
    # Combine text from first 10 pages
    combined_text = " ".join([p["text"] for p in pages_data[:10]])
    
    # Strategy 1: Look for "TITLE was previously published" pattern
    match = re.search(r'([A-Z][A-Za-z\s:]{4,60})\s+was\s+previously\s+published', combined_text)
    if match:
        title = match.group(1).strip()
        # Clean up extra words
        title = re.sub(r'\s+(by|the)\s+', ' ', title, flags=re.IGNORECASE)
        if 5 < len(title) < 80:
            return title
    
    # Strategy 2: Look for "LIBRARY OF CONGRESS" section with title
    match = re.search(r'CATALOGING[^.]*?([A-Z][A-Za-z\s:]{5,60})\s*/\s*[A-Z]', combined_text)
    if match:
        title = match.group(1).strip()
        if 5 < len(title) < 80:
            return title
    
    # Strategy 3: Look in table of contents for title-like text before "contents"
    lines = combined_text.split('.')
    for i, line in enumerate(lines[:50]):
        line = line.strip()
        # Skip common publishers/copyright terms
        skip_terms = ['penguin', 'copyright', 'published', 'isbn', 'library', 'portfolio']
        if any(term in line.lower() for term in skip_terms):
            continue
        
        # Look for capitalized text that's not too long
        if line.isupper() and 5 < len(line) < 60:
            # Clean up
            title = re.sub(r'\s+', ' ', line).strip()
            return title
    
    # Strategy 4: Use filename (remove extension and clean up)
    if filename:
        title = filename.replace('.pdf', '').replace('_', ' ').replace('  ', ' ')
        # Remove common suffixes like "( PDFDrive )"
        title = re.sub(r'\s*\([^)]*\)\s*', ' ', title).strip()
        if 5 < len(title) < 100:
            return title
    
    return "Unknown Title"


def validate_language(text: str) -> Tuple[bool, Optional[str]]:
    """
    Check if the text is in English
    
    Args:
        text: Sample text to check
        
    Returns:
        Tuple of (is_english: bool, detected_language: Optional[str])
    """
    try:
        # Use first 1000 characters for detection
        sample = text[:1000]
        
        if not sample.strip():
            return False, None
        
        detected_lang = detect(sample)
        is_english = detected_lang == 'en'
        
        return is_english, detected_lang
        
    except LangDetectException:
        # If detection fails, assume it might be English (benefit of doubt)
        return True, None


def get_total_pages(pdf_bytes: bytes) -> int:
    """
    Get the total number of pages in a PDF
    
    Args:
        pdf_bytes: PDF file content as bytes
        
    Returns:
        Number of pages
    """
    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        page_count = len(doc)
        doc.close()
        return page_count
    except Exception:
        return 0

