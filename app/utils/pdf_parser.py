"""
PDF parsing utilities using PyMuPDF
"""
import pymupdf
from langdetect import detect, LangDetectException
from typing import Tuple, List, Optional
import re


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
            
            pages_data.append({
                "page_number": page_num + 1,  # 1-indexed
                "text": text.strip()
            })
        
        doc.close()
        return pages_data
        
    except Exception as e:
        raise ValueError(f"Failed to parse PDF: {str(e)}")


def detect_title(pages_data: List[dict]) -> str:
    """
    Try to detect the book title from the first few pages
    
    Simple heuristic: Look for the first substantial line in the first 2 pages
    
    Args:
        pages_data: List of page data dicts
        
    Returns:
        Detected title or "Unknown Title"
    """
    if not pages_data:
        return "Unknown Title"
    
    # Look at first 2 pages
    for page in pages_data[:2]:
        text = page["text"]
        lines = text.split('\n')
        
        for line in lines:
            line = line.strip()
            # Look for a line that's substantial but not too long
            if 5 < len(line) < 100 and not line.isupper():
                # Clean up the title
                title = re.sub(r'\s+', ' ', line)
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

