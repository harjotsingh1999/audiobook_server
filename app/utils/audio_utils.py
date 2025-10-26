"""
Audio utilities for TTS processing
"""
import io
import numpy as np
import soundfile as sf
from typing import List


def concatenate_audio(audio_arrays: List[np.ndarray], sample_rate: int = 24000) -> bytes:
    """
    Concatenate multiple audio arrays into a single WAV file
    
    Args:
        audio_arrays: List of numpy audio arrays
        sample_rate: Sample rate (default 24000 Hz for KittenTTS)
        
    Returns:
        WAV file as bytes
    """
    if not audio_arrays:
        raise ValueError("No audio arrays to concatenate")
    
    if len(audio_arrays) == 1:
        # Single audio, just return it
        buffer = io.BytesIO()
        sf.write(buffer, audio_arrays[0], sample_rate, format='WAV')
        return buffer.getvalue()
    
    # Concatenate all audio arrays
    concatenated = np.concatenate(audio_arrays)
    
    # Write to WAV buffer
    buffer = io.BytesIO()
    sf.write(buffer, concatenated, sample_rate, format='WAV')
    return buffer.getvalue()


def audio_duration(audio_array: np.ndarray, sample_rate: int = 24000) -> float:
    """
    Calculate audio duration in seconds
    
    Args:
        audio_array: Numpy audio array
        sample_rate: Sample rate
        
    Returns:
        Duration in seconds
    """
    return len(audio_array) / sample_rate

