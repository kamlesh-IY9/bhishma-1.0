"""
PDF Generator for Course Content (without audio)
Generates a PDF file containing course content, images, and text
"""
from pathlib import Path
from typing import Dict, Any, List
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Image, Table, TableStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from utils.logger import logger, log_activity
from io import BytesIO


class PDFGenerator:
    """Generate PDF files from course content"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
    
    def _setup_custom_styles(self):
        """Setup custom paragraph styles"""
        # Title style
        self.styles.add(ParagraphStyle(
            name='CourseTitle',
            parent=self.styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#025e9b'),
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        # Module title style
        self.styles.add(ParagraphStyle(
            name='ModuleTitle',
            parent=self.styles['Heading2'],
            fontSize=18,
            textColor=colors.HexColor('#4da1d9'),
            spaceAfter=20,
            spaceBefore=30,
            fontName='Helvetica-Bold'
        ))
        
        # Content style
        self.styles.add(ParagraphStyle(
            name='Content',
            parent=self.styles['Normal'],
            fontSize=11,
            leading=14,
            alignment=TA_JUSTIFY,
            spaceAfter=12
        ))
        
        # Learning objectives style
        self.styles.add(ParagraphStyle(
            name='LearningObjectives',
            parent=self.styles['Normal'],
            fontSize=10,
            leading=12,
            leftIndent=20,
            spaceAfter=8
        ))
        
        # Heading 5 style for scenarios (only add if it doesn't exist)
        if 'Heading5' not in self.styles.byName:
            self.styles.add(ParagraphStyle(
                name='Heading5',
                parent=self.styles['Heading4'],
                fontSize=14,
                textColor=colors.HexColor('#025e9b'),
                spaceAfter=10,
                spaceBefore=10,
                fontName='Helvetica-Bold'
            ))
    
    def generate_pdf(self, course_data: Dict[str, Any], output_path: Path) -> str:
        """
        Generate PDF file from course data (without audio)
        
        Args:
            course_data: Course data dictionary
            output_path: Path where PDF should be saved
            
        Returns:
            Path to generated PDF file
        """
        log_activity("PDF generation started", {"output_path": str(output_path)})
        
        try:
            # Ensure output directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create PDF document
            pdf_path = output_path
            doc = SimpleDocTemplate(
                str(pdf_path),
                pagesize=letter,
                rightMargin=0.75*inch,
                leftMargin=0.75*inch,
                topMargin=0.75*inch,
                bottomMargin=0.75*inch
            )
            
            # Build PDF content
            story = []
            
            # Course header
            course = course_data.get('course', {})
            story.append(Paragraph(self._escape_html(course.get('title', 'Course')), self.styles['CourseTitle']))
            story.append(Spacer(1, 0.2*inch))
            
            # Course description
            if course.get('description'):
                story.append(Paragraph(f"<b>Description:</b> {self._escape_html(course['description'])}", self.styles['Content']))
                story.append(Spacer(1, 0.2*inch))
            
            # Course overview
            if course.get('overview'):
                story.append(Paragraph("<b>Course Overview</b>", self.styles['Heading2']))
                story.append(Paragraph(self._escape_html(course['overview']), self.styles['Content']))
                story.append(Spacer(1, 0.2*inch))
            
            # Learning objectives
            if course.get('learningObjectives'):
                story.append(Paragraph("<b>Learning Objectives</b>", self.styles['Heading3']))
                for obj in course['learningObjectives']:
                    story.append(Paragraph(f"• {self._escape_html(obj)}", self.styles['LearningObjectives']))
                story.append(Spacer(1, 0.2*inch))
            
            story.append(PageBreak())
            
            # Modules
            modules = course_data.get('modules', [])
            for idx, module in enumerate(modules, 1):
                module_num = module.get('moduleNumber', idx)
                module_title = module.get('moduleTitle', f'Module {module_num}')
                
                # Module title
                story.append(Paragraph(f"Module {module_num}: {self._escape_html(module_title)}", self.styles['ModuleTitle']))
                
                # Module learning objectives removed - only shown in course overview
                
                # Module image
                if module.get('imagePath'):
                    image_path = Path(module['imagePath'])
                    if image_path.exists():
                        try:
                            # Calculate image dimensions maintaining aspect ratio
                            from PIL import Image as PILImage
                            pil_img = PILImage.open(str(image_path))
                            img_width, img_height = pil_img.size
                            aspect_ratio = img_height / img_width
                            display_width = 5 * inch
                            display_height = display_width * aspect_ratio
                            # Limit height to 4 inches max
                            if display_height > 4 * inch:
                                display_height = 4 * inch
                                display_width = display_height / aspect_ratio
                            
                            img = Image(str(image_path), width=display_width, height=display_height)
                            img.hAlign = 'CENTER'
                            story.append(Spacer(1, 0.1*inch))
                            story.append(img)
                            story.append(Spacer(1, 0.2*inch))
                        except Exception as e:
                            logger.warning(f"Could not add image to PDF: {e}")
                
                # Module content
                content = module.get('content', {})
                if isinstance(content, dict):
                    # Handle structured content
                    sections = content.get('sections', [])
                    for section in sections:
                        section_title = section.get('sectionTitle', '')
                        section_text = section.get('content', '')
                        
                        if section_title:
                            story.append(Paragraph(f"<b>{self._escape_html(section_title)}</b>", self.styles['Heading4']))
                        
                        if section_text:
                            # Split into paragraphs
                            paragraphs = section_text.split('\n\n')
                            for para in paragraphs:
                                if para.strip():
                                    story.append(Paragraph(self._escape_html(para.strip()), self.styles['Content']))
                                    story.append(Spacer(1, 0.1*inch))
                        
                        # Handle concepts within sections
                        if 'concepts' in section:
                            for concept in section['concepts']:
                                concept_title = concept.get('conceptTitle', '')
                                concept_explanation = concept.get('explanation', '')
                                
                                if concept_title:
                                    story.append(Spacer(1, 0.1*inch))
                                    story.append(Paragraph(f"<b>{self._escape_html(concept_title)}</b>", self.styles['Heading4']))
                                
                                if concept_explanation:
                                    paragraphs = concept_explanation.split('\n\n')
                                    for para in paragraphs:
                                        if para.strip():
                                            story.append(Paragraph(self._escape_html(para.strip()), self.styles['Content']))
                                            story.append(Spacer(1, 0.05*inch))
                                
                                # Handle scenario
                                if 'scenario' in concept:
                                    scenario = concept['scenario']
                                    story.append(Spacer(1, 0.1*inch))
                                    story.append(Paragraph("<b>Real-World Scenario</b>", self.styles['Heading5']))
                                    
                                    if scenario.get('description'):
                                        story.append(Paragraph(self._escape_html(scenario['description']), self.styles['Content']))
                                    
                                    if scenario.get('whatToDo'):
                                        story.append(Paragraph(f"<b>What you should do:</b> {self._escape_html(scenario['whatToDo'])}", self.styles['Content']))
                                    
                                    if scenario.get('whyItMatters'):
                                        story.append(Paragraph(f"<b>Why does it matter:</b> {self._escape_html(scenario['whyItMatters'])}", self.styles['Content']))
                                    story.append(Spacer(1, 0.1*inch))
                
                # Handle summary if it exists at the content level
                if isinstance(content, dict) and content.get('summary'):
                    story.append(Spacer(1, 0.2*inch))
                    story.append(Paragraph("<b>Module Summary</b>", self.styles['Heading4']))
                    summary_paragraphs = content['summary'].split('\n\n')
                    for para in summary_paragraphs:
                        if para.strip():
                            story.append(Paragraph(self._escape_html(para.strip()), self.styles['Content']))
                            story.append(Spacer(1, 0.1*inch))
                else:
                    # Handle plain text content
                    if content:
                        paragraphs = str(content).split('\n\n')
                        for para in paragraphs:
                            if para.strip():
                                story.append(Paragraph(self._escape_html(para.strip()), self.styles['Content']))
                                story.append(Spacer(1, 0.1*inch))
                
                # Flashcards
                if module.get('flashcards'):
                    story.append(Spacer(1, 0.2*inch))
                    story.append(Paragraph("<b>Flashcards</b>", self.styles['Heading4']))
                    for idx, flashcard in enumerate(module['flashcards'], 1):
                        story.append(Paragraph(f"<b>Card {idx}</b>", self.styles['Heading5']))
                        story.append(Paragraph(f"<b>Front:</b> {self._escape_html(flashcard.get('front', ''))}", self.styles['Content']))
                        story.append(Paragraph(f"<b>Back:</b> {self._escape_html(flashcard.get('back', ''))}", self.styles['Content']))
                        story.append(Spacer(1, 0.1*inch))
                
                # Knowledge check
                if module.get('knowledgeCheck'):
                    story.append(Spacer(1, 0.2*inch))
                    story.append(Paragraph("<b>Knowledge Check</b>", self.styles['Heading4']))
                    kc = module['knowledgeCheck']
                    if isinstance(kc, dict):
                        question = kc.get('question', '')
                        if question:
                            story.append(Paragraph(f"<b>Q:</b> {self._escape_html(question)}", self.styles['Content']))
                    story.append(Spacer(1, 0.1*inch))
                
                # Page break between modules (except last)
                if idx < len(modules):
                    story.append(PageBreak())
            
            # Final Quiz
            quiz = course_data.get('quiz', {})
            if quiz and quiz.get('questions'):
                story.append(PageBreak())
                story.append(Paragraph("<b>Final Quiz</b>", self.styles['ModuleTitle']))
                story.append(Spacer(1, 0.2*inch))
                
                for idx, question in enumerate(quiz['questions'], 1):
                    story.append(Paragraph(f"<b>Question {idx}</b>", self.styles['Heading4']))
                    story.append(Paragraph(self._escape_html(question.get('question', '')), self.styles['Content']))
                    story.append(Spacer(1, 0.1*inch))
                    
                    # Options
                    options = question.get('options', {})
                    for key, value in options.items():
                        story.append(Paragraph(f"{key}. {self._escape_html(value)}", self.styles['Content']))
                    
                    story.append(Spacer(1, 0.1*inch))
                    story.append(Paragraph(f"<b>Correct Answer:</b> {question.get('correctAnswer', 'N/A')}", self.styles['Content']))
                    
                    # Feedback
                    feedback = question.get('feedback', {})
                    if feedback.get('correct'):
                        story.append(Paragraph(f"<b>Correct Feedback:</b> {self._escape_html(feedback['correct'])}", self.styles['Content']))
                    if feedback.get('incorrect'):
                        story.append(Paragraph(f"<b>Incorrect Feedback:</b> {self._escape_html(feedback['incorrect'])}", self.styles['Content']))
                    
                    story.append(Spacer(1, 0.2*inch))
            
            # Build PDF
            doc.build(story)
            
            log_activity("PDF generation completed", {"pdf_path": str(pdf_path)})
            logger.info(f"✅ PDF generated successfully: {pdf_path}")
            
            return str(pdf_path)
            
        except Exception as e:
            logger.error(f"Failed to generate PDF: {e}", exc_info=True)
            raise
    
    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters for PDF"""
        if not text:
            return ""
        text = str(text)
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        return text


# Singleton instance
pdf_generator_instance = PDFGenerator()

