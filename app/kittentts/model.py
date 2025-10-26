"""
Simplified KittenTTS ONNX model without misaki dependency
Based on the working test_local_model.py
"""
import numpy as np
import phonemizer
import soundfile as sf
import onnxruntime as ort
from .text_utils import basic_english_tokenize, TextCleaner


class KittenTTS:
    """
    Simplified KittenTTS model for server use
    
    Dependencies:
    - phonemizer: For text-to-phoneme conversion
    - onnxruntime: For running the TTS model
    - soundfile: For saving audio files
    - numpy: For array operations
    """
    
    def __init__(self, model_path, voices_dict):
        """
        Initialize KittenTTS with model and voice data.
        
        Args:
            model_path: Path to the ONNX model file
            voices_dict: Dictionary of voice_name -> embedding array
        """
        self.model_path = model_path
        self.voices = voices_dict
        
        print(f"🎤 Loaded {len(self.voices)} voices: {list(self.voices.keys())}")
        
        # Initialize ONNX runtime session
        self.session = ort.InferenceSession(model_path)
        
        # Initialize phonemizer (converts text to IPA phonemes)
        self.phonemizer = phonemizer.backend.EspeakBackend(
            language="en-us",
            preserve_punctuation=True,
            with_stress=True
        )
        
        # Initialize text cleaner (converts phonemes to token IDs)
        self.text_cleaner = TextCleaner()
        
        # Available voices
        self.available_voices = list(self.voices.keys())
        
        print(f"✅ Model initialized successfully!")
    
    def _prepare_inputs(self, text: str, voice: str, speed: float = 1.0) -> dict:
        """
        Prepare ONNX model inputs from text and voice parameters.
        
        Pipeline:
        1. Text → Phonemes (using espeak)
        2. Phonemes → Tokens (using TextCleaner)
        3. Add voice embedding and speed
        """
        # Validate inputs
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")
        
        if voice not in self.available_voices:
            raise ValueError(f"Voice '{voice}' not available. Choose from: {self.available_voices}")
        
        # Step 1: Phonemize the input text
        # Example: "Hello" → "həˈloʊ"
        try:
            phonemes_list = self.phonemizer.phonemize([text])
        except Exception as e:
            raise ValueError(f"Failed to phonemize text: {str(e)}")
        
        if not phonemes_list or not phonemes_list[0]:
            raise ValueError("Text produced no phonemes. Text might be invalid or contain unsupported characters.")
        
        # Step 2: Tokenize phonemes
        phonemes = basic_english_tokenize(phonemes_list[0])
        phonemes = ' '.join(phonemes)
        
        # Step 3: Convert to token IDs
        tokens = self.text_cleaner(phonemes)
        
        if not tokens:
            raise ValueError("Text produced no tokens after processing. Try different text.")
        
        # Add start and end tokens (padding)
        tokens.insert(0, 0)
        tokens.append(0)
        
        # Validate token sequence length (minimum 3: start + at least 1 token + end)
        if len(tokens) < 3:
            raise ValueError(f"Token sequence too short ({len(tokens)} tokens). Minimum 3 required.")
        
        # Prepare ONNX inputs
        input_ids = np.array([tokens], dtype=np.int64)
        ref_s = self.voices[voice]  # Voice embedding
        
        # Ensure voice embedding has correct shape (2D: [1, embedding_size])
        if len(ref_s.shape) == 1:
            ref_s = ref_s.reshape(1, -1)
        
        return {
            "input_ids": input_ids,
            "style": ref_s,
            "speed": np.array([speed], dtype=np.float32),
        }
    
    def generate(self, text: str, voice: str = "expr-voice-5-m", speed: float = 1.0) -> np.ndarray:
        """
        Synthesize speech from text.
        
        Args:
            text: Input text to synthesize
            voice: Voice ID (e.g., "expr-voice-5-m" for male)
            speed: Speech speed (1.0 = normal)
            
        Returns:
            Audio data as numpy array (24kHz mono)
        """
        # Prepare inputs for ONNX model
        onnx_inputs = self._prepare_inputs(text, voice, speed)
        
        # Run inference
        outputs = self.session.run(None, onnx_inputs)
        
        # Trim audio (remove artifacts at start/end)
        audio = outputs[0][5000:-10000]

        return audio
    
    def generate_to_file(
        self, 
        text: str, 
        output_path: str, 
        voice: str = "expr-voice-5-m", 
        speed: float = 1.0, 
        sample_rate: int = 24000
    ) -> None:
        """
        Synthesize speech and save to file.
        
        Args:
            text: Input text to synthesize
            output_path: Path to save the audio file
            voice: Voice ID
            speed: Speech speed
            sample_rate: Audio sample rate (default 24000 Hz)
        """
        audio = self.generate(text, voice, speed)
        sf.write(output_path, audio, sample_rate)


