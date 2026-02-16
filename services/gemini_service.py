import google.generativeai as genai
import json
import re
from typing import Dict, Any, List
from config import GEMINI_API_KEY, GEMINI_MODEL, GENERATION_TIMEOUT
from utils.logger import logger, log_api_call
from utils.qa_validator import qa_validator
import time

class GeminiService:
    def __init__(self):
        if not GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is not configured")
        
        genai.configure(api_key=GEMINI_API_KEY)
        
        # Try to get available models first
        available_models = self._get_available_models()

        # Use configured model or default to gemini-3-pro-preview (latest pro model)
        requested_model = GEMINI_MODEL or 'gemini-3-pro-preview'
        model_name = self._select_best_model(requested_model, available_models)
        
        try:
            self.model = genai.GenerativeModel(model_name)
            self.model_name = model_name
            logger.info(f"✅ Successfully initialized Gemini model: {model_name}")
        except Exception as e:
            logger.error(f"Failed to initialize model {model_name}: {e}")
            # Fallback to gemini-3-flash-preview which is most reliable
            logger.info("Attempting fallback to gemini-3-flash-preview...")
            try:
                self.model = genai.GenerativeModel('gemini-3-flash-preview')
                self.model_name = 'gemini-3-flash-preview'
                logger.info("✅ Successfully initialized fallback model: gemini-3-flash-preview")
            except Exception as fallback_error:
                logger.error(f"Fallback also failed: {fallback_error}")
                raise ValueError(f"Could not initialize any Gemini model. Available models: {available_models}")
        
        # Fallback models in order of preference (if quota issues occur)
        # Filter to only include models that are actually available
        all_fallbacks = ['gemini-3-flash-preview', 'gemini-3-pro-preview']
        self.fallback_models = [m for m in all_fallbacks if m in available_models and m != self.model_name]
        if not self.fallback_models:
            # If no fallbacks found, at least try gemini-3-flash-preview
            self.fallback_models = ['gemini-3-flash-preview'] if 'gemini-3-flash-preview' != self.model_name else []
        
        self.fallback_index = 0  # Track which fallback we're using
        self.generation_timeout = GENERATION_TIMEOUT
        logger.info(f"Initialized Gemini model: {self.model_name} with configured timeout: {GENERATION_TIMEOUT}s")
        logger.info(f"Available fallback models: {self.fallback_models}")
    
    def _get_available_models(self) -> list:
        """Get list of available models from the API"""
        try:
            models = genai.list_models()
            available = [m.name.split('/')[-1] for m in models if 'generateContent' in m.supported_generation_methods]
            logger.info(f"Found {len(available)} available models: {available}")
            return available
        except Exception as e:
            logger.warning(f"Could not list available models: {e}. Using default list.")
            # Return common model names as fallback
            return ['gemini-3-pro-preview', 'gemini-3-flash-preview', 'gemini-2.5-pro', 'gemini-2.5-flash']
    
    def _select_best_model(self, requested_model: str, available_models: list) -> str:
        """Select the best available model matching the request"""
        # Exact match
        if requested_model in available_models:
            return requested_model
        
        # Try variations
        variations = [
            requested_model,
            requested_model.replace('-pro', '-flash'),
            requested_model.replace('-flash', '-pro'),
            'gemini-3-pro-preview',     # Latest pro model
            'gemini-3-flash-preview',   # Latest flash model
            'gemini-2.5-pro',   # Previous pro model
            'gemini-2.5-flash', # Previous flash model
        ]
        
        for variant in variations:
            if variant in available_models:
                logger.info(f"Using {variant} instead of requested {requested_model}")
                return variant
        
        # If nothing matches, return the requested model anyway (will fail with clear error)
        logger.warning(f"Requested model {requested_model} not in available models. Will attempt anyway.")
        return requested_model
    
    def _switch_to_fallback_model(self):
        """Switch to fallback model if quota issues occur - tries fallback models in order"""
        # Skip fallback models that are the same as current model
        while self.fallback_index < len(self.fallback_models):
            fallback_model = self.fallback_models[self.fallback_index]
            if self.model_name == fallback_model:
                # Already using this model, try next one
                self.fallback_index += 1
                continue
            
            logger.warning(f"Switching from {self.model_name} to {fallback_model} due to quota/timeout issues")
            try:
                self.model = genai.GenerativeModel(fallback_model)
                old_model = self.model_name
                self.model_name = fallback_model
                self.fallback_index += 1
                logger.info(f"✅ Successfully switched from {old_model} to {fallback_model}")
                return True
            except Exception as e:
                logger.warning(f"Failed to switch to {fallback_model}: {e}. Trying next fallback...")
                self.fallback_index += 1
                continue
        
        logger.warning("No more fallback models available")
        return False
    
    def _generate_content_with_timeout(self, prompt: str, timeout: int = None, generation_config: Dict = None) -> Any:
        """Generate content with extended timeout handling"""
        # The Google Generative AI SDK uses gRPC with a default timeout (~30s)
        # We can't easily override this, so we rely on retry logic with longer delays
        # The SDK will timeout at ~30s, then we retry with exponential backoff
        try:
            # Set default generation config if not provided
            if generation_config is None:
                generation_config = {
                    "temperature": 0.7,
                    "top_p": 0.95,
                    "top_k": 40,
                    "max_output_tokens": 8192,
                }
            
            response = self.model.generate_content(prompt, generation_config=generation_config)
            return response
        except Exception as e:
            # Re-raise to let retry logic handle it
            raise
    
    def generate_course_outline(self, user_input: Dict[str, Any]) -> Dict[str, Any]:
        """Generate course outline with 4-5 modules"""
        start_time = time.time()
        log_api_call("Gemini", "generate_course_outline", 0, False)
        
        max_retries = 2  # Two retry attempts
        retry_delay = 30  # Increased delay to 30 seconds (give API more time to recover)
        
        for attempt in range(max_retries):
            try:
                prompt = self._build_outline_prompt(user_input)
                
                # Validate prompt is not empty
                if not prompt or not prompt.strip():
                    error_msg = "Generated prompt is empty. Check user_input data."
                    logger.error(f"{error_msg} User input keys: {list(user_input.keys())}")
                    raise ValueError(error_msg)
                
                logger.info(f"Generated prompt length: {len(prompt)} characters")
                logger.debug(f"Prompt preview (first 200 chars): {prompt[:200]}")
                
                # Validate prompt format
                if not isinstance(prompt, str):
                    error_msg = f"Prompt must be a string, got {type(prompt)}"
                    logger.error(error_msg)
                    raise TypeError(error_msg)
                
                # Check prompt size before sending
                prompt_size = len(prompt)
                if prompt_size > 50000:  # Warn if prompt is very large
                    logger.warning(f"Large prompt detected: {prompt_size} characters. This may cause quota issues.")
                
                logger.info(f"Generating course outline (attempt {attempt + 1}/{max_retries})...")
                response = self._generate_content_with_timeout(prompt)
                
                duration = time.time() - start_time
                log_api_call("Gemini", "generate_course_outline", duration, True)
                logger.info(f"✅ Successfully generated course outline in {duration:.2f} seconds")
                
                return self._parse_outline_response(response.text)
                
            except Exception as error:
                duration = time.time() - start_time
                error_str = str(error).lower()
                error_details = str(error)
                prompt_size = len(prompt) if 'prompt' in locals() else 'unknown'
                
                # Check for quota/rate limit errors FIRST (before timeout/network checks)
                is_quota_error = (
                    'quota' in error_str or 
                    '429' in error_details or 
                    'rate limit' in error_str or
                    'quota_exceeded' in error_str or
                    'exceeded your current quota' in error_str or
                    ('quota' in error_str and ('10739' in error_details or '10000' in error_details or 'limit' in error_str))
                )
                
                # Track model switching state
                model_switched = False
                old_model_before_switch = self.model_name
                
                if is_quota_error:
                    # Try switching to fallback model (flash models use fewer credits/tokens)
                    model_switched = self._switch_to_fallback_model()
                    if model_switched and attempt < max_retries - 1:
                        logger.info(f"🔄 Switched to {self.model_name} model (uses fewer credits) - retrying on attempt {attempt + 1}/{max_retries}")
                        wait_time = retry_delay * (2 ** attempt)
                        time.sleep(wait_time)
                        continue
                    elif not model_switched and attempt < max_retries - 1:
                        # Already using fallback, but still getting quota error - wait and retry
                        logger.warning(f"Quota error with {self.model_name} model - waiting and retrying (attempt {attempt + 1}/{max_retries})")
                        wait_time = retry_delay * (2 ** attempt)
                        time.sleep(wait_time)
                        continue
                
                # Check for model not found errors (404)
                is_model_not_found = (
                    '404' in error_details or 
                    'not found' in error_str or 
                    'is not found for API version' in error_str or
                    'is not supported' in error_str
                )
                
                if is_model_not_found:
                    logger.error(f"Model not found error: {error}", exc_info=True)
                    # Try to switch to a known working model
                    old_model = self.model_name
                    model_switched = self._switch_to_fallback_model()
                    if model_switched and attempt < max_retries - 1:
                        logger.info(f"🔄 Model {old_model} not found. Switched to {self.model_name} - retrying on attempt {attempt + 1}/{max_retries}")
                        wait_time = retry_delay * (2 ** attempt)
                        time.sleep(wait_time)
                        continue
                    else:
                        # No fallback available or already tried
                        error_message = (
                            f"❌ **Model Not Found Error**\n\n"
                            f"The model '{old_model}' is not available or not supported.\n\n"
                            f"**Error:** {error_details}\n\n"
                            f"**Solutions:**\n"
                            f"1. The model name may be incorrect - check Google AI Studio for available models\n"
                            f"2. Set GEMINI_MODEL environment variable to a valid model (e.g., 'gemini-1.5-flash')\n"
                            f"3. Check your API key has access to the requested model\n"
                            f"4. Try using 'gemini-1.5-flash' which is the most reliable model"
                        )
                        raise ValueError(error_message) from error
                
                # Check for timeout errors (retryable) - but exclude quota-related "exceeded" messages
                is_timeout = (
                    ('timeout' in error_str or '504' in error_str or 'timed out' in error_str or 'deadline' in error_str) and
                    not is_quota_error  # Don't treat quota errors as timeouts
                )
                
                # Check for network/connection errors (retryable)
                is_network_error = ('failed to connect' in error_str or 'unavailable' in error_str or 
                                   '503' in error_details or 'socket is null' in error_str)
                
                # Retry on timeout or network errors - switch to flash model on timeout if using pro
                if (is_timeout or is_network_error) and attempt < max_retries - 1:
                    # On timeout, try switching to flash model if using pro (flash is faster)
                    if is_timeout and not model_switched:  # Only switch if not already switched for quota
                        old_model_before_switch = self.model_name
                        timeout_model_switched = self._switch_to_fallback_model()
                        if timeout_model_switched:
                            model_switched = True
                            logger.info(f"🔄 Switched to {self.model_name} model (faster) due to timeout - retrying on attempt {attempt + 1}/{max_retries}")
                    
                    wait_time = retry_delay * (2 ** attempt)  # Exponential backoff: 30s, 60s
                    logger.warning(
                        f"⏱️ {'Timeout' if is_timeout else 'Network'} error on attempt {attempt + 1}/{max_retries} "
                        f"(after {duration:.1f}s). Retrying in {wait_time} seconds..."
                    )
                    time.sleep(wait_time)
                    continue
                
                # Log error if not retrying
                log_api_call("Gemini", "generate_course_outline", duration, False, error)
                
                # Check for network/connection errors first (most common)
                if is_network_error:
                    logger.error(f"Network/connection error: {error}", exc_info=True)
                    raise ValueError(
                        f"❌ **Network Connection Error**\n\n"
                        f"Unable to connect to Gemini API servers. This is a connection issue, NOT about prompt size.\n\n"
                        f"Prompt size: {prompt_size} characters (this is normal/small).\n\n"
                        f"**Attempted {attempt + 1} times with retries.**\n\n"
                        f"**Solutions:**\n"
                        f"1. Check your internet connection\n"
                        f"2. Wait 30-60 seconds and try again\n"
                        f"3. Check if Google API services are temporarily down\n"
                        f"4. Try disabling VPN/firewall if active"
                    ) from error
                
                # Handle quota errors (already checked above, but handle final error message here)
                if is_quota_error:
                    logger.error(f"Quota exceeded error: {error}", exc_info=True)
                    error_message = f"❌ **API Quota Limit Reached**\n\n"
                    
                    # Extract specific quota info if available
                    if '10739' in error_details or '10000' in error_details:
                        error_message += f"Request exceeds the per-request credit limit.\n\n"
                    else:
                        error_message += f"API quota or rate limit exceeded.\n\n"
                    
                    # Check if we switched models
                    switched_model_name = self.model_name if model_switched and old_model_before_switch != self.model_name else None
                    error_message += (
                        f"Prompt size: {prompt_size} characters.\n\n"
                        f"**Attempted {attempt + 1} times with retries.**\n"
                        f"{f'✅ Automatically switched to {switched_model_name} model (uses fewer credits)' if model_switched and switched_model_name else ''}\n\n"
                        f"**Solutions:**\n"
                        f"1. Wait 1-2 minutes and retry (quota may reset)\n"
                        f"2. Switch to gemini-1.5-flash in Settings (uses fewer credits)\n"
                        f"3. Check quota/usage in Google AI Studio dashboard\n"
                        f"4. For free tier: Check daily/monthly limits in Google AI Studio"
                    )
                    raise ValueError(error_message) from error
                
                # Check for timeout errors
                elif is_timeout:
                    logger.error(f"Timeout error: {error}", exc_info=True)
                    switched_model_name = self.model_name if model_switched and old_model_before_switch != self.model_name else None
                    error_message = (
                        f"❌ **Request Timeout**\n\n"
                        f"The API request took too long to respond.\n\n"
                        f"Prompt size: {prompt_size} characters.\n\n"
                        f"**Attempted {attempt + 1} times with retries.**\n"
                        f"{f'✅ Automatically switched to {switched_model_name} model (faster)' if model_switched and switched_model_name else ''}\n\n"
                        f"**Solutions:**\n"
                        f"1. Wait a moment and try again\n"
                        f"2. Check your connection speed\n"
                        f"3. The API may be slow - retry in a minute\n"
                        f"{'4. Already using flash model - API may be experiencing high load' if model_switched else '4. Consider using gemini-1.5-flash model (faster) in Settings page'}"
                    )
                    raise ValueError(error_message) from error
                
                logger.error(f"Failed to generate course outline: {error}", exc_info=True)
                raise
    
    def generate_module_content(self, module_number: int, module_title: str, 
                               course_context: Dict, user_input: Dict, 
                               previous_content: Dict = None) -> Dict[str, Any]:
        """Generate detailed module content with retry logic for timeouts"""
        start_time = time.time()
        log_api_call("Gemini", "generate_module_content", 0, False)
        
        max_retries = 2  # Two retry attempts
        retry_delay = 30  # Increased delay to 30 seconds (give API more time to recover)
        
        for attempt in range(max_retries):
            try:
                prompt = self._build_module_content_prompt(module_number, module_title, course_context, user_input, previous_content)
                
                logger.info(f"Generating Module {module_number} content (attempt {attempt + 1}/{max_retries})... This may take a few minutes.")
                
                # Generate content with extended timeout handling
                response = self._generate_content_with_timeout(prompt)
                
                duration = time.time() - start_time
                log_api_call("Gemini", "generate_module_content", duration, True)
                logger.info(f"✅ Successfully generated Module {module_number} content in {duration:.2f} seconds")
                
                return self._parse_module_content_response(response.text)
                
            except Exception as error:
                duration = time.time() - start_time
                error_str = str(error).lower()
                error_details = str(error)
                
                # Check for quota/rate limit errors first (comprehensive detection - before timeout check)
                is_quota_error = (
                    'quota' in error_str or 
                    '429' in error_details or 
                    'rate limit' in error_str or
                    'quota_exceeded' in error_str or
                    'exceeded your current quota' in error_str or
                    ('quota' in error_str and ('10739' in error_details or '10000' in error_details or 'limit' in error_str))
                )
                
                # Track model switching state
                model_switched = False
                old_model_before_switch = self.model_name
                
                if is_quota_error:
                    # Try switching to fallback model (flash models use fewer credits/tokens)
                    model_switched = self._switch_to_fallback_model()
                    if model_switched and attempt < max_retries - 1:
                        logger.info(f"🔄 Switched to {self.model_name} model (uses fewer credits) - retrying on attempt {attempt + 1}/{max_retries}")
                        wait_time = retry_delay * (2 ** attempt)
                        time.sleep(wait_time)
                        continue
                    elif not model_switched and attempt < max_retries - 1:
                        # Already using fallback, but still getting quota error - wait and retry
                        logger.warning(f"Quota error with {self.model_name} model - waiting and retrying (attempt {attempt + 1}/{max_retries})")
                        wait_time = retry_delay * (2 ** attempt)
                        time.sleep(wait_time)
                        continue
                    else:
                        log_api_call("Gemini", "generate_module_content", duration, False, error)
                        logger.error(f"Quota exceeded error: {error}", exc_info=True)
                        error_message = f"❌ **API Quota Limit Reached**\n\n"
                        
                        # Extract specific quota info if available
                        if '10739' in error_details or '10000' in error_details:
                            error_message += f"Request exceeds the per-request credit limit.\n\n"
                        else:
                            error_message += f"API quota or rate limit exceeded.\n\n"
                        
                        switched_model_name = self.model_name if model_switched and old_model_before_switch != self.model_name else None
                        error_message += (
                            f"**Attempted {attempt + 1} times with retries.**\n"
                            f"{f'✅ Automatically switched to {switched_model_name} model (uses fewer credits)' if model_switched and switched_model_name else ''}\n\n"
                            f"**Solutions:**\n"
                            f"1. Wait 1-2 minutes and retry (quota may reset)\n"
                            f"2. Switch to gemini-1.5-flash in Settings (uses fewer credits)\n"
                            f"3. Check quota/usage in Google AI Studio dashboard\n"
                            f"4. For free tier: Check daily/monthly limits in Google AI Studio"
                        )
                        raise ValueError(error_message) from error
                
                # Check for timeout errors (retryable) - but exclude quota-related "exceeded" messages
                is_timeout = (
                    ('timeout' in error_str or '504' in error_str or 'timed out' in error_str or 'deadline' in error_str) and
                    not is_quota_error  # Don't treat quota errors as timeouts
                )
                
                if is_timeout and attempt < max_retries - 1:
                    # On timeout, try switching to fallback model (flash is faster) if not already switched
                    if not model_switched:
                        old_model_before_switch = self.model_name
                        timeout_model_switched = self._switch_to_fallback_model()
                        if timeout_model_switched:
                            model_switched = True
                            logger.info(f"🔄 Switched to {self.model_name} model (faster) due to timeout - retrying on attempt {attempt + 1}/{max_retries}")
                    
                    # Exponential backoff with longer delays for content generation
                    wait_time = retry_delay * (2 ** attempt)  # 30s, 60s
                    logger.warning(
                        f"⏱️ Timeout error on attempt {attempt + 1}/{max_retries} "
                        f"(after {duration:.1f}s). Generating comprehensive content takes time. "
                        f"Retrying in {wait_time} seconds... (This is normal for large content)"
                    )
                    time.sleep(wait_time)
                    continue
                else:
                    log_api_call("Gemini", "generate_module_content", duration, False, error)
                    logger.error(f"Failed to generate module content: {error}", exc_info=True)
                    
                    if is_timeout:
                        switched_model_name = self.model_name if model_switched and old_model_before_switch != self.model_name else None
                        error_message = (
                            f"❌ **Request Timeout (504)**\n\n"
                            f"The API request timed out after {duration:.1f} seconds.\n"
                            f"This can happen when generating comprehensive content.\n\n"
                            f"**Attempted {attempt + 1} times with retries.**\n"
                            f"{f'✅ Automatically switched to {switched_model_name} model (faster)' if model_switched and switched_model_name else ''}\n\n"
                            f"**Solutions:**\n"
                            f"1. The API may be experiencing high load - wait 2-3 minutes and try again\n"
                            f"2. Check your internet connection speed (slower connections may timeout)\n"
                            f"{'3. Already using flash model - API may be experiencing high load' if model_switched else '3. Consider using gemini-1.5-flash model (faster) in Settings page'}\n"
                            f"4. Try generating during off-peak hours when API load is lower"
                        )
                        raise ValueError(error_message) from error
                    raise
    
    def generate_knowledge_check(self, module_content: Dict, module_title: str) -> Dict[str, Any]:
        """Generate knowledge check question for module"""
        start_time = time.time()
        log_api_call("Gemini", "generate_knowledge_check", 0, False)
        
        try:
            prompt = self._build_knowledge_check_prompt(module_content, module_title)
            response = self.model.generate_content(prompt)
            
            duration = time.time() - start_time
            log_api_call("Gemini", "generate_knowledge_check", duration, True)
            
            parsed = self._parse_knowledge_check_response(response.text)
            # Clean symbols from knowledge check
            parsed = self._clean_knowledge_check_symbols(parsed)
            return parsed
        except Exception as error:
            duration = time.time() - start_time
            log_api_call("Gemini", "generate_knowledge_check", duration, False, error)
            logger.error(f"Failed to generate knowledge check: {error}", exc_info=True)
            raise
    
    def generate_quiz(self, all_module_content: List[Dict], course_title: str) -> Dict[str, Any]:
        """Generate final quiz with 10 questions"""
        start_time = time.time()
        log_api_call("Gemini", "generate_quiz", 0, False)
        
        try:
            prompt = self._build_quiz_prompt(all_module_content, course_title)
            
            # Use JSON mode and higher token limit for quiz generation
            generation_config = {
                "temperature": 0.7,
                "top_p": 0.95,
                "top_k": 40,
                "max_output_tokens": 8192,
                "response_mime_type": "application/json"
            }
            
            response = self._generate_content_with_timeout(prompt, generation_config=generation_config)
            
            duration = time.time() - start_time
            log_api_call("Gemini", "generate_quiz", duration, True)
            
            return self._parse_quiz_response(response.text)
        except Exception as error:
            duration = time.time() - start_time
            log_api_call("Gemini", "generate_quiz", duration, False, error)
            logger.error(f"Failed to generate quiz: {error}", exc_info=True)
            raise
    
    def scramble_quiz(self, existing_quiz: Dict, all_module_content: List[Dict], course_title: str) -> Dict[str, Any]:
        """Scramble/regenerate quiz with new questions while keeping context relevant"""
        start_time = time.time()
        log_api_call("Gemini", "scramble_quiz", 0, False)
        
        try:
            prompt = self._build_scramble_quiz_prompt(existing_quiz, all_module_content, course_title)
            response = self.model.generate_content(prompt)
            
            duration = time.time() - start_time
            log_api_call("Gemini", "scramble_quiz", duration, True)
            
            return self._parse_quiz_response(response.text)
        except Exception as error:
            duration = time.time() - start_time
            log_api_call("Gemini", "scramble_quiz", duration, False, error)
            logger.error(f"Failed to scramble quiz: {error}", exc_info=True)
            raise
    
    def _build_outline_prompt(self, user_input: Dict) -> str:
        # Ensure all required fields have valid values - handle None values safely
        target_audience = (user_input.get('targetAudience') or '').strip() if user_input.get('targetAudience') else 'General'
        institute = (user_input.get('institute') or '').strip() if user_input.get('institute') else 'Not specified'
        relevant_laws = (user_input.get('relevantLaws') or '').strip() if user_input.get('relevantLaws') else 'US Federal Guidelines'
        tone = (user_input.get('tone') or '').strip() if user_input.get('tone') else 'Professional'
        course_title = (user_input.get('courseTitle') or '').strip() if user_input.get('courseTitle') else 'Course Title'
        processed_docs = user_input.get('processedDocuments')
        processed_docs = processed_docs.strip() if processed_docs and isinstance(processed_docs, str) else ''
        
        # Limit processed documents to avoid quota issues (max 2000 chars)
        docs_summary = ""
        if processed_docs:
            if len(processed_docs) > 2000:
                docs_summary = processed_docs[:1900] + "... [truncated - full content available during module generation]"
            else:
                docs_summary = processed_docs
        
        # Get number of modules from user input, default to 4 if not specified
        num_modules = user_input.get('numModules', 4)
        if not isinstance(num_modules, int) or num_modules < 1:
            num_modules = 4  # Default to 4 if invalid value
        
        # Build modules template for JSON example
        modules_template = '    {\n      "moduleNumber": 1,\n      "moduleTitle": "Module 1 Title (Introductory/Foundational concepts)",\n      "learningObjectives": ["objective1", "objective2", "objective3"]\n    }'
        if num_modules > 1:
            additional_modules = []
            for i in range(2, num_modules + 1):
                additional_modules.append(f'    {{\n      "moduleNumber": {i},\n      "moduleTitle": "Module {i} Title (Description of this module\'s focus)",\n      "learningObjectives": ["objective1", "objective2", "objective3"]\n    }}')
            modules_template += ',\n' + ',\n'.join(additional_modules)
        
        base_prompt = f"""You are an expert instructional designer creating a course outline. Generate a comprehensive course outline with exactly {num_modules} module{'s' if num_modules != 1 else ''}.

CRITICAL CONTEXT UNDERSTANDING:
- Course Title/Topic: {course_title}
- You MUST thoroughly understand what this topic actually refers to
- If the topic mentions a character, show, movie, book, or cultural reference (e.g., "Shinchan", "Harry Potter", "Star Wars"), research and understand what it is
- Ensure you create content DIRECTLY related to the actual topic, not generic or unrelated content
- Properly identify if the topic is a cartoon character, educational concept, professional skill, etc.
- Pronounce and reference names correctly (e.g., "Shinchan" is a Japanese cartoon character named "Crayon Shin-chan", not "arts and supplies")

Context:
- Target Audience: {target_audience}
- Institute/Organization: {institute}
- Relevant Laws/Guidelines: {relevant_laws}
- Tone: {tone}
- Course Title: {course_title}
{f'- Reference Materials Summary: {docs_summary}' if docs_summary else ''}

Requirements:
1. Generate exactly {num_modules} module{'s' if num_modules != 1 else ''} (REQUIRED). Each module should be focused on 1-2 key concepts to keep content manageable
2. SPLIT the course content LOGICALLY across these modules - distribute content evenly across all {num_modules} module{'s' if num_modules != 1 else ''}
3. Each module should cover a distinct aspect or subtopic of the course, ensuring comprehensive coverage when combined
4. Each module should have a clear title and learning objectives that are DIRECTLY relevant to the actual topic
5. Content must be factually correct, contextually relevant to the SPECIFIC TOPIC, and compliant with US federal guidelines
6. CRITICAL: Remove all asterisks (*) and hash symbols (#) from content - do not use them for formatting, emphasis, or any purpose
7. No hallucinations or plagiarism - especially when referencing laws or compliance requirements
8. Structure should be professional and educational
9. Use the provided context and reference materials (if any) to ensure relevance
10. If the topic is about a specific character/show/book/movie, ensure modules are about THAT specific topic, not generic related topics
11. Verify topic relevance - the content must match what the course title actually describes
12. If "Relevant Laws/Guidelines" are provided: Research why the topic matters in the US context, identify a REAL verifiable law, and integrate law explanation with topic importance (don't just explain the law in isolation)

Format your response as JSON with this structure:
{{
  "courseTitle": "Course Title",
  "courseDescription": "Brief description",
  "courseOverview": "Comprehensive overview of the course - what learners will gain, key topics covered, and how the course is structured. This should be 3-5 sentences describing the overall course.",
  "courseLearningObjectives": ["objective1", "objective2", "objective3", "objective4", "objective5"],
  "modules": [
{modules_template}
  ]
}}

IMPORTANT: Generate exactly {num_modules} module{'s' if num_modules != 1 else ''} in the modules array. Do not generate more or fewer modules."""
        
        return base_prompt
    
    def _build_module_content_prompt(self, module_number: int, module_title: str,
                                    course_context: Dict, user_input: Dict, 
                                    previous_content: Dict = None) -> str:
        base_prompt = f"""You are an expert instructional designer creating detailed module content. Generate comprehensive, engaging content for Module {module_number}.

CRITICAL TOPIC ACCURACY REQUIREMENTS:
- Course Title/Context: {course_context.get('courseTitle', '')}
- Module Title: {module_title}
- You MUST ensure the content is DIRECTLY about the actual topic mentioned in the course title
- If the course is about a specific character, show, book, movie, or cultural reference:
  * Research what it actually is (e.g., if it says "Shinchan", this is "Crayon Shin-chan", a famous Japanese cartoon character)
  * Create content about THAT specific topic, not generic or unrelated content
  * Use correct names and pronunciations
  * Reference actual characters, episodes, themes, or concepts from the topic
- Verify content relevance: Every section must relate to the ACTUAL topic, not generic substitutes

Module Title: {module_title}
Course Context: {course_context.get('courseTitle', '')}
Target Audience: {user_input.get('targetAudience', 'General')}
Institute/Organization: {user_input.get('institute', 'Not specified')}
Relevant Laws/Guidelines: {user_input.get('relevantLaws', 'US Federal Guidelines')}
Tone: {user_input.get('tone', 'Professional')}

CRITICAL COMPLIANCE/LAW INTEGRATION REQUIREMENTS:
- If "Relevant Laws/Guidelines" or "Relevant State Laws" are provided in the user input:
  * First, research and understand why this topic is important in the US context
  * Identify a REAL, VERIFIABLE US federal or state law/compliance requirement that relates to this topic
  * DO NOT hallucinate laws - only reference laws that actually exist
  * When explaining the law/compliance, ALWAYS combine it with explaining WHY the topic/lesson is important
  * Do NOT just explain the law in isolation - integrate it seamlessly with the topic's importance and relevance
  * Show how the law/compliance demonstrates the significance of understanding this topic
  * Example approach: "Understanding [topic] is crucial because [law name] requires [specific requirement], which means [why topic matters in practice]. This law highlights [topic's importance] because [connection between law and topic]."
- If no specific laws are provided, still emphasize the topic's importance in US context, but do not invent laws
{f'''
REGENERATION REQUIREMENT:
- This content is being regenerated - you MUST preserve ALL of these important topics/concepts: {', '.join(user_input.get('preserve_topics', []))}
- DO NOT remove or skip any of these topics - they are essential
- Maintain conceptual clarity while being concise
- Combine related concepts where possible, but ensure each topic is still covered
- Prioritize clarity and completeness - be thorough and clear
- Use shorter sentences and remove redundant phrases while keeping all key information
''' if previous_content and user_input.get('preserve_topics') else ''}

CONTENT GUIDELINES:
- IMPORTANT: This course is split into multiple modules (4-5 total) - you are generating content for Module {module_number} specifically
- Each module should focus on 1-2 key concepts that are DISTINCT from other modules
- Do NOT duplicate content from other modules - each module covers its own unique aspects
- Generate focused, comprehensive content for THIS specific module's topic only
- Ensure content is logically split across modules - Module 1 should cover foundational/introductory concepts, later modules build upon them progressively
- Keep content BRIEF and CONCISE - aim for 1-2 key concepts per section maximum
- Each section should be 1-2 paragraphs (not more than 80 words per section)
- Each concept explanation should be 1 paragraph (not more than 60 words)
- Be direct and clear - use natural, flowing language that works well for audio
- Prioritize clarity over length - include only essential introductory information
- Break complex topics into clear, digestible sections
- Use clear, natural language - be concise but complete
- Avoid repetition - state each point once clearly
- CRITICAL: Remove all asterisks (*) and hash symbols (#) from content - do not use them for formatting, emphasis, or any purpose
- Add ONE brief real-life relatable scenario at the end of each major concept explanation (keep anonymous, no institution names)
- For scenarios, keep them very brief and include:
  - Brief scenario description (1 sentence)
  - "What you should do?" (1 sentence)
  - "Why does it matter?" (1 sentence)
- Content must be factually correct, DIRECTLY relevant to the SPECIFIC TOPIC mentioned in the course title, and compliant with US federal guidelines
- No hallucinations or plagiarism - especially for laws and compliance references
- Topic Verification: Before generating, identify what the course title actually refers to and ensure ALL content relates to that specific topic (not generic substitutes)
- Use natural, flowing language that's easy to listen to
- Proper Pronunciation: Use correct names, terms, and pronunciations for any characters, shows, movies, or cultural references mentioned
- Break content into logical sections

Format your response as JSON:
{{
  "moduleNumber": {module_number},
  "moduleTitle": "{module_title}",
  "sections": [
    {{
      "sectionTitle": "Section Title",
      "content": "Detailed content here...",
      "concepts": [
        {{
          "conceptTitle": "Concept Name",
          "explanation": "Detailed explanation...",
          "scenario": {{
            "description": "Anonymous real-life scenario...",
            "whatToDo": "What you should do...",
            "whyItMatters": "Why this matters..."
          }}
        }}
      ]
    }}
  ],
  "summary": "Module summary"
}}"""
        return qa_validator.enhance_prompts_with_qa(base_prompt)
    
    def _build_knowledge_check_prompt(self, module_content: Dict, module_title: str) -> str:
        # Summarize module content to avoid quota issues (don't send full JSON)
        sections = module_content.get('sections', [])
        content_summary = []
        for section in sections[:2]:  # Limit to first 2 sections
            section_title = section.get('sectionTitle', '')
            concepts = section.get('concepts', [])[:3]  # Limit concepts per section
            for concept in concepts:
                concept_title = concept.get('conceptTitle', '')
                explanation = concept.get('explanation', '')[:400]  # Limit explanation length
                if concept_title:
                    content_summary.append(f"{concept_title}: {explanation}")
        
        content_text = "\n".join(content_summary[:6])  # Limit to 6 key concepts
        
        return f"""Generate a knowledge check question for this module content. Create ONE high-quality multiple-choice question with ONE correct answer.

Module Title: {module_title}
Key Content Points:
{content_text}

CRITICAL REQUIREMENTS:
1. Question MUST be a ONE-LINER question (single sentence, ends with question mark)
2. Question must be contextually relevant to the module content
3. Must have exactly 4 options (A, B, C, D)
4. Only ONE correct answer
5. Provide detailed feedback for correct and incorrect answers explaining WHY
6. Question should test understanding, not just recall
7. Keep question concise and clear - must fit on one line
8. No plagiarism or repeated questions

Format your response as JSON:
{{
  "question": "One-liner question text?",
  "options": {{
    "A": "Option A",
    "B": "Option B",
    "C": "Option C",
    "D": "Option D"
  }},
  "correctAnswer": "A",
  "feedback": {{
    "correct": "Detailed explanation of why this is correct...",
    "incorrect": "Detailed explanation of what was wrong and why the correct answer is better..."
  }}
}}"""
    
    def _build_scramble_quiz_prompt(self, existing_quiz: Dict, all_module_content: List[Dict], course_title: str) -> str:
        """Build prompt to scramble quiz with new questions"""
        # Extract content summary from modules
        content_summary = ""
        for idx, module in enumerate(all_module_content, 1):
            module_title = module.get("moduleTitle", f"Module {idx}")
            content_summary += f"\n\nModule {idx}: {module_title}\n"
            
            # Extract key concepts from content
            content = module.get("content", {})
            sections = content.get("sections", [])
            for section in sections[:3]:  # Limit to first 3 sections per module
                section_title = section.get("sectionTitle", "")
                concepts = section.get("concepts", [])
                if section_title:
                    content_summary += f"- {section_title}\n"
                for concept in concepts[:2]:  # Limit to first 2 concepts per section
                    concept_title = concept.get("conceptTitle", "")
                    if concept_title:
                        content_summary += f"  * {concept_title}\n"
        
        # Extract existing quiz structure for reference
        existing_questions = existing_quiz.get("questions", [])
        existing_question_count = len(existing_questions)
        
        # Get sample questions for context (first 3)
        sample_questions = []
        for q in existing_questions[:3]:
            question_text = q.get('question', '')[:100]  # First 100 chars
            if question_text:
                sample_questions.append(question_text)
        
        return f"""You are an expert instructional designer. You need to SCRAMBLE/REGENERATE a quiz with COMPLETELY NEW QUESTIONS while keeping the context and topics relevant.

IMPORTANT: Do NOT just rephrase or slightly modify the existing questions. Create ENTIRELY NEW questions that:
1. Cover the SAME topics and concepts as the original quiz
2. Test the SAME learning objectives
3. Are COMPLETELY DIFFERENT questions (not just language changes)
4. Maintain the same difficulty level
5. Cover the same content areas proportionally

Course Title: {course_title}

Original Quiz Context:
- Number of questions: {existing_question_count}
- Sample original questions (for context only - create NEW questions): {', '.join(sample_questions)}...

Current Module Content Summary:
{content_summary}

Requirements:
1. Generate exactly {existing_question_count} NEW questions (same number as original)
2. Questions must cover the SAME topics/concepts as the original quiz but be COMPLETELY DIFFERENT
3. Each question must have exactly 4 options (A, B, C, D)
4. Only ONE correct answer per question
5. Provide detailed feedback for correct and incorrect answers
6. Questions must be contextually relevant to the course content
7. DO NOT copy or rephrase existing questions - create NEW questions that test the same concepts
8. Mix of question types (understanding, application, analysis)
9. Cover content from all modules proportionally
10. CRITICAL: Remove all asterisks (*) and hash symbols (#) from content

Format your response as JSON:
{{
  "quizTitle": "Course Quiz",
  "questions": [
    {{
      "questionNumber": 1,
      "question": "NEW question text (completely different from original)?",
      "options": {{
        "A": "Option A",
        "B": "Option B",
        "C": "Option C",
        "D": "Option D"
      }},
      "correctAnswer": "A",
      "feedback": {{
        "correct": "Explanation...",
        "incorrect": "Explanation..."
      }}
    }}
  ]
}}"""
    
    def _build_quiz_prompt(self, all_module_content: List[Dict], course_title: str) -> str:
        # Summarize module content to avoid quota issues (don't send full JSON)
        module_summaries = []
        for idx, module in enumerate(all_module_content, 1):
            module_title = module.get('moduleTitle', f'Module {idx}')
            # Extract key content points (limit size)
            sections = module.get('sections', [])
            key_points = []
            for section in sections[:3]:  # Limit to first 3 sections
                section_title = section.get('sectionTitle', '')
                concepts = section.get('concepts', [])[:2]  # Limit concepts
                concept_titles = [c.get('conceptTitle', '') for c in concepts]
                if section_title or concept_titles:
                    key_points.append(f"{section_title}: {', '.join(concept_titles)}")
            
            summary = f"Module {idx}: {module_title}\n" + "\n".join(key_points[:5])
            module_summaries.append(summary)
        
        content_summary = "\n\n".join(module_summaries)
        
        return f"""Generate a comprehensive quiz with exactly 10 questions covering all module content. Ensure questions are contextually relevant and not repeated from knowledge checks.

Course Title: {course_title}

Module Content Summary:
{content_summary}

Requirements:
1. Exactly 10 questions (no more, no less)
2. Mix of question types (understanding, application, analysis)
3. Each question must have exactly 4 options (A, B, C, D)
4. Only ONE correct answer per question
5. Provide detailed feedback for correct and incorrect answers
6. Questions must be contextually relevant to the course content
7. NO repeated questions from knowledge checks
8. NO plagiarism
9. Cover content from all modules proportionally

Format your response as JSON:
{{
  "quizTitle": "Course Quiz",
  "questions": [
    {{
      "questionNumber": 1,
      "question": "Question text?",
      "options": {{
        "A": "Option A",
        "B": "Option B",
        "C": "Option C",
        "D": "Option D"
      }},
      "correctAnswer": "A",
      "feedback": {{
        "correct": "Explanation...",
        "incorrect": "Explanation..."
      }}
    }}
  ]
}}"""
    
    def _clean_json_text(self, json_text: str) -> str:
        """Clean JSON text to handle trailing commas"""
        # Remove trailing commas before closing braces/brackets
        json_text = re.sub(r',(\s*[}\]])', r'\1', json_text)
        # Remove trailing commas at end of lines
        json_text = re.sub(r',\s*\n\s*([}\]])', r'\n\1', json_text)
        return json_text.strip()
    
    def _parse_json_response(self, text: str) -> Dict:
        """Parse JSON from response, handling markdown code blocks and trailing commas"""
        try:
            # Try to extract JSON from markdown code blocks
            json_match = re.search(r'```json\s*([\s\S]*?)\s*```', text) or re.search(r'```\s*([\s\S]*?)\s*```', text)
            json_text = json_match.group(1) if json_match else text
            
            # Clean up the JSON string
            json_text = json_text.strip()
            
            # Clean trailing commas and other common JSON issues
            json_text = self._clean_json_text(json_text)
            
            return json.loads(json_text)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.debug(f"Response text: {text[:500]}")
            raise ValueError(f"Invalid JSON response from AI: {e}")
    
    def _parse_outline_response(self, text: str) -> Dict:
        """Parse course outline response"""
        parsed = self._parse_json_response(text)
        # Clean symbols from outline
        parsed = self._clean_outline_symbols(parsed)
        return parsed
    
    def _clean_outline_symbols(self, content: Dict) -> Dict:
        """Remove * and # symbols from outline content"""
        if not isinstance(content, dict):
            return content
        
        # Clean course title
        if "courseTitle" in content and isinstance(content["courseTitle"], str):
            content["courseTitle"] = content["courseTitle"].replace("*", "").replace("#", "").strip()
        
        # Clean course description and overview
        for field in ["courseDescription", "courseOverview"]:
            if field in content and isinstance(content[field], str):
                content[field] = content[field].replace("*", "").replace("#", "").strip()
        
        # Clean learning objectives
        if "courseLearningObjectives" in content and isinstance(content["courseLearningObjectives"], list):
            content["courseLearningObjectives"] = [
                obj.replace("*", "").replace("#", "").strip() 
                if isinstance(obj, str) else obj
                for obj in content["courseLearningObjectives"]
            ]
        
        # Clean modules
        if "modules" in content and isinstance(content["modules"], list):
            for module in content["modules"]:
                if isinstance(module, dict):
                    if "moduleTitle" in module and isinstance(module["moduleTitle"], str):
                        module["moduleTitle"] = module["moduleTitle"].replace("*", "").replace("#", "").strip()
                    if "learningObjectives" in module and isinstance(module["learningObjectives"], list):
                        module["learningObjectives"] = [
                            obj.replace("*", "").replace("#", "").strip()
                            if isinstance(obj, str) else obj
                            for obj in module["learningObjectives"]
                        ]
        
        return content
    
    def _parse_module_content_response(self, text: str) -> Dict:
        """Parse module content response and validate word count"""
        parsed = self._parse_json_response(text)
        
        # Clean content to remove * and # symbols
        parsed = self._clean_content_symbols(parsed)
        
        # Extract all text content to count words
        full_text = self._extract_text_from_parsed_content(parsed)
        word_count = len(full_text.split())
        
        logger.info(f"Parsed module content: {word_count} words (no restrictions - audio can be any length)")
        
        return parsed
    
    def _clean_content_symbols(self, content: Dict) -> Dict:
        """Remove * and # symbols from all text content"""
        if not isinstance(content, dict):
            return content
        
        # Clean sections
        if "sections" in content:
            for section in content["sections"]:
                if "sectionTitle" in section and isinstance(section["sectionTitle"], str):
                    section["sectionTitle"] = section["sectionTitle"].replace("*", "").replace("#", "").strip()
                if "content" in section and isinstance(section["content"], str):
                    section["content"] = section["content"].replace("*", "").replace("#", "").strip()
                if "concepts" in section:
                    for concept in section["concepts"]:
                        if "conceptTitle" in concept and isinstance(concept["conceptTitle"], str):
                            concept["conceptTitle"] = concept["conceptTitle"].replace("*", "").replace("#", "").strip()
                        if "explanation" in concept and isinstance(concept["explanation"], str):
                            concept["explanation"] = concept["explanation"].replace("*", "").replace("#", "").strip()
                        if "scenario" in concept and isinstance(concept["scenario"], dict):
                            for key, value in concept["scenario"].items():
                                if isinstance(value, str):
                                    concept["scenario"][key] = value.replace("*", "").replace("#", "").strip()
        
        # Clean summary
        if "summary" in content and isinstance(content["summary"], str):
            content["summary"] = content["summary"].replace("*", "").replace("#", "").strip()
        
        # Clean module title
        if "moduleTitle" in content and isinstance(content["moduleTitle"], str):
            content["moduleTitle"] = content["moduleTitle"].replace("*", "").replace("#", "").strip()
        
        return content
    
    def _extract_text_from_parsed_content(self, content: Dict) -> str:
        """Extract all text from parsed module content for word counting"""
        text_parts = []
        
        if isinstance(content, dict):
            # Extract from sections
            if "sections" in content:
                for section in content["sections"]:
                    if "sectionTitle" in section:
                        text_parts.append(str(section["sectionTitle"]))
                    if "content" in section:
                        text_parts.append(str(section["content"]))
                    if "concepts" in section:
                        for concept in section["concepts"]:
                            if "conceptTitle" in concept:
                                text_parts.append(str(concept["conceptTitle"]))
                            if "explanation" in concept:
                                text_parts.append(str(concept["explanation"]))
                            if "scenario" in concept:
                                scenario = concept["scenario"]
                                if isinstance(scenario, dict):
                                    text_parts.extend([str(v) for v in scenario.values() if v])
                                else:
                                    text_parts.append(str(scenario))
            
            # Extract summary
            if "summary" in content:
                text_parts.append(str(content["summary"]))
            
            # Extract module title
            if "moduleTitle" in content:
                text_parts.append(str(content["moduleTitle"]))
        
        return " ".join(text_parts)
    
    def _parse_knowledge_check_response(self, text: str) -> Dict:
        """Parse knowledge check response"""
        return self._parse_json_response(text)
    
    def _clean_knowledge_check_symbols(self, content: Dict) -> Dict:
        """Remove * and # symbols from knowledge check content"""
        if not isinstance(content, dict):
            return content
        
        # Clean question
        if "question" in content and isinstance(content["question"], str):
            content["question"] = content["question"].replace("*", "").replace("#", "").strip()
        
        # Clean options
        if "options" in content and isinstance(content["options"], dict):
            for key, value in content["options"].items():
                if isinstance(value, str):
                    content["options"][key] = value.replace("*", "").replace("#", "").strip()
        
        # Clean feedback
        if "feedback" in content and isinstance(content["feedback"], dict):
            for key, value in content["feedback"].items():
                if isinstance(value, str):
                    content["feedback"][key] = value.replace("*", "").replace("#", "").strip()
        
        return content
    
    def _parse_quiz_response(self, text: str) -> Dict:
        """Parse quiz response"""
        parsed = self._parse_json_response(text)
        # Clean symbols from quiz content
        parsed = self._clean_quiz_symbols(parsed)
        return parsed
    
    def _clean_quiz_symbols(self, content: Dict) -> Dict:
        """Remove * and # symbols from quiz content"""
        if not isinstance(content, dict):
            return content
        
        # Clean quiz title
        if "quizTitle" in content and isinstance(content["quizTitle"], str):
            content["quizTitle"] = content["quizTitle"].replace("*", "").replace("#", "").strip()
        
        # Clean questions
        if "questions" in content and isinstance(content["questions"], list):
            for question in content["questions"]:
                if isinstance(question, dict):
                    # Clean question text
                    if "question" in question and isinstance(question["question"], str):
                        question["question"] = question["question"].replace("*", "").replace("#", "").strip()
                    
                    # Clean options
                    if "options" in question and isinstance(question["options"], dict):
                        for key, value in question["options"].items():
                            if isinstance(value, str):
                                question["options"][key] = value.replace("*", "").replace("#", "").strip()
                    
                    # Clean feedback
                    if "feedback" in question and isinstance(question["feedback"], dict):
                        for key, value in question["feedback"].items():
                            if isinstance(value, str):
                                question["feedback"][key] = value.replace("*", "").replace("#", "").strip()
        
        return content

