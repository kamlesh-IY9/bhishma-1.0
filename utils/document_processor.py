from docx import Document
from PyPDF2 import PdfReader
from pptx import Presentation
from pathlib import Path
import zipfile
import shutil
from typing import Dict, Any, List
from utils.logger import logger, log_activity
import tempfile
# Lazy imports for audio/video processing (only loaded when needed)
# import whisper  # Package: openai-whisper, imported as 'whisper'
# from moviepy import VideoFileClip
# from pydub import AudioSegment
import os

class DocumentProcessor:
    """Process uploaded documents (.docx, .pdf, .pptx, .zip, audio, video)"""
    
    def __init__(self):
        # Initialize Whisper model (load once, reuse)
        self.whisper_model = None
    
    def _get_whisper_model(self):
        """Lazy load Whisper model"""
        if self.whisper_model is None:
            try:
                import whisper  # Lazy import to avoid PyTorch DLL issues at startup
                logger.info("Loading Whisper model for transcription...")
                # Use base model for balance between speed and accuracy
                self.whisper_model = whisper.load_model("base")
            except ImportError as e:
                raise ImportError(
                    "Whisper is not installed. Install it with: pip install openai-whisper"
                ) from e
            except Exception as e:
                raise Exception(
                    f"Failed to load Whisper model. This may be due to missing PyTorch dependencies. "
                    f"Error: {e}. Try reinstalling PyTorch: pip install torch --index-url https://download.pytorch.org/whl/cpu"
                ) from e
        return self.whisper_model
    
    def process_document(self, file_path: Path, mime_type: str = None) -> Dict[str, Any]:
        """Process a single document file"""
        log_activity("Document processing started", {"file_path": str(file_path), "mime_type": mime_type})
        
        try:
            suffix = file_path.suffix.lower()
            
            if suffix == '.docx':
                return self._process_docx(file_path)
            elif suffix == '.pdf':
                return self._process_pdf(file_path)
            elif suffix == '.pptx':
                return self._process_pptx(file_path)
            elif suffix == '.zip':
                return self._process_zip(file_path)
            elif suffix in ['.mp3', '.wav', '.m4a', '.ogg', '.flac', '.aac']:
                return self._process_audio(file_path)
            elif suffix in ['.mp4', '.avi', '.mov', '.mkv', '.wmv', '.flv', '.webm']:
                return self._process_video(file_path)
            else:
                raise ValueError(f"Unsupported file type: {suffix}")
        except Exception as error:
            logger.error(f"Failed to process document: {error}", exc_info=True)
            raise
    
    def _process_audio(self, file_path: Path) -> Dict[str, Any]:
        """Process audio file and transcribe to text"""
        try:
            from pydub import AudioSegment  # Lazy import
            
            logger.info(f"Transcribing audio file: {file_path}")
            
            # Load Whisper model
            model = self._get_whisper_model()
            
            # Transcribe audio
            result = model.transcribe(str(file_path), language="en")
            transcript = result["text"]
            
            # Get audio duration
            audio = AudioSegment.from_file(str(file_path))
            duration_seconds = len(audio) / 1000.0
            
            return {
                "content": transcript,
                "metadata": {
                    "type": "audio",
                    "file_format": file_path.suffix.lower(),
                    "duration_seconds": duration_seconds,
                    "word_count": len(transcript.split()),
                    "language": result.get("language", "en")
                }
            }
        except Exception as error:
            raise Exception(f"Failed to process audio: {error}")
    
    def _process_video(self, file_path: Path) -> Dict[str, Any]:
        """Process video file: extract audio and transcribe"""
        try:
            from moviepy import VideoFileClip  # Lazy import
            
            logger.info(f"Processing video file: {file_path}")
            
            # Extract audio from video
            temp_audio_path = Path(tempfile.mkdtemp()) / f"extracted_audio_{file_path.stem}.wav"
            temp_audio_path.parent.mkdir(parents=True, exist_ok=True)
            
            video = None
            try:
                # Extract audio using moviepy
                video = VideoFileClip(str(file_path))
                video_duration = video.duration
                video_resolution = f"{video.w}x{video.h}" if hasattr(video, 'w') and hasattr(video, 'h') else None
                
                audio = video.audio
                audio.write_audiofile(str(temp_audio_path), verbose=False, logger=None)
                audio.close()
                video.close()
                video = None
                
                # Transcribe the extracted audio
                model = self._get_whisper_model()
                result = model.transcribe(str(temp_audio_path), language="en")
                transcript = result["text"]
                
                return {
                    "content": transcript,
                    "metadata": {
                        "type": "video",
                        "file_format": file_path.suffix.lower(),
                        "duration_seconds": video_duration,
                        "word_count": len(transcript.split()),
                        "language": result.get("language", "en"),
                        "video_resolution": video_resolution
                    }
                }
            finally:
                # Cleanup temp audio file and video
                if video:
                    try:
                        video.close()
                    except:
                        pass
                if temp_audio_path.exists():
                    try:
                        os.remove(temp_audio_path)
                    except:
                        pass
        except Exception as error:
            raise Exception(f"Failed to process video: {error}")
    
    def _process_docx(self, file_path: Path) -> Dict[str, Any]:
        """Process DOCX file"""
        try:
            doc = Document(file_path)
            content = []
            
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    content.append(paragraph.text)
            
            # Extract tables if any
            for table in doc.tables:
                for row in table.rows:
                    row_text = ' | '.join([cell.text.strip() for cell in row.cells if cell.text.strip()])
                    if row_text:
                        content.append(row_text)
            
            full_content = '\n\n'.join(content)
            
            return {
                "content": full_content,
                "metadata": {
                    "type": "docx",
                    "word_count": len(full_content.split()),
                    "paragraphs": len(doc.paragraphs)
                }
            }
        except Exception as error:
            raise Exception(f"Failed to process DOCX: {error}")
    
    def _process_pdf(self, file_path: Path) -> Dict[str, Any]:
        """Process PDF file"""
        try:
            reader = PdfReader(file_path)
            content = []
            
            for page_num, page in enumerate(reader.pages):
                text = page.extract_text()
                if text.strip():
                    content.append(text)
            
            full_content = '\n\n'.join(content)
            
            return {
                "content": full_content,
                "metadata": {
                    "type": "pdf",
                    "pages": len(reader.pages),
                    "word_count": len(full_content.split())
                }
            }
        except Exception as error:
            raise Exception(f"Failed to process PDF: {error}")
    
    def _process_pptx(self, file_path: Path) -> Dict[str, Any]:
        """Process PPTX file"""
        try:
            prs = Presentation(file_path)
            content = []
            slides = []
            
            for slide_num, slide in enumerate(prs.slides):
                slide_text = []
                
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text.append(shape.text.strip())
                
                if slide_text:
                    slide_content = '\n'.join(slide_text)
                    slides.append(f"Slide {slide_num + 1}:\n{slide_content}")
                    content.append(slide_content)
            
            full_content = '\n\n---\n\n'.join(slides)
            
            return {
                "content": full_content,
                "metadata": {
                    "type": "pptx",
                    "slides": len(prs.slides),
                    "word_count": len(full_content.split())
                }
            }
        except Exception as error:
            raise Exception(f"Failed to process PPTX: {error}")
    
    def _process_zip(self, file_path: Path) -> Dict[str, Any]:
        """Process ZIP file containing multiple documents"""
        try:
            temp_dir = Path(tempfile.mkdtemp())
            processed_files = []
            
            try:
                with zipfile.ZipFile(file_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_dir)
                
                # Process all supported files
                supported_extensions = ['.docx', '.pdf', '.pptx', '.mp3', '.wav', '.m4a', '.mp4', '.avi', '.mov']
                
                for file in temp_dir.rglob('*'):
                    if file.is_file() and file.suffix.lower() in supported_extensions:
                        try:
                            processor = DocumentProcessor()
                            result = processor.process_document(file)
                            processed_files.append({
                                "filename": file.name,
                                "content": result["content"],
                                "metadata": result["metadata"]
                            })
                        except Exception as e:
                            logger.warning(f"Failed to process {file.name}: {e}")
                
                # Combine all content
                combined_content = '\n\n---DOCUMENT SEPARATOR---\n\n'.join(
                    [f"File: {f['filename']}\n\n{f['content']}" for f in processed_files]
                )
                
                return {
                    "content": combined_content,
                    "metadata": {
                        "type": "zip",
                        "files_processed": len(processed_files),
                        "files": [f["filename"] for f in processed_files]
                    },
                    "processed_files": processed_files
                }
            finally:
                # Cleanup temp directory
                if temp_dir.exists():
                    shutil.rmtree(temp_dir)
        except Exception as error:
            raise Exception(f"Failed to process ZIP: {error}")
    
    def analyze_document(self, content: str) -> Dict[str, Any]:
        """Analyze document content for course generation"""
        words = content.split()
        word_count = len(words)
        
        # Simple topic extraction (can be enhanced)
        sentences = [s.strip() for s in content.split('.') if len(s.strip()) > 20]
        topics = sentences[:10]
        
        return {
            "word_count": word_count,
            "estimated_time_minutes": max(10, word_count // 200),  # Rough estimate
            "topics": topics
        }

