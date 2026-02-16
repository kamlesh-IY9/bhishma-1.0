import google.generativeai as genai
import requests
import time
from typing import Dict, Any, Optional
from pathlib import Path
from config import GEMINI_API_KEY
from utils.logger import logger, log_api_call
import base64
from io import BytesIO

class GammaService:
    """
    Image generation service using Gemini 2.5 Flash Image (Nano Banana)
    Uses Google's Gemini API for generating high-quality, realistic images for course modules
    """
    def __init__(self):
        if not GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is not configured")
        
        genai.configure(api_key=GEMINI_API_KEY)
        # User has working AI Studio app with same API key - try multiple model names
        # Common image generation models: imagen-3, imagen-3.0-generate-001, gemini-2.5-flash-image
        self.model = None
        self.model_name = None
        
        # Try Nano Banana and other Gemini image generation models
        # These use the same GEMINI_API_KEY and are part of Gemini ecosystem
        model_names_to_try = [
            'nano-banana-image-001',  # Nano Banana image model
            'gemini-2.0-flash-exp-image-generation',  # Gemini Flash image generation
            'gemini-2.5-flash-image',  # Gemini 2.5 Flash image model
            'imagen-3',  # Imagen 3 (if available with same API key)
        ]
        
        for model_name in model_names_to_try:
            try:
                self.model = genai.GenerativeModel(model_name)
                self.model_name = model_name
                logger.info(f"✅ Successfully initialized image generation model: {model_name}")
                break
            except Exception as e:
                logger.debug(f"Failed to initialize {model_name}: {e}")
                continue
        
        if self.model is None:
            raise ValueError(
                f"Could not initialize any image generation model. "
                f"Tried: {', '.join(model_names_to_try)}. "
                f"Please check what model name you're using in your AI Studio app."
            )
    
    def generate_module_image(self, module_title: str, module_content: Dict, 
                             course_context: Dict, edit_instructions: str = None) -> Dict[str, Any]:
        """
        Generate a realistic image for the module
        - Minimal or no text
        - Realistic style
        - Educational/professional
        - English language
        """
        start_time = time.time()
        log_api_call("Gemini", "generate_image", 0, False)
        
        try:
            # Extract key concepts for image generation
            concepts = self._extract_key_concepts(module_content)
            
            # Build prompt for image generation
            prompt = self._build_image_prompt(module_title, concepts, course_context, edit_instructions)
            logger.info(f"Generating image with prompt: {prompt[:200]}...")  # Log first 200 chars
            
            # Try SDK approach first (like AI Studio apps use), then fall back to REST API
            logger.info(f"Calling image generation API using model '{self.model_name}' (this may take 30-90 seconds)...")
            
            # Try SDK method first (most likely what AI Studio uses)
            try:
                logger.info(f"🔄 Attempting SDK method with model: {self.model_name}")
                
                # For image generation models, try standard method first
                logger.info(f"Using generate_content for image generation model: {self.model_name}")
                
                # Try with explicit image generation config first (for Nano Banana and similar models)
                try:
                    logger.info("Trying with response_mime_type=image/png...")
                    response = self.model.generate_content(
                        prompt,
                        generation_config=genai.types.GenerationConfig(
                            response_mime_type="image/png"
                        )
                    )
                    logger.info("✅ Used generation config with response_mime_type=image/png")
                except Exception as config_error:
                    logger.debug(f"Generation config approach failed: {config_error}, trying standard method...")
                    # Fall back to standard method
                    response = self.model.generate_content(prompt)
                    logger.info("✅ Standard generate_content completed")
                
                # Extract image data from SDK response
                image_data = None
                image_url = None
                
                # Check response parts for image data
                if hasattr(response, 'parts') and response.parts:
                    logger.info(f"Response has {len(response.parts)} parts")
                    for idx, part in enumerate(response.parts):
                        # Check for inline_data which contains base64 image
                        if hasattr(part, 'inline_data') and part.inline_data:
                            if hasattr(part.inline_data, 'data'):
                                image_data = part.inline_data.data
                                # If it's a string, decode it
                                if isinstance(image_data, str):
                                    image_data = base64.b64decode(image_data)
                                logger.info(f"✅ Successfully extracted image from SDK response ({len(image_data)} bytes)")
                                break
                        
                        # Check for file_data which might contain image URL
                        if hasattr(part, 'file_data') and part.file_data:
                            if hasattr(part.file_data, 'file_uri'):
                                image_url = part.file_data.file_uri
                                logger.info(f"✅ Found image URI from SDK: {image_url}")
                                break
                
                if image_data or image_url:
                    duration = time.time() - start_time
                    log_api_call("Gemini", "generate_image", duration, True)
                    return {
                        "image_url": image_url,
                        "image_data": image_data,
                        "prompt": prompt,
                        "metadata": {"method": "sdk", "model": self.model_name}
                    }
                else:
                    # Log detailed response structure for debugging
                    logger.warning(f"SDK method returned no image data. Response type: {type(response)}")
                    if hasattr(response, 'parts'):
                        logger.warning(f"Response has {len(response.parts)} parts")
                        for idx, part in enumerate(response.parts):
                            logger.warning(f"Part {idx} type: {type(part)}, attributes: {[a for a in dir(part) if not a.startswith('_')]}")
                            if hasattr(part, 'text'):
                                logger.warning(f"Part {idx} text (first 200 chars): {part.text[:200]}")
                    logger.warning("SDK method returned no image data, trying REST API...")
                    raise ValueError("No image data in SDK response")
                    
            except Exception as sdk_error:
                logger.error(f"SDK method failed with model '{self.model_name}': {sdk_error}", exc_info=True)
                logger.warning(f"SDK method failed: {sdk_error}. Trying REST API fallback...")
                # Fall back to REST API
                try:
                    result = self._generate_image_via_rest_api(prompt)
                    duration = time.time() - start_time
                    log_api_call("Gemini", "generate_image", duration, True)
                    return result
                except Exception as rest_error:
                    logger.error(f"Both SDK and REST API methods failed. SDK error: {sdk_error}, REST error: {rest_error}")
                    raise ValueError(
                        f"Image generation failed with both SDK and REST API methods. "
                        f"SDK model '{self.model_name}' error: {sdk_error}. "
                        f"REST API error: {rest_error}. "
                        f"Please check your AI Studio app to see which exact method/model it uses for image generation."
                    ) from rest_error
        except Exception as error:
            duration = time.time() - start_time
            log_api_call("Gemini", "generate_image", duration, False, error)
            logger.warning(f"Gemini image generation failed: {error}")
            
            # Return placeholder info
            return {
                "image_url": None,
                "image_data": None,
                "is_placeholder": True,
                "placeholder_text": module_title,
                "error": str(error)
            }
    
    def download_image(self, image_url: str, output_path: Path) -> Optional[Path]:
        """
        Download image from URL and save to file
        """
        try:
            response = requests.get(image_url, timeout=180, stream=True)  # 180 second timeout - images are crucial
            response.raise_for_status()
            
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            logger.info(f"Image downloaded to {output_path}")
            return output_path
        except Exception as error:
            logger.error(f"Failed to download image: {error}", exc_info=True)
            return None
    
    def save_image_from_base64(self, image_data, output_path: Path) -> Optional[Path]:
        """
        Save image from base64 encoded data or bytes
        Handles both string (base64) and bytes formats
        """
        try:
            # Handle different input types
            if isinstance(image_data, bytes):
                # Already bytes - use directly
                image_bytes = image_data
                logger.info(f"Saving image from bytes data ({len(image_bytes)} bytes)")
            elif isinstance(image_data, str):
                # Handle base64 string data (with or without data URI prefix)
                if image_data.startswith('data:image'):
                    # Remove data URI prefix
                    image_data = image_data.split(',')[1]
                
                image_bytes = base64.b64decode(image_data)
                logger.info(f"Saving image from base64 string ({len(image_bytes)} bytes after decode)")
            else:
                raise ValueError(f"Unsupported image_data type: {type(image_data)}")
            
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'wb') as f:
                f.write(image_bytes)
            
            logger.info(f"Image saved to {output_path}")
            return output_path
        except Exception as error:
            logger.error(f"Failed to save image from base64: {error}", exc_info=True)
            return None
    
    def _build_image_prompt(self, module_title: str, concepts: list, course_context: Dict, edit_instructions: str = None) -> str:
        """Build detailed prompt for image generation"""
        concepts_text = ", ".join(concepts) if concepts else ""
        course_title = course_context.get('courseTitle', '') or course_context.get('title', '')
        
        prompt = f"""A realistic, professional educational image representing: {module_title}.

Course Context: {course_title}

Key concepts to visualize: {concepts_text}
"""
        
        # Add edit instructions if provided
        if edit_instructions and edit_instructions.strip():
            prompt += f"\nSPECIFIC EDIT REQUEST: {edit_instructions.strip()}\n"
        
        prompt += """
CRITICAL: If the course is about a specific character, show, movie, book, or cultural reference (e.g., "Shinchan", "Crayon Shin-chan", "Harry Potter", etc.):
- Create an image that DIRECTLY relates to that specific topic
- Show the actual character, scene, or concept from that topic (if appropriate for the audience)
- Ensure the image is relevant to what the course is actually about
- Use appropriate visual style (cartoon style if the topic is a cartoon, realistic if educational, etc.)

Requirements:
- Style: Match the topic - if about a cartoon character, use cartoon/animation style; if educational concept, use realistic professional style
- Visual representation: Clear visual that directly relates to the module topic and course context
- Quality: High resolution, professional quality
- Language: English only if any text appears (minimal text preferred)
- Mood: Appropriate to the topic - engaging, educational, age-appropriate

Avoid:
- Text overlays, words, letters, captions
- Written content, subtitles, watermarks
- Generic or unrelated visuals
- Cluttered or confusing visuals

Focus on creating a visual that immediately conveys the specific educational concept or topic through imagery."""
        
        return prompt.strip()
    
    def _extract_key_concepts(self, module_content: Dict) -> list:
        """Extract key concepts from module content for image generation"""
        concepts = []
        
        if isinstance(module_content, str):
            # Simple keyword extraction from text
            words = module_content.lower().split()
            # Filter out common words and extract meaningful terms
            common_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'is', 'are', 'was', 'were'}
            keywords = [w for w in words if len(w) > 5 and w not in common_words]
            return keywords[:5]
        
        if isinstance(module_content, dict):
            # Extract from structured content
            if "sections" in module_content:
                for section in module_content["sections"]:
                    if "sectionTitle" in section:
                        concepts.append(section["sectionTitle"])
                    
                    if "concepts" in section:
                        for concept in section["concepts"]:
                            if "conceptTitle" in concept:
                                concepts.append(concept["conceptTitle"])
                    
                    # Extract key terms from content text
                    if "content" in section and isinstance(section["content"], str):
                        content_words = section["content"].split()
                        keywords = [w.strip('.,!?;:') for w in content_words 
                                  if len(w.strip('.,!?;:')) > 6]
                        concepts.extend(keywords[:3])
        
        # Remove duplicates and limit
        unique_concepts = list(dict.fromkeys(concepts))[:5]
        return unique_concepts
    
    def _generate_image_via_rest_api(self, prompt: str) -> Dict[str, Any]:
        """Generate image using Nano Banana/Gemini image generation REST API"""
        try:
            # Try Gemini image generation endpoints (Nano Banana and related models)
            endpoints_to_try = [
                "https://generativelanguage.googleapis.com/v1beta/models/nano-banana-image-001:generateContent",
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp-image-generation:generateContent",
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-image:generateContent",
                "https://generativelanguage.googleapis.com/v1/models/nano-banana-image-001:generateContent",
                "https://ai.googleapis.com/v1beta/models/nano-banana-image-001:generateContent",
            ]
            
            headers = {
                "Content-Type": "application/json",
            }
            
            # Use API key in query parameter (standard for REST API)
            params = {
                "key": GEMINI_API_KEY
            }
            
            # Gemini image models use generateContent format (like text models)
            payloads_to_try = [
                {
                    "contents": [{
                        "parts": [{
                            "text": prompt
                        }]
                    }],
                    "generationConfig": {
                        "response_mime_type": "image/png"
                    }
                },
                {
                    "contents": [{
                        "parts": [{
                            "text": prompt
                        }]
                    }]
                },
                {
                    "contents": [{
                        "parts": [{
                            "text": f"Generate an image: {prompt}"
                        }]
                    }],
                    "generationConfig": {
                        "response_modalities": ["IMAGE"]
                    }
                }
            ]
            
            last_error = None
            for api_url in endpoints_to_try:
                for payload in payloads_to_try:
                    try:
                        logger.info(f"Trying Gemini image generation endpoint: {api_url} with payload format: {list(payload.keys())}")
                        response = requests.post(api_url, json=payload, headers=headers, params=params, timeout=180)
                        response.raise_for_status()
                        
                        result = response.json()
                        logger.info(f"✅ Gemini image generation API response received. Response keys: {list(result.keys())}")
                        
                        # Extract image data from Gemini generateContent response format
                        image_data = None
                        image_url = None
                        
                        # Format 1: Gemini generateContent response with candidates and parts (standard format)
                        if "candidates" in result and len(result["candidates"]) > 0:
                            candidate = result["candidates"][0]
                            if "content" in candidate and "parts" in candidate["content"]:
                                for part in candidate["content"]["parts"]:
                                    # Check for inline_data (base64 image)
                                    if "inline_data" in part:
                                        inline_data = part["inline_data"]
                                        if "data" in inline_data:
                                            image_data = base64.b64decode(inline_data["data"])
                                            logger.info(f"✅ Successfully extracted image from inline_data ({len(image_data)} bytes)")
                                            break
                                    # Check for file_data (image URI)
                                    elif "file_data" in part:
                                        file_data = part["file_data"]
                                        if "file_uri" in file_data:
                                            image_url = file_data["file_uri"]
                                            logger.info(f"✅ Found image URI: {file_data['file_uri']}")
                                            break
                        
                        # Format 2: Direct parts array (alternative response format)
                        elif "parts" in result:
                            for part in result["parts"]:
                                if "inline_data" in part and "data" in part["inline_data"]:
                                    image_data = base64.b64decode(part["inline_data"]["data"])
                                    logger.info(f"✅ Successfully extracted image from parts[].inline_data ({len(image_data)} bytes)")
                                    break
                        
                        # Format 3: Legacy formats (for backwards compatibility)
                        elif "generatedImages" in result and len(result["generatedImages"]) > 0:
                            image_info = result["generatedImages"][0]
                            if "imageBytes" in image_info:
                                image_data = base64.b64decode(image_info["imageBytes"])
                                logger.info(f"✅ Successfully extracted image from imageBytes ({len(image_data)} bytes)")
                            elif "imageUri" in image_info:
                                image_url = image_info["imageUri"]
                                logger.info(f"✅ Found image URI: {image_url}")
                        
                        # Format 4: Direct image data or URL
                        elif "imageBytes" in result:
                            image_data = base64.b64decode(result["imageBytes"])
                            logger.info(f"✅ Successfully extracted image from direct imageBytes ({len(image_data)} bytes)")
                        elif "imageUri" in result or "imageUrl" in result:
                            image_url = result.get("imageUri") or result.get("imageUrl")
                            logger.info(f"✅ Found image URI: {image_url}")
                        
                        if image_data or image_url:
                            return {
                                "image_url": image_url,
                                "image_data": image_data,
                                "prompt": prompt,
                                "metadata": {"method": "rest_api", "endpoint": api_url}
                            }
                        else:
                            logger.warning(f"No image data found in response from {api_url}. Response keys: {list(result.keys())}")
                            logger.debug(f"Full response: {result}")
                            last_error = f"No image data in response. Response structure: {list(result.keys())}"
                            continue  # Try next payload format
                            
                    except requests.exceptions.HTTPError as e:
                        if e.response.status_code == 404:
                            logger.debug(f"Endpoint {api_url} with payload {list(payload.keys())} returned 404, trying next...")
                            last_error = f"404 Not Found: {api_url}"
                            continue  # Try next payload format
                        else:
                            error_text = e.response.text[:500] if hasattr(e.response, 'text') else str(e)
                            logger.error(f"HTTP error from {api_url}: {e.response.status_code} - {error_text}")
                            last_error = f"HTTP {e.response.status_code}: {error_text}"
                            continue  # Try next payload format
                    except requests.exceptions.RequestException as e:
                        logger.warning(f"Request failed for {api_url}: {e}")
                        last_error = str(e)
                        continue  # Try next payload format
            
            # All endpoints failed
            raise ValueError(
                f"Image generation failed on all endpoints. Last error: {last_error}. "
                f"Please check your AI Studio app to see which endpoint it uses, or check API key permissions."
            )
            
        except ValueError:
            raise  # Re-raise ValueError as-is
        except Exception as e:
            logger.error(f"REST API image generation error: {e}", exc_info=True)
            raise ValueError(f"Image generation via REST API failed: {e}") from e

