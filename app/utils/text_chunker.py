"""
Text chunking utilities for TTS optimization
"""
import re
from typing import List


def chunk_text(pages_data: List[dict], min_chars: int = 300, max_chars: int = 600) -> List[dict]:
    """
    Split text into chunks optimized for TTS
    
    Strategy:
    - Sentence-based chunking
    - Aim for 300-600 characters per chunk
    - Don't split mid-sentence
    - Keep track of page numbers
    
    Args:
        pages_data: List of page data dicts with page_number and text
        min_chars: Minimum characters per chunk (default 300)
        max_chars: Maximum characters per chunk (default 600)
        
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
        
        # Split into sentences (rough split on . ! ?)
        sentences = re.split(r'([.!?]+[\s]+)', text)
        
        # Reconstruct sentences with their punctuation
        reconstructed_sentences = []
        for i in range(0, len(sentences) - 1, 2):
            sentence = sentences[i]
            punctuation = sentences[i + 1] if i + 1 < len(sentences) else ''
            reconstructed_sentences.append(sentence + punctuation)
        
        # If odd number of splits, add the last one
        if len(sentences) % 2 == 1:
            reconstructed_sentences.append(sentences[-1])
        
        # Group sentences into chunks
        current_chunk = ""
        current_page = page_num
        
        for sentence in reconstructed_sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            # If adding this sentence would exceed max_chars and we have some content
            if current_chunk and len(current_chunk) + len(sentence) + 1 > max_chars:
                # Save current chunk
                if current_chunk.strip():
                    chunks.append({
                        "chunk_index": chunk_index,
                        "text": current_chunk.strip(),
                        "page_number": current_page,
                        "char_count": len(current_chunk.strip())
                    })
                    chunk_index += 1
                
                # Start new chunk with this sentence
                current_chunk = sentence + " "
                current_page = page_num
            else:
                # Add sentence to current chunk
                current_chunk += sentence + " "
        
        # Don't forget the last chunk from this page
        if current_chunk.strip():
            chunks.append({
                "chunk_index": chunk_index,
                "text": current_chunk.strip(),
                "page_number": current_page,
                "char_count": len(current_chunk.strip())
            })
            chunk_index += 1
    
    return chunks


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

