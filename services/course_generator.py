import asyncio
from typing import Dict, Any, List, Optional
from pathlib import Path
import time
from services.gemini_service import GeminiService
from services.gamma_service import GammaService
from services.google_tts_service import GoogleTTSService
from services.flashcard_generator import FlashcardGenerator
from utils.logger import logger, log_generation_start, log_generation_progress, log_generation_complete
from utils.qa_validator import qa_validator
from config import OUTPUT_DIR

class CourseGenerator:
    """Orchestrates the entire course generation process"""
    
    def __init__(self):
        self.gemini = GeminiService()
        self.gamma = GammaService()
        self.google_tts = GoogleTTSService()
        self.flashcard_gen = FlashcardGenerator()
    
    async def generate_course(self, user_input: Dict[str, Any], 
                            progress_callback=None) -> Dict[str, Any]:
        """
        Generate complete course with 2 modules
        
        user_input should contain:
        - courseTitle
        - targetAudience
        - institute
        - relevantLaws
        - tone
        - audioOptions: {accent, gender, speed}
        - generationType: "scratch", "regenerate", "edit"
        - existingCourseData: existing course data (for edit/regenerate)
        - editOptions: list of options to regenerate (for edit mode)
        - generateOutlineOnly: bool
        - generateQuizOnly: bool
        """
        start_time = time.time()
        user_id = user_input.get("userId", "anonymous")
        generation_type = user_input.get("generationType", "scratch")
        existing_course = user_input.get("existingCourseData")
        edit_options = user_input.get("editOptions", [])
        generate_outline_only = user_input.get("generateOutlineOnly", False)
        generate_quiz_only = user_input.get("generateQuizOnly", False)
        
        log_generation_start(user_id, generation_type)
        
        try:
            # Handle outline only
            if generate_outline_only:
                await self._update_progress(progress_callback, 50, "Generating course outline...")
                outline = await asyncio.to_thread(
                    self.gemini.generate_course_outline, user_input
                )
                await self._update_progress(progress_callback, 100, "Outline generated!")
                return {
                    "outline": outline,
                    "metadata": {
                        "generation_time": time.time(),
                        "generation_duration": time.time() - start_time
                    }
                }
            
            # Handle quiz only
            if generate_quiz_only:
                await self._update_progress(progress_callback, 50, "Generating quiz...")
                if existing_course and existing_course.get("modules"):
                    module_contents = [m.get("content", {}) for m in existing_course["modules"]]
                    course_title = existing_course.get("course", {}).get("title", user_input.get("courseTitle", "Course"))
                else:
                    # Need to generate modules first for quiz
                    await self._update_progress(progress_callback, 10, "Generating modules for quiz...")
                    temp_course = await self._generate_full_course(user_input, progress_callback)
                    module_contents = [m.get("content", {}) for m in temp_course["modules"]]
                    course_title = temp_course["course"]["title"]
                
                quiz = await asyncio.to_thread(
                    self.gemini.generate_quiz,
                    module_contents,
                    course_title
                )
                await self._update_progress(progress_callback, 100, "Quiz generated!")
                return {
                    "quiz": quiz,
                    "metadata": {
                        "generation_time": time.time(),
                        "generation_duration": time.time() - start_time
                    }
                }
            
            # Handle edit mode
            if generation_type == "edit_generated_course" and existing_course:
                return await self._edit_course(existing_course, user_input, edit_options, progress_callback)
            
            # Handle regenerate mode (full regeneration)
            if generation_type == "regenerate_from_existing_course" and existing_course:
                # Use existing course structure but regenerate everything
                user_input["existingCourseData"] = existing_course
                return await self._generate_full_course(user_input, progress_callback)
            
            # Default: generate from scratch
            return await self._generate_full_course(user_input, progress_callback)
            
        except Exception as error:
            duration = time.time() - start_time
            log_generation_complete(user_id, duration, False)
            logger.error(f"Course generation failed: {error}", exc_info=True)
            raise
    
    async def _generate_full_course(self, user_input: Dict[str, Any], 
                                   progress_callback=None) -> Dict[str, Any]:
        """Generate complete course from scratch"""
        start_time = time.time()
        user_id = user_input.get("userId", "anonymous")
        
        course_data = {
            "course": {},
            "modules": [],
            "quiz": {},
            "metadata": {
                "generation_time": time.time(),
                "user_input": user_input
            }
        }

        # Whether to include audio in this course (allows no-audio courses)
        include_audio = user_input.get("includeAudio", True)
        
        # Step 1: Generate course outline
        await self._update_progress(progress_callback, 5, "Generating course outline...")
        outline = await asyncio.to_thread(
            self.gemini.generate_course_outline, user_input
        )
        
        course_data["course"] = {
            "title": outline.get("courseTitle", user_input.get("courseTitle", "Course")),
            "description": outline.get("courseDescription", ""),
            "overview": outline.get("courseOverview", ""),  # Course overview section
            "learningObjectives": outline.get("courseLearningObjectives", []),  # Course-level learning objectives
            "id": f"course-{int(time.time())}"
        }
        
        # Use all modules from outline
        modules_outline = outline.get("modules", [])
        
        # Get requested number of modules from user input
        requested_num_modules = user_input.get("numModules", 4)
        if not isinstance(requested_num_modules, int) or requested_num_modules < 1:
            requested_num_modules = 4
        
        # Validate we have at least some modules
        if not modules_outline or len(modules_outline) == 0:
            raise ValueError("Course outline generation failed - no modules were generated. Please try again.")
        
        # Validate module count matches requested (allow some flexibility - within 1 module)
        actual_num_modules = len(modules_outline)
        if abs(actual_num_modules - requested_num_modules) > 1:
            logger.warning(f"Generated {actual_num_modules} modules but requested {requested_num_modules}. Using generated modules.")
        elif actual_num_modules != requested_num_modules:
            logger.info(f"Generated {actual_num_modules} modules (requested {requested_num_modules}). Using generated modules.")
        
        # Log module count
        logger.info(f"Course outline generated with {actual_num_modules} modules (requested: {requested_num_modules})")
        
        # Step 2: Generate each module
        all_module_content = []
        total_modules = len(modules_outline)
        
        # Progress allocation:
        # - Outline: 5%
        # - Modules (content, knowledge check, flashcards, audio): 75% total (distributed across all modules)
        # - Quiz: 10%
        # - Validation: 5%
        # - Complete: 5%
        # Each module gets: 75% / total_modules
        progress_per_module = 75.0 / total_modules if total_modules > 0 else 75.0
        module_base_progress = 5  # Start after outline
        
        for idx, module_outline in enumerate(modules_outline):
            module_num = idx + 1
            module_start_progress = module_base_progress + (idx * progress_per_module)
            
            # Module content generation (40% of module progress)
            await self._update_progress(
                progress_callback, 
                int(module_start_progress), 
                f"Generating Module {module_num} content (this may take a few minutes)..."
            )
            
            # Generate module content - no restrictions on audio duration
            # Note: This may timeout and retry automatically - the system will handle retries
            module_content = await asyncio.to_thread(
                self.gemini.generate_module_content,
                module_num,
                module_outline["moduleTitle"],
                course_data["course"],
                user_input
            )
            
            all_module_content.append(module_content)
            
            # Store total modules count for navigation
            module_content['totalModules'] = len(modules_outline)
            
            # Generate knowledge check (55% of module progress)
            knowledge_check_progress = module_start_progress + (progress_per_module * 0.15)
            await self._update_progress(
                progress_callback,
                int(knowledge_check_progress),
                f"Generating knowledge check for Module {module_num}..."
            )
            
            knowledge_check = await asyncio.to_thread(
                self.gemini.generate_knowledge_check,
                module_content,
                module_outline["moduleTitle"]
            )
            
            # Generate flashcards PER SECTION (65% of module progress)
            # Store flashcards per section instead of per module
            section_flashcards = {}
            
            # Get sections from module content
            sections = module_content.get("sections", [])
            
            for section_idx, section in enumerate(sections):
                section_title = section.get("sectionTitle", f"Section {section_idx + 1}")
                
                flashcards_progress = module_start_progress + (progress_per_module * 0.25) + ((progress_per_module * 0.05) * (section_idx / len(sections)) if len(sections) > 0 else 0)
                await self._update_progress(
                    progress_callback,
                    int(flashcards_progress),
                    f"Generating flashcards for Module {module_num}, Section {section_idx + 1}/{len(sections)}..."
                )
                
                # Generate flashcards for this specific section
                section_flashcards_list = await asyncio.to_thread(
                    self.flashcard_gen.generate_flashcards,
                    section,  # Pass section instead of entire module
                    section_title  # Pass section title
                )
                
                # Store flashcards for this section
                if section_flashcards_list:
                    section_flashcards[section_idx] = section_flashcards_list
                    # Also store in section object for easy access
                    section["flashcards"] = section_flashcards_list
            
            # For backward compatibility, use first section's flashcards as module-level flashcards
            flashcards = section_flashcards.get(0, []) if section_flashcards else []
            
            # Image generation removed - users will upload images separately
            
            # Generate audio for each section (70-90% of module progress)
            # Note: sections variable already defined above for flashcard generation
            audio_options = user_input.get("audioOptions", {})
            include_audio = user_input.get("includeAudio", True)
            section_audio_data = []
            
            # Process each section
            if include_audio:
                for section_idx, section in enumerate(sections):
                    section_title = section.get("sectionTitle", f"Section {section_idx + 1}")
                    
                    # Update progress for each section
                    section_audio_progress = module_start_progress + (progress_per_module * 0.70) + ((progress_per_module * 0.20) * (section_idx / len(sections)) if len(sections) > 0 else 0)
                    await self._update_progress(
                        progress_callback,
                        int(section_audio_progress),
                        f"Generating audio for Module {module_num}, Section {section_idx + 1}/{len(sections)}..."
                    )
                    
                    # Generate audio for this section
                    section_audio_result = await asyncio.to_thread(
                        self.google_tts.generate_section_audio,
                        section,
                        section_title,
                        audio_options
                    )
                    
                    # Save section audio - handle both single and chunked audio
                    saved_section_audio_paths = []
                    
                    if section_audio_result.get("is_chunked") and section_audio_result.get("audio_chunks"):
                        # Save each chunk separately
                        for chunk_idx, chunk_data in enumerate(section_audio_result["audio_chunks"], 1):
                            chunk_filename = f"module_{module_num}_section_{section_idx + 1}_chunk_{chunk_idx}.mp3"
                            chunk_path = OUTPUT_DIR / "assets" / chunk_filename
                            chunk_path.parent.mkdir(parents=True, exist_ok=True)
                            
                            saved_chunk_path = await asyncio.to_thread(
                                self.google_tts.save_audio,
                                chunk_data["audio_data"],
                                chunk_path
                            )
                            if saved_chunk_path:
                                saved_section_audio_paths.append(str(saved_chunk_path))
                    elif section_audio_result.get("audio_data"):
                        # Single audio file for section
                        section_filename = f"module_{module_num}_section_{section_idx + 1}.mp3"
                        section_audio_path = OUTPUT_DIR / "assets" / section_filename
                        section_audio_path.parent.mkdir(parents=True, exist_ok=True)
                        
                        saved_section_path = await asyncio.to_thread(
                            self.google_tts.save_audio,
                            section_audio_result["audio_data"],
                            section_audio_path
                        )
                        if saved_section_path:
                            saved_section_audio_paths.append(str(saved_section_path))
                    
                    # Store section audio data (even if empty, for consistency)
                    section_audio_data.append({
                        "sectionIndex": section_idx,
                        "sectionTitle": section_title,
                        "audioPath": saved_section_audio_paths[0] if saved_section_audio_paths else None,
                        "audioPaths": saved_section_audio_paths if len(saved_section_audio_paths) > 1 else None,
                        "transcript": section_audio_result.get("text", ""),
                        "duration_seconds": section_audio_result.get("duration_seconds", 0)
                    })
                    
                    # Update section with audio paths
                    section["audioPath"] = saved_section_audio_paths[0] if saved_section_audio_paths else None
                    section["audioPaths"] = saved_section_audio_paths if len(saved_section_audio_paths) > 1 else None
                    section["transcript"] = section_audio_result.get("text", "")
            else:
                # Audio generation disabled - set placeholders
                for section_idx, section in enumerate(sections):
                    section_title = section.get("sectionTitle", f"Section {section_idx + 1}")
                    section_audio_data.append({
                        "sectionIndex": section_idx,
                        "sectionTitle": section_title,
                        "audioPath": None,
                        "audioPaths": None,
                        "transcript": "",
                        "duration_seconds": 0
                    })
                    section["audioPath"] = None
                    section["audioPaths"] = None
                    section["transcript"] = ""
            
            # For backward compatibility, use first section's audio as main audio
            main_audio_path = section_audio_data[0]["audioPath"] if section_audio_data else None
            saved_audio_paths = section_audio_data[0]["audioPaths"] if section_audio_data and section_audio_data[0].get("audioPaths") else ([main_audio_path] if main_audio_path else [])
            
            # Build module data
            module_data = {
                "moduleNumber": module_num,
                "moduleTitle": module_outline["moduleTitle"],
                "learningObjectives": module_outline.get("learningObjectives", []),
                "content": module_content,  # Contains sections with their own audio paths
                "knowledgeCheck": knowledge_check,
                "flashcards": flashcards,
                "imagePath": None,  # Images will be uploaded separately
                "audioPath": main_audio_path,  # Primary audio path (backward compatible - first section)
                "audioPaths": saved_audio_paths,  # List of all audio files (backward compatible)
                "sectionAudio": section_audio_data,  # Per-section audio data for new section-based playback
                "transcript": "\n\n".join([sa.get("transcript", "") for sa in section_audio_data if sa.get("transcript")]),
                "totalModules": len(modules_outline)
            }
            
            course_data["modules"].append(module_data)
        
        # Step 2.5: Generate Course Instructions audio (78% - after all modules are done)
        instructions_progress = 78
        await self._update_progress(
            progress_callback,
            instructions_progress,
            "Generating course instructions audio..."
        )
        
        # Generate instructions text (same as what's shown in the UI)
        total_modules = len(modules_outline)
        estimated_minutes = total_modules * 6
        course_title = course_data["course"]["title"]
        
        instructions_text = f"""Welcome to your {course_title}.

This course will take approximately {estimated_minutes} minutes to complete. You can pause at any time and return later - your progress will be saved.

At the end of each module, you'll see short knowledge checks. These are practice questions that you can retry as many times as needed. They do not count towards your final score.

At the end of the course, there is a final quiz. You have a maximum of 3 quiz attempts to pass with a score of 80% or higher. Your best score will be recorded. You won't need to retake the course until all three quiz attempts are consumed.

An auto-audio player is built into this course. Narration will begin automatically when each slide loads, guiding you through the content. If you need, you can pause, replay, or adjust the volume at any time.

If you experience technical issues, or if something doesn't work as expected, please reach out to your administrator or support team.

The goal of this training is to provide you with the knowledge and skills needed to succeed. Let's begin."""
        
        # Generate audio for instructions using the same audio options as modules
        audio_options = user_input.get("audioOptions", {})

        if include_audio:
            try:
                instructions_audio_result = await asyncio.to_thread(
                    self.google_tts.generate_audio,
                    instructions_text,
                    audio_options
                )

                # Save instructions audio file
                temp_dir = Path(OUTPUT_DIR) / "temp"
                temp_dir.mkdir(exist_ok=True)

                instructions_audio_filename = "instructions-audio.mp3"
                instructions_audio_path = temp_dir / instructions_audio_filename

                # Handle both single and chunked audio
                if instructions_audio_result.get("is_chunked") and instructions_audio_result.get("audio_chunks"):
                    # For chunked audio, use the first chunk (or combine them)
                    # For simplicity, we'll use the first chunk
                    audio_data = instructions_audio_result["audio_chunks"][0]["audio_data"]
                    with open(instructions_audio_path, "wb") as f:
                        f.write(audio_data)
                else:
                    # Single audio file
                    audio_data = instructions_audio_result.get("audio_data")
                    if audio_data:
                        with open(instructions_audio_path, "wb") as f:
                            f.write(audio_data)

                # Store instructions audio path in course data
                course_data["instructions"] = {
                    "audioPath": str(instructions_audio_path),
                    "text": instructions_text
                }

                logger.info(f"Generated instructions audio: {instructions_audio_path}")

            except Exception as e:
                logger.warning(f"Failed to generate instructions audio: {e}. Course will continue without instructions audio.")
                # Don't fail the entire course generation if instructions audio fails
                course_data["instructions"] = {
                    "audioPath": None,
                    "text": instructions_text
                }
        else:
            # Audio excluded - do not generate instructions audio
            instructions_audio_path = None
            course_data["instructions"] = {
                "audioPath": None,
                "text": instructions_text
            }
            logger.info("Audio generation disabled for this course; skipped instructions audio.")
        
        # Step 3: Generate or scramble final quiz (80% - after all modules are done)
        quiz_progress = 80
        existing_course = user_input.get("existingCourseData")
        existing_quiz = None
        
        # Check if existing course has a quiz
        if existing_course and isinstance(existing_course, dict):
            existing_quiz = existing_course.get("quiz")
            if existing_quiz and isinstance(existing_quiz, dict):
                questions = existing_quiz.get("questions", [])
                if questions and len(questions) > 0:
                    # Quiz exists - scramble it with new questions
                    await self._update_progress(progress_callback, quiz_progress, "Scrambling quiz with new questions...")
                    quiz = await asyncio.to_thread(
                        self.gemini.scramble_quiz,
                        existing_quiz,
                        all_module_content,
                        course_data["course"]["title"]
                    )
                else:
                    # Quiz structure exists but no questions - create new one
                    await self._update_progress(progress_callback, quiz_progress, "Generating final quiz...")
                    quiz = await asyncio.to_thread(
                        self.gemini.generate_quiz,
                        all_module_content,
                        course_data["course"]["title"]
                    )
            else:
                # No quiz - create new one
                await self._update_progress(progress_callback, quiz_progress, "Generating final quiz...")
                quiz = await asyncio.to_thread(
                    self.gemini.generate_quiz,
                    all_module_content,
                    course_data["course"]["title"]
                )
        else:
            # No existing course - create new quiz
            await self._update_progress(progress_callback, quiz_progress, "Generating final quiz...")
            quiz = await asyncio.to_thread(
                self.gemini.generate_quiz,
                all_module_content,
                course_data["course"]["title"]
            )
        
        course_data["quiz"] = quiz
        
        # QA Validation (85%)
        await self._update_progress(progress_callback, 85, "Validating course content...")
        is_valid, issues = await asyncio.to_thread(
            qa_validator.validate_course_content,
            course_data
        )
        
        if not is_valid:
            logger.warning(f"QA validation found issues: {issues}")
            course_data["metadata"]["qa_issues"] = issues
            course_data["metadata"]["qa_validated"] = False
        else:
            course_data["metadata"]["qa_validated"] = True
            course_data["metadata"]["qa_issues"] = []
        
        # Complete
        duration = time.time() - start_time
        log_generation_complete(user_id, duration, True)
        
        await self._update_progress(progress_callback, 100, "Course generation complete!")
        
        course_data["metadata"]["generation_duration"] = duration
        
        return course_data
    
    async def _edit_course(self, existing_course: Dict[str, Any], 
                          user_input: Dict[str, Any], 
                          edit_options: List[str],
                          progress_callback=None) -> Dict[str, Any]:
        """Edit specific parts of an existing course"""
        start_time = time.time()
        user_id = user_input.get("userId", "anonymous")
        edit_details = user_input.get("editDetails", {})
        
        # Start with existing course data
        course_data = existing_course.copy()
        course_data["metadata"] = course_data.get("metadata", {})
        course_data["metadata"]["edit_time"] = time.time()
        course_data["metadata"]["edit_options"] = edit_options
        course_data["metadata"]["edit_details"] = edit_details
        
        # If no options selected, regenerate everything
        if not edit_options:
            edit_options = [
                "Course Outline", "Module Content", "Module Images", 
                "Module Audio", "Knowledge Checks", "Flashcards", "Final Quiz"
            ]
        
        logger.info(f"Editing course with options: {edit_options}")
        
        # Regenerate course outline if requested
        if "Course Outline" in edit_options:
            await self._update_progress(progress_callback, 5, "Regenerating course outline...")
            outline = await asyncio.to_thread(
                self.gemini.generate_course_outline, user_input
            )
            course_data["course"] = {
                "title": outline.get("courseTitle", course_data["course"].get("title", "")),
                "description": outline.get("courseDescription", course_data["course"].get("description", "")),
                "id": course_data["course"].get("id", f"course-{int(time.time())}")
            }
        
        # Regenerate modules
        modules_to_regenerate = []
        if "Module Content" in edit_options or "Module Images" in edit_options or \
           "Module Audio" in edit_options or "Knowledge Checks" in edit_options or \
           "Flashcards" in edit_options:
            modules_to_regenerate = list(range(len(course_data.get("modules", []))))
        
        all_module_content = []
        for idx, module in enumerate(course_data.get("modules", [])):
            module_num = idx + 1
            progress = 10 + (idx * 40)
            
            # Regenerate module content if requested
            if "Module Content" in edit_options:
                await self._update_progress(
                    progress_callback, 
                    progress, 
                    f"Regenerating Module {module_num} content..."
                )
                module_content = await asyncio.to_thread(
                    self.gemini.generate_module_content,
                    module_num,
                    module.get("moduleTitle", f"Module {module_num}"),
                    course_data["course"],
                    user_input
                )
                module["content"] = module_content
                all_module_content.append(module_content)
            else:
                all_module_content.append(module.get("content", {}))
            
            # Regenerate knowledge check if requested
            if "Knowledge Checks" in edit_options:
                await self._update_progress(
                    progress_callback,
                    progress + 10,
                    f"Regenerating knowledge check for Module {module_num}..."
                )
                knowledge_check = await asyncio.to_thread(
                    self.gemini.generate_knowledge_check,
                    module.get("content", {}),
                    module.get("moduleTitle", f"Module {module_num}")
                )
                module["knowledgeCheck"] = knowledge_check
            
            # Regenerate flashcards if requested
            if "Flashcards" in edit_options:
                await self._update_progress(
                    progress_callback,
                    progress + 12,
                    f"Regenerating flashcards for Module {module_num}..."
                )
                flashcards = await asyncio.to_thread(
                    self.flashcard_gen.generate_flashcards,
                    module.get("content", {}),
                    module.get("moduleTitle", f"Module {module_num}")
                )
                module["flashcards"] = flashcards
            
            # Regenerate image if requested
            if "Module Images" in edit_options:
                edit_details = user_input.get("editDetails", {})
                uploaded_image_paths = edit_details.get("module_images_uploaded_paths", [])
                image_source = edit_details.get("module_images_source", "Generate new image with AI")
                selected_modules = edit_details.get("module_images_modules", [])
                
                # Check if this module is in the selected modules list
                module_choice_str = f"Module {module_num}: {module.get('moduleTitle', 'Untitled')}"
                # If no modules specified, assume all modules are selected
                is_module_selected = (module_choice_str in selected_modules) if selected_modules else True
                
                # Use uploaded image if available and module is selected
                image_path = None
                if is_module_selected:
                    if image_source == "Upload my own image file" and uploaded_image_paths:
                        # Find which uploaded image to use (match by index in selected modules)
                        if selected_modules:
                            try:
                                module_index = selected_modules.index(module_choice_str)
                                if module_index < len(uploaded_image_paths):
                                    uploaded_img_path = Path(uploaded_image_paths[module_index])
                                    
                                    # Copy uploaded image to assets folder
                                    image_filename = f"module_{module_num}_image{uploaded_img_path.suffix}"
                                    image_path = OUTPUT_DIR / "assets" / image_filename
                                    image_path.parent.mkdir(parents=True, exist_ok=True)
                                    
                                    import shutil
                                    if uploaded_img_path.exists():
                                        shutil.copy2(uploaded_img_path, image_path)
                                        logger.info(f"Copied uploaded image for Module {module_num}: {uploaded_img_path} -> {image_path}")
                                        await self._update_progress(
                                            progress_callback,
                                            progress + 15,
                                            f"Using uploaded image for Module {module_num}..."
                                        )
                                    else:
                                        logger.warning(f"Uploaded image not found: {uploaded_img_path}")
                            except (ValueError, IndexError) as e:
                                logger.warning(f"Could not match uploaded image to module {module_num}: {e}")
                        else:
                            # No specific modules selected, use first uploaded image for first module
                            if idx == 0 and uploaded_image_paths:
                                uploaded_img_path = Path(uploaded_image_paths[0])
                                image_filename = f"module_{module_num}_image{uploaded_img_path.suffix}"
                                image_path = OUTPUT_DIR / "assets" / image_filename
                                image_path.parent.mkdir(parents=True, exist_ok=True)
                                import shutil
                                if uploaded_img_path.exists():
                                    shutil.copy2(uploaded_img_path, image_path)
                                    logger.info(f"Copied uploaded image for Module {module_num}: {uploaded_img_path} -> {image_path}")
                                    await self._update_progress(
                                        progress_callback,
                                        progress + 15,
                                        f"Using uploaded image for Module {module_num}..."
                                    )
                
                # Generate new image if no uploaded image was used (only if module is selected)
                if not image_path and is_module_selected:
                    # Get edit instructions for image generation
                    image_edit_instructions = edit_details.get("module_images", "")
                    
                    await self._update_progress(
                        progress_callback,
                        progress + 15,
                        f"Generating new image for Module {module_num}..."
                    )
                    image_result = await asyncio.to_thread(
                        self.gamma.generate_module_image,
                        module.get("moduleTitle", f"Module {module_num}"),
                        module.get("content", {}),
                        course_data["course"],
                        image_edit_instructions  # Pass edit instructions if provided
                    )
                    
                    # Save generated image
                    if image_result.get("image_url"):
                        image_filename = f"module_{module_num}_image.png"
                        image_path = OUTPUT_DIR / "assets" / image_filename
                        image_path.parent.mkdir(parents=True, exist_ok=True)
                        saved_path = await asyncio.to_thread(
                            self.gamma.download_image,
                            image_result["image_url"],
                            image_path
                        )
                        if saved_path:
                            image_path = saved_path
                    elif image_result.get("image_data"):
                        image_filename = f"module_{module_num}_image.png"
                        image_path = OUTPUT_DIR / "assets" / image_filename
                        image_path.parent.mkdir(parents=True, exist_ok=True)
                        saved_path = await asyncio.to_thread(
                            self.gamma.save_image_from_base64,
                            image_result["image_data"],
                            image_path
                        )
                        if saved_path:
                            image_path = saved_path
                
                if image_path:
                    module["imagePath"] = str(image_path)
            
            # Regenerate audio if requested
            if "Module Audio" in edit_options:
                await self._update_progress(
                    progress_callback,
                    progress + 25,
                    f"Regenerating audio for Module {module_num}..."
                )
                audio_options = user_input.get("audioOptions", {})
                audio_result = await asyncio.to_thread(
                    self.google_tts.generate_module_audio,
                    module.get("content", {}),
                    audio_options
                )
                
                # Save audio
                audio_filename = f"module_{module_num}_audio.mp3"
                audio_path = OUTPUT_DIR / "assets" / audio_filename
                audio_path.parent.mkdir(parents=True, exist_ok=True)
                saved_audio_path = await asyncio.to_thread(
                    self.google_tts.save_audio,
                    audio_result["audio_data"],
                    audio_path
                )
                
                if saved_audio_path:
                    module["audioPath"] = str(saved_audio_path)
                    module["transcript"] = audio_result.get("text", "")
        
        # Regenerate quiz if requested
        if "Final Quiz" in edit_options:
            await self._update_progress(progress_callback, 90, "Regenerating final quiz...")
            quiz = await asyncio.to_thread(
                self.gemini.generate_quiz,
                all_module_content,
                course_data["course"]["title"]
            )
            course_data["quiz"] = quiz
        
        # QA Validation
        await self._update_progress(progress_callback, 95, "Validating course content...")
        is_valid, issues = await asyncio.to_thread(
            qa_validator.validate_course_content,
            course_data
        )
        
        if not is_valid:
            logger.warning(f"QA validation found issues: {issues}")
            course_data["metadata"]["qa_issues"] = issues
            course_data["metadata"]["qa_validated"] = False
        else:
            course_data["metadata"]["qa_validated"] = True
            course_data["metadata"]["qa_issues"] = []
        
        duration = time.time() - start_time
        log_generation_complete(user_id, duration, True)
        
        await self._update_progress(progress_callback, 100, "Course editing complete!")
        
        course_data["metadata"]["generation_duration"] = duration
        
        return course_data
    
    def _extract_key_topics(self, module_content: Dict) -> List[str]:
        """Extract key topics and concepts from module content to preserve during regeneration"""
        topics = []
        
        if isinstance(module_content, dict):
            # Extract section titles
            if "sections" in module_content:
                for section in module_content.get("sections", []):
                    if "sectionTitle" in section:
                        topics.append(section["sectionTitle"])
                    
                    # Extract concept titles
                    if "concepts" in section:
                        for concept in section.get("concepts", []):
                            if "conceptTitle" in concept:
                                topics.append(concept["conceptTitle"])
            
            # Extract module title
            if "moduleTitle" in module_content:
                topics.insert(0, module_content["moduleTitle"])
        
        # Return unique topics, limit to most important ones
        unique_topics = list(dict.fromkeys(topics))[:10]  # Keep top 10 topics
        logger.info(f"Extracted {len(unique_topics)} key topics to preserve: {unique_topics[:5]}...")
        return unique_topics
    
    async def _update_progress(self, callback, progress: int, message: str):
        """Update progress if callback provided"""
        # Ensure progress is between 0 and 100
        clamped_progress = max(0, min(100, progress))
        
        if callback:
            try:
                await callback(clamped_progress, message)
            except Exception as e:
                logger.warning(f"Progress callback failed: {e}")
        
        log_generation_progress("user", message, clamped_progress)
    
    def generate_course_outline_only(self, user_input: Dict[str, Any]) -> Dict[str, Any]:
        """Generate only the course outline"""
        return self.gemini.generate_course_outline(user_input)
    
    def generate_quiz_only(self, module_contents: List[Dict], course_title: str) -> Dict[str, Any]:
        """Generate only the quiz"""
        return self.gemini.generate_quiz(module_contents, course_title)

