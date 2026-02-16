import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Any, List
from utils.logger import logger, log_activity
import shutil
import os
import hashlib
import re

class xAPIGenerator:
    """Generate xAPI (TinCan) compliant LMS package"""
    
    def generate_package(self, course_data: Dict[str, Any], output_path: str) -> str:
        """Generate complete xAPI package"""
        log_activity("xAPI package generation started", {"output_path": output_path})
        
        try:
            output_dir = Path(output_path)
            output_dir.mkdir(parents=True, exist_ok=True)
            assets_dir = output_dir / "assets"
            assets_dir.mkdir(exist_ok=True)
            
            # Generate all files
            self._generate_index_html(course_data, output_dir)
            self._generate_tincan_xml(course_data, output_dir)
            self._generate_course_json(course_data, output_dir)
            self._copy_assets(course_data, assets_dir)
            
            log_activity("xAPI package generation completed", {"output_path": output_path})
            return str(output_dir)
        except Exception as e:
            logger.error(f"Failed to generate xAPI package: {e}", exc_info=True)
            raise
    
    def _generate_index_html(self, course_data: Dict, output_dir: Path):
        """Generate index.html file"""
        html_content = self._build_html_content(course_data)
        html_path = output_dir / "index.html"
        html_path.write_text(html_content, encoding='utf-8')
        log_activity("index.html generated", {"path": str(html_path)})
    
    def _generate_tincan_xml(self, course_data: Dict, output_dir: Path):
        """Generate tincan.xml file matching RISE 365 format"""
        course_id = course_data['course'].get('id', 'course-1')
        course_title = course_data['course'].get('title', 'Course')
        course_description = course_data['course'].get('description', '')
        
        # Generate a unique course ID (similar to RISE format)
        course_hash = hashlib.sha256(f"{course_id}{course_title}".encode()).hexdigest()[:32]
        base_course_id = f"http://{course_hash}_rise"
        
        # Create root element with proper namespaces
        root = ET.Element('tincan')
        root.set('xmlns', 'http://projecttincan.com/tincan.xsd')
        root.set('xmlns:xsi', 'http://www.w3.org/2001/XMLSchema-instance')
        root.set('xmlns:xsd', 'http://www.w3.org/2001/XMLSchema')
        
        activities = ET.SubElement(root, 'activities')
        
        # Main course activity
        course_activity = ET.SubElement(activities, 'activity', 
                                       id=base_course_id,
                                       type='http://adlnet.gov/expapi/activities/course')
        
        # Course name (using lang attribute, not langstring)
        name_elem = ET.SubElement(course_activity, 'name', lang='en-US')
        name_elem.text = course_title
        
        # Course description (using lang attribute with HTML content)
        desc_elem = ET.SubElement(course_activity, 'description', lang='en-US')
        # Format description - ElementTree handles escaping automatically
        # If description contains HTML, use it directly; otherwise wrap in paragraph
        if '<' in course_description and '>' in course_description:
            # Description already contains HTML
            desc_elem.text = course_description
        else:
            # Wrap plain text in paragraph tag (ElementTree will escape special chars)
            import html
            desc_elem.text = f'<p>{html.escape(course_description)}</p>'
        
        # Launch configuration - use index.html for our package structure
        # LMS will handle the actual launch path
        launch_elem = ET.SubElement(course_activity, 'launch', lang='en-US')
        launch_elem.text = 'index.html'
        
        # Add module activities
        modules = course_data.get('modules', [])
        for idx, module in enumerate(modules, 1):
            module_title = module.get('moduleTitle', f'Module {idx}')
            module_content = module.get('content', {})
            
            # Generate module ID (similar to RISE format)
            module_hash = hashlib.sha256(f"{base_course_id}/{module_title}".encode()).hexdigest()[:32]
            module_activity_id = f"{base_course_id}/{module_hash}"
            
            module_activity = ET.SubElement(activities, 'activity',
                                          id=module_activity_id,
                                          type='http://adlnet.gov/expapi/activities/module')
            
            module_name = ET.SubElement(module_activity, 'name', lang='en-US')
            module_name.text = f"{module_title}/blocks"
            
            module_desc = ET.SubElement(module_activity, 'description', lang='en-US')
            module_desc.text = ''  # Empty description for modules
        
        # Add quiz activity if quiz exists
        quiz = course_data.get('quiz', {})
        if quiz and quiz.get('questions'):
            quiz_hash = hashlib.sha256(f"{base_course_id}/Quiz".encode()).hexdigest()[:32]
            quiz_activity_id = f"{base_course_id}/{quiz_hash}"
            
            quiz_activity = ET.SubElement(activities, 'activity',
                                        id=quiz_activity_id,
                                        type='http://adlnet.gov/expapi/activities/module')
            
            quiz_name = ET.SubElement(quiz_activity, 'name', lang='en-US')
            quiz_name.text = 'Quiz/quiz'
            
            quiz_desc = ET.SubElement(quiz_activity, 'description', lang='en-US')
            quiz_description_text = f'<h2>{course_title}</h2>This quiz is designed to assess your understanding of the key concepts covered in this course. It will include multiple-choice questions covering the main topics you have learned.'
            if quiz.get('attempts', 3) > 1:
                quiz_description_text += f'<strong>Note:</strong> You have a total of {quiz.get("attempts", 3)} attempts to score 80% or higher. Your best score will be recorded.'
            quiz_desc.text = quiz_description_text
            
            # Add quiz question activities
            questions = quiz.get('questions', [])
            for q_idx, question in enumerate(questions):
                question_text = question.get('question', '')
                question_hash = hashlib.sha256(f"{quiz_activity_id}/{question_text}".encode()).hexdigest()[:32]
                question_id = f"{quiz_activity_id}/{question_hash}"
                
                question_activity = ET.SubElement(activities, 'activity',
                                                id=question_id,
                                                type='http://adlnet.gov/expapi/activities/cmi.interaction')
                
                q_name = ET.SubElement(question_activity, 'name', lang='en-US')
                q_name.text = question_text
                
                q_desc = ET.SubElement(question_activity, 'description', lang='en-US')
                q_desc.text = ''
                
                # Interaction type
                interaction_type = ET.SubElement(question_activity, 'interactionType')
                interaction_type.text = 'choice'
                
                # Correct response
                correct_response_patterns = ET.SubElement(question_activity, 'correctResponsePatterns')
                correct_answer = question.get('correctAnswer', '')
                # Generate choice ID for correct answer
                correct_choice_id = self._generate_choice_id(question_text, correct_answer, q_idx)
                correct_pattern = ET.SubElement(correct_response_patterns, 'correctResponsePattern')
                correct_pattern.text = correct_choice_id
                
                # Choices
                choices = ET.SubElement(question_activity, 'choices')
                options = question.get('options', {})
                
                # Determine correct answer key
                correct_key = None
                for key, value in options.items():
                    if value == correct_answer:
                        correct_key = key
                        break
                
                # If no match found, use the correctAnswer value directly
                if correct_key is None:
                    correct_key = correct_answer
                
                # Add all choices
                for option_key, option_value in options.items():
                    choice_id = self._generate_choice_id(question_text, option_value, q_idx, option_key)
                    component = ET.SubElement(choices, 'component')
                    comp_id = ET.SubElement(component, 'id')
                    comp_id.text = choice_id
                    comp_desc = ET.SubElement(component, 'description', lang='en-US')
                    comp_desc.text = option_value
        
        # Write XML with proper formatting
        self._indent_xml(root)
        tree = ET.ElementTree(root)
        xml_path = output_dir / "tincan.xml"
        
        # Write with XML declaration and proper encoding
        tree.write(xml_path, encoding='utf-8', xml_declaration=True)
        log_activity("tincan.xml generated", {"path": str(xml_path)})
    
    def _generate_choice_id(self, question_text: str, choice_text: str, question_index: int, choice_key: str = None) -> str:
        """Generate a unique choice ID similar to RISE format"""
        # Create a deterministic hash-based ID
        if choice_key:
            hash_input = f"{question_text}{choice_key}{choice_text}{question_index}"
        else:
            hash_input = f"{question_text}{choice_text}{question_index}"
        
        hash_value = hashlib.sha256(hash_input.encode()).hexdigest()[:32]
        return f"choice_{hash_value}"
    
    def _indent_xml(self, elem, level=0):
        """Add indentation to XML for better readability"""
        i = "\n" + level * "  "
        if len(elem):
            if not elem.text or not elem.text.strip():
                elem.text = i + "  "
            if not elem.tail or not elem.tail.strip():
                elem.tail = i
            for child in elem:
                self._indent_xml(child, level + 1)
            if not child.tail or not child.tail.strip():
                child.tail = i
        else:
            if level and (not elem.tail or not elem.tail.strip()):
                elem.tail = i
    
    def _generate_course_json(self, course_data: Dict, output_dir: Path):
        """Generate course.json manifest"""
        json_path = output_dir / "course.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(course_data, f, indent=2, ensure_ascii=False)
        log_activity("course.json generated", {"path": str(json_path)})
    
    def _copy_assets(self, course_data: Dict, assets_dir: Path):
        """Copy assets (images, audio) to assets folder"""
        # Track copied files to avoid duplicates
        copied_files = set()
        
        # Copy images and audio from modules
        for module in course_data.get('modules', []):
            module_num = module.get('moduleNumber', 'unknown')
            
            # Copy image with error handling
            if module.get('imagePath'):
                src = Path(module['imagePath'])
                if src.exists() and src.name not in copied_files:
                    try:
                        dst = assets_dir / src.name
                        shutil.copy2(src, dst)
                        copied_files.add(src.name)
                        logger.info(f"Copied image for module {module_num}: {src} -> {dst}")
                    except Exception as e:
                        logger.error(f"Failed to copy image for module {module_num}: {e}")
                elif not src.exists():
                    logger.warning(f"Image file not found for module {module_num}: {src}")
            
            # Copy module-level audio with error handling - support both single file and multiple chunks
            audio_paths = module.get('audioPaths')
            if audio_paths and len(audio_paths) > 0:
                # Copy all audio chunks
                for audio_path in audio_paths:
                    if audio_path:
                        src = Path(audio_path)
                        if src.exists() and src.name not in copied_files:
                            try:
                                dst = assets_dir / src.name
                                shutil.copy2(src, dst)
                                copied_files.add(src.name)
                                logger.info(f"Copied audio chunk for module {module_num}: {src} -> {dst}")
                            except Exception as e:
                                logger.error(f"Failed to copy audio chunk for module {module_num}: {e}")
                        elif not src.exists():
                            logger.warning(f"Audio chunk file not found for module {module_num}: {src}")
            elif module.get('audioPath'):
                # Single audio file (backward compatible)
                src = Path(module['audioPath'])
                if src.exists() and src.name not in copied_files:
                    try:
                        dst = assets_dir / src.name
                        shutil.copy2(src, dst)
                        copied_files.add(src.name)
                        logger.info(f"Copied audio for module {module_num}: {src} -> {dst}")
                    except Exception as e:
                        logger.error(f"Failed to copy audio for module {module_num}: {e}")
                elif not src.exists():
                    logger.warning(f"Audio file not found for module {module_num}: {src}")
            
            # Copy section-level audio files (current implementation uses sections)
            content_data = module.get('content', {})
            if isinstance(content_data, dict):
                sections = content_data.get('sections', [])
                for section_idx, section in enumerate(sections, 1):
                    section_num = section_idx
                    # Check for section audio paths (can be single or multiple chunks)
                    section_audio_paths = section.get('audioPaths', [])
                    if section_audio_paths and len(section_audio_paths) > 0:
                        # Multiple audio chunks for this section
                        for audio_path in section_audio_paths:
                            if audio_path:
                                src = Path(audio_path)
                                if src.exists() and src.name not in copied_files:
                                    try:
                                        dst = assets_dir / src.name
                                        shutil.copy2(src, dst)
                                        copied_files.add(src.name)
                                        logger.info(f"Copied section audio chunk for module {module_num}, section {section_num}: {src} -> {dst}")
                                    except Exception as e:
                                        logger.error(f"Failed to copy section audio chunk for module {module_num}, section {section_num}: {e}")
                                elif not src.exists():
                                    logger.warning(f"Section audio chunk file not found for module {module_num}, section {section_num}: {src}")
                    elif section.get('audioPath'):
                        # Single audio file for this section
                        src = Path(section['audioPath'])
                        if src.exists() and src.name not in copied_files:
                            try:
                                dst = assets_dir / src.name
                                shutil.copy2(src, dst)
                                copied_files.add(src.name)
                                logger.info(f"Copied section audio for module {module_num}, section {section_num}: {src} -> {dst}")
                            except Exception as e:
                                logger.error(f"Failed to copy section audio for module {module_num}, section {section_num}: {e}")
                        elif not src.exists():
                            logger.warning(f"Section audio file not found for module {module_num}, section {section_num}: {src}")
        
        # Copy instructions audio if it exists
        instructions = course_data.get('instructions', {})
        if instructions and instructions.get('audioPath'):
            src = Path(instructions['audioPath'])
            if src.exists():
                try:
                    dst = assets_dir / "instructions-audio.mp3"
                    shutil.copy2(src, dst)
                    logger.info(f"Copied instructions audio: {src} -> {dst}")
                except Exception as e:
                    logger.error(f"Failed to copy instructions audio: {e}")
            else:
                logger.warning(f"Instructions audio file not found: {src}")
        
        # Generate CSS and JS files
        self._generate_assets_files(assets_dir)
    
    def _generate_assets_files(self, assets_dir: Path):
        """Generate CSS and JavaScript files"""
        css_content = self._get_css_content()
        js_content = self._get_js_content()
        xapi_wrapper_content = self._get_xapi_wrapper_content()
        
        (assets_dir / "styles.css").write_text(css_content, encoding='utf-8')
        (assets_dir / "script.js").write_text(js_content, encoding='utf-8')
        (assets_dir / "xapiwrapper.min.js").write_text(xapi_wrapper_content, encoding='utf-8')
    
    def _build_html_content(self, course_data: Dict) -> str:
        """Build complete HTML content"""
        course = course_data['course']
        modules = course_data.get('modules', [])
        quiz = course_data.get('quiz', {})
        total_modules = len(modules)  # Get total modules count
        
        html_parts = [self._get_html_header(course['title'])]
        
        # Home/intro screen (shown initially)
        html_parts.append(self._get_home_screen(course, modules))
        
        # Course Instructions section (shown after START COURSE is clicked)
        html_parts.append(self._get_course_instructions_section(course, modules))
        
        # Sidebar (hidden initially, shown when course starts)
        html_parts.append(self._get_sidebar(modules, course))
        html_parts.append('</aside>')  # Close sidebar
        
        # Main content area (hidden initially)
        html_parts.append('<main class="main-content" id="mainContent" style="display: none;">')  # Open main content area
        
        # Course outline section removed - now part of home screen
        
        for module in modules:
            # Pass total_modules to each module section
            html_parts.append(self._get_module_section(module, total_modules))
        
        html_parts.append(self._get_quiz_section(quiz))
        html_parts.append(self._get_completion_section())
        html_parts.append('</main>')  # Close main content
        html_parts.append('</div>')  # Close course-layout
        html_parts.append(self._get_html_footer(course_data))
        
        return '\n'.join(html_parts)
    
    def _get_html_header(self, course_title: str) -> str:
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{self._escape_html(course_title)}</title>
    <link rel="stylesheet" href="assets/styles.css">
    <link href="https://fonts.googleapis.com/css2?family=Roboto:wght@300;400;500;700&display=swap" rel="stylesheet">
    <!-- xAPI Wrapper -->
    <script src="assets/xapiwrapper.min.js"></script>
    <script>
    // CRITICAL: Normalize actor from SCORM Cloud URL params
    // SCORM Cloud sends non-standard field names that the LRS rejects:
    //   accountServiceHomePage -> homePage
    //   accountName -> name
    // Also arrays need to be converted to single values
    (function() {{
        if (typeof ADL !== 'undefined' && ADL.XAPIWrapper && ADL.XAPIWrapper.lrs && ADL.XAPIWrapper.lrs.actor) {{
            try {{
                var actor = JSON.parse(ADL.XAPIWrapper.lrs.actor);
                // Convert arrays to single values
                if (Array.isArray(actor.name)) actor.name = actor.name[0] || "";
                if (Array.isArray(actor.account)) actor.account = actor.account[0] || {{}};
                if (Array.isArray(actor.mbox)) actor.mbox = actor.mbox[0] || "";
                if (Array.isArray(actor.mbox_sha1sum)) actor.mbox_sha1sum = actor.mbox_sha1sum[0] || "";
                if (Array.isArray(actor.openid)) actor.openid = actor.openid[0] || "";
                // Rename SCORM Cloud non-standard account fields to xAPI standard
                if (actor.account && typeof actor.account === 'object') {{
                    if (actor.account.accountServiceHomePage && !actor.account.homePage) {{
                        actor.account.homePage = actor.account.accountServiceHomePage;
                        delete actor.account.accountServiceHomePage;
                    }}
                    if (actor.account.accountName && !actor.account.name) {{
                        actor.account.name = actor.account.accountName;
                        delete actor.account.accountName;
                    }}
                }}
                ADL.XAPIWrapper.lrs.actor = JSON.stringify(actor);
                console.log("Actor normalized for ADL wrapper:", JSON.stringify(actor));
            }} catch(e) {{
                console.warn("Failed to normalize actor:", e);
            }}
        }}
    }})();
    </script>
</head>
<body>
    <div class="course-container">
    <div class="course-layout">"""
    
    def _get_home_screen(self, course: Dict, modules: list) -> str:
        """Generate home/intro screen matching reference design"""
        course_title = self._escape_html(course.get('title', 'Course'))
        course_description = self._escape_html(course.get('description', ''))
        course_overview = self._escape_html(course.get('overview', ''))
        learning_objectives = course.get('learningObjectives', [])
        
        # Build learning objectives list
        objectives_html = ""
        if learning_objectives:
            objectives_html = '<ul class="learning-objectives-list">'
            for obj in learning_objectives:
                objectives_html += f'<li>{self._escape_html(obj)}</li>'
            objectives_html += '</ul>'
        
        # Use background image style - single full-width header with overlay
        background_image_style = ""
        if modules and modules[0].get('imagePath'):
            image_path_obj = Path(modules[0]['imagePath'])
            image_name = image_path_obj.name
            background_image_style = f'background-image: url("assets/{image_name}");'
        
        return f'''
        <section class="home-screen" id="homeScreen">
            <div class="home-top-section" style="{background_image_style}">
                <div class="home-header-overlay">
                    <h1 class="home-course-title">{course_title}</h1>
                    <button class="btn-start-course" onclick="startCourse()">START COURSE</button>
                </div>
            </div>
            <div class="home-content-section">
                <h2 class="home-content-heading">Purpose of this Training</h2>
                <p class="home-content-description">{course_description}</p>
                {f'<p class="home-content-overview">{course_overview}</p>' if course_overview else ''}
                {f'<div class="home-learning-objectives"><p class="objectives-intro">By completing this course, learners will be able to:</p>{objectives_html}</div>' if learning_objectives else ''}
            </div>
        </section>'''
    
    def _get_course_instructions_section(self, course: Dict, modules: list) -> str:
        """Generate Course Instructions page with audio and locked navigation"""
        course_title = self._escape_html(course.get('title', 'Course'))
        total_modules = len(modules)
        
        # Calculate estimated course duration (assuming ~5-7 minutes per module)
        estimated_minutes = total_modules * 6
        
        # Generate instructions text - generic for any course
        instructions_text = f"""Welcome to your {course_title}.

This course will take approximately {estimated_minutes} minutes to complete. You can pause at any time and return later - your progress will be saved.

At the end of each module, you'll see short knowledge checks. These are practice questions that you can retry as many times as needed. They do not count towards your final score.

At the end of the course, there is a final quiz. You have a maximum of 3 quiz attempts to pass with a score of 80% or higher. Your best score will be recorded. You won't need to retake the course until all three quiz attempts are consumed.

An auto-audio player is built into this course. Narration will begin automatically when each slide loads, guiding you through the content. If you need, you can pause, replay, or adjust the volume at any time.

If you experience technical issues, or if something doesn't work as expected, please reach out to your administrator or support team.

The goal of this training is to provide you with the knowledge and skills needed to succeed. Let's begin."""
        
        # Escape HTML in instructions
        instructions_html = self._escape_html(instructions_text).replace('\n\n', '</p><p>').replace('\n', '<br>')
        instructions_html = f'<p>{instructions_html}</p>'
        
        # Check if instructions audio exists (will be generated separately)
        audio_source = 'assets/instructions-audio.mp3'
        
        return f'''
        <section class="course-instructions-section" id="courseInstructionsSection" style="display: none;">
            <div class="instructions-header">
                <div class="instructions-header-content">
                    <div class="instructions-lesson-number">Lesson 1 of {total_modules + 1}</div>
                    <h1 class="instructions-title">Course Instructions</h1>
                    <div class="instructions-header-line"></div>
                </div>
            </div>
            <div class="instructions-content">
                {instructions_html}
            </div>
            <div class="instructions-audio-player">
                <audio id="instructions-audio" controls>
                    <source src="{audio_source}" type="audio/mpeg">
                    Your browser does not support the audio element.
                </audio>
                <script>
                    (function() {{
                        const audio = document.getElementById('instructions-audio');
                        let lastValidTime = 0;
                        let audioCompleted = false;
                        let isUserSeeking = false;
                        
                        // Prevent seeking forward or backward
                        audio.addEventListener('timeupdate', function() {{
                            // Allow restart only if audio has completed
                            if (audioCompleted && audio.currentTime === 0) {{
                                audioCompleted = false;
                                lastValidTime = 0;
                                return;
                            }}
                            
                            // Only check if user is not seeking (to allow normal playback)
                            if (!isUserSeeking) {{
                                // Allow natural forward progress
                                if (audio.currentTime >= lastValidTime) {{
                                    lastValidTime = audio.currentTime;
                                }} else {{
                                    // Backward movement detected (user tried to seek backward)
                                    audio.currentTime = lastValidTime;
                                }}
                            }}
                        }});
                        
                        // Prevent seeking via seeking event - immediate block
                        audio.addEventListener('seeking', function() {{
                            isUserSeeking = true;
                            // Allow restart if audio completed
                            if (audioCompleted && audio.currentTime === 0) {{
                                audioCompleted = false;
                                lastValidTime = 0;
                                isUserSeeking = false;
                                return;
                            }}
                            // Prevent forward seeking - only allow if going back to last valid time
                            if (audio.currentTime > lastValidTime) {{
                                // User tried to seek forward, reset to last valid position
                                audio.currentTime = lastValidTime;
                            }} else if (audio.currentTime < lastValidTime) {{
                                // User tried to seek backward, reset to last valid position
                                audio.currentTime = lastValidTime;
                            }}
                        }});
                        
                        // Reset seeking flag after seek completes
                        audio.addEventListener('seeked', function() {{
                            isUserSeeking = false;
                            // Ensure we're at the last valid position
                            if (!audioCompleted && audio.currentTime !== lastValidTime) {{
                                audio.currentTime = lastValidTime;
                            }}
                        }});
                        
                        // Reset completion flag when user manually plays
                        audio.addEventListener('play', function() {{
                            if (audioCompleted && audio.currentTime === 0) {{
                                audioCompleted = false;
                                lastValidTime = 0;
                            }}
                        }});
                        
                        // Allow restart after completion
                        audio.addEventListener('ended', function() {{
                            audioCompleted = true;
                            lastValidTime = audio.duration || 0;
                        }});
                        
                        // Update last valid time on natural playback
                        audio.addEventListener('loadedmetadata', function() {{
                            if (audio.currentTime === 0) {{
                                lastValidTime = 0;
                            }}
                        }});
                    }})();
                </script>
            </div>
            <div class="instructions-navigation-bar" id="instructionsNavBar">
                <div class="nav-bar-locked">
                    <span class="nav-lock-icon">🔒</span>
                    <span class="nav-lock-text">Complete the content above before moving on.</span>
                </div>
                <button class="nav-skip-button" id="instructionsSkipBtn" onclick="unlockInstructionsNavigation()" style="display: none; margin-left: auto; background: #6c757d; color: white; border: none; padding: 12px 30px; font-size: 14pt; font-weight: 600; border-radius: 6px; cursor: pointer;">
                    Skip & Continue
                </button>
            </div>
        </section>'''
    
    def _get_sidebar(self, modules: list, course: Dict) -> str:
        """Generate sidebar with module navigation"""
        sidebar_html = f'''
        <aside class="sidebar" id="sidebar" style="display: none;">
        <button class="sidebar-toggle" onclick="toggleSidebar()">☰</button>
        <div class="sidebar-header">
            <h3>{self._escape_html(course.get('title', 'Course'))}</h3>
            <div class="sidebar-progress">
                <div class="sidebar-progress-bar">
                    <div class="sidebar-progress-fill" id="sidebarProgressFill" style="width: 0%"></div>
                </div>
                <div class="sidebar-progress-text" id="sidebarProgressText">0% COMPLETE</div>
            </div>
        </div>
        <nav class="sidebar-nav">
            <ul class="module-list">'''
        
        for idx, module in enumerate(modules, 1):
            module_num = module.get('moduleNumber', idx)
            module_title = module.get('moduleTitle', f'Module {module_num}')
            # Module starts locked except first one
            is_locked = module_num > 1
            locked_class = 'locked' if is_locked else 'active'
            onclick = '' if is_locked else f'onclick="navigateToModule({module_num})"'
            circle_style = 'style="background: #025e9b; border-color: #025e9b; box-shadow: 0 0 0 2px rgba(2, 94, 155, 0.2);"' if module_num == 1 else ''
            
            sidebar_html += f'''
                <li class="module-nav-item {locked_class}" data-module="{module_num}" {onclick}>
                    <span class="module-nav-circle" {circle_style}></span>
                    <span class="module-nav-title">{self._escape_html(module_title)}</span>
                    <span class="module-status">
                        <span class="status-icon locked-icon" style="display: {'inline' if is_locked else 'none'}">🔒</span>
                        <span class="status-icon completed-icon" style="display: none">✓</span>
                    </span>
                </li>'''
        
        sidebar_html += '''
            </ul>
        </nav>
        </aside>'''
        return sidebar_html
    
    def _get_course_outline_section(self, course: Dict, modules: list) -> str:
        outline_items = []
        for module in modules:
            outline_items.append(
                f'<li class="outline-item">'
                f'<span class="module-number">Module {module["moduleNumber"]}</span>'
                f'<span class="module-title">{self._escape_html(module["moduleTitle"])}</span>'
                f'</li>'
            )
        
        return f"""
        <section class="course-outline" id="courseOutline">
            <h2>Course Outline</h2>
            <p class="course-description">{self._escape_html(course.get('description', ''))}</p>
            {f'<div class="course-overview"><h3>Course Overview</h3><p>{self._escape_html(course.get("overview", ""))}</p></div>' if course.get('overview') else ''}
            {f'<div class="course-learning-objectives"><h3>Course Learning Objectives</h3><ul>{"".join([f"<li>{self._escape_html(obj)}</li>" for obj in course.get("learningObjectives", [])])}</ul></div>' if course.get('learningObjectives') else ''}
            <ul class="outline-list">
                {''.join(outline_items)}
            </ul>
            <button class="btn-primary" onclick="startCourse()">Start Course</button>
        </section>"""
    
    def _get_module_section(self, module: Dict, total_modules: int = 2) -> str:
        module_num = module['moduleNumber']
        module_title = self._escape_html(module['moduleTitle'])
        
        # Get sections count for organizing interactives
        content_data = module.get('content', {})
        sections = content_data.get('sections', []) if isinstance(content_data, dict) else []
        total_sections = len(sections) if sections else 0
        
        # Prepare image HTML for first section with preloading
        module_image_html = ""
        if module.get('imagePath'):
            image_path_obj = Path(module['imagePath'])
            image_name = image_path_obj.name
            # Use eager loading and add preload link
            module_image_html = f'''<link rel="preload" as="image" href="assets/{image_name}">
            <div class="module-image" style="display: block; visibility: visible;">
                <img src="assets/{image_name}" alt="{module_title}" loading="eager" fetchpriority="high" id="module-{module_num}-image" data-image-id="assets/{image_name}" style="max-width: 100%; height: auto; display: block;" onerror="console.error('Image failed to load: assets/{image_name}'); this.parentElement.style.display='none';" onload="if(typeof trackImageViewed === 'function') trackImageViewed('assets/{image_name}');">
            </div>'''
        
        # Build content HTML with hierarchical section numbering and section audio
        # Pass image HTML to be inserted in first section, and module data for interactives
        content_html = self._build_module_content_html(
            module.get('content', {}), 
            module_num, 
            module_image_html if total_sections > 0 else "",
            module  # Pass full module for flashcards and knowledge check
        )
        
        # Image HTML - only used if no sections (legacy support)
        image_html = ""
        if total_sections == 0 and module.get('imagePath'):
            image_html = module_image_html
        
        # Module-level audio removed - sections have their own audio
        audio_html = ""
        # Legacy support: if module has audio but no sections, keep module-level audio
        if (not sections or total_sections == 0) and (module.get('audioPath') or module.get('audioPaths')):
            transcript = self._escape_html(module.get('transcript', ''))
            
            # Check if we have multiple chunks
            audio_paths = module.get('audioPaths')
            if audio_paths and len(audio_paths) > 1:
                # Multiple chunks - use sequential playback
                audio_files_json = []
                for audio_path in audio_paths:
                    if audio_path:
                        audio_path_obj = Path(audio_path)
                        audio_files_json.append(f'"assets/{audio_path_obj.name}"')
                
                audio_files_str = ', '.join(audio_files_json)
                audio_html = f'''
            <div class="module-audio">
                <audio id="audio-{module_num}" controls autoplay></audio>
                <script>
                    // Initialize sequential audio playback for module {module_num}
                    (function() {{
                        const audioFiles = [{audio_files_str}];
                        const audio = document.getElementById('audio-{module_num}');
                        audio.setAttribute('data-chunked', 'true');
                        let currentChunk = 0;
                        let lastValidTime = 0;
                        let audioCompleted = false;
                        let isUserSeeking = false;
                        
                        // Prevent seeking forward or backward
                        audio.addEventListener('timeupdate', function() {{
                            // Allow restart only if audio has completed
                            if (audioCompleted && audio.currentTime === 0) {{
                                audioCompleted = false;
                                lastValidTime = 0;
                                return;
                            }}
                            
                            // Only check if user is not seeking (to allow normal playback)
                            if (!isUserSeeking) {{
                                // Allow natural forward progress
                                if (audio.currentTime >= lastValidTime) {{
                                    lastValidTime = audio.currentTime;
                                }} else {{
                                    // Backward movement detected (user tried to seek backward)
                                    audio.currentTime = lastValidTime;
                                }}
                            }}
                        }});
                        
                        // Prevent seeking via seeking event - immediate block
                        audio.addEventListener('seeking', function() {{
                            isUserSeeking = true;
                            // Allow restart if audio completed
                            if (audioCompleted && audio.currentTime === 0) {{
                                audioCompleted = false;
                                lastValidTime = 0;
                                isUserSeeking = false;
                                return;
                            }}
                            // Prevent forward seeking - only allow if going back to last valid time
                            if (audio.currentTime > lastValidTime) {{
                                // User tried to seek forward, reset to last valid position
                                audio.currentTime = lastValidTime;
                            }} else if (audio.currentTime < lastValidTime) {{
                                // User tried to seek backward, reset to last valid position
                                audio.currentTime = lastValidTime;
                            }}
                        }});
                        
                        // Reset seeking flag after seek completes
                        audio.addEventListener('seeked', function() {{
                            isUserSeeking = false;
                            // Ensure we're at the last valid position
                            if (!audioCompleted && audio.currentTime !== lastValidTime) {{
                                audio.currentTime = lastValidTime;
                            }}
                        }});
                        
                        // Make loadNextChunk globally accessible for showModule()
                        window['loadNextChunk_{module_num}'] = function loadNextChunk() {{
                            if (currentChunk < audioFiles.length) {{
                                // Stop all other audio elements to prevent overlap
                                document.querySelectorAll('audio').forEach(otherAudio => {{
                                    if (otherAudio !== audio && !otherAudio.paused) {{
                                        otherAudio.pause();
                                        otherAudio.currentTime = 0;
                                    }}
                                }});
                                
                                audio.src = audioFiles[currentChunk];
                                audio.load();
                                lastValidTime = 0; // Reset for new chunk
                                audio.play().catch(e => console.log('Autoplay prevented:', e));
                            }}
                        }}
                        
                        // Track audio interactions and prevent overlap
                        audio.addEventListener('play', function() {{
                            // Stop all other audio elements when this one starts
                            document.querySelectorAll('audio').forEach(otherAudio => {{
                                if (otherAudio !== audio && !otherAudio.paused) {{
                                    otherAudio.pause();
                                    otherAudio.currentTime = 0;
                                }}
                            }});
                            
                            // Reset completion flag when user manually plays
                            if (audioCompleted && audio.currentTime === 0) {{
                                audioCompleted = false;
                                lastValidTime = 0;
                            }}
                            
                            if (typeof trackAudioListened === 'function') {{
                                trackAudioListened(audioFiles[currentChunk]);
                            }}
                        }});
                        
                        audio.addEventListener('pause', function() {{
                            if (!audio.ended && typeof trackAudioPaused === 'function') {{
                                trackAudioPaused(audioFiles[currentChunk]);
                            }}
                        }});
                        
                        audio.addEventListener('ended', function() {{
                            // Track completion of current chunk
                            if (typeof trackAudioListened === 'function') {{
                                trackAudioListened(audioFiles[currentChunk]);
                            }}
                            currentChunk++;
                            if (currentChunk < audioFiles.length) {{
                                // Load and play next chunk
                                lastValidTime = 0; // Reset for new chunk
                                window['loadNextChunk_{module_num}']();
                            }} else {{
                                // All chunks completed - allow restart
                                audioCompleted = true;
                                lastValidTime = audio.duration || 0;
                            }}
                        }});
                        
                        // Reset function to restart from beginning
                        window['resetAudio_{module_num}'] = function() {{
                            currentChunk = 0;
                            audio.currentTime = 0;
                            lastValidTime = 0;
                        }};
                        
                        // Reset lastValidTime when new chunk loads
                        audio.addEventListener('loadedmetadata', function() {{
                            if (audio.currentTime === 0) {{
                                lastValidTime = 0;
                            }}
                        }});
                    }})();
                </script>
            </div>'''
            else:
                # Single audio file (backward compatible)
                audio_path = module.get('audioPath')
                if audio_path:
                    audio_path_obj = Path(audio_path)
                    audio_name = audio_path_obj.name
                    audio_html = f'''
            <div class="module-audio">
                <audio id="audio-{module_num}" controls autoplay data-audio-path="assets/{audio_name}">
                    <source src="assets/{audio_name}" type="audio/mpeg">
                    Your browser does not support the audio element.
                </audio>
                <script>
                    // Track audio interactions for single file
                    (function() {{
                        const audio = document.getElementById('audio-{module_num}');
                        const audioPath = audio.getAttribute('data-audio-path');
                        let lastValidTime = 0;
                        let audioCompleted = false;
                        let isUserSeeking = false;
                        
                        // Prevent seeking forward or backward
                        audio.addEventListener('timeupdate', function() {{
                            // Allow restart only if audio has completed
                            if (audioCompleted && audio.currentTime === 0) {{
                                audioCompleted = false;
                                lastValidTime = 0;
                                return;
                            }}
                            
                            // Only check if user is not seeking (to allow normal playback)
                            if (!isUserSeeking) {{
                                // Allow natural forward progress
                                if (audio.currentTime >= lastValidTime) {{
                                    lastValidTime = audio.currentTime;
                                }} else {{
                                    // Backward movement detected (user tried to seek backward)
                                    audio.currentTime = lastValidTime;
                                }}
                            }}
                        }});
                        
                        // Prevent seeking via seeking event - immediate block
                        audio.addEventListener('seeking', function() {{
                            isUserSeeking = true;
                            // Allow restart if audio completed
                            if (audioCompleted && audio.currentTime === 0) {{
                                audioCompleted = false;
                                lastValidTime = 0;
                                isUserSeeking = false;
                                return;
                            }}
                            // Prevent forward seeking - only allow if going back to last valid time
                            if (audio.currentTime > lastValidTime) {{
                                // User tried to seek forward, reset to last valid position
                                audio.currentTime = lastValidTime;
                            }} else if (audio.currentTime < lastValidTime) {{
                                // User tried to seek backward, reset to last valid position
                                audio.currentTime = lastValidTime;
                            }}
                        }});
                        
                        // Reset seeking flag after seek completes
                        audio.addEventListener('seeked', function() {{
                            isUserSeeking = false;
                            // Ensure we're at the last valid position
                            if (!audioCompleted && audio.currentTime !== lastValidTime) {{
                                audio.currentTime = lastValidTime;
                            }}
                        }});
                        
                        if (audioPath) {{
                            audio.addEventListener('play', function() {{
                                // Stop all other audio elements to prevent overlap
                                document.querySelectorAll('audio').forEach(otherAudio => {{
                                    if (otherAudio !== audio && !otherAudio.paused) {{
                                        otherAudio.pause();
                                        otherAudio.currentTime = 0;
                                    }}
                                }});
                                
                                // Reset completion flag when user manually plays
                                if (audioCompleted && audio.currentTime === 0) {{
                                    audioCompleted = false;
                                    lastValidTime = 0;
                                }}
                                
                                if (typeof trackAudioListened === 'function') {{
                                    trackAudioListened(audioPath);
                                }}
                            }});
                            
                            audio.addEventListener('pause', function() {{
                                if (!audio.ended && typeof trackAudioPaused === 'function') {{
                                    trackAudioPaused(audioPath);
                                }}
                            }});
                            
                            audio.addEventListener('ended', function() {{
                                // Audio completed - allow restart
                                audioCompleted = true;
                                lastValidTime = audio.duration || 0;
                            }});
                        }}
                        
                        // Reset lastValidTime when audio loads
                        audio.addEventListener('loadedmetadata', function() {{
                            if (audio.currentTime === 0) {{
                                lastValidTime = 0;
                            }}
                        }});
                    }})();
                </script>
            </div>'''
        
        # Knowledge check and flashcards are now injected into the last section by _build_module_content_html
        # Only add them at module level if there are no sections (legacy support)
        kc_html = ""
        flashcards_html = ""
        if total_sections == 0:
            if module.get('knowledgeCheck'):
                kc_html = self._build_knowledge_check_html(module['knowledgeCheck'], module_num)
            if module.get('flashcards'):
                # For legacy code path, use section 1 as default
                flashcards_html = self._build_flashcards_html(module['flashcards'], module_num, section_num=1)
        
        # Use passed total_modules (should be integer)
        total_modules_int = total_modules if isinstance(total_modules, int) else 2
        
        # Learning Objectives removed - only shown in course overview
        
        return f'''
        <section class="module-section" id="module-{module_num}" style="display: none;">
            <div class="module-header">
                <h2 class="module-title">{module_title}</h2>
                <div class="module-progress">Module {module_num} of {total_modules_int}</div>
                <div class="module-review-badge" id="review-badge-{module_num}" style="display: none;">
                    <span class="review-icon">📖</span> Reviewing Completed Module
                </div>
            </div>
            <div class="module-content">
                {content_html}
            </div>
            {image_html}
            {audio_html}
            {kc_html}
            {flashcards_html}
        </section>'''
    
    def _build_module_content_html(self, content: Dict, module_num: int = 1, module_image_html: str = "", module_data: Dict = None) -> str:
        """Build HTML from module content structure with hierarchical section numbering and per-section audio
        
        Args:
            content: Module content dict with sections
            module_num: Module number
            module_image_html: HTML for module image (inserted in first section)
            module_data: Full module data (for flashcards and knowledge check at end)
        """
        if isinstance(content, str):
            return f'<div class="content-text">{self._format_content(content)}</div>'
        
        html_parts = []
        
        if isinstance(content, dict) and 'sections' in content:
            sections = content['sections']
            for section_idx, section in enumerate(sections):
                section_num = section_idx + 1
                section_title = section.get("sectionTitle", f"Section {section_num}")
                section_id = f"module-{module_num}-section-{section_num}"
                
                # Hierarchical numbering: Module 1, Section 1.1, 1.2, etc.
                section_number_label = f"{module_num}.{section_num}"
                
                # All sections start hidden - only shown after Start Course is clicked
                section_html = f'<div class="content-section" id="{section_id}" style="display: none;">'
                section_html += f'<h3 class="section-title">{section_number_label}. {self._escape_html(section_title)}</h3>'
                
                # Add section content FIRST
                section_html += f'<div class="section-content">{self._format_content(section.get("content", ""))}</div>'
                
                if 'concepts' in section:
                    for concept in section['concepts']:
                        section_html += f'<div class="concept-block">'
                        section_html += f'<h4 class="concept-title">{self._escape_html(concept.get("conceptTitle", ""))}</h4>'
                        section_html += f'<p class="concept-explanation">{self._format_content(concept.get("explanation", ""))}</p>'
                        
                        if 'scenario' in concept:
                            scenario = concept['scenario']
                            section_html += f'<div class="scenario-block">'
                            section_html += f'<h5>Real-World Scenario</h5>'
                            section_html += f'<p class="scenario-description">{self._format_content(scenario.get("description", ""))}</p>'
                            section_html += f'<div class="scenario-questions">'
                            section_html += f'<p><strong>What you should do:</strong> {self._format_content(scenario.get("whatToDo", ""))}</p>'
                            section_html += f'<p><strong>Why does it matter:</strong> {self._format_content(scenario.get("whyItMatters", ""))}</p>'
                            section_html += f'</div></div>'
                        
                        section_html += '</div>'
                
                # Add module image AFTER content (only in first section)
                if section_idx == 0 and module_image_html:
                    section_html += module_image_html
                
                # Add section audio AFTER image
                section_audio_path = section.get('audioPath')
                section_audio_paths = section.get('audioPaths')
                section_transcript = self._escape_html(section.get('transcript', ''))
                
                # Track if this section has audio for continue button logic
                section_has_audio = bool(section_audio_path or section_audio_paths)
                
                # Add section audio
                if section_has_audio:
                    audio_id = f"audio-{module_num}-{section_num}"
                    
                    if section_audio_paths and len(section_audio_paths) > 1:
                        # Multiple chunks for this section
                        audio_files_json = []
                        for audio_path in section_audio_paths:
                            if audio_path:
                                audio_path_obj = Path(audio_path)
                                audio_files_json.append(f'"assets/{audio_path_obj.name}"')
                        
                        audio_files_str = ', '.join(audio_files_json)
                        section_html += f'''
                <div class="section-audio">
                    <audio id="{audio_id}" controls></audio>
                    <script>
                        (function() {{
                            const audioFiles = [{audio_files_str}];
                            const audio = document.getElementById('{audio_id}');
                            audio.setAttribute('data-chunked', 'true');
                            let currentChunk = 0;
                            let lastValidTime = 0;
                            let audioCompleted = false;
                            let isUserSeeking = false;
                            
                            // Prevent seeking forward or backward
                            audio.addEventListener('timeupdate', function() {{
                                // Allow restart only if audio has completed
                                if (audioCompleted && audio.currentTime === 0) {{
                                    audioCompleted = false;
                                    lastValidTime = 0;
                                    return;
                                }}
                                
                                // Only check if user is not seeking (to allow normal playback)
                                if (!isUserSeeking) {{
                                    // Allow natural forward progress
                                    if (audio.currentTime >= lastValidTime) {{
                                        lastValidTime = audio.currentTime;
                                    }} else {{
                                        // Backward movement detected (user tried to seek backward)
                                        audio.currentTime = lastValidTime;
                                    }}
                                }}
                            }});
                            
                            // Prevent seeking via seeking event - immediate block
                            audio.addEventListener('seeking', function() {{
                                isUserSeeking = true;
                                // Allow restart if audio completed
                                if (audioCompleted && audio.currentTime === 0) {{
                                    audioCompleted = false;
                                    lastValidTime = 0;
                                    isUserSeeking = false;
                                    return;
                                }}
                                // Prevent forward seeking - only allow if going back to last valid time
                                if (audio.currentTime > lastValidTime) {{
                                    // User tried to seek forward, reset to last valid position
                                    audio.currentTime = lastValidTime;
                                }} else if (audio.currentTime < lastValidTime) {{
                                    // User tried to seek backward, reset to last valid position
                                    audio.currentTime = lastValidTime;
                                }}
                            }});
                            
                            // Reset seeking flag after seek completes
                            audio.addEventListener('seeked', function() {{
                                isUserSeeking = false;
                                // Ensure we're at the last valid position
                                if (!audioCompleted && audio.currentTime !== lastValidTime) {{
                                    audio.currentTime = lastValidTime;
                                }}
                            }});
                            
                            function loadNextChunk() {{
                                // Stop all other audio
                                document.querySelectorAll('audio').forEach(otherAudio => {{
                                    if (otherAudio !== audio && !otherAudio.paused) {{
                                        otherAudio.pause();
                                        otherAudio.currentTime = 0;
                                    }}
                                }});
                                
                                if (currentChunk < audioFiles.length) {{
                                    audio.src = audioFiles[currentChunk];
                                    audio.load();
                                    lastValidTime = 0; // Reset for new chunk
                                }}
                            }}
                            
                            audio.addEventListener('play', function() {{
                                document.querySelectorAll('audio').forEach(otherAudio => {{
                                    if (otherAudio !== audio && !otherAudio.paused) {{
                                        otherAudio.pause();
                                        otherAudio.currentTime = 0;
                                    }}
                                }});
                                
                                // Reset completion flag when user manually plays
                                if (audioCompleted && audio.currentTime === 0) {{
                                    audioCompleted = false;
                                    lastValidTime = 0;
                                }}
                                
                                if (typeof trackAudioListened === 'function') {{
                                    trackAudioListened(audioFiles[currentChunk]);
                                }}
                            }});
                            
                            audio.addEventListener('ended', function() {{
                                if (typeof trackAudioListened === 'function') {{
                                    trackAudioListened(audioFiles[currentChunk]);
                                }}
                                currentChunk++;
                                if (currentChunk < audioFiles.length) {{
                                    // Load and play next chunk
                                    lastValidTime = 0; // Reset for new chunk
                                    loadNextChunk();
                                    audio.play().catch(e => console.log('Autoplay prevented:', e));
                                }} else {{
                                    // All chunks completed - allow restart
                                    audioCompleted = true;
                                    lastValidTime = audio.duration || 0;
                                }}
                            }});
                            
                            // Auto-play only once per section (first time this section's audio comes into view)
                            // Track if this section's audio has been auto-played
                            const sectionAutoplayKey = 'section_' + moduleNum + '_' + sectionNum + '_audio_autoplayed';
                            
                            // Auto-play first chunk when audio element comes into view
                            // Only if course has started AND this section's audio hasn't been auto-played yet
                            const observer = new IntersectionObserver((entries) => {{
                                entries.forEach(entry => {{
                                    // Only play when the audio element itself comes into view AND course has started
                                    // AND this section's audio hasn't been auto-played yet
                                    if (entry.isIntersecting && entry.target.id === '{audio_id}' && window.courseStarted && !window[sectionAutoplayKey]) {{
                                        window[sectionAutoplayKey] = true; // Mark as auto-played for this section
                                        loadNextChunk();
                                        audio.play().catch(e => console.log('Autoplay prevented:', e));
                                    }}
                                }});
                            }}, {{ threshold: 0.7 }});
                            
                            // Observe the audio element, not the entire section
                            setTimeout(() => {{
                                const audioElement = document.getElementById('{audio_id}');
                                if (audioElement) {{
                                    observer.observe(audioElement);
                                }}
                            }}, 100);
                            
                        // Reset lastValidTime when new chunk loads
                        audio.addEventListener('loadedmetadata', function() {{
                            if (audio.currentTime === 0) {{
                                lastValidTime = 0;
                            }}
                        }});
                        }})();
                    </script>
                </div>'''
                    else:
                        # Single audio file for this section
                        audio_file = Path(section_audio_path if section_audio_path else section_audio_paths[0] if section_audio_paths else '')
                        section_html += f'''
                <div class="section-audio">
                    <audio id="{audio_id}" controls src="assets/{audio_file.name}"></audio>
                    <script>
                        (function() {{
                            const audio = document.getElementById('{audio_id}');
                            let lastValidTime = 0;
                            let audioCompleted = false;
                            let isUserSeeking = false;
                            
                            // Prevent seeking forward or backward
                            audio.addEventListener('timeupdate', function() {{
                                // Allow restart only if audio has completed
                                if (audioCompleted && audio.currentTime === 0) {{
                                    audioCompleted = false;
                                    lastValidTime = 0;
                                    return;
                                }}
                                
                                // Only check if user is not seeking (to allow normal playback)
                                if (!isUserSeeking) {{
                                    // Allow natural forward progress
                                    if (audio.currentTime >= lastValidTime) {{
                                        lastValidTime = audio.currentTime;
                                    }} else {{
                                        // Backward movement detected (user tried to seek backward)
                                        audio.currentTime = lastValidTime;
                                    }}
                                }}
                            }});
                            
                            // Prevent seeking via seeking event - immediate block
                            audio.addEventListener('seeking', function() {{
                                isUserSeeking = true;
                                // Allow restart if audio completed
                                if (audioCompleted && audio.currentTime === 0) {{
                                    audioCompleted = false;
                                    lastValidTime = 0;
                                    isUserSeeking = false;
                                    return;
                                }}
                                // Prevent forward seeking - only allow if going back to last valid time
                                if (audio.currentTime > lastValidTime) {{
                                    // User tried to seek forward, reset to last valid position
                                    audio.currentTime = lastValidTime;
                                }} else if (audio.currentTime < lastValidTime) {{
                                    // User tried to seek backward, reset to last valid position
                                    audio.currentTime = lastValidTime;
                                }}
                            }});
                            
                            // Reset seeking flag after seek completes
                            audio.addEventListener('seeked', function() {{
                                isUserSeeking = false;
                                // Ensure we're at the last valid position
                                if (!audioCompleted && audio.currentTime !== lastValidTime) {{
                                    audio.currentTime = lastValidTime;
                                }}
                            }});
                            
                            // Stop all other audio when this plays
                            const stopAllOtherAudio = function() {{
                                document.querySelectorAll('audio').forEach(otherAudio => {{
                                    if (otherAudio !== audio && !otherAudio.paused) {{
                                        otherAudio.pause();
                                        otherAudio.currentTime = 0;
                                    }}
                                }});
                            }};
                            
                            audio.addEventListener('play', function() {{
                                stopAllOtherAudio();
                                
                                // Reset completion flag when user manually plays
                                if (audioCompleted && audio.currentTime === 0) {{
                                    audioCompleted = false;
                                    lastValidTime = 0;
                                }}
                                
                                if (typeof trackAudioListened === 'function') {{
                                    trackAudioListened('assets/{audio_file.name}');
                                }}
                            }});
                            
                            audio.addEventListener('ended', function() {{
                                // Audio completed - allow restart
                                audioCompleted = true;
                                lastValidTime = audio.duration || 0;
                            }});
                            
                            // Auto-play only once per section (first time this section's audio comes into view)
                            // Track if this section's audio has been auto-played
                            const sectionAutoplayKey = 'section_' + moduleNum + '_' + sectionNum + '_audio_autoplayed';
                            
                            // Auto-play when audio element comes into view
                            // Only if course has started AND this section's audio hasn't been auto-played yet
                            const observer = new IntersectionObserver((entries) => {{
                                entries.forEach(entry => {{
                                    // Only play when the audio element itself comes into view AND course has started
                                    // AND this section's audio hasn't been auto-played yet
                                    if (entry.isIntersecting && entry.target.id === '{audio_id}' && window.courseStarted && !window[sectionAutoplayKey]) {{
                                        window[sectionAutoplayKey] = true; // Mark as auto-played for this section
                                        // Stop all other audios before playing this one
                                        stopAllOtherAudio();
                                        audio.play().catch(e => console.log('Autoplay prevented:', e));
                                    }}
                                }});
                            }}, {{ threshold: 0.7 }});
                            
                            // Observe the audio element, not the entire section
                            setTimeout(() => {{
                                const audioElement = document.getElementById('{audio_id}');
                                if (audioElement) {{
                                    observer.observe(audioElement);
                                }}
                            }}, 100);
                            
                        // Reset lastValidTime when audio loads
                        audio.addEventListener('loadedmetadata', function() {{
                            if (audio.currentTime === 0) {{
                                lastValidTime = 0;
                            }}
                        }});
                        }})();
                    </script>
                </div>'''
                
                # Add flashcards AFTER audio (per-section flashcards)
                # Check if this section has its own flashcards first, then fall back to module-level
                section_flashcards = section.get('flashcards')
                if not section_flashcards and module_data:
                    section_flashcards = module_data.get('flashcards')
                
                if section_flashcards:
                    flashcards_html = self._build_flashcards_html(section_flashcards, module_num, section_num)
                    if flashcards_html:
                        # Use section-specific ID for tracking
                        section_html += f'<div class="section-interactives" id="section-{module_num}-{section_num}-flashcards">{flashcards_html}</div>'
                
                # Add knowledge check AFTER flashcards (if module has knowledge check)
                # Show knowledge check only in the last section
                is_last_section = (section_idx == len(sections) - 1)
                if is_last_section and module_data and module_data.get('knowledgeCheck'):
                    kc_html = self._build_knowledge_check_html(module_data['knowledgeCheck'], module_num)
                    if kc_html:
                        # Use section-specific ID for tracking
                        section_html += f'<div class="section-knowledge-check" id="section-{module_num}-{section_num}-kc">{kc_html}</div>'
                
                # Add Continue button AFTER knowledge check (or after flashcards if no knowledge check)
                # Continue button for each section
                continue_button_id = f"continue-{module_num}-{section_num}"
                has_knowledge_check = is_last_section and module_data and module_data.get('knowledgeCheck')
                has_flashcards = module_data and module_data.get('flashcards')
                
                # Build continue button with proper tracking
                section_html += f'''
                <div class="section-navigation" id="section-{module_num}-{section_num}-continue">
                    <button class="btn-primary btn-continue" id="{continue_button_id}" 
                            onclick="continueToNextSection({module_num}, {section_num}, {len(sections)})" 
                            disabled>Continue</button>
                </div>
                <script>
                    // Initialize section completion tracking for section {module_num}.{section_num}
                    (function() {{
                        const sectionNum = {section_num};
                        const moduleNum = {module_num};
                        const hasAudio = {str(section_has_audio).lower()};
                        const hasFlashcards = {str(bool(has_flashcards)).lower()};
                        const hasKC = {str(bool(has_knowledge_check)).lower()};
                        const sectionId = 'module-' + moduleNum + '-section-' + sectionNum;
                        const trackingKey = 'section_' + moduleNum + '_' + sectionNum + '_tracking';
                        const funcName = 'checkSectionCompletion_' + moduleNum + '_' + sectionNum;
                        
                        // Track interactions for this section
                        window[trackingKey] = {{
                            audioPlayed: false,
                            audioCompleted: !hasAudio, // If no audio, mark as completed immediately
                            contentViewed: false, // Will be set when section is visible
                            flashcardsInteracted: !hasFlashcards, // If no flashcards, consider it "done"
                            kcCompleted: !hasKC, // If no KC, consider it "done"
                            allComplete: false
                        }};
                        
                        // Check section completion - SIMPLIFIED AND MORE AGGRESSIVE
                        window[funcName] = function() {{
                            // Ensure tracking object exists
                            if (!window[trackingKey]) {{
                                window[trackingKey] = {{
                                    audioPlayed: false,
                                    audioCompleted: !hasAudio,
                                    contentViewed: false,
                                    flashcardsInteracted: !hasFlashcards,
                                    kcCompleted: !hasKC,
                                    allComplete: false
                                }};
                            }}
                            
                            const tracking = window[trackingKey];
                            const continueBtn = document.getElementById('continue-{module_num}-{section_num}');
                            
                            if (!continueBtn) {{
                                console.warn('Continue button not found for section {module_num}.{section_num}, retrying...');
                                // Retry after a short delay
                                setTimeout(() => {{
                                    const retryBtn = document.getElementById('continue-{module_num}-{section_num}');
                                    if (retryBtn) {{
                                        window[funcName]();
                                    }}
                                }}, 500);
                                return;
                            }}
                            
                            // SIMPLIFIED: Only require content viewed - audio can play in background
                            // Flashcards and KC are optional - auto-approve after short delay
                            const contentOk = tracking.contentViewed;
                            
                            // Audio doesn't block - if audio exists, it should autoplay but user can continue anyway
                            // Only require audio completion if audio has started playing (user can't skip if they started it)
                            const audioOk = !hasAudio || tracking.audioCompleted || !tracking.audioPlayed;
                            
                            // For flashcards, auto-approve after 2 seconds if user hasn't interacted
                            // This prevents blocking - user can still interact if they want
                            const timeSinceLoad = Date.now() - (window[trackingKey + '_loadTime'] || Date.now());
                            const flashcardsOk = tracking.flashcardsInteracted || (timeSinceLoad > 2000);
                            
                            // Knowledge check requires completion - NO auto-approval
                            const kcOk = tracking.kcCompleted;
                            
                            // Minimum requirement: content viewed (audio can continue playing in background)
                            const minimumComplete = contentOk;
                            
                            tracking.allComplete = minimumComplete && flashcardsOk && kcOk && audioOk;
                            
                            console.log('Section {module_num}.{section_num} completion check:', {{
                                hasAudio: hasAudio,
                                audioOk, 
                                contentOk, 
                                flashcardsOk, 
                                kcOk, 
                                allComplete: tracking.allComplete,
                                timeSinceLoad: timeSinceLoad
                            }});
                            
                            if (tracking.allComplete) {{
                                continueBtn.disabled = false;
                                continueBtn.classList.remove('disabled');
                                continueBtn.style.opacity = '1';
                                continueBtn.style.cursor = 'pointer';
                                continueBtn.style.pointerEvents = 'auto';
                                console.log('✅ Continue button ENABLED for section {module_num}.{section_num}');
                            }} else {{
                                continueBtn.disabled = true;
                                continueBtn.classList.add('disabled');
                                console.log('❌ Continue button DISABLED - missing:', {{
                                    audio: !audioOk ? 'audio' : null,
                                    content: !contentOk ? 'content' : null,
                                    flashcards: !flashcardsOk ? 'flashcards' : null,
                                    kc: !kcOk ? 'knowledge check' : null
                                }});
                                
                                // Enable knowledge check if audio is completed
                                if (hasKC && audioOk) {{
                                    const kcOptions = document.querySelectorAll(`input[name="kc-{module_num}"]`);
                                    kcOptions.forEach(option => {{
                                        option.disabled = false;
                                    }});
                                    const lockMessage = document.getElementById('kc-lock-message-{module_num}');
                                    if (lockMessage) {{
                                        lockMessage.style.display = 'none';
                                    }}
                                }} else if (hasKC && !audioOk) {{
                                    // Show lock message if audio not completed
                                    const kcOptions = document.querySelectorAll(`input[name="kc-{module_num}"]`);
                                    kcOptions.forEach(option => {{
                                        option.disabled = true;
                                    }});
                                    const lockMessage = document.getElementById('kc-lock-message-{module_num}');
                                    if (lockMessage) {{
                                        lockMessage.style.display = 'block';
                                    }}
                                }}
                            }}
                        }};
                        
                        // Store load time for timeout logic
                        window[trackingKey + '_loadTime'] = Date.now();
                        
                        // Audio completion tracking
                        if (hasAudio) {{
                            const audioEl = document.getElementById('audio-{module_num}-{section_num}');
                            if (audioEl) {{
                                audioEl.addEventListener('play', function() {{
                                    window[trackingKey].audioPlayed = true;
                                    console.log('Audio started playing for section {module_num}.{section_num}');
                                }});
                                audioEl.addEventListener('ended', function() {{
                                    window[trackingKey].audioCompleted = true;
                                    console.log('✅ Audio completed for section {module_num}.{section_num}');
                                    
                                    // Unlock knowledge check if it exists for this module
                                    const kcCheckbox = document.getElementById('kc-{module_num}');
                                    const kcLockMessage = document.getElementById('kc-lock-message-{module_num}');
                                    if (kcCheckbox) {{
                                        kcCheckbox.style.display = 'block';
                                        if (kcLockMessage) kcLockMessage.style.display = 'none';
                                        // Enable radio buttons for KC
                                        const radioButtons = kcCheckbox.querySelectorAll('input[type="radio"]');
                                        radioButtons.forEach(radio => {{
                                            radio.disabled = false;
                                        }});
                                        console.log('✅ Knowledge check unlocked for module {module_num}');
                                    }}
                                    
                                    window[funcName]();
                                }});
                                // Also check if audio is already completed (user might have played it before tracking was set up)
                                setTimeout(() => {{
                                    if (audioEl.ended) {{
                                        window[trackingKey].audioCompleted = true;
                                        console.log('Audio already ended for section {module_num}.{section_num}');
                                        
                                        // Unlock knowledge check if it exists for this module
                                        const kcCheckbox = document.getElementById('kc-{module_num}');
                                        const kcLockMessage = document.getElementById('kc-lock-message-{module_num}');
                                        if (kcCheckbox) {{
                                            kcCheckbox.style.display = 'block';
                                            if (kcLockMessage) kcLockMessage.style.display = 'none';
                                            // Enable radio buttons for KC
                                            const radioButtons = kcCheckbox.querySelectorAll('input[type="radio"]');
                                            radioButtons.forEach(radio => {{
                                                radio.disabled = false;
                                            }});
                                            console.log('✅ Knowledge check unlocked for module {module_num}');
                                        }}
                                        
                                        window[funcName]();
                                    }}
                                }}, 100);
                            }} else {{
                                console.warn('⚠️ Audio element not found for section {module_num}.{section_num}');
                                // If audio element doesn't exist, mark as completed
                                window[trackingKey].audioCompleted = true;
                                
                                // Unlock knowledge check if it exists for this module
                                const kcCheckbox = document.getElementById('kc-{module_num}');
                                const kcLockMessage = document.getElementById('kc-lock-message-{module_num}');
                                if (kcCheckbox) {{
                                    kcCheckbox.style.display = 'block';
                                    if (kcLockMessage) kcLockMessage.style.display = 'none';
                                    // Enable radio buttons for KC
                                    const radioButtons = kcCheckbox.querySelectorAll('input[type="radio"]');
                                    radioButtons.forEach(radio => {{
                                        radio.disabled = false;
                                    }});
                                    console.log('✅ Knowledge check unlocked for module {module_num}');
                                }}
                                
                                window[funcName]();
                            }}
                        }}
                        
                        // Content viewed tracking (scroll) - mark as viewed when section is shown
                        const sectionEl = document.getElementById(sectionId);
                        if (sectionEl) {{
                            // Mark content as viewed immediately when section becomes visible
                            const markContentViewed = () => {{
                                if (!window[trackingKey].contentViewed) {{
                                    window[trackingKey].contentViewed = true;
                                    console.log('✅ Content marked as viewed for section {module_num}.{section_num}');
                                    window[funcName]();
                                }}
                            }};
                            
                            // Check if section is already visible (for first section)
                            const checkVisibility = () => {{
                                const rect = sectionEl.getBoundingClientRect();
                                const isVisible = rect.top < window.innerHeight && rect.bottom > 0;
                                if (!isVisible) return false;
                                
                                const viewportHeight = window.innerHeight;
                                const visibleHeight = Math.min(rect.bottom, viewportHeight) - Math.max(rect.top, 0);
                                const visibleRatio = visibleHeight / rect.height;
                                
                                // Lower threshold to 50% for easier triggering
                                if (visibleRatio >= 0.5) {{
                                    markContentViewed();
                                    return true;
                                }}
                                return false;
                            }};
                            
                            // Check immediately if section is already visible
                            setTimeout(() => {{
                                checkVisibility();
                                
                                // Use observer for sections that aren't visible yet
                                const observer = new IntersectionObserver((entries) => {{
                                    entries.forEach(entry => {{
                                        // Lower threshold to 50% for easier triggering
                                        if (entry.isIntersecting && entry.intersectionRatio >= 0.5) {{
                                            markContentViewed();
                                            observer.unobserve(entry.target); // Stop observing once triggered
                                        }}
                                    }});
                                }}, {{ threshold: 0.5 }});
                                observer.observe(sectionEl);
                            }}, 200);
                            
                            // Also mark as viewed when section display changes to 'block'
                            const checkDisplay = () => {{
                                if (sectionEl.style.display === 'block' || sectionEl.style.display === '') {{
                                    markContentViewed();
                                }}
                            }};
                            
                            // Watch for display changes
                            const displayObserver = new MutationObserver(checkDisplay);
                            displayObserver.observe(sectionEl, {{ attributes: true, attributeFilter: ['style'] }});
                            checkDisplay(); // Initial check
                        }} else {{
                            console.warn('⚠️ Section element not found: ' + sectionId);
                            // If section doesn't exist, mark content as viewed anyway
                            window[trackingKey].contentViewed = true;
                            window[funcName]();
                        }}
                        
                        // Periodic check to ensure button enables (fallback) - MORE AGGRESSIVE
                        let checkCount = 0;
                        const maxChecks = 40; // Check for up to 20 seconds
                        const periodicCheck = setInterval(() => {{
                            checkCount++;
                            const sectionEl = document.getElementById(sectionId);
                            const continueBtn = document.getElementById('continue-{module_num}-{section_num}');
                            
                            if (sectionEl && continueBtn && sectionEl.style.display !== 'none') {{
                                // Mark content as viewed if section is visible
                                const rect = sectionEl.getBoundingClientRect();
                                const isVisible = rect.top < window.innerHeight && rect.bottom > 0;
                                if (isVisible && !window[trackingKey].contentViewed) {{
                                    window[trackingKey].contentViewed = true;
                                    console.log('✅ Content viewed (via periodic check) for section {module_num}.{section_num}');
                                }}
                                
                                // Re-check audio if it exists
                                if (hasAudio) {{
                                    const audioEl = document.getElementById('audio-{module_num}-{section_num}');
                                    if (audioEl && audioEl.ended && !window[trackingKey].audioCompleted) {{
                                        window[trackingKey].audioCompleted = true;
                                        console.log('✅ Audio completed (via periodic check) for section {module_num}.{section_num}');
                                    }}
                                }}
                                
                                // Force enable after 5 seconds if minimum requirements met
                                const timeSinceLoad = Date.now() - (window[trackingKey + '_loadTime'] || Date.now());
                                if (timeSinceLoad > 5000) {{
                                    const audioOk = !hasAudio || window[trackingKey].audioCompleted;
                                    const contentOk = window[trackingKey].contentViewed;
                                    if (audioOk && contentOk) {{
                                        // Force enable - user has been on section long enough
                                        continueBtn.disabled = false;
                                        continueBtn.classList.remove('disabled');
                                        continueBtn.style.opacity = '1';
                                        continueBtn.style.cursor = 'pointer';
                                        continueBtn.style.pointerEvents = 'auto';
                                        window[trackingKey].allComplete = true;
                                        console.log('✅ Continue button FORCE ENABLED after 5 seconds for section {module_num}.{section_num}');
                                        clearInterval(periodicCheck);
                                        return;
                                    }}
                                }}
                                
                                window[funcName]();
                            }}
                            
                            if (checkCount >= maxChecks || window[trackingKey].allComplete) {{
                                clearInterval(periodicCheck);
                            }}
                        }}, 500); // Check every 500ms
                        
                        // Initial check when section becomes visible - run multiple times
                        const runInitialCheck = () => {{
                            // Ensure tracking exists
                            if (!window[trackingKey]) {{
                                window[trackingKey] = {{
                                    audioPlayed: false,
                                    audioCompleted: !hasAudio,
                                    contentViewed: false,
                                    flashcardsInteracted: !hasFlashcards,
                                    kcCompleted: !hasKC,
                                    allComplete: false
                                }};
                            }}
                            
                            const sectionEl = document.getElementById(sectionId);
                            const continueBtn = document.getElementById('continue-{module_num}-{section_num}');
                            
                            if (sectionEl && continueBtn) {{
                                // If section is visible, mark content as viewed
                                const computedStyle = window.getComputedStyle(sectionEl);
                                if (computedStyle.display !== 'none' && sectionEl.style.display !== 'none') {{
                                    if (!window[trackingKey].contentViewed) {{
                                        window[trackingKey].contentViewed = true;
                                        console.log('✅ Content viewed (initial check) for section {module_num}.{section_num}');
                                    }}
                                }}
                                
                                // Run completion check
                                if (typeof window[funcName] === 'function') {{
                                    window[funcName]();
                                }}
                            }} else {{
                                // If elements not found, log for debugging
                                if (!sectionEl) console.warn('Section element not found:', sectionId);
                                if (!continueBtn) console.warn('Continue button not found:', 'continue-{module_num}-{section_num}');
                            }}
                        }};
                        
                        // Run initial check multiple times with delays
                        setTimeout(runInitialCheck, 500);
                        setTimeout(runInitialCheck, 1000);
                        setTimeout(runInitialCheck, 2000);
                        setTimeout(runInitialCheck, 3000);
                        setTimeout(runInitialCheck, 5000);
                        
                        // Flashcard interaction tracking
                        if (hasFlashcards) {{
                            const flashcardContainer = document.getElementById('section-{module_num}-{section_num}-flashcards');
                            if (flashcardContainer) {{
                                flashcardContainer.addEventListener('click', function() {{
                                    window[trackingKey].flashcardsInteracted = true;
                                    window[funcName]();
                                }}, {{ once: false }});
                            }}
                        }}
                        
                        // Knowledge check completion tracking
                        if (hasKC) {{
                            const kcContainer = document.getElementById('section-{module_num}-{section_num}-kc');
                            if (kcContainer) {{
                                // Listen for knowledge check completion
                                const kcInputs = kcContainer.querySelectorAll('input[type="radio"]');
                                kcInputs.forEach(input => {{
                                    input.addEventListener('change', function() {{
                                        // Check if correct answer was selected (this will be handled by checkKnowledgeCheck function)
                                        setTimeout(() => {{
                                            const feedback = document.getElementById('kc-feedback-{module_num}');
                                            if (feedback && feedback.textContent.includes('Correct')) {{
                                                window[trackingKey].kcCompleted = true;
                                                window[funcName]();
                                            }}
                                        }}, 100);
                                    }});
                                }});
                            }}
                        }}
                    }})();
                </script>'''
                
                # Close section div
                section_html += '</div>'
                html_parts.append(section_html)
        
        # Handle summary if it exists at the content level
        if isinstance(content, dict) and content.get('summary'):
            html_parts.append(f'''
            <div class="content-section">
                <h3 class="section-title">Module Summary</h3>
                <div class="section-content">{self._format_content(content['summary'])}</div>
            </div>''')
        
        return ''.join(html_parts) if html_parts else '<p>No content available.</p>'
    
    def _inject_interactives_into_last_section(self, content_html: str, interactives_html: str, module_num: int, last_section_num: int) -> str:
        """Inject flashcards, knowledge check, and continue button into the last section"""
        last_section_id = f'module-{module_num}-section-{last_section_num}'
        # Find the last section's closing div and insert interactives before it
        pattern = f'(<div class="content-section" id="{last_section_id}"[^>]*>.*?</div>\\s*</div>)'
        import re
        replacement = f'\\1{interactives_html}'
        content_html = re.sub(pattern, replacement, content_html, flags=re.DOTALL)
        return content_html
        
        # Handle summary if it exists at the content level
        if isinstance(content, dict) and content.get('summary'):
            html_parts.append(f'''
            <div class="content-section">
                <h3 class="section-title">Module Summary</h3>
                <div class="section-content">{self._format_content(content['summary'])}</div>
            </div>''')
        
        return ''.join(html_parts) if html_parts else '<p>No content available.</p>'
    
    def _build_knowledge_check_html(self, kc: Dict, module_num: int) -> str:
        """Build knowledge check HTML"""
        question = self._escape_html(kc.get('question', ''))
        options = kc.get('options', {})
        
        options_html = []
        for key, value in options.items():
            options_html.append(
                f'<label class="option-label">'
                f'<input type="radio" name="kc-{module_num}" value="{key}" onchange="checkKnowledgeCheck({module_num}, \'{key}\')" disabled>'
                f'<span>{key}. {self._escape_html(value)}</span>'
                f'</label>'
            )
        
        return f'''
        <div class="knowledge-check" id="kc-{module_num}" style="display: none;">
            <h3>Knowledge Check</h3>
            <div class="question-block">
                <p class="question-text">{question}</p>
                <div class="options">
                    {''.join(options_html)}
                </div>
                <div id="kc-feedback-{module_num}" class="feedback"></div>
            </div>
        </div>
        <div id="kc-lock-message-{module_num}" class="lock-message" style="display: block;">
            <p>🔒 Please listen to the audio completely before attempting the knowledge check.</p>
        </div>'''
    
    def _build_flashcards_html(self, flashcards: List[Dict], module_num: int, section_num: int = None) -> str:
        """Build flashcards HTML with section-specific IDs"""
        if not flashcards:
            return ""
        
        cards_html = []
        for idx, card in enumerate(flashcards):
            front = self._escape_html(card.get('front', ''))
            back = self._escape_html(card.get('back', ''))
            # Make card IDs unique per section to avoid conflicts
            if section_num is not None:
                card_id = f"fc-{module_num}-{section_num}-{idx}"
            else:
                card_id = f"fc-{module_num}-{idx}"
            
            cards_html.append(f'''
            <div class="flashcard" id="{card_id}" onclick="flipCard('{card_id}')">
                <div class="flashcard-inner">
                    <div class="flashcard-front">
                        <p>{front}</p>
                        <span class="flip-hint">Click to flip</span>
                    </div>
                    <div class="flashcard-back">
                        <p>{back}</p>
                    </div>
                </div>
            </div>''')
        
        # Use section-specific ID for flashcards section container
        section_suffix = f"-{section_num}" if section_num is not None else ""
        return f'''
        <div class="flashcards-section" id="flashcards-{module_num}{section_suffix}">
            <h3>📚 Interactive Flashcards</h3>
            <p>Click on each card to flip and learn key concepts!</p>
            <div class="flashcards-container">
                {''.join(cards_html)}
            </div>
        </div>'''
    
    def _get_quiz_section(self, quiz: Dict) -> str:
        """Build quiz section HTML"""
        if not quiz or 'questions' not in quiz:
            return ""
        
        questions_html = []
        for idx, question in enumerate(quiz['questions']):
            q_html = f'<div class="question-block" id="q-{idx}">'
            q_html += f'<p class="question-number">Question {idx + 1}</p>'
            q_html += f'<p class="question-text">{self._escape_html(question.get("question", ""))}</p>'
            q_html += '<div class="options">'
            
            for key, value in question.get('options', {}).items():
                q_html += f'<label class="option-label">'
                q_html += f'<input type="radio" name="quiz-q-{idx}" value="{key}">'
                q_html += f'<span>{key}. {self._escape_html(value)}</span>'
                q_html += '</label>'
            
            q_html += '</div>'
            q_html += f'<div id="quiz-feedback-{idx}" class="feedback"></div>'
            q_html += '</div>'
            questions_html.append(q_html)
        
        return f'''
        <section class="quiz-intro-section" id="quizIntroSection" style="display: none;">
            <div class="quiz-intro-content">
                <h2>Final Quiz</h2>
                <p>You have completed all modules. Ready to test your knowledge?</p>
                <p>The quiz consists of {len(quiz.get('questions', []))} questions. You need to score at least 80% to pass.</p>
                <button class="btn-primary btn-start-quiz" onclick="startQuiz()">Start Quiz</button>
            </div>
        </section>
        <section class="quiz-section" id="quizSection" style="display: none;">
            <div class="quiz-progress-bar">
                <div class="quiz-progress-fill" id="quizProgressFill"></div>
                <span class="quiz-progress-text" id="quizProgressText">Question 1 of {len(quiz.get('questions', []))}</span>
            </div>
            <div id="quizSlideContainer" class="quiz-slide-container">
                <!-- Quiz questions will be shown one at a time -->
            </div>
            <div class="quiz-navigation" id="quiz-navigation">
                <button class="btn-primary" id="quizNextBtn" onclick="nextQuizQuestion()" disabled>Next</button>
            </div>
        </section>
        <section class="quiz-results-section" id="quizResultsSection" style="display: none;">
            <div class="quiz-results-page" id="quizResultsPage"></div>
        </section>'''
    
    def _get_completion_section(self) -> str:
        return '''
        <section class="completion-section" id="completionSection" style="display: none;">
            <div class="completion-content">
                <h2>Thank You for Learning!</h2>
                <p>Congratulations! You have successfully completed the course.</p>
                <p>We hope you found this course valuable and informative.</p>
                <button class="btn-primary btn-exit" onclick="exitCourse()">Exit Course</button>
            </div>
        </section>'''
    
    def _get_html_footer(self, course_data: Dict) -> str:
        course_json = json.dumps(course_data).replace('</script>', '<\\/script>')
        js_content = self._get_js_content()
        return f'''
    <script>
        window.courseData = {course_json};
        {js_content}
    </script>
</body>
</html>'''
    
    def _format_content(self, content: str) -> str:
        """Format content with paragraphs"""
        if not content:
            return ""
        # Split by double newlines for paragraphs
        paragraphs = content.split('\n\n')
        formatted = []
        for para in paragraphs:
            para = para.strip().replace('\n', '<br>')
            if para:
                formatted.append(f'<p>{self._escape_html(para)}</p>')
        return ''.join(formatted)
    
    def _escape_html(self, text: Any) -> str:
        """Escape HTML special characters"""
        if text is None:
            return ""
        text = str(text)
        return (text.replace("&", "&amp;")
                   .replace("<", "&lt;")
                   .replace(">", "&gt;")
                   .replace('"', "&quot;")
                   .replace("'", "&#039;"))
    
    def _get_xapi_wrapper_content(self) -> str:
        """Get official ADL xAPI Wrapper content from file"""
        # Read the official ADL xAPIWrapper v1.11.0 from the project directory
        import os
        wrapper_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'xapiwrapper.min.js')
        try:
            with open(wrapper_path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            logger.error(f"Official xAPIWrapper not found at {wrapper_path}")
            raise FileNotFoundError(f"Official ADL xAPIWrapper file not found at: {wrapper_path}. Please ensure xapiwrapper.min.js is in the project root.")

    def _get_css_content(self) -> str:
        """Get complete CSS content"""
        return """
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Roboto', sans-serif;
    font-size: 14pt;
    line-height: 1.6;
    color: #333;
    background-color: #f5f5f5;
    margin: 0;
    padding: 0;
}

.course-container {
    width: 100%;
    margin: 0;
    background: white;
    min-height: 100vh;
    padding: 0;
}

.course-layout {
    display: flex;
    min-height: 100vh;
}

/* Home Screen Styles */
.home-screen {
    width: 100%;
    min-height: 100vh;
    background: white;
    display: flex;
    flex-direction: column;
}

.home-top-section {
    width: 100%;
    min-height: 50vh;
    background-color: #215991;
    background-size: cover;
    background-position: center;
    background-repeat: no-repeat;
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
}

/* Dark overlay for better text readability with subtle blur effect */
.home-top-section::after {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: linear-gradient(to bottom, rgba(0, 0, 0, 0.4), rgba(0, 0, 0, 0.2));
    backdrop-filter: blur(2px);
    -webkit-backdrop-filter: blur(2px);
    z-index: 1;
}

.home-header-overlay {
    position: relative;
    z-index: 2;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 60px 40px;
    text-align: center;
}

.home-course-title {
    font-size: 48pt;
    font-weight: 700;
    text-align: center;
    margin: 0 0 30px 0;
    line-height: 1.2;
    color: white;
    text-shadow: 2px 2px 4px rgba(0, 0, 0, 0.5);
    max-width: 900px;
}

.btn-start-course {
    background: white;
    color: #000000;
    border: none;
    padding: 18px 50px;
    font-size: 16pt;
    font-weight: 600;
    border-radius: 8px;
    cursor: pointer;
    transition: all 0.3s;
    text-transform: uppercase;
    letter-spacing: 1px;
    margin-top: 20px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
}

.btn-start-course:hover {
    background: #f5f5f5;
    transform: translateY(-2px);
    box-shadow: 0 6px 16px rgba(0, 0, 0, 0.4);
}

.home-content-section {
    width: 100%;
    background: white;
    padding: 60px 80px;
    max-width: 1200px;
    margin: 0 auto;
}

.home-content-heading {
    font-size: 24pt;
    color: #025e9b;
    font-weight: 600;
    margin-bottom: 20px;
}

.home-content-description {
    font-size: 15pt;
    color: #333;
    line-height: 1.8;
    margin-bottom: 20px;
}

.home-content-overview {
    font-size: 15pt;
    color: #333;
    line-height: 1.8;
    margin-bottom: 30px;
}

.home-learning-objectives {
    margin-top: 30px;
}

.objectives-intro {
    font-size: 15pt;
    color: #333;
    margin-bottom: 15px;
    font-weight: 500;
}

.learning-objectives-list {
    list-style: none;
    padding: 0;
    margin: 0;
}

/* Course Instructions Section Styles */
.course-instructions-section {
    width: 100%;
    min-height: 100vh;
    background: white;
    display: flex;
    flex-direction: column;
}

.instructions-header {
    background: #215991;
    color: white;
    padding: 40px 60px;
    width: 100%;
}

.instructions-header-content {
    max-width: 1200px;
    margin: 0 auto;
}

.instructions-lesson-number {
    font-size: 14pt;
    color: rgba(255, 255, 255, 0.9);
    margin-bottom: 10px;
    font-weight: 400;
}

.instructions-title {
    font-size: 36pt;
    font-weight: 700;
    margin: 0 0 15px 0;
    color: white;
}

.instructions-header-line {
    width: 60px;
    height: 3px;
    background: white;
    margin-top: 10px;
}

.instructions-content {
    flex: 1;
    padding: 40px 60px;
    max-width: 1200px;
    margin: 0 auto;
    width: 100%;
    font-size: 15pt;
    line-height: 1.8;
    color: #333;
}

.instructions-content p {
    margin-bottom: 20px;
}

.instructions-audio-player {
    padding: 20px 60px;
    max-width: 1200px;
    margin: 0 auto;
    width: 100%;
    border-top: 1px solid #e0e0e0;
}

.instructions-audio-player audio {
    width: 100%;
    height: 50px;
}

.instructions-navigation-bar {
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    background: white;
    border-top: 2px solid #000;
    padding: 15px 60px;
    display: flex;
    align-items: center;
    z-index: 1000;
}

.nav-bar-locked {
    display: flex;
    align-items: center;
    gap: 10px;
    color: #000;
    font-size: 14pt;
}

.nav-bar-unlocked {
    display: none;
    align-items: center;
    gap: 10px;
}

.nav-lock-icon {
    font-size: 18pt;
}

.nav-lock-text {
    font-weight: 500;
}

.nav-continue-button {
    background: #025e9b;
    color: white;
    border: none;
    padding: 12px 30px;
    font-size: 14pt;
    font-weight: 600;
    border-radius: 6px;
    cursor: pointer;
    margin-left: auto;
    transition: all 0.3s;
}

.nav-continue-button:hover:not(:disabled) {
    background: #034a7a;
    transform: translateY(-1px);
}

.nav-continue-button:disabled {
    background: #ccc;
    cursor: not-allowed;
}

/* Responsive adjustments for instructions */
@media (max-width: 768px) {
    .instructions-header {
        padding: 30px 20px;
    }
    
    .instructions-content {
        padding: 30px 20px;
    }
    
    .instructions-audio-player {
        padding: 20px;
    }
    
    .instructions-navigation-bar {
        padding: 15px 20px;
    }
    
    .instructions-title {
        font-size: 28pt;
    }
}

.learning-objectives-list li {
    font-size: 15pt;
    color: #333;
    line-height: 1.8;
    margin: 10px 0;
    padding-left: 25px;
    position: relative;
}

.learning-objectives-list li::before {
    content: "•";
    color: #025e9b;
    font-weight: bold;
    position: absolute;
    left: 0;
    font-size: 20pt;
}

@media (max-width: 768px) {
    .home-top-section {
        flex-direction: column;
        min-height: auto;
    }
    
    .home-left-panel {
        min-height: 50vh;
        padding: 40px 20px;
    }
    
    .home-course-title {
        font-size: 24pt;
    }
    
    .home-content-section {
        padding: 40px 20px;
    }
    
    .home-content-heading {
        font-size: 20pt;
    }
}

.sidebar {
    width: 280px;
    background: #f5f5f5;
    border-right: 2px solid #ddd;
    padding: 0;
    position: fixed;
    height: 100vh;
    overflow-y: auto;
    z-index: 1000;
    transition: transform 0.3s ease, display 0.3s ease;
    left: 0;
    top: 0;
}

.sidebar-header {
    background: #4a4a4a;
    background-image: linear-gradient(rgba(0,0,0,0.3), rgba(0,0,0,0.3)), url('data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200"><rect fill="%234a4a4a" width="400" height="200"/></svg>');
    background-size: cover;
    background-position: center;
    color: white;
    padding: 30px 20px;
    text-align: center;
    border-bottom: 2px solid #3a3a3a;
    position: relative;
    min-height: 180px;
    display: flex;
    flex-direction: column;
    justify-content: center;
}

.sidebar-header h3 {
    font-size: 22pt;
    font-weight: 700;
    margin: 0 0 15px 0;
    line-height: 1.3;
    text-shadow: 2px 2px 4px rgba(0,0,0,0.5);
    z-index: 1;
}

.sidebar-progress {
    margin-top: 15px;
    z-index: 1;
}

.sidebar-progress-bar {
    width: 100%;
    height: 8px;
    background: rgba(255, 255, 255, 0.2);
    border-radius: 4px;
    overflow: hidden;
    margin-bottom: 8px;
}

.sidebar-progress-fill {
    height: 100%;
    background: #4da1d9;
    transition: width 0.3s ease;
}

.sidebar-progress-text {
    font-size: 11pt;
    color: rgba(255, 255, 255, 0.9);
    font-weight: 500;
}

.sidebar-toggle {
    display: none;
    position: fixed;
    top: 10px;
    left: 10px;
    z-index: 1001;
    background: #025e9b;
    color: white;
    border: none;
    padding: 10px 15px;
    font-size: 20pt;
    cursor: pointer;
    border-radius: 4px;
}

.sidebar-nav {
    padding: 0;
    background: #f5f5f5;
}

.sidebar-nav h4 {
    display: none; /* Hide "Modules" heading */
}

.module-list {
    list-style: none;
    padding: 0;
    margin: 0;
    background: #f5f5f5;
}

.module-nav-item {
    display: flex;
    align-items: center;
    padding: 12px 20px;
    cursor: pointer;
    border-bottom: 1px solid #e0e0e0;
    transition: all 0.2s;
    position: relative;
    background: #f5f5f5;
}

.module-nav-item:hover:not(.locked) {
    background: #ebebeb;
}

.module-nav-item.active {
    background: #ffffff;
    border-left: none;
}

.module-nav-item.locked {
    cursor: not-allowed;
    opacity: 0.5;
    background: #f5f5f5;
}

.module-nav-item.completed {
    cursor: pointer;
    opacity: 0.8;
    background: #f5f5f5;
    border-left: none;
}

.module-nav-item.completed:hover {
    background: #ebebeb;
    opacity: 1;
}

.module-nav-item.completed .module-nav-title {
    color: #666;
}

/* Radio button-like circle indicator */
.module-nav-circle {
    width: 16px;
    height: 16px;
    border-radius: 50%;
    border: 2px solid #ccc;
    background: transparent;
    margin-right: 12px;
    flex-shrink: 0;
    transition: all 0.2s;
}

.module-nav-item.active .module-nav-circle {
    background: #025e9b;
    border-color: #025e9b;
    box-shadow: 0 0 0 2px rgba(2, 94, 155, 0.2);
}

.module-nav-item.locked .module-nav-circle {
    border-color: #ccc;
    background: #f5f5f5;
    opacity: 0.5;
}

.module-nav-item.completed .module-nav-circle {
    border-color: #999;
    background: transparent;
}

.module-nav-item.completed:hover .module-nav-circle {
    border-color: #666;
}

.module-nav-number {
    display: none; /* Hide numbers, use circles instead */
}

.module-nav-title {
    flex: 1;
    font-size: 13pt;
    color: #333;
    line-height: 1.5;
    font-weight: 400;
}

.module-nav-item.active .module-nav-title {
    color: #025e9b;
    font-weight: 500;
}

.module-nav-item.locked .module-nav-title {
    color: #999;
}

.module-nav-item.completed .module-nav-title {
    color: #666;
}

.module-status {
    margin-left: auto;
    font-size: 12pt;
    display: flex;
    align-items: center;
}

.status-icon {
    display: inline-block;
    margin-left: 8px;
}

.module-nav-item.locked .status-icon.locked-icon {
    display: inline-block;
    color: #999;
    font-size: 14pt;
}

.module-nav-item:not(.locked) .status-icon.locked-icon {
    display: none;
}

.main-content {
    flex: 1;
    margin-left: 280px;
    min-height: 100vh;
}

@media (max-width: 768px) {
    .sidebar {
        transform: translateX(-100%);
    }
    
    .sidebar.open {
        transform: translateX(0);
    }
    
    .sidebar-toggle {
        display: block;
    }
    
    .main-content {
        margin-left: 0;
    }
}

.course-header {
    background: linear-gradient(135deg, #025e9b 0%, #4da1d9 100%);
    color: white;
    padding: 30px;
    text-align: center;
}

.course-title {
    font-size: 26pt;
    font-weight: 700;
    margin-bottom: 20px;
}

.progress-bar {
    width: 100%;
    height: 10px;
    background: rgba(255, 255, 255, 0.3);
    border-radius: 5px;
    overflow: hidden;
    margin-top: 20px;
}

.progress-fill {
    height: 100%;
    background: white;
    transition: width 0.3s ease;
}

.course-outline {
    padding: 40px;
    min-height: calc(100vh - 200px);
    display: flex;
    flex-direction: column;
    justify-content: center;
}

.course-outline h2 {
    font-size: 20pt; /* Reduced from 26pt */
    color: #025e9b;
    margin-bottom: 20px;
}

.course-description {
    font-size: 14pt; /* Reduced from 17pt */
    color: #4da1d9;
    margin-bottom: 30px;
    line-height: 1.8;
}

.outline-list {
    list-style: none;
    margin: 30px 0;
}

.outline-item {
    display: flex;
    align-items: center;
    padding: 15px;
    margin: 10px 0;
    background: #f9f9f9;
    border-left: 4px solid #025e9b;
    border-radius: 4px;
}

.module-number {
    font-weight: bold;
    color: #025e9b;
    margin-right: 15px;
    min-width: 100px;
}

.module-section {
    padding: 40px;
    min-height: calc(100vh - 200px);
}

.module-section:first-of-type {
    /* First module should fit above the fold for autoplay */
    padding-top: 20px;
    min-height: calc(100vh - 150px);
}

.module-header {
    border-bottom: 1px solid #e0e0e0;
    padding-bottom: 15px;
    margin-bottom: 20px;
    background: white;
    padding-top: 30px;
    padding-left: 40px;
    padding-right: 40px;
}

.module-title {
    font-size: 24pt;
    color: #333;
    margin-bottom: 8px;
    font-weight: 600;
    position: relative;
    padding-bottom: 10px;
}

.module-title::after {
    content: '';
    position: absolute;
    bottom: 0;
    left: 0;
    width: 60px;
    height: 3px;
    background: #025e9b;
}

.module-progress {
    color: #999;
    font-size: 12pt;
    margin-top: 8px;
    font-weight: 400;
}

.module-review-badge {
    display: inline-block;
    margin-top: 10px;
    padding: 8px 16px;
    background: #e8f5e9;
    color: #2e7d32;
    border-radius: 20px;
    font-size: 12pt;
    font-weight: 500;
    border: 1px solid #4caf50;
}

.review-icon {
    margin-right: 6px;
    font-size: 14pt;
}

.module-content {
    margin: 30px 0;
}

.content-section {
    margin: 10px 0;
    padding: 10px; /* RISE 365: 10 ratio padding top and bottom */
    background: #ffffff; /* Light background for readability */
    border-radius: 8px;
    border: 1px solid #e0e0e0;
}

.content-section:first-of-type {
    /* First section should fit above the fold for autoplay */
    padding-top: 20px;
    min-height: calc(100vh - 200px);
}

.section-title {
    font-size: 20pt; /* Reduced from 26pt */
    color: #025e9b; /* Dark Blue for headings */
    margin-bottom: 15px;
    font-weight: 600;
}

.section-content {
    font-size: 14pt; /* Reduced from 17pt */
    color: #333;
    line-height: 1.8;
}

.concept-block {
    margin: 20px 0;
    padding: 20px;
    background: white;
    border-radius: 6px;
    border-left: 4px solid #4da1d9;
}

.concept-title {
    font-size: 16pt; /* Reduced from 20pt */
    color: #025e9b;
    margin-bottom: 10px;
}

.concept-explanation {
    font-size: 14pt; /* Reduced from 17pt */
    color: #333;
    line-height: 1.8;
}

.scenario-block {
    margin-top: 20px;
    padding: 20px;
    background: #e8f4f8;
    border-radius: 6px;
}

.scenario-block h5 {
    font-size: 15pt; /* Reduced from 18pt */
    color: #025e9b;
    margin-bottom: 10px;
}

.scenario-description {
    font-size: 14pt; /* Reduced from 17pt */
    color: #333;
    margin-bottom: 15px;
}

.scenario-questions {
    font-size: 14pt; /* Reduced from 17pt */
    color: #333;
}

.scenario-questions strong {
    color: #025e9b;
}

.module-image {
    margin: 30px 0;
    text-align: center;
    display: block !important;
    visibility: visible !important;
}

.module-image img {
    max-width: 100%;
    height: auto;
    border-radius: 8px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    display: block !important;
    margin: 0 auto;
}

.module-audio,
.section-audio {
    margin: 30px 0;
    padding: 20px;
    background: #f9f9f9;
    border-radius: 8px;
}

.module-audio audio,
.section-audio audio {
    width: 100%;
    margin-bottom: 10px;
}

/* Disable seeking on audio progress bar */
.module-audio audio::-webkit-media-controls-timeline,
.section-audio audio::-webkit-media-controls-timeline,
.instructions-audio-player audio::-webkit-media-controls-timeline {
    pointer-events: none !important;
    cursor: default !important;
}

.module-audio audio::-webkit-media-controls-current-time-display,
.section-audio audio::-webkit-media-controls-current-time-display,
.instructions-audio-player audio::-webkit-media-controls-current-time-display {
    pointer-events: none !important;
}

.module-audio audio::-webkit-media-controls-time-remaining-display,
.section-audio audio::-webkit-media-controls-time-remaining-display,
.instructions-audio-player audio::-webkit-media-controls-time-remaining-display {
    pointer-events: none !important;
}

/* Disable seeking for Firefox */
.module-audio audio::-moz-media-controls-seek-bar,
.section-audio audio::-moz-media-controls-seek-bar,
.instructions-audio-player audio::-moz-media-controls-seek-bar {
    pointer-events: none !important;
    cursor: default !important;
}

.audio-controls {
    margin: 10px 0;
}

.audio-progress {
    display: none; /* Hidden per user requirements */
}

.knowledge-check, .quiz-section {
    margin: 40px auto;
    padding: 30px;
    background: #f9f9f9;
    border-radius: 8px;
    border: 2px solid #025e9b;
    max-width: 900px;
    width: 95%;
}

.knowledge-check h3, .quiz-section h2 {
    font-size: 26pt;
    color: #025e9b;
    margin-bottom: 20px;
}

.question-block {
    margin: 20px 0;
    padding: 20px;
    background: white;
    border-radius: 6px;
}

.question-text {
    font-size: 17pt;
    color: #333;
    margin-bottom: 15px;
    font-weight: 500;
}

.options {
    margin: 15px 0;
}

.option-label {
    display: block;
    padding: 12px;
    margin: 8px 0;
    background: white;
    border: 2px solid #ddd;
    border-radius: 4px;
    cursor: pointer;
    transition: all 0.3s;
    font-size: 17pt;
}

.option-label:hover {
    border-color: #4da1d9;
    background: #f0f7fc;
}

.option-label input[type="radio"]:checked + span {
    color: #025e9b;
    font-weight: bold;
}

.feedback {
    margin-top: 15px;
    padding: 15px;
    border-radius: 4px;
    font-size: 16pt;
}

.feedback.correct {
    background: #d4edda;
    color: #155724;
    border: 1px solid #c3e6cb;
}

.feedback.incorrect {
    background: #f8d7da;
    color: #721c24;
    border: 1px solid #f5c6cb;
}

.lock-message {
    margin-top: 15px;
    padding: 15px;
    border-radius: 4px;
    font-size: 16pt;
    background: #fff3cd;
    color: #856404;
    border: 1px solid #ffeaa7;
}

.btn-primary, .btn-secondary {
    padding: 15px 30px;
    font-size: 17pt;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    transition: all 0.3s;
    margin: 10px;
}

.btn-primary {
    background: #025e9b;
    color: white;
}

.btn-primary:hover:not(:disabled) {
    background: #034a7a;
}

.btn-primary:disabled {
    background: #ccc;
    cursor: not-allowed;
}

.btn-secondary {
    background: #4da1d9;
    color: white;
}

.btn-secondary:hover {
    background: #3a8bc4;
}

.module-navigation {
    display: flex;
    justify-content: space-between;
    margin: 40px 0;
    padding-top: 20px;
    border-top: 2px solid #ddd;
}

.btn-continue {
    width: 100%; /* RISE 365: Full width buttons */
    max-width: 100%;
    margin: 20px 0;
    padding: 18px 30px;
    font-size: 18pt;
    font-weight: 600;
    background: #025e9b; /* Dark Blue */
    color: white;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    transition: background 0.3s;
}

.btn-continue:hover:not(:disabled) {
    background: #014a7a;
}

.btn-continue:disabled {
    background: #cccccc;
    cursor: not-allowed;
    opacity: 0.6;
}

.section-navigation {
    margin-top: 30px;
    padding-top: 20px;
    border-top: 1px solid #e0e0e0;
}

.completion-section {
    padding: 60px 40px;
    text-align: center;
    min-height: calc(100vh - 200px);
    display: flex;
    align-items: center;
    justify-content: center;
}

.completion-content {
    max-width: 600px;
    background: white;
    padding: 40px;
    border-radius: 12px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
}

.completion-content h2 {
    font-size: 26pt;
    color: #025e9b;
    margin-bottom: 20px;
}

.completion-content p {
    font-size: 17pt;
    color: #333;
    margin: 15px 0;
    line-height: 1.6;
}

/* Quiz Intro Section */
.quiz-intro-section {
    width: 100%;
    /* adjust for header so the card appears centered in the viewport */
    min-height: calc(100vh - 140px);
    text-align: center;
    display: flex;
    align-items: center;
    justify-content: center;
    background: white;
    padding: 40px 20px;
    box-sizing: border-box;
}

.quiz-intro-content {
    max-width: 700px;
    width: 100%;
    margin: 0 auto; /* ensure horizontal centering if parent layout shifts */
    background: white;
    padding: 40px;
    border-radius: 12px;
    box-shadow: 0 6px 14px rgba(0, 0, 0, 0.12);
}

.quiz-intro-content h2 {
    font-size: 26pt;
    color: #025e9b;
    margin-bottom: 20px;
}

.quiz-intro-content p {
    font-size: 17pt;
    color: #333;
    margin: 15px 0;
    line-height: 1.6;
}

.btn-start-quiz {
    margin-top: 30px;
    padding: 18px 50px;
    font-size: 18pt;
    font-weight: 600;
}

/* Quiz Slide Format */
.quiz-progress-bar {
    width: 100%;
    height: 40px;
    background: #f0f0f0;
    border-radius: 20px;
    margin: 20px 0;
    position: relative;
    overflow: hidden;
}

.quiz-progress-fill {
    height: 100%;
    background: linear-gradient(90deg, #025e9b 0%, #4da1d9 100%);
    transition: width 0.3s ease;
    border-radius: 20px;
    width: 0%;
}

.quiz-progress-text {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    font-weight: 600;
    color: #333;
    font-size: 14pt;
}

.quiz-slide-container {
    min-height: 400px;
    padding: 40px;
    max-width: 900px;
    margin: 0 auto;
    width: 95%;
}

.quiz-slide {
    display: none;
    animation: slideIn 0.3s ease;
}

.quiz-slide.active {
    display: block;
}

@keyframes slideIn {
    from {
        opacity: 0;
        transform: translateX(20px);
    }
    to {
        opacity: 1;
        transform: translateX(0);
    }
}

.quiz-navigation {
    display: flex;
    justify-content: space-between;
    margin: 30px 0;
    padding: 20px 40px;
    border-top: 2px solid #ddd;
}

.quiz-results {
    margin-top: 30px;
    padding: 30px;
    background: #f9f9f9;
    border-radius: 8px;
    text-align: center;
}

.quiz-results-section {
    width: 100%;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    background: white;
    padding: 40px 20px;
    margin: 0;
}

.quiz-results-page {
    max-width: 800px;
    width: 100%;
    text-align: center;
    padding: 40px;
    background: white;
    border-radius: 12px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
}

.quiz-results-page h3 {
    font-size: 32pt;
    color: #025e9b;
    margin-bottom: 20px;
}

.quiz-results-page > p:first-of-type {
    font-size: 24pt;
    color: #333;
    margin-bottom: 30px;
}

.quiz-results-content {
    max-width: 600px;
    margin: 0 auto;
}

.quiz-score, .quiz-percentage {
    font-size: 18pt;
    margin: 15px 0;
    color: #333;
}

.quiz-percentage strong {
    font-size: 24pt;
    color: #025e9b;
}

.btn-exit {
    margin-top: 30px;
    padding: 18px 50px;
    font-size: 18pt;
    font-weight: 600;
}

.certificate-section {
    margin-top: 30px;
    padding: 30px;
    background: #e8f5e9;
    border-radius: 8px;
    border-left: 5px solid #4caf50;
    text-align: center;
}

.certificate-section h4 {
    color: #4caf50;
    font-size: 20pt;
    margin-bottom: 15px;
    margin-top: 0;
}

.certificate {
    margin-top: 20px;
    padding: 20px;
    background: white;
    border: 2px solid #4caf50;
    border-radius: 8px;
}

.certificate h3 {
    color: #4caf50;
    font-size: 22pt;
    margin-bottom: 15px;
}

.try-again-section {
    margin-top: 30px;
    padding: 30px;
    background: #fff3cd;
    border-radius: 8px;
    border-left: 5px solid #ff9800;
    text-align: center;
}

.try-again-section h4 {
    color: #ff9800;
    font-size: 20pt;
    margin-bottom: 15px;
    margin-top: 0;
}

.try-again-section p {
    color: #333;
    font-size: 16pt;
    margin-bottom: 25px;
}

/* Flashcards */
.flashcards-section {
    margin: 40px 0;
    padding: 30px;
    background: #f9f9f9;
    border-radius: 8px;
}

.flashcards-section h3 {
    font-size: 26pt;
    color: #025e9b;
    margin-bottom: 15px;
}

.flashcards-container {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
    gap: 20px;
    margin-top: 20px;
}

.flashcard {
    perspective: 1000px;
    min-height: 200px;
    max-height: none; /* Allow cards to expand to fit content */
    height: auto;
    cursor: pointer;
}

.flashcard-inner {
    position: relative;
    width: 100%;
    height: 100%;
    text-align: center;
    transition: transform 0.6s;
    transform-style: preserve-3d;
}

.flashcard.flipped .flashcard-inner {
    transform: rotateY(180deg);
}

.flashcard-front, .flashcard-back {
    position: absolute;
    width: 100%;
    height: 100%;
    min-height: 200px;
    max-height: 300px; /* Limit max height */
    backface-visibility: hidden;
    border-radius: 8px;
    padding: 12px; /* Further reduced padding */
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    overflow: hidden; /* Prevent content overflow */
    box-sizing: border-box;
}

.flashcard-front {
    background: linear-gradient(135deg, #025e9b 0%, #4da1d9 100%);
    color: white;
}

.flashcard-back {
    background: white;
    color: #333;
    transform: rotateY(180deg);
    border: 2px solid #025e9b;
}

.flashcard-front p, .flashcard-back p {
    font-size: 11pt; /* Further reduced */
    font-weight: 500;
    margin: 0;
    padding: 8px; /* Further reduced padding */
    word-wrap: break-word;
    overflow-wrap: break-word;
    line-height: 1.2; /* Even tighter line height */
    white-space: normal;
    overflow: hidden; /* Prevent overflow */
    text-overflow: clip;
    /* Ensure content fits without truncation */
    max-width: 100%;
    max-height: 100%;
    box-sizing: border-box;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    min-height: 0; /* Allow flex shrinking */
    hyphens: auto; /* Allow word breaking */
}

.flip-hint {
    font-size: 12pt;
    opacity: 0.8;
    margin-top: 10px;
}

@media (max-width: 768px) {
    .course-outline, .module-section {
        padding: 20px;
    }
    
    .course-title, .module-title {
        font-size: 22pt;
    }
    
    body {
        font-size: 15pt;
    }
    
    .flashcards-container {
        grid-template-columns: 1fr;
    }
}
"""
    
    def _get_js_content(self) -> str:
        """Get complete JavaScript content"""
        return """
let currentModule = 0;
let totalModules = 0;
let knowledgeChecksCompleted = {};
let quizAnswers = {};
let modulesCompleted = {}; // Track which modules are completed

// Section-level tracking (RISE 365: Continue button after each section)
let currentSection = { module: 0, section: 0 };
let sectionsCompleted = {}; // Track completed sections: "module.section"
let sectionAudioPlayed = {}; // Track if audio finished for each section: "module.section"
let sectionContentViewed = {}; // Track if content viewed for each section: "module.section"


// xAPI Initialization State
let xapiInitialized = false;
let courseURI = "";
let registrationId = "";
let xapiEndpoint = "";
let xapiAuth = "";
let xapiActor = null;

// LMS-specific Launch Parameters (EmpowerLMS / Hygiena)
let lmsSubscriptionId = "";
let lmsStudentID = "";
let lmsPortalId = "";
let lmsIdentifier = "";


document.addEventListener('DOMContentLoaded', function() {
    // Initialize xAPI connection
    initXAPI();
    
    totalModules = document.querySelectorAll('.module-section').length;
    
    // Ensure all sections are hidden initially - only shown after Start Course is clicked
    document.querySelectorAll('.content-section').forEach(section => {
        section.style.display = 'none';
    });
    
    // Initialize section completion tracking
    // All sections start with Continue button disabled until audio completes and content is viewed
    document.querySelectorAll('.content-section').forEach(section => {
        const sectionId = section.id;
        const matches = sectionId.match(/module-(\\d+)-section-(\\d+)/);
        if (matches) {
            const moduleNum = parseInt(matches[1]);
            const sectionNum = parseInt(matches[2]);
            const sectionKey = `${moduleNum}.${sectionNum}`;
            sectionAudioPlayed[sectionKey] = false;
            sectionContentViewed[sectionKey] = false;
            
            // Set up audio completion tracking
            const audio = section.querySelector('audio');
            if (audio) {
                const checkAudioComplete = () => {
                    sectionAudioPlayed[sectionKey] = true;
                    checkSectionCompletion(moduleNum, sectionNum);
                };
                
                audio.addEventListener('ended', checkAudioComplete, { once: true });
                
                // For chunked audio, track when all chunks are done
                if (audio.hasAttribute('data-chunked')) {
                    // Track chunk completion via global function if available
                    const audioId = audio.id;
                    const originalLoadNext = window['loadNextChunk_' + moduleNum + '_' + sectionNum];
                    if (originalLoadNext) {
                        let chunkCount = 0;
                        const maxChunks = parseInt(audio.getAttribute('data-total-chunks') || '1');
                        window['loadNextChunk_' + moduleNum + '_' + sectionNum] = function() {
                            originalLoadNext();
                            chunkCount++;
                            if (chunkCount >= maxChunks) {
                                checkAudioComplete();
                            }
                        };
                    }
                }
            } else {
                // No audio - mark as played immediately
                sectionAudioPlayed[sectionKey] = true;
            }
            
            // Set up scroll tracking to detect content viewing
            const observer = new IntersectionObserver((entries) => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        sectionContentViewed[sectionKey] = true;
                        checkSectionCompletion(moduleNum, sectionNum);
                    }
                });
            }, { threshold: 0.8 }); // Consider viewed when 80% scrolled
            
            observer.observe(section);
        }
    });
});

function checkSectionCompletion(moduleNum, sectionNum) {
    const sectionKey = `${moduleNum}.${sectionNum}`;
    const audioPlayed = sectionAudioPlayed[sectionKey] || false;
    const contentViewed = sectionContentViewed[sectionKey] || false;
    
    // Get the module data to check if this is the last section
    const moduleData = window.courseData?.modules?.[moduleNum - 1];
    const contentData = moduleData?.content;
    const sections = contentData?.sections || [];
    const totalSections = sections.length;
    const isLastSection = sectionNum === totalSections;
    
    // For the last section, also check knowledge check completion
    let knowledgeCheckPassed = true; // Default to true if no KC
    if (isLastSection && moduleData?.knowledgeCheck) {
        knowledgeCheckPassed = knowledgeChecksCompleted[moduleNum] || false;
    }
    
    // Enable Continue button when all requirements are met
    const continueButton = document.getElementById(`continue-${moduleNum}-${sectionNum}`);
    if (continueButton) {
        const allComplete = audioPlayed && contentViewed && knowledgeCheckPassed;
        if (allComplete) {
            continueButton.disabled = false;
            continueButton.classList.remove('disabled');
            
            // Send xAPI Completed statement if this is the last section of the module
            if (isLastSection && !modulesCompleted[moduleNum]) {
                modulesCompleted[moduleNum] = true;
                
                // Update sidebar if function exists (it's called updateSidebarProgress locally in other parts)
                // But we'll just focus on xAPI here
                
                if (xapiInitialized) {
                    const moduleTitle = moduleData?.title || `Module ${moduleNum}`;
                    const moduleID = courseURI + "/module/" + moduleNum;
                    sendStatement(VERBS.completed, moduleID, moduleTitle, "Learner completed module " + moduleNum);
                    console.log(`Module ${moduleNum} completed`);
                }
            }
        } else {
            continueButton.disabled = true;
            continueButton.classList.add('disabled');
        }
    }
}


// xAPI Helper Functions
// Helper to get URL query parameter
function getUrlParam(name) {
    var match = RegExp('[?&]' + name + '=([^&]*)').exec(window.location.search);
    return match && decodeURIComponent(match[1].replace(/\+/g, ' '));
}

function initXAPI() {
    try {
        console.log("Initializing xAPI...");
        
        // Read ALL parameters directly from the URL (most reliable method)
        xapiEndpoint = getUrlParam('endpoint');
        xapiAuth = getUrlParam('auth');
        registrationId = getUrlParam('registration');
        var actorParam = getUrlParam('actor');
        var activityIdParam = getUrlParam('activity_id');
        var groupingParam = getUrlParam('grouping');
        
        // Parse LMS-specific parameters from URL
        lmsSubscriptionId = getUrlParam('subscriptionId') || "";
        lmsStudentID = getUrlParam('studentID') || "";
        lmsPortalId = getUrlParam('portalId') || "";
        lmsIdentifier = getUrlParam('identifier') || "";
        
        console.log("LMS Params parsed:", { 
            subscriptionId: lmsSubscriptionId ? "present" : "missing",
            studentID: lmsStudentID ? "present" : "missing",
            portalId: lmsPortalId ? "present" : "missing",
            identifier: lmsIdentifier
        });

        
        if (xapiEndpoint) {
            console.log("LRS Endpoint found:", xapiEndpoint);
            
            // Parse actor from URL
            if (actorParam) {
                try {
                    xapiActor = JSON.parse(actorParam);
                    // CRITICAL: Normalize actor fields
                    // SCORM Cloud sends arrays (name:["k p"], account:[{...}])
                    // but xAPI spec requires strings/objects
                    if (Array.isArray(xapiActor.name)) {
                        xapiActor.name = xapiActor.name[0] || "";
                    }
                    if (Array.isArray(xapiActor.account)) {
                        xapiActor.account = xapiActor.account[0] || {};
                    }
                    if (Array.isArray(xapiActor.mbox)) {
                        xapiActor.mbox = xapiActor.mbox[0] || "";
                    }
                    if (Array.isArray(xapiActor.mbox_sha1sum)) {
                        xapiActor.mbox_sha1sum = xapiActor.mbox_sha1sum[0] || "";
                    }
                    if (Array.isArray(xapiActor.openid)) {
                        xapiActor.openid = xapiActor.openid[0] || "";
                    }
                    // CRITICAL: Rename SCORM Cloud's non-standard account field names
                    // SCORM Cloud sends: accountServiceHomePage, accountName
                    // xAPI spec requires: homePage, name
                    if (xapiActor.account && typeof xapiActor.account === 'object') {
                        if (xapiActor.account.accountServiceHomePage && !xapiActor.account.homePage) {
                            xapiActor.account.homePage = xapiActor.account.accountServiceHomePage;
                            delete xapiActor.account.accountServiceHomePage;
                        }
                        if (xapiActor.account.accountName && !xapiActor.account.name) {
                            xapiActor.account.name = xapiActor.account.accountName;
                            delete xapiActor.account.accountName;
                        }
                    }
                    console.log("Actor parsed and normalized:", JSON.stringify(xapiActor));
                } catch(e) {
                    console.warn("Failed to parse actor:", e);
                }
            }
            
            // Log registration ID
            if (registrationId) {
                console.log("Registration ID:", registrationId);
            } else {
                console.warn("No registration ID found in URL");
            }
            
            // Set Course URI from activity_id (MUST match tincan.xml)
            courseURI = activityIdParam || window.location.href.split('?')[0];
            if (courseURI.endsWith('index.html')) {
                courseURI = courseURI.substring(0, courseURI.length - 10);
            }
            if (courseURI.endsWith('/')) {
                courseURI = courseURI.substring(0, courseURI.length - 1);
            }
            
            console.log("Course URI:", courseURI);
            console.log("Auth present:", !!xapiAuth);
            xapiInitialized = true;
            console.log("xAPI initialized successfully!");
        } else {
            console.warn("No LRS endpoint found in URL. xAPI disabled (Standalone Mode).");
        }
    } catch(e) {
        console.error("Failed to initialize xAPI:", e);
    }
}

function generateUUID() {
    if (typeof crypto !== 'undefined' && crypto.randomUUID) {
        return crypto.randomUUID();
    }
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
        var r = Math.random() * 16 | 0, v = c == 'x' ? r : (r & 0x3 | 0x8);
        return v.toString(16);
    });
}


function sendStatement(verb, objectId, objectName, description, score, response) {
    if (!xapiInitialized) return;
    
    try {
        // Build actor (from URL params)
        var actor = xapiActor;
        if (!actor) {
            actor = {"mbox": "mailto:unknown@example.com", "name": "Unknown Learner"};
        }
        
        // Build the statement
        var stmt = {
            "actor": actor,
            "verb": {
                "id": verb.id,
                "display": verb.display
            },
            "object": {
                "id": objectId,
                "objectType": "Activity",
                "definition": {
                    "name": { "en-US": objectName }
                }
            },
            "timestamp": new Date().toISOString()
        };
        
        // Add description
        if (description) {
            stmt.object.definition.description = { "en-US": description };
        }
        
        // CRITICAL: Add context with registration ID
        // This links the statement to the learner's course attempt in the LMS
        stmt.context = {};
        if (registrationId) {
            stmt.context.registration = registrationId;
        }
        
        // LMS-specific fields (EmpowerLMS / Hygiena requirement)
        // These must be top-level fields in the statement
        if (lmsPortalId) stmt.portalId = lmsPortalId;
        if (lmsStudentID) stmt.studentID = lmsStudentID;
        if (lmsSubscriptionId) stmt.subscriptionId = lmsSubscriptionId;
        if (lmsIdentifier) stmt.identifier = lmsIdentifier;
        
        // Ensure statementId is present (some LMSs require it)
        if (!stmt.id) {
            stmt.id = generateUUID();
        }
        stmt.statementId = stmt.id; // redundant but safe for some LMSs

        // Add grouping context so LMS knows which course this belongs to
        stmt.context.contextActivities = {
            "grouping": [{
                "id": courseURI,
                "objectType": "Activity"
            }]
        };
        
        // Add result if score or response provided
        if (score !== null && score !== undefined) {
            if (!stmt.result) stmt.result = {};
            stmt.result.score = {
                "raw": score,
                "min": 0,
                "max": 100,
                "scaled": score / 100
            };
        }
        if (response !== null && response !== undefined) {
            if (!stmt.result) stmt.result = {};
            stmt.result.response = String(response);
        }
        
        // Add success/completion status based on verb
        if (verb.id === "http://adlnet.gov/expapi/verbs/passed") {
            if (!stmt.result) stmt.result = {};
            stmt.result.success = true;
            stmt.result.completion = true;
        } else if (verb.id === "http://adlnet.gov/expapi/verbs/failed") {
            if (!stmt.result) stmt.result = {};
            stmt.result.success = false;
            stmt.result.completion = true;
        } else if (verb.id === "http://adlnet.gov/expapi/verbs/completed") {
            if (!stmt.result) stmt.result = {};
            stmt.result.completion = true;
        }
        
        // Send via ADL xAPIWrapper (official library handles auth, headers)
        if (typeof ADL !== 'undefined' && ADL.XAPIWrapper && ADL.XAPIWrapper.testConfig()) {
            ADL.XAPIWrapper.sendStatement(stmt, function(resp, obj) {
                if (resp && resp.status >= 200 && resp.status < 300) {
                    console.log("xAPI Statement Sent via ADL: " + verb.display["en-US"] + " (HTTP " + resp.status + ")");
                } else {
                    console.error("xAPI Statement FAILED via ADL: HTTP " + (resp ? resp.status : '?') + " - " + (resp ? resp.responseText : 'no response'));
                }
            });
            console.log("xAPI statement sent via ADL wrapper:", stmt);
        } else if (xapiEndpoint) {
            // Fallback: direct XHR if ADL wrapper not available
            var xhr = new XMLHttpRequest();
            var stmtUrl = xapiEndpoint + "statements";
            xhr.open("POST", stmtUrl, true);
            xhr.setRequestHeader("Content-Type", "application/json");
            xhr.setRequestHeader("X-Experience-API-Version", "1.0.3");
            if (xapiAuth) {
                xhr.setRequestHeader("Authorization", xapiAuth);
            }

            xhr.onreadystatechange = function() {
                if (xhr.readyState === 4) {
                    if (xhr.status >= 200 && xhr.status < 300) {
                        console.log("xAPI Statement Sent (fallback): " + verb.display["en-US"] + " (HTTP " + xhr.status + ")");
                    } else {
                        console.error("xAPI Statement FAILED (fallback): HTTP " + xhr.status + " - " + xhr.responseText);
                    }
                }
            };
            xhr.send(JSON.stringify(stmt));
            console.log("xAPI statement sent (fallback XHR):", stmt);
        } else {
            console.warn("No xAPI endpoint or ADL wrapper configured");
        }
        
        // Also send to State API for LMS compatibility (EmpowerLMS / Hygiena)
        // This LMS expects state data via PUT to /activities/state
        if (xapiEndpoint) {
            try {
                // Construct State API URL
                // Note: The LMS uses a specific query string format
                var stateUrl = xapiEndpoint + "activities/state";
                var queryParams = [];
                
                queryParams.push("stateId=cumulative_time"); // Using cumulative_time as seen in logs
                queryParams.push("activityId=" + encodeURIComponent(courseURI));
                queryParams.push("agent=" + encodeURIComponent(JSON.stringify(actor)));
                
                if (registrationId) queryParams.push("registration=" + encodeURIComponent(registrationId));
                if (lmsSubscriptionId) queryParams.push("subscriptionId=" + encodeURIComponent(lmsSubscriptionId));
                if (lmsStudentID) queryParams.push("studentID=" + encodeURIComponent(lmsStudentID));
                if (lmsPortalId) queryParams.push("portalId=" + encodeURIComponent(lmsPortalId));
                if (lmsIdentifier) queryParams.push("identifier=" + encodeURIComponent(lmsIdentifier));
                
                stateUrl += "?" + queryParams.join("&");
                
                // Create simple state payload (suspend_data format)
                // The LMS seems to want {v: 2, d: ...}
                var stateData = {
                    v: 2,
                    d: [100, 111, 110, 101] // Dummy data for now, just to satisfy the call
                };
                
                var stateXhr = new XMLHttpRequest();
                stateXhr.open("PUT", stateUrl, true);
                stateXhr.setRequestHeader("Content-Type", "application/json");
                stateXhr.setRequestHeader("X-Experience-API-Version", "1.0.3");
                if (xapiAuth) {
                    stateXhr.setRequestHeader("Authorization", xapiAuth);
                }
                
                stateXhr.onreadystatechange = function() {
                    if (stateXhr.readyState === 4) {
                        if (stateXhr.status >= 200 && stateXhr.status < 300) {
                            console.log("State API Update Success");
                        } else {
                            console.warn("State API Update Failed: " + stateXhr.status);
                        }
                    }
                };
                stateXhr.send(JSON.stringify(stateData));
            } catch(e) {
                console.error("Error sending State API update:", e);
            }
        }

        
    } catch(e) {
        console.error("Error sending xAPI statement:", e);
    }
}

// xAPI Verbs
const VERBS = {
    initialized: {
        id: "http://adlnet.gov/expapi/verbs/initialized",
        display: { "en-US": "initialized" }
    },
    completed: {
        id: "http://adlnet.gov/expapi/verbs/completed",
        display: { "en-US": "completed" }
    },
    passed: {
        id: "http://adlnet.gov/expapi/verbs/passed",
        display: { "en-US": "passed" }
    },
    failed: {
        id: "http://adlnet.gov/expapi/verbs/failed",
        display: { "en-US": "failed" }
    },
    experienced: {
        id: "http://adlnet.gov/expapi/verbs/experienced",
        display: { "en-US": "experienced" }
    },
    scored: {
        id: "http://adlnet.gov/expapi/verbs/scored",
        display: { "en-US": "scored" }
    }
};

function startCourse() {
    try {
        // Send Initialized statement
        if (xapiInitialized) {
            sendStatement(VERBS.initialized, courseURI, document.title, "Learner initialized the course.");
        }

        // Hide home screen
        const homeScreen = document.getElementById('homeScreen');
        if (homeScreen) {
            homeScreen.style.display = 'none';
        }
        
        // Show Course Instructions section first
        const instructionsSection = document.getElementById('courseInstructionsSection');
        if (instructionsSection) {
            instructionsSection.style.display = 'block';
            window.scrollTo(0, 0);
            
            // Set up audio completion tracking for instructions
            const instructionsAudio = document.getElementById('instructions-audio');
            if (instructionsAudio) {
                // Start audio playback when instructions are shown
                const playAudio = () => {
                    const playPromise = instructionsAudio.play();
                    if (playPromise !== undefined) {
                        playPromise.catch(e => {
                            console.log('Autoplay prevented, will allow manual play:', e);
                        });
                    }
                };
                
                // Try to play audio immediately
                setTimeout(() => {
                    playAudio();
                }, 100);
                
                // Check if audio file exists by trying to load it
                let audioLoaded = false;
                let audioError = false;
                
                // Track when audio loads successfully
                instructionsAudio.addEventListener('loadeddata', function() {
                    audioLoaded = true;
                    console.log('Instructions audio loaded successfully');
                }, { once: true });
                
                // Track when audio completes
                instructionsAudio.addEventListener('ended', function() {
                    unlockInstructionsNavigation();
                }, { once: true });
                
                // Handle audio load error (if file doesn't exist)
                instructionsAudio.addEventListener('error', function() {
                    audioError = true;
                    console.log('Instructions audio not found or failed to load');
                    // Show skip button immediately if audio fails
                    showSkipButton();
                }, { once: true });
                
                // Fallback: If audio doesn't load within 3 seconds, show skip button
                setTimeout(() => {
                    if (!audioLoaded && !audioError) {
                        // Check if audio actually has a source
                        const source = instructionsAudio.querySelector('source');
                        if (source && source.src) {
                            // Try to check if file exists by attempting to play
                            instructionsAudio.load();
                            setTimeout(() => {
                                if (instructionsAudio.readyState === 0 || instructionsAudio.networkState === 3) {
                                    // Audio failed to load - show skip button
                                    console.log('Audio file not found, showing skip button');
                                    showSkipButton();
                                }
                            }, 1000);
                        } else {
                            // No audio source - show skip button
                            showSkipButton();
                        }
                    } else if (audioError) {
                        // Audio error occurred - show skip button
                        showSkipButton();
                    }
                }, 3000);
                
                // Additional fallback: Show skip button after 5 seconds regardless
                setTimeout(() => {
                    const navBar = document.getElementById('instructionsNavBar');
                    if (navBar && navBar.querySelector('.nav-bar-locked').style.display !== 'none') {
                        console.log('Timeout reached, showing skip button');
                        showSkipButton();
                    }
                }, 5000);
                
                // Try to autoplay audio
                setTimeout(() => {
                    instructionsAudio.play().catch(e => {
                        console.log('Instructions audio autoplay prevented:', e);
                    });
                }, 500);
            } else {
                // No audio element - unlock immediately
                setTimeout(() => {
                    unlockInstructionsNavigation();
                }, 1000);
            }
        } else {
            // If instructions section doesn't exist, proceed directly to modules
            proceedToFirstModule();
        }
    } catch (error) {
        console.error('Error in startCourse:', error);
        alert('Error starting course. Please refresh the page and try again.');
    }
}

function showSkipButton() {
    const skipBtn = document.getElementById('instructionsSkipBtn');
    if (skipBtn) {
        skipBtn.style.display = 'block';
    }
}

function unlockInstructionsNavigation() {
    const navBar = document.getElementById('instructionsNavBar');
    if (navBar) {
        const lockedDiv = navBar.querySelector('.nav-bar-locked');
        if (lockedDiv) {
            lockedDiv.style.display = 'none';
        }
        
        // Create and show continue button
        let continueBtn = navBar.querySelector('.nav-continue-button');
        if (!continueBtn) {
            continueBtn = document.createElement('button');
            continueBtn.className = 'nav-continue-button';
            continueBtn.textContent = 'Continue';
            continueBtn.onclick = proceedToFirstModule;
            navBar.appendChild(continueBtn);
        }
        continueBtn.style.display = 'block';
        continueBtn.disabled = false;
    }
}

function proceedToFirstModule() {
    try {
        // Hide instructions section
        const instructionsSection = document.getElementById('courseInstructionsSection');
        if (instructionsSection) {
            instructionsSection.style.display = 'none';
        }
        
        // Show sidebar
        const sidebar = document.getElementById('sidebar');
        if (sidebar) {
            sidebar.style.display = 'block';
        }
        
        // Show main content area
        const mainContent = document.getElementById('mainContent');
        if (mainContent) {
            mainContent.style.display = 'block';
        }
        
        // Set course started flag - enables audio autoplay
        window.courseStarted = true;
        
        // Initialize global fallback for continue buttons
        initializeContinueButtonFallback();
        
        currentModule = 1;
        currentSection.module = 1;
        currentSection.section = 1;
        
        // First module is always unlocked
        modulesCompleted[0] = true; // Module 0 means ready to start
        
        // Ensure modulesCompleted object exists
        if (!modulesCompleted) {
            modulesCompleted = {};
        }
        modulesCompleted[0] = true;
        
        // Hide all module sections first
        document.querySelectorAll('.module-section').forEach(module => {
            module.style.display = 'none';
        });
        
        // Hide all content sections first (in case any are visible)
        document.querySelectorAll('.content-section').forEach(section => {
            section.style.display = 'none';
        });
        
        // Show first section of first module (RISE 365: first lesson fits above fold)
        const firstSection = document.getElementById('module-1-section-1');
        if (firstSection) {
            // Show the parent module-section container
            const firstModule = document.getElementById('module-1');
            if (firstModule) {
                firstModule.style.display = 'block';
            }
            
            // Show the first section
            firstSection.style.display = 'block';
            window.scrollTo(0, 0);
            
            // Stop all other audios first
            document.querySelectorAll('audio').forEach(audio => {
                if (!audio.paused) {
                    audio.pause();
                    audio.currentTime = 0;
                }
            });
            
            // Trigger audio autoplay for first section after a short delay
            setTimeout(() => {
                const firstAudio = firstSection.querySelector('audio');
                if (firstAudio) {
                    // For chunked audio, trigger loadNextChunk
                    if (firstAudio.hasAttribute('data-chunked')) {
                        // Try different function name patterns
                        const loadNextFunc1 = window['loadNextChunk_1_1'];
                        const loadNextFunc2 = window['loadNextChunk_1'];
                        if (typeof loadNextFunc1 === 'function') {
                            loadNextFunc1();
                        } else if (typeof loadNextFunc2 === 'function') {
                            loadNextFunc2();
                        }
                    }
                    // Try to play audio
                    firstAudio.play().catch(e => console.log('Autoplay prevented:', e));
                }
            }, 500);
        } else {
            console.error('First section not found: module-1-section-1');
            // Fallback to module-level navigation
            const firstModule = document.getElementById('module-1');
            if (firstModule) {
                firstModule.style.display = 'block';
            }
        }
        
        updateProgress();
    } catch (error) {
        console.error('Error in proceedToFirstModule:', error);
        alert('Error proceeding to course. Please refresh the page and try again.');
    }
}

function navigateToModule(moduleNum) {
    // Allow revisiting completed modules - only block if module is locked (not completed yet)
    if (moduleNum > 1 && !modulesCompleted[moduleNum - 1] && !modulesCompleted[moduleNum]) {
        alert('Please complete the previous module before proceeding.');
        return;
    }
    
    // Hide all other modules before showing the selected one (but allow revisiting completed ones)
    document.querySelectorAll('.module-section').forEach(module => {
        const moduleId = module.id;
        const match = moduleId.match(/module-(\\d+)/);
        if (match) {
            const modNum = parseInt(match[1]);
            if (modNum !== moduleNum) {
                module.style.display = 'none';
            }
        }
    });
    
    showModule(moduleNum, true); // Pass true to indicate this is a revisit/navigation
}

function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    sidebar.classList.toggle('open');
}

function showModule(moduleNum, isRevisit = false) {
    try {
        // Allow revisiting completed modules - only block if module is locked (not completed yet)
        if (!isRevisit && moduleNum > 1 && !modulesCompleted[moduleNum - 1] && !modulesCompleted[moduleNum]) {
            alert('Please complete the previous module before proceeding.');
            return;
        }
        
        // Stop all currently playing audio to prevent overlap
        document.querySelectorAll('audio').forEach(audio => {
            if (!audio.paused) {
                audio.pause();
                audio.currentTime = 0;
            }
        });
        
        // Reset any chunked audio to start from beginning
        const resetFunc = window['resetAudio_' + moduleNum];
        if (typeof resetFunc === 'function') {
            resetFunc();
        }
        
        // Only reset completion tracking if this is not a revisit
        if (!isRevisit) {
            if (!audioPlayed) audioPlayed = {};
            if (!contentScrolled) contentScrolled = {};
            if (!moduleCompletionStatus) moduleCompletionStatus = {};
            
            audioPlayed[moduleNum] = false;
            contentScrolled[moduleNum] = false;
            moduleCompletionStatus[moduleNum] = {
                audioFinished: false,
                contentViewed: false,
                knowledgeCheckPassed: false
            };
        }

        // Ensure module tracking exists even for revisit navigation (covers modules not visited yet)
        if (!moduleCompletionStatus) moduleCompletionStatus = {};
        if (!audioPlayed) audioPlayed = {};
        if (!contentScrolled) contentScrolled = {};
        if (!moduleCompletionStatus[moduleNum]) {
            moduleCompletionStatus[moduleNum] = {
                audioFinished: false,
                contentViewed: false,
                knowledgeCheckPassed: false
            };
        }
        if (typeof audioPlayed[moduleNum] === 'undefined') audioPlayed[moduleNum] = false;
        if (typeof contentScrolled[moduleNum] === 'undefined') contentScrolled[moduleNum] = false;
        
        // Hide ALL modules first (only show current one)
        document.querySelectorAll('.module-section').forEach(section => {
            section.style.display = 'none';
        });
        
        // Hide quiz and completion sections
        const quizSection = document.getElementById('quizSection');
        if (quizSection) quizSection.style.display = 'none';
        const quizIntroSection = document.getElementById('quizIntroSection');
        if (quizIntroSection) quizIntroSection.style.display = 'none';
        const completionSection = document.getElementById('completionSection');
        if (completionSection) completionSection.style.display = 'none';
        
        const moduleElement = document.getElementById('module-' + moduleNum);
        if (moduleElement) {
            // Show only the current module
            moduleElement.style.display = 'block';
            
            // Show review badge if revisiting a completed module
            const reviewBadge = document.getElementById('review-badge-' + moduleNum);
            if (reviewBadge) {
                if (isRevisit && modulesCompleted[moduleNum]) {
                    reviewBadge.style.display = 'inline-block';
                } else {
                    reviewBadge.style.display = 'none';
                }
            }
            
            // Show only the first section of this module
            const firstSection = document.getElementById(`module-${moduleNum}-section-1`);
            if (firstSection) {
                // Hide all sections of this module first
                document.querySelectorAll(`[id^="module-${moduleNum}-section-"]`).forEach(section => {
                    section.style.display = 'none';
                });
                // Show first section
                firstSection.style.display = 'block';
            }
            
            window.scrollTo(0, 0); // Scroll to top of module
            
            // Update current section tracking
            currentModule = moduleNum;
            currentSection.module = moduleNum;
            currentSection.section = 1;

            // Ensure knowledge check is hidden and fully locked until audio is completed for this module
            const kcContainer = document.getElementById('kc-' + moduleNum);
            const kcLockMessage = document.getElementById('kc-lock-message-' + moduleNum);
            if (kcContainer) {
                if (!moduleCompletionStatus[moduleNum] || !moduleCompletionStatus[moduleNum].audioFinished) {
                    kcContainer.style.display = 'none';
                    if (kcLockMessage) kcLockMessage.style.display = 'block';
                    kcContainer.querySelectorAll('input[type="radio"]').forEach(r => r.disabled = true);
                } else {
                    kcContainer.style.display = 'block';
                    if (kcLockMessage) kcLockMessage.style.display = 'none';
                    kcContainer.querySelectorAll('input[type="radio"]').forEach(r => r.disabled = false);
                }
            }

            // Update sidebar active state
            document.querySelectorAll('.module-nav-item').forEach(item => {
                const itemModuleNum = parseInt(item.getAttribute('data-module'));
                const circle = item.querySelector('.module-nav-circle');
                
                if (itemModuleNum === moduleNum) {
                    item.classList.add('active');
                    item.classList.remove('completed', 'locked'); // Remove completed/locked class when active
                    if (circle) {
                        circle.style.background = '#025e9b';
                        circle.style.borderColor = '#025e9b';
                        circle.style.boxShadow = '0 0 0 2px rgba(2, 94, 155, 0.2)';
                    }
                    // Hide status icons when active
                    const completedIcon = item.querySelector('.completed-icon');
                    const lockedIcon = item.querySelector('.locked-icon');
                    if (completedIcon) completedIcon.style.display = 'none';
                    if (lockedIcon) lockedIcon.style.display = 'none';
                } else {
                    item.classList.remove('active');
                    if (circle) {
                        // Reset circle to default state
                        circle.style.background = 'transparent';
                        circle.style.borderColor = '#ccc';
                        circle.style.boxShadow = 'none';
                    }
                    
                    // Show completed icon if module is completed
                    if (modulesCompleted[itemModuleNum]) {
                        item.classList.add('completed');
                        item.classList.remove('locked');
                        const completedIcon = item.querySelector('.completed-icon');
                        if (completedIcon) completedIcon.style.display = 'inline';
                        const lockedIcon = item.querySelector('.locked-icon');
                        if (lockedIcon) lockedIcon.style.display = 'none';
                        if (circle) {
                            circle.style.borderColor = '#999';
                        }
                    } else if (itemModuleNum > 1 && !modulesCompleted[itemModuleNum - 1]) {
                        // Module is locked
                        item.classList.add('locked');
                        item.classList.remove('completed');
                        const lockedIcon = item.querySelector('.locked-icon');
                        if (lockedIcon) lockedIcon.style.display = 'inline';
                        const completedIcon = item.querySelector('.completed-icon');
                        if (completedIcon) completedIcon.style.display = 'none';
                        if (circle) {
                            circle.style.borderColor = '#ccc';
                            circle.style.background = '#f5f5f5';
                            circle.style.opacity = '0.5';
                        }
                    }
                }
            });
            
            // Lock Continue button until module is completed
            const continueButton = document.getElementById('continue-' + moduleNum);
            if (continueButton) {
                continueButton.disabled = true;
                continueButton.textContent = 'Continue';
            }
        
        // Track scrolling to detect when user has viewed content
        let scrollTimeout;
        const moduleContent = moduleElement.querySelector('.module-content');
        if (moduleContent) {
            const checkScroll = () => {
                const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
                const windowHeight = window.innerHeight;
                const documentHeight = document.documentElement.scrollHeight;
                
                // Consider content viewed if user has scrolled through most of it
                if (scrollTop + windowHeight >= documentHeight - 100) {
                    contentScrolled[moduleNum] = true;
                    moduleCompletionStatus[moduleNum].contentViewed = true;
                    checkModuleCompletion(moduleNum);
                }
            };
            
            window.addEventListener('scroll', () => {
                clearTimeout(scrollTimeout);
                scrollTimeout = setTimeout(checkScroll, 500);
            });
            
            // Also check on initial load if content is short
            setTimeout(checkScroll, 1000);
        }
        
        // Update progress
        updateProgress();
        
        // Play audio for this module only after all others are stopped
        const audio = moduleElement.querySelector('audio');
        if (audio) {
            audio.currentTime = 0; // Reset audio to beginning
            
            // Track audio completion
            const trackAudioCompletion = () => {
                audioPlayed[moduleNum] = true;
                moduleCompletionStatus[moduleNum].audioFinished = true;
                checkModuleCompletion(moduleNum);
            };
            
            // Listen for audio end
            audio.addEventListener('ended', trackAudioCompletion, { once: true });
            
            // For chunked audio, track when all chunks are done
            if (audio.hasAttribute('data-chunked')) {
                const loadNextChunkFunc = window['loadNextChunk_' + moduleNum];
                if (typeof loadNextChunkFunc === 'function') {
                    // Track chunk completion
                    let chunkIndex = 0;
                    const totalChunks = parseInt(audio.getAttribute('data-total-chunks') || '1');
                    
                    // Override the loadNextChunk function to track completion
                    const originalFunc = loadNextChunkFunc;
                    window['loadNextChunk_' + moduleNum] = function() {
                        originalFunc();
                        chunkIndex++;
                        if (chunkIndex >= totalChunks) {
                            trackAudioCompletion();
                        }
                    };
                    
                    setTimeout(() => { loadNextChunkFunc(); }, 300);
                } else {
                    setTimeout(() => { audio.play().catch(e => console.log('Autoplay prevented:', e)); }, 300);
                }
            } else {
                setTimeout(() => { audio.play().catch(e => console.log('Autoplay prevented:', e)); }, 300);
            }
        } else {
            // No audio for this module, mark as complete
            audioPlayed[moduleNum] = true;
            moduleCompletionStatus[moduleNum].audioFinished = true;
            checkModuleCompletion(moduleNum);
        }
        // Update progress
        updateProgress();
    } else {
        console.error('Module element not found: module-' + moduleNum);
        // Try to show first available module as fallback
        const firstModule = document.querySelector('.module-section');
        if (firstModule) {
            firstModule.style.display = 'block';
            console.log('Showed first available module as fallback');
        } else {
            console.error('No modules found in DOM');
            alert('No modules found. Please refresh the page.');
        }
    }
    } catch (error) {
        console.error('Error in showModule:', error);
        alert('Error displaying module. Please refresh the page and try again.');
    }
}

function checkModuleCompletion(moduleNum) {
    const status = moduleCompletionStatus[moduleNum];
    if (!status) return;
    
    const moduleData = window.courseData?.modules?.[moduleNum - 1];
    const hasKnowledgeCheck = moduleData?.knowledgeCheck;
    
    // Check if all requirements are met
    const audioComplete = status.audioFinished;
    const contentComplete = status.contentViewed;
    const knowledgeCheckComplete = !hasKnowledgeCheck || status.knowledgeCheckPassed;
    
    const allComplete = audioComplete && contentComplete && knowledgeCheckComplete;
    
    // Enable Continue button if all requirements met
    const continueButton = document.getElementById('continue-' + moduleNum);
    if (continueButton && allComplete) {
        continueButton.disabled = false;
    }
}

function markModuleCompleted(moduleNum) {
    modulesCompleted[moduleNum] = true;
    
    // Update sidebar - unlock next module
    const nextModuleNum = moduleNum + 1;
    if (nextModuleNum <= totalModules) {
        const nextNavItem = document.querySelector(`.module-nav-item[data-module="${nextModuleNum}"]`);
        if (nextNavItem) {
            nextNavItem.classList.remove('locked');
            nextNavItem.onclick = function() { navigateToModule(nextModuleNum); };
            const lockedIcon = nextNavItem.querySelector('.locked-icon');
            if (lockedIcon) lockedIcon.style.display = 'none';
            const circle = nextNavItem.querySelector('.module-nav-circle');
            if (circle) {
                circle.style.opacity = '1';
                circle.style.background = 'transparent';
            }
        }
    }
    
    // Update current module status in sidebar - make it clickable for revisiting
    const currentNavItem = document.querySelector(`.module-nav-item[data-module="${moduleNum}"]`);
    if (currentNavItem) {
        const completedIcon = currentNavItem.querySelector('.completed-icon');
        if (completedIcon) completedIcon.style.display = 'inline';
        // Remove active class but keep it clickable
        currentNavItem.classList.remove('active');
        currentNavItem.classList.add('completed');
        // Update circle to show completed state
        const circle = currentNavItem.querySelector('.module-nav-circle');
        if (circle) {
            circle.style.background = 'transparent';
            circle.style.borderColor = '#999';
            circle.style.boxShadow = 'none';
        }
        // Ensure it's still clickable for revisiting
        if (!currentNavItem.onclick || currentNavItem.onclick.toString().indexOf('navigateToModule') === -1) {
            currentNavItem.onclick = function() { navigateToModule(moduleNum); };
        }
        // Add cursor pointer style
        currentNavItem.style.cursor = 'pointer';
    }
    
    // Hide the completed module from view initially (user can revisit via sidebar)
    const completedModuleEl = document.getElementById('module-' + moduleNum);
    if (completedModuleEl) {
        completedModuleEl.style.display = 'none';
    }
    
    console.log(`✅ Module ${moduleNum} marked as completed - can be revisited via sidebar`);
}

// Unlock all modules (called when course is completed)
function unlockAllModules() {
    for (let i = 1; i <= totalModules; i++) {
        modulesCompleted[i] = true;
        const navItem = document.querySelector(`.module-nav-item[data-module="${i}"]`);
        if (navItem) {
            navItem.classList.remove('locked');
            navItem.classList.add('completed');
            navItem.onclick = function() { navigateToModule(i); };
            navItem.style.cursor = 'pointer';
            const lockedIcon = navItem.querySelector('.locked-icon');
            if (lockedIcon) lockedIcon.style.display = 'none';
            
            // Mark as completed
            const completedIcon = navItem.querySelector('.completed-icon');
            if (completedIcon) {
                completedIcon.style.display = 'inline';
            }
        }
    }
    console.log('✅ All modules unlocked - course completed! All modules can be revisited.');
}

// Section-level navigation (RISE 365: Continue button after each section)
// Note: currentSection and sectionsCompleted are already declared above

function continueToNextSection(moduleNum, sectionNum, totalSections) {
    try {
        // Mark current section as completed
        const sectionKey = `${moduleNum}.${sectionNum}`;
        sectionsCompleted[sectionKey] = true;
        
        // Hide current section
        const currentSectionId = `module-${moduleNum}-section-${sectionNum}`;
        const currentSectionEl = document.getElementById(currentSectionId);
        if (currentSectionEl) {
            currentSectionEl.style.display = 'none';
        }
        
        // Check if this is the last section in the module
        if (sectionNum < totalSections) {
                // Show next section in same module
                const nextSectionId = `module-${moduleNum}-section-${sectionNum + 1}`;
                const nextSection = document.getElementById(nextSectionId);
                if (nextSection) {
                    // Ensure parent module-section is visible
                    const parentModule = document.getElementById('module-' + moduleNum);
                    
                    // Trigger completion check for the newly shown section after a short delay
                    setTimeout(() => {
                        const nextSectionNum = sectionNum + 1;
                        const checkFunc = window['checkSectionCompletion_' + moduleNum + '_' + nextSectionNum];
                        if (typeof checkFunc === 'function') {
                            checkFunc();
                        }
                    }, 300);
                    if (parentModule) {
                        parentModule.style.display = 'block';
                    }
                    
                    nextSection.style.display = 'block';
                    window.scrollTo(0, 0); // Scroll to top
                
                // Update current section tracking
                currentSection.module = moduleNum;
                currentSection.section = sectionNum + 1;
                
                // Trigger audio autoplay IMMEDIATELY (no delay)
                const nextSectionAudioId = `audio-${moduleNum}-${sectionNum + 1}`;
                const autoplayKey = `section_${moduleNum}_${sectionNum + 1}_audio_autoplayed`;
                const trackingKey = `section_${moduleNum}_${sectionNum + 1}_tracking`;
                
                // Function to play audio
                const playAudio = () => {
                    const nextSectionAudio = document.getElementById(nextSectionAudioId);
                    
                    if (!nextSectionAudio) {
                        console.warn(`Audio element not found: ${nextSectionAudioId}, checking for chunked audio...`);
                        // Check if this is chunked audio that needs loadNextChunk function
                        const loadNextChunkFunc = window['loadNextChunk_' + moduleNum + '_' + (sectionNum + 1)];
                        if (typeof loadNextChunkFunc === 'function') {
                            // Chunked audio - trigger loadNextChunk
                            setTimeout(() => {
                                // Stop all other audio first
                                document.querySelectorAll('audio').forEach(otherAudio => {
                                    if (!otherAudio.paused) {
                                        otherAudio.pause();
                                        otherAudio.currentTime = 0;
                                    }
                                });
                                loadNextChunkFunc();
                                window[autoplayKey] = true;
                                if (window[trackingKey]) {
                                    window[trackingKey].audioPlayed = true;
                                }
                                console.log(`✅ Chunked audio autoplay triggered for section ${moduleNum}.${sectionNum + 1}`);
                            }, 100);
                            return true;
                        }
                        // No audio for this section - that's okay
                        console.log(`No audio element found for section ${moduleNum}.${sectionNum + 1} - continuing without audio`);
                        return true;
                    }
                    
                    if (!window.courseStarted) {
                        console.warn('Course not started yet');
                        return false;
                    }
                    
                    if (window[autoplayKey]) {
                        console.log(`Audio already autoplayed for section ${moduleNum}.${sectionNum + 1}`);
                        return true; // Already played
                    }
                    
                    // Check if this is chunked audio
                    if (nextSectionAudio.hasAttribute('data-chunked')) {
                        const loadNextChunkFunc = window['loadNextChunk_' + moduleNum + '_' + (sectionNum + 1)];
                        if (typeof loadNextChunkFunc === 'function') {
                            // Stop all other audio first
                            document.querySelectorAll('audio').forEach(otherAudio => {
                                if (otherAudio !== nextSectionAudio && !otherAudio.paused) {
                                    otherAudio.pause();
                                    otherAudio.currentTime = 0;
                                }
                            });
                            setTimeout(() => {
                                loadNextChunkFunc();
                                window[autoplayKey] = true;
                                if (window[trackingKey]) {
                                    window[trackingKey].audioPlayed = true;
                                }
                                console.log(`✅ Chunked audio autoplay triggered for section ${moduleNum}.${sectionNum + 1}`);
                            }, 100);
                            return true;
                        }
                    }
                    
                    // Stop all other audio first
                    document.querySelectorAll('audio').forEach(otherAudio => {
                        if (otherAudio !== nextSectionAudio && !otherAudio.paused) {
                            otherAudio.pause();
                            otherAudio.currentTime = 0;
                        }
                    });
                    
                    // Force play immediately
                    const playPromise = nextSectionAudio.play();
                    if (playPromise !== undefined) {
                        playPromise.then(() => {
                            window[autoplayKey] = true;
                            
                            // Mark audio as played in tracking
                            if (window[trackingKey]) {
                                window[trackingKey].audioPlayed = true;
                            }
                            
                            console.log(`✅ Audio autoplay triggered IMMEDIATELY for section ${moduleNum}.${sectionNum + 1}`);
                            
                            // Set up ended listener to mark as completed
                            nextSectionAudio.addEventListener('ended', function() {
                                if (window[trackingKey]) {
                                    window[trackingKey].audioCompleted = true;
                                    const checkFunc = window['checkSectionCompletion_' + moduleNum + '_' + (sectionNum + 1)];
                                    if (typeof checkFunc === 'function') {
                                        checkFunc();
                                    }
                                }
                            }, { once: true });
                        }).catch(e => {
                            console.log('Autoplay prevented for next section, will retry:', e);
                            // Retry after a short delay if autoplay was prevented
                            setTimeout(() => {
                                const retryAudio = document.getElementById(nextSectionAudioId);
                                if (retryAudio) {
                                    retryAudio.play().catch(err => {
                                        console.log('Retry autoplay failed:', err);
                                    });
                                }
                            }, 300);
                        });
                    }
                    return true;
                };
                
                // Try immediately
                if (!playAudio()) {
                    // If failed, retry after short delays
                    setTimeout(() => playAudio(), 50);
                    setTimeout(() => playAudio(), 200);
                }
            } else {
                console.error('Next section not found:', nextSectionId);
            }
        } else {
            // Last section in module - mark module as completed
            markModuleCompleted(moduleNum);
            
            // Hide the completed module completely (only show current module)
            const completedModule = document.getElementById('module-' + moduleNum);
            if (completedModule) {
                completedModule.style.display = 'none';
            }
            
            // Check if there are more modules
            const totalModules = window.courseData?.modules?.length || 0;
            
            if (moduleNum < totalModules) {
                // Move to first section of next module
                const nextModuleFirstSectionId = `module-${moduleNum + 1}-section-1`;
                const nextModuleFirstSection = document.getElementById(nextModuleFirstSectionId);
                
                // Hide all other modules first
                document.querySelectorAll('.module-section').forEach(moduleEl => {
                    moduleEl.style.display = 'none';
                });
                
                if (nextModuleFirstSection) {
                    // Ensure parent module-section is visible
                    const parentModule = document.getElementById('module-' + (moduleNum + 1));
                    if (parentModule) {
                        parentModule.style.display = 'block';
                    }
                    
                    nextModuleFirstSection.style.display = 'block';
                    window.scrollTo(0, 0);
                    
                    // Update tracking
                    currentModule = moduleNum + 1;
                    currentSection.module = moduleNum + 1;
                    currentSection.section = 1;
                    
                    // Trigger audio autoplay IMMEDIATELY (no delay)
                    const nextModuleFirstAudioId = `audio-${moduleNum + 1}-1`;
                    const autoplayKey = `section_${moduleNum + 1}_1_audio_autoplayed`;
                    const trackingKey = `section_${moduleNum + 1}_1_tracking`;
                    
                    // Function to play audio
                    const playAudio = () => {
                        const nextModuleFirstAudio = document.getElementById(nextModuleFirstAudioId);
                        
                        if (!nextModuleFirstAudio) {
                            console.warn(`Audio element not found: ${nextModuleFirstAudioId}, checking for chunked audio...`);
                            // Check if this is chunked audio that needs loadNextChunk function
                            const loadNextChunkFunc = window['loadNextChunk_' + (moduleNum + 1) + '_1'];
                            if (typeof loadNextChunkFunc === 'function') {
                                // Chunked audio - trigger loadNextChunk
                                setTimeout(() => {
                                    loadNextChunkFunc();
                                    window[autoplayKey] = true;
                                    if (window[trackingKey]) {
                                        window[trackingKey].audioPlayed = true;
                                    }
                                    console.log(`✅ Chunked audio autoplay triggered for module ${moduleNum + 1}, section 1`);
                                }, 100);
                                return true;
                            }
                            // No audio for this section - that's okay
                            console.log(`No audio element found for module ${moduleNum + 1}, section 1 - continuing without audio`);
                            return true;
                        }
                        
                        if (!window.courseStarted) {
                            console.warn('Course not started yet');
                            return false;
                        }
                        
                        if (window[autoplayKey]) {
                            console.log(`Audio already autoplayed for module ${moduleNum + 1}, section 1`);
                            return true; // Already played
                        }
                        
                        // Check if this is chunked audio
                        if (nextModuleFirstAudio.hasAttribute('data-chunked')) {
                            const loadNextChunkFunc = window['loadNextChunk_' + (moduleNum + 1) + '_1'];
                            if (typeof loadNextChunkFunc === 'function') {
                                // Stop all other audio first
                                document.querySelectorAll('audio').forEach(otherAudio => {
                                    if (otherAudio !== nextModuleFirstAudio && !otherAudio.paused) {
                                        otherAudio.pause();
                                        otherAudio.currentTime = 0;
                                    }
                                });
                                setTimeout(() => {
                                    loadNextChunkFunc();
                                    window[autoplayKey] = true;
                                    if (window[trackingKey]) {
                                        window[trackingKey].audioPlayed = true;
                                    }
                                    console.log(`✅ Chunked audio autoplay triggered for module ${moduleNum + 1}, section 1`);
                                }, 100);
                                return true;
                            }
                        }
                        
                        // Stop all other audio first
                        document.querySelectorAll('audio').forEach(otherAudio => {
                            if (otherAudio !== nextModuleFirstAudio && !otherAudio.paused) {
                                otherAudio.pause();
                                otherAudio.currentTime = 0;
                            }
                        });
                        
                        // Force play immediately
                        const playPromise = nextModuleFirstAudio.play();
                        if (playPromise !== undefined) {
                            playPromise.then(() => {
                                window[autoplayKey] = true;
                                
                                // Mark audio as played in tracking
                                if (window[trackingKey]) {
                                    window[trackingKey].audioPlayed = true;
                                }
                                
                                console.log(`✅ Audio autoplay triggered IMMEDIATELY for module ${moduleNum + 1}, section 1`);
                                
                                // Set up ended listener to mark as completed
                                nextModuleFirstAudio.addEventListener('ended', function() {
                                    if (window[trackingKey]) {
                                        window[trackingKey].audioCompleted = true;
                                        const checkFunc = window['checkSectionCompletion_' + (moduleNum + 1) + '_1'];
                                        if (typeof checkFunc === 'function') {
                                            checkFunc();
                                        }
                                    }
                                }, { once: true });
                            }).catch(e => {
                                console.log('Autoplay prevented for next module, will retry:', e);
                                // Retry after a short delay if autoplay was prevented
                                setTimeout(() => {
                                    const retryAudio = document.getElementById(nextModuleFirstAudioId);
                                    if (retryAudio) {
                                        retryAudio.play().catch(err => {
                                            console.log('Retry autoplay failed:', err);
                                        });
                                    }
                                }, 300);
                            });
                        }
                        return true;
                    };
                    
                    // Try immediately
                    if (!playAudio()) {
                        // If failed, retry after short delays
                        setTimeout(() => playAudio(), 50);
                        setTimeout(() => playAudio(), 200);
                    }
                } else {
                    console.error('First section of next module not found:', nextModuleFirstSectionId);
                }
            } else {
                // All sections completed - show quiz intro
                document.querySelectorAll('.content-section').forEach(section => {
                    section.style.display = 'none';
                });
                const quizIntro = document.getElementById('quizIntroSection');
                if (quizIntro) {
                    quizIntro.style.display = 'block';
                    window.scrollTo(0, 0);
                }
            }
        }
        
        updateProgress();
    } catch (error) {
        console.error('Error in continueToNextSection:', error);
        alert('Error navigating to next section. Please refresh the page and try again.');
    }
}

function continueToNext() {
    // Legacy function - now uses section-level navigation
    if (currentSection.module > 0 && currentSection.section > 0) {
        const moduleData = window.courseData?.modules?.[currentSection.module - 1];
        const sections = moduleData?.content?.sections || [];
        continueToNextSection(currentSection.module, currentSection.section, sections.length);
    }
}

function nextModule() {
    // Alias for continueToNext for backward compatibility
    continueToNext();
}

function previousModule() {
    if (currentModule > 1) {
        currentModule--;
        showModule(currentModule);
    }
}

function checkKnowledgeCheck(moduleNum, selectedAnswer) {
    const knowledgeCheck = window.courseData?.modules?.[moduleNum - 1]?.knowledgeCheck;
    if (!knowledgeCheck) return;
    
    const feedbackDiv = document.getElementById('kc-feedback-' + moduleNum);
    
    const isCorrect = selectedAnswer === knowledgeCheck.correctAnswer;
    
    if (isCorrect) {
        feedbackDiv.className = 'feedback correct';
        feedbackDiv.innerHTML = '<strong>Correct!</strong> ' + knowledgeCheck.feedback.correct;
        
        // Find the section that contains this knowledge check and trigger its completion checker
        const kcContainer = document.getElementById('kc-' + moduleNum);
        if (kcContainer) {
            // Find the parent section (knowledge check is in a section-specific container)
            let sectionElement = kcContainer.closest('.content-section');
            if (!sectionElement) {
                // Try finding by section-specific KC container ID
                const sectionKCContainer = kcContainer.closest('[id^="section-' + moduleNum + '-"]');
                if (sectionKCContainer) {
                    sectionElement = sectionKCContainer.closest('.content-section');
                }
            }
            
            if (sectionElement) {
                const sectionId = sectionElement.id;
                // Extract section number from ID (format: module-X-section-Y)
                const match = sectionId.match(/module-(\\d+)-section-(\\d+)/);
                if (match) {
                    const modNum = match[1];
                    const secNum = match[2];
                    const trackingKey = 'section_' + modNum + '_' + secNum + '_tracking';
                    const funcName = 'checkSectionCompletion_' + modNum + '_' + secNum;
                    
                    // Mark KC as completed
                    if (window[trackingKey]) {
                        window[trackingKey].kcCompleted = true;
                    }
                    
                    // Trigger section completion check
                    if (typeof window[funcName] === 'function') {
                        window[funcName]();
                    }
                }
            }
        }
        knowledgeChecksCompleted[moduleNum] = true;
        
        // Mark knowledge check as passed
        if (!moduleCompletionStatus[moduleNum]) {
            moduleCompletionStatus[moduleNum] = {};
        }
        moduleCompletionStatus[moduleNum].knowledgeCheckPassed = true;
        
        // Get total sections to check if this is the last section
        const moduleData = window.courseData?.modules?.[moduleNum - 1];
        const contentData = moduleData?.content;
        const sections = contentData?.sections || [];
        const totalSections = sections.length;
        
        // Check section completion for the last section (where KC is located)
        if (totalSections > 0) {
            checkSectionCompletion(moduleNum, totalSections);
        }
        
        // Check if module can be completed now
        checkModuleCompletion(moduleNum);
        
        // Mark module as completed when knowledge check is passed
        markModuleCompleted(moduleNum);
    } else {
        feedbackDiv.className = 'feedback incorrect';
        feedbackDiv.innerHTML = '<strong>Try Again!</strong> ' + (knowledgeCheck.feedback?.incorrect || 'This answer is incorrect. Please select another option.') + '<br/><button class="btn-secondary" onclick="tryKnowledgeCheckAgain(' + moduleNum + ')">Try Again</button>';
        
        // Clear the selected answer so user can try again
        const radioButtons = document.querySelectorAll(`input[name="kc-${moduleNum}"]`);
        radioButtons.forEach(radio => {
            radio.checked = false;
        });
    }
}

// Allow user to retry knowledge check after incorrect answer
function tryKnowledgeCheckAgain(moduleNum) {
    const radios = document.querySelectorAll(`input[name="kc-${moduleNum}"]`);
    radios.forEach(r => r.checked = false);
    // Keep radios enabled if audio finished, otherwise leave them disabled until audio is done
    radios.forEach(r => r.disabled = false);
    const feedbackDiv = document.getElementById('kc-feedback-' + moduleNum);
    if (feedbackDiv) { feedbackDiv.className = 'feedback'; feedbackDiv.innerHTML = ''; }
} 


function updateProgress() {
    let progress = 0;
    if (currentModule === 0) {
        progress = 0;
    } else if (currentModule <= totalModules) {
        progress = (currentModule / (totalModules + 1)) * 100;
    } else {
        progress = 100;
    }
    
    // Update main progress bar
    const mainProgressFill = document.getElementById('progressFill');
    if (mainProgressFill) {
        mainProgressFill.style.width = progress + '%';
    }
    
    // Update sidebar progress bar
    const sidebarProgressFill = document.getElementById('sidebarProgressFill');
    const sidebarProgressText = document.getElementById('sidebarProgressText');
    if (sidebarProgressFill) {
        sidebarProgressFill.style.width = progress + '%';
    }
    if (sidebarProgressText) {
        sidebarProgressText.textContent = Math.round(progress) + '% COMPLETE';
    }
}

// Global fallback to ensure continue buttons always work
function initializeContinueButtonFallback() {
    // Check all continue buttons periodically and enable if section is visible
    setInterval(() => {
        document.querySelectorAll('.btn-continue').forEach(btn => {
            const btnId = btn.id;
            const match = btnId.match(/continue-(\\d+)-(\\d+)/);
            if (match) {
                const moduleNum = match[1];
                const sectionNum = match[2];
                const sectionId = `module-${moduleNum}-section-${sectionNum}`;
                const sectionEl = document.getElementById(sectionId);
                
                if (sectionEl && sectionEl.style.display !== 'none') {
                    // Check if button is still disabled after reasonable time
                    const trackingKey = `section_${moduleNum}_${sectionNum}_tracking`;
                    const loadTimeKey = trackingKey + '_loadTime';
                    const timeSinceLoad = Date.now() - (window[loadTimeKey] || Date.now());
                    
                    // If section visible for more than 8 seconds and button still disabled, force enable
                    if (btn.disabled && timeSinceLoad > 8000) {
                        const hasAudio = sectionEl.querySelector('audio') !== null;
                        const audio = sectionEl.querySelector('audio');
                        const audioOk = !hasAudio || (audio && audio.ended);
                        
                        // Force enable if audio is done or no audio exists
                        if (audioOk) {
                            btn.disabled = false;
                            btn.classList.remove('disabled');
                            btn.style.opacity = '1';
                            btn.style.cursor = 'pointer';
                            btn.style.pointerEvents = 'auto';
                            console.log(`✅ Continue button FORCE ENABLED (fallback) for section ${moduleNum}.${sectionNum}`);
                        }
                    }
                }
            }
        });
    }, 2000); // Check every 2 seconds
}

function flipCard(cardId) {
    const card = document.getElementById(cardId);
    if (card) {
        card.classList.toggle('flipped');
    }
}

function downloadCertificate() {
    alert('Certificate download functionality to be implemented');
}

// Enhanced xAPI Tracking Functions
// Get learner information from URL params (set during initXAPI)
function getLearnerInfo() {
    // Use actor parsed from LMS launch URL (set in initXAPI)
    if (xapiActor) {
        return xapiActor;
    }
    // Try to get from LMS, fallback to defaults
    if (typeof window.learnerInfo !== 'undefined') {
        return window.learnerInfo;
    }
    // Last resort: try parsing from URL directly
    var actorParam = getUrlParam('actor');
    if (actorParam) {
        try {
            var parsed = JSON.parse(actorParam);
            // Normalize array fields to single values (SCORM Cloud format)
            if (Array.isArray(parsed.name)) parsed.name = parsed.name[0] || "";
            if (Array.isArray(parsed.account)) parsed.account = parsed.account[0] || {};
            if (Array.isArray(parsed.mbox)) parsed.mbox = parsed.mbox[0] || "";
            if (Array.isArray(parsed.mbox_sha1sum)) parsed.mbox_sha1sum = parsed.mbox_sha1sum[0] || "";
            if (Array.isArray(parsed.openid)) parsed.openid = parsed.openid[0] || "";
            // Rename SCORM Cloud's non-standard account field names
            if (parsed.account && typeof parsed.account === 'object') {
                if (parsed.account.accountServiceHomePage && !parsed.account.homePage) {
                    parsed.account.homePage = parsed.account.accountServiceHomePage;
                    delete parsed.account.accountServiceHomePage;
                }
                if (parsed.account.accountName && !parsed.account.name) {
                    parsed.account.name = parsed.account.accountName;
                    delete parsed.account.accountName;
                }
            }
            return parsed;
        } catch(e) {}
    }
    return {
        mbox: 'mailto:learner@example.com',
        name: 'Unknown Learner'
    };
}

// Get course ID from course data
function getCourseId() {
    if (window.courseData && window.courseData.course && window.courseData.course.id) {
        return window.courseData.course.id;
    }
    return 'course-1';
}

// Generate timestamp in ISO 8601 format
function getTimestamp() {
    return new Date().toISOString();
}

// Enhanced xAPI statement sender
function sendXAPIStatement(verb, objectType, objectId, options = {}) {
    const learner = getLearnerInfo();
    const courseId = getCourseId();
    const timestamp = getTimestamp();
    
    // Map verb names to xAPI verb IDs
    const verbMap = {
        'completed': 'http://adlnet.gov/expapi/verbs/completed',
        'answered': 'http://adlnet.gov/expapi/verbs/answered',
        'viewed': 'http://adlnet.gov/expapi/verbs/viewed',
        'listened': 'http://adlnet.gov/expapi/verbs/listened',
        'paused': 'http://adlnet.gov/expapi/verbs/paused',
        'interacted': 'http://adlnet.gov/expapi/verbs/interacted',
        'experienced': 'http://adlnet.gov/expapi/verbs/experienced'
    };
    
    const verbId = verbMap[verb] || `http://adlnet.gov/expapi/verbs/${verb}`;
    const verbDisplay = verb.charAt(0).toUpperCase() + verb.slice(1);
    
    // Build object ID
    let finalObjectId;
    if (objectId) {
        // If objectId is provided and starts with http, use as-is
        if (objectId.startsWith('http')) {
            finalObjectId = objectId;
        } else {
            // Otherwise, construct from course context
            finalObjectId = `http://coursegen.ai/activities/${objectType}${objectId ? '-' + objectId : ''}`;
        }
    } else {
        finalObjectId = `http://coursegen.ai/activities/${objectType}`;
    }
    
    // Build statement with correct actor from LMS launch params
    const statement = {
        actor: learner,
        verb: {
            id: verbId,
            display: { 'en-US': verbDisplay }
        },
        object: {
            id: finalObjectId,
            objectType: options.objectType || 'Activity',
            definition: options.definition || {
                name: { 'en-US': objectType + (objectId ? ' ' + objectId : '') }
            }
        },
        timestamp: timestamp,
        
        // LMS-specific fields (EmpowerLMS / Hygiena requirement)
        portalId: lmsPortalId || null,
        studentID: lmsStudentID || null,
        subscriptionId: lmsSubscriptionId || null,
        identifier: lmsIdentifier || null,
        statementId: generateUUID()
    };
    
    // Add result if provided

    if (options.result !== undefined) {
        statement.result = options.result;
    }
    
    // CRITICAL: Add context with registration ID
    // This links statements to the learner's course attempt in the LMS
    statement.context = options.context || {};
    if (registrationId) {
        statement.context.registration = registrationId;
    }
    // Add grouping context if not already present
    if (!statement.context.contextActivities) {
        statement.context.contextActivities = {
            'grouping': [{
                'id': courseURI || window.location.href.split('?')[0],
                'objectType': 'Activity'
            }]
        };
    }
    
    // Send via ADL xAPIWrapper (official library handles auth, headers, actor)
    if (typeof ADL !== 'undefined' && ADL.XAPIWrapper && ADL.XAPIWrapper.testConfig()) {
        try {
            ADL.XAPIWrapper.sendStatement(statement, function(resp, obj) {
                if (resp && resp.status >= 200 && resp.status < 300) {
                    console.log('xAPI statement sent via ADL wrapper: ' + verbDisplay + ' (HTTP ' + resp.status + ')');
                } else {
                    console.error('xAPI statement FAILED via ADL wrapper: HTTP ' + (resp ? resp.status : '?') + ' - ' + (resp ? resp.responseText : 'no response'));
                }
            });
            console.log('xAPI statement queued via ADL wrapper:', statement);
        } catch (e) {
            console.error('Failed to send xAPI statement via ADL wrapper:', e);
        }
    } else if (xapiEndpoint) {
        // Fallback: direct XHR if ADL wrapper not available
        try {
            var xhr = new XMLHttpRequest();
            var stmtUrl = xapiEndpoint + 'statements';
            xhr.open('POST', stmtUrl, true);
            xhr.setRequestHeader('Content-Type', 'application/json');
            xhr.setRequestHeader('X-Experience-API-Version', '1.0.3');
            if (xapiAuth) {
                xhr.setRequestHeader('Authorization', xapiAuth);
            }
            xhr.onreadystatechange = function() {
                if (xhr.readyState === 4) {
                    if (xhr.status >= 200 && xhr.status < 300) {
                        console.log('xAPI statement sent (fallback XHR): ' + verbDisplay + ' (HTTP ' + xhr.status + ')');
                    } else {
                        console.error('xAPI statement FAILED (fallback XHR): HTTP ' + xhr.status + ' - ' + xhr.responseText);
                    }
                }
            };
            xhr.send(JSON.stringify(statement));
            console.log('xAPI statement queued (fallback XHR):', statement);
        } catch (e) {
            console.error('Failed to send xAPI statement:', e);
        }
    } else {
        // No endpoint configured - log for debugging
        console.log('xAPI statement (no endpoint):', JSON.stringify(statement, null, 2));
    }
    
    // Also send to State API for LMS compatibility (EmpowerLMS / Hygiena)
    if (xapiEndpoint) {
        try {
            var stateUrl = xapiEndpoint + 'activities/state';
            var queryParams = [];
            
            queryParams.push('stateId=cumulative_time');
            queryParams.push('activityId=' + encodeURIComponent(courseURI || window.location.href.split('?')[0]));
            queryParams.push('agent=' + encodeURIComponent(JSON.stringify(learner)));
            
            if (registrationId) queryParams.push('registration=' + encodeURIComponent(registrationId));
            if (lmsSubscriptionId) queryParams.push('subscriptionId=' + encodeURIComponent(lmsSubscriptionId));
            if (lmsStudentID) queryParams.push('studentID=' + encodeURIComponent(lmsStudentID));
            if (lmsPortalId) queryParams.push('portalId=' + encodeURIComponent(lmsPortalId));
            if (lmsIdentifier) queryParams.push('identifier=' + encodeURIComponent(lmsIdentifier));
            
            stateUrl += '?' + queryParams.join('&');
            
            // Create simple state payload
            var stateData = {
                v: 2,
                d: [100, 111, 110, 101] 
            };
            
            var stateXhr = new XMLHttpRequest();
            stateXhr.open('PUT', stateUrl, true);
            stateXhr.setRequestHeader('Content-Type', 'application/json');
            stateXhr.setRequestHeader('X-Experience-API-Version', '1.0.3');
            if (xapiAuth) {
                stateXhr.setRequestHeader('Authorization', xapiAuth);
            }
            
            stateXhr.onreadystatechange = function() {
                if (stateXhr.readyState === 4) {
                    if (stateXhr.status >= 200 && stateXhr.status < 300) {
                        console.log('State API Update Success');
                    } else {
                        console.warn('State API Update Failed: ' + stateXhr.status);
                    }
                }
            };
            stateXhr.send(JSON.stringify(stateData));
        } catch(e) {
            console.error('Error sending State API update:', e);
        }
    }

    
    return statement;
}

// Track course completion
function trackCourseCompletion() {
    const courseId = getCourseId();
    const courseTitle = window.courseData?.course?.title || 'Course';
    const courseObjectId = `http://coursegen.ai/courses/${courseId}`;
    
    sendXAPIStatement('completed', 'course', courseObjectId, {
        objectType: 'Activity',
        definition: {
            type: 'http://adlnet.gov/expapi/activities/course',
            name: { 'en-US': courseTitle }
        },
        result: {
            success: true,
            completion: true
        }
    });
}

// Track image viewing
function trackImageViewed(imagePath) {
    // Construct full URL from image path
    const imageUrl = imagePath.startsWith('http') ? imagePath : 
                     (window.location.origin + '/' + imagePath);
    
    sendXAPIStatement('viewed', 'image', imageUrl, {
        objectType: 'Activity',
        definition: {
            type: 'http://activitystrea.ms/schema/1.0/image',
            name: { 'en-US': 'Image: ' + imagePath.split('/').pop() }
        },
        result: {
            success: true,
            completion: true
        }
    });
}

// Track audio listening
function trackAudioListened(audioPath) {
    const audioUrl = audioPath.startsWith('http') ? audioPath : 
                     (window.location.origin + '/' + audioPath);
    
    sendXAPIStatement('listened', 'audio', audioUrl, {
        objectType: 'Activity',
        definition: {
            type: 'http://activitystrea.ms/schema/1.0/audio',
            name: { 'en-US': 'Audio: ' + audioPath.split('/').pop() }
        },
        result: {
            success: true,
            completion: true
        }
    });
}

// Track audio paused
function trackAudioPaused(audioPath) {
    const audioUrl = audioPath.startsWith('http') ? audioPath : 
                     (window.location.origin + '/' + audioPath);
    
    sendXAPIStatement('paused', 'audio', audioUrl, {
        objectType: 'Activity',
        definition: {
            type: 'http://activitystrea.ms/schema/1.0/audio',
            name: { 'en-US': 'Audio: ' + audioPath.split('/').pop() }
        },
        result: {
            success: true,
            completion: false
        }
    });
}

// Track quiz question answered
function trackQuizQuestionAnswered(questionIndex, questionId, selectedAnswer, isCorrect) {
    const questionObjectId = `http://coursegen.ai/questions/${questionId || questionIndex}`;
    
    sendXAPIStatement('answered', 'question', questionObjectId, {
        objectType: 'Activity',
        definition: {
            type: 'http://adlnet.gov/expapi/activities/question',
            name: { 'en-US': 'Question ' + (questionIndex + 1) }
        },
        result: {
            response: selectedAnswer,
            score: {
                scaled: isCorrect ? 1 : 0
            },
            success: isCorrect,
            completion: true
        }
    });
}

// Initialize tracking for all media elements
document.addEventListener('DOMContentLoaded', function() {
    // Track images when they're viewed
    document.querySelectorAll('img[data-image-id]').forEach(img => {
        img.addEventListener('load', function() {
            const imageId = this.getAttribute('data-image-id');
            if (imageId) {
                trackImageViewed(imageId);
            }
        });
    });
    
    // Track audio interactions - set up after DOM is loaded
    function setupAudioTracking() {
        document.querySelectorAll('audio').forEach(audio => {
            // Get audio source - check data attribute first, then src, then source tag
            let audioSrc = audio.getAttribute('data-audio-path');
            if (!audioSrc) {
                audioSrc = audio.src || (audio.querySelector('source') && audio.querySelector('source').src);
            }
            
            if (audioSrc) {
                // Track when audio starts playing (listened)
                audio.addEventListener('play', function() {
                    // Stop all other audio elements to prevent overlap
                    document.querySelectorAll('audio').forEach(otherAudio => {
                        if (otherAudio !== audio && !otherAudio.paused) {
                            otherAudio.pause();
                            otherAudio.currentTime = 0;
                        }
                    });
                    trackAudioListened(audioSrc);
                });
                
                // Track when audio is paused
                audio.addEventListener('pause', function() {
                    if (!audio.ended) {
                        trackAudioPaused(audioSrc);
                    }
                });
                
                // Track when audio ends (completion)
                audio.addEventListener('ended', function() {
                    trackAudioListened(audioSrc); // Ensure completion is noted
                });
            }
        });
    }
    
    // Setup audio tracking immediately and after a delay to catch dynamically loaded audio
    setupAudioTracking();
    setTimeout(setupAudioTracking, 1000);
});

// Quiz navigation and management
let currentQuizQuestion = 0;
let quizQuestions = [];
let quizRetryCount = 0;
const MAX_QUIZ_RETRIES = 3;

function startQuiz() {
    const quiz = window.courseData?.quiz;
    if (!quiz || !quiz.questions) {
        console.error('Quiz data not found');
        return;
    }
    
    // On first attempt, shuffle questions
    quizQuestions = shuffleArray(quiz.questions);
    currentQuizQuestion = 0;
    
    // Reset retry count on quiz start (new attempt from intro)
    if (quizRetryCount === 0) {
        quizRetryCount = 0; // First attempt
    }
    
    // Hide quiz intro, show quiz section
    const quizIntro = document.getElementById('quizIntroSection');
    if (quizIntro) quizIntro.style.display = 'none';
    
    const quizSection = document.getElementById('quizSection');
    if (quizSection) quizSection.style.display = 'block';
    
    // Build and display quiz questions
    const container = document.getElementById('quizSlideContainer');
    if (container) {
        container.innerHTML = '';
        quizQuestions.forEach((question, index) => {
            const questionDiv = document.createElement('div');
            questionDiv.className = 'question-block';
            questionDiv.id = `quiz-q-${index}`;
            questionDiv.style.display = index === 0 ? 'block' : 'none';
            
            questionDiv.innerHTML = `
                <p class="question-number">Question ${index + 1} of ${quizQuestions.length}</p>
                <p class="question-text">${escapeHtml(question.question || '')}</p>
                <div class="options">
                    ${Object.entries(question.options || {}).map(([key, value]) => `
                        <label class="option-label">
                            <input type="radio" name="quiz-q-${index}" value="${key}" onchange="enableQuizNext()">
                            <span>${key}. ${escapeHtml(value)}</span>
                        </label>
                    `).join('')}
                </div>
                <div id="quiz-feedback-${index}" class="feedback"></div>
            `;
            
            container.appendChild(questionDiv);
        });
    }
    
    updateQuizProgress();
    enableQuizNext();

    // Reset navigation buttons for a fresh quiz attempt
    const prevBtn = document.getElementById('quizPrevBtn');
    const nextBtn = document.getElementById('quizNextBtn');
    if (prevBtn) prevBtn.style.display = 'none';
    if (nextBtn) {
        nextBtn.textContent = 'Next';
        nextBtn.onclick = nextQuizQuestion;
        nextBtn.disabled = true;
    }
}

function nextQuizQuestion() {
    const selected = document.querySelector(`input[name="quiz-q-${currentQuizQuestion}"]:checked`);
    if (!selected) {
        alert('Please select an answer before proceeding.');
        return;
    }
    
    // Check answer and show feedback
    const question = quizQuestions[currentQuizQuestion];
    const isCorrect = selected.value === question.correctAnswer;
    const feedbackDiv = document.getElementById(`quiz-feedback-${currentQuizQuestion}`);
    
    if (feedbackDiv) {
        feedbackDiv.className = isCorrect ? 'feedback correct' : 'feedback incorrect';
        feedbackDiv.innerHTML = isCorrect 
            ? `<strong>Correct!</strong> ${question.feedback?.correct || ''}`
            : `<strong>Incorrect.</strong> ${question.feedback?.incorrect || ''} <br/><button class="btn-secondary" onclick="tryQuizQuestionAgain(${currentQuizQuestion})">Try Again</button>`;
    }
    
    // Track answer
    trackQuizQuestionAnswered(currentQuizQuestion, currentQuizQuestion + 1, selected.value, isCorrect);
    
    // Move to next question
    if (currentQuizQuestion < quizQuestions.length - 1) {
        // Hide current question
        const currentQ = document.getElementById(`quiz-q-${currentQuizQuestion}`);
        if (currentQ) currentQ.style.display = 'none';
        
        currentQuizQuestion++;
        
        // Show next question
        const nextQ = document.getElementById(`quiz-q-${currentQuizQuestion}`);
        if (nextQ) nextQ.style.display = 'block';
        
        updateQuizProgress();
        enableQuizNext();
        
        // Show previous button if not on first question
        const prevBtn = document.getElementById('quizPrevBtn');
        if (prevBtn) prevBtn.style.display = currentQuizQuestion > 0 ? 'inline-block' : 'none';
        
        // Change next button to submit if last question
        const nextBtn = document.getElementById('quizNextBtn');
        if (nextBtn) {
            if (currentQuizQuestion === quizQuestions.length - 1) {
                nextBtn.textContent = 'Submit Quiz';
                nextBtn.onclick = submitQuiz;
            } else {
                nextBtn.textContent = 'Next';
                nextBtn.onclick = nextQuizQuestion;
            }
        }
    } else {
        // Last question - submit quiz
        submitQuiz();
    }
}

function previousQuizQuestion() {
    if (currentQuizQuestion > 0) {
        // Hide current question
        const currentQ = document.getElementById(`quiz-q-${currentQuizQuestion}`);
        if (currentQ) currentQ.style.display = 'none';
        
        currentQuizQuestion--;
        
        // Show previous question
        const prevQ = document.getElementById(`quiz-q-${currentQuizQuestion}`);
        if (prevQ) prevQ.style.display = 'block';
        
        updateQuizProgress();
        enableQuizNext();
        
        // Show/hide previous button
        const prevBtn = document.getElementById('quizPrevBtn');
        if (prevBtn) prevBtn.style.display = currentQuizQuestion > 0 ? 'inline-block' : 'none';
        
        // Change next button text
        const nextBtn = document.getElementById('quizNextBtn');
        if (nextBtn) {
            nextBtn.textContent = 'Next';
            nextBtn.onclick = nextQuizQuestion;
        }
    }
}

function enableQuizNext() {
    const nextBtn = document.getElementById('quizNextBtn');
    if (nextBtn) {
        const selected = document.querySelector(`input[name="quiz-q-${currentQuizQuestion}"]:checked`);
        nextBtn.disabled = !selected;
    }
}

function updateQuizProgress() {
    const progressFill = document.getElementById('quizProgressFill');
    const progressText = document.getElementById('quizProgressText');
    
    if (progressFill) {
        const progress = ((currentQuizQuestion + 1) / quizQuestions.length) * 100;
        progressFill.style.width = progress + '%';
    }
    
    if (progressText) {
        progressText.textContent = `Question ${currentQuizQuestion + 1} of ${quizQuestions.length}`;
    }
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Allow user to retry a single quiz question after an incorrect attempt
function tryQuizQuestionAgain(qIndex) {
    document.querySelectorAll('input[name="quiz-q-' + qIndex + '"]').forEach(r => r.checked = false);
    const feedbackDiv = document.getElementById('quiz-feedback-' + qIndex);
    if (feedbackDiv) { feedbackDiv.className = 'feedback'; feedbackDiv.innerHTML = ''; }
    const nextBtn = document.getElementById('quizNextBtn');
    if (nextBtn) nextBtn.disabled = true;
}

// Enhanced quiz submission with individual question tracking
function submitQuiz() {
    const quiz = window.courseData?.quiz;
    if (!quiz) return;
    
    let totalQuestions = quizQuestions.length;
    let correctAnswers = 0;
    
    quizQuestions.forEach((question, index) => {
        const selected = document.querySelector('input[name="quiz-q-' + index + '"]:checked');
        
        if (!selected) {
            // No answer selected - count as incorrect
            return;
        }
        
        quizAnswers[index] = selected.value;
        const isCorrect = selected.value === question.correctAnswer;
        
        // Track each question answer individually
        const questionId = question.questionNumber || (index + 1);
        trackQuizQuestionAnswered(index, questionId, selected.value, isCorrect);
        
        if (isCorrect) {
            correctAnswers++;
        }
    });
    
    const scorePercentage = (correctAnswers / totalQuestions) * 100;

    // Send xAPI Statement for Quiz
    if (xapiInitialized) {
        const quizID = courseURI + "/quiz";
        const passed = scorePercentage >= 80;
        const verb = passed ? VERBS.passed : VERBS.failed;
        const description = "Learner " + (passed ? "passed" : "failed") + " the final quiz.";
        
        // Use scorePercentage for raw score
        sendStatement(verb, quizID, "Final Quiz", description, Math.round(scorePercentage));
        console.log("Quiz completed. Score: " + Math.round(scorePercentage) + "%. Passed: " + passed);
    }
    
    // Hide quiz section and show results section
    document.getElementById('quizSection').style.display = 'none';
    document.getElementById('quizResultsSection').style.display = 'block';
    
    const resultsPage = document.getElementById('quizResultsPage');
    resultsPage.innerHTML = '<h3>Quiz Results</h3><p>You scored ' + correctAnswers + ' out of ' + totalQuestions + ' (' + scorePercentage.toFixed(1) + '%).</p>';
    
    if (scorePercentage >= 80) {
        resultsPage.innerHTML += '<div class="certificate-section"><h4>🎉 Congratulations!</h4><p>You have successfully passed the final quiz with a score of ' + scorePercentage.toFixed(1) + '%.</p><div class="certificate"><h3>Certificate of Completion</h3><p>This certifies that you have completed the course requirements.</p></div></div>';
        
        // Unlock all modules in sidebar when course is completed
        unlockAllModules();
        
        setTimeout(() => {
            document.getElementById('quizResultsSection').style.display = 'none';
            document.getElementById('completionSection').style.display = 'block';
            updateProgress();
            
            // Track course completion when quiz is passed
            trackCourseCompletion();
        }, 3000);
    } else {
        const retriesLeft = MAX_QUIZ_RETRIES - quizRetryCount;
        let tryAgainContent = '<div class="try-again-section"><h4>Try Again</h4><p>You scored ' + scorePercentage.toFixed(1) + '%. You need at least 80% to pass. Please review the course material and try again.</p>';
        
        if (retriesLeft > 0) {
            tryAgainContent += '<p style="margin: 15px 0; font-size: 14pt; color: #ff9800;"><strong>Attempts remaining: ' + retriesLeft + ' of ' + MAX_QUIZ_RETRIES + '</strong></p>';
            tryAgainContent += '<button class="btn-primary" onclick="resetQuiz()">Try Again</button>';
        } else {
            tryAgainContent += '<p style="margin: 15px 0; font-size: 14pt; color: #d32f2f;"><strong>❌ No attempts remaining. You have used all ' + MAX_QUIZ_RETRIES + ' allowed attempts.</strong></p>';
            tryAgainContent += '<p>Please contact your instructor for assistance.</p>';
        }
        
        tryAgainContent += '</div>';
        resultsPage.innerHTML += tryAgainContent;
    }
    
    window.scrollTo(0, 0);
}

// Shuffle array function (Fisher-Yates algorithm)
function shuffleArray(array) {
    const shuffled = [...array];
    for (let i = shuffled.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
    }
    return shuffled;
}

function resetQuiz() {
    // Increment retry count
    quizRetryCount++;

    // Check if retries exceeded
    if (quizRetryCount > MAX_QUIZ_RETRIES) {
        alert('❌ You have used all ' + MAX_QUIZ_RETRIES + ' attempts. Please contact your instructor.');
        return;
    }

    // Clear all quiz answers and reset counters
    quizAnswers = [];
    currentQuizQuestion = 0;

    // Shuffle quiz questions for each retry
    const quiz = window.courseData?.quiz;
    if (quiz && quiz.questions) {
        quizQuestions = shuffleArray(quiz.questions);
    }

    // Hide results section if present
    const resultsSection = document.getElementById('quizResultsSection');
    if (resultsSection) resultsSection.style.display = 'none';

    // Start the quiz immediately with newly shuffled questions (rebuilds DOM)
    startQuiz();

    // Scroll to top
    window.scrollTo(0, 0);
}
"""

# Create instance
xAPIGenerator_instance = xAPIGenerator()


