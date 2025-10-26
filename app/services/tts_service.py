"""
TTS (Text-to-Speech) service using KittenTTS

This service handles:
1. Loading the KittenTTS model (once, on startup)
2. Generating audio from text
3. Managing voice options
4. Splitting long text and concatenating audio

Architecture:
- Model files are stored in: server/models/kitten-tts-nano/
- KittenTTS code is in: server/app/kittentts/
- This makes the server self-contained and deployable
"""
import os
from pathlib import Path
import tempfile
from typing import Optional, List
import numpy as np

# Import our simplified KittenTTS (no misaki dependency)
from app.kittentts.model import KittenTTS
from app.utils.text_chunker import split_for_tts
from app.utils.audio_utils import concatenate_audio


class TTSService:
    """
    Singleton service for Text-to-Speech generation
    
    Why singleton? 
    - Loading the model is expensive (takes time + memory)
    - We want to load it ONCE when the server starts
    - All requests reuse the same model instance
    """
    
    _instance = None
    _model = None
    
    def __new__(cls):
        """Singleton pattern - only one instance exists"""
        if cls._instance is None:
            cls._instance = super(TTSService, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize the TTS model (only runs once)"""
        if self._model is None:
            print("🎤 Loading KittenTTS model...")
            
            # Path to the local model (in server/models/)
            server_dir = Path(__file__).parent.parent.parent
            model_dir = server_dir / "models" / "kitten-tts-nano"
            model_path = str(model_dir / "onnx" / "model_quantized.onnx")
            
            # Load voice embeddings from .bin files
            voices_dir = model_dir / "voices"
            voices_files = list(voices_dir.glob("*.bin"))
            voices_dict = {}
            
            print(f"📂 Loading voices from: {voices_dir}")
            for voice_file in voices_files:
                voice_name = voice_file.stem  # e.g., "expr-voice-5-m"
                voices_dict[voice_name] = np.fromfile(str(voice_file), dtype=np.float32)
                print(f"   ✓ Loaded: {voice_name}")
            
            # Initialize the model (simplified version, no misaki needed!)
            print(f"📦 Loading ONNX model from: {model_path}")
            self._model = KittenTTS(
                model_path=model_path,
                voices_dict=voices_dict
            )
            
            print(f"✅ KittenTTS loaded! Available voices: {self.available_voices}")
    
    @property
    def available_voices(self):
        """Get list of available voice options"""
        if self._model:
            return self._model.available_voices
        return []
    
    def generate_audio(
        self, 
        text: str, 
        voice: str = "expr-voice-5-m",
        speed: float = 1.0,
        auto_split: bool = True
    ) -> bytes:
        """
        Generate audio from text with automatic splitting for long paragraphs
        
        Args:
            text: Text to convert to speech (can be long paragraph)
            voice: Voice ID (e.g., "expr-voice-5-m" for male, "expr-voice-5-f" for female)
            speed: Speech speed (1.0 = normal, 0.8 = slower, 1.2 = faster)
            auto_split: If True, automatically split long text and concatenate audio
            
        Returns:
            Audio data as bytes (WAV format)
            
        How it works:
        1. If text <= 350 chars: Generate directly
        2. If text > 350 chars and auto_split=True:
           - Split into sentences grouped <350 chars
           - Generate audio for each segment
           - Concatenate all audio into one WAV
        3. If text > 350 chars and auto_split=False: Raise error
        """
        if not self._model:
            raise RuntimeError("TTS model not initialized")
        
        # Validate voice
        if voice not in self.available_voices:
            raise ValueError(f"Voice '{voice}' not found. Available: {self.available_voices}")
        
        # Check if text needs splitting
        if len(text) <= 350:
            # Short text - generate directly
            audio_np = self._model.generate(text, voice=voice, speed=speed)
            return concatenate_audio([audio_np])
        
        # Long text - check if auto_split is enabled
        if not auto_split:
            raise ValueError(f"Text too long ({len(text)} chars). Maximum 350 characters, or enable auto_split=True")
        
        # Split text into TTS-friendly segments
        segments = split_for_tts(text, max_chars=350)
        print(f"📝 Split text ({len(text)} chars) into {len(segments)} segments for TTS")
        
        # Generate audio for each segment
        audio_arrays = []
        for i, segment in enumerate(segments):
            print(f"   🎤 Generating segment {i+1}/{len(segments)} ({len(segment)} chars)")
            audio_np = self._model.generate(segment, voice=voice, speed=speed)
            audio_arrays.append(audio_np)
        
        # Concatenate all audio segments
        print(f"   🔗 Concatenating {len(audio_arrays)} audio segments")
        return concatenate_audio(audio_arrays)


# Global instance
tts_service = TTSService()

