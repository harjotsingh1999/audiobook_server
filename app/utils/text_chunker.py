"""
Text chunking utilities optimized for reading and TTS
"""
import re
from typing import List


def chunk_text(pages_data: List[dict]) -> List[dict]:
    """
    Split text into PARAGRAPH-BASED chunks for optimal reading experience
    
    Strategy:
    - One chunk = One paragraph (natural reading unit)
    - Split on double line breaks or paragraph markers
    - No arbitrary character limits
    - Keep track of page numbers
    - TTS will handle further splitting as needed
    
    Args:
        pages_data: List of page data dicts with page_number and text
        
    Returns:
        List of chunk dicts with text, page_number, char_count, chunk_index
    """
    chunks = []
    chunk_index = 0
    
    for page in pages_data:
        page_num = page["page_number"]
        text = page["text"]
        
        # Skip empty pages
        if not text.strip():
            continue
        
        # Split into paragraphs (double line breaks or explicit markers)
        paragraphs = re.split(r'\n\s*\n+', text)
        
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            
            # Skip empty paragraphs
            if not paragraph or len(paragraph) < 50:  # Skip very short fragments
                continue
            
            chunks.append({
                "chunk_index": chunk_index,
                "text": paragraph,
                "page_number": page_num,
                "char_count": len(paragraph)
            })
            chunk_index += 1
    
    return chunks


def split_for_tts(text: str, max_chars: int = 350) -> List[str]:
    """
    Split text into TTS-friendly segments
    
    Strategy:
    - Split into sentences
    - Group sentences to fit within max_chars
    - Each segment is as long as possible without exceeding limit
    - Ensures complete sentences (no mid-sentence splits)
    
    Args:
        text: Text to split (e.g., a paragraph)
        max_chars: Maximum characters per segment (default 350 for ONNX model)
        
    Returns:
        List of text segments, each <max_chars
    """
    # Split into sentences (handle various punctuation)
    sentence_pattern = r'(?<=[.!?])\s+(?=[A-Z])'
    sentences = re.split(sentence_pattern, text)
    
    segments = []
    current_segment = ""
    
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        
        # If this single sentence is longer than max_chars, we have a problem
        # Break it at commas or semicolons as a fallback
        if len(sentence) > max_chars:
            # Try to split on commas/semicolons
            parts = re.split(r'([,;])\s+', sentence)
            reconstructed = []
            for i in range(0, len(parts) - 1, 2):
                part = parts[i]
                punct = parts[i + 1] if i + 1 < len(parts) else ''
                reconstructed.append(part + punct)
            if len(parts) % 2 == 1:
                reconstructed.append(parts[-1])
            
            # Add these parts
            for part in reconstructed:
                part = part.strip()
                if not part:
                    continue
                    
                potential = (current_segment + " " + part).strip()
                if len(potential) <= max_chars:
                    current_segment = potential
                else:
                    if current_segment:
                        segments.append(current_segment)
                    current_segment = part if len(part) <= max_chars else part[:max_chars]
        else:
            # Normal sentence processing
            potential = (current_segment + " " + sentence).strip()
            
            if len(potential) <= max_chars:
                current_segment = potential
            else:
                # Current segment is full, save it and start new one
                if current_segment:
                    segments.append(current_segment)
                current_segment = sentence
    
    # Don't forget the last segment
    if current_segment:
        segments.append(current_segment)
    
    return segments


def get_text_stats(chunks: List[dict]) -> dict:
    """
    Get statistics about the chunked text
    
    Args:
        chunks: List of chunk dicts
        
    Returns:
        Dict with stats (total_chunks, avg_chunk_size, min_size, max_size)
    """
    if not chunks:
        return {
            "total_chunks": 0,
            "avg_chunk_size": 0,
            "min_size": 0,
            "max_size": 0
        }
    
    chunk_sizes = [c["char_count"] for c in chunks]
    
    return {
        "total_chunks": len(chunks),
        "avg_chunk_size": sum(chunk_sizes) // len(chunk_sizes),
        "min_size": min(chunk_sizes),
        "max_size": max(chunk_sizes)
    }
