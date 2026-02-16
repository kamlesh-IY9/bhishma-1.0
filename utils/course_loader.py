"""
Utility to load course data from various file formats (JSON, DOC, PDF, PPTX, xAPI ZIP)
"""
import json
import zipfile
from pathlib import Path
from typing import Dict, Any, Optional
from utils.document_processor import DocumentProcessor
from utils.logger import logger, log_activity

class CourseLoader:
    """Load course data from various file formats"""
    
    def __init__(self):
        self.processor = DocumentProcessor()
    
    def load_course(self, file_path: Path, file_type: str = None) -> Optional[Dict[str, Any]]:
        """
        Load course data from file
        
        Supports:
        - JSON: Direct course data
        - xAPI ZIP: Extract course.json from package
        - DOC/DOCX, PDF, PPTX: Extract content for course regeneration
        """
        log_activity("Loading course from file", {"file_path": str(file_path), "file_type": file_type})
        
        suffix = file_path.suffix.lower()
        
        try:
            if suffix == '.json':
                return self._load_from_json(file_path)
            elif suffix == '.zip':
                return self._load_from_xapi_zip(file_path)
            elif suffix in ['.doc', '.docx', '.pdf', '.pptx']:
                return self._load_from_document(file_path)
            else:
                raise ValueError(f"Unsupported file type for course loading: {suffix}")
        except Exception as e:
            logger.error(f"Failed to load course from {file_path}: {e}", exc_info=True)
            raise
    
    def _load_from_json(self, file_path: Path) -> Dict[str, Any]:
        """Load course data from JSON file"""
        with open(file_path, 'r', encoding='utf-8') as f:
            course_data = json.load(f)
        
        # Extract course title from various possible structures for logging
        course_title = 'Unknown'
        if course_data.get('course') and isinstance(course_data['course'], dict):
            course_title = course_data['course'].get('title', 'Unknown')
        elif course_data.get('courseTitle'):
            course_title = course_data['courseTitle']
        elif course_data.get('title'):
            course_title = course_data['title']
        
        logger.info(f"Loaded course from JSON: {course_title}")
        logger.debug(f"Course data structure keys: {list(course_data.keys())}")
        if 'course' in course_data:
            logger.debug(f"Course dict keys: {list(course_data['course'].keys()) if isinstance(course_data['course'], dict) else 'Not a dict'}")
        
        return course_data
    
    def _load_from_xapi_zip(self, file_path: Path) -> Optional[Dict[str, Any]]:
        """Load course data from xAPI package ZIP"""
        import tempfile
        import shutil
        
        temp_dir = Path(tempfile.mkdtemp())
        
        try:
            # Extract ZIP
            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                zip_ref.extractall(temp_dir)
            
            # Look for course.json
            course_json_path = temp_dir / "course.json"
            if course_json_path.exists():
                with open(course_json_path, 'r', encoding='utf-8') as f:
                    course_data = json.load(f)
                
                # Extract course title from various possible structures for logging
                course_title = 'Unknown'
                if course_data.get('course') and isinstance(course_data['course'], dict):
                    course_title = course_data['course'].get('title', 'Unknown')
                elif course_data.get('courseTitle'):
                    course_title = course_data['courseTitle']
                elif course_data.get('title'):
                    course_title = course_data['title']
                
                logger.info(f"Loaded course from xAPI package: {course_title}")
                return course_data
            
            # Alternative: look in subdirectories
            for json_file in temp_dir.rglob("course.json"):
                with open(json_file, 'r', encoding='utf-8') as f:
                    course_data = json.load(f)
                
                # Extract course title from various possible structures for logging
                course_title = 'Unknown'
                if course_data.get('course') and isinstance(course_data['course'], dict):
                    course_title = course_data['course'].get('title', 'Unknown')
                elif course_data.get('courseTitle'):
                    course_title = course_data['courseTitle']
                elif course_data.get('title'):
                    course_title = course_data['title']
                
                logger.info(f"Loaded course from xAPI package: {course_title}")
                return course_data
            
            raise ValueError("No course.json found in xAPI package")
            
        finally:
            # Cleanup temp directory
            if temp_dir.exists():
                shutil.rmtree(temp_dir)
    
    def _load_from_document(self, file_path: Path) -> Optional[Dict[str, Any]]:
        """Extract content from document for course regeneration"""
        # Process document to extract content
        result = self.processor.process_document(file_path)
        
        # Extract course title from filename (remove extension and clean up)
        filename = file_path.stem  # Get filename without extension
        # Clean up filename to use as course title
        # Remove common patterns like "(1)", "(2)", etc.
        import re
        course_title = re.sub(r'\s*\(\d+\)\s*$', '', filename)  # Remove trailing (1), (2), etc.
        course_title = course_title.strip()
        
        # Try to extract title from document content if available
        content = result.get("content", "")
        if content:
            # Try to find a title in the first few lines (usually the first heading)
            lines = content.split('\n')
            for line in lines[:10]:  # Check first 10 lines
                line = line.strip()
                if line and len(line) < 200 and len(line) > 5:  # Reasonable title length
                    # Check if it looks like a title (not too long, not all caps typically)
                    if line.isupper() or (len(line.split()) <= 15 and len(line) > 10):
                        course_title = line
                        break
        
        # Create a basic course structure with extracted content and title
        return {
            "course": {
                "title": course_title
            },
            "source_document": str(file_path),
            "extracted_content": content,
            "metadata": result.get("metadata", {}),
            "note": "This is extracted content. Course will be regenerated from this content."
        }

