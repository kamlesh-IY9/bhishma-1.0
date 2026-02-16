from elevenlabs import ElevenLabs  # type: ignore[import-untyped]
from typing import Dict, Any, Optional, List
from pathlib import Path
import time
import io
from config import ELEVENLABS_API_KEY, AUDIO_WPM_DEFAULT, MAX_AUDIO_DURATION_SECONDS, MAX_AUDIO_DURATION_SECONDS_MAX, MAX_AUDIO_WORDS, MAX_AUDIO_WORDS_MAX
from utils.logger import logger, log_api_call

# ElevenLabs API limit: 10,000 characters per request
ELEVENLABS_MAX_CHARS = 10000

class ElevenLabsService:
    """
    ElevenLabs API service for text-to-speech audio generation
    """
    def __init__(self):
        if not ELEVENLABS_API_KEY:
            raise ValueError("ELEVENLABS_API_KEY is not configured")
        
        self.api_key = ELEVENLABS_API_KEY
        self.client = ElevenLabs(api_key=self.api_key)
        
        # Voice mappings for different accents and genders
        # 
        # IMPORTANT NOTE ABOUT ACCENTS:
        # Each voice ID in ElevenLabs corresponds to a specific voice with a specific accent.
        # The same voice ID will ALWAYS produce the same accent - you cannot change the accent
        # by just changing the label. To have different accents, you MUST use different voice IDs.
        #
        # Current limitation: We're using placeholder voice IDs that may not have distinct accents.
        # To get true accent differences, you need to:
        # 1. Use the "List Available Voices" feature to find voices with different accents
        # 2. Update the voice IDs below with actual British/Indian voice IDs from your account
        # 3. Or use ElevenLabs' Voice Cloning/Design features to create custom voices
        #
        # Known common voice IDs (verify for your account):
        # - pNInz6obpgDQGcFmaJgB: Adam (American male)
        # - XrExE9yKIg1WjnnlVkGX: Matilda (American female)
        # - onwK4e9ZLuTAKqWW03F9: Daniel (British male)
        # - Xb7hH8MSUJpSbSDYk0k2: Alice (British female)
        # - h061KGyOtpLYDxcoi8E3: Ravi (Indian male)
        # - tLGhEubY0Pyc5mxjkJSJ: Rishika (Indian female - Narrative voice)
        # - 21m00Tcm4TlvDq8ikWAM: Rachel (American female - alternative)
        # - EXAVITQu4vr4xnSDxMaL: Bella (American female - alternative)
        # - ThT5KcBeYPX3keUQqHPh: Domi (can vary)
        #
        # NOTE: All accents now use proper distinct voices:
        #   - British: Daniel (onwK4e9ZLuTAKqWW03F9) and Alice (Xb7hH8MSUJpSbSDYk0k2)
        #   - Indian: Ravi (h061KGyOtpLYDxcoi8E3) and Rishika (tLGhEubY0Pyc5mxjkJSJ)
        # All accents now have distinct voice IDs - no more placeholder voices!
        #
        self.voice_configs = {
            "american": {
                "male": "pNInz6obpgDQGcFmaJgB",  # Adam - American male
                "female": "XrExE9yKIg1WjnnlVkGX",  # Matilda - American female
            },
            "british": {
                "male": "onwK4e9ZLuTAKqWW03F9",  # Daniel - British male
                "female": "Xb7hH8MSUJpSbSDYk0k2",  # Alice - British female
            },
            "indian": {
                "male": "h061KGyOtpLYDxcoi8E3",  # Ravi - Indian male
                "female": "tLGhEubY0Pyc5mxjkJSJ",  # Rishika - Narrative Indian female
            }
        }
    
    def _try_load_voices_from_api(self):
        """Try to fetch available voices from ElevenLabs API to verify voice IDs"""
        try:
            # Try to get voices from API (this might work depending on SDK version)
            if hasattr(self.client, 'voices') and hasattr(self.client.voices, 'get_all'):
                voices = self.client.voices.get_all()
                if voices and hasattr(voices, 'voices'):
                    logger.info(f"Found {len(voices.voices)} voices from ElevenLabs API")
                    # Log available voices for debugging (first 10)
                    for voice in voices.voices[:10]:
                        voice_id = getattr(voice, 'voice_id', 'N/A')
                        voice_name = getattr(voice, 'name', 'N/A')
                        logger.info(f"Available voice: {voice_name} (ID: {voice_id})")
        except Exception as e:
            logger.warning(f"Could not fetch voices from API (this is optional): {e}")
    
    def list_available_voices(self) -> List[Dict[str, str]]:
        """
        List all available voices from ElevenLabs API
        
        IMPORTANT: Each voice ID has a fixed accent - you cannot change the accent
        by just selecting a different accent label. To get different accents, you need
        to use different voice IDs that actually represent those accents.
        
        Returns:
            List of dicts with 'name', 'voice_id', and optionally 'description'
        """
        try:
            voices_list = []
            
            # Try different methods to get voices depending on SDK version
            if hasattr(self.client, 'voices'):
                if hasattr(self.client.voices, 'get_all'):
                    voices_response = self.client.voices.get_all()
                    
                    # Handle different response formats
                    if hasattr(voices_response, 'voices'):
                        voices = voices_response.voices
                    elif isinstance(voices_response, list):
                        voices = voices_response
                    else:
                        voices = []
                    
                    for voice in voices:
                        voice_dict = {
                            'voice_id': getattr(voice, 'voice_id', None) or getattr(voice, 'id', None),
                            'name': getattr(voice, 'name', 'Unknown'),
                            'description': getattr(voice, 'description', ''),
                            'category': getattr(voice, 'category', ''),
                        }
                        
                        # Filter out None values
                        voice_dict = {k: v for k, v in voice_dict.items() if v}
                        voices_list.append(voice_dict)
                
                elif hasattr(self.client.voices, 'list'):
                    # Alternative method
                    voices = self.client.voices.list()
                    if isinstance(voices, list):
                        for voice in voices:
                            voices_list.append({
                                'voice_id': getattr(voice, 'voice_id', None) or getattr(voice, 'id', None),
                                'name': getattr(voice, 'name', 'Unknown'),
                            })
            
            logger.info(f"Successfully retrieved {len(voices_list)} voices from ElevenLabs API")
            return voices_list
            
        except Exception as e:
            logger.error(f"Failed to list voices from API: {e}", exc_info=True)
            return []
    
    def generate_audio(self, text: str, options: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Generate audio from text using ElevenLabs
        Automatically handles text chunking if text exceeds 10,000 character limit
        
        Options:
        - accent: "american" (default), "british", "indian"
        - gender: "male", "female"
        - speed: float (0.5-2.0, default 1.0)
        """
        start_time = time.time()
        log_api_call("ElevenLabs", "generate_audio", 0, False)
        
        try:
            options = options or {}
            accent = options.get("accent", "american").lower()
            gender = options.get("gender", "male").lower()
            speed = options.get("speed", 1.0)
            
            # Get voice ID
            voice_id = self._get_voice_id(accent, gender)
            
            # Process text for natural pauses (target 140-160 WPM)
            processed_text = self._process_text_for_audio(text, speed)
            
            # Check text length AFTER processing (in case processing added significant length)
            # ElevenLabs limit is 10,000 chars - use 9,500 as safe threshold for automatic chunking
            if len(processed_text) > 9500:
                logger.info(f"Processed text length ({len(processed_text)} chars) exceeds safe limit (9500). Will chunk before processing.")
                return self._generate_audio_chunked(processed_text, voice_id, accent, gender, speed)
            
            # Generate audio using new API for single chunk
            audio_generator = self.client.text_to_speech.convert(
                voice_id=voice_id,
                text=processed_text,
                model_id="eleven_multilingual_v2",
                output_format="mp3_44100_128"
            )
            
            # Collect audio bytes from generator
            audio = b""
            for chunk in audio_generator:
                if hasattr(chunk, 'audio'):
                    audio += chunk.audio
                elif isinstance(chunk, bytes):
                    audio += chunk
            
            duration = time.time() - start_time
            log_api_call("ElevenLabs", "generate_audio", duration, True)
            
            # Estimate audio duration
            estimated_duration = self._estimate_audio_duration(text, speed)
            
            return {
                "audio_data": audio,
                "mime_type": "audio/mpeg",
                "duration_seconds": estimated_duration,
                "voice_id": voice_id,
                "accent": accent,
                "gender": gender
            }
        except Exception as error:
            duration = time.time() - start_time
            log_api_call("ElevenLabs", "generate_audio", duration, False, error)
            
            # Get text length for logging - prioritize original text length
            text_len = len(text) if 'text' in locals() else (len(processed_text) if 'processed_text' in locals() else 0)
            error_str = str(error).lower()
            error_full = str(error)
            
            # Only attempt chunking if BOTH conditions are true:
            # 1. Text actually exceeds the limit (> 9500 chars), AND
            # 2. Error explicitly mentions character/limit exceeded
            # This prevents unnecessary chunking attempts for short text
            is_char_limit_error = (
                ('max_character_limit' in error_str or 
                 'exceeds the maximum' in error_str or 
                 ('text length' in error_str and 'exceeds' in error_str)) and
                ('10000' in error_full or ('limit' in error_str and 'character' in error_str))
            )
            
            text_needs_chunking = text_len > 9500
            
            logger.info(f"Audio generation error: {error_str[:200]}... (text length: {text_len} chars, needs chunking: {text_needs_chunking}, is_char_limit_error: {is_char_limit_error})")
            
            # Only retry with chunking if it's actually a character limit error AND text is long
            # Never attempt chunking for text under 9500 chars - it will always fail
            if is_char_limit_error and text_needs_chunking:
                logger.warning(f"ElevenLabs character limit error detected ({text_len} chars). Automatically retrying with chunking...")
                try:
                    voice_id = self._get_voice_id(options.get("accent", "american").lower(), options.get("gender", "male").lower())
                    processed_text = self._process_text_for_audio(text, options.get("speed", 1.0))
                    logger.info(f"Retrying audio generation with chunking for {len(processed_text)} characters...")
                    return self._generate_audio_chunked(processed_text, voice_id, accent, gender, speed)
                except Exception as chunk_error:
                    logger.error(f"Failed to generate chunked audio: {chunk_error}", exc_info=True)
                    # Check if it's an audioop/pydub import issue
                    chunk_error_str = str(chunk_error).lower()
                    if 'pyaudioop' in chunk_error_str or ('audioop' in chunk_error_str and 'no module' in chunk_error_str):
                        raise ValueError(
                            f"❌ **Missing Audio Module (Python 3.13+)**\n\n"
                            f"The 'audioop' module was removed in Python 3.13, which is needed for audio concatenation.\n\n"
                            f"**Solution:** Install the replacement module:\n"
                            f"```bash\npip install audioop-lts\n```\n\n"
                            f"Then restart the application and try again."
                        ) from chunk_error
                    # Otherwise, show the actual error
                    raise ValueError(
                        f"Failed to chunk and generate audio for {text_len} characters.\n\n"
                        f"**Error:** {str(chunk_error)}\n\n"
                        f"Please try with shorter module content or check the error details above."
                    ) from chunk_error
            elif is_char_limit_error and not text_needs_chunking:
                # Character limit error but text is short - likely API issue or different problem
                logger.error(f"Received character limit error for short text ({text_len} chars). This may be an API issue. Error: {error}")
                raise ValueError(
                    f"ElevenLabs API error: {str(error)}\n\n"
                    f"This appears to be an API issue rather than text length (text is only {text_len} characters).\n"
                    f"Please try again or check your API key and account status."
                ) from error
            
            # For all other errors, log and raise with helpful context
            logger.error(f"Failed to generate audio (text length: {text_len} chars): {error}", exc_info=True)
            
            # Provide helpful error message based on error type
            if 'authentication' in error_str or 'api key' in error_str or '401' in error_full or '403' in error_full:
                raise ValueError(
                    f"ElevenLabs API authentication error: {str(error)}\n\n"
                    f"Please check your ELEVENLABS_API_KEY in the environment variables."
                ) from error
            elif 'rate limit' in error_str or '429' in error_full:
                raise ValueError(
                    f"ElevenLabs API rate limit exceeded: {str(error)}\n\n"
                    f"Please wait a moment and try again."
                ) from error
            elif 'timeout' in error_str or 'timed out' in error_str:
                raise ValueError(
                    f"ElevenLabs API timeout: {str(error)}\n\n"
                    f"The API request took too long. Please try again or check your connection."
                ) from error
            else:
                # Generic error - include original error details
                raise ValueError(
                    f"Failed to generate audio: {str(error)}\n\n"
                    f"Text length: {text_len} characters\n"
                    f"If this error persists, please check your API key and account status."
                ) from error
    
    def generate_module_audio(self, module_content: Dict, options: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Generate audio for entire module content
        Automatically handles long text by chunking
        Target duration: MAX_AUDIO_DURATION_SECONDS (90 seconds = 1.5 minutes)
        Maximum duration: MAX_AUDIO_DURATION_SECONDS_MAX (120 seconds = 2 minutes) for important concepts
        """
        try:
            # Extract ALL text from module (no truncation - content and audio are directly proportional)
            text = self._extract_text_from_module(module_content)
            
            word_count = len(text.split())
            estimated_duration = self._estimate_audio_duration(text, options.get("speed", 1.0) if options else 1.0)
            
            logger.info(f"Extracted text for audio: {len(text)} characters, {word_count} words (target: ~{MAX_AUDIO_WORDS} words, max: ~{MAX_AUDIO_WORDS_MAX} words)")
            logger.info(f"Estimated audio duration: {estimated_duration}s (target: ≤{MAX_AUDIO_DURATION_SECONDS}s, max: ≤{MAX_AUDIO_DURATION_SECONDS_MAX}s)")
            
            # Check if estimated duration exceeds absolute max
            if estimated_duration > MAX_AUDIO_DURATION_SECONDS_MAX:
                logger.warning(
                    f"Estimated audio duration ({estimated_duration}s) exceeds maximum limit ({MAX_AUDIO_DURATION_SECONDS_MAX}s). "
                    f"Word count: {word_count} (target: ~{MAX_AUDIO_WORDS} words, max: ~{MAX_AUDIO_WORDS_MAX} words). "
                    f"Consider reviewing content generation to ensure it fits within 2 minutes."
                )
            elif estimated_duration > MAX_AUDIO_DURATION_SECONDS:
                logger.info(
                    f"Estimated audio duration ({estimated_duration}s) exceeds target ({MAX_AUDIO_DURATION_SECONDS}s) but within maximum ({MAX_AUDIO_DURATION_SECONDS_MAX}s). "
                    f"This is acceptable for important concepts requiring more clarity. Word count: {word_count}."
                )
            
            # Check text length and log warning if it's long
            if len(text) > ELEVENLABS_MAX_CHARS:
                logger.info(f"Text exceeds ElevenLabs limit ({len(text)} > {ELEVENLABS_MAX_CHARS} chars). Will automatically chunk.")
            
            # Generate audio (will auto-chunk if needed)
            audio_result = self.generate_audio(text, options)
            
            # Validate actual duration
            actual_duration = audio_result.get("duration_seconds", estimated_duration)
            if actual_duration > MAX_AUDIO_DURATION_SECONDS_MAX:
                logger.warning(
                    f"Generated audio duration ({actual_duration}s) exceeds maximum limit ({MAX_AUDIO_DURATION_SECONDS_MAX}s). "
                    f"Consider reviewing content generation to ensure it fits within 2 minutes."
                )
            elif actual_duration > MAX_AUDIO_DURATION_SECONDS:
                logger.info(
                    f"Generated audio duration ({actual_duration}s) exceeds target ({MAX_AUDIO_DURATION_SECONDS}s) but within maximum ({MAX_AUDIO_DURATION_SECONDS_MAX}s). "
                    f"This is acceptable for important concepts requiring more clarity."
                )
            
            return {
                **audio_result,
                "text": text,
                "word_count": word_count,
                "estimated_duration": estimated_duration,
                "within_duration_limit": actual_duration <= MAX_AUDIO_DURATION_SECONDS
            }
        except Exception as error:
            logger.error(f"Failed to generate module audio: {error}", exc_info=True)
            raise
    
    def save_audio(self, audio_data: bytes, output_path: Path) -> Path:
        """Save audio data to file"""
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'wb') as f:
                f.write(audio_data)
            logger.info(f"Audio saved to {output_path}")
            return output_path
        except Exception as error:
            logger.error(f"Failed to save audio: {error}", exc_info=True)
            raise
    
    def _get_voice_id(self, accent: str, gender: str) -> str:
        """Get voice ID based on accent and gender"""
        accent_key = accent.lower().strip()
        gender_key = gender.lower().strip()
        
        # Log the selection for debugging
        logger.info(f"Selecting voice: accent='{accent_key}', gender='{gender_key}'")
        
        # Get accent config with fallback to American
        accent_config = self.voice_configs.get(accent_key, self.voice_configs["american"])
        
        # Get gender-specific voice - CRITICAL: Verify this returns correct voice for the gender!
        if gender_key not in accent_config:
            logger.warning(f"Gender '{gender_key}' not found in config for accent '{accent_key}', using 'male' as fallback")
            voice_id = accent_config.get("male", "EXAVITQu4vr4xnSDxMaL")
        else:
            voice_id = accent_config.get(gender_key)
        
        # Enhanced logging - log everything for debugging
        logger.info(f"=== VOICE SELECTION DEBUG ===")
        logger.info(f"Requested: accent='{accent_key}', gender='{gender_key}'")
        logger.info(f"Selected voice_id: '{voice_id}'")
        logger.info(f"Available config: {accent_config}")
        logger.info(f"=============================")
        
        return voice_id
    
    def _process_text_for_audio(self, text: str, speed: float) -> str:
        """
        Process text to add natural pauses for 140-160 WPM
        Add pauses after sentences and important clauses
        """
        processed = text
        
        # Add pauses after sentences (represented as ... for processing)
        processed = processed.replace(". ", ". ... ")
        processed = processed.replace("? ", "? ... ")
        processed = processed.replace("! ", "! ... ")
        
        # Add shorter pauses after commas in long sentences
        processed = processed.replace(r",(?=\s+[A-Z])", ", ...")
        
        # Remove excessive pauses
        processed = processed.replace("... ...", "...")
        
        return processed
    
    def _estimate_audio_duration(self, text: str, speed: float) -> int:
        """Estimate audio duration in seconds based on word count and speed"""
        words = len(text.split())
        wpm = AUDIO_WPM_DEFAULT * speed
        minutes = words / wpm if wpm > 0 else 0
        return int(minutes * 60)
    
    def _extract_text_from_module(self, module_content: Dict) -> str:
        """
        Extract COMPLETE text from module content structure for audio narration.
        Reads ALL content including full explanations, scenarios, and summaries.
        Audio will be automatically chunked if it exceeds ElevenLabs character limits.
        """
        text_parts = []
        
        if isinstance(module_content, str):
            # If already a string, return as-is (will be chunked if needed)
            return module_content
        
        # Add module title
        if "moduleTitle" in module_content:
            text_parts.append(f"{module_content['moduleTitle']}.")
        
        # Extract ALL content from sections (no truncation)
        if "sections" in module_content:
            for section in module_content.get("sections", []):
                # Add section title
                if "sectionTitle" in section:
                    text_parts.append(f"{section['sectionTitle']}.")
                
                # Add section content
                if "content" in section and section["content"]:
                    text_parts.append(section["content"])
                
                # Extract ALL concepts with full explanations
                if "concepts" in section:
                    for concept in section["concepts"]:
                        # Concept title
                        if "conceptTitle" in concept:
                            text_parts.append(f"{concept['conceptTitle']}.")
                        
                        # FULL explanation (no truncation)
                        if "explanation" in concept and concept["explanation"]:
                            text_parts.append(concept["explanation"])
                        
                        # FULL scenario with all details
                        if "scenario" in concept:
                            scenario = concept["scenario"]
                            scenario_parts = []
                            
                            if scenario.get('description'):
                                scenario_parts.append(f"Real-world scenario: {scenario['description']}")
                            if scenario.get('whatToDo'):
                                scenario_parts.append(f"What you should do: {scenario['whatToDo']}")
                            if scenario.get('whyItMatters'):
                                scenario_parts.append(f"Why this matters: {scenario['whyItMatters']}")
                            
                            if scenario_parts:
                                text_parts.append(" ".join(scenario_parts))
        
        # Add full summary
        if "summary" in module_content and module_content["summary"]:
            text_parts.append(f"Summary: {module_content['summary']}")
        
        extracted_text = " ".join(text_parts).strip()
        final_word_count = len(extracted_text.split())
        estimated_duration = self._estimate_audio_duration(extracted_text, 1.0)
        
        logger.info(f"Extracted FULL content: {final_word_count} words (estimated duration: ~{estimated_duration}s). Audio will be chunked automatically if needed.")
        
        if estimated_duration > MAX_AUDIO_DURATION_SECONDS:
            logger.info(f"Audio duration ({estimated_duration}s) exceeds recommended limit ({MAX_AUDIO_DURATION_SECONDS}s), but all content will be included as requested.")
        
        return extracted_text if extracted_text else "No content available."
    
    def convert_speed_preference(self, speed_preference: Any) -> float:
        """Convert speed preference to numeric value"""
        if isinstance(speed_preference, (int, float)):
            return max(0.5, min(2.0, float(speed_preference)))
        
        speed_map = {
            "slow": 0.8,
            "normal": 1.0,
            "fast": 1.2
        }
        
        return speed_map.get(str(speed_preference).lower(), 1.0)
    
    def _split_text_into_chunks(self, text: str, max_chars: int = ELEVENLABS_MAX_CHARS) -> List[str]:
        """
        Split text into chunks that respect sentence boundaries and character limits
        """
        if len(text) <= max_chars:
            return [text]
        
        chunks = []
        current_chunk = ""
        
        # Split by sentences (., !, ?)
        sentences = []
        current_sentence = ""
        for char in text:
            current_sentence += char
            if char in '.!?':
                sentences.append(current_sentence.strip())
                current_sentence = ""
        if current_sentence.strip():
            sentences.append(current_sentence.strip())
        
        # Group sentences into chunks
        for sentence in sentences:
            if len(current_chunk) + len(sentence) + 1 <= max_chars:
                current_chunk += sentence + " "
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                # If single sentence is too long, split by words
                if len(sentence) > max_chars:
                    words = sentence.split()
                    temp_chunk = ""
                    for word in words:
                        if len(temp_chunk) + len(word) + 1 <= max_chars:
                            temp_chunk += word + " "
                        else:
                            if temp_chunk:
                                chunks.append(temp_chunk.strip())
                            temp_chunk = word + " "
                    current_chunk = temp_chunk
                else:
                    current_chunk = sentence + " "
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        logger.info(f"Split text into {len(chunks)} chunks (original: {len(text)} chars)")
        return chunks
    
    def _generate_audio_chunked(self, text: str, voice_id: str, accent: str, gender: str, speed: float) -> Dict[str, Any]:
        """
        Generate audio by splitting text into chunks and concatenating results
        """
        try:
            # pydub needs audioop module (provided by audioop-lts package on Python 3.13+)
            # Note: audioop-lts provides 'audioop' module automatically, no direct import needed
            from pydub import AudioSegment  # Lazy import for audio concatenation
            
            chunks = self._split_text_into_chunks(text, ELEVENLABS_MAX_CHARS)
            audio_segments = []
            total_duration = 0
            
            logger.info(f"Generating audio for {len(chunks)} chunks...")
            
            for i, chunk in enumerate(chunks, 1):
                logger.info(f"Processing chunk {i}/{len(chunks)} ({len(chunk)} chars)...")
                
                # Generate audio for this chunk
                audio_generator = self.client.text_to_speech.convert(
                    voice_id=voice_id,
                    text=chunk,
                    model_id="eleven_multilingual_v2",
                    output_format="mp3_44100_128"
                )
                
                # Collect audio bytes
                chunk_audio = b""
                for audio_chunk in audio_generator:
                    if hasattr(audio_chunk, 'audio'):
                        chunk_audio += audio_chunk.audio
                    elif isinstance(audio_chunk, bytes):
                        chunk_audio += audio_chunk
                
                # Convert to AudioSegment for concatenation
                audio_segment = AudioSegment.from_mp3(io.BytesIO(chunk_audio))
                audio_segments.append(audio_segment)
                total_duration += len(audio_segment) / 1000.0  # Convert to seconds
                
                # Small delay between chunks to avoid rate limiting
                if i < len(chunks):
                    time.sleep(0.5)
            
            # Concatenate all audio segments
            logger.info(f"Concatenating {len(audio_segments)} audio segments...")
            combined_audio = sum(audio_segments)
            
            # Export as MP3 bytes
            output = io.BytesIO()
            combined_audio.export(output, format="mp3", bitrate="128k")
            combined_audio_bytes = output.getvalue()
            
            logger.info(f"Successfully generated concatenated audio ({len(combined_audio_bytes)} bytes, {total_duration:.1f}s)")
            
            return {
                "audio_data": combined_audio_bytes,
                "mime_type": "audio/mpeg",
                "duration_seconds": int(total_duration),
                "voice_id": voice_id,
                "accent": accent,
                "gender": gender,
                "chunks_used": len(chunks)
            }
        except ImportError as import_error:
            error_msg = str(import_error).lower()
            if 'pyaudioop' in error_msg or ('audioop' in error_msg and 'no module' in error_msg):
                logger.error(f"Missing audioop module for Python 3.13+: {import_error}", exc_info=True)
                raise ValueError(
                    f"❌ **Missing Audio Module (Python 3.13+)**\n\n"
                    f"The 'audioop' module was removed in Python 3.13. Install the replacement:\n\n"
                    f"**Solution:** Run this command:\n"
                    f"```bash\npip install audioop-lts\n```\n\n"
                    f"Then restart the application and try again."
                ) from import_error
            raise
        except Exception as error:
            logger.error(f"Failed to generate chunked audio: {error}", exc_info=True)
            
            # Check for pyaudioop/audioop errors
            error_str = str(error).lower()
            if 'pyaudioop' in error_str or ('audioop' in error_str and 'no module' in error_str):
                raise ValueError(
                    f"❌ **Missing Audio Module (Python 3.13+)**\n\n"
                    f"The 'audioop' module was removed in Python 3.13. Install the replacement:\n\n"
                    f"**Solution:** Run this command:\n"
                    f"```bash\npip install audioop-lts\n```\n\n"
                    f"Then restart the application and try again."
                ) from error
            
            raise ValueError(
                f"Failed to generate audio from long text ({len(text)} chars). "
                f"Error: {str(error)}"
            ) from error

